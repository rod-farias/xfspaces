"""Iniciar xfspaces (el daemon) al iniciar sesión: su entrada de Autoarranque.

Es la misma casilla «xfspaces» de Configuración → Sesión e inicio →
Autoarranque de aplicaciones: XFCE la desmarca agregando Hidden=true a la
entrada (sin borrarla), y aquí se hace igual, así ambos lugares coinciden.
install.sh crea la entrada y respeta un Hidden=true que encuentre. Con el
paquete (.deb), la entrada es la del sistema (/etc/xdg/autostart): apagarlo
deja una propia, copia de esa, con Hidden=true, que la tapa.
"""
import os

from . import APP
from .i18n import _
from .paths import DAEMON_AUTOSTART, SYSTEM_AUTOSTART_DIRS, program


def _entry():
    exe = program()
    if " " in exe:
        exe = f'"{exe}"'
    # como la escribe install.sh
    return ("[Desktop Entry]\n"
            "Type=Application\n"
            f"Name={APP}\n"
            "Comment=Workspace improvements for XFCE: application workspaces, "
            "per-workspace wallpapers and icons\n"
            "Comment[es]=Mejoras de workspaces para XFCE: workspace de cada aplicación, "
            "fondos e íconos por workspace\n"
            f"Exec={exe} daemon\n"
            f"Icon={APP}\n"
            "Terminal=false\n"
            "OnlyShowIn=XFCE;\n"
            "X-GNOME-Autostart-enabled=true\n")


def _hidden(line):
    key, _sep, value = line.partition("=")
    return key.strip() == "Hidden" and value.strip().lower() == "true"


def _system_entry():
    """El texto de la entrada del sistema (la del paquete), o None."""
    for d in SYSTEM_AUTOSTART_DIRS:
        try:
            with open(os.path.join(d, os.path.basename(DAEMON_AUTOSTART)),
                      encoding="utf-8") as f:
                return f.read()
        except (OSError, UnicodeDecodeError):
            continue
    return None


def daemon_entry():
    """El texto de la entrada que rige: la propia; sin ella, la del sistema.
    None si no hay ninguna o no se puede leer."""
    try:
        with open(DAEMON_AUTOSTART, encoding="utf-8") as f:
            return f.read()
    except FileNotFoundError:
        return _system_entry()
    except (OSError, UnicodeDecodeError):
        return None


def daemon_autostart():
    """¿El daemon se inicia con la sesión?"""
    text = daemon_entry()
    return text is not None and not any(_hidden(line) for line in text.splitlines())


def set_daemon_autostart(on):
    """Marca o desmarca el Autoarranque del daemon: quita o agrega Hidden=true
    (sin la entrada, al marcarlo la crea)."""
    try:
        with open(DAEMON_AUTOSTART, encoding="utf-8") as f:
            text = f.read()
    except FileNotFoundError:
        system = _system_entry()
        if system is None and not on:
            return
        if system is not None and on and not any(_hidden(line) for line in system.splitlines()):
            return              # ya rige la del sistema
        text = system or _entry()
    except UnicodeDecodeError:
        text = _entry()
    lines = [line for line in text.splitlines()
             if not (line.split("=", 1)[0].strip() == "Hidden")]
    if not on:
        lines.append("Hidden=true")
    os.makedirs(os.path.dirname(DAEMON_AUTOSTART), exist_ok=True)
    tmp = f"{DAEMON_AUTOSTART}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        os.replace(tmp, DAEMON_AUTOSTART)
    except OSError:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


def cmd_autostart(args):
    if args in (["on"], ["off"]):
        set_daemon_autostart(args[0] == "on")
    elif args:
        from .commands.usage import usage_error
        return usage_error()
    print(_("Start with the session: {state}").format(
        state=_("on") if daemon_autostart() else _("off")))
    return 0
