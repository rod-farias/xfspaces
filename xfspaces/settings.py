"""La configuración de xfspaces: qué está activado y las opciones de cada
característica, en archivos JSON de CONFIG_DIR."""
import os

from .i18n import _
from .paths import (ACTIONS_FILE, ASSIGN_FILE, AUTO_FILE, FEATURES_FILE, ICONS_FILE, NAMES_FILE,
                    SAVED_FILE, STICKY_FILE, WALLPAPER_FILE)
from .util import read_json, write_json

FEATURE_DEFAULTS = {"assign": True, "launch": True,
                    "wallpaper": False, "icons": False, "auto": False,
                    # al volver a un workspace, su ventana activa vuelve a estar
                    # encima de las siempre visibles
                    "focus": True,
                    "actions": True,
                    # el nombre del workspace en pantalla al cambiar
                    "osd": True,
                    # una ventana a pantalla completa va a su propio workspace
                    "fullscreen": False,
                    # el workspace de cada aplicación, solo para su primera ventana
                    "assign-first-only": True,
                    # si una aplicación mueve sola su ventana recién abierta
                    # a otro workspace, vuelve (y tú con ella)
                    "launch-keep": True,
                    # el ícono de xfspaces en la bandeja de estado (xfspaces tray)
                    "tray": False}

WALLPAPER_MODES = {
    "per-workspace": _("per workspace"),
    "interleave": _("interleaved"),
    "visible": _("only the visible workspace"),
}

# ================================================================ características


def load_features():
    data = read_json(FEATURES_FILE)
    return {k: bool(data.get(k, v)) for k, v in FEATURE_DEFAULTS.items()}


def set_feature(name, value):
    data = load_features()
    data[name] = value
    write_json(FEATURES_FILE, data)

# ================================================================ workspace de cada aplicación


STICKY = "sticky"   # el "workspace" de una aplicación siempre visible


def valid_target(ws):
    return ws == STICKY or (isinstance(ws, int) and not isinstance(ws, bool) and ws >= 0)


def migrate_sticky():
    """Las ventanas fijas recordadas de antes (sticky.json, {clase: nombre})
    pasan a la lista de aplicaciones como siempre visibles. Queda un respaldo."""
    old = read_json(STICKY_FILE)
    if not os.path.exists(STICKY_FILE):
        return
    rules = read_json(ASSIGN_FILE)
    for key, name in old.items():
        if key not in rules:
            rules[key] = {"name": str(name or key), "workspace": STICKY}
    write_json(ASSIGN_FILE, rules)
    try:
        os.replace(STICKY_FILE, STICKY_FILE + ".migrado")
    except FileNotFoundError:
        pass                                # otro proceso ya la migró


def load_assign():
    """Workspace de cada aplicación: {clave: {"name": nombre, "workspace": n}}
    (workspaces desde 0, o "sticky": siempre visible). La clave es la clase de
    la aplicación; una regla por título lleva además "class" y "title" (un
    texto que el título de la ventana contiene), y su clave es assign_key().
    Las entradas que no sirven se ignoran."""
    if os.path.exists(STICKY_FILE):
        migrate_sticky()
    rules = {}
    for key, rule in read_json(ASSIGN_FILE).items():
        if isinstance(rule, dict) and valid_target(rule.get("workspace")):
            clean = {"name": str(rule.get("name") or key), "workspace": rule["workspace"]}
            title = rule.get("title")
            if isinstance(title, str) and title.strip():
                clean["class"] = str(rule.get("class") or key.split(TITLE_SEP)[0]).lower()
                clean["title"] = title.strip()
            rules[key] = clean
    return rules


# Entre la clase y el título en la clave de una regla por título: no es parte
# de una clase, así que la clave nunca es la de una aplicación.
TITLE_SEP = "|"


def assign_key(app, title=None):
    """La clave de una regla: la clase, o la clase y el título."""
    app = app.lower()
    return f"{app}{TITLE_SEP}{title.strip().lower()}" if title and title.strip() else app


def rule_class(key, rule):
    return rule.get("class") or key


