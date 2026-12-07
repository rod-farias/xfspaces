"""Los atajos de teclado de XFCE relacionados con workspaces, y los de los
comandos de xfspaces."""
import re
import subprocess

from .i18n import _
from .paths import SHORTCUTS_CHANNEL, xfspaces_program
from .settings import workspace_names, ws_label
from .xfconf import read_channel

# Los programas donde se cambian: los del gestor de ventanas (xfwm4) y los de
# comandos (Teclado → Atajos de aplicaciones).
SHORTCUTS_SETTINGS = {"xfwm4": "xfwm4-settings", "command": "xfce4-keyboard-settings"}
# Comandos que tienen que ver con workspaces.
WORKSPACE_COMMAND_RE = re.compile(
    r"\bwmctrl\b.*\s-[stD]\b|\bxdotool\b.*\b(set_desktop|get_desktop)|\bxfspaces\b"
    r"|\bxfce4-panel\b.*pager")
BACK_COMMAND_RE = re.compile(r"\bxfspaces\s+back\s*$")
NEW_COMMAND_RE = re.compile(r"\bxfspaces\s+new(\s+--move)?\s*$")
GO_COMMAND_RE = re.compile(r"\bxfspaces\s+go\s+(\d+|next|prev)\s*$")
MOVE_COMMAND_RE = re.compile(r"\bxfspaces\s+move\s+(\d+|next|prev)(\s+--follow)?\s*$")
URGENT_COMMAND_RE = re.compile(r"\bxfspaces\s+urgent\s*$")
NEW_ONLY_RE = re.compile(r"\bxfspaces\s+new\s*$")
NEW_MOVE_RE = re.compile(r"\bxfspaces\s+new\s+--move\s*$")
INSERT_COMMAND_RE = re.compile(r"\bxfspaces\s+insert\s*$")
REMOVE_COMMAND_RE = re.compile(r"\bxfspaces\s+remove\s*$")
# Las acciones de xfwm4 que agregan o quitan un workspace en medio (cambian la
# numeración sin que xfspaces lo sepa) y el comando de xfspaces que hace lo
# mismo con todo lo de cada workspace en orden.
MANAGE_TAKEOVER = {"add_adjacent_workspace_key": ("insert", INSERT_COMMAND_RE),
                   "del_active_workspace_key": ("remove", REMOVE_COMMAND_RE)}
SHORTCUT_GROUPS = ["go", "move", "manage", "window", "command"]


def shortcut_group_title(group):
    return {"go": _("Go to a workspace"), "move": _("Move the window"),
            "manage": _("Add and remove workspaces"), "window": _("Window"),
            "command": _("Commands")}[group]


def xfwm_shortcut(action, names):
    """(grupo, orden, etiqueta) de una acción de xfwm4 relacionada con
    workspaces; None si no lo es. Las de un workspace que no existe: "missing"."""
    m = re.fullmatch(r"(move_window_)?workspace_(\d+)_key", action)
    if m:
        n = int(m.group(2))
        if n > len(names):
            return "missing"
        name = ws_label(n - 1, names)
        if m.group(1):
            return "move", n, _("Move the window to workspace {n} ({name})").format(n=n, name=name)
        return "go", n, _("Go to workspace {n} ({name})").format(n=n, name=name)
    fixed = {
        "next_workspace_key": ("go", 100, _("Next workspace")),
        "prev_workspace_key": ("go", 101, _("Previous workspace")),
        "up_workspace_key": ("go", 102, _("Workspace above")),
        "down_workspace_key": ("go", 103, _("Workspace below")),
        "left_workspace_key": ("go", 104, _("Workspace on the left")),
        "right_workspace_key": ("go", 105, _("Workspace on the right")),
        "move_window_next_workspace_key": ("move", 100, _("Move the window to the next workspace")),
        "move_window_prev_workspace_key": ("move", 101,
                                           _("Move the window to the previous workspace")),
        "move_window_up_workspace_key": ("move", 102, _("Move the window to the workspace above")),
        "move_window_down_workspace_key": ("move", 103,
                                           _("Move the window to the workspace below")),
        "move_window_left_workspace_key": ("move", 104,
                                           _("Move the window to the workspace on the left")),
        "move_window_right_workspace_key": ("move", 105,
                                            _("Move the window to the workspace on the right")),
        "add_workspace_key": ("manage", 1, _("Add a workspace")),
        "add_adjacent_workspace_key": ("manage", 2, _("Add a workspace next to the current one")),
        "del_workspace_key": ("manage", 3, _("Remove the last workspace")),
        "del_active_workspace_key": ("manage", 4, _("Remove the current workspace")),
        "stick_window_key": ("window", 1, _("Always on visible workspace (on / off)")),
    }
    if action in fixed:
        return fixed[action]
    if "workspace" in action:                   # una acción nueva de xfwm4
        return "window", 50, action
    return None


