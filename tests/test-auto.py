#!/usr/bin/env python3
"""Prueba los workspaces automáticos en el escritorio real.

Usa un daemon aislado (configuración, PID y carpetas propias) con solo los
workspaces automáticos activos, y los workspaces que hay como fijos. Agrega y
quita workspaces al final; al terminar deja la cantidad de workspaces, sus
nombres y el workspace activo como estaban. Las ventanas de prueba se
identifican por su XID.
Uso: test-auto.py carpeta-de-trabajo
"""
import json
import os
import subprocess
import sys
import time

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkX11", "3.0")
gi.require_version("Wnck", "3.0")
from gi.repository import GdkX11, Gtk, Wnck  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROG = os.path.join(ROOT, "xfspaces")
WORK = os.path.abspath(sys.argv[1])
CFG = os.path.join(WORK, "cfg")
os.makedirs(CFG, exist_ok=True)
REMOVE_WAIT = 3 + 1.5           # AUTO_REMOVE_SECONDS y un margen

screen = Wnck.Screen.get_default()
invisible = Gtk.Invisible()
invisible.realize()
fails = 0


def pump(seconds=0.0):
    end = time.time() + seconds
    while True:
        while Gtk.events_pending():
            Gtk.main_iteration()
        if time.time() >= end:
            break
        time.sleep(0.02)
    screen.force_update()


def count():
    pump()
    return screen.get_workspace_count()


def wait_count(n, seconds):
    end = time.time() + seconds
    while time.time() < end and count() != n:
        time.sleep(0.05)
    return count()


def stamp():
    return GdkX11.x11_get_server_time(invisible.get_window())


def go(n):
    screen.get_workspace(n).activate(stamp())
    pump(0.6)


def xfconf(*args):
    return subprocess.run(["xfconf-query", "-c", "xfwm4", *args],
                          capture_output=True, text=True).stdout


def check(what, ok, detail=""):
    global fails
    print(("ok   " if ok else "FAIL ") + what + (f" ({detail})" if detail and not ok else ""))
    fails += not ok


def test_window(title):
    win = Gtk.Window(title=title)
    win.set_default_size(240, 160)
    win.show_all()
    pump(1.2)
    return win, Wnck.Window.get(win.get_window().get_xid())


# lo que hay que dejar igual
pump()
start_count = screen.get_workspace_count()
start_active = screen.get_active_workspace().get_number()
start_names = xfconf("-p", "/general/workspace_names")
fixed = start_count
with open(os.path.join(CFG, "features.json"), "w") as f:
    json.dump({"assign": False, "launch": False, "wallpaper": False, "icons": False,
               "auto": True}, f)
with open(os.path.join(CFG, "auto.json"), "w") as f:
    json.dump({"fixed": fixed}, f)
env = dict(os.environ, XFSPACES_CONFIG=CFG, XFSPACES_STATE=os.path.join(WORK, "state"),
           XFSPACES_DATA=os.path.join(WORK, "data"), XFSPACES_PIDFILE=os.path.join(WORK, "x.pid"),
           XFSPACES_DESKTOP=os.path.join(WORK, "Escritorio"),
           XFSPACES_DESKTOPS=os.path.join(WORK, "desktops"), LANGUAGE="en")
daemon = subprocess.Popen([sys.executable, PROG, "daemon"], env=env,
                          stdout=subprocess.DEVNULL, stderr=open(os.path.join(WORK, "log"), "w"))
