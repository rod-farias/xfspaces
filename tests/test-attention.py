#!/usr/bin/env python3
"""Prueba los avisos del selector en el panel real: una ventana de prueba
(un ícono magenta, identificada por su XID) pasa a otro workspace y pide
atención; se captura el panel con y sin el aviso, que tiene que verse, y la
ventana se cierra. El workspace activo no cambia (no lo cambies durante la
prueba, unos 15 segundos). Las capturas se comparan: un reloj con segundos u
otra cosa que se mueva en el panel puede dar un cambio de más.
Uso: test-attention.py carpeta-de-capturas
"""
import os
import sys
import time

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Wnck", "3.0")
from gi.repository import Gdk, GdkPixbuf, Gtk, Wnck  # noqa: E402

OUT = os.path.abspath(sys.argv[1])
os.makedirs(OUT, exist_ok=True)
# El daemon devuelve una ventana que cambia de workspace recién abierta
# (KEEP_SECONDS, en xfspaces/daemon/keep.py): se espera a que deje de mirarla.
KEEP_WAIT = 10
screen = Wnck.Screen.get_default()
fails = 0


def check(what, ok, detail=""):
    global fails
    print(("ok   " if ok else "FAIL ") + what + (f" ({detail})" if detail and not ok else ""))
    fails += not ok


def pump(seconds):
    end = time.time() + seconds
    while time.time() < end:
        while Gtk.events_pending():
            Gtk.main_iteration()
        time.sleep(0.02)


def shoot(name):
    """Cada panel (ventana DOCK de xfce4-panel), recortado. Devuelve sus píxeles."""
    pump(0.6)
    pixels = []
    root = Gdk.get_default_root_window()
    for i, win in enumerate(w for w in screen.get_windows()
                            if w.get_window_type() == Wnck.WindowType.DOCK):
        x, y, w, h = win.get_geometry()
        pb = Gdk.pixbuf_get_from_window(root, x, y, w, h)
        if pb is not None:
            pb.savev(os.path.join(OUT, f"{name}-panel{i}.png"), "png", [], [])
            pixels.append(pb.get_pixels())
    return pixels


icon = GdkPixbuf.Pixbuf.new(GdkPixbuf.Colorspace.RGB, True, 8, 48, 48)
icon.fill(0xff00ffff)
win = Gtk.Window(title="xfspaces-attention-test")
win.set_icon(icon)
win.set_wmclass("xfspaces-attention-test", "XfspacesAttentionTest")
win.set_default_size(300, 200)
win.show_all()
pump(1.5)
screen.force_update()
xid = win.get_window().get_xid()
wwin = Wnck.Window.get(xid)
start = screen.get_active_workspace().get_number()
target = screen.get_workspace((start + 1) % screen.get_workspace_count())
try:
    pump(KEEP_WAIT)
    wwin.move_to_workspace(target)
    pump(1.0)
    before = shoot("1-sin-aviso")
    win.set_urgency_hint(True)
    pump(0.5)
    screen.force_update()
    where = wwin.get_workspace()
    check("la ventana sigue en el otro workspace", where == target,
          where.get_name() if where else "ninguno")
    check("pide atención", wwin.needs_attention())
    active = screen.get_active_workspace()
    check("el workspace activo no cambió", active.get_number() == start,
          f"{screen.get_workspace(start).get_name()} → {active.get_name()}")
    check("el panel muestra el aviso", shoot("2-con-aviso") != before)
    win.set_urgency_hint(False)
    check("y lo quita", shoot("3-aviso-quitado") == before)
finally:
    win.destroy()
    pump(0.8)
print("capturas en", OUT)
sys.exit(1 if fails else 0)
