#!/usr/bin/env python3
"""Prueba que el ícono de la bandeja (xfspaces tray) no pasa a un ícono antiguo
(XEmbed) cuando la bandeja se va, como al reiniciar el panel: libayatana-
appindicator lo hace si el ícono sigue ahí, y la bandeja lo anota entre sus
«ítems antiguos conocidos». Corre en un bus de sesión propio (dbus-run-session)
con una bandeja falsa (un StatusNotifierWatcher que esta prueba toma y suelta),
con configuración aislada: tu bandeja y tu xfspaces no se tocan. Mira en X que
el proceso no cree una ventana XEmbed, y que el ícono vuelve con la bandeja.
Si aun así aparece un ícono antiguo, al final se deja la lista de la bandeja
real como estaba.
Uso: test-tray-restart.py carpeta-de-trabajo [programa-xfspaces]
"""
import json
import os
import shutil
import signal
import subprocess
import sys
import time
import warnings

if "DBUS_TEST_PRIVATE" not in os.environ:
    os.environ["DBUS_TEST_PRIVATE"] = "1"
    os.environ["REAL_DBUS_SESSION_BUS_ADDRESS"] = os.environ.get("DBUS_SESSION_BUS_ADDRESS", "")
    os.execvp("dbus-run-session", ["dbus-run-session", "--", sys.executable, *sys.argv])

from gi.repository import Gio, GLib  # noqa: E402
from Xlib import X, display  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.abspath(sys.argv[1])
PROG = sys.argv[2] if len(sys.argv) > 2 else os.path.join(ROOT, "bin", "xfspaces")
shutil.rmtree(WORK, ignore_errors=True)
CFG = os.path.join(WORK, "cfg")
os.makedirs(CFG)
with open(os.path.join(CFG, "features.json"), "w") as f:
    json.dump({"tray": True}, f)
ENV = dict(os.environ, XFSPACES_CONFIG=CFG, XFSPACES_STATE=os.path.join(WORK, "state"),
           XFSPACES_PIDFILE=os.path.join(WORK, "x.pid"),
           XFSPACES_AUTOSTART=os.path.join(WORK, "autostart"),
           XFSPACES_DESKTOP=os.path.join(WORK, "Escritorio"),
           XFSPACES_DESKTOPS=os.path.join(WORK, "desktops"),
           XFSPACES_CHANNEL="xfspaces-test-tray", LANGUAGE="en")
fails = 0


def check(desc, ok):
    global fails
    print(("  ok   " if ok else "  FAIL ") + desc)
    if not ok:
        fails += 1


# xfconf está en el bus de la sesión real: se le habla por ahí (en el bus
# propio arrancaría otro xfconfd sobre los mismos archivos)
XFCONF_ENV = dict(os.environ, DBUS_SESSION_BUS_ADDRESS=os.environ["REAL_DBUS_SESSION_BUS_ADDRESS"],
                  LANGUAGE="en")


def known_items():
    """Lo que las bandejas del panel real anotan (known-items y
    known-legacy-items), para dejarlo igual al terminar."""
    out = subprocess.run(["xfconf-query", "-c", "xfce4-panel", "-l"], capture_output=True,
                         text=True, env=XFCONF_ENV).stdout.split()
    props = {}
    for p in out:
        if p.endswith("/known-items") or p.endswith("/known-legacy-items"):
            r = subprocess.run(["xfconf-query", "-c", "xfce4-panel", "-p", p],
                               capture_output=True, text=True, env=XFCONF_ENV).stdout.splitlines()
            props[p] = [x for x in r[2:] if x]
    return props


def restore_known_items(before):
    for p, items in known_items().items():
        if p in before and items != before[p]:
            args = [a for x in before[p] for a in ("-t", "string", "-s", x)]
            subprocess.run(["xfconf-query", "-c", "xfce4-panel", "-p", p, "-a", *args],
                           env=XFCONF_ENV)
            print(f"  (se devolvió {p} a como estaba)")


def pump(secs):
    end = time.time() + secs
    ctx = GLib.MainContext.default()
    while time.time() < end:
        while ctx.pending():
            ctx.iteration(False)
        time.sleep(0.02)


def wait(cond, secs=6.0):
    end = time.time() + secs
    while time.time() < end:
        pump(0.1)
        if cond():
            return True
    return False


