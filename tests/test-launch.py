#!/usr/bin/env python3
"""Prueba "abrir donde se lanzó" con un daemon aislado y ventanas propias.

Lanza una aplicación lenta (abre su ventana a los 2 s) y, mientras carga,
cambia de workspace: la ventana debe abrirse donde se lanzó. También la
lanza desde un .desktop, como un menú (con aviso de inicio): una ventana
nueva de una aplicación ya abierta y sin identificador, y un aviso que pide
otro workspace; y una aplicación que mueve sola su ventana a otro workspace
y pide que se active, como Firefox al restaurar su sesión (vuelve, y tú con
ella), con y sin esa opción. Tu daemon se pausa durante la prueba (también
reacciona a las ventanas de prueba) y vuelve a iniciarse al final. Cambia el workspace activo durante la prueba y lo devuelve
al terminar; no mueve otras ventanas (lo comprueba).
Uso: test-launch.py carpeta-de-trabajo
"""
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Wnck", "3.0")
gi.require_version("GdkX11", "3.0")
from gi.repository import Gdk, GdkX11, Gio, Gtk, Wnck  # noqa: E402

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


# Una aplicación que ya está abierta (con su ventana "primera") y abre otra,
# "segunda", 2 s después de que se la pidan (SIGUSR1), sin identificador de
# inicio: como una ventana nueva de Thunar.
RUNNING_APP = """
import signal, gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib
def show(title):
    w = Gtk.Window(title=title); w.set_wmclass("xfspaces-lenta", "Xfspaces-lenta")
    w.set_default_size(200, 100); w.show_all()
    return False
show("primera")
GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, signal.SIGUSR1,
                     lambda: GLib.timeout_add(2000, show, "segunda") and True)
GLib.timeout_add(15000, Gtk.main_quit)
Gtk.main()
"""


# Como Firefox al restaurar su sesión: abre su ventana a los 2 s, medio segundo
# después la mueve al workspace del argumento y pide que se active.
MOVING_APP = """
import sys, gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk, GLib
w = Gtk.Window(title="se-mueve"); w.set_wmclass("xfspaces-lenta", "Xfspaces-lenta")
w.set_default_size(200, 100)
def show():
    w.show_all(); GLib.timeout_add(500, move); return False
def move():
    w.get_window().move_to_desktop(int(sys.argv[1])); GLib.timeout_add(100, present)
    return False
def present():
    w.present(); return False
GLib.timeout_add(2000, show)
GLib.timeout_add(9000, Gtk.main_quit)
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


def features(**values):
    os.makedirs(env["XFSPACES_CONFIG"], exist_ok=True)
    with open(os.path.join(env["XFSPACES_CONFIG"], "features.json"), "w") as f:
        json.dump(values, f)


def moving_case(desc, keep):
    """La aplicación mueve sola su ventana al otro workspace: con la opción,
    vuelve, y tú sigues donde la lanzaste; sin ella, se queda allá."""
    features(**{"launch-keep": keep})
    pump(0.5)                   # el daemon relee features.json
    start = screen.get_active_workspace()
    other = next(w for w in screen.get_workspaces() if w != start)
    app_env = dict(env, DESKTOP_STARTUP_ID=f"xfspaces-prueba-{os.getpid()}_TIME{server_time()}")
    p = subprocess.Popen([sys.executable, "-c", MOVING_APP, str(other.get_number())],
                         env=app_env, stderr=subprocess.DEVNULL)
    pump(4.5)
    got = mine().get("se-mueve")
    if keep:
        check(f"{desc}: vuelve a {start.get_name()}", got == start.get_name())
        check(f"{desc}: sigues en {start.get_name()}",
              screen.get_active_workspace() == start)
        active = screen.get_active_window()
        check(f"{desc}: queda activa", active is not None and active.get_name() == "se-mueve")
    else:
        check(f"{desc}: se queda en {other.get_name()}", got == other.get_name())
    p.terminate()
    p.wait(10)
    start.activate(server_time())
    pump(0.5)


def menu_case(desc, switch, desktop=None):
    """Lanza desde un .desktop (con aviso de inicio, como un menú) una ventana
    nueva de una aplicación ya abierta. Sin desktop, te cambias de workspace
    mientras carga; con desktop, el aviso pide ese workspace."""
    start = screen.get_active_workspace()
    other = next(w for w in screen.get_workspaces() if w != start)
    running = subprocess.Popen([sys.executable, "-c", RUNNING_APP], env=env,
                               stderr=subprocess.DEVNULL)
    pump(3.0)       # ya abierta: su proceso ya no es nuevo para el daemon
    entry = os.path.join(WORK, "xfspaces-lenta.desktop")
    with open(entry, "w") as f:
        f.write("[Desktop Entry]\nType=Application\nName=Prueba lenta\n"
                f"Exec=kill -USR1 {running.pid}\nStartupNotify=true\n"
                "StartupWMClass=Xfspaces-lenta\n")
    context = Gdk.Display.get_default().get_app_launch_context()
    if desktop is not None:
        context.set_desktop(desktop.get_number())
    Gio.DesktopAppInfo.new_from_filename(entry).launch([], context)
    pump(0.3)
    if switch:
        other.activate(server_time())
    pump(3.0)
    want = desktop or start
    check(f"{desc}: se abre en {want.get_name()}", mine().get("segunda") == want.get_name())
    running.terminate()
    running.wait(5)
    start.activate(server_time())
    pump(0.5)


start = screen.get_active_workspace()
before = where()
# cortada con SIGTERM (timeout), la limpieza corre igual y tu daemon vuelve
signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))
real = [k for k in os.environ if k.startswith("XFSPACES_")] == [] and shutil.which("xfspaces")
real_env = {k: v for k, v in os.environ.items() if not k.startswith("XFSPACES_")}
was_running = real and subprocess.run([real, "status"], env=real_env,
                                      capture_output=True).returncode == 0
if was_running:
    subprocess.run([real, "stop"], env=real_env, capture_output=True)
daemon = subprocess.Popen([sys.executable, os.path.join(ROOT, "bin", "xfspaces"), "daemon"], env=env,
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

    menu_case("Desde un menú, ya abierta y sin identificador, con cambio de workspace", True)
    menu_case("Desde un menú, con el workspace en el aviso de inicio", False,
              desktop=next(w for w in screen.get_workspaces()
                           if w != screen.get_active_workspace()))
    moving_case("Se mueve sola a otro workspace", True)
    moving_case("Se mueve sola, con la opción desactivada", False)
finally:
    daemon.terminate()
    daemon.wait(5)
    if was_running:
        subprocess.run([real, "start"], env=real_env, capture_output=True)
    if screen.get_active_workspace() != start:
        start.activate(server_time())
        pump(0.5)
    after = where()
    moved = {hex(k): (before[k], after.get(k)) for k in before if after.get(k) != before[k]}
    check("Ninguna otra ventana cambió de workspace", not moved)
    check("El workspace activo vuelve a ser el de antes",
          screen.get_active_workspace() == start)
    if was_running:
        check("Tu daemon volvió a iniciarse", subprocess.run(
            [real, "status"], env=real_env, capture_output=True).returncode == 0)
sys.exit(1 if fails else 0)
