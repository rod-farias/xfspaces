#!/usr/bin/env python3
"""Prueba "abrir donde se lanzó" con un daemon aislado y ventanas propias.

Lanza una aplicación lenta (abre su ventana a los 2 s) y, mientras carga,
cambia de workspace: la ventana debe abrirse donde se lanzó. Cambia el
workspace activo durante la prueba y lo devuelve al terminar; no mueve otras
ventanas (lo comprueba).
Uso: test-launch.py carpeta-de-trabajo
"""
import os
import subprocess
import sys
import tempfile
import time

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Wnck", "3.0")
gi.require_version("GdkX11", "3.0")
from gi.repository import GdkX11, Gtk, Wnck  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix="xfspaces-launch-")
os.makedirs(os.path.join(WORK, "Escritorio"), exist_ok=True)
env = dict(os.environ, XFSPACES_CONFIG=os.path.join(WORK, "cfg"),
           XFSPACES_STATE=os.path.join(WORK, "state"), XFSPACES_PIDFILE=os.path.join(WORK, "x.pid"),
           XFSPACES_DESKTOP=os.path.join(WORK, "Escritorio"),
           XFSPACES_DESKTOPS=os.path.join(WORK, "desktops"),
           XFSPACES_DATA=os.path.join(WORK, "data"))
env.pop("DESKTOP_STARTUP_ID", None)
CLASS = "Xfspaces-lenta"

# La aplicación de prueba: abre una ventana a los 2 s y, si se pide, otra a
# los 3,5 s (como un Ctrl+N después de cambiarse de workspace).
APP = """
import sys, gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib
def show(title):
    w = Gtk.Window(title=title); w.set_wmclass("xfspaces-lenta", "Xfspaces-lenta")
    w.set_default_size(200, 100); w.show_all()
    return False
GLib.timeout_add(2000, show, "primera")
if sys.argv[1:] == ["dos"]:
    GLib.timeout_add(5000, show, "segunda")
GLib.timeout_add(7000, Gtk.main_quit)
Gtk.main()
"""


def pump(seconds):
    end = time.time() + seconds
    while time.time() < end:
        while Gtk.events_pending():
            Gtk.main_iteration()
        time.sleep(0.02)


invisible = Gtk.Invisible()
invisible.realize()


def server_time():
    return GdkX11.x11_get_server_time(invisible.get_window())


screen = Wnck.Screen.get_default()
screen.force_update()


def where():
    screen.force_update()
    return {w.get_xid(): (w.get_workspace().get_name() if w.get_workspace() else None)
            for w in screen.get_windows()}


def mine():
    screen.force_update()
    return {w.get_name(): w.get_workspace().get_name() for w in screen.get_windows()
            if w.get_class_group_name() == CLASS and w.get_workspace()}


fails = 0


def check(desc, ok):
    global fails
    print(f"  {'PASS' if ok else 'FAIL'}  {desc}")
    fails += not ok


def launch(startup_id, two=False):
    app_env = dict(env)
    if startup_id:
        app_env["DESKTOP_STARTUP_ID"] = f"xfspaces-prueba-{os.getpid()}_TIME{server_time()}"
    return subprocess.Popen([sys.executable, "-c", APP] + (["dos"] if two else []),
                            env=app_env, stderr=subprocess.DEVNULL)


def case(desc, startup_id, switch):
    start = screen.get_active_workspace()
    other = next(w for w in screen.get_workspaces() if w != start)
    p = launch(startup_id)
    pump(0.3)
    if switch:
        other.activate(server_time())
    pump(3.0)
    check(f"{desc}: se abre en {start.get_name()}", mine().get("primera") == start.get_name())
    p.wait(10)
    start.activate(server_time())
    pump(0.5)


start = screen.get_active_workspace()
before = where()
daemon = subprocess.Popen([sys.executable, os.path.join(ROOT, "xfspaces"), "daemon"], env=env,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    pump(2.0)
    case("Con identificador de inicio y cambio de workspace", True, True)
    case("Solo con la hora del proceso y cambio de workspace", False, True)
    case("Sin cambiar de workspace", True, False)

    # La segunda ventana del mismo lanzamiento se queda donde estás.
    here = screen.get_active_workspace()
    other = next(w for w in screen.get_workspaces() if w != here)
    p = launch(True, two=True)
    pump(3.0)
    other.activate(server_time())
    pump(3.5)
    got = mine()
    check("La primera ventana se abre donde se lanzó", got.get("primera") == here.get_name())
    check("La segunda, abierta después de cambiarse, se queda donde estás",
          got.get("segunda") == other.get_name())
    p.wait(10)
finally:
    daemon.terminate()
    daemon.wait(5)
    if screen.get_active_workspace() != start:
        start.activate(server_time())
        pump(0.5)
    after = where()
    moved = {hex(k): (before[k], after.get(k)) for k in before if after.get(k) != before[k]}
    check("Ninguna otra ventana cambió de workspace", not moved)
    check("El workspace activo vuelve a ser el de antes",
          screen.get_active_workspace() == start)
sys.exit(1 if fails else 0)