def scan_shortcuts(names=None):
    """Los atajos de teclado de XFCE relacionados con workspaces: los del gestor
    de ventanas (ir, mover la ventana, agregar y quitar workspaces…) y los
    comandos que los usan. Devuelve (atajos, omitidos): cada atajo es un dict
    con kind (xfwm4 o command), group, label, accel (como en xfconf) y keys
    (para leer); omitidos, cuántos son de workspaces que no existen."""
    names = names if names is not None else workspace_names()
    props = read_channel(SHORTCUTS_CHANNEL)
    found, missing = [], 0
    for section, kind in (("xfwm4", "xfwm4"), ("commands", "command")):
        # los personalizados rigen si override es true; si no, los de fábrica
        use = "custom" if props.get(f"/{section}/custom/override", "true") == "true" else "default"
        prefix = f"/{section}/{use}/"
        for prop, value in props.items():
            if not prop.startswith(prefix) or prop == prefix + "override" or not value:
                continue
            accel = prop[len(prefix):]
            if kind == "xfwm4":
                info = xfwm_shortcut(value, names)
                if info == "missing":
                    missing += 1
                    continue
            elif BACK_COMMAND_RE.search(value):
                info = ("go", 106, _("Back to the previous workspace"))
            elif GO_COMMAND_RE.search(value) or MOVE_COMMAND_RE.search(value):
                m = GO_COMMAND_RE.search(value) or MOVE_COMMAND_RE.search(value)
                move = bool(MOVE_COMMAND_RE.search(value))
                target = m.group(1)
                action = (("move_window_" if move else "") + (
                    f"workspace_{target}_key" if target.isdigit() else f"{target}_workspace_key"))
                info = xfwm_shortcut(action, names)
                if info == "missing":
                    missing += 1
                    continue
                if move and m.group(2):
                    info = (info[0], info[1], _("{action}, and go with it").format(action=info[2]))
                elif not move and target.isdigit():
                    info = (info[0], info[1], _("{action} (again: back)").format(action=info[2]))
            elif URGENT_COMMAND_RE.search(value):
                info = ("go", 108, _("Go to the window that needs attention"))
            elif INSERT_COMMAND_RE.search(value) or REMOVE_COMMAND_RE.search(value):
                action = next(a for a, (_c, r) in MANAGE_TAKEOVER.items() if r.search(value))
                info = xfwm_shortcut(action, names)
            elif NEW_COMMAND_RE.search(value):
                info = (("move", 106, _("Move the window to an empty workspace"))
                        if "--move" in value else ("go", 107, _("Go to an empty workspace")))
            else:
                info = ("command", 0, value) if WORKSPACE_COMMAND_RE.search(value) else None
            if info:
                group, order, label = info
                found.append({"kind": kind, "group": group, "order": order, "label": label,
                              "accel": accel, "keys": accel_text(accel)})
    found.sort(key=lambda s: (SHORTCUT_GROUPS.index(s["group"]), s["order"], s["label"]))
    return found, missing


# Las teclas para xfspaces back, por orden de preferencia: se usa la primera
# que no esté ocupada (Super+Tab la usa xfwm4 de fábrica). Todas sin teclas
# que cambien de lugar con la distribución del teclado.
BACK_KEYS = ["<Super>Tab", "<Super>BackSpace", "<Super>Escape", "<Primary><Super>Tab",
             "<Alt><Super>Tab"]
SHORTCUT_SETS = ("/xfwm4/custom/", "/xfwm4/default/", "/commands/custom/", "/commands/default/")


