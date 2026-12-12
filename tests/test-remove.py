#!/usr/bin/env python3
"""Prueba quitar un workspace del medio (xfspaces remove) en el escritorio real.

Agrega tres workspaces al final (A, B, C) con ventanas de prueba, fondos en
un canal xfconf de prueba, íconos en carpetas falsas y archivos de
configuración aislados, y quita B: sus ventanas y sus íconos van a A, C pasa
a su lugar, y cada dato numerado se corre. Tus workspaces (los de antes) no
se tocan. El cambio se corta a propósito a la mitad y lo retoma el daemon
aislado al arrancar. Después quita y deshace (xfspaces remove --undo) desde
varios lugares: todo vuelve a como estaba. Tu daemon (si está corriendo) se pausa durante la
prueba y se vuelve a iniciar al final, que deja la cantidad de workspaces,
sus nombres y el workspace activo como estaban.
Uso: test-remove.py carpeta-de-trabajo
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


def prepare(owner):
    """Los tres workspaces de prueba con lo suyo, y un nombre repetido entre los
    íconos de A, B y C; owner: dónde estás (y de quién es el escritorio)."""
    if count() != S + 3:
        screen.change_workspace_count(S + 3)
        pump(1.0)
    set_names(start_names[:S] + ["rA", "rB", "rC"])
    for w, n in ((wA, A), (wB, B), (wC, C)):
        w.move_to_workspace(screen.get_workspace(n))
    mon = "/backdrop/screen0/monitorTEST"
    xf(CHANNEL, "-p", "/", "-R", "-r")
    for n in (A, B, C):
        xf(CHANNEL, "-p", f"{mon}/workspace{n}/last-image", "-n", "-t", "string", "-s", f"/{n}")
    xf(CHANNEL, "-p", f"{mon}/workspace{B}/image-style", "-n", "-t", "int", "-s", "5")
    for d in (STORE, DESK):
        shutil.rmtree(d)
        os.makedirs(d)
    for n in (A, B, C):
        folder = DESK if n == owner else os.path.join(STORE, str(n + 1))
        os.makedirs(folder, exist_ok=True)
        for name in ("same.txt", f"only{n}.txt"):
            with open(os.path.join(folder, name), "w") as f:
                f.write(str(n))
    write(os.path.join(STORE, "state.json"), {"owner": owner, "moving": None, "held": {}})
    write(os.path.join(CFG, "assign.json"),
          {f"app{n}": {"name": "X", "workspace": n} for n in (A, B, C)})
    write(os.path.join(CFG, "actions.json"),
          {"workspaces": {str(B): {"dnd": True}, str(C): {"enter": "x"}}})
    write(os.path.join(CFG, "wallpaper.json"),
          {"mode": "per-workspace", "fixed": [B, C], "interleave": [B]})
    write(os.path.join(CFG, "auto.json"), {"fixed": C})
    go(owner)
    pump(0.5)


def snapshot():
    """Todo lo que es de cada workspace. De los íconos, de quién es cada archivo
    (por su contenido) y no su nombre: los repetidos del vecino pueden quedar
    con otro."""
    state = read(os.path.join(STORE, "state.json"))
    icons = {}
    for n in range(S + 4):
        folder = os.path.join(STORE, str(n + 1))
        for path in [os.path.join(folder, f) for f in
                     (os.listdir(folder) if os.path.isdir(folder) else [])]:
            with open(path) as f:
                icons.setdefault(n, []).append(f.read())
    for name in os.listdir(DESK):
        with open(os.path.join(DESK, name)) as f:
            icons.setdefault(state["held"].get(name, state["owner"]), []).append(f.read())
    return {"las ventanas": [where(w) for w in (wA, wB, wC)], "los nombres": names()[:S + 3],
            "los fondos": sorted(xf(CHANNEL, "-l", "-v").splitlines()),
            "los íconos": {n: sorted(v) for n, v in sorted(icons.items())},
            "dónde estás": active(),
            **{name: read(os.path.join(CFG, name))
               for name in ("assign.json", "actions.json", "wallpaper.json", "auto.json")}}


def write(path, data):
    with open(path, "w") as f:
        json.dump(data, f)


def read(path):
    with open(path) as f:
        return json.load(f)


# la función del mapa, directamente
sys.path.insert(0, ROOT)
from xfspaces import renumber as mod  # noqa: E402
check("quitar el primero: sus cosas van al de la derecha",
      mod.remove_mapping(4, 0) == {0: 0, 1: 0, 2: 1, 3: 2}, f"{mod.remove_mapping(4, 0)}")
check("quitar uno del medio: al de la izquierda, y los de después bajan",
      mod.remove_mapping(4, 2) == {0: 0, 1: 1, 2: 1, 3: 2}, f"{mod.remove_mapping(4, 2)}")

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

    # cortado después de cambiar la cantidad; lo retoma el daemon al arrancar
    r = subprocess.run([sys.executable, PROG, "remove"], capture_output=True, text=True,
                       env=dict(env, XFSPACES_RENUMBER_STOP_AFTER="count"), timeout=30)
    pump(0.8)
    journal = os.path.join(STATE, "renumber.json")
    check("cortado a la mitad, queda el registro", os.path.exists(journal)
          and read(journal)["done"] == ["wallpapers", "windows", "count"], r.stderr)
    daemon = subprocess.Popen([sys.executable, PROG, "daemon"], env=env,
                              stdout=subprocess.DEVNULL,
                              stderr=open(os.path.join(WORK, "log"), "w"))
    end = time.time() + 6
    while time.time() < end and os.path.exists(journal):
        pump(0.2)
    daemon.terminate()
    daemon.wait(5)
    check("el daemon lo retoma al arrancar y borra el registro", not os.path.exists(journal))

    check("queda un workspace menos", count() == S + 2, f"{count()}")
    check("las ventanas de B van a A, y las de C a su lugar nuevo",
          where(wB) == A and where(wA) == A and where(wC) == B,
          f"A={where(wA)} B={where(wB)} C={where(wC)}")
    check("la siempre visible sigue en todos", wP.is_pinned())
    check("vas al que lo recibe", active() == A, f"{active()}")
    got = names()
    check("los nombres: el de B se va, el de C pasa a su lugar",
          got[:S] == start_names[:S] and got[S:S + 2] == ["rA", "rC"], f"{got}")
    imgs = {n: xf(CHANNEL, "-p", f"{mon}/workspace{n}/last-image").strip() for n in (0, A, B, C)}
    check("los fondos: A conserva el suyo, C pasa a su lugar, y no queda nada en el último",
          imgs == {0: "/zero.png", A: "/a.png", B: "/c.png", C: ""}, f"{imgs}")
    check("las otras propiedades de B se van con él",
          xf(CHANNEL, "-p", f"{mon}/workspace{B}/image-style").strip() == "", "")
    files = {n: sorted(os.listdir(os.path.join(STORE, str(n + 1))))
             for n in (A, B, C) if os.path.isdir(os.path.join(STORE, str(n + 1)))}
    desk = sorted(os.listdir(DESK))
    check("el escritorio era de B: ahora es de A, con los íconos de los dos",
          desk == ["fa.txt", "fb.txt", "h.txt", "own-b.txt"], f"{desk}")
    check("los íconos de C pasan a su carpeta nueva, y no queda la del último",
          files.get(B) == ["fc.txt"] and not files.get(A) and C not in files, f"{files}")
    st = read(os.path.join(STORE, "state.json"))
    check("el ícono retenido de C sigue siendo de C (con su número nuevo)",
          st["held"] == {"h.txt": B} and st["owner"] == A, f"{st}")
    check("el workspace de cada aplicación",
          {k: v["workspace"] for k, v in read(os.path.join(CFG, "assign.json")).items()}
          == {"appb": A, "appc": B, "apps": "sticky"})
    check("las acciones: las de B se van, las de C pasan a su lugar",
          read(os.path.join(CFG, "actions.json")) == {"workspaces": {str(B): {"enter": "x"}}},
          f"{read(os.path.join(CFG, 'actions.json'))}")
    check("los fondos fijos", read(os.path.join(CFG, "wallpaper.json"))["fixed"] == [B])
    check("la cantidad de fijos baja si se quita uno fijo",
          read(os.path.join(CFG, "auto.json"))["fixed"] == C - 1)

    # quitar y deshacer: todo vuelve a como estaba
    undo_file = os.path.join(WORK, "x-removed.json")
    check("lo retomado no se puede deshacer", not os.path.exists(undo_file))
    r = subprocess.run([sys.executable, PROG, "remove", "--undo"], capture_output=True,
                       text=True, env=env, timeout=30)
    check("sin nada que deshacer, falla y lo dice", r.returncode == 1 and "no removed" in r.stderr,
          r.stderr)
    for removed, owner in ((B, B), (B, A), (B, C), (C, C), (B, 0)):
        prepare(owner)
        before = snapshot()
        r = subprocess.run([sys.executable, PROG, "remove", str(removed + 1)], capture_output=True,
                           text=True, env=env, timeout=30)
        pump(0.5)
        check(f"quitar {removed - S} estando en {owner - S}: se anota", count() == S + 2
              and os.path.exists(undo_file), r.stderr)
        r = subprocess.run([sys.executable, PROG, "remove", "--undo"], capture_output=True,
                           text=True, env=env, timeout=30)
        pump(0.8)
        after = snapshot()
        for key, value in before.items():
            check(f"  al deshacer vuelve: {key}", after[key] == value, f"{value} -> {after[key]}")
        check("  y no se puede deshacer dos veces", not os.path.exists(undo_file), r.stderr)

    r = subprocess.run([sys.executable, PROG, "remove", "99"], capture_output=True, text=True,
                       env=env, timeout=30)
    check("quitar uno que no existe falla y lo dice", r.returncode == 1 and "Unknown" in r.stderr,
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