# ---- una bandeja falsa: el StatusNotifierWatcher del panel
XML = """<node><interface name="org.kde.StatusNotifierWatcher">
  <method name="RegisterStatusNotifierItem"><arg type="s" direction="in"/></method>
  <method name="RegisterStatusNotifierHost"><arg type="s" direction="in"/></method>
  <property name="RegisteredStatusNotifierItems" type="as" access="read"/>
  <property name="IsStatusNotifierHostRegistered" type="b" access="read"/>
  <property name="ProtocolVersion" type="i" access="read"/>
  <signal name="StatusNotifierItemRegistered"><arg type="s"/></signal>
  <signal name="StatusNotifierItemUnregistered"><arg type="s"/></signal>
  <signal name="StatusNotifierHostRegistered"/>
</interface></node>"""
registered = []


def method_call(_conn, sender, _path, _iface, method, params, invocation):
    if method == "RegisterStatusNotifierItem":
        registered.append((sender, params.unpack()[0]))
    invocation.return_value(None)


def get_property(_conn, _sender, _path, _iface, name):
    return {"RegisteredStatusNotifierItems": GLib.Variant("as", []),
            "IsStatusNotifierHostRegistered": GLib.Variant("b", True),
            "ProtocolVersion": GLib.Variant("i", 0)}[name]


bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
info = Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0]
with warnings.catch_warnings():     # PyGObject prefiere otra firma; esta sirve en todas
    warnings.simplefilter("ignore")
    bus.register_object("/StatusNotifierWatcher", info, method_call, get_property, None)


def own_watcher():
    return Gio.bus_own_name_on_connection(bus, "org.kde.StatusNotifierWatcher",
                                          Gio.BusNameOwnerFlags.NONE, None, None)


# ---- en X: las ventanas XEmbed (íconos antiguos) de un proceso
xd = display.Display()
XEMBED = xd.intern_atom("_XEMBED_INFO")
WM_PID = xd.intern_atom("_NET_WM_PID")


def xembed_windows(pid):
    found, stack = [], [xd.screen().root]
    while stack:
        w = stack.pop()
        try:
            stack.extend(w.query_tree().children)
            p = w.get_full_property(WM_PID, X.AnyPropertyType)
            if p and p.value[0] == pid and w.get_full_property(XEMBED, X.AnyPropertyType):
                found.append(w.id)
        except Exception:       # ventanas que desaparecen mientras se recorre
            pass
    return found


KNOWN = known_items()
proc = None
try:
    owner = own_watcher()
    pump(0.5)
    proc = subprocess.Popen([PROG, "tray"], env=ENV)
    print("== Con la bandeja")
    check("el ícono se anota en la bandeja", wait(lambda: registered, 10))
    print("== La bandeja se va (el panel se reinicia)")
    Gio.bus_unown_name(owner)
    pump(4)
    check("el proceso sigue", proc.poll() is None)
    legacy = xembed_windows(proc.pid)
    check("no aparece un ícono antiguo (XEmbed)", not legacy)
    print("== La bandeja vuelve")
    registered.clear()
    owner = own_watcher()
    check("el ícono se vuelve a anotar", wait(lambda: registered, 10))
    check("sigue sin ícono antiguo", not xembed_windows(proc.pid))
    print("== Antes de que haya bandeja (al iniciar sesión)")
    proc.send_signal(signal.SIGTERM)
    proc.wait(5)
    Gio.bus_unown_name(owner)
    pump(0.5)
    registered.clear()
    proc = subprocess.Popen([PROG, "tray"], env=ENV)
    pump(4)
    check("sin bandeja, tampoco un ícono antiguo", not xembed_windows(proc.pid))
    owner = own_watcher()
    check("cuando la bandeja aparece, el ícono se anota", wait(lambda: registered, 10))
finally:
    if proc is not None and proc.poll() is None:
        proc.send_signal(signal.SIGTERM)
        try:
            proc.wait(5)
        except subprocess.TimeoutExpired:
            proc.terminate()
    time.sleep(1)
    restore_known_items(KNOWN)
print("== Resultado:", "todo PASS" if not fails else f"{fails} FAIL")
sys.exit(1 if fails else 0)
