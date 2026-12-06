#!/usr/bin/env python3
"""Prueba guardar un workspace para después y restaurarlo.

Usa una configuración aislada y ventanas de un programa auxiliar (este mismo
archivo con --window): una se reconoce por un .desktop de prueba (en un
XDG_DATA_HOME propio) y otra solo por su comando. Trabaja en el último
workspace si está vacío; si no, en uno nuevo al final, que después quita. Tu daemon (si está corriendo) se pausa
durante la prueba, porque con los workspaces automáticos reaccionaría a las
ventanas, y se vuelve a iniciar al final. Deja la cantidad de workspaces, sus
nombres y el workspace activo como estaban.
Uso: test-save.py carpeta-de-trabajo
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

if sys.argv[1] == "--window":            # el programa auxiliar: una ventana
    win = Gtk.Window(title=sys.argv[2])
    if len(sys.argv) > 3:           # la clase X11 del .desktop de prueba
        win.set_wmclass(sys.argv[3].lower(), sys.argv[3])
    win.set_default_size(240, 140)
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    Gtk.main()
    sys.exit(0)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROG = os.path.join(ROOT, "bin", "xfspaces")
WORK = os.path.abspath(sys.argv[1])
CFG = os.path.join(WORK, "cfg")
APPS = os.path.join(WORK, "share", "applications")
os.makedirs(CFG, exist_ok=True)
os.makedirs(APPS, exist_ok=True)
SELF = os.path.abspath(__file__)
with open(os.path.join(APPS, "xfspaces-test-app.desktop"), "w") as f:
    f.write(f"""[Desktop Entry]
