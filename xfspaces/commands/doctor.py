"""xfspaces doctor, y «Buscar problemas» en Propiedades → xfspaces: revisa lo
que suele impedir que xfspaces funcione y dice cómo arreglarlo.

Solo mira: no cambia nada. Cada revisión es una función que entrega
resultados (nivel, qué pasa, cómo se arregla), y solo se miran las
características activadas. Tiene que servir justo cuando algo está roto: por
eso no importa GTK ni libwnck al cargarse, y una revisión que falla no detiene
a las demás.
"""
import glob
import json
import os
import platform
import shlex
import shutil
import time

from .. import APP, VERSION
from ..autostart import daemon_autostart, daemon_entry
from ..i18n import _, ngettext
from ..paths import (ACTIONS_FILE, ASSIGN_FILE, AUTO_FILE, DESKTOP_CHANNEL, FEATURES_FILE,
                     ICONS_FILE, SAVED_FILE, SHORTCUTS_CHANNEL, WALLPAPER_FILE)
from ..process import never_started, running_pid, running_tray_pid
from ..settings import (FEATURE_DEFAULTS, STICKY, actions_limit, load_actions, load_assign,
                        load_features, rule_label, workspace_names)
from ..shortcuts import WORKSPACE_COMMAND_RE, accel_id, accel_text, xfwm_shortcut
from ..system import action_support
from ..x11 import process_age, wnck_screen
from ..xfconf import ACTIVATE, get_property, read_channel

OK, NOTE, WARNING, ERROR = "ok", "note", "warning", "error"
MARKS = {OK: "✓", NOTE: "·", WARNING: "!", ERROR: "✗"}
CONFIG_FILES = [FEATURES_FILE, ASSIGN_FILE, WALLPAPER_FILE, ICONS_FILE, AUTO_FILE, ACTIONS_FILE,
                SAVED_FILE]
# El paquete (Debian, Ubuntu) de lo que falta para cada acción de un workspace.
ACTION_PACKAGES = {"dnd": "xfce4-notifyd", "layout": "x11-xkb-utils", "sink": "pulseaudio-utils"}

# ================================================================ la sesión


def check_session():
    """Lo que necesita todo lo demás: una pantalla X11, las bibliotecas,
    xfwm4 y la configuración de XFCE."""
    if os.environ.get("XDG_SESSION_TYPE") == "wayland" or (
            os.environ.get("WAYLAND_DISPLAY") and not os.environ.get("DISPLAY")):
        yield ERROR, _("This is a Wayland session: xfspaces only works in an X11 session."), \
            _("Log out and choose the X11 session (Xfce Session) on the login screen.")
        return
    try:
        screen = wnck_screen()
    except (ImportError, ValueError) as e:
        yield ERROR, _("A library is missing: {error}").format(error=e), \
            _("Install {package}.").format(package="python3-gi gir1.2-gtk-3.0 gir1.2-wnck-3.0")
        return
    if screen is None:
        yield ERROR, _("No X11 screen."), \
            _("Run xfspaces doctor in a terminal of your XFCE session.")
        return
    screen.force_update()
    manager = screen.get_window_manager_name() or "?"
    if manager.lower() != "xfwm4":
        yield WARNING, _("The window manager is {name}, not xfwm4: some features may not "
                         "work.").format(name=manager), None
    else:
        yield OK, _("X11 session with xfwm4"), None
    if not read_channel("xfwm4"):
        yield ERROR, _("The XFCE settings (xfconf) cannot be read."), \
            _("Install {package}.").format(package="xfconf") if not shutil.which("xfconf-query") \
            else _("Log out and back in.")

# ================================================================ xfspaces


def package_dir(prog):
    """La carpeta del paquete de Python que usa ese programa (como la busca
    bin/xfspaces), o None."""
    here = os.path.dirname(os.path.realpath(prog))
    for lib in (os.path.join(here, "..", "lib", APP), os.path.join(here, "..")):
        if os.path.isfile(os.path.join(lib, APP, "__init__.py")):
            return os.path.join(lib, APP)
    return None


