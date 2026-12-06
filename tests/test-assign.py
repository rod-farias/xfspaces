#!/usr/bin/env python3
"""Prueba el workspace de cada aplicación con un daemon aislado y ventanas propias.

- Una aplicación con workspace: su primera ventana va ahí; la segunda se queda
  donde se abre (o también va, sin "solo la primera ventana").
- Una aplicación siempre visible: todas sus ventanas nuevas quedan fijas.
- Marcar "siempre visible" en una ventana no agrega su aplicación a la lista.
- Las ventanas fijas recordadas de antes (sticky.json) pasan a la lista.

No cambia de workspace ni mueve otras ventanas (lo comprueba).
Uso: test-assign.py carpeta-de-trabajo
"""
import json
import os
import subprocess
import sys
import tempfile
import time

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Wnck", "3.0")
from gi.repository import Gtk, Wnck  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix="xfspaces-assign-")
CFG = os.path.join(WORK, "cfg")
os.makedirs(CFG, exist_ok=True)
os.makedirs(os.path.join(WORK, "Escritorio"), exist_ok=True)
env = dict(os.environ, XFSPACES_CONFIG=CFG, XFSPACES_STATE=os.path.join(WORK, "state"),
           XFSPACES_PIDFILE=os.path.join(WORK, "x.pid"),
           XFSPACES_DESKTOP=os.path.join(WORK, "Escritorio"),
           XFSPACES_DESKTOPS=os.path.join(WORK, "desktops"),
           XFSPACES_DATA=os.path.join(WORK, "data"))
XFSPACES = [sys.executable, os.path.join(ROOT, "bin", "xfspaces")]


def pump(seconds):
    end = time.time() + seconds
    while time.time() < end:
        while Gtk.events_pending():
            Gtk.main_iteration()
        time.sleep(0.02)


screen = Wnck.Screen.get_default()
screen.force_update()
fails = 0


def check(desc, ok):
    global fails
    print(f"  {'PASS' if ok else 'FAIL'}  {desc}")
    fails += not ok


def where():
    screen.force_update()
    return {w.get_xid(): (w.get_workspace().get_name() if w.get_workspace() else None)
            for w in screen.get_windows()}


def features(**values):
    with open(os.path.join(CFG, "features.json"), "w") as f:
        json.dump(values, f)


def assign(*args):
    subprocess.run(XFSPACES + ["assign", *args], env=env, stdout=subprocess.DEVNULL, check=True)


def rules():
    try:
        return json.load(open(os.path.join(CFG, "assign.json")))
    except FileNotFoundError:
        return {}


opened = []


def open_window(cls):
    """Una ventana de la clase cls; devuelve su WnckWindow."""
    w = Gtk.Window(title=f"xfspaces-{cls}")
    w.set_wmclass(cls, cls.capitalize())
    w.set_default_size(200, 100)
    w.show_all()
    opened.append(w)
    pump(1.2)
    xid = w.get_window().get_xid()
    screen.force_update()
    return next(x for x in screen.get_windows() if x.get_xid() == xid)


def close_all():
    for w in opened:
        w.destroy()
    opened.clear()
    pump(0.5)


def daemon():
    p = subprocess.Popen(XFSPACES + ["daemon"], env=env, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL)
    pump(2.0)
    return p


start = screen.get_active_workspace()
target = next(w for w in screen.get_workspaces() if w != start)
before = where()

# Lo de antes: una ventana fija recordada, que debe pasar a la lista.
with open(os.path.join(CFG, "sticky.json"), "w") as f:
    json.dump({"vieja": "Vieja"}, f)
features(assign=True, **{"assign-first-only": True})
p = daemon()
try:
    check("Las ventanas fijas de antes pasan a la lista como siempre visibles",
          rules().get("vieja", {}).get("workspace") == "sticky"
          and os.path.exists(os.path.join(CFG, "sticky.json.migrado"))
          and not os.path.exists(os.path.join(CFG, "sticky.json")))

    assign("Xfspaces-ws", str(target.get_number() + 1))
    one, two = open_window("xfspaces-ws"), open_window("xfspaces-ws")
    check(f"La primera ventana va a {target.get_name()}", one.get_workspace() == target)
    check(f"La segunda se queda en {start.get_name()}", two.get_workspace() == start)
    close_all()

    features(assign=True, **{"assign-first-only": False})
    pump(0.5)
    one, two = open_window("xfspaces-ws"), open_window("xfspaces-ws")
    check("Sin «solo la primera ventana», las dos van a su workspace",
          one.get_workspace() == target and two.get_workspace() == target)
    close_all()
    features(assign=True, **{"assign-first-only": True})
    pump(0.5)

    assign("Xfspaces-fija", "siempre")
    one, two = open_window("xfspaces-fija"), open_window("xfspaces-fija")
    pump(0.5)
    check("Una aplicación siempre visible abre todas sus ventanas fijas",
          one.is_sticky() and two.is_sticky())
    close_all()

    other = open_window("xfspaces-libre")
    other.stick()
    pump(1.0)
    other.unstick()
    pump(0.5)
    check("Marcar «siempre visible» en una ventana no la agrega a la lista",
          "xfspaces-libre" not in rules())
    close_all()

    features(assign=False, **{"assign-first-only": True})
    pump(0.5)
    one = open_window("xfspaces-ws")
    check("Desactivado, la ventana se queda donde se abre", one.get_workspace() == start)
    close_all()
finally:
    close_all()
    p.terminate()
    p.wait(5)
    after = where()
    moved = {hex(k): (before[k], after.get(k)) for k in before if after.get(k) != before[k]}
    check("Ninguna otra ventana cambió de workspace", not moved)
    screen.force_update()
    check("El workspace activo no cambió", screen.get_active_workspace() == start)
sys.exit(1 if fails else 0)