Type=Application
Name=Xfspaces Test App
Exec={sys.executable} {SELF} --window xfspaces-save-desktop XfspacesTestApp
StartupWMClass=XfspacesTestApp
""")
env = dict(os.environ, XFSPACES_CONFIG=CFG, XFSPACES_STATE=os.path.join(WORK, "state"),
           XFSPACES_DATA=os.path.join(WORK, "data"), XFSPACES_PIDFILE=os.path.join(WORK, "x.pid"),
           XFSPACES_DESKTOP=os.path.join(WORK, "Escritorio"),
           XFSPACES_DESKTOPS=os.path.join(WORK, "desktops"), LANGUAGE="en",
           XDG_DATA_HOME=os.path.join(WORK, "share"))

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


def go(n):
    screen.get_workspace(n).activate(GdkX11.x11_get_server_time(invisible.get_window()))
    pump(0.6)


def check(what, ok, detail=""):
    global fails
    print(("ok   " if ok else "FAIL ") + what + (f" ({detail})" if detail and not ok else ""))
    fails += not ok


def run(*args):
    r = subprocess.run([sys.executable, PROG, *args], env=env, capture_output=True, text=True,
                       timeout=20)
    pump(0.5)
    return r


def windows(prefix="xfspaces-save-"):
    """{título: número de workspace} de las ventanas de prueba."""
    pump()
    return {w.get_name(): w.get_workspace().get_number() if w.get_workspace() else None
            for w in screen.get_windows() if w.get_name().startswith(prefix)}


def wait_windows(n, seconds=6):
    end = time.time() + seconds
    while time.time() < end and len(windows()) != n:
        pump(0.2)
    return windows()


def xfconf(*args):
    return subprocess.run(["xfconf-query", "-c", "xfwm4", *args],
                          capture_output=True, text=True).stdout


# cortada con SIGTERM (timeout), la limpieza corre igual y tu daemon vuelve
signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))
real = shutil.which("xfspaces")
real_env = {k: v for k, v in os.environ.items() if not k.startswith("XFSPACES_")}
was_running = bool(real) and subprocess.run([real, "status"], env=real_env,
                                            capture_output=True).returncode == 0
if was_running:
    subprocess.run([real, "stop"], env=real_env, capture_output=True)
pump(0.5)
start_count = screen.get_workspace_count()
start_active = screen.get_active_workspace().get_number()
start_names = xfconf("-p", "/general/workspace_names")
last = start_count - 1
helpers = []
try:
    if any(w.get_workspace() and w.get_workspace().get_number() == last and not w.is_pinned()
           and w.get_window_type() == Wnck.WindowType.NORMAL for w in screen.get_windows()):
        # el último tiene tus ventanas: uno nuevo al final (se quita al terminar)
        screen.change_workspace_count(start_count + 1)
        end = time.time() + 3
        while time.time() < end and screen.get_workspace_count() <= start_count:
            pump(0.1)
        last = start_count
    go(last)
    helpers.append(subprocess.Popen([sys.executable, SELF, "--window", "xfspaces-save-desktop",
                                     "XfspacesTestApp"]))
    helpers.append(subprocess.Popen([sys.executable, SELF, "--window", "xfspaces-save-command"],
                                    cwd=WORK))
    got = wait_windows(2)
    check("dos ventanas en el último workspace", list(got.values()) == [last, last], f"{got}")

    r = run("save", str(last + 1), "--name", "prueba")
    check("save las guarda y cierra las ventanas", r.returncode == 0 and wait_windows(0) == {},
          f"{r.stdout}{r.stderr} {windows()}")
    saved = json.load(open(os.path.join(CFG, "saved.json")))["saved"]
    apps = {a.get("desktop") or a["command"][-1]: a for a in saved[0]["apps"]}
    check("una se reconoce por su .desktop y otra por su comando y su carpeta",
          "xfspaces-test-app.desktop" in apps and "xfspaces-save-command" in apps
          and apps["xfspaces-save-command"].get("cwd") == WORK, f"{saved}")
    r = run("saved")
    check("saved las lista", "prueba" in r.stdout and "Xfspaces Test App" in r.stdout, r.stdout)

    go(start_active)
    r = run("restore", "prueba", "--keep")
    got = wait_windows(2)
    check("restore las abre en un workspace vacío y va a él",
          sorted(got) == ["xfspaces-save-command", "xfspaces-save-desktop"]
          and set(got.values()) == {last} and screen.get_active_workspace().get_number() == last,
          f"{got} activo={screen.get_active_workspace().get_number()} {r.stderr}")
    check("con --keep sigue guardado", "prueba" in run("saved").stdout)

    r = run("save", "--keep-open")
    check("save --keep-open no cierra nada, y el nombre no se repite",
          len(windows()) == 2 and len(json.load(open(os.path.join(CFG, "saved.json")))["saved"])
          == 2, f"{windows()} {r.stderr}")
    r1 = run("saved", "forget", "prueba")       # por su nombre
    r2 = run("saved", "forget", "1")            # y el que queda, por su número
    check("saved forget los olvida, por nombre o por número",
          r1.returncode == 0 and r2.returncode == 0
          and "There are no saved" in run("saved").stdout, f"{r1.stderr}{r2.stderr}")
    r = run("restore", "nada")
    check("restore de algo que no existe falla y lo dice",
          r.returncode == 1 and "Nothing saved" in r.stderr, r.stderr)
    busy = next((w.get_workspace().get_number() for w in screen.get_windows()
                 if w.get_workspace() and w.get_window_type() == Wnck.WindowType.NORMAL
                 and not w.is_pinned() and not w.get_name().startswith("xfspaces-save-")), None)
    if busy is not None:
        r = run("save", str(busy + 1), "--keep-open", "--name", "sin-cerrar")
        check("save funciona también en un workspace con tus ventanas (sin cerrarlas)",
              r.returncode == 0, r.stderr)
        run("saved", "forget", "sin-cerrar")
finally:
    for w in screen.get_windows():
        if w.get_name().startswith("xfspaces-save-"):
            w.close(GdkX11.x11_get_server_time(invisible.get_window()))
    for h in helpers:
        h.terminate()
    pump(1.0)
    subprocess.run(["pkill", "-f", f"{SELF} --window"], capture_output=True)
    pump(0.3)
    if screen.get_workspace_count() != start_count:
        screen.change_workspace_count(start_count)
        pump(1.0)
    if xfconf("-p", "/general/workspace_names") != start_names:
        names = [ln for ln in start_names.splitlines()[2:] if ln.strip()]
        args = []
        for name in names:
            args += ["-t", "string", "-s", name]
        xfconf("-p", "/general/workspace_names", *args)
    go(start_active)
    if was_running:
        subprocess.run([real, "start"], env=real_env, capture_output=True)
check("no quedan ventanas de prueba", windows() == {}, f"{windows()}")
check("la cantidad de workspaces quedó como estaba",
      screen.get_workspace_count() == start_count)
check("el workspace activo quedó como estaba",
      screen.get_active_workspace().get_number() == start_active)
if was_running:
    check("tu daemon volvió a iniciarse", subprocess.run(
        [real, "status"], env=real_env, capture_output=True).returncode == 0)
sys.exit(1 if fails else 0)
