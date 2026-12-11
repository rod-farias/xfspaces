#!/usr/bin/env python3
"""Prueba el ícono de xfspaces en la bandeja de estado (xfspaces tray) con una
configuración aislada (configuración, PID, Autoarranque propios) y un daemon
aislado con todas las características apagadas. Mira lo que ve la bandeja por
D-Bus (StatusNotifierItem y su menú, dbusmenu): el ícono activo y en pausa, el
menú y sus clics, el clic del medio, un segundo proceso, y que al desactivarlo
se cierra y borra su entrada de Autoarranque. Tu daemon y tu configuración no
se tocan; durante la prueba se ve un segundo ícono de xfspaces en la bandeja.
Uso: test-tray.py carpeta-de-trabajo
"""
import json
import os
import shutil
import signal
import subprocess
import sys
import time

from gi.repository import Gio, GLib

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROG = os.path.join(ROOT, "bin", "xfspaces")
WORK = os.path.abspath(sys.argv[1])
shutil.rmtree(WORK, ignore_errors=True)
CFG = os.path.join(WORK, "cfg")
os.makedirs(CFG)
with open(os.path.join(CFG, "features.json"), "w") as f:
    json.dump({k: False for k in ("assign", "launch", "wallpaper", "icons", "auto", "actions",
                                  "focus", "osd", "fullscreen")}, f)
ENV = dict(os.environ, XFSPACES_CONFIG=CFG, XFSPACES_STATE=os.path.join(WORK, "state"),
           XFSPACES_PIDFILE=os.path.join(WORK, "x.pid"),
           XFSPACES_AUTOSTART=os.path.join(WORK, "autostart"),
           XFSPACES_DESKTOP=os.path.join(WORK, "Escritorio"),
           XFSPACES_DESKTOPS=os.path.join(WORK, "desktops"),
           XFSPACES_CHANNEL="xfspaces-test-tray", LANGUAGE="en")
TRAY_PID = os.path.join(WORK, "x-tray.pid")
AUTOSTART = os.path.join(WORK, "autostart", "xfspaces-tray.desktop")
bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
fails = 0


def known_items():
    """Las bandejas del panel anotan cada ícono que ven (known-items): las de
    ahora, para dejarlas igual al terminar."""
    out = subprocess.run(["xfconf-query", "-c", "xfce4-panel", "-l"], capture_output=True,
                         text=True).stdout.split()
    props = {}
    for p in out:
        if p.endswith("/known-items"):
            r = subprocess.run(["xfconf-query", "-c", "xfce4-panel", "-p", p],
                               capture_output=True, text=True).stdout.splitlines()
            props[p] = [x for x in r[2:] if x]       # "Value is an array with N items:", ""
    return props


def restore_known_items(before):
    for p, items in known_items().items():
        if p in before and items != before[p]:
            args = [a for x in before[p] for a in ("-t", "string", "-s", x)]
            subprocess.run(["xfconf-query", "-c", "xfce4-panel", "-p", p, "-a", *args])


KNOWN_ITEMS = known_items()


def check(desc, ok):
    global fails
    print(f"  {'PASS' if ok else 'FAIL'}  {desc}")
    fails += not ok


def xf(*args):
    return subprocess.run([sys.executable, PROG, *args], env=ENV, capture_output=True,
                          text=True, timeout=30)


def tray_pid():
    try:
        pid = int(open(TRAY_PID).read())
        os.kill(pid, 0)
        return pid
    except (OSError, ValueError):
        return None


def call(dest, path, iface, method, args=None, reply=None):
    return bus.call_sync(dest, path, iface, method, args, reply and GLib.VariantType(reply),
                         Gio.DBusCallFlags.NONE, 3000, None).unpack()


def our_item():
    """El StatusNotifierItem del proceso de prueba: (nombre en el bus, ruta)."""
    pid = tray_pid()
    items = call("org.kde.StatusNotifierWatcher", "/StatusNotifierWatcher",
                 "org.freedesktop.DBus.Properties", "Get",
                 GLib.Variant("(ss)", ("org.kde.StatusNotifierWatcher",
                                       "RegisteredStatusNotifierItems")), "(v)")[0]
    for entry in items:
        name, _sep, path = entry.partition("/")
        try:
            owner_pid = call("org.freedesktop.DBus", "/org/freedesktop/DBus",
                             "org.freedesktop.DBus", "GetConnectionUnixProcessID",
                             GLib.Variant("(s)", (name,)), "(u)")[0]
        except GLib.Error:
            continue
        if owner_pid == pid:
            return name, "/" + path
    return None


def prop(item, name):
    return call(item[0], item[1], "org.freedesktop.DBus.Properties", "Get",
                GLib.Variant("(ss)", ("org.kde.StatusNotifierItem", name)), "(v)")[0]


def menu_items(item):
    """Las entradas del primer nivel del menú: [(id, etiqueta, toggle-state)]."""
    path = prop(item, "Menu")
    layout = call(item[0], path, "com.canonical.dbusmenu", "GetLayout",
                  GLib.Variant("(iias)", (0, 1, [])), "(u(ia{sv}av))")[1]
    out = []
    for child in layout[2]:
        cid, props, _children = child
        out.append((cid, props.get("label", ""), props.get("toggle-state")))
    return path, out


