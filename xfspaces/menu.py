"""El menú de xfspaces: con un clic en el ícono de estado del plugin del panel
(xfspaces menu) o en el de la bandeja de estado (xfspaces tray)."""
from .commands.daemon import cmd_toggle
from .commands.saved import cmd_save
from .commands.workspaces import cmd_insert, cmd_new, cmd_remove
from .describe import describe_saved
from .i18n import _
from .icons import set_icons_feature
from .paths import APP, program
from .process import never_started, running_pid
from .saved import restore_saved
from .settings import (load_auto, load_features, load_saved, load_wallpaper, set_feature,
                       set_wallpaper_mode, workspace_names, ws_label)
from .shortcuts import open_shortcut_settings, scan_shortcuts, shortcut_group_title
from .util import log
from .x11 import gi_init

SEPARATOR_MARGIN = 6   # px, arriba y abajo de cada línea del menú


def shortcuts_menu(Gtk):
    """Un submenú con los atajos de teclado de los workspaces, por grupo, con
    la tecla a la derecha. Cada uno abre la configuración donde se cambia."""
    sub = Gtk.Menu()
    # Las teclas van en un AccelGroup, y no solo en la etiqueta (set_accel),
    # porque el menú de la bandeja viaja por D-Bus y libdbusmenu solo manda las
    # de un grupo. No se asocia a ninguna ventana: solo se muestran. El menú lo
    # guarda para que viva tanto como él.
    sub.accels = Gtk.AccelGroup()
    shortcuts, missing = scan_shortcuts()
    group = None
    for s in shortcuts:
        if s["group"] != group:
            if group is not None:
                sub.append(Gtk.SeparatorMenuItem())
            group = s["group"]
            title = Gtk.MenuItem(label=shortcut_group_title(group))
            title.set_sensitive(False)
            sub.append(title)
        item = Gtk.MenuItem(label=s["label"])
        key, mods = Gtk.accelerator_parse(s["accel"])
        if key:
            item.add_accelerator("activate", sub.accels, key, mods, Gtk.AccelFlags.VISIBLE)
        item.connect("activate", lambda _w, kind=s["kind"]: open_shortcut_settings(kind))
        sub.append(item)
    if not shortcuts:
        none = Gtk.MenuItem(label=_("There are no workspace shortcuts."))
        none.set_sensitive(False)
        sub.append(none)
    sub.append(Gtk.SeparatorMenuItem())
    edit = Gtk.MenuItem(label=_("Configure shortcuts…"))
    edit.connect("activate", lambda _w: open_shortcut_settings("xfwm4"))
    sub.append(edit)
    return sub


def current_desktop():
    """El número del workspace actual, o None."""
    try:
        from gi.repository import Gdk, GdkX11
        return GdkX11.X11Screen.get_current_desktop(Gdk.Screen.get_default())
    except (ValueError, ImportError, TypeError):
        return None


def removable(n, count):
    """¿Se puede quitar el workspace n desde el menú? Solo uno automático: los
    fijos (y todos, sin workspaces automáticos) se quitan en Propiedades."""
    if n is None or not 0 <= n < count or count < 2 or not load_features()["auto"]:
        return False
    fixed = load_auto()["fixed"]
    return fixed is not None and n >= fixed