def updated_since_start(pid):
    """¿Cambiaron los archivos del daemon después de que arrancó? Con ctime:
    un paquete conserva la fecha (mtime) que tenían al armarlo."""
    age = process_age(pid)
    try:
        with open(f"/proc/{pid}/cmdline", encoding="utf-8", errors="replace") as f:
            prog = next(a for a in f.read().split("\0") if os.path.basename(a) == APP)
    except (OSError, StopIteration):
        return False
    folder = package_dir(prog)
    if age is None or folder is None:
        return False
    files = glob.glob(os.path.join(folder, "*.py")) + glob.glob(
        os.path.join(folder, "daemon", "*.py"))
    return max(os.stat(f).st_ctime for f in files) > time.time() - age


def check_daemon():
    pid = running_pid()
    if pid is None:
        yield ERROR, _("xfspaces has not been started yet.") if never_started() else \
            _("xfspaces is paused: its features do nothing until you resume it."), \
            "xfspaces start"
    elif updated_since_start(pid):
        yield WARNING, _("xfspaces was updated after it started: the previous version is "
                         "still running."), "xfspaces stop; xfspaces start"
    else:
        yield OK, _("xfspaces is running"), None


def check_autostart():
    if not daemon_autostart():
        yield NOTE, _("xfspaces does not start with the session."), "xfspaces autostart on"
        return
    prog = entry_program(daemon_entry())
    if prog and shutil.which(prog) is None:
        yield ERROR, _("The Autostart entry runs a program that does not exist: "
                       "{program}").format(program=prog), \
            _("Install xfspaces again.")
    else:
        yield OK, _("It starts with the session"), None


def entry_program(text):
    """El programa de la línea Exec de un .desktop, o None."""
    for line in (text or "").splitlines():
        key, _sep, value = line.partition("=")
        if key.strip() == "Exec":
            return first_word(value)
    return None


def first_word(command):
    try:
        words = shlex.split(command)
    except ValueError:
        return None
    return words[0] if words else None


def check_installs():
    """Con install.sh y con el paquete a la vez, se mezclan dos versiones."""
    found = [p for p in (os.path.expanduser(f"~/.local/bin/{APP}"), f"/usr/bin/{APP}")
             if os.path.exists(p)]
    if len(found) > 1:
        yield WARNING, _("xfspaces is installed twice: {list}").format(list=", ".join(found)), \
            _("Keep only one: remove the one in ~/.local with ./install.sh --remove, or the "
              "package with sudo apt remove xfspaces.")


def check_config():
    """Un archivo ilegible se toma como vacío, en silencio: aquí se avisa."""
    good = True
    for path in CONFIG_FILES:
        try:
            with open(path, encoding="utf-8") as f:
                broken = not isinstance(json.load(f), dict)
        except FileNotFoundError:
            continue
        except (ValueError, RecursionError):
            broken = True
        except OSError as e:
            good = False
            yield ERROR, _("A settings file cannot be read: {error}").format(error=e), \
                _("Check its permissions.")
            continue
        if broken:
            good = False
            yield ERROR, _("A settings file is damaged, and its contents are ignored: "
                           "{path}").format(path=path), \
                _("Fix it, or delete it to go back to the default settings.")
    if good:
        yield OK, _("The settings files are fine"), None

# ================================================================ las características


def check_assign(features):
    if not (features["assign"] or features["launch"]):
        return
    good = True
    # sin la propiedad, xfwm4 usa su valor por omisión, que es "bring"
    if get_property(*ACTIVATE) in ("bring", None):
        good = False
        yield WARNING, _("The window manager brings a window to the current workspace when it "
                         "asks for focus, so an application can leave its workspace."), \
            _("Properties → Applications → Switch to its workspace instead")
    count = len(workspace_names())
    if features["assign"] and count:
        for rule in missing_targets(load_assign(), count):
            good = False
            yield WARNING, _("{app} is assigned to workspace {n}, which does not exist: it "
                             "opens where it is launched.").format(
                app=rule_label(rule), n=rule["workspace"] + 1), \
                _("Choose another one in Properties → Applications.")
    if good:
        yield OK, _("Application workspaces"), None


def missing_targets(rules, count):
    return [r for r in rules.values() if r["workspace"] != STICKY and r["workspace"] >= count]


