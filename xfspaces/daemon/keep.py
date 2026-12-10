"""Mantener en su workspace una ventana recién abierta (con «abrir donde se
lanzó» o el workspace de su aplicación).

Algunas aplicaciones mueven su ventana a otro workspace justo después de
abrirla: Firefox, al restaurar la sesión, la lleva al workspace donde estaba
la última vez. Si su aplicación además pide que se active, xfwm4 (con «cambiar
al workspace de la ventana») te lleva con ella. Durante unos segundos después
de que xfspaces decide dónde va una ventana (donde se lanzó o el workspace de
su aplicación), si la aplicación la mueve sola, vuelve; y si xfwm4 te llevó
con ella, tú también vuelves.

Solo una vez por ventana, y solo poco después de abrirse: más tarde, quien
mueve la ventana eres tú.
"""
import time

from gi.repository import GLib

from ..i18n import _
from ..util import log
from .assign import app_key

# Cuánto tiempo después de abrirse se vigila la ventana.
KEEP_SECONDS = 8
# Un cambio de workspace hasta este tiempo antes o después de que la ventana
# se movió sola es el de xfwm4, que te llevó con ella.
FOLLOW_SECONDS = 1.5


class Keep:
    def __init__(self, daemon):
        self.d = daemon
        self.held = {}      # XID -> (ventana, workspace, id de workspace-changed, id del plazo)
        daemon.connect("window-closed", lambda _s, win: self.release(win.get_xid()))

    def hold(self, win, ws):
        """Vigila que la ventana se quede en el workspace ws un momento."""
        if not self.d.features["launch-keep"] or ws is None:
            return
        xid = win.get_xid()
        self.release(xid)
        self.held[xid] = (win, ws.get_number(), win.connect("workspace-changed", self.moved),
                          GLib.timeout_add_seconds(KEEP_SECONDS, self._expire, xid))

    def release(self, xid, timeout=True):
        win, _n, handler, timer = self.held.pop(xid, (None, None, 0, 0))
        if win is not None:
            win.disconnect(handler)
            if timeout:
                GLib.source_remove(timer)

    def _expire(self, xid):
        self.release(xid, timeout=False)
        return GLib.SOURCE_REMOVE

    def moved(self, win):
        xid = win.get_xid()
        if xid not in self.held:
            return
        n = self.held[xid][1]
        screen = self.d.screen
        ws, now_on = screen.get_workspace(n), win.get_workspace()
        if now_on is None or now_on == ws:
            return                  # siempre visible (lo decide la aplicación) o ya está ahí
        if xid in self.d.assign.guarding and now_on == screen.get_active_workspace():
            return                  # xfwm4 la trajo al workspace activo: la devuelve Assign.guard
        self.release(xid)
        if (ws is None or not self.d.features["launch-keep"] or win.is_fullscreen()
                or win.is_sticky()):
            return
        win.move_to_workspace(ws)
        log(_("{app}: moved itself to {other}, back to {workspace}").format(
            app=app_key(win) or "?", other=now_on.get_name(), workspace=ws.get_name()))
        self.follow(win, ws, now_on)

    def follow(self, win, ws, other):
        """Si estabas en ws y xfwm4 te llevó a other con la ventana, vuelves
        con ella. Puede que el cambio ya haya pasado o que llegue enseguida."""
        history = self.d.history
        now = time.time()
        when, active = history.changes[-1]
        if active == other.get_number() and now - when < FOLLOW_SECONDS \
                and history.workspace_at(when - 0.001) == ws.get_number():
            self._back(win, ws)
            return
        if active != ws.get_number():
            return                  # ya te habías ido a otro: la ventana te espera ahí
        win.activate(self.d.time())     # la lanzaste tú: queda delante
        screen = self.d.screen
        handler = [0]

        def changed(*_):
            screen.disconnect(handler[0])
            handler[0] = 0
            if self.d.active_workspace() == other.get_number():
                self._back(win, ws)

        def expired():
            if handler[0]:
                screen.disconnect(handler[0])
            return GLib.SOURCE_REMOVE
        handler[0] = screen.connect("active-workspace-changed", changed)
        GLib.timeout_add(int(FOLLOW_SECONDS * 1000), expired)

    def _back(self, win, ws):
        if win.get_workspace() != ws:
            return
        t = self.d.time()
        ws.activate(t)
        win.activate(t)
