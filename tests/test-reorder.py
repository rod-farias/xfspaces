#!/usr/bin/env python3
"""Prueba reordenar workspaces (xfspaces reorder) en el escritorio real.

Agrega tres workspaces al final (A, B, C) con ventanas de prueba, fondos en
un canal xfconf de prueba, íconos en carpetas falsas y archivos de
configuración aislados, y lleva C al lugar de A: quedan C, A, B, cada uno
con lo suyo. Tus workspaces (los de antes) no se tocan. Tu daemon (si está
corriendo) se pausa durante la prueba y se vuelve a iniciar al final, que
deja la cantidad de workspaces, sus nombres y el workspace activo como
estaban.
Uso: test-reorder.py carpeta-de-trabajo
"""
import importlib.machinery
import importlib.util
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
PROG = os.path.join(ROOT, "xfspaces")
WORK = os.path.abspath(sys.argv[1])
CFG = os.path.join(WORK, "cfg")
STORE = os.path.join(WORK, "desktops")
DESK = os.path.join(WORK, "Escritorio")
STATE = os.path.join(WORK, "state")
CHANNEL = "xfspaces-test-desktop"
for d in (CFG, STORE, DESK, STATE):
    os.makedirs(d, exist_ok=True)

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


def count():
    pump()
    return screen.get_workspace_count()


def active():
    pump()
    return screen.get_active_workspace().get_number()


def where(w):
    pump()
    return w.get_workspace().get_number() if w.get_workspace() else None


def go(n):
    screen.get_workspace(n).activate(stamp())
    pump(0.6)


def check(what, ok, detail=""):
    global fails
    print(("ok   " if ok else "FAIL ") + what + (f" ({detail})" if detail and not ok else ""))
    fails += not ok


def xf(channel, *args):
    return subprocess.run(["xfconf-query", "-c", channel, *args], capture_output=True,
                          text=True).stdout


def names():
    return [ln for ln in xf("xfwm4", "-p", "/general/workspace_names").splitlines()[2:]
            if ln.strip()]


def set_names(lst):
    args = []
    for n in lst:
        args += ["-t", "string", "-s", n]
    xf("xfwm4", "-p", "/general/workspace_names", *args)


def test_window(title, ws):
    win = Gtk.Window(title=title)
    win.set_default_size(220, 140)
    win.show_all()
    pump(1.0)
    w = Wnck.Window.get(win.get_window().get_xid())
    w.move_to_workspace(screen.get_workspace(ws))
    pump(0.3)
    return win, w


def read(path):
    with open(path) as f:
        return json.load(f)


# la función del mapa, directamente
loader = importlib.machinery.SourceFileLoader("xfspaces_mod", PROG)
spec = importlib.util.spec_from_loader("xfspaces_mod", loader)
mod = importlib.util.module_from_spec(spec)
loader.exec_module(mod)
check("llevar uno hacia adelante: los de en medio bajan",
      mod.reorder_mapping(4, 3, 1) == {0: 0, 1: 2, 2: 3, 3: 1}, f"{mod.reorder_mapping(4, 3, 1)}")
check("llevar uno hacia atrás: los de en medio suben",
      mod.reorder_mapping(4, 0, 2) == {0: 2, 1: 0, 2: 1, 3: 3}, f"{mod.reorder_mapping(4, 0, 2)}")

if xf(CHANNEL, "-l").strip():
    sys.exit(f"el canal xfconf {CHANNEL} ya existe")
signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))
real = shutil.which("xfspaces")
real_env = {k: v for k, v in os.environ.items() if not k.startswith("XFSPACES_")}
was_running = bool(real) and subprocess.run([real, "status"], env=real_env,
                                            capture_output=True).returncode == 0
if was_running:
    subprocess.run([real, "stop"], env=real_env, capture_output=True)
pump(0.5)
S, start_active, start_names = count(), active(), names()
A, B, C = S, S + 1, S + 2
env = dict(os.environ, XFSPACES_CONFIG=CFG, XFSPACES_STATE=STATE,
           XFSPACES_DATA=os.path.join(WORK, "data"), XFSPACES_PIDFILE=os.path.join(WORK, "x.pid"),
           XFSPACES_DESKTOP=DESK, XFSPACES_DESKTOPS=STORE, XFSPACES_CHANNEL=CHANNEL,
           LANGUAGE="en")
