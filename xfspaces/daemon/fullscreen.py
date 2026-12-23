"""Pantalla completa en su propio workspace.

Como en macOS: una ventana que pasa a pantalla completa (o abre así) va a un
workspace vacío, el último (si no lo está, se agrega uno), y vas con ella. Con
los workspaces automáticos, los fijos no se ocupan aunque estén vacíos: son para
lo suyo (por ejemplo, la aplicación que tiene asignado ese workspace). Al
salir de pantalla completa (o cerrarla) vuelve a su workspace, y tú con ella si
la estabas mirando. Si estaba sola en su workspace, se queda ahí. Las ventanas
de la misma aplicación que aparecieron mientras tanto en su workspace vuelven
con ella (por ejemplo, la ventana principal que una aplicación oculta mientras
muestra otra a pantalla completa, y que vuelve a mostrar al cerrarla).
"""
import math

from gi.repository import GLib, Wnck

from ..i18n import _
from ..util import log
from ..x11 import window_on
from .assign import app_key

# Cuántas veces (cada 50 ms) se espera a que xfwm4 cree el workspace agregado.
ADD_TRIES = 40
# Cuánto se espera, después de volver, por ventanas de la aplicación que
# aparecen justo entonces (en el workspace que se deja).
LATE_MS = 300


def identity(win):
    """Lo que identifica la aplicación de una ventana: PID, group leader y clase."""
    return {"pid": win.get_pid(), "leader": win.get_group_leader(), "key": app_key(win)}


def same_app(win, ident):
    return ((ident["pid"] and win.get_pid() == ident["pid"])
            or (ident["leader"] and win.get_group_leader() == ident["leader"])
            or (ident["key"] and app_key(win) == ident["key"]))


class Fullscreen:
    def __init__(self, daemon):
        self.d = daemon
        # XID -> {"from": n, "to": n, "added": bool, "app": identity(),
        #         "known": XIDs de las ventanas que ya estaban}
        self.moved = {}
        self.adding = {}        # XID -> cantidad de workspaces antes de agregar uno
        for win in daemon.screen.get_windows():
            self.watch(win, opened=False)
        daemon.connect("window-opened", lambda _s, win: self.watch(win))
        daemon.connect("window-closed", lambda _s, win: self.leave(win.get_xid()))

    def watch(self, win, opened=True):
        """Las que abren a pantalla completa también; las que ya lo estaban al
        arrancar el daemon, no."""
        if win.get_window_type() == Wnck.WindowType.NORMAL:
            win.connect("state-changed", self.changed)
            if opened and win.is_fullscreen():
                self.changed(win)

    def changed(self, win, *_):
        if not self.d.features["fullscreen"]:
            return
        xid = win.get_xid()
        if win.is_fullscreen() and xid not in self.moved:
            # un momento después: algunas aplicaciones pasan por pantalla
            # completa al abrir o al cambiar de modo
            GLib.timeout_add(300, self.enter, win)
        elif not win.is_fullscreen() and xid in self.moved:
            self.leave(xid, win)

    def reserved(self, ws, xid):
        """¿Es uno de los workspaces fijos? Solo con los automáticos; y el que
        se acaba de agregar para esta ventana no lo es."""
        if not self.d.features["auto"] or ws.get_number() >= self.adding.get(xid, math.inf):
            return False
        return ws.get_number() < self.d.auto.fixed()

    def enter(self, win, tries=ADD_TRIES):
        """Lleva la ventana a un workspace vacío al final (agregándolo si hace
        falta: se reintenta hasta que xfwm4 lo crea)."""
        screen = self.d.screen
        xid = win.get_xid()
        if (Wnck.Window.get(xid) is None or not win.is_fullscreen() or xid in self.moved
                or win.get_workspace() is None):
            return False
        origin = win.get_workspace()
        if not any(window_on(w, origin) for w in screen.get_windows() if w != win):
            return False                        # ya está sola
        count = screen.get_workspace_count()
        last = screen.get_workspace(count - 1)
        if (last == origin or self.reserved(last, xid)
                or any(window_on(w, last) for w in screen.get_windows())):
            if tries == ADD_TRIES:
                self.adding[xid] = count
                screen.change_workspace_count(count + 1)
            if tries > 0:
                GLib.timeout_add(50, self.enter, win, tries - 1)
            else:
                self.adding.pop(xid, None)
            return False
        added = self.adding.pop(xid, None) is not None
        self.moved[xid] = {"from": origin.get_number(), "to": last.get_number(), "added": added,
                           "app": identity(win),
                           "known": {w.get_xid() for w in screen.get_windows()}}
        win.move_to_workspace(last)
        t = self.d.time()
        last.activate(t)
        win.activate(t)
        log(_("{app}: full screen on its own workspace").format(app=app_key(win) or "?"))
        return False

    def leave(self, xid, win=None):
        rec = self.moved.pop(xid, None)
        if rec is None:
            return
        screen = self.d.screen
        origin = screen.get_workspace(rec["from"])
        own = screen.get_workspace(rec["to"])
        active = screen.get_active_workspace()
        if origin is None:
            return
        t = self.d.time()
        others = self._bring_back(rec, origin, own)
        if win is not None and own is not None and win.get_workspace() == own:
            win.move_to_workspace(origin)
            if active == own:
                origin.activate(t)
                win.activate(t)
        elif active == own:
            origin.activate(t)
            if others:
                others[-1].activate(t)
        # las que aparecen justo al volver (cuando la aplicación cierra la de
        # pantalla completa y muestra otra) se mapean todavía en el que se deja
        GLib.timeout_add(LATE_MS, self._late, rec, active == own)

    def _bring_back(self, rec, origin, own):
        """Devuelve a su workspace las ventanas de la misma aplicación que
        aparecieron en el de pantalla completa; da las que movió."""
        if own is None or own == origin:
            return []
        moved = [w for w in self.d.screen.get_windows()
                 if w.get_xid() not in rec["known"]
                 and w.get_window_type() == Wnck.WindowType.NORMAL
                 and window_on(w, own) and same_app(w, rec["app"])]
        for w in moved:
            w.move_to_workspace(origin)
        return moved

    def _late(self, rec, follow):
        screen = self.d.screen
        origin = screen.get_workspace(rec["from"])
        own = screen.get_workspace(rec["to"])
        if origin is not None:
            moved = self._bring_back(rec, origin, own)
            if moved and follow:
                t = self.d.time()
                if screen.get_active_workspace() == own:
                    origin.activate(t)
                moved[-1].activate(t)
        # sin workspaces automáticos, se quita el que se agregó (si quedó vacío al final)
        if rec["added"] and not self.d.features["auto"]:
            self._remove_added(rec["to"])
        return False

    def _remove_added(self, n):
        screen = self.d.screen
        count = screen.get_workspace_count()
        last = screen.get_workspace(count - 1)
        if (count - 1 == n and last != screen.get_active_workspace()
                and not any(window_on(w, last) for w in screen.get_windows())):
            screen.change_workspace_count(count - 1)
        return False