def rule_label(rule):
    """Cómo se muestra una regla: la aplicación, y su título si lo tiene."""
    if rule.get("title"):
        return _("{app}, title «{title}»").format(app=rule["name"], title=rule["title"])
    return rule["name"]


def target_label(ws, names):
    """Cómo se muestra el workspace de una aplicación."""
    return _("always visible") if ws == STICKY else ws_label(ws, names)


def save_assign(rules):
    write_json(ASSIGN_FILE, rules)

# ================================================================ workspaces


def workspace_names():
    """Nombres de los workspaces, según el daemon (que los publica) o libwnck."""
    names = read_json(NAMES_FILE).get("names")
    if isinstance(names, list) and names:
        return names
    try:
        import gi
        gi.require_version("Gdk", "3.0")
        gi.require_version("Wnck", "3.0")
        from gi.repository import Gdk, Wnck
        if not Gdk.init_check([])[0]:
            return []               # sin pantalla (Gdk.init terminaría el programa)
        screen = Wnck.Screen.get_default()
        screen.force_update()
        return [w.get_name() for w in screen.get_workspaces()]
    except (ImportError, ValueError):
        return []


def ws_label(n, names):
    return names[n] if 0 <= n < len(names) and names[n] else _("Workspace {n}").format(n=n + 1)


def parse_workspaces(tokens, names):
    """Nombres o números (desde 1) -> números internos (desde 0)."""
    result = []
    for t in tokens:
        if t.isdigit() and 1 <= int(t) <= max(len(names), 1):
            result.append(int(t) - 1)
            continue
        match = [i for i, n in enumerate(names) if n.lower() == t.lower()]
        if not match:
            known = ", ".join(names) or _("none")
            raise ValueError(_("Unknown workspace '{name}' (there are: {list}).").format(
                name=t, list=known))
        result.append(match[0])
    return sorted(set(result))

# ================================================================ fondos


def _ints(value):
    try:
        return sorted({int(n) for n in value or []})
    except (TypeError, ValueError):
        return []


def load_wallpaper():
    """{"mode": ..., "fixed": [ws], "interleave": [ws]} (workspaces desde 0)."""
    data = read_json(WALLPAPER_FILE)
    mode = data.get("mode", "per-workspace")
    if mode not in WALLPAPER_MODES:
        mode = "per-workspace"
    return {"mode": mode, "fixed": _ints(data.get("fixed")),
            "interleave": _ints(data.get("interleave"))}


def save_wallpaper(conf):
    write_json(WALLPAPER_FILE, conf)


def set_wallpaper_mode(mode, workspaces=None):
    """mode: off | per-workspace | interleave | visible."""
    if mode == "off":
        set_feature("wallpaper", False)
        return
    conf = load_wallpaper()
    conf["mode"] = mode
    if mode == "per-workspace" and workspaces is not None:
        conf["fixed"] = workspaces
    if mode == "interleave" and workspaces is not None:
        conf["interleave"] = workspaces
    save_wallpaper(conf)
    set_feature("wallpaper", True)

# ================================================================ íconos


def load_icons():
    """{"shared": [nombres que se ven en todos los workspaces]}."""
    shared = read_json(ICONS_FILE).get("shared")
    return {"shared": sorted({s for s in shared if isinstance(s, str)}) if isinstance(shared, list)
            else []}


def save_icons(conf):
    write_json(ICONS_FILE, conf)


def toggle_shared(name, on):
    conf = load_icons()
    conf["shared"] = sorted(set(conf["shared"]) | {name} if on else set(conf["shared"]) - {name})
    save_icons(conf)

# ================================================================ workspaces automáticos


AUTO_PREFIX_MAX = 20
# El prefijo si nunca se eligió uno: el 4º se llama "AUTO 4". Vacío ("")
# quiere decir solo el número.
AUTO_PREFIX_DEFAULT = "AUTO "


def clean_auto_prefix(prefix):
    """El prefijo de los nombres de los automáticos: sin espacios al
    principio ni saltos de línea, de AUTO_PREFIX_MAX letras como mucho. Los
    espacios del final se conservan: "AUTO " da "AUTO 4"."""
    if not isinstance(prefix, str):
        return ""
    return " ".join(prefix.splitlines()).lstrip()[:AUTO_PREFIX_MAX]


