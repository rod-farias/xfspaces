#!/usr/bin/env python3
"""Muestra u oculta el escritorio (como Ctrl+Alt+D). Uso: show-desktop.py on|off"""
import sys

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Wnck", "3.0")
from gi.repository import Gtk, Wnck  # noqa: E402

screen = Wnck.Screen.get_default()
screen.force_update()
screen.toggle_showing_desktop(sys.argv[1] == "on")
while Gtk.events_pending():
    Gtk.main_iteration()