def check_wallpaper(features):
    if not features["wallpaper"]:
        return
    if get_property(DESKTOP_CHANNEL, "/backdrop/single-workspace-mode") is not False:
        yield WARNING, _("The desktop settings apply the same wallpaper to all workspaces."), \
            _("Uncheck «Apply to all workspaces» in Settings → Desktop.")
    else:
        yield OK, _("Per-workspace wallpapers"), None


def check_icons(features):
    if not features["icons"]:
        return
    from ..icons import DesktopIcons
    icons = DesktopIcons()
    problem = icons.problem()
    if problem:
        yield ERROR, _("The desktop icons cannot be split: {problem}").format(
            problem=problem), None
        return
    # 2: los archivos del escritorio (de fábrica); 0: ninguno; 1: ventanas minimizadas
    if get_property(DESKTOP_CHANNEL, "/desktop-icons/style") not in (2, None):
        yield WARNING, _("The desktop does not show its files, so there are no icons to see."), \
            _("Settings → Desktop → Icons → Icon type: File/launcher icons")
    else:
        yield OK, _("Per-workspace desktop icons"), None
    held = sum(os.path.lexists(os.path.join(icons.desktop, name)) for name in icons.state["held"])
    if held:
        yield NOTE, ngettext(
            "{n} desktop file was open when you switched workspaces, so it shows on all of them.",
            "{n} desktop files were open when you switched workspaces, so they show on all of "
            "them.", held).format(n=held), \
            _("Once closed, they go back to their workspace the next time you switch.")


def check_actions(features):
    if not features["actions"]:
        return
    limit = actions_limit(features)
    used = {a for n, conf in load_actions().items() if limit is None or n < limit for a in conf}
    missing = [(a, prog) for a, prog in action_support().items() if prog and a in used]
    for action, prog in missing:
        yield WARNING, _("A workspace action needs a program that is not installed: "
                         "{program}").format(program=prog), \
            _("Install {package}.").format(package=ACTION_PACKAGES[action])
    if used and not missing:
        yield OK, _("Workspace actions"), None


def check_tray(features):
    if not features["tray"]:
        return
    from gi.repository import Gio, GLib

    from ..tray import PACKAGE, WATCHER, tray_available
    if not tray_available():
        yield ERROR, _("The status tray icon is on, but a library is missing."), \
            _("Install {package}.").format(package=PACKAGE)
        return
    if running_tray_pid() is None:
        yield WARNING, _("The status tray icon is on, but it is not running."), \
            "xfspaces tray on"
        return
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    if not bus.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
                         "NameHasOwner", GLib.Variant("(s)", (WATCHER,)), None,
                         Gio.DBusCallFlags.NONE, 3000, None).unpack()[0]:
        yield WARNING, _("The status tray icon is on, but the panel has no status tray."), \
            _("Panel → Add New Items… → Status Tray Plugin")
    else:
        yield OK, _("Status tray icon"), None

# ================================================================ los atajos


def session_path():
    """El PATH con que XFCE ejecuta los atajos: el de xfsettingsd, que puede
    no ser el de esta terminal. Si no se puede saber, el de aquí."""
    for comm in glob.glob("/proc/[0-9]*/comm"):
        folder = os.path.dirname(comm)
        try:
            with open(comm) as f:
                if f.read().strip() != "xfsettingsd" or os.stat(folder).st_uid != os.getuid():
                    continue
            with open(os.path.join(folder, "environ"), "rb") as f:
                env = dict(v.split(b"=", 1) for v in f.read().split(b"\0") if b"=" in v)
        except OSError:
            continue
        if b"PATH" in env:
            return os.fsdecode(env[b"PATH"])
    return os.environ.get("PATH", "")


def active_shortcuts(props):
    """[(sección, atajo, acción o comando)] de los atajos en uso."""
    found = []
    for section in ("xfwm4", "commands"):
        # los personalizados rigen si override es true; si no, los de fábrica
        use = "custom" if props.get(f"/{section}/custom/override", "true") == "true" else "default"
        prefix = f"/{section}/{use}/"
        found += [(section, p[len(prefix):], v) for p, v in props.items()
                  if p.startswith(prefix) and p != prefix + "override" and v]
    return found


