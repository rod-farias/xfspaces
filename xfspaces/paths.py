"""Dónde guarda xfspaces cada cosa, y lo que se puede cambiar con variables de
entorno XFSPACES_* (para las pruebas)."""
import os
import shutil
import sys
import tempfile

from . import APP


def xdg(var, default, *rest):
    return os.path.join(os.environ.get(var, os.path.expanduser(default)), *rest)


CONFIG_DIR = os.environ.get("XFSPACES_CONFIG", xdg("XDG_CONFIG_HOME", "~/.config", APP))
STATE_DIR = os.environ.get("XFSPACES_STATE", xdg("XDG_STATE_HOME", "~/.local/state", APP))
DATA_DIR = os.environ.get("XFSPACES_DATA",
                          xdg("XDG_DATA_HOME", "~/.local/share", APP, "wallpapers"))
RUNTIME_DIR = os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir()
PID_FILE = os.environ.get("XFSPACES_PIDFILE", os.path.join(RUNTIME_DIR, f"{APP}.pid"))


def _runtime(suffix, other):
    """Un archivo del daemon junto a PID_FILE: xfspaces<suffix> en lugar de
    xfspaces.pid (o PID_FILE<other>, si no termina en .pid)."""
    return PID_FILE[:-4] + suffix if PID_FILE.endswith(".pid") else PID_FILE + other


# Los nombres de los workspaces, como los ve el daemon.
NAMES_FILE = _runtime("-workspaces.json", ".ws")
# El workspace anterior, para xfspaces back (lo anota el daemon).
PREVIOUS_FILE = _runtime("-previous.json", ".prev")
# Con los workspaces automáticos activos, cuántos son fijos (lo lee el plugin
# del panel para mostrar el vacío del final como "+"). Sin el archivo, están
# desactivados o xfspaces está en pausa.
AUTO_RUNTIME = _runtime("-auto", ".auto")
# Lo que las acciones de los workspaces cambiaron y cómo estaba antes, para
# deshacerlo aunque el daemon se reinicie.
ACTIONS_RUNTIME = _runtime("-actions.json", ".actions")
# Lo toma el daemon mientras corre (flock): dos que arrancan a la vez, como el
# Autoarranque y el plugin del panel al primer inicio de sesión, no pasan los dos.
DAEMON_LOCK = _runtime("-daemon.lock", ".lock")
# Lo que era del último workspace quitado, para deshacerlo (undo.py).
UNDO_FILE = _runtime("-removed.json", ".removed")
# El PID del ícono de la bandeja de estado (xfspaces tray).
TRAY_PID_FILE = _runtime("-tray.pid", ".tray")

FEATURES_FILE = os.path.join(CONFIG_DIR, "features.json")
STICKY_FILE = os.path.join(CONFIG_DIR, "sticky.json")
ASSIGN_FILE = os.path.join(CONFIG_DIR, "assign.json")
WALLPAPER_FILE = os.path.join(CONFIG_DIR, "wallpaper.json")
TURN_FILE = os.path.join(STATE_DIR, "wallpaper-turn.json")
# Un cambio de numeración de los workspaces en curso (para retomarlo si se corta).
RENUMBER_FILE = os.path.join(STATE_DIR, "renumber.json")
ICONS_FILE = os.path.join(CONFIG_DIR, "icons.json")
AUTO_FILE = os.path.join(CONFIG_DIR, "auto.json")
ACTIONS_FILE = os.path.join(CONFIG_DIR, "actions.json")
SAVED_FILE = os.path.join(CONFIG_DIR, "saved.json")
# Las entradas de Autoarranque: la del daemon (la crea install.sh) y la del
# ícono de la bandeja.
AUTOSTART_DIR = os.environ.get("XFSPACES_AUTOSTART",
                               xdg("XDG_CONFIG_HOME", "~/.config", "autostart"))
DAEMON_AUTOSTART = os.path.join(AUTOSTART_DIR, f"{APP}.desktop")
# La del sistema, que instala el paquete (.deb) en /etc/xdg/autostart: rige si
# no hay una propia con el mismo nombre. Las pruebas (XFSPACES_AUTOSTART) no
# la miran.
SYSTEM_AUTOSTART_DIRS = [] if "XFSPACES_AUTOSTART" in os.environ else [
    os.path.join(d, "autostart")
    for d in (os.environ.get("XDG_CONFIG_DIRS") or "/etc/xdg").split(":") if d]
TRAY_AUTOSTART = os.path.join(AUTOSTART_DIR, f"{APP}-tray.desktop")
DESKTOPS_DIR = os.environ.get("XFSPACES_DESKTOPS",
                              xdg("XDG_DATA_HOME", "~/.local/share", APP, "desktops"))

# Canales de xfconf
DESKTOP_CHANNEL = os.environ.get("XFSPACES_CHANNEL", "xfce4-desktop")
SHORTCUTS_CHANNEL = os.environ.get("XFSPACES_SHORTCUTS_CHANNEL", "xfce4-keyboard-shortcuts")
PANEL_CHANNEL = "xfce4-panel"
FAKE_ACTIVE = os.environ.get("XFSPACES_FAKE_ACTIVE")   # solo para pruebas
# Lo que tocan las acciones de los workspaces (cambiables para las pruebas)
NOTIFYD_CHANNEL = os.environ.get("XFSPACES_NOTIFYD_CHANNEL", "xfce4-notifyd")
SETXKBMAP = os.environ.get("XFSPACES_SETXKBMAP", "setxkbmap")
PACTL = os.environ.get("XFSPACES_PACTL", "pactl")
WPCTL = os.environ.get("XFSPACES_WPCTL", "wpctl")
MPRIS_PREFIX = os.environ.get("XFSPACES_MPRIS", "org.mpris.MediaPlayer2.")
XKB_RULES = "/usr/share/X11/xkb/rules/evdev.lst"

# El programa xfspaces que se está ejecutando (lo fija bin/xfspaces).
_program = None


def set_program(path):
    global _program
    _program = os.path.abspath(path)


def program():
    """La ruta del programa xfspaces, para iniciar el daemon."""
    return _program or os.path.abspath(sys.argv[0])


def xfspaces_program():
    """Cómo llamar a xfspaces en un atajo: sin ruta si está en el PATH (como
    en la guía); si no, completa."""
    return APP if shutil.which(APP) else program()
