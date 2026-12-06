"""El workspace de cada aplicación: su ventana se abre en su workspace, o
siempre visible."""
from gi.repository import Wnck

from ..i18n import _
from ..settings import STICKY, load_assign
from ..util import log


def app_key(win):
    """Identificador estable de la aplicación: su clase X11 (WM_CLASS)."""
    name = win.get_class_group_name() or win.get_class_instance_name()
    return name.lower() if name else None


def is_app_window(win):
    """¿Es una ventana normal de una aplicación reconocible?"""
    return win.get_window_type() == Wnck.WindowType.NORMAL and app_key(win)


class Assign:
    def __init__(self, daemon):
        self.d = daemon
        load_assign()     # al arrancar, las ventanas fijas de antes pasan a la lista

    def target(self, win):
        """El workspace al que va la ventana, STICKY si va siempre visible, o
        None. Siempre visibles, todas las ventanas nuevas de la aplicación; a
        un workspace, normalmente solo la primera (las siguientes quedan donde
        se abran). Marcar o desmarcar "siempre visible" en el menú de una
        ventana no cambia nada aquí: lo que vale es la lista."""
        features, screen = self.d.features, self.d.screen
        if not features["assign"] or not is_app_window(win) or win.is_sticky():
            return None
        key = app_key(win)
        rule = load_assign().get(key)
        if rule is None:
            return None
        if rule["workspace"] == STICKY:
            return STICKY
        ws = screen.get_workspace(rule["workspace"])
        if ws is None or win.get_workspace() == ws:
            return None
        if features["assign-first-only"] and any(
                w != win and is_app_window(w) and app_key(w) == key for w in screen.get_windows()):
            return None
        return ws

    def apply(self, win):
        """Lleva la ventana al workspace de su aplicación, o la deja siempre
        visible. ¿Hizo algo?"""
        ws = self.target(win)
        if ws == STICKY:
            win.stick()
            log(_("{app}: opened always visible").format(app=app_key(win)))
        elif ws is not None:
            win.move_to_workspace(ws)
            log(_("{app}: opened on {workspace}").format(app=app_key(win),
                                                         workspace=ws.get_name()))
        return ws is not None
