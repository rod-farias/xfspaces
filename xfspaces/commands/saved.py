"""Comandos para guardar un workspace: save, saved y restore."""
import sys
import time

from ..describe import describe_saved
from ..i18n import _
from ..saved import app_of_window, desktop_apps, restore_saved
from ..settings import find_saved, load_saved, save_saved
from ..x11 import target_workspace, x11_session
from .usage import usage_error


def cmd_save(args):
    """Guarda las aplicaciones de un workspace y cierra sus ventanas."""
    keep = "--keep-open" in args
    args = [a for a in args if a != "--keep-open"]
    name = None
    if "--name" in args:
        i = args.index("--name")
        if i + 1 >= len(args):
            return usage_error()
        name = args[i + 1]
        del args[i:i + 2]
    if len(args) > 1:
        return usage_error()
    x = x11_session()
    if x is None:
        return 1
    from gi.repository import Wnck
    ws = target_workspace(x.screen, args[0]) if args else x.screen.get_active_workspace()
    if ws is None:
        return 1
    apps, _cls = desktop_apps()
    windows = [w for w in x.screen.get_windows_stacked()
               if w.get_window_type() == Wnck.WindowType.NORMAL and not w.is_pinned()
               and w.get_workspace() == ws]
    saved = []
    for w in windows:
        app = app_of_window(w, apps)
        if app is not None:
            saved.append(dict(app, title=w.get_name()))
    if not saved:
        print(_("{workspace} has no windows to save.").format(workspace=ws.get_name()),
              file=sys.stderr)
        return 1
    items = load_saved()
    base = name or ws.get_name() or str(ws.get_number() + 1)
    name, n = base, 2
    while any(i["name"].lower() == name.lower() for i in items):
        name, n = f"{base} {n}", n + 1
    items.append({"name": name, "workspace": ws.get_name(),
                  "time": time.strftime("%Y-%m-%d %H:%M"), "apps": saved})
    save_saved(items)
    if not keep:
        t = x.time()
        for w in windows:
            w.close(t)
        x.flush()
    print(_("Saved «{name}»: {apps}").format(name=name,
                                             apps=", ".join(a["name"] for a in saved)))
    return 0


def cmd_saved(args):
    items = load_saved()
    if len(args) == 2 and args[0] == "forget":
        i = find_saved(items, args[1])
        if i is None:
            print(_("Nothing saved as «{name}».").format(name=args[1]), file=sys.stderr)
            return 1
        items.pop(i)
        save_saved(items)
        return 0
    if args:
        return usage_error()
    if not items:
        print(_("There are no saved workspaces."))
    for n, item in enumerate(items, 1):
        print(f"{n}. {describe_saved(item)}")
    return 0


def cmd_restore(args):
    keep, here = "--keep" in args, "--here" in args
    rest = [a for a in args if a not in ("--keep", "--here")]
    if len(rest) != 1:
        return usage_error()
    error = restore_saved(rest[0], keep, here)
    if error:
        print(error, file=sys.stderr)
        return 1
    return 0
