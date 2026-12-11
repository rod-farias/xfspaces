"""El ícono de xfspaces en la bandeja de estado del panel (StatusNotifier, con
Ayatana AppIndicator). Es un proceso aparte del daemon, para seguir ahí con
xfspaces en pausa: muestra si está activo y, con un clic, el mismo menú que el
ícono del plugin. Con el clic del medio, pausa o reanuda.

Se activa con xfspaces tray on (o en Propiedades → xfspaces), que lo anota en
features.json y crea su entrada de Autoarranque."""
import importlib
import os
import signal
import subprocess
import sys

from . import APP
from .describe import state_text
from .i18n import _
from .icons import desktop_dir
from .paths import CONFIG_DIR, NAMES_FILE, PID_FILE, TRAY_AUTOSTART, TRAY_PID_FILE, program
from .process import never_started, running_pid, running_tray_pid
from .settings import load_features, set_feature
from .util import log, remove_file
from .x11 import gi_init

ICON_ACTIVE = "xfspaces-symbolic"
ICON_PAUSED = "xfspaces-paused-symbolic"
# El menú se rearma un momento después del último cambio de la configuración.
REBUILD_DELAY = 300
# Los íconos sin instalar (desde el código fuente): la carpeta icons/.
SOURCE_ICONS = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                            "icons")
PACKAGE = "gir1.2-ayatanaappindicator3-0.1"
# El servicio de la bandeja (el panel) en que se anotan los íconos.
WATCHER = "org.kde.StatusNotifierWatcher"


def indicator_module():
    """El módulo de AppIndicator (Ayatana, o el de Ubuntu de antes), o None si
    no está instalado. Requiere gi_init()."""
    import gi
    for name in ("AyatanaAppIndicator3", "AppIndicator3"):
        try:
            gi.require_version(name, "0.1")
            return importlib.import_module(f"gi.repository.{name}")
        except (ValueError, ImportError):
            continue
    return None


def tray_available():
    gi_init()
    return indicator_module() is not None


def _autostart_write():
    exe = program()
    if " " in exe:
        exe = f'"{exe}"'
    os.makedirs(os.path.dirname(TRAY_AUTOSTART), exist_ok=True)
    with open(TRAY_AUTOSTART, "w", encoding="utf-8") as f:
        f.write("[Desktop Entry]\n"
                "Type=Application\n"
                f"Name={_('xfspaces status tray icon')}\n"
                f"Comment={_('Shows whether xfspaces is active, and its menu')}\n"
                f"Exec={exe} tray\n"
                f"Icon={APP}\n"
                "Terminal=false\n"
                "OnlyShowIn=XFCE;\n"
                "X-GNOME-Autostart-enabled=true\n")


def stop_tray(tries=30):
    """Cierra el ícono de la bandeja, si está abierto."""
    import time
    pid = running_tray_pid()
    if not pid:
        return
    os.kill(pid, signal.SIGTERM)
    for _attempt in range(tries):
        time.sleep(0.1)
        if not running_tray_pid():
            return


def start_tray():
    """Abre el ícono de la bandeja en segundo plano (uno nuevo: si había uno,
    lo cierra antes, por ejemplo para usar el programa recién instalado)."""
    stop_tray()
    subprocess.Popen([sys.executable, program(), "tray"],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)


def set_tray(on):
    """Muestra u oculta el ícono en la bandeja: la opción, la entrada de
    Autoarranque y el proceso. Devuelve un error, o None."""
    if on and not tray_available():
        return _("The status tray icon needs the package {package}.").format(package=PACKAGE)
    set_feature("tray", on)
    if on:
        _autostart_write()
        start_tray()
    else:
        remove_file(TRAY_AUTOSTART)
        stop_tray()
    return None


