#!/usr/bin/env python3
"""Prueba los workspaces automáticos en el escritorio real.

Usa un daemon aislado (configuración, PID y carpetas propias) con solo los
workspaces automáticos activos, y los workspaces que hay como fijos. No hay un
workspace vacío de reserva: xfspaces new (lo que hace el "+" del selector)
crea uno, y los vacíos del final se quitan al salir de ellos. Agrega y quita
workspaces al final. Tu daemon (si está corriendo) se pausa durante la
prueba y se vuelve a iniciar al final, que deja la cantidad de workspaces,
sus nombres y el workspace activo como estaban. Las ventanas de prueba se
identifican por su XID.
Uso: test-auto.py carpeta-de-trabajo
"""
import json
import os
import shutil
import signal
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
PROG = os.path.join(ROOT, "bin", "xfspaces")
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


def active():
    pump()
    return screen.get_active_workspace().get_number()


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
    w = Wnck.Window.get(win.get_window().get_xid())
    w.activate(stamp())
    pump(0.4)
    return win, w


def where(w):
    pump()
    return w.get_workspace().get_number() if w.get_workspace() else None


def run(*args):
    r = subprocess.run([sys.executable, PROG, *args], env=env, capture_output=True, text=True,
                       timeout=20)
    pump(0.8)
    return r


# cortada con SIGTERM (timeout), la limpieza corre igual y tu daemon vuelve
signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))
real = shutil.which("xfspaces")
real_env = {k: v for k, v in os.environ.items() if not k.startswith("XFSPACES_")}
was_running = bool(real) and subprocess.run([real, "status"], env=real_env,
                                            capture_output=True).returncode == 0
if was_running:
    subprocess.run([real, "stop"], env=real_env, capture_output=True)
pump(0.5)
start_count, start_active = count(), active()
start_names = xfconf("-p", "/general/workspace_names")
fixed = start_count
with open(os.path.join(CFG, "features.json"), "w") as f:
    json.dump({"assign": False, "launch": False, "wallpaper": False, "icons": False,
               "auto": True, "focus": False, "actions": False, "osd": False,
               "fullscreen": False}, f)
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
    pump(1.5)
    check("al activarlos no hay un workspace vacío de reserva",
          wait_count(fixed, 2) == fixed, f"{count()}")
    with open(os.path.join(WORK, "x-auto")) as f:
        check("el daemon publica cuántos son fijos", f.read().strip() == str(fixed))

    r = run("new")
    check("xfspaces new (el \"+\") crea uno al final y va a él",
          count() == fixed + 1 and active() == fixed, f"n={count()} activo={active()} {r.stderr}")
    end = time.time() + 2
    while time.time() < end and screen.get_workspace(fixed).get_name() != str(fixed + 1):
        pump(0.1)
    pump(1.0)
    check("se llama con su número", screen.get_workspace(fixed).get_name() == str(fixed + 1),
          screen.get_workspace(fixed).get_name())
    pump(REMOVE_WAIT)
    check("mientras estás en él, no se quita", count() == fixed + 1, f"{count()}")
    go(start_active)
    check("al salir vacío, se quita", wait_count(fixed, REMOVE_WAIT) == fixed, f"{count()}")

    w1win, w1 = test_window("xfspaces-auto-test-1")
    windows.append(w1win)
    r = run("new", "--move")
    check("new --move lleva la ventana activa a uno nuevo y va con ella",
          where(w1) == fixed and active() == fixed and count() == fixed + 1,
          f"ventana={where(w1)} activo={active()} n={count()} {r.stderr}")
    go(start_active)
    pump(REMOVE_WAIT)
    check("con una ventana, se queda", count() == fixed + 1, f"{count()}")
    w1.minimize()
    pump(REMOVE_WAIT)
    check("minimizada sigue ocupando", count() == fixed + 1, f"{count()}")
    w1.unminimize(stamp())
    pump(0.4)
    go(start_active)
    w1.pin()
    check("fijada (en todos) ya no ocupa: se quita", wait_count(fixed, REMOVE_WAIT) == fixed,
          f"{count()}")
    w1.unpin()
    pump(0.4)

    # uno vacío en medio se queda mientras haya uno ocupado después
    w1.activate(stamp())
    pump(0.4)
    run("new", "--move")
    go(start_active)
    w2win, w2 = test_window("xfspaces-auto-test-2")
    windows.append(w2win)
    r = run("new", "--move")
    check("dos ocupados al final", count() == fixed + 2 and where(w2) == fixed + 1,
          f"n={count()} w2={where(w2)} {r.stderr}")
    go(start_active)
    w1win.destroy()
    windows.remove(w1win)
    pump(REMOVE_WAIT)
    check("el vacío del medio se queda", count() == fixed + 2, f"{count()}")
    w2win.destroy()
    windows.remove(w2win)
    check("vaciados los dos, se quitan", wait_count(fixed, REMOVE_WAIT) == fixed, f"{count()}")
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
    if was_running:
        subprocess.run([real, "start"], env=real_env, capture_output=True)
check("la cantidad de workspaces quedó como estaba", count() == start_count, f"{count()}")
check("los nombres quedaron como estaban",
      xfconf("-p", "/general/workspace_names") == start_names)
check("el workspace activo quedó como estaba", active() == start_active)
check("el daemon borra su archivo al salir", not os.path.exists(os.path.join(WORK, "x-auto")))
if was_running:
    check("tu daemon volvió a iniciarse", subprocess.run(
        [real, "status"], env=real_env, capture_output=True).returncode == 0)
sys.exit(1 if fails else 0)
