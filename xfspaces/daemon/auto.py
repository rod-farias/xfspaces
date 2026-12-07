"""Workspaces automáticos.

Los workspaces después de los fijos se crean con el "+" del selector (o
xfspaces new) y se quitan cuando quedan vacíos al final y no estás en ellos
(después de un momento). No hay uno vacío de reserva: los atajos de XFCE
(siguiente, anterior) pasarían por él.

Solo se agrega y se quita al final: los fondos, los íconos y las asignaciones
van por número, y así nunca cambia el de ninguno.
"""
from gi.repository import GLib

from ..i18n import _
from ..paths import AUTO_RUNTIME
from ..settings import auto_name, load_auto, save_auto
from ..util import log, remove_file
from ..x11 import window_on
from ..xfconf import set_workspace_name

# Un workspace que queda vacío se quita después de este tiempo (al arrastrar
# una ventana de uno a otro, o mientras una aplicación cierra una ventana y
# abre otra, parece vacío un instante).
AUTO_REMOVE_SECONDS = 3


class Auto:
    def __init__(self, daemon):
        self.d = daemon
        self.timer = None
        self.pending = False
        for win in daemon.screen.get_windows():
            self.watch(win)
        daemon.connect("window-opened", lambda _s, win: (self.watch(win), self.changed()))
        daemon.connect("window-closed", self.changed)
        daemon.connect("active-workspace-changed", self.changed)
        daemon.connect("workspace-created", self.name_new)
        daemon.connect("workspace-destroyed", self.changed)
        self.publish()
        self.changed()

    def fixed(self):
        """Cuántos workspaces son fijos. La primera vez, los que hay."""
        conf = load_auto()
        if conf["fixed"] is None:
            conf["fixed"] = max(1, self.d.screen.get_workspace_count())
            save_auto(conf)
        return conf["fixed"]

    def publish(self):
        """Anota cuántos son fijos para el plugin del panel (o que están apagados)."""
        if self.d.features["auto"]:
            with open(AUTO_RUNTIME, "w") as f:
                f.write(f"{self.fixed()}\n")
        else:
            remove_file(AUTO_RUNTIME)

    def occupied(self, n):
        """¿Se usa el workspace n? Si tiene ventanas (también minimizadas; no
        las siempre visibles), íconos propios o una aplicación lanzada desde
        él que todavía no abre su ventana. (Estar en él no basta: uno nuevo
        sigue vacío mientras lo miras, y se quita al salir de él.)"""
        screen = self.d.screen
        ws = screen.get_workspace(n)
        if ws is None:
            return False
        return (any(window_on(win, ws) for win in screen.get_windows())
                or self.d.icons.has_icons(n) or self.d.launch.pending_on(n))

    def target(self):
        """Cuántos workspaces debería haber: los fijos o hasta el último
        ocupado; y nunca menos que hasta el que estás viendo. No hay uno vacío
        de reserva: el "+" del selector (o xfspaces new) crea uno cuando hace
        falta, así los atajos de XFCE no pasan por un workspace vacío."""
        count = self.d.screen.get_workspace_count()
        last = max((n for n in range(count) if self.occupied(n)), default=-1)
        active = self.d.active_workspace()
        return max(self.fixed(), last + 1, (active if active is not None else 0) + 1)

    def _set_count(self, n, reason):
        screen = self.d.screen
        log(reason.format(old=screen.get_workspace_count(), new=n))
        screen.change_workspace_count(n)

    def check(self):
        self.pending = False
        if not self.d.features["auto"]:
            return False
        count, target = self.d.screen.get_workspace_count(), self.target()
        if target > count:
            # al instante (por ejemplo, si se agregan fijos)
            self._set_count(target, _("automatic workspaces: {old} → {new}"))
        elif target < count and self.timer is None:
            self.timer = GLib.timeout_add_seconds(AUTO_REMOVE_SECONDS, self._remove_empty)
        return False

    def _remove_empty(self):
        self.timer = None
        if self.d.features["auto"]:
            target = self.target()
            if target < self.d.screen.get_workspace_count():
                self._set_count(target,
                                _("automatic workspaces: {old} → {new} (empty ones removed)"))
        return False

    def changed(self, *_):
        """Cambió algo que puede ocupar o vaciar un workspace: se revisa
        cuando el ciclo quede libre (una sola vez por tanda de cambios)."""
        if self.d.features["auto"] and not self.pending:
            self.pending = True
            GLib.idle_add(self.check)

    def name_new(self, _screen, ws):
        """Un workspace nuevo de los automáticos se llama con el prefijo
        elegido y su número (AUTO4, o solo 4), no "Área de trabajo N". Se
        escribe en la lista de nombres de xfwm4 (xfconf), solo su entrada:
        renombrarlo con libwnck reescribe la lista
        entera desde su copia, que puede estar atrasada y revertir el nombre
        de otro. Un momento después de crearse, porque xfwm4 le pone el de su
        lista (que guarda los de workspaces ya quitados), y se comprueba otra
        vez."""
        n = ws.get_number()

        def rename(tries):
            if (not self.d.features["auto"] or n < self.fixed()
                    or n >= self.d.screen.get_workspace_count()):
                return False
            set_workspace_name(n, auto_name(n))
            if tries > 1:
                GLib.timeout_add(400, rename, tries - 1)
            return False

        GLib.timeout_add(300, rename, 3)
        self.changed()

    def watch(self, win):
        win.connect("workspace-changed", self.changed)
        win.connect("state-changed", self.changed)       # fijar o desfijar
