"""La ventana activa de cada workspace.

X tiene un solo orden de apilamiento: una ventana siempre visible que activas
en un workspace queda encima también en los demás, y al volver, xfwm4 le deja
el foco. Se anota la última ventana activa (no siempre visible) de cada
workspace y, al volver a él, si lo activo es una siempre visible o nada, se
activa la anotada. Si lo último que activaste ahí fue una siempre visible, se
anota y se respeta; pero no justo al entrar al workspace, cuando es xfwm4 el
que le deja el foco.
"""
import time

from gi.repository import GLib, Wnck


class Focus:
    def __init__(self, daemon):
        self.d = daemon
        self.focused = {}                # workspace -> XID
        self.entered = time.time()
        daemon.connect("active-window-changed", self.on_active_window)
        daemon.connect("active-workspace-changed", self.on_workspace_changed)

    def on_active_window(self, *_):
        screen = self.d.screen
        win = screen.get_active_window()
        ws = screen.get_active_workspace()
        if (win is None or ws is None
                or win.get_window_type() in (Wnck.WindowType.DESKTOP, Wnck.WindowType.DOCK)):
            return
        if win.is_pinned() and time.time() - self.entered < 0.5:
            return
        if win.is_on_workspace(ws):
            self.focused[ws.get_number()] = win.get_xid()

    def restore(self, n):
        screen = self.d.screen
        ws = screen.get_active_workspace()
        if not self.d.features["focus"] or ws is None or ws.get_number() != n:
            return False
        active = screen.get_active_window()
        if active is not None and not active.is_pinned() and active.is_on_workspace(ws):
            return False            # xfwm4 ya enfocó una de este workspace
        win = Wnck.Window.get(self.focused.get(n, 0))
        if win is None or win.is_minimized() or win.is_pinned() or not win.is_on_workspace(ws):
            return False
        win.activate(self.d.time())
        return False

    def on_workspace_changed(self, *_):
        self.entered = time.time()
        ws = self.d.screen.get_active_workspace()
        if ws is not None:
            GLib.timeout_add(60, self.restore, ws.get_number())
