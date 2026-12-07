"""El menú de xfspaces: con un clic en el ícono de estado del plugin del panel
(xfspaces menu) o en el de la bandeja de estado (xfspaces tray)."""
from .commands.daemon import cmd_toggle
from .commands.features import assign_forget
from .commands.saved import cmd_save
from .commands.workspaces import cmd_insert, cmd_new, cmd_remove
from .describe import describe_saved
from .i18n import _
from .icons import desktop_dir, set_icons_feature, visible_entries
from .paths import APP, program
from .process import running_pid
from .saved import restore_saved
from .settings import (WALLPAPER_MODES, load_assign, load_features, load_icons, load_saved,
                       load_wallpaper, rule_label, save_wallpaper, set_feature, set_wallpaper_mode,
                       target_label, toggle_shared, workspace_names, ws_label)
from .shortcuts import open_shortcut_settings, scan_shortcuts, shortcut_group_title
from .util import log
from .x11 import gi_init


def shortcuts_menu(Gtk):
    """Un submenú con los atajos de teclado de los workspaces, por grupo, con
    la tecla a la derecha. Cada uno abre la configuración donde se cambia."""
    sub = Gtk.Menu()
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
            item.get_child().set_accel(key, mods)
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


def build_menu(bold_titles=True):
    """El menú, armado con el estado de ahora. Devuelve el menú y su ítem
    Pausar/Reanudar. bold_titles: los títulos de cada sección en negrita (no
    en la bandeja de estado, que mostraría las etiquetas)."""
    from gi.repository import GLib, Gtk

    names = workspace_names()
    f = load_features()
    wp = load_wallpaper()
    active = running_pid() is not None
    menu = Gtk.Menu()

    def add(item, submenu=None):
        (submenu or menu).append(item)
        return item

    def title(text):
        item = Gtk.MenuItem(label=text)
        if bold_titles:
            item.get_child().set_markup(f"<b>{GLib.markup_escape_text(text)}</b>")
        item.set_sensitive(False)
        return item

    def action(fn, *args):
        def run(*_):
            fn(*args)
        return run

    add(title(_("xfspaces: active") if active else _("xfspaces: paused")))
    pause = add(Gtk.MenuItem(label=_("Pause") if active else _("Resume")))
    pause.connect("activate", lambda *_: cmd_toggle())
    add(Gtk.SeparatorMenuItem())

    # Workspace de cada aplicación
    add(title(_("Application workspaces")))
    assign = add(Gtk.CheckMenuItem(label=_("Enabled")))
    assign.set_active(f["assign"])
    assign.connect("toggled", lambda w: set_feature("assign", w.get_active()))
    launch = add(Gtk.CheckMenuItem(label=_("Open where launched")))
    launch.set_active(f["launch"])
    launch.connect("toggled", lambda w: set_feature("launch", w.get_active()))
    rules = load_assign()
    assigned = add(Gtk.MenuItem(label=_("Applications ({n})").format(n=len(rules))))
    sub = Gtk.Menu()
    if rules:
        for key, rule in sorted(rules.items(), key=lambda kv: rule_label(kv[1]).lower()):
            item = add(Gtk.MenuItem(label=_("Forget {app} ({workspace})").format(
                app=rule_label(rule), workspace=target_label(rule["workspace"], names))), sub)
            item.connect("activate", action(assign_forget, key))
    else:
        add(Gtk.MenuItem(label=_("None")), sub).set_sensitive(False)
    assigned.set_submenu(sub)
    add(Gtk.SeparatorMenuItem())

    # Fondos por workspace
    add(title(_("Per-workspace wallpapers")))
    group = None
    current = wp["mode"] if f["wallpaper"] else "off"
    for mode, label in [("off", _("Off"))] + [
            (m, WALLPAPER_MODES[m].capitalize()) for m in WALLPAPER_MODES]:
        item = Gtk.RadioMenuItem(label=label, group=group)
        group = group or item
        item.set_active(mode == current)
        item.connect("toggled", lambda w, m=mode: w.get_active() and set_wallpaper_mode(m))
        add(item)

    def workspace_checks(label, selected, key):
        parent = add(Gtk.MenuItem(label=label))
        sub = Gtk.Menu()
        for n in range(len(names)):
            item = add(Gtk.CheckMenuItem(label=ws_label(n, names)), sub)
            item.set_active(n in selected)

            def toggled(w, n=n):
                conf = load_wallpaper()
                chosen = set(conf[key] or (range(len(names)) if key == "interleave" else []))
                chosen = chosen | {n} if w.get_active() else chosen - {n}
                conf[key] = sorted(chosen)
                save_wallpaper(conf)
            item.connect("toggled", toggled)
        parent.set_submenu(sub)
        parent.set_sensitive(f["wallpaper"] and wp["mode"] == ("per-workspace" if key == "fixed"
                                                               else "interleave"))

    workspace_checks(_("Fixed workspaces (per workspace)"), wp["fixed"], "fixed")
    workspace_checks(_("Taking part (interleaved)"),
                     wp["interleave"] or range(len(names)), "interleave")
    add(Gtk.SeparatorMenuItem())

    # Íconos por workspace
    add(title(_("Per-workspace desktop icons")))
    icons_on = add(Gtk.CheckMenuItem(label=_("Enabled")))
    icons_on.set_active(f["icons"])

    def icons_toggled(w):
        warning = set_icons_feature(w.get_active(), wait=False)
        if warning:
            log(warning)
    icons_on.connect("toggled", icons_toggled)
    common = add(Gtk.MenuItem(label=_("Shared by all workspaces")))
    sub = Gtk.Menu()
    shared = set(load_icons()["shared"])
    entries = sorted(set(visible_entries(desktop_dir())) | shared, key=str.lower)
    for name in entries[:40]:
        item = add(Gtk.CheckMenuItem(label=name), sub)
        item.set_active(name in shared)
        item.connect("toggled", lambda w, n=name: toggle_shared(n, w.get_active()))
    if not entries:
        add(Gtk.MenuItem(label=_("The desktop is empty")), sub).set_sensitive(False)
    common.set_submenu(sub)
    common.set_sensitive(f["icons"])
    add(Gtk.SeparatorMenuItem())

    # Workspaces automáticos
    add(title(_("Automatic workspaces")))
    auto_on = add(Gtk.CheckMenuItem(label=_("Enabled")))
    auto_on.set_active(f["auto"])
    auto_on.connect("toggled", lambda w: set_feature("auto", w.get_active()))
    new_item = add(Gtk.MenuItem(label=_("Go to an empty workspace")))
    new_item.connect("activate", lambda *_: cmd_new([]))
    add(Gtk.SeparatorMenuItem())

    # Este workspace: guardarlo para después, o quitarlo
    add(title(_("This workspace")))
    save_item = add(Gtk.MenuItem(label=_("Save this workspace and close its windows…")))

    def save_current(*_):
        ask = Gtk.MessageDialog(
            modal=True, message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.NONE,
            text=_("Save this workspace and close its windows?"))
        ask.format_secondary_text(_(
            "Its applications are noted so you can open them again later, from this menu "
            "or with xfspaces restore. Only the applications are reopened: not their "
            "documents or tabs, unless the application restores them itself."))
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
    insert_item = add(Gtk.MenuItem(label=_("Add a workspace after this one")))
    insert_item.connect("activate", lambda *_: cmd_insert([]))
    remove_item = add(Gtk.MenuItem(label=_("Remove this workspace…")))

    def remove_current(*_):
        n = current_desktop()
        if n is None or not 0 <= n < len(names) or len(names) < 2:
            return
        neighbor = n - 1 if n > 0 else n + 1
        ask = Gtk.MessageDialog(
            modal=True, message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.NONE,
            text=_("Remove «{name}»?").format(name=ws_label(n, names)))
        ask.format_secondary_text(_(
            "Its windows and desktop icons go to «{neighbor}». The workspaces after it move "
            "up one place, with their names, wallpapers, icons, applications and actions; "
            "its own name, wallpaper and actions are lost. Shortcuts like \"go to workspace "
            "3\" then go to the one that is third.").format(
                neighbor=ws_label(neighbor, names)))
        ask.add_button(_("_Cancel"), Gtk.ResponseType.CANCEL)
        ask.add_button(_("_Remove"), Gtk.ResponseType.OK)
        ask.set_default_response(Gtk.ResponseType.CANCEL)
        answer = ask.run()
        ask.destroy()
        if answer == Gtk.ResponseType.OK:
            cmd_remove([str(n + 1)])
    remove_item.connect("activate", remove_current)
    remove_item.set_sensitive(len(names) > 1)
    add(Gtk.SeparatorMenuItem())

    # Atajos de teclado de los workspaces (de XFCE): cada uno abre donde se cambia
    keys_item = add(Gtk.MenuItem(label=_("Workspace shortcuts")))
    keys_item.set_submenu(shortcuts_menu(Gtk))
    add(Gtk.SeparatorMenuItem())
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
    subprocess.Popen([sys.executable, program(), "preferences"] + (["--panel-plugin", base] if base else []),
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
