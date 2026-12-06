"""Fondos por workspace: el guardián que decide dónde se aplica cada fondo
puesto por un servicio externo."""
import hashlib
import os
import re
import shutil
import time

from .describe import describe_wallpaper
from .i18n import _
from .paths import DATA_DIR, DESKTOP_CHANNEL, TURN_FILE
from .settings import WALLPAPER_MODES, load_wallpaper
from .util import log, read_json, write_json
from .xfconf import XF_IFACE, XF_NAME, XF_PATH

KEY_RE = re.compile(r"^/backdrop/screen\d+/monitor[^/]+/workspace(\d+)/last-image$")
QUIET_MS = 800        # una ráfaga de cambios termina tras este silencio


def ws_of(prop):
    return int(KEY_RE.match(prop).group(1))


class WallpaperGuard:
    """Decide en qué workspaces se aplica cada fondo puesto por un servicio externo.

    Un cambio que toca UN solo workspace es deliberado (diálogo de Escritorio,
    rotación propia de xfdesktop) y se respeta siempre. Un cambio que toca
    VARIOS workspaces en ráfaga viene de un servicio externo: se aplica solo en
    los workspaces que corresponden según el modo, y en el resto se deshace.

    Muchos servicios borran la imagen anterior al poner una nueva. Por eso cada
    imagen en uso se copia a DATA_DIR. xfconf sigue apuntando a la ruta original
    mientras exista (la rotación de xfdesktop usa la carpeta de la imagen
    actual); si se borra, las claves que la usaban pasan a su copia.
    """

    def __init__(self, gio, glib, active_workspace):
        self.Gio, self.GLib = gio, glib
        self.active_workspace = active_workspace
        self.bus = gio.bus_get_sync(gio.BusType.SESSION, None)
        self.enabled = False
        self._reset()
        self.bus.signal_subscribe(XF_NAME, XF_IFACE, "PropertyChanged", XF_PATH, None,
                                  gio.DBusSignalFlags.NONE, self._on_signal)

    def _reset(self):
        self.current = {}    # clave -> valor vigente en xfconf
        self.approved = {}   # clave -> último valor aceptado
        self.own = {}        # clave -> valores escritos por nosotros, aún sin eco
        self.burst = None
        for mon in getattr(self, "monitors", {}).values():
            mon.cancel()
        self.copies = {}     # ruta original -> ruta de su copia
        self.monitors = {}   # ruta original -> Gio.FileMonitor

    # ------------------------------------------------------------ activar
    def set_enabled(self, enabled):
        if enabled == self.enabled:
            return
        self.enabled = enabled
        self._reset()
        if not enabled:
            log(_("per-workspace wallpapers: off"))
            return
        for prop, value in self._get_all().items():
            if KEY_RE.match(prop) and isinstance(value, str):
                self.current[prop] = self.approved[prop] = value
        if self._get("/backdrop/single-workspace-mode") is not False:
            # Con "Aplicar a todos los espacios de trabajo", xfdesktop usa un solo fondo.
            self._call("SetProperty", self.GLib.Variant(
                "(ssv)", (DESKTOP_CHANNEL, "/backdrop/single-workspace-mode",
                          self.GLib.Variant("b", False))))
            log(_("unchecked 'Apply to all workspaces' in Desktop settings"))
        for value in set(self.approved.values()):
            self._backup(value)
        self._repair()
        log(_("per-workspace wallpapers: {mode} ({n} keys)").format(
            mode=describe_wallpaper(), n=len(self.approved)))

    # ------------------------------------------------------------ xfconf
    def _call(self, method, args, reply=None):
        return self.bus.call_sync(XF_NAME, XF_PATH, XF_IFACE, method, args, reply,
                                  self.Gio.DBusCallFlags.NONE, 2000, None)

    def _get_all(self):
        try:
            res = self._call("GetAllProperties",
                             self.GLib.Variant("(ss)", (DESKTOP_CHANNEL, "/backdrop")),
                             self.GLib.VariantType("(a{sv})"))
            return res.unpack()[0]
        except self.GLib.Error:
            return {}

    def _get(self, prop):
        try:
            return self._call("GetProperty", self.GLib.Variant("(ss)", (DESKTOP_CHANNEL, prop)),
                              self.GLib.VariantType("(v)")).unpack()[0]
        except self.GLib.Error:
            return None

    def _set(self, prop, value):
        self.own.setdefault(prop, []).append(value)
        self._call("SetProperty", self.GLib.Variant(
            "(ssv)", (DESKTOP_CHANNEL, prop, self.GLib.Variant("s", value))))

    # ------------------------------------------------------------ política
    def _choose_accepted(self):
        conf = load_wallpaper()
        everyone = sorted({ws_of(p) for p in self.current})
        mode = conf["mode"]
        if mode == "per-workspace":
            return set(everyone) - set(conf["fixed"]), mode
        if mode == "visible":
            ws = self.active_workspace()
            return ({ws} if ws is not None else set()), mode
        order = conf["interleave"] or everyone
        if not order:
            return set(), mode
        state = read_json(TURN_FILE)
        turn = int(state.get("turn", 0)) % len(order)
        write_json(TURN_FILE, {"turn": (turn + 1) % len(order)})
        return {order[turn]}, mode

    # ------------------------------------------------------------ ráfagas
    def _on_signal(self, _conn, _sender, _path, _iface, _signal, params):
        channel, prop, value = params.unpack()
        if channel == DESKTOP_CHANNEL and self.enabled:
            self.on_changed(prop, value)

    def on_changed(self, prop, value):
        m = KEY_RE.match(prop)
        if not m or not isinstance(value, str):
            return
        self.current[prop] = value
        pending = self.own.get(prop)
        if pending and pending[0] == value:
            pending.pop(0)          # eco de nuestra propia escritura
            return
        if self.burst is None:
            self.burst = {"workspaces": set(), "props": {}, "accepted": None,
                          "timer": 0, "start": time.monotonic()}
        b = self.burst
        b["workspaces"].add(int(m.group(1)))
        b["props"][prop] = value
        if b["accepted"] is None and len(b["workspaces"]) > 1:
            b["accepted"], mode = self._choose_accepted()
            log(_("external wallpaper ({mode}): applied on workspaces {list}").format(
                mode=WALLPAPER_MODES[mode], list=sorted(b["accepted"])))
        if b["accepted"] is not None:
            self._enforce(b["props"], b["accepted"])
        if b["timer"]:
            self.GLib.source_remove(b["timer"])
        b["timer"] = self.GLib.timeout_add(QUIET_MS, self._close_burst)

    def _enforce(self, props, accepted):
        for prop in props:
            want = self._resolve(self.approved.get(prop))
            if want is not None:
                self.approved[prop] = want
            if ws_of(prop) not in accepted and want is not None and self.current.get(prop) != want:
                self._set(prop, want)

    def _close_burst(self):
        b, self.burst = self.burst, None
        external = b["accepted"] is not None
        accepted = set()
        for prop, value in b["props"].items():
            if (not external or ws_of(prop) in b["accepted"]) and value:
                self.approved[prop] = value
                accepted.add(ws_of(prop))
                self._backup(value)
        msg = (_("external burst: accepted on {accepted}, undone on {undone}") if external
               else _("deliberate burst: accepted on {accepted}, undone on {undone}"))
        log(msg.format(accepted=sorted(accepted), undone=sorted(b["workspaces"] - accepted)))
        self._repair()
        return self.GLib.SOURCE_REMOVE

    # ------------------------------------------------------------ copias de respaldo
    @staticmethod
    def _copy_name(path):
        ext = os.path.splitext(path)[1].lower() or ".img"
        return os.path.join(DATA_DIR, hashlib.sha1(path.encode()).hexdigest()[:16] + ext)

    def _backup(self, path):
        if not path or path in self.copies:
            return
        if os.path.dirname(path) == DATA_DIR:
            self.copies[path] = path        # ya es una copia nuestra
            return
        copy = self._copy_name(path)
        if os.path.isfile(path) and not os.path.isfile(copy):
            os.makedirs(DATA_DIR, exist_ok=True)
            try:
                shutil.copyfile(path, copy + ".tmp")
                os.replace(copy + ".tmp", copy)
            except OSError as e:
                log(_("could not copy {path}: {error}").format(path=path, error=e))
                return
        if not os.path.isfile(copy):
            return
        self.copies[path] = copy
        mon = self.Gio.File.new_for_path(path).monitor_file(
            self.Gio.FileMonitorFlags.WATCH_MOVES, None)
        mon.connect("changed", self._on_file_event, path)
        self.monitors[path] = mon

    def _on_file_event(self, _mon, _file, _other, event, path):
        E = self.Gio.FileMonitorEvent
        if event in (E.DELETED, E.MOVED_OUT, E.RENAMED) and self.burst is None and self.enabled:
            self._repair()                  # durante una ráfaga se repara al cerrarla

    def _resolve(self, path):
        if path and not os.path.exists(path) and os.path.isfile(self.copies.get(path, "")):
            return self.copies[path]
        return path

    def _repair(self):
        for prop, value in list(self.current.items()):
            fixed = self._resolve(value)
            if fixed != value:
                log(_("{name} no longer exists; ws{n} uses its copy").format(
                    name=os.path.basename(value), n=ws_of(prop)))
                self._set(prop, fixed)
                self.current[prop] = fixed
                if self.approved.get(prop) == value:
                    self.approved[prop] = fixed
                self._backup(fixed)
        self._cleanup()

    def _cleanup(self):
        in_use = set(self.approved.values()) | set(self.current.values())
        for path in list(self.copies):
            if path not in in_use:
                self.copies.pop(path)
                mon = self.monitors.pop(path, None)
                if mon:
                    mon.cancel()
        keep = set(self.copies.values()) | in_use
        if os.path.isdir(DATA_DIR):
            for name in os.listdir(DATA_DIR):
                f = os.path.join(DATA_DIR, name)
                if f not in keep:
                    try:
                        os.remove(f)
                    except OSError:
                        pass
