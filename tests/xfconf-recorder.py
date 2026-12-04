#!/usr/bin/env python3
"""Registra cada cambio de un canal de xfconf como: tiempo<TAB>clave<TAB>valor."""
import sys
import time

from gi.repository import Gio, GLib

channel = sys.argv[1]
bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)


def on_signal(_c, _s, _p, _i, _sig, params):
    ch, prop, value = params.unpack()
    if ch == channel:
        print(f"{time.time():.6f}\t{prop}\t{value}", flush=True)


bus.signal_subscribe("org.xfce.Xfconf", "org.xfce.Xfconf", "PropertyChanged",
                     "/org/xfce/Xfconf", None, Gio.DBusSignalFlags.NONE, on_signal)
loop = GLib.MainLoop()
GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, 15, loop.quit)
loop.run()