windows = []
try:
    spare = fixed                   # índice del vacío
    n = wait_count(fixed + 1, 4)
    check("al activarlos aparece un vacío al final", n == fixed + 1, f"{n}")
    end = time.time() + 1.5         # el daemon lo nombra un momento después
    while time.time() < end and screen.get_workspace(spare).get_name() != str(spare + 1):
        pump(0.1)
    pump(1.0)                       # y sigue así (xfwm4 no lo pisa)
    check("el vacío se llama con su número",
          screen.get_workspace(spare).get_name() == str(spare + 1),
          screen.get_workspace(spare).get_name())
    with open(os.path.join(WORK, "x-auto")) as f:
        check("el daemon publica cuántos son fijos", f.read().strip() == str(fixed))

    win, wwin = test_window("xfspaces-auto-test-1")
    windows.append(win)
    wwin.move_to_workspace(screen.get_workspace(spare))
    n = wait_count(fixed + 2, 2)
    check("una ventana en el vacío: aparece otro al instante", n == fixed + 2, f"{n}")
    pump(2.0)
    got = [screen.get_workspace(i).get_name() for i in (spare, spare + 1)]
    check("el ocupado conserva su nombre y el nuevo se llama con su número",
          got == [str(spare + 1), str(spare + 2)], f"{got}")

    wwin.pin()
    pump(0.3)
    n = wait_count(fixed + 1, REMOVE_WAIT)
    check("fijada (en todos) ya no ocupa: se quita el que sobra", n == fixed + 1, f"{n}")
    wwin.unpin()
    pump(0.5)

    wwin.move_to_workspace(screen.get_workspace(spare))
    wait_count(fixed + 2, 2)
    wwin.minimize()
    pump(REMOVE_WAIT)
    check("minimizada sigue ocupando", count() == fixed + 2, f"{count()}")

    go(spare + 1)                   # al vacío nuevo
    check("estar en el vacío no agrega otro", wait_count(fixed + 2, 1.5) == fixed + 2,
          f"{count()}")
    win.destroy()
    windows.remove(win)
    pump(REMOVE_WAIT)
    check("mientras lo miras no se quita", count() == fixed + 2, f"{count()}")
    go(start_active)
    n = wait_count(fixed + 1, REMOVE_WAIT)
    check("al salir, se quita el que sobra", n == fixed + 1, f"{n}")

    # uno vacío en medio se queda mientras haya uno ocupado después
    w1, ww1 = test_window("xfspaces-auto-test-2")
    w2, ww2 = test_window("xfspaces-auto-test-3")
    windows += [w1, w2]
    ww1.move_to_workspace(screen.get_workspace(spare))
    wait_count(fixed + 2, 2)
    ww2.move_to_workspace(screen.get_workspace(spare + 1))
    n = wait_count(fixed + 3, 2)
    check("dos ocupados: siempre uno vacío al final", n == fixed + 3, f"{n}")
    w1.destroy()
    windows.remove(w1)
    pump(REMOVE_WAIT)
    check("el vacío del medio se queda", count() == fixed + 3, f"{count()}")
    w2.destroy()
    windows.remove(w2)
    n = wait_count(fixed + 1, REMOVE_WAIT)
    check("vaciados los dos, queda uno solo al final", n == fixed + 1, f"{n}")

    r = subprocess.run([sys.executable, PROG, "new"], env=env, capture_output=True, text=True)
    pump(0.8)
    check("xfspaces new va al vacío sin agregar otro",
          screen.get_active_workspace().get_number() == spare and count() == fixed + 1,
          f"activo={screen.get_active_workspace().get_number()} n={count()} {r.stderr}")
    go(start_active)

    w3, ww3 = test_window("xfspaces-auto-test-4")
    windows.append(w3)
    ww3.activate(stamp())
    pump(0.5)
    r = subprocess.run([sys.executable, PROG, "new", "--move"], env=env, capture_output=True,
                       text=True)
    n = wait_count(fixed + 2, 2)
    pump(0.5)
    check("xfspaces new --move lleva la ventana activa al vacío y va con ella",
          ww3.get_workspace().get_number() == spare
          and screen.get_active_workspace().get_number() == spare and n == fixed + 2,
          f"ventana={ww3.get_workspace().get_number()} "
          f"activo={screen.get_active_workspace().get_number()} n={n} {r.stderr}")
    go(start_active)
finally:
    for w in windows:
        w.destroy()
    daemon.terminate()
    daemon.wait(5)
    pump(0.3)
    if count() != start_count:
        screen.change_workspace_count(start_count)
        wait_count(start_count, 3)
    if xfconf("-p", "/general/workspace_names") != start_names:
        names = [ln for ln in start_names.splitlines()[2:] if ln.strip()]
        args = []
        for name in names:
            args += ["-t", "string", "-s", name]
        xfconf("-p", "/general/workspace_names", *args)
    go(start_active)
check("la cantidad de workspaces quedó como estaba", count() == start_count, f"{count()}")
check("los nombres quedaron como estaban",
      xfconf("-p", "/general/workspace_names") == start_names)
check("el workspace activo quedó como estaba",
      screen.get_active_workspace().get_number() == start_active)
check("el daemon borra su archivo al salir", not os.path.exists(os.path.join(WORK, "x-auto")))
sys.exit(1 if fails else 0)