def click(item, label):
    path, items = menu_items(item)
    cid = next(i for i, text, _s in items if text.replace("_", "") == label)
    call(item[0], path, "com.canonical.dbusmenu", "Event",
         GLib.Variant("(isvu)", (cid, "clicked", GLib.Variant("i", 0), 0)))


def wait(cond, secs=5.0):
    end = time.time() + secs
    while time.time() < end:
        try:
            value = cond()
        except (GLib.Error, StopIteration, OSError, TypeError):
            value = None
        if value:
            return value
        time.sleep(0.2)
    return None


try:
    print("== Sin activar")
    r = xf("tray")
    check("xfspaces tray sin activarlo termina enseguida, sin error", r.returncode == 0
          and tray_pid() is None)

    print("== Activar")
    r = xf("tray", "on")
    check("xfspaces tray on responde", r.returncode == 0 and "on" in r.stdout)
    check("se anota en features.json",
          json.load(open(os.path.join(CFG, "features.json"))).get("tray") is True)
    entry = open(AUTOSTART).read() if os.path.exists(AUTOSTART) else ""
    check("crea su entrada de Autoarranque", f"Exec={PROG} tray" in entry
          and "Icon=xfspaces" in entry)
    item = wait(lambda: tray_pid() and our_item())
    check("el ícono aparece en la bandeja (StatusNotifierWatcher)", item is not None)
    if item is None:
        sys.exit(1)
    check("en pausa, el ícono de pausa", prop(item, "IconName") == "xfspaces-paused-symbolic")
    _path, items = menu_items(item)
    labels = [text for _i, text, _s in items]
    check("el ícono dice que está en pausa y el menú ofrece reanudar",
          prop(item, "Title") == "xfspaces: paused" and "Resume xfspaces" in labels)
    check("los títulos del menú van sin marcado", not any("<b>" in t for t in labels))

    print("== Otro proceso")
    first = tray_pid()
    r = xf("tray")
    check("un segundo xfspaces tray termina sin abrir otro ícono",
          r.returncode == 0 and tray_pid() == first)

    print("== El daemon")
    click(item, "Resume xfspaces")
    check("Reanudar en el menú inicia el daemon",
          wait(lambda: xf("status").returncode == 0, 8) is not None)
    check("el ícono pasa a activo",
          wait(lambda: prop(item, "IconName") == "xfspaces-symbolic") is not None)
    check("el menú ofrece pausar",
          wait(lambda: "Pause xfspaces" in [t for _i, t, _s in menu_items(item)[1]]) is not None)
    call(item[0], item[1], "org.kde.StatusNotifierItem", "SecondaryActivate",
         GLib.Variant("(ii)", (0, 0)))
    check("el clic del medio pausa",
          wait(lambda: xf("status").returncode == 3, 8) is not None)
    check("el ícono vuelve a pausa",
          wait(lambda: prop(item, "IconName") == "xfspaces-paused-symbolic") is not None)

    print("== La configuración")
    xf("assign", "on")

    def assign_checked():
        items = menu_items(item)[1]
        return any(t == "Application workspaces" and state == 1 for _i, t, state in items)
    check("el menú se rearma al cambiar la configuración", wait(assign_checked) is not None)

    print("== Desactivar")
    pid = tray_pid()
    r = xf("tray", "off")
    check("xfspaces tray off responde", r.returncode == 0)
    check("el proceso termina", wait(lambda: tray_pid() is None) is not None)
    check("borra su entrada de Autoarranque", not os.path.exists(AUTOSTART))
    check("deja de estar en la bandeja", wait(lambda: our_item() is None) is not None)
    check("borra su archivo de PID", not os.path.exists(TRAY_PID))

    print("== Rearmar el menú sin avisos de GTK")
    # la opción, sin "tray on" (que abriría otro): va este, con su salida
    data = dict(json.load(open(os.path.join(CFG, "features.json"))), tray=True)
    json.dump(data, open(os.path.join(CFG, "features.json"), "w"))
    tray = subprocess.Popen([sys.executable, PROG, "tray"], env=ENV, stdout=subprocess.DEVNULL,
                            stderr=subprocess.PIPE, text=True)
    wait(lambda: tray_pid() and our_item())
    for n in range(3):                      # cada cambio en la configuración rearma el menú
        json.dump(dict(data, assign=bool(n % 2)), open(os.path.join(CFG, "features.json"), "w"))
        time.sleep(1)
    tray.send_signal(signal.SIGTERM)
    err = tray.communicate(timeout=10)[1]
    check("rearmar el menú no deja Gtk-CRITICAL", "CRITICAL" not in err)

    print("== Desactivar desde features.json")
    xf("tray", "on")
    wait(tray_pid)
    data = json.load(open(os.path.join(CFG, "features.json")))
    data["tray"] = False
    json.dump(data, open(os.path.join(CFG, "features.json"), "w"))
    check("con la opción apagada en la configuración, el proceso termina",
          wait(lambda: tray_pid() is None) is not None)
finally:
    for pid_file in (TRAY_PID, os.path.join(WORK, "x.pid")):
        try:
            os.kill(int(open(pid_file).read()), signal.SIGTERM)
        except (OSError, ValueError):
            pass
    time.sleep(1)
    restore_known_items(KNOWN_ITEMS)
print("== Resultado:", "todo PASS" if not fails else f"{fails} FAIL")
sys.exit(1 if fails else 0)
