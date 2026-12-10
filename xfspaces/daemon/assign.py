"""El workspace de cada aplicación: su ventana se abre en su workspace, o
siempre visible. Una regla puede ser de toda la aplicación (su clase) o de
sus ventanas con cierto título (por ejemplo, una aplicación web que comparte
la clase del navegador); la del título manda."""
from gi.repository import GLib, Wnck

from ..i18n import _
from ..settings import STICKY, load_assign, rule_class, rule_label
from ..util import log

# El título de una ventana suele cambiar después de abrirse (el navegador lo
# pone al cargar la página): se sigue mirando durante este tiempo.
TITLE_WATCH_SECONDS = 15
# Con "traer la ventana al workspace actual" en xfwm4, una aplicación que pide
# el foco al terminar de cargar (VS Code tras arrancar el equipo) vuelve al
# workspace donde estás: durante este tiempo se la devuelve a su workspace.
GUARD_SECONDS = 20


def app_key(win):
    """Identificador estable de la aplicación: su clase X11 (WM_CLASS)."""
    name = win.get_class_group_name() or win.get_class_instance_name()
    return name.lower() if name else None


def app_classes(win):
    """Los nombres de la clase de la ventana (el grupo y la instancia, que en
    las aplicaciones web de Chromium es propia de cada una)."""
    return {n.lower() for n in (win.get_class_group_name(), win.get_class_instance_name()) if n}


def is_app_window(win):
    """¿Es una ventana normal de una aplicación reconocible?"""
    return win.get_window_type() == Wnck.WindowType.NORMAL and app_key(win)


def matches(key, rule, win, classes=None):
    if rule_class(key, rule) not in (classes or app_classes(win)):
        return False
    title = rule.get("title")
    return not title or title.lower() in (win.get_name() or "").lower()


def find_rule(win, rules):
    """La regla de la ventana, (clave, regla) o None: una por título antes que
    la de toda la aplicación."""
    classes = app_classes(win)
    found = None
    for key, rule in rules.items():
        if matches(key, rule, win, classes):
            if rule.get("title"):
                return key, rule
            found = found or (key, rule)
    return found


def has_title_rules(win, rules):
    classes = app_classes(win)
    return any(r.get("title") and rule_class(k, r) in classes for k, r in rules.items())


class Assign:
    def __init__(self, daemon):
        self.d = daemon
        self.watching = {}      # xid: (ventana, id de name-changed, id del plazo)
        self.guarding = {}      # xid: (ventana, id de workspace-changed, id del plazo)
        load_assign()     # al arrancar, las ventanas fijas de antes pasan a la lista
        daemon.connect("window-closed", lambda _s, win: (self.unwatch(win.get_xid()),
                                                         self.unguard(win.get_xid())))

    def target(self, win, title_only=False):
        """El workspace al que va la ventana, STICKY si va siempre visible, o
        None; y la regla. Siempre visibles, todas las ventanas nuevas de la
        aplicación; a un workspace, normalmente solo la primera (las
        siguientes quedan donde se abran). Marcar o desmarcar "siempre
        visible" en el menú de una ventana no cambia nada aquí: lo que vale
        es la lista. Con title_only, solo una regla por título (que también
        saca de todos los workspaces una ventana que su aplicación dejó
        siempre visible)."""
        features, screen = self.d.features, self.d.screen
        if not features["assign"] or not is_app_window(win):
            return None, None
        if win.is_sticky() and not title_only:
            return None, None
        rules = load_assign()
        found = find_rule(win, rules)
        if found is None or (title_only and not found[1].get("title")):
            return None, None
        key, rule = found
        if rule["workspace"] == STICKY:
            return (None if win.is_sticky() else STICKY), rule
        ws = screen.get_workspace(rule["workspace"])
        if ws is None or (win.get_workspace() == ws and not win.is_sticky()):
            return None, rule
        # la primera ventana de la regla: otra que ya la cumple la deja quieta
        if features["assign-first-only"] and any(
                w != win and is_app_window(w) and find_rule(w, rules) == found
                for w in screen.get_windows()):
            return None, rule
        return ws, rule

    def apply(self, win, title_only=False):
        """Lleva la ventana al workspace de su regla, o la deja siempre
        visible. ¿Hizo algo? Si su aplicación tiene reglas por título que aún
        no cumple, sigue mirando su título un momento."""
        ws, rule = self.target(win, title_only)
        if ws == STICKY:
            win.stick()
            log(_("{app}: opened always visible").format(app=rule_label(rule)))
        elif ws is not None:
            if win.is_sticky():
                win.unstick()
            win.move_to_workspace(ws)
            self.guard(win, ws)
            log(_("{app}: opened on {workspace}").format(app=rule_label(rule),
                                                         workspace=ws.get_name()))
            self.d.keep.hold(win, ws)
        if not title_only and (rule is None or not rule.get("title")):
            self.watch(win)
        return ws is not None

    def watch(self, win):
        """Mira el título de una ventana recién abierta: si en un rato pasa a
        cumplir una regla por título, va a su workspace."""
        xid = win.get_xid()
        if (xid in self.watching or not self.d.features["assign"] or not is_app_window(win)
                or not has_title_rules(win, load_assign())):
            return

        def changed(w):
            if self.apply(w, title_only=True) or self.target(w, title_only=True)[1]:
                self.unwatch(xid)       # ya está donde va (o la regla la deja quieta)

        def expired():
            self.unwatch(xid, timeout=False)
            return GLib.SOURCE_REMOVE
        self.watching[xid] = (win, win.connect("name-changed", changed),
                              GLib.timeout_add_seconds(TITLE_WATCH_SECONDS, expired))

    def guard(self, win, ws):
        """Durante un rato, si la ventana vuelve al workspace activo (xfwm4 la
        trae al pedir ella el foco), se la devuelve a ws. Moverla a otro
        workspace que no sea el activo, o cambiarse a ws, no se deshace."""
        xid = win.get_xid()
        self.unguard(xid)

        def changed(w):
            screen = self.d.screen
            now = w.get_workspace()
            if now is None or now == ws or w.is_sticky():
                return
            if now != screen.get_active_workspace() or ws == screen.get_active_workspace():
                self.unguard(xid)       # la movió alguien a propósito
                return
            w.move_to_workspace(ws)
            log(_("{app}: came back to the current workspace; returned to {workspace}").format(
                app=app_key(w), workspace=ws.get_name()))

        def expired():
            self.unguard(xid, timeout=False)
            return GLib.SOURCE_REMOVE
        self.guarding[xid] = (win, win.connect("workspace-changed", changed),
                              GLib.timeout_add_seconds(GUARD_SECONDS, expired))

    def unguard(self, xid, timeout=True):
        win, handler, timer = self.guarding.pop(xid, (None, 0, 0))
        if win is not None:
            win.disconnect(handler)
            if timeout:
                GLib.source_remove(timer)

    def unwatch(self, xid, timeout=True):
        win, handler, timer = self.watching.pop(xid, (None, 0, 0))
        if win is not None:
            win.disconnect(handler)
            if timeout:
                GLib.source_remove(timer)
