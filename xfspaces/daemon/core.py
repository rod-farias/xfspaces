"""El Daemon: la pantalla de libwnck, las características y el bucle principal."""
import os
import signal

from gi.repository import Gio, GLib, Gtk, Wnck

from ..describe import describe_auto, describe_icons, describe_wallpaper
from ..i18n import _
from ..icons import DesktopIcons
from ..paths import (AUTO_RUNTIME, CONFIG_DIR, FAKE_ACTIVE, NAMES_FILE, PID_FILE, PREVIOUS_FILE,
                     RENUMBER_FILE)
from ..process import running_pid
from ..renumber import renumber_resume
from ..settings import load_features
from ..util import log, read_json, remove_file, write_json
from ..wallpaper import WallpaperGuard
from ..x11 import X11
from .actions import Actions
from .assign import Assign
from .auto import Auto
from .focus import Focus
from .fullscreen import Fullscreen
from .history import History
from .keep import Keep
from .launch import Launch
from .osd import Osd


class Daemon:
    def __init__(self, pid):
        # Antes de anunciarse (el PID): un stop o un toggle justo después de
        # start ya termina con la limpieza de run().
        self.quitting = False
        self._catch_signals()
        with open(PID_FILE, "w") as f:
            f.write(str(pid))
        self.screen = Wnck.Screen.get_default()
        self.screen.force_update()
        self.x11 = X11(self.screen)
        if read_json(RENUMBER_FILE).get("mapping"):
            renumber_resume(self.x11)       # un cambio de numeración que quedó a medias
            self.screen.force_update()
        self.features = load_features()

        # En este orden reaccionan a una misma señal.
        self.publish_names()
        self.connect("workspace-created", self.publish_names)
        self.connect("workspace-destroyed", self.publish_names)
        self.keep = Keep(self)
        self.assign = Assign(self)
        self.history = History(self)
        self.focus = Focus(self)
        self.osd = Osd(self)
        self.fullscreen = Fullscreen(self)
        self.launch = Launch(self)
        self.wallpaper = WallpaperGuard(Gio, GLib, self.active_workspace)
        self.wallpaper.set_enabled(self.features["wallpaper"])
        self.icons = DesktopIcons()
        self._watch_icons()
        self.auto = Auto(self)
        self.actions = Actions(self)
        self._watch_config()

    # ------------------------------------------------------------ pantalla
    def connect(self, signal_name, handler):
        """Conecta una señal de la pantalla de libwnck."""
        self.screen.connect(signal_name, handler)

    def active_workspace(self):
        """El número del workspace activo, o None."""
        if FAKE_ACTIVE:
            try:
                with open(FAKE_ACTIVE) as f:
                    return int(f.read().strip())
            except (OSError, ValueError):
                return None
        ws = self.screen.get_active_workspace()
        return ws.get_number() if ws else None

    def time(self):
        """La hora del servidor X: xfwm4 la usa para el foco."""
        return self.x11.time()

    def publish_names(self, *_):
        """Publica los nombres de los workspaces para los comandos (NAMES_FILE)."""
        names = [w.get_name() for w in self.screen.get_workspaces()]
        write_json(NAMES_FILE, {"names": names})
        for w in self.screen.get_workspaces():
            if not getattr(w, "_xfspaces_watched", False):
                w.connect("name-changed", self.publish_names)
                w._xfspaces_watched = True

    # ------------------------------------------------------------ íconos por workspace
    def set_icons(self, enabled):
        icons = self.icons
        if enabled and not icons.enabled:
            icons.enable(self.active_workspace())
            icons.adopt_orphans(self.screen.get_workspace_count())
        elif not enabled and (icons.enabled or icons.in_use()):
            icons.disable()

    def _watch_icons(self):
        self.set_icons(self.features["icons"])
        self.connect("active-workspace-changed",
                     lambda *_: self.icons.switch(self.active_workspace()))
        self.connect("workspace-destroyed",
                     lambda *_: self.icons.adopt_orphans(self.screen.get_workspace_count()))
        if FAKE_ACTIVE:   # pruebas: cambiar ese archivo equivale a cambiar de workspace
            self._fake_monitor = Gio.File.new_for_path(FAKE_ACTIVE).monitor_file(
                Gio.FileMonitorFlags.WATCH_MOVES, None)
            self._fake_monitor.connect(
                "changed", lambda *_: self.icons.switch(self.active_workspace()))

    # ------------------------------------------------------------ cambios de configuración
    def reload_features(self):
        new = load_features()
        if new == self.features:
            return False
        for name in new:
            if new[name] != self.features[name]:
                log("{name}: {state}".format(name=name,
                                             state=_("on") if new[name] else _("off")))
        self.features.update(new)
        self.wallpaper.set_enabled(self.features["wallpaper"])
        self.set_icons(self.features["icons"])
        self.auto.publish()
        self.auto.changed()
        self.actions.apply()
        self.actions.reload()       # los workspaces automáticos cambian cuáles tienen acciones
        return False

    def _auto_reloaded(self):
        self.auto.publish()
        self.auto.check()
        self.actions.reload()
        return False

    def _watch_config(self):
        os.makedirs(CONFIG_DIR, exist_ok=True)
        self._config_monitor = Gio.File.new_for_path(CONFIG_DIR).monitor_directory(
            Gio.FileMonitorFlags.WATCH_MOVES, None)
        self._config_monitor.connect("changed", self._on_config_event)

    def _on_config_event(self, _mon, file, other, _event):
        names = {f.get_basename() for f in (file, other) if f is not None}
        if "features.json" in names:
            GLib.timeout_add(100, self.reload_features)
        if "auto.json" in names and self.features["auto"]:
            GLib.timeout_add(100, self._auto_reloaded)
        if "actions.json" in names:
            GLib.timeout_add(100, self.actions.reload)
        if "wallpaper.json" in names and self.features["wallpaper"]:
            log(_("per-workspace wallpapers: {mode}").format(mode=describe_wallpaper()))

    # ------------------------------------------------------------ bucle principal
    def _catch_signals(self):
        """SIGTERM, SIGINT y SIGHUP (al cerrar la sesión) terminan el bucle
        principal, para limpiar al salir. Si llegan antes de que empiece (o
        mientras un paso de la renumeración procesa eventos), run() no entra."""
        def quit_(*_):
            self.quitting = True
            if Gtk.main_level() > 0:
                Gtk.main_quit()
            return GLib.SOURCE_REMOVE

        try:
            import gi
            gi.require_version("GLibUnix", "2.0")
            from gi.repository import GLibUnix
            signal_add = GLibUnix.signal_add
        except (ImportError, ValueError):
            signal_add = GLib.unix_signal_add
        for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
            signal_add(GLib.PRIORITY_DEFAULT, sig, quit_)

    def run(self):
        f = self.features
        log(_("started (application workspaces: {assign}, open where launched: {launch}, "
              "wallpapers: {wallpaper}, icons: {icons}, automatic workspaces: {auto})").format(
            assign=_("yes") if f["assign"] else _("no"),
            launch=_("yes") if f["launch"] else _("no"),
            wallpaper=describe_wallpaper(), icons=describe_icons(), auto=describe_auto(f)))
        try:
            if not self.quitting:
                Gtk.main()
        finally:
            try:
                self.actions.undo()         # al pausar xfspaces, todo vuelve a como estaba
            except Exception as e:          # al cerrar la sesión puede no haber X ni D-Bus
                log(str(e))
            if running_pid() in (None, os.getpid()):
                for path in (PID_FILE, NAMES_FILE, PREVIOUS_FILE, AUTO_RUNTIME):
                    remove_file(path)
            log(_("stopped"))
        return 0