def shortcut_conflicts(props, names):
    """[(atajo, [qué hace cada uno])] de las teclas repetidas, si alguna de
    sus acciones tiene que ver con workspaces."""
    keys = {}
    for section, accel, value in active_shortcuts(props):
        if section == "xfwm4":
            info = xfwm_shortcut(value, names)
            if info == "missing":
                continue                # de un workspace que no existe: no hace nada
            related, label = info is not None, info[2] if info else value
        else:
            related, label = bool(WORKSPACE_COMMAND_RE.search(value)), value
        keys.setdefault(accel_id(accel), []).append((accel, related, label))
    return [(uses[0][0], [label for _a, _r, label in uses]) for uses in keys.values()
            if len({label for _a, _r, label in uses}) > 1 and any(r for _a, r, _l in uses)]


def unknown_programs(props, path):
    """[(atajo, programa)] de los atajos de xfspaces que XFCE no encuentra."""
    found = []
    for section, accel, value in active_shortcuts(props):
        prog = first_word(value) if section == "commands" else None
        if prog and os.path.basename(prog) == APP and shutil.which(prog, path=path) is None:
            found.append((accel, prog))
    return found


def check_shortcuts():
    props = read_channel(SHORTCUTS_CHANNEL)
    good = True
    for accel, labels in shortcut_conflicts(props, workspace_names()):
        good = False
        yield WARNING, _("{keys} is used twice: {list}").format(
            keys=accel_text(accel), list=" / ".join(labels)), \
            _("Change one of them: Properties → Shortcuts.")
    unknown = unknown_programs(props, session_path())
    if unknown:
        good = False
        yield ERROR, _("XFCE cannot find the program of these shortcuts: {list}").format(
            list=", ".join(f"{accel_text(a)} ({p})" for a, p in unknown)), \
            _("Write its full path in Settings → Keyboard → Application Shortcuts.")
    if good:
        yield OK, _("Keyboard shortcuts"), None

# ================================================================ el comando


def run_check(check, *args):
    """Los resultados de una revisión. Si la revisión misma falla, eso es un
    resultado más: las otras siguen."""
    results = []
    try:
        for result in check(*args):
            results.append(result)
    except Exception as e:
        results.append((WARNING, _("Could not check this ({name}): {error}").format(
            name=check.__name__.removeprefix("check_"),
            error=f"{type(e).__name__}: {e}"), None))
    return results


def diagnose():
    """Todos los resultados, en orden."""
    session = run_check(check_session)
    results = session + run_check(check_daemon) + run_check(check_autostart)
    results += run_check(check_installs) + run_check(check_config)
    # sin pantalla, bibliotecas o xfconf, lo demás solo repetiría ese problema
    if any(level == ERROR for level, _text, _fix in session):
        return results
    try:
        features = load_features()
    except OSError:
        features = dict(FEATURE_DEFAULTS)       # ya lo dijo check_config
    for check in (check_assign, check_wallpaper, check_icons, check_actions, check_tray):
        results += run_check(check, features)
    return results + run_check(check_shortcuts)


def count(results, wanted):
    return sum(level == wanted for level, _text, _fix in results)


def summary(results):
    """Cuántos problemas y avisos hay, en una frase."""
    errors, warnings = count(results, ERROR), count(results, WARNING)
    parts = []
    if errors:
        parts.append(ngettext("{n} problem", "{n} problems", errors).format(n=errors))
    if warnings:
        parts.append(ngettext("{n} warning", "{n} warnings", warnings).format(n=warnings))
    return ", ".join(parts) or _("No problems found.")


def report(results):
    """Todo en texto: lo que muestra el comando y lo que copia Propiedades."""
    lines = [f"{APP} {VERSION} · Python {platform.python_version()}", ""]
    for level, text, fix in results:
        lines.append(f" {MARKS[level]} {text}")
        if fix:
            lines.append(f"     → {fix}")
    return "\n".join([*lines, "", summary(results)])


def cmd_doctor():
    """0 si no hay errores (puede haber avisos); 1 si los hay."""
    results = diagnose()
    print(report(results))
    return 1 if count(results, ERROR) else 0
