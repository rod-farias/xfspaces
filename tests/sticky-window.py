#!/usr/bin/env python3
"""Abre ventanas de prueba (clase StickyTest) y verifica las ventanas fijas.

Uso: sticky-window.py ARCHIVO_STICKY_JSON  esperado(on|off)
Imprime PASS/FAIL por paso y termina con código 1 si algo falla.
"""
import json
import sys
import time

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Wnck", "3.0")
from gi.repository import Gtk, Wnck  # noqa: E402

path, expected = sys.argv[1], sys.argv[2]
learn = expected == "on"
fails = 0


def pump(t=0.6):
    end = time.time() + t
    while time.time() < end:
        while Gtk.events_pending():
            Gtk.main_iteration()
        time.sleep(0.02)


def window():
    w = Gtk.Window(title="xfspaces-sticky-test")
    w.set_wmclass("stickytest", "StickyTest")
    w.show_all()
    pump()
    return w


def remembered():
    try:
        return "stickytest" in json.load(open(path))
    except (FileNotFoundError, json.JSONDecodeError):
        return False


def is_sticky():
    s = Wnck.Screen.get_default()
    s.force_update()
    return any(x.is_sticky() for x in s.get_windows() if x.get_name() == "xfspaces-sticky-test")


def check(desc, ok):
    global fails
    print(f"  {'PASS' if ok else 'FAIL'}  {desc}")
    fails += not ok


w = window()
w.stick(); pump()
check("Marcar la ventana " + ("la recuerda" if learn else "no la recuerda"), remembered() == learn)
w.unstick(); pump()
check("Desmarcarla la olvida", not remembered())
w.stick(); pump(); w.destroy(); pump()
w2 = window(); pump(1)
check("Una ventana nueva " + ("se abre fija" if learn else "no se abre fija"), is_sticky() == learn)
w2.destroy(); pump()
sys.exit(1 if fails else 0)
