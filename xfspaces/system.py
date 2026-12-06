"""Lo que cambian las acciones de los workspaces fuera de xfspaces: No
molestar (xfce4-notifyd), la distribución del teclado (setxkbmap), la salida
de audio (pactl o wpctl) y los reproductores (MPRIS, por D-Bus)."""
import gettext
import os
import re
import shutil
import subprocess

from .paths import MPRIS_PREFIX, NOTIFYD_CHANNEL, PACTL, SETXKBMAP, WPCTL, XKB_RULES


def notifyd_installed():
    import glob
    return bool(shutil.which("xfce4-notifyd-config")
                or glob.glob("/usr/lib*/**/xfce4/notifyd/xfce4-notifyd", recursive=True))


def action_support():
    """Qué acciones se pueden usar: {acción: el programa que falta, o None}."""
    return {"dnd": None if NOTIFYD_CHANNEL != "xfce4-notifyd" or notifyd_installed()
            else "xfce4-notifyd",
            "layout": None if shutil.which(SETXKBMAP) else "setxkbmap",
            "sink": None if audio_tool() else "pactl / wpctl"}


def audio_tool():
    """El programa para cambiar la salida de audio: pactl (PulseAudio o
    PipeWire), wpctl (PipeWire con WirePlumber), o None."""
    for tool in (PACTL, WPCTL):
        if shutil.which(tool):
            return tool
    return None


def _run(*argv):
    try:
        r = subprocess.run(argv, capture_output=True, text=True, timeout=5,
                           env=dict(os.environ, LC_ALL="C"))
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout if r.returncode == 0 else None


def _wpctl_node(ref):
    """(id, node.name, node.description) de un nodo de wpctl."""
    out = _run(WPCTL, "inspect", str(ref)) or ""
    m_id = re.match(r"id (\d+)", out)
    props = dict(re.findall(r'^\s*\*?\s*(node\.(?:name|description)) = "(.*)"$', out, re.M))
    if not m_id or "node.name" not in props:
        return None
    return int(m_id.group(1)), props["node.name"], props.get("node.description",
                                                             props["node.name"])


def audio_sinks():
    """[{"name", "desc", "id"}] de las salidas de audio."""
    tool = audio_tool()
    sinks = []
    if tool == PACTL:
        name = None
        for line in (_run(PACTL, "list", "sinks") or "").splitlines():
            line = line.strip()
            if line.startswith("Name:"):
                name = line.split(":", 1)[1].strip()
            elif line.startswith("Description:") and name:
                sinks.append({"name": name, "desc": line.split(":", 1)[1].strip(), "id": None})
                name = None
    elif tool == WPCTL:
        section = sub = None
        for line in (_run(WPCTL, "status") or "").splitlines():
            text = line.strip(" │├└─")
            if line and not line[0].isspace() and line[0] not in "│├└":
                section = text                  # Audio, Video, Settings…
                continue
            if text.endswith(":"):
                sub = text[:-1]
                continue
            m = re.match(r"\*?\s*(\d+)\.\s", text)
            if section == "Audio" and sub == "Sinks" and m:
                node = _wpctl_node(m.group(1))
                if node:
                    sinks.append({"id": node[0], "name": node[1], "desc": node[2]})
    return sinks


def audio_default():
    """El nombre de la salida de audio actual, o None."""
    tool = audio_tool()
    if tool == PACTL:
        out = _run(PACTL, "get-default-sink")
        if out and out.strip():
            return out.strip()
        m = re.search(r"^Default Sink: (.+)$", _run(PACTL, "info") or "", re.M)
        return m.group(1).strip() if m else None
    if tool == WPCTL:
        node = _wpctl_node("@DEFAULT_AUDIO_SINK@")
        return node[1] if node else None
    return None


def audio_set(name):
    """Pone esa salida de audio, si está conectada. ¿Se pudo?"""
    tool = audio_tool()
    if tool == PACTL:
        return _run(PACTL, "set-default-sink", name) is not None
    if tool == WPCTL:
        for sink in audio_sinks():
            if sink["name"] == name:
                return _run(WPCTL, "set-default", str(sink["id"])) is not None
    return False


def parse_layout(text):
    """"us(intl),es" -> ["us,es", "intl,"]: como lo entiende setxkbmap. None
    si no es válida."""
    if not text:
        return None
    layouts, variants = [], []
    for part in text.replace(" ", "").split(","):
        m = re.fullmatch(r"([A-Za-z0-9_-]+)(?:\(([A-Za-z0-9_-]*)\))?", part)
        if not m:
            return None
        layouts.append(m.group(1))
        variants.append(m.group(2) or "")
    return [",".join(layouts), ",".join(variants) if any(variants) else ""]


def xkb_layouts():
    """[(código, descripción traducida)] de las distribuciones de teclado."""
    try:
        with open(XKB_RULES, encoding="utf-8") as f:
            lines = f.read().splitlines()
    except OSError:
        return []
    result, inside = [], False
    for line in lines:
        if line.startswith("!"):
            inside = line.strip() == "! layout"
            continue
        parts = line.split(None, 1)
        if inside and len(parts) == 2:
            result.append((parts[0], gettext.dgettext("xkeyboard-config", parts[1].strip())))
    return result


# ================================================================ No molestar

def dnd_get():
    r = subprocess.run(["xfconf-query", "-c", NOTIFYD_CHANNEL, "-p", "/do-not-disturb"],
                       capture_output=True, text=True)
    return r.stdout.strip() == "true"


def dnd_set(on):
    subprocess.run(["xfconf-query", "-c", NOTIFYD_CHANNEL, "-p", "/do-not-disturb",
                    "-n", "-t", "bool", "-s", "true" if on else "false"],
                   capture_output=True)


# ================================================================ teclado

def xkb_get():
    """[distribución, variante] actuales, o None."""
    try:
        r = subprocess.run([SETXKBMAP, "-query"], capture_output=True, text=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        return None
    q = dict(line.split(":", 1) for line in r.stdout.splitlines() if ":" in line)
    return [q.get("layout", "").strip(), q.get("variant", "").strip()]


def xkb_set(layout):
    try:
        subprocess.run([SETXKBMAP, "-layout", layout[0], "-variant", layout[1]],
                       capture_output=True, timeout=5)
    except (OSError, subprocess.TimeoutExpired):
        pass


# ================================================================ reproductores

class Mpris:
    """Los reproductores de música y video (MPRIS, por D-Bus)."""

    def __init__(self):
        from gi.repository import Gio
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)

    def _call(self, name, path, iface, method, args=None, reply=None):
        from gi.repository import Gio, GLib
        try:
            return self.bus.call_sync(name, path, iface, method, args,
                                      GLib.VariantType(reply) if reply else None,
                                      Gio.DBusCallFlags.NONE, 1000, None)
        except GLib.Error:
            return None

    def players(self):
        r = self._call("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
                       "ListNames", reply="(as)")
        return [n for n in (r.unpack()[0] if r else []) if n.startswith(MPRIS_PREFIX)]

    def playback(self, name):
        from gi.repository import GLib
        r = self._call(name, "/org/mpris/MediaPlayer2", "org.freedesktop.DBus.Properties", "Get",
                       GLib.Variant("(ss)", ("org.mpris.MediaPlayer2.Player", "PlaybackStatus")),
                       "(v)")
        return r.unpack()[0] if r else None

    def do(self, name, method):
        self._call(name, "/org/mpris/MediaPlayer2", "org.mpris.MediaPlayer2.Player", method)
