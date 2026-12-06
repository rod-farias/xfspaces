#!/usr/bin/env python3
"""Prueba xfspaces back en el escritorio real: cambia de workspace y vuelve.

Usa un daemon aislado (configuración, PID y carpetas propias, con todas las
características apagadas) y deja el workspace activo como estaba.
Uso: test-back.py carpeta-de-trabajo
"""
import json
import os
import subprocess
import sys
import time

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Wnck", "3.0")
gi.require_version("GdkX11", "3.0")
from gi.repository import GdkX11, Gtk, Wnck  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROG = os.path.join(ROOT, "bin", "xfspaces")
WORK = os.path.abspath(sys.argv[1])
CFG = os.path.join(WORK, "cfg")
os.makedirs(CFG, exist_ok=True)
with open(os.path.join(CFG, "features.json"), "w") as f:
    json.dump({"assign": False, "launch": False, "wallpaper": False, "icons": False}, f)
env = dict(os.environ, XFSPACES_CONFIG=CFG, XFSPACES_STATE=os.path.join(WORK, "state"),
           XFSPACES_DATA=os.path.join(WORK, "data"), XFSPACES_PIDFILE=os.path.join(WORK, "x.pid"),
           XFSPACES_DESKTOP=os.path.join(WORK, "Escritorio"),
           XFSPACES_DESKTOPS=os.path.join(WORK, "desktops"), LANGUAGE="en")
fails = 0

screen = Wnck.Screen.get_default()
invisible = Gtk.Invisible()
invisible.realize()


def active():
    while Gtk.events_pending():
        Gtk.main_iteration()
    screen.force_update()
    return screen.get_active_workspace().get_number()


def go(n):
    screen.get_workspace(n).activate(GdkX11.x11_get_server_time(invisible.get_window()))
    for _ in range(30):
        time.sleep(0.05)
        if active() == n:
            return


def back():
    r = subprocess.run([sys.executable, PROG, "back"], env=env, capture_output=True, text=True)
    time.sleep(0.4)
    return r


def check(what, ok, detail=""):
    global fails
    print(("ok   " if ok else "FAIL ") + what + (f" ({detail})" if detail and not ok else ""))
    fails += not ok


screen.force_update()
if screen.get_workspace_count() < 3:
    sys.exit("hacen falta al menos 3 workspaces")
start = active()
a, b, c = start, (start + 1) % 3, (start + 2) % 3

r = back()
check("sin daemon, falla y lo dice", r.returncode == 1 and "paused" in r.stderr, r.stderr)

daemon = subprocess.Popen([sys.executable, PROG, "daemon"], env=env,
                          stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
try:
    time.sleep(1.5)
    r = back()
    check("sin cambios todavía, no hay anterior", r.returncode == 1 and "no previous" in r.stderr,
          r.stderr)
    go(b)
    time.sleep(0.3)
    r = back()
    check("back vuelve al de partida", r.returncode == 0 and active() == a,
          f"rc={r.returncode} activo={active()} {r.stderr}")
    r = back()
    check("back otra vez, ida y vuelta", active() == b, f"activo={active()}")
    go(c)
    time.sleep(0.3)
    r = back()
    check("después de pasar por otro, vuelve al último", active() == b, f"activo={active()}")
finally:
    go(start)
    daemon.terminate()
    daemon.wait(5)
check("el daemon borra su archivo al salir",
      not os.path.exists(os.path.join(WORK, "x-previous.json")))
check("el workspace quedó como estaba", active() == start)
sys.exit(1 if fails else 0)
