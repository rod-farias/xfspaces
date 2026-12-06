#!/usr/bin/env python3
"""Prueba que xfspaces recuerde la ventana activa de cada workspace.

Usa un daemon aislado (configuración, PID y carpetas propias, solo con esta
característica) y dos ventanas de prueba identificadas por su XID: una normal
en el workspace de partida y una siempre visible que se activa en otro. Al
volver, la normal debe tener el foco y estar encima. Deja el workspace activo
como estaba. Tu daemon (si está corriendo) se pausa durante la prueba, porque
también recuerda la ventana activa, y se vuelve a iniciar al final.
Uso: test-focus.py carpeta-de-trabajo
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


def stamp():
    return GdkX11.x11_get_server_time(invisible.get_window())


def go(n):
    screen.get_workspace(n).activate(stamp())
    pump(0.8)


def check(what, ok, detail=""):
    global fails
    print(("ok   " if ok else "FAIL ") + what + (f" ({detail})" if detail and not ok else ""))
    fails += not ok


def test_window(title, x):
    win = Gtk.Window(title=title)
    win.set_default_size(320, 240)
    win.move(x, 200)
    win.show_all()
    pump(1.2)
    return win, Wnck.Window.get(win.get_window().get_xid())


def active_xid():
    w = screen.get_active_window()
    return w.get_xid() if w else None


def above(a, b):
    """¿La ventana a está encima de b?"""
    order = [w.get_xid() for w in screen.get_windows_stacked()]
    return order.index(a.get_xid()) > order.index(b.get_xid())


def run(feature_on):
    with open(os.path.join(CFG, "features.json"), "w") as f:
        json.dump({"assign": False, "launch": False, "wallpaper": False, "icons": False,
                   "auto": False, "focus": feature_on}, f)
    daemon = subprocess.Popen([sys.executable, PROG, "daemon"], env=env,
                              stdout=subprocess.DEVNULL,
                              stderr=open(os.path.join(WORK, "log"), "a"))
    windows = []
    try:
        pump(1.5)
        normal, wnormal = test_window("xfspaces-focus-normal", 300)
        sticky, wsticky = test_window("xfspaces-focus-sticky", 400)
        windows += [normal, sticky]
        wsticky.pin()
        wnormal.activate(stamp())
        pump(0.5)
        check("la normal está activa en A", active_xid() == wnormal.get_xid())
        go(b)
        wsticky.activate(stamp())
        pump(0.5)
        check("en B, la siempre visible está activa", active_xid() == wsticky.get_xid())
        go(a)
        pump(0.4)
        if feature_on:
            check("al volver a A, la normal tiene el foco", active_xid() == wnormal.get_xid(),
                  f"activa={active_xid()}")
            check("y está encima de la siempre visible", above(wnormal, wsticky))
        else:
            check("apagado, no cambia nada: el foco sigue en la siempre visible",
                  active_xid() == wsticky.get_xid(), f"activa={active_xid()}")
        if feature_on:
            # si en A lo último activo fue la siempre visible, se respeta
            wsticky.activate(stamp())
            pump(0.4)
            go(b)
            go(a)
            pump(0.4)
            check("si lo último activo en A fue la siempre visible, se queda así",
                  active_xid() == wsticky.get_xid(), f"activa={active_xid()}")
            # minimizada, no se restaura
            wnormal.activate(stamp())
            pump(0.4)
            go(b)
            wsticky.activate(stamp())
            wnormal.minimize()
            pump(0.4)
            go(a)
            pump(0.4)
            check("minimizada, no se restaura", wnormal.is_minimized()
                  and active_xid() == wsticky.get_xid(), f"activa={active_xid()}")
    finally:
        for w in windows:
            w.destroy()
        daemon.terminate()
        daemon.wait(5)
        go(start)


env = dict(os.environ, XFSPACES_CONFIG=CFG, XFSPACES_STATE=os.path.join(WORK, "state"),
           XFSPACES_DATA=os.path.join(WORK, "data"), XFSPACES_PIDFILE=os.path.join(WORK, "x.pid"),
           XFSPACES_DESKTOP=os.path.join(WORK, "Escritorio"),
           XFSPACES_DESKTOPS=os.path.join(WORK, "desktops"), LANGUAGE="en")
pump()
if screen.get_workspace_count() < 2:
    sys.exit("hacen falta al menos 2 workspaces")
start = screen.get_active_workspace().get_number()
a, b = start, (start + 1) % screen.get_workspace_count()
# cortada con SIGTERM (timeout), la limpieza corre igual y tu daemon vuelve
signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))
real = [k for k in os.environ if k.startswith("XFSPACES_")] == [] and shutil.which("xfspaces")
real_env = {k: v for k, v in os.environ.items() if not k.startswith("XFSPACES_")}
was_running = real and subprocess.run([real, "status"], env=real_env,
                                      capture_output=True).returncode == 0
if was_running:
    subprocess.run([real, "stop"], env=real_env, capture_output=True)
try:
    run(True)
    run(False)
finally:
    if was_running:
        subprocess.run([real, "start"], env=real_env, capture_output=True)
pump(0.3)
if was_running:
    check("tu daemon volvió a iniciarse", subprocess.run(
        [real, "status"], env=real_env, capture_output=True).returncode == 0)
check("el workspace activo quedó como estaba",
      screen.get_active_workspace().get_number() == start)
sys.exit(1 if fails else 0)
