#!/usr/bin/env python3
"""Prueba que una ventana a pantalla completa vaya a su propio workspace.

Usa un daemon aislado (configuración, PID y carpetas propias, solo con esta
característica) y ventanas de prueba identificadas por su XID. Agrega y quita
un workspace al final. Tu daemon (si está corriendo) se pausa durante la
prueba, porque con los workspaces automáticos también reaccionaría, y se
vuelve a iniciar al final. Deja la cantidad de workspaces, sus nombres y el
workspace activo como estaban.
Uso: test-fullscreen.py carpeta-de-trabajo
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
    pump(0.6)


def active():
    pump()
    return screen.get_active_workspace().get_number()


def count():
    pump()
    return screen.get_workspace_count()


def where(w):
    pump()
    return w.get_workspace().get_number() if w.get_workspace() else None


def check(what, ok, detail=""):
    global fails
    print(("ok   " if ok else "FAIL ") + what + (f" ({detail})" if detail and not ok else ""))
    fails += not ok


def xfconf(*args):
    return subprocess.run(["xfconf-query", "-c", "xfwm4", *args],
                          capture_output=True, text=True).stdout


def test_window(title, ws):
    win = Gtk.Window(title=title)
    win.set_default_size(260, 160)
    win.show_all()
    pump(1.2)
    w = Wnck.Window.get(win.get_window().get_xid())
    w.move_to_workspace(screen.get_workspace(ws))
    pump(0.3)
    return win, w


def new_window(title):
    """Una ventana que se queda donde la pone xfwm4 (en el workspace activo)."""
    win = Gtk.Window(title=title)
    win.set_default_size(260, 160)
    win.show_all()
    windows.append(win)
    pump(1.2)
    return win, Wnck.Window.get(win.get_window().get_xid())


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
a = start_active
with open(os.path.join(CFG, "features.json"), "w") as f:
    json.dump({"assign": False, "launch": False, "wallpaper": False, "icons": False,
               "auto": False, "focus": False, "actions": False, "osd": False,
               "fullscreen": True}, f)
env = dict(os.environ, XFSPACES_CONFIG=CFG, XFSPACES_STATE=os.path.join(WORK, "state"),
           XFSPACES_DATA=os.path.join(WORK, "data"), XFSPACES_PIDFILE=os.path.join(WORK, "x.pid"),
           XFSPACES_DESKTOP=os.path.join(WORK, "Escritorio"),
           XFSPACES_DESKTOPS=os.path.join(WORK, "desktops"), LANGUAGE="en")
daemon = subprocess.Popen([sys.executable, PROG, "daemon"], env=env,
                          stdout=subprocess.DEVNULL, stderr=open(os.path.join(WORK, "log"), "w"))
windows = []
try:
    pump(1.5)
    # un último workspace vacío: si el último tiene tus ventanas, uno nuevo al
    # final (al terminar, la cantidad vuelve a la de antes)
    last = count() - 1
    if any(w.get_workspace() and w.get_workspace().get_number() == last and not w.is_pinned()
           and w.get_window_type() == Wnck.WindowType.NORMAL for w in screen.get_windows()):
        screen.change_workspace_count(count() + 1)
        end = time.time() + 3
        while time.time() < end and count() == last + 1:
            pump(0.1)
        last = count() - 1
    # ocupado por una ventana de prueba: hay que agregar uno
    blocker, wb = test_window("xfspaces-fs-blocker", last)
    w1win, w1 = test_window("xfspaces-fs-1", a)
    w2win, w2 = test_window("xfspaces-fs-2", a)
    windows += [blocker, w1win, w2win]
    go(a)
    n = count()
    w1win.fullscreen()
    pump(1.5)
    check("a pantalla completa: va a un workspace nuevo al final, y tú con ella",
          count() == n + 1 and where(w1) == n and active() == n,
          f"n={count()} ventana={where(w1)} activo={active()}")
    w1win.unfullscreen()
    pump(1.2)
    check("al salir vuelve a su workspace, y tú con ella", where(w1) == a and active() == a,
          f"ventana={where(w1)} activo={active()}")
    check("y se quita el workspace agregado", count() == n, f"{count()}")

    # el último está vacío: va ahí sin agregar
    blocker.destroy()
    windows.remove(blocker)
    pump(0.5)
    w1win.fullscreen()
    pump(1.2)
    check("con el último vacío, va ahí sin agregar otro",
          count() == n and where(w1) == n - 1 and active() == n - 1,
          f"n={count()} ventana={where(w1)} activo={active()}")
    go(a)
    w1win.unfullscreen()
    pump(1.0)
    check("si sale mientras miras otro workspace, vuelve sin llevarte",
          where(w1) == a and active() == a, f"ventana={where(w1)} activo={active()}")

    # otra ventana de la misma aplicación aparece en el de pantalla completa:
    # vuelve con ella
    w1win.fullscreen()
    pump(1.2)
    own = where(w1)
    w4win, w4 = new_window("xfspaces-fs-4")
    check("una ventana nueva de la aplicación aparece en el de pantalla completa",
          own != a and where(w4) == own, f"pantalla completa={own} nueva={where(w4)}")
    w1win.unfullscreen()
    pump(1.2)
    check("al salir, las dos vuelven a su workspace, y tú con ellas",
          where(w1) == a and where(w4) == a and active() == a,
          f"ventana={where(w1)} nueva={where(w4)} activo={active()}")
    w4win.destroy()
    windows.remove(w4win)

    # como el cuentagotas de Coloryard: la aplicación muestra otra ventana y
    # cierra la de pantalla completa
    w1win.fullscreen()
    pump(1.2)
    w5win, w5 = new_window("xfspaces-fs-5")
    w1win.destroy()
    windows.remove(w1win)
    pump(0.8)
    check("si la cierras a pantalla completa, vuelves a su workspace", active() == a,
          f"activo={active()}")
    check("y la ventana que apareció mientras tanto vuelve también", where(w5) == a,
          f"nueva={where(w5)}")
    w5win.destroy()
    windows.remove(w5win)

    # sola en su workspace (el último, vacío): se queda
    alone = count() - 1
    w2.move_to_workspace(screen.get_workspace(alone))
    go(alone)
    n = count()
    w2win.fullscreen()
    pump(1.2)
    check("sola en su workspace, se queda ahí", where(w2) == alone and active() == alone
          and count() == n, f"ventana={where(w2)} activo={active()} n={count()}")
    w2win.unfullscreen()
    pump(0.5)

    # con los workspaces automáticos, el último es fijo: aunque esté vacío no se usa
    w2.move_to_workspace(screen.get_workspace(a))
    w3win, w3 = test_window("xfspaces-fs-3", a)
    windows.append(w3win)
    go(a)
    n = count()
    with open(os.path.join(CFG, "auto.json"), "w") as f:
        json.dump({"fixed": n}, f)
    with open(os.path.join(CFG, "features.json")) as f:
        features = json.load(f)
    with open(os.path.join(CFG, "features.json"), "w") as f:
        json.dump(dict(features, auto=True), f)
    pump(1.5)
    w3win.fullscreen()
    pump(1.5)
    check("con los automáticos, no ocupa uno fijo vacío: va a uno nuevo",
          count() == n + 1 and where(w3) == n and active() == n,
          f"n={count()} ventana={where(w3)} activo={active()}")
    w3win.unfullscreen()
    pump(5)
    check("al salir vuelve, y los automáticos quitan el nuevo",
          where(w3) == a and active() == a and count() == n,
          f"ventana={where(w3)} activo={active()} n={count()}")
finally:
    for w in windows:
        w.destroy()
    daemon.terminate()
    daemon.wait(5)
    pump(0.3)
    if count() != start_count:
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
check("la cantidad de workspaces quedó como estaba", count() == start_count, f"{count()}")
check("los nombres quedaron como estaban",
      xfconf("-p", "/general/workspace_names") == start_names)
check("el workspace activo quedó como estaba", active() == start_active)
if was_running:
    check("tu daemon volvió a iniciarse", subprocess.run(
        [real, "status"], env=real_env, capture_output=True).returncode == 0)
sys.exit(1 if fails else 0)
