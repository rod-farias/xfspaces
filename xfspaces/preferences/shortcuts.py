"""Propiedades → Atajos: los atajos de teclado de los workspaces y los de los
comandos de xfspaces."""
from gi.repository import Gdk, GLib, Gtk

from ..i18n import _, ngettext
from ..paths import SHORTCUTS_CHANNEL
from ..shortcuts import (accel_text, command_shortcut, manage_shortcuts, open_shortcut_settings,
                         scan_shortcuts, set_command_shortcut, shortcut_group_title,
                         suggested_key, takeover_shortcuts, takeover_state,
                         xfspaces_commands)
from ..xfconf import read_channel
from .widgets import heading, label, page, scrolled, switch_row

# Solas no son un atajo: se espera la tecla que las acompaña.
MODIFIER_KEYS = ("Shift_L", "Shift_R", "Control_L", "Control_R", "Alt_L", "Alt_R", "Super_L",
                 "Super_R", "Meta_L", "Meta_R", "ISO_Level3_Shift")


def read_key_combination(parent, text, suggestion=None):
    """Un diálogo que espera la nueva combinación de teclas para el atajo de
    text: la devuelve como en xfconf (<Super>b), o None si se cancela. Toma el
    teclado: así los atajos de XFCE no se disparan mientras tanto.
    suggestion: una combinación libre (como en xfconf), que se elige con un
    clic."""
    dialog = Gtk.Dialog(title=_("Shortcut"), transient_for=parent, modal=True)
    dialog.add_button(_("_Cancel"), Gtk.ResponseType.CANCEL)
    area = dialog.get_content_area()
    area.set_border_width(18)
    area.set_spacing(8)
    area.pack_start(heading(text), False, False, 0)
    area.pack_start(label(_("Press the new key combination, or Escape to cancel."),
                          wrap=True), False, False, 0)
    if suggestion:
        # con el mouse: el teclado lo toma el diálogo
        row = Gtk.Box(spacing=8)
        row.pack_start(label(_("Suggestion, not in use: {keys}").format(
            keys=accel_text(suggestion)), dim=True), False, False, 0)
        use = Gtk.Button(label=_("Use it"), can_focus=False)

        def use_suggestion(_b):
            dialog.accel = suggestion
            dialog.response(Gtk.ResponseType.OK)
        use.connect("clicked", use_suggestion)
        row.pack_start(use, False, False, 0)
        area.pack_start(row, False, False, 0)
    seat = Gdk.Display.get_default().get_default_seat()
    done = [False]

    def grab(*_):
        # solo si sigue abierto: si no, el teclado quedaría tomado
        if dialog.get_mapped() and dialog.get_window() is not None and not done[0]:
            seat.grab(dialog.get_window(), Gdk.SeatCapabilities.KEYBOARD, False,
                      None, None, None, None)
        return False

    def key(_w, event):
        keyval = Gdk.keyval_to_lower(event.keyval)
        if Gdk.keyval_name(keyval) in MODIFIER_KEYS:
            return True
        state = event.state & (Gdk.ModifierType.SHIFT_MASK
                               | Gdk.ModifierType.CONTROL_MASK
                               | Gdk.ModifierType.MOD1_MASK
                               | Gdk.ModifierType.MOD4_MASK
                               | Gdk.ModifierType.SUPER_MASK)
        if keyval == Gdk.KEY_Escape and not state:
            dialog.response(Gtk.ResponseType.CANCEL)
            return True
        mods = ""
        for mask, name in ((Gdk.ModifierType.SHIFT_MASK, "<Shift>"),
                           (Gdk.ModifierType.CONTROL_MASK, "<Primary>"),
                           (Gdk.ModifierType.MOD1_MASK, "<Alt>")):
            if state & mask:
                mods += name
        if state & (Gdk.ModifierType.MOD4_MASK | Gdk.ModifierType.SUPER_MASK):
            mods += "<Super>"
        dialog.accel = mods + Gdk.keyval_name(keyval)
        dialog.response(Gtk.ResponseType.OK)
        return True

    dialog.accel = None
    dialog.connect("key-press-event", key)
    dialog.connect("map-event", lambda *_: GLib.idle_add(grab))
    dialog.show_all()
    answer = dialog.run()
    done[0] = True
    seat.ungrab()
    accel = dialog.accel
    dialog.destroy()
    return accel if answer == Gtk.ResponseType.OK else None


