#!/usr/bin/env python3
"""Prueba los avisos del selector en el panel real: una ventana de prueba
(un ícono magenta, identificada por su XID) pasa a otro workspace y pide
atención; se captura el panel con y sin el aviso, y la ventana se cierra.
El workspace activo no cambia.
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
screen = Wnck.Screen.get_default()


def pump(seconds):
    end = time.time() + seconds
    while time.time() < end:
        while Gtk.events_pending():
            Gtk.main_iteration()
        time.sleep(0.02)


def shoot(name):
    """Cada panel (ventana DOCK de xfce4-panel), recortado."""
    pump(0.6)
    root = Gdk.get_default_root_window()
    for i, win in enumerate(w for w in screen.get_windows()
                            if w.get_window_type() == Wnck.WindowType.DOCK):
        x, y, w, h = win.get_geometry()
        pb = Gdk.pixbuf_get_from_window(root, x, y, w, h)
        if pb is not None:
            pb.savev(os.path.join(OUT, f"{name}-panel{i}.png"), "png", [], [])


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
fails = 0
try:
    wwin.move_to_workspace(target)
    pump(1.0)
    shoot("1-sin-aviso")
    win.set_urgency_hint(True)
    pump(0.5)
    screen.force_update()
    print("needs_attention:", wwin.needs_attention(), "en", wwin.get_workspace().get_name())
    shoot("2-con-aviso")
    win.set_urgency_hint(False)
    shoot("3-aviso-quitado")
finally:
    win.destroy()
    pump(0.8)
    screen.force_update()
    if screen.get_active_workspace().get_number() != start:
        print("FAIL el workspace activo cambió")
        fails += 1
print("capturas en", OUT)
sys.exit(fails)
