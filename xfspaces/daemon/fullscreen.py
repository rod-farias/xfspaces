"""Pantalla completa en su propio workspace.

Como en macOS: una ventana que pasa a pantalla completa (o abre así) va a un
workspace vacío, el último (si no lo está, se agrega uno), y vas con ella. Con
los workspaces automáticos, los fijos no se ocupan aunque estén vacíos: son para
lo suyo (por ejemplo, la aplicación que tiene asignado ese workspace). Al
salir de pantalla completa (o cerrarla) vuelve a su workspace, y tú con ella si
la estabas mirando. Si estaba sola en su workspace, se queda ahí.
"""
import math

from gi.repository import GLib, Wnck

from ..i18n import _
from ..util import log
from ..x11 import window_on
from .assign import app_key

# Cuántas veces (cada 50 ms) se espera a que xfwm4 cree el workspace agregado.
ADD_TRIES = 40


class Fullscreen:
    def __init__(self, daemon):
        self.d = daemon
        self.moved = {}         # XID -> {"from": n, "to": n, "added": bool}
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
        self.moved[xid] = {"from": origin.get_number(), "to": last.get_number(), "added": added}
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
        if win is not None and own is not None and win.get_workspace() == own:
            win.move_to_workspace(origin)
            if active == own:
                origin.activate(t)
                win.activate(t)
        elif active == own:
            origin.activate(t)
        # sin workspaces automáticos, se quita el que se agregó (si quedó vacío al final)
        if rec["added"] and not self.d.features["auto"]:
            GLib.timeout_add(300, self._remove_added, rec["to"])

    def _remove_added(self, n):
        screen = self.d.screen
        count = screen.get_workspace_count()
        last = screen.get_workspace(count - 1)
        if (count - 1 == n and last != screen.get_active_workspace()
                and not any(window_on(w, last) for w in screen.get_windows())):
            screen.change_workspace_count(count - 1)
        return False
