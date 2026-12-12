"""La línea de comandos: cada comando y la función que lo atiende."""
import importlib
import sys

from .. import APP, VERSION
from .usage import USAGE, usage_error

# comando: (módulo, relativo a este paquete; función; ¿recibe argumentos?).
# Los módulos se importan solo al usarlos: así un comando no carga lo que no
# necesita (GTK, libwnck).
COMMANDS = {
    "daemon": (".daemon", "cmd_daemon", False),
    "start": (".daemon", "cmd_start", True),
    "stop": (".daemon", "cmd_stop", False),
    "status": (".daemon", "cmd_status", False),
    "doctor": (".doctor", "cmd_doctor", False),
    "toggle": (".daemon", "cmd_toggle", False),
    "tooltip": (".daemon", "cmd_tooltip", False),
    "menu": ("..menu", "cmd_menu", False),
    "preferences": ("..preferences", "cmd_preferences", True),
    "back": (".workspaces", "cmd_back", True),
    "go": (".workspaces", "cmd_go", True),
    "move": (".workspaces", "cmd_move", True),
    "urgent": (".workspaces", "cmd_urgent", True),
    "new": (".workspaces", "cmd_new", True),
    "remove": (".workspaces", "cmd_remove", True),
    "insert": (".workspaces", "cmd_insert", True),
    "reorder": (".workspaces", "cmd_reorder", True),
    "auto": (".workspaces", "cmd_auto", True),
    "actions": (".workspaces", "cmd_actions", True),
    "assign": (".features", "cmd_assign", True),
    "launch": (".features", "cmd_launch", True),
    "wallpaper": (".features", "cmd_wallpaper", True),
    "icons": (".features", "cmd_icons", True),
    "save": (".saved", "cmd_save", True),
    "saved": (".saved", "cmd_saved", True),
    "restore": (".saved", "cmd_restore", True),
    "export": (".backup", "cmd_export", True),
    "import": (".backup", "cmd_import", True),
    "shortcuts": (".shortcuts", "cmd_shortcuts", True),
    "tray": ("..tray", "cmd_tray", True),
    "autostart": ("..autostart", "cmd_autostart", True),
}


def main(argv):
    if argv[1:] in (["--version"], ["version"]):
        print(f"{APP} {VERSION}")
        return 0
    if len(argv) < 2 or argv[1] in ("-h", "--help", "help"):
        print(USAGE.strip())
        return 0
    cmd, args = argv[1], argv[2:]
    if cmd not in COMMANDS:
        return usage_error()
    module, function, takes_args = COMMANDS[cmd]
    if not takes_args and args:
        return usage_error()
    fn = getattr(importlib.import_module(module, __name__), function)
    try:
        return fn(args) if takes_args else fn()
    except OSError as e:
        # Un archivo de xfspaces que no se puede leer o escribir (una carpeta
        # en su lugar, sin permiso, el disco lleno): el error, sin traceback.
        print(f"{APP}: {e}", file=sys.stderr)
        return 1
