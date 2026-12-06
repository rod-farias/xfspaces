"""Comandos de cada característica: assign, launch, wallpaper e icons."""
import os
import sys

from ..describe import describe_icons, describe_wallpaper
from ..i18n import _
from ..icons import DesktopIcons, IconsError, desktop_dir, set_icons_feature, visible_entries
from ..panel import refresh_genmon
from ..process import running_pid
from ..settings import (STICKY, WALLPAPER_MODES, load_assign, load_features, load_icons,
                        parse_workspaces, save_assign, save_icons, set_feature, set_wallpaper_mode,
                        target_label, workspace_names, ws_label)
from .usage import usage_error


def cmd_assign(args):
    if args in (["on"], ["off"]):
        set_feature("assign", args[0] == "on")
        print(_("Application workspaces: {state}.").format(
            state=_("on") if args[0] == "on" else _("off")))
        refresh_genmon()
        return 0
    if args == ["list"]:
        rules = load_assign()
        if not rules:
            print(_("No application has a workspace."))
            return 0
        names = workspace_names()
        width = max(len(r["name"]) for r in rules.values())
        for key, rule in sorted(rules.items(), key=lambda kv: kv[1]["name"].lower()):
            print(f"{rule['name']:<{width}}  {target_label(rule['workspace'], names)}")
        return 0
    if len(args) == 2 and args[0] == "forget":
        return assign_forget(args[1])
    if len(args) == 2:
        if args[1].lower() in ("always", "sticky", "all", "siempre", "todos"):
            ws = STICKY
        else:
            try:
                ws = parse_workspaces([args[1]], workspace_names())[0]
            except ValueError as e:
                print(e, file=sys.stderr)
                return 1
        assign_set(args[0].lower(), args[0], ws)
        if ws == STICKY:
            print(_("{app} opens always visible.").format(app=args[0]))
        else:
            print(_("{app} opens on {workspace}.").format(
                app=args[0], workspace=ws_label(ws, workspace_names())))
        return 0
    return usage_error()


def assign_set(key, name, ws):
    rules = load_assign()
    rules[key] = {"name": rules.get(key, {}).get("name") or name, "workspace": ws}
    save_assign(rules)
    refresh_genmon()


def assign_forget(target):
    rules = load_assign()
    t = target.lower()
    matches = [k for k, r in rules.items() if t in (k, r["name"].lower())]
    if not matches:
        print(_("'{app}' has no workspace. Use: xfspaces assign list").format(app=target),
              file=sys.stderr)
        return 1
    for k in matches:
        print(_("Forgotten: {app}").format(app=rules.pop(k)["name"]))
    save_assign(rules)
    refresh_genmon()
    return 0


def cmd_wallpaper(args):
    if not args:
        print(_("Per-workspace wallpapers: {mode}").format(mode=describe_wallpaper()))
        return 0
    mode, rest = args[0], args[1:]
    if mode not in ("off", *WALLPAPER_MODES):
        print(_("Unknown mode '{mode}'. Use: off, per-workspace, interleave or visible.").format(
            mode=mode), file=sys.stderr)
        return 2
    if mode in ("off", "visible") and rest:
        print(_("'{mode}' takes no workspaces.").format(mode=mode), file=sys.stderr)
        return 2
    try:
        ws = parse_workspaces(rest, workspace_names()) if rest else None
    except ValueError as e:
        print(e, file=sys.stderr)
        return 1
    if mode == "interleave" and ws is not None and len(ws) < 2:
        print(_("Interleaving needs at least two workspaces."), file=sys.stderr)
        return 1
    set_wallpaper_mode(mode, ws)
    print(_("Per-workspace wallpapers: {mode}").format(mode=describe_wallpaper()))
    if not running_pid():
        print(_("Warning: the daemon is not running (xfspaces start)."))
    refresh_genmon()
    return 0


def cmd_icons(args):
    if not args:
        icons = DesktopIcons()
        print(_("Per-workspace desktop icons: {state}").format(state=describe_icons()))
        print(_("Desktop: {path}").format(path=icons.desktop))
        if load_features()["icons"]:
            names = workspace_names()
            print(_("Icons stored for the other workspaces: {path}").format(path=icons.store))
            for n in range(len(names)):
                kept = len(visible_entries(icons.ws_dir(n)))
                print(f"  {n + 1} ({ws_label(n, names)}): {kept}")
            shared = load_icons()["shared"]
            print(_("Shared by all: {list}").format(
                list=", ".join(shared) if shared else _("none")))
        return 0
    if args in (["on"], ["off"]):
        warning = set_icons_feature(args[0] == "on")
        if isinstance(warning, IconsError):
            print(warning, file=sys.stderr)
            return 1
        print(_("Per-workspace desktop icons: {state}").format(state=describe_icons()))
        if warning:
            print(warning)
        refresh_genmon()
        return 0
    if len(args) == 2 and args[0] in ("share", "unshare"):
        name = args[1].rstrip("/")
        conf = load_icons()
        if args[0] == "share":
            if not os.path.lexists(os.path.join(desktop_dir(), name)):
                print(_("'{name}' is not on this workspace's desktop.").format(name=name),
                      file=sys.stderr)
                return 1
            conf["shared"] = sorted(set(conf["shared"]) | {name})
            print(_("'{name}' is shown on all workspaces.").format(name=name))
        else:
            if name not in conf["shared"]:
                print(_("'{name}' is not shared by all.").format(name=name), file=sys.stderr)
                return 1
            conf["shared"].remove(name)
            print(_("'{name}' stays on the current workspace.").format(name=name))
        save_icons(conf)
        refresh_genmon()
        return 0
    return usage_error()


def cmd_launch(args):
    if args not in (["on"], ["off"]):
        return usage_error()
    set_feature("launch", args[0] == "on")
    print(_("Open where launched: {state}.").format(
        state=_("on") if args[0] == "on" else _("off")))
    refresh_genmon()
    return 0
