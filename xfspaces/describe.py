"""El estado de cada característica en palabras: para status, el menú,
el tooltip del plugin del panel y el registro del daemon."""

from .i18n import _, ngettext
from .settings import (WALLPAPER_MODES, actions_limit, load_actions, load_assign, load_auto,
                       load_features, load_icons, load_wallpaper, rule_label, target_label,
                       workspace_names, ws_label)


def describe_wallpaper(names=None):
    if not load_features()["wallpaper"]:
        return _("off")
    names = names if names is not None else workspace_names()
    conf = load_wallpaper()
    mode = conf["mode"]
    if mode == "per-workspace":
        fixed = [ws_label(n, names) for n in conf["fixed"]]
        return _("per workspace (fixed: {list})").format(
            list=", ".join(fixed) if fixed else _("none"))
    if mode == "interleave":
        parts = conf["interleave"] or list(range(len(names)))
        who = ", ".join(ws_label(n, names) for n in parts) or _("all")
        return _("interleaved among {list}").format(list=who)
    return WALLPAPER_MODES[mode]


def describe_icons():
    if not load_features()["icons"]:
        return _("off")
    shared = load_icons()["shared"]
    if not shared:
        return _("on")
    return ngettext("on ({n} shared by all workspaces)", "on ({n} shared by all workspaces)",
                    len(shared)).format(n=len(shared))


def describe_auto(f=None):
    f = f or load_features()
    if not f["auto"]:
        return _("off")
    fixed = load_auto()["fixed"]
    if fixed is None:
        return _("on")
    return ngettext("on ({n} fixed workspace)", "on ({n} fixed workspaces)", fixed).format(n=fixed)


def describe_actions(f=None):
    f = f or load_features()
    if not f["actions"]:
        return _("off")
    limit = actions_limit(f)
    n = len([w for w in load_actions() if limit is None or w < limit])
    if not n:
        return _("on (none set)")
    return ngettext("on ({n} workspace)", "on ({n} workspaces)", n).format(n=n)


def describe_action(conf):
    """Las acciones de un workspace, en una línea."""
    parts = []
    if conf.get("dnd"):
        parts.append(_("do not disturb"))
    if conf.get("pause"):
        parts.append(_("pause music"))
    if conf.get("layout"):
        parts.append(_("keyboard {layout}").format(layout=conf["layout"]))
    if conf.get("sink"):
        parts.append(_("audio output {name}").format(name=conf["sink"]))
    if conf.get("enter"):
        parts.append(_("on entering: {command}").format(command=conf["enter"]))
    if conf.get("leave"):
        parts.append(_("on leaving: {command}").format(command=conf["leave"]))
    return "; ".join(parts)


def describe_saved(item):
    return _("{name} ({when}): {apps}").format(
        name=item["name"], when=item.get("time", "?"),
        apps=", ".join(a.get("name", "?") for a in item["apps"]))


def state_text(active, new):
    """«xfspaces: activo», «en pausa» o, recién instalado, «no iniciado»."""
    return (_("xfspaces: active") if active else
            _("xfspaces: not started") if new else _("xfspaces: paused"))


def status_lines(active, new=False):
    """Estado de xfspaces para un tooltip (el ícono de estado del plugin); new:
    nunca se ha iniciado."""
    f = load_features()
    lines = [state_text(active, new), ""]
    if f["assign"]:
        names = workspace_names()
        rules = sorted(load_assign().values(), key=lambda r: rule_label(r).lower())
        lines.append(_("Application workspaces: {list}").format(list=", ".join(
            f"{rule_label(r)} → {target_label(r['workspace'], names)}" for r in rules)
            or _("none")))
    else:
        lines.append(_("Application workspaces: {state}").format(state=_("off")))
    lines.append(_("Open where launched: {state}").format(
        state=_("on") if f["launch"] else _("off")))
    lines.append(_("Bring back windows their application moves: {state}").format(
        state=_("on") if f["launch-keep"] else _("off")))
    lines.append(_("Per-workspace wallpapers: {mode}").format(mode=describe_wallpaper()))
    lines.append(_("Per-workspace desktop icons: {state}").format(state=describe_icons()))
    lines.append(_("Automatic workspaces: {state}").format(state=describe_auto(f)))
    lines.append(_("Remember the active window: {state}").format(
        state=_("on") if f["focus"] else _("off")))
    lines.append(_("Workspace actions: {state}").format(state=describe_actions(f)))
    lines.append(_("Workspace name on screen: {state}").format(
        state=_("on") if f["osd"] else _("off")))
    lines.append(_("Full screen on its own workspace: {state}").format(
        state=_("on") if f["fullscreen"] else _("off")))
    return lines + ["", _("Click for options")]