def accel_id(accel):
    """Un atajo comparable: los mismos modificadores en cualquier orden y con
    cualquiera de sus nombres (Control/Primary, Mod4/Super), la tecla sin
    mayúsculas."""
    alias = {"Control": "Primary", "Ctrl": "Primary", "Mod4": "Super", "Mod1": "Alt"}
    mods = frozenset(alias.get(m, m) for m in re.findall(r"<(\w+)>", accel))
    return mods, re.sub(r"<\w+>", "", accel).lower()


# Las teclas para xfspaces urgent, igual que las de back.
URGENT_KEYS = ["<Super>u", "<Primary><Super>u", "<Alt><Super>u"]
# Las que se sugieren al elegir el atajo de cada comando en Propiedades (la
# primera libre), igual que las de back.
NEW_KEYS = ["<Super>n", "<Primary><Super>n", "<Alt><Super>n"]
NEW_MOVE_KEYS = ["<Shift><Super>n", "<Primary><Shift><Super>n", "<Alt><Shift><Super>n"]
SUGGESTED_KEYS = {"back": BACK_KEYS, "urgent": URGENT_KEYS, "new": NEW_KEYS,
                  "new-move": NEW_MOVE_KEYS}
# Los comandos de xfspaces con un atajo propuesto: (expresión, comando, teclas)
BINDABLE = {"back": (BACK_COMMAND_RE, "back", BACK_KEYS),
            "urgent": (URGENT_COMMAND_RE, "urgent", URGENT_KEYS)}


def xfspaces_commands():
    """Los comandos de xfspaces que se usan con un atajo: (clave, expresión,
    comando, etiqueta)."""
    return [("back", BACK_COMMAND_RE, "back", _("Back to the previous workspace")),
            ("urgent", URGENT_COMMAND_RE, "urgent", _("Go to the window that needs attention")),
            ("new", NEW_ONLY_RE, "new", _("Go to an empty workspace")),
            ("new-move", NEW_MOVE_RE, "new --move",
             _("Move the window to an empty workspace"))]


def shortcut_user(accel, props, skip=()):
    """Qué usa ese atajo en los atajos en uso (del gestor de ventanas o de
    comandos), salvo las propiedades de skip: su descripción, o None."""
    names = workspace_names()
    for section in ("xfwm4", "commands"):
        use = "custom" if props.get(f"/{section}/custom/override", "true") == "true" else "default"
        prefix = f"/{section}/{use}/"
        for prop, value in props.items():
            if (prop.startswith(prefix) and prop != prefix + "override" and prop not in skip
                    and value and accel_id(prop[len(prefix):]) == accel_id(accel)):
                if section == "xfwm4":
                    info = xfwm_shortcut(value, names)
                    return info[2] if isinstance(info, tuple) else value
                return value
    return None


def set_command_shortcut(which, accel):
    """Pone el atajo de un comando de xfspaces (accel como en xfconf, por
    ejemplo <Super>u), o lo quita (accel None). Si la tecla ya la usa otro
    atajo, no la pone. Devuelve None o un ShortcutError."""
    regex, command = {k: (r, c) for k, r, c, _l in xfspaces_commands()}[which]
    props = read_channel(SHORTCUTS_CHANNEL)
    if not props:
        return ShortcutError(_("Could not read the XFCE keyboard shortcuts."))
    if props.get("/commands/custom/override", "true") != "true":
        return ShortcutError(_("Custom application shortcuts are turned off: add it in "
                               "Settings → Keyboard → Application Shortcuts."))
    mine = [p for p, v in props.items() if p.startswith("/commands/custom/")
            and p != "/commands/custom/override" and regex.search(v)]
    if accel is not None:
        new = f"/commands/custom/{accel}"
        user = shortcut_user(accel, props, skip=mine)       # las suyas no chocan
        if user is not None:
            return ShortcutError(_("{keys} is already used by: {what}").format(
                keys=accel_text(accel), what=user))
    try:
        for prop in mine:
            subprocess.run(["xfconf-query", "-c", SHORTCUTS_CHANNEL, "-p", prop, "-r"],
                           check=True, timeout=5, capture_output=True)
        if accel is not None:
            subprocess.run(["xfconf-query", "-c", SHORTCUTS_CHANNEL, "-p", new, "-n", "-t",
                            "string", "-s", f"{xfspaces_program()} {command}"],
                           check=True, timeout=5, capture_output=True)
    except (OSError, subprocess.SubprocessError):
        return ShortcutError(_("Could not save the shortcut."))
    return None