def build_menu():
    """El menú, armado con el estado de ahora. Devuelve el menú y su ítem
    Pausar/Reanudar."""
    from gi.repository import Gtk

    names = workspace_names()
    f = load_features()
    wp = load_wallpaper()
    active = running_pid() is not None
    menu = Gtk.Menu()

    def add(item, submenu=None):
        (submenu or menu).append(item)
        return item

    def separator():
        # con margen arriba y abajo, para que separe los grupos a la vista
        item = add(Gtk.SeparatorMenuItem())
        item.set_margin_top(SEPARATOR_MARGIN)
        item.set_margin_bottom(SEPARATOR_MARGIN)

    pause = add(Gtk.MenuItem(label=_("Pause xfspaces") if active else
                             _("Start xfspaces") if never_started() else _("Resume xfspaces")))
    pause.connect("activate", lambda *_: cmd_toggle())
    separator()

    new_item = add(Gtk.MenuItem(label=_("Go to an empty workspace")))
    new_item.connect("activate", lambda *_: cmd_new([]))

    # Este workspace: agregar uno después, o quitarlo
    insert_item = add(Gtk.MenuItem(label=_("Add a workspace after this one")))
    insert_item.connect("activate", lambda *_: cmd_insert([]))
    remove_item = add(Gtk.MenuItem(label=_("Remove this workspace…")))

    def remove_current(*_args):
        n = current_desktop()
        if not removable(n, len(names)):
            return
        neighbor = n - 1 if n > 0 else n + 1
        ask = Gtk.MessageDialog(
            modal=True, message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.NONE,
            text=_("Remove «{name}»?").format(name=ws_label(n, names)))
        ask.format_secondary_text(_(
            "Its windows and desktop icons go to «{neighbor}». The workspaces after it move "
            "up one place, with their names, wallpapers, icons, applications and actions; "
            "its own name, wallpaper and actions are removed. Shortcuts like \"go to "
            "workspace 3\" then go to the one that is third. You can undo it right after.").format(
                neighbor=ws_label(neighbor, names)))
        ask.add_button(_("_Cancel"), Gtk.ResponseType.CANCEL)
        ask.add_button(_("_Remove"), Gtk.ResponseType.OK)
        ask.set_default_response(Gtk.ResponseType.CANCEL)
        answer = ask.run()
        ask.destroy()
        if answer == Gtk.ResponseType.OK:
            cmd_remove([str(n + 1)])
    remove_item.connect("activate", remove_current)
    remove_item.set_sensitive(removable(current_desktop(), len(names)))
    if not remove_item.get_sensitive():
        remove_item.set_tooltip_text(_(
            "Only an automatic workspace can be removed from here. Fixed workspaces "
            "are removed in Properties → Workspaces."))
    separator()

    # Este workspace: guardarlo para después y restaurarlo
    save_item = add(Gtk.MenuItem(label=_("Save this workspace and close its windows…")))

    def save_current(*_args):
        ask = Gtk.MessageDialog(
            modal=True, message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.NONE,
            text=_("Save this workspace and close its windows?"))
        ask.format_secondary_text(_(
            "Its applications are noted so you can open them again later, from this menu, "
            "Properties → Workspaces or with xfspaces restore. Only the applications are "
            "reopened: not their documents or tabs, unless the application restores them "
            "itself."))
        ask.add_button(_("_Cancel"), Gtk.ResponseType.CANCEL)
        ask.add_button(_("_Save and close"), Gtk.ResponseType.OK)
        ask.set_default_response(Gtk.ResponseType.OK)
        answer = ask.run()
        ask.destroy()
        if answer == Gtk.ResponseType.OK:
            cmd_save([])
    save_item.connect("activate", save_current)
    saved = load_saved()
    restore_item = add(Gtk.MenuItem(label=_("Restore ({n})").format(n=len(saved))))
    sub = Gtk.Menu()
    for n, item in enumerate(saved, 1):
        entry = add(Gtk.MenuItem(label=describe_saved(item)), sub)
        entry.connect("activate", lambda _w, n=n: restore_saved(str(n)))
    restore_item.set_submenu(sub)
    restore_item.set_sensitive(bool(saved))
    separator()

    # Las funciones, una casilla cada una: sus opciones están en Propiedades
    def feature(label, on, toggled):
        item = add(Gtk.CheckMenuItem(label=label))
        item.set_active(on)
        item.connect("toggled", lambda w: toggled(w.get_active()))

    def icons_toggled(on):
        warning = set_icons_feature(on, wait=False)
        if warning:
            log(warning)

    feature(_("Application workspaces"), f["assign"], lambda on: set_feature("assign", on))
    feature(_("Automatic workspaces"), f["auto"], lambda on: set_feature("auto", on))
    feature(_("Per-workspace desktop icons"), f["icons"], icons_toggled)
    feature(_("Per-workspace wallpapers"), f["wallpaper"],
            lambda on: set_wallpaper_mode(wp["mode"] if on else "off"))
    feature(_("Per-workspace actions"), f["actions"], lambda on: set_feature("actions", on))
    separator()

    # Atajos de teclado de los workspaces (de XFCE): cada uno abre donde se cambia
    keys_item = add(Gtk.MenuItem(label=_("Workspace shortcuts")))
    keys_item.set_submenu(shortcuts_menu(Gtk))
    add(Gtk.MenuItem(label=_("Properties…"))).connect("activate",
                                                      lambda *_: open_preferences())

    menu.show_all()
    return menu, pause


def panel_plugin_base():
    """El plugin del panel de xfspaces (/plugins/plugin-N), el primero si hay
    varios, o None: con él, Propiedades muestra también la pestaña Selector."""
    import re

    from .xfconf import read_channel
    ids = sorted((int(m.group(1)), prop)
                 for prop, value in read_channel("xfce4-panel").items()
                 if value == APP and (m := re.fullmatch(r"/plugins/plugin-(\d+)", prop)))
    return ids[0][1] if ids else None


def open_preferences():
    """Abre Propiedades en otro proceso (el menú termina al cerrarse); si ya
    está abierta, la trae al frente."""
    import subprocess
    import sys
    base = panel_plugin_base()
    plugin = ["--panel-plugin", base] if base else []
    subprocess.Popen([sys.executable, program(), "preferences"] + plugin,
                     start_new_session=True, stdin=subprocess.DEVNULL,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def cmd_menu():
    gi_init()
    from gi.repository import Gdk, GLib, Gtk

    menu, _pause = build_menu()
    menu.connect("deactivate", lambda *_: GLib.idle_add(Gtk.main_quit))
    # Una ventana mínima bajo el puntero, para anclar el menú sin un evento de clic.
    win = Gtk.Window(type=Gtk.WindowType.POPUP)
    win.resize(1, 1)
    seat = Gdk.Display.get_default().get_default_seat()
    _screen, x, y = seat.get_pointer().get_position()
    win.move(x, y)
    win.show()

    def popup():
        # Evento de clic sintético: sin él, GTK abre el menú pero a veces no toma
        # el teclado ni el mouse (Escape o un clic afuera no lo cerrarían).
        event = Gdk.Event.new(Gdk.EventType.BUTTON_PRESS)
        event.button.window = win.get_window()
        event.button.button = 1
        event.button.time = Gdk.CURRENT_TIME
        event.set_device(seat.get_pointer())
        menu.popup_at_widget(win, Gdk.Gravity.SOUTH_WEST, Gdk.Gravity.NORTH_WEST, event)
        GLib.timeout_add(50, ensure_grab, [20])
        return False

    def ensure_grab(tries):
        """Reintenta tomar teclado y mouse para el menú (un cliente puede re-tomarlos)."""
        top = menu.get_toplevel().get_window()
        if top is None or not menu.get_visible():
            return False
        status = seat.grab(top, Gdk.SeatCapabilities.ALL, True, None, None, None, None)
        tries[0] -= 1
        return status != Gdk.GrabStatus.SUCCESS and tries[0] > 0

    GLib.idle_add(popup)
    Gtk.main()
    return 0