def build(nb, base, names):
    """La pestaña, en el cuaderno nb (base: el plugin del panel, o None)."""
    box = page(nb, _("Shortcuts"))
    # la explicación de la lista, en el tooltip de su título y de la lista
    shortcuts_help = _("The XFCE keyboard shortcuts related to workspaces. Those of the "
                       "window manager are changed in Settings → Window Manager → "
                       "Keyboard; the commands, in Settings → Keyboard → Application "
                       "Shortcuts.")
    shortcuts_title = heading(_("Workspace shortcuts"))
    shortcuts_title.set_tooltip_text(shortcuts_help)
    box.pack_start(shortcuts_title, False, False, 0)
    grid = Gtk.Grid(row_spacing=4, column_spacing=18, margin_start=6, margin_end=6)
    missing_label = label("", dim=True, wrap=True)
    # los comandos de xfspaces: su atajo, cambiarlo y quitarlo
    commands_grid = Gtk.Grid(row_spacing=4, column_spacing=6)
    command_keys = {}
    command_error = label("", wrap=True)
    command_error.set_no_show_all(True)
    for row, (which, _regex, command, text) in enumerate(xfspaces_commands()):
        name = label(text)
        name.set_hexpand(True)
        name.set_tooltip_text(f"xfspaces {command}")
        keys = label("", dim=True)
        change = Gtk.Button(label=_("Change…"))
        change.connect("clicked", lambda _b, w=which, t=text: capture_shortcut(w, t))
        remove = Gtk.Button.new_from_icon_name("edit-delete-symbolic", Gtk.IconSize.BUTTON)
        remove.set_tooltip_text(_("Remove the shortcut"))
        remove.connect("clicked", lambda _b, w=which: apply_command_shortcut(w, None))
        commands_grid.attach(name, 0, row, 1, 1)
        commands_grid.attach(keys, 1, row, 1, 1)
        commands_grid.attach(change, 2, row, 1, 1)
        commands_grid.attach(remove, 3, row, 1, 1)
        command_keys[which] = (keys, remove)

    def apply_command_shortcut(which, accel):
        result = set_command_shortcut(which, accel)
        command_error.set_text(result or "")
        command_error.set_visible(bool(result))
        fill()
        return result

    def capture_shortcut(which, text):
        accel = read_key_combination(box.get_toplevel(), text, suggested_key(which))
        if accel:
            apply_command_shortcut(which, accel)

    # los atajos de xfwm4 pasados a xfspaces
    takeover = {}
    takeover_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    takeover_error = label("", wrap=True)
    takeover_error.set_no_show_all(True)
    takeover_help = _("They use the same keys, which then run xfspaces go "
                      "and xfspaces move: turning them off gives the "
                      "shortcuts back to the window manager.")
    for kind, text in (
            ("go", _("The shortcut of the workspace you are on takes you back to the "
                     "previous one")),
            ("move", _("Moving the window with its shortcut takes you with it"))):
        takeover[kind] = switch_row(takeover_box, text, False, lambda on, k=kind: (
            None if loading_takeover[0] else set_takeover(k, on)), takeover_help)
    # agregar o quitar uno en medio: solo si hay alguno de esos atajos, con un
    # aviso mientras sean de xfwm4
    manage_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    takeover["manage"] = switch_row(
        manage_box, _("Adding a workspace next to the current one or removing the current "
                      "one keeps what belongs to each workspace in order"), False,
        lambda on: None if loading_takeover[0] else set_takeover("manage", on))
    # el aviso, mientras los atajos sean del gestor de ventanas: un ícono junto
    # al interruptor, con el texto en el tooltip
    manage_warning = Gtk.Image.new_from_icon_name("dialog-warning-symbolic",
                                                  Gtk.IconSize.MENU)
    manage_warning.set_tooltip_text(
        _("With the window manager's shortcuts, the wallpapers, desktop icons, "
          "applications and actions of the following workspaces stay in their old place: "
          "they end up on the wrong workspace."))
    manage_warning.set_no_show_all(True)
    takeover["manage"].get_parent().pack_end(manage_warning, False, False, 0)
    manage_box.set_no_show_all(True)
    for child in manage_box.get_children():
        child.show_all()
    takeover_box.pack_start(manage_box, False, False, 0)
    takeover_box.pack_start(takeover_error, False, False, 0)
    loading_takeover = [False]

    def set_takeover(kind, on):
        result = takeover_shortcuts(kind, on)
        takeover_error.set_text(result or "")
        takeover_error.set_visible(bool(result))
        fill()

    def fill():
        for child in grid.get_children():
            grid.remove(child)
        shortcuts, missing = scan_shortcuts(names)
        row = 0
        group = None
        for s in shortcuts:
            if s["group"] != group:
                group = s["group"]
                title = heading(shortcut_group_title(group))
                title.set_margin_top(0 if row == 0 else 8)
                grid.attach(title, 0, row, 2, 1)
                row += 1
            name = label(s["label"])
            name.set_hexpand(True)
            name.set_margin_start(12)
            keys = label(s["keys"], dim=True)
            keys.set_halign(Gtk.Align.END)
            grid.attach(name, 0, row, 1, 1)
            grid.attach(keys, 1, row, 1, 1)
            row += 1
        if not shortcuts:
            grid.attach(label(_("There are no workspace shortcuts."), dim=True), 0, 0, 2, 1)
        grid.show_all()
        missing_label.set_text(ngettext(
            "Not shown: {n} shortcut for a workspace you don't have yet. It will work "
            "if you add more workspaces.",
            "Not shown: {n} shortcuts for workspaces you don't have yet. They will work "
            "if you add more workspaces.",
            missing).format(n=missing))
        missing_label.set_visible(bool(missing))

        props = read_channel(SHORTCUTS_CHANNEL)
        for which, regex, _command, _text in xfspaces_commands():
            accel = command_shortcut(regex, props)
            keys, remove = command_keys[which]
            keys.set_text(accel_text(accel) if accel else _("no shortcut"))
            remove.set_sensitive(accel is not None)
        loading_takeover[0] = True
        for kind, state in takeover_state(props).items():
            takeover[kind].set_active(state)
        loading_takeover[0] = False
        xf, mine = manage_shortcuts(props)
        manage_box.set_visible(xf or mine)
        manage_warning.set_visible(xf)

    inner = Gtk.Box(border_width=6)
    inner.pack_start(grid, True, True, 0)
    shortcuts_list = scrolled(inner, 220)
    shortcuts_list.set_tooltip_text(shortcuts_help)
    box.pack_start(shortcuts_list, True, True, 0)
    box.pack_start(missing_label, False, False, 0)
    box.pack_start(heading(_("xfspaces commands")), False, False, 6)
    box.pack_start(commands_grid, False, False, 0)
    box.pack_start(command_error, False, False, 0)
    box.pack_start(takeover_box, False, False, 6)
    fill()
    missing_label.set_no_show_all(True)
    buttons = Gtk.Box(spacing=6)
    for text, kind in ((_("Window manager shortcuts…"), "xfwm4"),
                       (_("Application shortcuts…"), "command")):
        button = Gtk.Button(label=text)
        button.connect("clicked", lambda _b, k=kind: open_shortcut_settings(k))
        buttons.pack_start(button, False, False, 0)
    box.pack_start(buttons, False, False, 0)
