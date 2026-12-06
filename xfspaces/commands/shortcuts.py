"""El comando shortcuts."""
import sys

from ..i18n import _, ngettext
from ..shortcuts import ShortcutError, scan_shortcuts, shortcut_group_title, takeover_shortcuts
from .usage import usage_error


def cmd_shortcuts(args):
    shortcuts, missing = scan_shortcuts()
    if args == ["--tsv"]:
        # para el plugin del panel: tipo, título del grupo, etiqueta y atajo
        for s in shortcuts:
            print("\t".join((s["kind"], shortcut_group_title(s["group"]), s["label"],
                             s["accel"])))
        return 0
    if len(args) == 2 and args[0] in ("go", "move", "manage") and args[1] in ("on", "off"):
        result = takeover_shortcuts(args[0], args[1] == "on")
        if isinstance(result, ShortcutError):
            print(result, file=sys.stderr)
            return 1
        shortcuts, missing = scan_shortcuts()
    elif args:
        return usage_error()
    if not shortcuts:
        print(_("There are no workspace shortcuts."))
    width = max((len(s["keys"]) for s in shortcuts), default=0)
    group = None
    for s in shortcuts:
        if s["group"] != group:
            group = s["group"]
            print(("\n" if s is not shortcuts[0] else "") + shortcut_group_title(group))
        print(f"  {s['keys']:<{width}}  {s['label']}")
    if missing:
        print("\n" + ngettext("({n} more shortcut is for a workspace that does not exist.)",
                              "({n} more shortcuts are for workspaces that do not exist.)",
                              missing).format(n=missing))
    return 0