def run_tray():
    """El ícono en la bandeja, hasta que se desactive o se cierre la sesión."""
    if running_tray_pid():
        log(_("the status tray icon is already running"))
        return 0
    if not load_features()["tray"]:
        return 0        # una entrada de Autoarranque que quedó: no hay nada que mostrar
    gi_init()
    from gi.repository import Gio, GLib, Gtk
    indicator = indicator_module()
    if indicator is None:
        print(_("The status tray icon needs the package {package}.").format(package=PACKAGE),
              file=sys.stderr)
        return 1
    from .menu import build_menu

    def quiet_deprecated(domain, level, message, _data=None):
        # libayatana-appindicator avisa en cada arranque que está obsoleta (en
        # favor de una versión que las distribuciones aún no traen): ese aviso
        # no va al registro de la sesión; los demás, sí.
        if "deprecated" not in (message or ""):
            GLib.log_default_handler(domain, level, message, None)
    GLib.log_set_handler("libayatana-appindicator", GLib.LogLevelFlags.LEVEL_WARNING,
                         quiet_deprecated, None)
    state = {"menu": None, "timer": 0, "ind": None}

    # El ícono existe solo mientras está la bandeja (StatusNotifierWatcher).
    # Sin ella (el panel se reinicia, o aún no arranca al iniciar sesión),
    # libayatana-appindicator pasa a un ícono antiguo (XEmbed), que la bandeja
    # anota entre sus «ítems antiguos conocidos»: por eso se quita en cuanto
    # la bandeja se va (antes de que libayatana lo haga, unos 100 ms después)
    # y se vuelve a crear cuando vuelve.
    def watcher_appeared(*_args):
        if state["ind"] is not None:
            return
        ind = indicator.Indicator.new(APP, ICON_ACTIVE,
                                      indicator.IndicatorCategory.APPLICATION_STATUS)
        if not Gtk.IconTheme.get_default().has_icon(ICON_ACTIVE) \
                and os.path.isdir(SOURCE_ICONS):
            ind.set_icon_theme_path(SOURCE_ICONS)
        ind.set_status(indicator.IndicatorStatus.ACTIVE)
        state["ind"] = ind
        update()

    def watcher_vanished(*_args):
        # sin referencias, el indicador se libera: deja el bus y cancela el paso
        # al ícono antiguo
        state["ind"] = None

    def update():
        state["timer"] = 0
        if not load_features()["tray"]:
            Gtk.main_quit()
            return False
        ind = state["ind"]
        if ind is None:
            return False
        active = running_pid() is not None
        text = state_text(active, never_started())
        ind.set_icon_full(ICON_ACTIVE if active else ICON_PAUSED, text)
        ind.set_title(text)
        menu, pause = build_menu()
        # set_menu() revisa si el destino del clic del medio sigue en el menú,
        # y ese destino aún es el «Pausar» del menú anterior, que puede estar
        # destruido (un Gtk-CRITICAL en cada cambio de workspace): se suelta antes
        ind.set_secondary_activate_target(None)
        ind.set_menu(menu)
        ind.set_secondary_activate_target(pause)        # el clic del medio
        old, state["menu"] = state["menu"], menu
        if old is not None:
            GLib.idle_add(old.destroy)
        return False

    def changed(*_args):
        if state["timer"]:
            GLib.source_remove(state["timer"])
        state["timer"] = GLib.timeout_add(REBUILD_DELAY, update)

    # Lo que cambia el ícono o el menú: el daemon (su PID), la configuración,
    # los nombres de los workspaces y los archivos del escritorio.
    monitors = []
    for path, directory in ((PID_FILE, False), (CONFIG_DIR, True), (NAMES_FILE, False),
                            (desktop_dir(), True)):
        try:
            gfile = Gio.File.new_for_path(path)
            m = (gfile.monitor_directory if directory else gfile.monitor_file)(
                Gio.FileMonitorFlags.NONE, None)
        except GLib.Error:
            continue
        m.connect("changed", changed)
        monitors.append(m)
    # y el workspace actual: «Quitar este workspace…» solo vale en uno automático
    from gi.repository import Wnck
    screen = Wnck.Screen.get_default()
    if screen is not None:
        screen.force_update()
        screen.connect("active-workspace-changed", changed)

    def quit_(*_args):
        Gtk.main_quit()
        return GLib.SOURCE_REMOVE
    try:
        import gi
        gi.require_version("GLibUnix", "2.0")
        from gi.repository import GLibUnix
        signal_add = GLibUnix.signal_add
    except (ImportError, ValueError):
        signal_add = GLib.unix_signal_add
    for sig in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal_add(GLib.PRIORITY_DEFAULT, sig, quit_)

    # El PID, recién ahora: quien lo ve (xfspaces tray off, otra instancia)
    # sabe que una señal o un cambio en la configuración ya llegan. update()
    # vuelve a leer la opción, por si cambió mientras arrancaba.
    with open(TRAY_PID_FILE, "w") as f:
        f.write(str(os.getpid()))
    Gio.bus_watch_name(Gio.BusType.SESSION, WATCHER, Gio.BusNameWatcherFlags.NONE,
                       watcher_appeared, watcher_vanished)
    update()
    try:
        Gtk.main()
    finally:
        if running_tray_pid() in (None, os.getpid()):
            remove_file(TRAY_PID_FILE)
    return 0


def cmd_tray(args):
    if not args:
        return run_tray()
    if args not in (["on"], ["off"]):
        from .commands.usage import usage_error
        return usage_error()
    error = set_tray(args[0] == "on")
    if error:
        print(error, file=sys.stderr)
        return 1
    print(_("Status tray icon: {state}").format(
        state=_("on") if args[0] == "on" else _("off")))
    return 0