def load_auto():
    """Workspaces automáticos: {"fixed": cuántos son fijos (al menos 1), o
    None si todavía no se eligió; "prefix": lo que va antes del número en el
    nombre de cada automático ("": solo el número; AUTO_PREFIX_DEFAULT si
    nunca se eligió)}."""
    data = read_json(AUTO_FILE)
    fixed = data.get("fixed")
    ok = isinstance(fixed, int) and not isinstance(fixed, bool) and fixed >= 1
    return {"fixed": fixed if ok else None,
            "prefix": clean_auto_prefix(data.get("prefix", AUTO_PREFIX_DEFAULT))}


def save_auto(conf):
    """Guarda lo que trae conf ("fixed", "prefix") y conserva lo demás."""
    data = read_json(AUTO_FILE)
    data.update(conf)
    write_json(AUTO_FILE, data)


def auto_name(n, prefix=None):
    """El nombre de un workspace automático nuevo, el n (desde 0): el prefijo
    y su número, como en el panel (AUTO4)."""
    prefix = load_auto()["prefix"] if prefix is None else prefix
    return f"{prefix}{n + 1}"


def set_auto_prefix(prefix):
    """Cambia el prefijo de los nombres de los automáticos. Los automáticos
    que tienen el nombre que les dio el prefijo anterior pasan al nuevo; los
    que renombraste a mano quedan como están. Devuelve el prefijo guardado."""
    from .xfconf import set_workspace_name
    conf = load_auto()
    old, new = conf["prefix"], clean_auto_prefix(prefix)
    if new == old:
        return new
    save_auto({"prefix": new})
    if load_features()["auto"] and conf["fixed"] is not None:
        for n, name in enumerate(workspace_names()):
            if n >= conf["fixed"] and name == auto_name(n, old):
                set_workspace_name(n, auto_name(n, new))
    return new

# ================================================================ acciones


def load_actions(conf=None):
    """Las acciones de cada workspace: {número: {"dnd": bool, "pause": bool,
    "layout": distribución de teclado, "enter": comando, "leave": comando}},
    solo con las que tiene. conf: el contenido de actions.json, si no es el tuyo."""
    data = (read_json(ACTIONS_FILE) if conf is None else conf).get("workspaces", {})
    result = {}
    for key, conf in (data.items() if isinstance(data, dict) else ()):
        if not (isinstance(key, str) and key.isdigit() and isinstance(conf, dict)):
            continue
        clean = {}
        for k in ("dnd", "pause"):
            if conf.get(k) is True:
                clean[k] = True
        for k in ("layout", "sink", "enter", "leave"):
            if isinstance(conf.get(k), str) and conf[k].strip():
                clean[k] = conf[k].strip()
        if clean:
            result[int(key)] = clean
    return result


def save_actions(actions):
    write_json(ACTIONS_FILE, {"workspaces": {str(n): c for n, c in sorted(actions.items()) if c}})


def actions_limit(f=None):
    """Cuántos workspaces pueden tener acciones: con los workspaces
    automáticos, solo los fijos (los demás aparecen y desaparecen, y su
    número no identifica nada); sin ellos, todos (None)."""
    f = f or load_features()
    if not f["auto"]:
        return None
    return load_auto()["fixed"] or max(1, len(workspace_names()))

# ================================================================ workspaces guardados


def load_saved():
    """Los workspaces guardados: [{"name", "workspace", "time", "apps": [{"name",
    "title", "desktop" (id del .desktop) o "command" (argv) y "cwd"}]}]."""
    items = read_json(SAVED_FILE).get("saved", [])
    return [i for i in items if isinstance(i, dict) and isinstance(i.get("name"), str)
            and isinstance(i.get("apps"), list)] if isinstance(items, list) else []


def save_saved(items):
    write_json(SAVED_FILE, {"saved": items})


def find_saved(items, token):
    """El índice de un guardado por su nombre o su número (desde 1), o None."""
    if token.isdigit() and 1 <= int(token) <= len(items):
        return int(token) - 1
    return next((i for i, item in enumerate(items) if item["name"].lower() == token.lower()),
                None)