def command_shortcut(regex, props=None):
    """El atajo que ejecuta ese comando (como en xfconf), o None."""
    props = read_channel(SHORTCUTS_CHANNEL) if props is None else props
    use = "custom" if props.get("/commands/custom/override", "true") == "true" else "default"
    prefix = f"/commands/{use}/"
    for prop, value in props.items():
        if prop.startswith(prefix) and prop != prefix + "override" and regex.search(value):
            return prop[len(prefix):]
    return None


def free_key(keys, props=None):
    """La primera de esas teclas que no usa ningún atajo (del gestor de
    ventanas ni de comandos, personalizado ni de fábrica), o None."""
    props = read_channel(SHORTCUTS_CHANNEL) if props is None else props
    used = {accel_id(prop[len(prefix):]) for prop in props for prefix in SHORTCUT_SETS
            if prop.startswith(prefix) and prop != prefix + "override"}
    return next((k for k in keys if accel_id(k) not in used), None)


def suggested_key(which, props=None):
    """Una combinación libre para el atajo del comando which, o None."""
    return free_key(SUGGESTED_KEYS.get(which, []), props)


class ShortcutError(str):
    pass


def bind_command_shortcut(which):
    """Crea el atajo de un comando de BINDABLE con la primera tecla libre.
    Devuelve el atajo (como en xfconf): el que ya tenía, o el nuevo; o un
    ShortcutError."""
    regex, command, keys = BINDABLE[which]
    props = read_channel(SHORTCUTS_CHANNEL)
    if not props:
        return ShortcutError(_("Could not read the XFCE keyboard shortcuts."))
    existing = command_shortcut(regex, props)
    if existing:
        return existing
    if props.get("/commands/custom/override", "true") != "true":
        return ShortcutError(_("Custom application shortcuts are turned off: add it in "
                               "Settings → Keyboard → Application Shortcuts."))
    accel = free_key(keys, props)
    if accel is None:
        return ShortcutError(_("The proposed keys are all taken: add it in Settings → "
                               "Keyboard → Application Shortcuts."))
    try:
        subprocess.run(["xfconf-query", "-c", SHORTCUTS_CHANNEL, "-p",
                        f"/commands/custom/{accel}", "-n", "-t", "string", "-s",
                        f"{xfspaces_program()} {command}"], check=True, timeout=5,
                       capture_output=True)
    except (OSError, subprocess.SubprocessError):
        return ShortcutError(_("Could not save the shortcut."))
    return accel


def takeover_state(props=None):
    """¿Los atajos de ir a un workspace, de mover la ventana y de agregar o
    quitar uno en medio son de xfspaces? {"go", "move", "manage": bool}: True
    si alguno lo es y ninguno sigue en xfwm4."""
    props = read_channel(SHORTCUTS_CHANNEL) if props is None else props
    xf, mine = manage_shortcuts(props)
    state = {"manage": mine and not xf}
    for kind, xf_re, cmd_re in (
            ("go", r"workspace_\d+_key", GO_COMMAND_RE),
            ("move", r"move_window_(workspace_\d+|next_workspace|prev_workspace)_key",
             MOVE_COMMAND_RE)):
        xf = any(p.startswith("/xfwm4/custom/") and re.fullmatch(xf_re, v)
                 for p, v in props.items())
        cmd = any(p.startswith("/commands/custom/") and cmd_re.search(v)
                  and (kind == "go" or "--follow" in v) for p, v in props.items())
        state[kind] = cmd and not xf
    return state


def manage_shortcuts(props=None):
    """¿Hay atajos de agregar o quitar un workspace en medio? (xfwm4, los que
    tiene xfwm4 en uso; xfspaces, los pasados a xfspaces)."""
    props = read_channel(SHORTCUTS_CHANNEL) if props is None else props
    use = "custom" if props.get("/xfwm4/custom/override", "true") == "true" else "default"
    xf = any(p.startswith(f"/xfwm4/{use}/") and v in MANAGE_TAKEOVER for p, v in props.items())
    mine = any(p.startswith("/commands/custom/") and r.search(v)
               for p, v in props.items() for _c, r in MANAGE_TAKEOVER.values())
    return xf, mine


