"""La configuración de xfspaces en un solo archivo: para cambiar de equipo,
reinstalar o volver atrás.

Lleva los archivos de CONFIG_DIR y las opciones del selector del plugin del
panel (xfconf). No lleva lo que es de XFCE (los nombres y la cantidad de
workspaces, los fondos, los atajos) ni los archivos del escritorio.
"""
import json
import os
import time

from . import VERSION
from .i18n import _
from .icons import free_name, set_icons_feature
from .paths import (ACTIONS_FILE, ASSIGN_FILE, AUTO_FILE, CONFIG_DIR, FEATURES_FILE, ICONS_FILE,
                    PANEL_CHANNEL, SAVED_FILE, WALLPAPER_FILE)
from .preferences.pager import PAGER_DEFAULTS, STYLE_STATES, panel_set
from .settings import FEATURE_DEFAULTS, load_actions, load_features
from .tray import set_tray
from .util import remove_file, write_json
from .xfconf import read_channel

FORMAT_KEY, FORMAT = "xfspaces-settings", 1
# features.json va aparte: activar o desactivar algunas hace algo más que anotarlo
FILES = {"assign": ASSIGN_FILE, "wallpaper": WALLPAPER_FILE, "icons": ICONS_FILE,
         "auto": AUTO_FILE, "actions": ACTIONS_FILE, "saved": SAVED_FILE}
# Las opciones del selector y un valor de su tipo.
SWITCHER = dict(PAGER_DEFAULTS, **{"custom-style": False}, **{
    f"{state}-{attr}": "" for state, _label in STYLE_STATES
    for attr in ("background", "hover-background", "font", "color")})


class BackupError(Exception):
    pass


def read_strict(path):
    """El contenido de un archivo de configuración, None si no está. Uno
    dañado es un error: read_json lo daría por vacío, sin avisar."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return None
    except (ValueError, RecursionError):
        data = None
    if not isinstance(data, dict):
        raise BackupError(_("This settings file is damaged: {path}").format(path=path))
    return data


# ================================================================ el selector


def same_type(value, sample):
    """¿Es del tipo de esa opción? (un bool no cuenta como número)"""
    return type(value) is type(sample) and (not isinstance(value, int) or value >= 0)


def switcher_settings(base, props=None):
    """Las opciones del selector del plugin base (/plugins/plugin-N) que no
    están como de fábrica (sin la propiedad)."""
    props = read_channel(PANEL_CHANNEL) if props is None else props
    result = {}
    for name, sample in SWITCHER.items():
        text = props.get(f"{base}/{name}")
        if text is None:
            continue
        value = text
        if isinstance(sample, bool):
            value = text == "true"
        elif isinstance(sample, int):
            value = int(text) if text.isdigit() else None    # -1: como sin la propiedad
        if same_type(value, sample):
            result[name] = value
    return result


def set_switcher(base, wanted):
    """Deja el selector con esas opciones, y las demás como de fábrica. Solo
    escribe las que cambian: el plugin se arma de nuevo con cada una."""
    now = switcher_settings(base)
    for name, sample in SWITCHER.items():
        value = wanted.get(name)
        value = value if same_type(value, sample) else None
        if value != now.get(name):
            panel_set(f"{base}/{name}", value)

# ================================================================ guardar


def collect(base, damaged=None):
    """Toda la configuración, como va en el archivo. damaged: una lista donde
    anotar los archivos dañados, en vez de fallar con el primero."""
    data = {FORMAT_KEY: FORMAT, "version": VERSION, "date": time.strftime("%Y-%m-%d %H:%M"),
            "settings": {}}
    for name, path in {"features": FEATURES_FILE, **FILES}.items():
        try:
            content = read_strict(path)
        except BackupError:
            if damaged is None:
                raise
            damaged.append(path)
            continue
        if content is not None:
            data["settings"][name] = content
    if base is not None:
        data["switcher"] = switcher_settings(base)
    return data


def export_settings(path, base):
    path = os.path.abspath(path)
    if os.path.exists(path):
        try:
            read_backup(path)           # un respaldo anterior se puede reemplazar
        except BackupError:
            raise BackupError(_("{path} already exists and is not an xfspaces backup: choose "
                                "another name.").format(path=path)) from None
    write_json(path, collect(base))

# ================================================================ recuperar


def read_backup(path):
    """Un archivo de export, comprobado antes de tocar nada."""
    try:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)
    except OSError as e:
        raise BackupError(str(e)) from None
    except (ValueError, RecursionError):
        data = None
    ok = isinstance(data, dict) and isinstance(data.get(FORMAT_KEY), int)
    if ok and data[FORMAT_KEY] > FORMAT:
        raise BackupError(_("{path} is from a newer version of xfspaces: update it "
                            "first.").format(path=path))
    parts = data.get("settings") if ok else None
    if not (isinstance(parts, dict) and all(isinstance(p, dict) for p in parts.values())
            and isinstance(data.get("switcher", {}), dict)):
        raise BackupError(_("{path} is not an xfspaces backup.").format(path=path))
    return data


def import_settings(path, base):
    """Deja la configuración como en el archivo: lo que no está en él vuelve a
    lo de fábrica. Devuelve (dónde quedó la de antes, avisos)."""
    data = read_backup(path)
    damaged = []
    before = os.path.join(CONFIG_DIR, free_name(
        CONFIG_DIR, time.strftime("before-import-%Y%m%d-%H%M%S.json")))
    write_json(before, collect(base, damaged))
    for old in damaged:
        os.replace(old, old + ".damaged")       # lo que tenga, por si se puede rescatar

    parts, warnings = data["settings"], []
    for name, target in FILES.items():
        if name in parts:
            write_json(target, parts[name])
        else:
            remove_file(target)
    warnings += set_features(parts.get("features", {}))
    if "switcher" in data:
        if base is None:
            warnings.append(_("The xfspaces plugin is not on the panel: the options of the "
                              "switcher were not imported."))
        else:
            set_switcher(base, data["switcher"])
    return before, warnings


def set_features(wanted):
    """Activa y desactiva lo que dice el respaldo. Los íconos por workspace y
    el de la bandeja, con sus funciones: mueven archivos y abren un proceso."""
    now = load_features()
    new = {k: wanted[k] if isinstance(wanted.get(k), bool) else v
           for k, v in FEATURE_DEFAULTS.items()}
    write_json(FEATURES_FILE, dict(new, icons=now["icons"], tray=now["tray"]))
    warnings = []
    for name, change in (("icons", set_icons_feature), ("tray", set_tray)):
        if new[name] != now[name]:
            warnings.append(change(new[name]))
    return [w for w in warnings if w]


def action_commands(conf=None):
    """Los comandos propios de las acciones (conf: las de un respaldo, o None,
    las de ahora): se van a ejecutar, así que import los muestra."""
    return [conf[k] for _n, conf in sorted(load_actions(conf).items())
            for k in ("enter", "leave") if k in conf]
