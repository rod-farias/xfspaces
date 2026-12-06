#!/usr/bin/env python3
"""Prueba xfspaces go, move y urgent en el escritorio real, y el traspaso de
los atajos de xfwm4 a xfspaces en un canal xfconf de prueba (tus atajos no se
tocan).

Usa un daemon aislado (configuración, PID y carpetas propias, con todas las
características apagadas) y ventanas de prueba identificadas por su XID.
Cambia entre el workspace activo y el siguiente, y al final vuelve al de antes.
Uso: test-go.py carpeta-de-trabajo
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
PROG = os.path.join(ROOT, "bin", "xfspaces")
WORK = os.path.abspath(sys.argv[1])
CFG = os.path.join(WORK, "cfg")
os.makedirs(CFG, exist_ok=True)
CHANNEL = "xfspaces-test-shortcuts"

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


def active():
    pump()
    return screen.get_active_workspace().get_number()


def check(what, ok, detail=""):
    global fails
    print(("ok   " if ok else "FAIL ") + what + (f" ({detail})" if detail and not ok else ""))
    fails += not ok


def xf(*args, channel=CHANNEL):
    return subprocess.run(["xfconf-query", "-c", channel, *args], capture_output=True,
                          text=True).stdout


def run(*args):
    r = subprocess.run([sys.executable, PROG, *args], env=env, capture_output=True, text=True)
    pump(0.6)
    return r


def test_window(title):
    win = Gtk.Window(title=title)
    win.set_default_size(260, 160)
    win.show_all()
    pump(1.2)
    return win, Wnck.Window.get(win.get_window().get_xid())


with open(os.path.join(CFG, "features.json"), "w") as f:
    json.dump({"assign": False, "launch": False, "wallpaper": False, "icons": False,
               "auto": False, "focus": False, "actions": False}, f)
env = dict(os.environ, XFSPACES_CONFIG=CFG, XFSPACES_STATE=os.path.join(WORK, "state"),
           XFSPACES_DATA=os.path.join(WORK, "data"), XFSPACES_PIDFILE=os.path.join(WORK, "x.pid"),
           XFSPACES_DESKTOP=os.path.join(WORK, "Escritorio"),
           XFSPACES_DESKTOPS=os.path.join(WORK, "desktops"), LANGUAGE="en",
           XFSPACES_SHORTCUTS_CHANNEL=CHANNEL)
if xf("-l").strip():
    sys.exit(f"el canal xfconf {CHANNEL} ya existe")
pump()
count = screen.get_workspace_count()
if count < 3:
    sys.exit("hacen falta al menos 3 workspaces")
start = active()
a, b = start, (start + 1) % count
daemon = subprocess.Popen([sys.executable, PROG, "daemon"], env=env,
                          stdout=subprocess.DEVNULL, stderr=open(os.path.join(WORK, "log"), "w"))
windows = []
try:
    pump(1.5)
    run("go", str(b + 1))
    check("go N va a ese workspace", active() == b, f"{active()}")
    run("go", str(b + 1))
    check("go N otra vez vuelve al anterior", active() == a, f"{active()}")
    run("go", screen.get_workspace(b).get_name())
    check("go con el nombre", active() == b, f"{active()}")
    run("go", "next")
    check("go next", active() == (b + 1) % count, f"{active()}")
    run("go", "prev")
    check("go prev", active() == b, f"{active()}")
    run("go", str(a + 1))
    r = run("go", "99")
    check("go a uno que no existe falla y lo dice", r.returncode == 1 and "Unknown" in r.stderr,
          r.stderr)

    win, w = test_window("xfspaces-go-test")
    windows.append(win)
    w.activate(stamp())
    pump(0.4)
    run("move", str(b + 1))
    check("move lleva la ventana y se queda", w.get_workspace().get_number() == b
          and active() == a, f"ventana={w.get_workspace().get_number()} activo={active()}")
    run("go", str(b + 1))
    w.activate(stamp())
    pump(0.4)
    run("move", str(a + 1), "--follow")
    check("move --follow va con ella", w.get_workspace().get_number() == a and active() == a
          and screen.get_active_window() == w,
          f"ventana={w.get_workspace().get_number()} activo={active()}")

    win2, w2 = test_window("xfspaces-urgent-test")
    windows.append(win2)
    w2.move_to_workspace(screen.get_workspace(b))
    pump(0.4)
    r = run("urgent")
    check("urgent sin ventanas que pidan atención falla", r.returncode == 1, r.stderr)
    win2.set_urgency_hint(True)
    pump(0.5)
    run("urgent")
    check("urgent va a la ventana que pide atención", active() == b
          and screen.get_active_window() == w2, f"activo={active()}")
    run("go", str(a + 1))

    # traspaso de atajos, en un canal de prueba
    start_props = {
        "/xfwm4/custom/override": "true", "/commands/custom/override": "true",
        "/xfwm4/custom/<Primary>F1": "workspace_1_key",
        "/xfwm4/custom/<Primary>F2": "workspace_2_key",
        "/xfwm4/custom/<Primary><Alt>KP_1": "move_window_workspace_1_key",
        "/xfwm4/custom/<Primary><Alt>End": "move_window_next_workspace_key",
        "/xfwm4/custom/<Primary><Alt>Left": "left_workspace_key",
        "/xfwm4/custom/<Alt>Insert": "add_workspace_key",
        "/xfwm4/custom/<Shift><Alt>Insert": "add_adjacent_workspace_key",
        "/xfwm4/custom/<Shift><Alt>Delete": "del_active_workspace_key",
        "/commands/custom/<Super>e": "thunar"}
    for p, v in start_props.items():
        xf("-p", p, "-n", "-t", "bool" if v == "true" else "string", "-s", v)

    def props():
        return dict(line.split(None, 1) for line in xf("-l", "-v").splitlines())
    run("shortcuts", "go", "on")
    got = props()
    check("go on: los de ir a un workspace pasan a xfspaces go",
          got.get("/commands/custom/<Primary>F1", "").endswith("go 1")
          and "/xfwm4/custom/<Primary>F1" not in got
          and got.get("/xfwm4/custom/<Primary><Alt>KP_1") == "move_window_workspace_1_key"
          and got.get("/xfwm4/custom/<Primary><Alt>Left") == "left_workspace_key", f"{got}")
    run("shortcuts", "move", "on")
    got = props()
    check("move on: los de mover la ventana pasan a xfspaces move --follow",
          got.get("/commands/custom/<Primary><Alt>KP_1", "").endswith("move 1 --follow")
          and got.get("/commands/custom/<Primary><Alt>End", "").endswith("move next --follow")
          and "/xfwm4/custom/<Primary><Alt>KP_1" not in got, f"{got}")
    r = run("shortcuts")
    check("la lista los reconoce", "(again: back)" in r.stdout and "and go with it" in r.stdout,
          r.stdout)
    sys.path.insert(0, ROOT)
    os.environ["XFSPACES_SHORTCUTS_CHANNEL"] = CHANNEL
    from xfspaces import shortcuts as sc  # noqa: E402
    check("agregar junto al actual y quitar el actual: de xfwm4, con aviso",
          sc.manage_shortcuts() == (True, False) and not sc.takeover_state()["manage"])
    run("shortcuts", "manage", "on")
    got = props()
    check("manage on: pasan a xfspaces insert y remove; agregar al final, no",
          got.get("/commands/custom/<Shift><Alt>Insert", "").endswith("xfspaces insert")
          and got.get("/commands/custom/<Shift><Alt>Delete", "").endswith("xfspaces remove")
          and "/xfwm4/custom/<Shift><Alt>Insert" not in got
          and got.get("/xfwm4/custom/<Alt>Insert") == "add_workspace_key", f"{got}")
    check("…y quedan como de xfspaces", sc.manage_shortcuts() == (False, True)
          and sc.takeover_state()["manage"])
    r = run("shortcuts")
    check("la lista los reconoce", "Add a workspace next to the current one" in r.stdout
          and "Remove the current workspace" in r.stdout, r.stdout)
    run("shortcuts", "go", "off")
    run("shortcuts", "move", "off")
    run("shortcuts", "manage", "off")
    check("al apagarlos todo vuelve a como estaba", props() == start_props, f"{props()}")
finally:
    for w in windows:
        w.destroy()
    xf("-p", "/", "-R", "-r")
    daemon.terminate()
    daemon.wait(5)
    screen.get_workspace(start).activate(stamp())
    pump(0.5)
check("el canal de prueba se borró", not xf("-l").strip())
check("el workspace activo quedó como estaba", active() == start)
sys.exit(1 if fails else 0)
