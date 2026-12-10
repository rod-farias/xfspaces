"""Abrir donde se lanzó: si cambias de workspace mientras una aplicación
carga, su ventana se abre en el workspace donde la lanzaste. También lleva
las ventanas nuevas al workspace de su aplicación (Assign)."""
import os
import re
import time

from gi.repository import GLib

from ..i18n import _
from ..util import log
from ..x11 import StartupWatcher, XProperty, desktop_wmclass, process_age
from .assign import app_key, is_app_window

# Al arrancar el daemon (al iniciar sesión), las ventanas ya abiertas de
# procesos más nuevos que esto también se llevan a su workspace.
ASSIGN_STARTUP_SECONDS = 60
# Una ventana que aparece más tarde que esto después de lanzar la aplicación
# ya no se lleva al workspace donde se lanzó.
LAUNCH_MAX_SECONDS = 60
# Programas que lanzan a otros: su nombre no dice de qué aplicación es la ventana.
GENERIC_LAUNCHERS = {"sh", "bash", "dash", "env", "python", "python3", "perl", "java",
                     "flatpak", "snap", "gtk-launch", "exo-open", "xdg-open", "gio",
                     "sudo", "pkexec", "nohup", "setsid"}


def window_names(win):
    names = {win.get_class_group_name(), win.get_class_instance_name()}
    return {n.lower() for n in names if n}


class Launch:
    def __init__(self, daemon):
        self.d = daemon
        self.xprop = XProperty()
        self.used = set()     # cada lanzamiento lleva solo su primera ventana
        # Los avisos de inicio recientes: {id: {"time", "desktop", "names"}}.
        # Dicen cuándo se lanzó cada aplicación (al llegar el aviso) y a veces
        # en qué workspace; y con sus nombres se reconoce la ventana aunque no
        # traiga el identificador (por ejemplo, una ventana nueva de un Thunar
        # abierto).
        self.launches = {}
        StartupWatcher(GLib, self.on_startup)
        daemon.connect("window-opened", lambda _s, win: GLib.idle_add(self.on_new_window, win))
        # al iniciar sesión, las aplicaciones que se abrieron antes que el daemon
        for win in daemon.screen.get_windows():
            age = process_age(win.get_pid()) if win.get_pid() > 0 else None
            if age is not None and age < ASSIGN_STARTUP_SECONDS:
                GLib.idle_add(lambda w: daemon.assign.apply(w) and False, win)

    def on_startup(self, fields):
        now = time.time()
        for sid in [k for k, v in self.launches.items() if v["time"] < now - LAUNCH_MAX_SECONDS]:
            del self.launches[sid]
        sid = fields.get("ID")
        if not sid:
            return
        names = set()
        binary = os.path.basename(fields.get("BIN", ""))
        for value in (fields.get("WMCLASS"), desktop_wmclass(fields.get("APPLICATION_ID", "")),
                      binary if binary.lower() not in GENERIC_LAUNCHERS else None,
                      os.path.basename(fields.get("APPLICATION_ID", "")).removesuffix(".desktop")):
            if value:
                names.add(value.lower())
        desktop = fields.get("DESKTOP", "")
        self.launches[sid] = {"time": now, "names": names,
                              "desktop": int(desktop) if desktop.lstrip("-").isdigit() else None}

    def launch_of(self, win):
        """(clave, hora, workspace o None) del lanzamiento de la ventana, o None.
        Por orden: su identificador de inicio (_NET_STARTUP_ID), si llegó su
        aviso o trae la hora del servidor X en que se lanzó; un aviso reciente
        de su misma aplicación; o cuándo arrancó su proceso."""
        launches = self.launches
        app = win.get_application()
        sid = (self.xprop.text(win.get_xid(), "_NET_STARTUP_ID")
               or (app.get_startup_id() if app else None))
        if sid in launches:
            return ("sid", sid), launches[sid]["time"], launches[sid]["desktop"]
        match = re.search(r"_TIME(\d+)", sid or "")
        if match and int(match.group(1)) > 0:
            ago = ((self.d.time() - int(match.group(1))) & 0xffffffff) / 1000
            return ("sid", sid), time.time() - ago, None
        mine = window_names(win)
        pending = sorted((v["time"], k) for k, v in launches.items()
                         if ("sid", k) not in self.used and v["names"] & mine)
        if pending:
            k = pending[0][1]                   # el más antiguo: uno por ventana
            return ("sid", k), launches[k]["time"], launches[k]["desktop"]
        if win.get_pid() > 0:
            age = process_age(win.get_pid())
            if age is not None:
                return ("pid", win.get_pid()), time.time() - age, None
        return None

    def workspace_of(self, launch):
        """El workspace donde se lanzó: el que dice el aviso de inicio o, si
        no, el que estaba activo a esa hora."""
        _key, when, desktop = launch
        return desktop if desktop is not None and desktop >= 0 \
            else self.d.history.workspace_at(when)

    def pending_on(self, n):
        """¿Hay una aplicación lanzada desde el workspace n que todavía no abre
        su ventana?"""
        now = time.time()
        return any(("sid", sid) not in self.used and v["time"] > now - LAUNCH_MAX_SECONDS
                   and self.workspace_of((None, v["time"], v["desktop"])) == n
                   for sid, v in self.launches.items())

    def apply(self, win, launch):
        if (not self.d.features["launch"] or launch is None or not is_app_window(win)
                or win.is_sticky() or win.get_workspace() is None):
            return
        if time.time() - launch[1] > LAUNCH_MAX_SECONDS:
            return
        n = self.workspace_of(launch)
        ws = self.d.screen.get_workspace(n) if n is not None else None
        if ws is not None and ws != win.get_workspace():
            win.move_to_workspace(ws)
            self.d.assign.guard(win, ws)
            log(_("{app}: opened on {workspace}, where it was launched").format(
                app=app_key(win), workspace=ws.get_name()))
        # aunque ya esté ahí: la aplicación puede moverla sola enseguida
        self.d.keep.hold(win, ws)

    def on_new_window(self, win):
        # el lanzamiento queda usado por su primera ventana, aunque la lleve
        # el workspace de su aplicación: las siguientes se quedan donde estén
        launch = self.launch_of(win) if is_app_window(win) else None
        if launch is not None and launch[0] in self.used:
            launch = None
        elif launch is not None:
            self.used.add(launch[0])
        if not self.d.assign.apply(win):
            self.apply(win, launch)
        return False