windows = []
try:
    screen.change_workspace_count(S + 3)
    end = time.time() + 3
    while time.time() < end and count() != S + 3:
        pump(0.1)
    set_names(start_names[:S] + ["rA", "rB", "rC"])
    wa, wA = test_window("xfspaces-remove-A", A)
    wb, wB = test_window("xfspaces-remove-B", B)
    wc, wC = test_window("xfspaces-remove-C", C)
    wp, wP = test_window("xfspaces-remove-pinned", B)
    windows += [wa, wb, wc, wp]
    wP.pin()
    # fondos (canal de prueba), íconos, archivos
    mon = "/backdrop/screen0/monitorTEST"
    xf(CHANNEL, "-p", f"{mon}/workspace0/last-image", "-n", "-t", "string", "-s", "/zero.png")
    for n, img in ((A, "/a.png"), (B, "/b.png"), (C, "/c.png")):
        xf(CHANNEL, "-p", f"{mon}/workspace{n}/last-image", "-n", "-t", "string", "-s", img)
    xf(CHANNEL, "-p", f"{mon}/workspace{B}/image-style", "-n", "-t", "int", "-s", "5")
    for n, f in ((A, "fa.txt"), (B, "fb.txt"), (C, "fc.txt")):
        os.makedirs(os.path.join(STORE, str(n + 1)), exist_ok=True)
        open(os.path.join(STORE, str(n + 1), f), "w").close()
    # el escritorio es de B (donde estás): su ícono, y uno de C retenido (abierto)
    open(os.path.join(DESK, "own-b.txt"), "w").close()
    open(os.path.join(DESK, "h.txt"), "w").close()
    with open(os.path.join(STORE, "state.json"), "w") as f:
        json.dump({"owner": B, "moving": None, "held": {"h.txt": C}}, f)
    with open(os.path.join(CFG, "assign.json"), "w") as f:
        json.dump({"appb": {"name": "B", "workspace": B}, "appc": {"name": "C", "workspace": C},
                   "apps": {"name": "S", "workspace": "sticky"}}, f)
    with open(os.path.join(CFG, "actions.json"), "w") as f:
        json.dump({"workspaces": {str(B): {"dnd": True}, str(C): {"enter": "x"}}}, f)
    with open(os.path.join(CFG, "wallpaper.json"), "w") as f:
        json.dump({"mode": "per-workspace", "fixed": [B, C], "interleave": []}, f)
    with open(os.path.join(CFG, "auto.json"), "w") as f:
        json.dump({"fixed": C}, f)
    with open(os.path.join(CFG, "features.json"), "w") as f:
        json.dump({"assign": False, "launch": False, "wallpaper": False, "icons": True,
                   "auto": False, "focus": False, "actions": False, "osd": False}, f)
    go(B)
    r = subprocess.run([sys.executable, PROG, "reorder", str(C + 1), str(A + 1)],
                       capture_output=True, text=True, env=env, timeout=30)
    pump(0.8)
    check("reorder termina sin registro pendiente", r.returncode == 0
          and not os.path.exists(os.path.join(STATE, "renumber.json")), r.stderr)
    check("la misma cantidad de workspaces", count() == S + 3, f"{count()}")
    check("cada ventana va con su workspace: C, A, B",
          (where(wC), where(wA), where(wB)) == (A, B, C), f"{(where(wC), where(wA), where(wB))}")
    check("la siempre visible sigue en todos", wP.is_pinned())
    check("sigues en B, ahora en su lugar nuevo", active() == C, f"{active()}")
    got = names()
    check("los nombres: rC, rA, rB",
          got[:S] == start_names[:S] and got[S:S + 3] == ["rC", "rA", "rB"], f"{got}")
    imgs = {n: xf(CHANNEL, "-p", f"{mon}/workspace{n}/last-image").strip() for n in (0, A, B, C)}
    check("los fondos van con su workspace",
          imgs == {0: "/zero.png", A: "/c.png", B: "/a.png", C: "/b.png"}, f"{imgs}")
    check("y sus otras propiedades", xf(CHANNEL, "-p", f"{mon}/workspace{C}/image-style").strip()
          == "5" and xf(CHANNEL, "-p", f"{mon}/workspace{B}/image-style").strip() == "")
    files = {n: sorted(os.listdir(os.path.join(STORE, str(n + 1))))
             for n in (A, B, C) if os.path.isdir(os.path.join(STORE, str(n + 1)))
             and os.listdir(os.path.join(STORE, str(n + 1)))}
    desk = sorted(os.listdir(DESK))
    check("los íconos guardados van con su workspace; los de B, el dueño del escritorio, "
          "al escritorio", files == {A: ["fc.txt"], B: ["fa.txt"]}
          and desk == ["fb.txt", "h.txt", "own-b.txt"], f"{files} {desk}")
    st = read(os.path.join(STORE, "state.json"))
    check("el escritorio sigue siendo de B, y el ícono retenido de C",
          st["owner"] == C and st["held"] == {"h.txt": A}, f"{st}")
    check("el workspace de cada aplicación",
          {k: v["workspace"] for k, v in read(os.path.join(CFG, "assign.json")).items()}
          == {"appb": C, "appc": A, "apps": "sticky"})
    check("las acciones",
          read(os.path.join(CFG, "actions.json")) == {"workspaces": {str(C): {"dnd": True},
                                                                     str(A): {"enter": "x"}}},
          f"{read(os.path.join(CFG, 'actions.json'))}")
    check("los fondos fijos", read(os.path.join(CFG, "wallpaper.json"))["fixed"] == [A, C])
    check("la cantidad de fijos no cambia", read(os.path.join(CFG, "auto.json"))["fixed"] == C)
    r = subprocess.run([sys.executable, PROG, "reorder", "1", "99"], capture_output=True,
                       text=True, env=env, timeout=30)
    check("un lugar que no existe falla y lo dice", r.returncode == 1 and "position" in r.stderr,
          r.stderr)
finally:
    for w in windows:
        w.destroy()
    pump(0.5)
    if count() != S:
        screen.change_workspace_count(S)
        end = time.time() + 3
        while time.time() < end and count() != S:
            pump(0.1)
    if names() != start_names:
        set_names(start_names)
    xf(CHANNEL, "-p", "/", "-R", "-r")
    go(start_active)
    if was_running:
        subprocess.run([real, "start"], env=real_env, capture_output=True)
check("la cantidad de workspaces quedó como estaba", count() == S, f"{count()}")
check("los nombres quedaron como estaban", names() == start_names, f"{names()}")
check("el workspace activo quedó como estaba", active() == start_active)
check("el canal de prueba se borró", not xf(CHANNEL, "-l").strip())
if was_running:
    check("tu daemon volvió a iniciarse", subprocess.run(
        [real, "status"], env=real_env, capture_output=True).returncode == 0)
sys.exit(1 if fails else 0)
