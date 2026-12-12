"""xfconf, la configuración de XFCE: por D-Bus o con xfconf-query."""
import subprocess

from .util import log

XF_NAME, XF_PATH, XF_IFACE = "org.xfce.Xfconf", "/org/xfce/Xfconf", "org.xfce.Xfconf"
# Lo que hace xfwm4 con una ventana de otro workspace que pide el foco: traerla
# (bring, de fábrica), ir a ella (switch) o nada (none).
ACTIVATE = ("xfwm4", "/general/activate_action")


def xfconf_call(bus, method, args, reply=None, timeout=3000):
    """Llama a un método de xfconf por D-Bus (reply: el tipo de la respuesta)."""
    from gi.repository import Gio, GLib
    return bus.call_sync(XF_NAME, XF_PATH, XF_IFACE, method, args,
                         GLib.VariantType(reply) if reply else None,
                         Gio.DBusCallFlags.NONE, timeout, None)


def set_workspace_name(n, name):
    """Cambia el nombre del workspace n en la lista de xfwm4 (xfconf), si no
    lo tiene ya. Los demás nombres quedan como están."""
    from gi.repository import Gio, GLib
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    args = ("xfwm4", "/general/workspace_names")
    try:
        names = xfconf_call(bus, "GetProperty", GLib.Variant("(ss)", args), "(v)",
                            timeout=2000).unpack()[0]
    except GLib.Error:
        names = []
    names = [str(x) for x in names] if isinstance(names, list) else []
    if n < len(names) and names[n] == name:
        return
    names += [""] * (n + 1 - len(names))
    names[n] = name
    try:
        xfconf_call(bus, "SetProperty", GLib.Variant("(ssv)", (*args, GLib.Variant(
            "av", [GLib.Variant("s", x) for x in names]))), timeout=2000)
    except GLib.Error as e:
        log(f"workspace_names: {e.message}")


def read_channel(channel):
    """Las propiedades de un canal de xfconf: {propiedad: valor (texto)}."""
    try:
        out = subprocess.run(["xfconf-query", "-c", channel, "-l", "-v"],
                             capture_output=True, text=True, timeout=5).stdout
    except (OSError, subprocess.TimeoutExpired):
        return {}
    props = {}
    for line in out.splitlines():
        parts = line.split(None, 1)
        if parts:
            props[parts[0]] = parts[1].strip() if len(parts) > 1 else ""
    return props


def get_property(channel, prop):
    """El valor de una propiedad de xfconf, o None si no está o falla."""
    from gi.repository import Gio, GLib
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        return xfconf_call(bus, "GetProperty", GLib.Variant("(ss)", (channel, prop)), "(v)",
                           timeout=2000).unpack()[0]
    except GLib.Error:
        return None


def set_string(channel, prop, value):
    """Cambia una propiedad de texto de xfconf. ¿Se pudo?"""
    from gi.repository import Gio, GLib
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
        xfconf_call(bus, "SetProperty", GLib.Variant("(ssv)", (channel, prop,
                                                               GLib.Variant("s", value))))
        return True
    except GLib.Error as e:
        log(f"{channel} {prop}: {e.message}")
        return False


def watch_property(channel, prop, callback):
    """Llama a callback() cuando cambia la propiedad. Devuelve una función que
    deja de mirarla."""
    from gi.repository import Gio
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)

    def on_signal(_c, _s, _p, _i, _n, params):
        ch, name = params.unpack()[:2]
        if ch == channel and name == prop:
            callback()
    sid = bus.signal_subscribe(XF_NAME, XF_IFACE, "PropertyChanged", XF_PATH, None,
                               Gio.DBusSignalFlags.NONE, on_signal)
    # quitar la propiedad (volver al valor por omisión) también cuenta
    rid = bus.signal_subscribe(XF_NAME, XF_IFACE, "PropertyRemoved", XF_PATH, None,
                               Gio.DBusSignalFlags.NONE, on_signal)
    return lambda: (bus.signal_unsubscribe(sid), bus.signal_unsubscribe(rid))