def takeover_changes(props, kind, on):
    """Lo que cambia takeover_shortcuts en los atajos props (como los da
    read_channel): [(propiedad que se quita, propiedad nueva, valor)]."""
    changes = []        # (quitar, poner, valor)
    program = xfspaces_program()
    for prop, value in props.items():
        accel = prop.rsplit("/", 1)[-1]
        if kind == "manage":
            if on and prop.startswith("/xfwm4/custom/") and value in MANAGE_TAKEOVER:
                changes.append((prop, f"/commands/custom/{accel}",
                                f"{program} {MANAGE_TAKEOVER[value][0]}"))
            elif not on and prop.startswith("/commands/custom/"):
                action = next((a for a, (_c, r) in MANAGE_TAKEOVER.items() if r.search(value)),
                              None)
                if action:
                    changes.append((prop, f"/xfwm4/custom/{accel}", action))
        elif on and prop.startswith("/xfwm4/custom/") and prop != "/xfwm4/custom/override":
            m = (re.fullmatch(r"workspace_(\d+)_key", value) if kind == "go" else
                 re.fullmatch(r"move_window_(?:workspace_(\d+)|(next|prev)_workspace)_key", value))
            if m:
                target = next(g for g in m.groups() if g)
                command = (f"{program} go {target}" if kind == "go"
                           else f"{program} move {target} --follow")
                changes.append((prop, f"/commands/custom/{accel}", command))
        elif not on and prop.startswith("/commands/custom/"):
            m = GO_COMMAND_RE.search(value) if kind == "go" else MOVE_COMMAND_RE.search(value)
            if m and (kind == "go" or m.group(2)):
                target = m.group(1)
                action = (f"workspace_{target}_key" if target.isdigit()
                          else f"{target}_workspace_key")
                if kind == "move":
                    action = "move_window_" + action
                changes.append((prop, f"/xfwm4/custom/{accel}", action))
    return changes


def takeover_shortcuts(kind, on):
    """Pasa los atajos de xfwm4 de ir a un workspace (kind "go"), de mover la
    ventana ("move") o de agregar o quitar uno en medio ("manage") a comandos
    de xfspaces (go N, que con el workspace en que estás vuelve al anterior;
    move N --follow, que va con la ventana; insert y remove, que dejan en
    orden lo de cada workspace), o los devuelve a xfwm4. Las mismas teclas.
    None, o un ShortcutError."""
    props = read_channel(SHORTCUTS_CHANNEL)
    if not props:
        return ShortcutError(_("Could not read the XFCE keyboard shortcuts."))
    if on and (props.get("/xfwm4/custom/override", "true") != "true"
               or props.get("/commands/custom/override", "true") != "true"):
        return ShortcutError(_("Custom shortcuts are turned off in XFCE's keyboard settings."))
    changes = takeover_changes(props, kind, on)
    try:
        for old, new, value in changes:
            subprocess.run(["xfconf-query", "-c", SHORTCUTS_CHANNEL, "-p", new, "-n", "-t",
                            "string", "-s", value], check=True, timeout=5, capture_output=True)
            subprocess.run(["xfconf-query", "-c", SHORTCUTS_CHANNEL, "-p", old, "-r"],
                           check=True, timeout=5, capture_output=True)
    except (OSError, subprocess.SubprocessError):
        return ShortcutError(_("Could not save the shortcut."))
    return None


def accel_text(accel):
    """Un atajo de xfconf (<Primary><Alt>KP_1) para leer: Ctrl+Alt+Num 1."""
    mods = re.findall(r"<(\w+)>", accel)
    key = re.sub(r"<\w+>", "", accel)
    names = {"Primary": "Ctrl", "Control": "Ctrl", "Alt": "Alt", "Super": "Super",
             "Shift": "Shift", "Meta": "Meta", "Hyper": "Hyper", "Mod4": "Super"}
    arrows = {"Left": "←", "Right": "→", "Up": "↑", "Down": "↓"}
    if key.startswith("KP_"):
        key = "Num " + arrows.get(key[3:], key[3:])
    else:
        key = arrows.get(key, key.upper() if len(key) == 1 else key.replace("_", " "))
    return "+".join([names.get(m, m) for m in mods] + [key])


def open_shortcut_settings(kind="xfwm4"):
    subprocess.Popen([SHORTCUTS_SETTINGS[kind]], start_new_session=True,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
