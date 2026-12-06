#!/usr/bin/env python3
"""Prueba agregar un workspace en medio (xfspaces insert) en el escritorio real.

Agrega tres workspaces al final (A, B, C) con ventanas de prueba, fondos en
un canal xfconf de prueba, íconos en carpetas falsas y archivos de
configuración aislados, y agrega uno después de B: queda vacío, con su número
por nombre, y C pasa al lugar siguiente con todo lo suyo. Tus workspaces (los
de antes) no se tocan. El cambio se corta a propósito a la mitad y lo retoma
el daemon aislado al arrancar. Tu daemon (si está corriendo) se pausa durante la
prueba y se vuelve a iniciar al final, que deja la cantidad de workspaces,
sus nombres y el workspace activo como estaban.
Uso: test-insert.py carpeta-de-trabajo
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
sys.path.insert(0, ROOT)
from xfspaces import renumber as mod  # noqa: E402
check("agregar en medio: los de después suben un número",
      mod.insert_mapping(4, 2) == {0: 0, 1: 1, 2: 3, 3: 4}, f"{mod.insert_mapping(4, 2)}")
check("agregar al final: nadie cambia",
      mod.insert_mapping(3, 3) == {0: 0, 1: 1, 2: 2}, f"{mod.insert_mapping(3, 3)}")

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
    wa, wA = test_window("xfspaces-insert-A", A)
    wb, wB = test_window("xfspaces-insert-B", B)
    wc, wC = test_window("xfspaces-insert-C", C)
    wp, wP = test_window("xfspaces-insert-pinned", B)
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
        json.dump({"fixed": C + 1}, f)
    with open(os.path.join(CFG, "features.json"), "w") as f:
        json.dump({"assign": False, "launch": False, "wallpaper": False, "icons": True,
                   "auto": False, "focus": False, "actions": False, "osd": False}, f)
    go(B)

    # cortado después de mover las ventanas (al agregar, la cantidad va primero);
    # lo retoma el daemon al arrancar
    r = subprocess.run([sys.executable, PROG, "insert"], capture_output=True, text=True,
                       env=dict(env, XFSPACES_RENUMBER_STOP_AFTER="windows"), timeout=30)
    pump(0.8)
    journal = os.path.join(STATE, "renumber.json")
    check("cortado a la mitad, queda el registro", os.path.exists(journal)
          and read(journal)["done"] == ["count", "wallpapers", "windows"], r.stderr)
    daemon = subprocess.Popen([sys.executable, PROG, "daemon"], env=env,
                              stdout=subprocess.DEVNULL,
                              stderr=open(os.path.join(WORK, "log"), "w"))
    end = time.time() + 6
    while time.time() < end and os.path.exists(journal):
        pump(0.2)
    daemon.terminate()
    daemon.wait(5)
    check("el daemon lo retoma al arrancar y borra el registro", not os.path.exists(journal))

    N = C          # el nuevo, después de B
    C2 = C + 1     # donde queda C
    check("queda un workspace más", count() == S + 4, f"{count()}")
    check("A y B se quedan; las ventanas de C pasan a su lugar nuevo; el nuevo, vacío",
          where(wA) == A and where(wB) == B and where(wC) == C2
          and not any(where(w) == N for w in (wA, wB, wC)),
          f"A={where(wA)} B={where(wB)} C={where(wC)}")
    check("la siempre visible sigue en todos", wP.is_pinned())
    check("sigues en B", active() == B, f"{active()}")
    got = names()
    check("los nombres: el nuevo con su número, C en su lugar nuevo",
          got[:S] == start_names[:S] and got[S:S + 4] == ["rA", "rB", str(N + 1), "rC"],
          f"{got}")
    imgs = {n: xf(CHANNEL, "-p", f"{mon}/workspace{n}/last-image").strip()
            for n in (0, A, B, N, C2)}
    check("los fondos: A y B conservan el suyo, el nuevo sin fondo, C en su lugar nuevo",
          imgs == {0: "/zero.png", A: "/a.png", B: "/b.png", N: "", C2: "/c.png"}, f"{imgs}")
    check("las otras propiedades de B siguen en B",
          xf(CHANNEL, "-p", f"{mon}/workspace{B}/image-style").strip() == "5", "")
    files = {n: sorted(os.listdir(os.path.join(STORE, str(n + 1))))
             for n in (A, B, N, C2) if os.path.isdir(os.path.join(STORE, str(n + 1)))}
    desk = sorted(os.listdir(DESK))
    check("el escritorio sigue siendo de B", desk == ["h.txt", "own-b.txt"], f"{desk}")
    check("los íconos de C pasan a su carpeta nueva, y el nuevo no tiene",
          files.get(A) == ["fa.txt"] and files.get(B) == ["fb.txt"] and N not in files
          and files.get(C2) == ["fc.txt"], f"{files}")
    st = read(os.path.join(STORE, "state.json"))
    check("el ícono retenido de C sigue siendo de C (con su número nuevo)",
          st["held"] == {"h.txt": C2} and st["owner"] == B, f"{st}")
    check("el workspace de cada aplicación",
          {k: v["workspace"] for k, v in read(os.path.join(CFG, "assign.json")).items()}
          == {"appb": B, "appc": C2, "apps": "sticky"})
    check("las acciones: las de C pasan a su lugar nuevo",
          read(os.path.join(CFG, "actions.json"))
          == {"workspaces": {str(B): {"dnd": True}, str(C2): {"enter": "x"}}},
          f"{read(os.path.join(CFG, 'actions.json'))}")
    check("los fondos fijos", read(os.path.join(CFG, "wallpaper.json"))["fixed"] == [B, C2])
    check("la cantidad de fijos sube si se agrega uno entre los fijos",
          read(os.path.join(CFG, "auto.json"))["fixed"] == C + 2)
    r = subprocess.run([sys.executable, PROG, "insert", "99"], capture_output=True, text=True,
                       env=env, timeout=30)
    check("agregar después de uno que no existe falla y lo dice",
          r.returncode == 1 and "Unknown" in r.stderr, r.stderr)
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
