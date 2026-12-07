"""Propiedades → Acciones: las acciones de cada workspace."""
from gi.repository import Gdk, GLib, Gtk

from ..i18n import _, ngettext
from ..settings import (actions_limit, load_actions, load_features, save_actions, set_feature,
                        ws_label)
from ..system import action_support, audio_sinks, parse_layout, xkb_layouts
from .widgets import heading, label, page, switch_row


def build(nb, base, names):
    """La pestaña, en el cuaderno nb (base: el plugin del panel, o None)."""
    f = load_features()
    box = page(nb, _("Actions"))
    details = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)

    def set_on(on):
        set_feature("actions", on)
        details.set_sensitive(on)
    switch_row(box, _("Actions on entering and leaving each workspace"), f["actions"],
               set_on,
               _("What happens when you stay on a workspace. Do not disturb, "
                 "the keyboard layout, the audio output and the music go back "
                 "to how they were when you leave it."), bold=True)

    conf = load_actions()
    try:
        from gi.repository import GdkX11
        current = GdkX11.X11Screen.get_current_desktop(Gdk.Screen.get_default())
    except (ValueError, ImportError, TypeError):
        current = 0
    limit = actions_limit(f)
    count = limit if limit is not None else max(len(names), max(conf, default=-1) + 1, 1)
    ws_row = Gtk.Box(spacing=12)
    ws_row.pack_start(label(_("Workspace")), True, True, 0)
    ws_combo = Gtk.ComboBoxText(valign=Gtk.Align.CENTER)
    for n in range(count):
        ws_combo.append(str(n), ws_label(n, names))
    ws_combo.set_active_id(str(current if 0 <= current < count else 0))
    ws_row.pack_end(ws_combo, False, False, 0)
    details.pack_start(ws_row, False, False, 6)
    # Las acciones del workspace elegido arriba, dentro de un borde, justo
    # debajo de la lista: se ve que son de ese workspace.
    ws_frame = Gtk.Frame()
    ws_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, border_width=12)
    ws_frame.add(ws_box)
    details.pack_start(ws_frame, False, False, 0)
    if limit is not None:
        ws_row.set_tooltip_text(ngettext(
            "With automatic workspaces, only the fixed one has actions.",
            "With automatic workspaces, only the {n} fixed ones have actions.",
            limit).format(n=limit))

    loading = [False]
    pending = [0]
    editing = [int(ws_combo.get_active_id() or 0)]     # el workspace que se muestra

    def save(*_):
        pending[0] = 0
        if loading[0]:
            return False
        new = {}
        if dnd.get_active():
            new["dnd"] = True
        if pause.get_active():
            new["pause"] = True
        for key, entry in (("layout", layout_entry), ("enter", enter), ("leave", leave)):
            text = entry.get_text().strip()
            if text:
                new[key] = text
        if sink_combo.get_active_id():
            new["sink"] = sink_combo.get_active_id()
        all_conf = load_actions()
        if new:
            all_conf[editing[0]] = new
        else:
            all_conf.pop(editing[0], None)
        if all_conf != load_actions():
            save_actions(all_conf)
        return False

    def save_later(*_):
        """Las entradas de texto se guardan cuando dejas de escribir."""
        if loading[0]:
            return
        check_layout()
        if pending[0]:
            GLib.source_remove(pending[0])
        pending[0] = GLib.timeout_add(700, save)

    support = action_support()

    def needs(program):
        return _("It needs {program} (not installed).").format(program=program)

    def warning_icon(row):
        """Un ícono de advertencia al final de row, antes de su control (oculto
        hasta que haya algo que advertir, en su tooltip)."""
        icon = Gtk.Image.new_from_icon_name("dialog-warning-symbolic", Gtk.IconSize.MENU)
        icon.set_no_show_all(True)
        row.pack_end(icon, False, False, 0)
        return icon

    def explain(row, text, missing=None):
        """La explicación de una acción, en el tooltip de su fila; si falta el
        programa que la hace (missing), la fila se desactiva y un ícono de
        advertencia lo dice."""
        row.set_tooltip_text(text)
        if missing:
            icon = warning_icon(row)
            icon.set_tooltip_text(needs(missing))
            icon.show()
            row.set_tooltip_text(needs(missing))
            row.set_sensitive(False)

    dnd = switch_row(ws_box, _("Do not disturb"), False, lambda _on: save())
    explain(dnd.get_parent(),
            _("Notifications are not shown (they stay in the notification log)."),
            support["dnd"])
    pause = switch_row(ws_box, _("Pause music and videos"), False, lambda _on: save())
    explain(pause.get_parent(),
            _("Players that support it (most of them, also the browser) pause on "
              "entering and resume on leaving."))

    layout_row = Gtk.Box(spacing=12)
    layout_row.pack_start(label(_("Keyboard layout")), True, True, 0)
    store = Gtk.ListStore(str, str)
    for code, desc in sorted(xkb_layouts(), key=lambda cd: cd[1].lower()):
        store.append([code, desc])
    layout_combo = Gtk.ComboBox.new_with_model_and_entry(store)
    layout_combo.set_entry_text_column(0)
    desc_cell = Gtk.CellRendererText()
    desc_cell.set_property("foreground-rgba", Gdk.RGBA(0.6, 0.6, 0.6, 1))
    layout_combo.pack_start(desc_cell, True)
    layout_combo.add_attribute(desc_cell, "text", 1)
    layout_combo.set_valign(Gtk.Align.CENTER)
    layout_entry = layout_combo.get_child()
    layout_entry.set_placeholder_text(_("unchanged"))
    # que quepa "sin cambiar" (el texto vacío) con el botoncito para borrar
    layout_entry.set_width_chars(13)
    # Un botoncito para borrarla: vacía, la distribución no cambia en este
    # workspace. Se ve solo cuando hay algo escrito.
    layout_entry.connect("icon-press", lambda e, _pos, _ev: e.set_text(""))

    def clear_icon(e):
        e.set_icon_from_icon_name(Gtk.EntryIconPosition.SECONDARY,
                                  "edit-clear-symbolic" if e.get_text() else None)
        if e.get_text():
            e.set_icon_tooltip_text(
                Gtk.EntryIconPosition.SECONDARY,
                _("Clear: the keyboard layout does not change on this workspace"))
    layout_entry.connect("changed", clear_icon)
    layout_row.pack_end(layout_combo, False, False, 0)
    ws_box.pack_start(layout_row, False, False, 0)
    layout_help = _("Its code, like «us», «es» or «us(intl)» with a variant; empty, "
                    "it does not change.")
    explain(layout_row, layout_help, support["layout"])
    # un código que no es una distribución: el ícono de advertencia, junto a la lista
    layout_warning = warning_icon(layout_row)
    layout_warning.set_tooltip_text(_("Not a valid layout. Write its code, like «us», "
                                      "«es» or «us(intl)» with a variant."))

    sink_row = Gtk.Box(spacing=12)
    sink_row.pack_start(label(_("Audio output")), True, True, 0)
    sink_combo = Gtk.ComboBoxText(valign=Gtk.Align.CENTER)
    sink_row.pack_end(sink_combo, False, False, 0)
    ws_box.pack_start(sink_row, False, False, 0)
    sinks = audio_sinks() if not support["sink"] else []
    explain(sink_row, _("If it is not connected (say, headphones), it does not change."),
            support["sink"] and _("pactl or wpctl"))
    sink_combo.connect("changed", lambda _c: save())

    def dim_unchanged(_layout, cell, model, it, _data):
        """"Sin cambiar" (el id vacío) atenuado, como el texto vacío de la
        distribución: el color del texto, semitransparente."""
        if model[it][1] == "":
            color = sink_combo.get_style_context().get_color(Gtk.StateFlags.NORMAL)
            color.alpha = 0.55
            cell.set_property("foreground-rgba", color)
        else:
            cell.set_property("foreground-set", False)
    sink_combo.set_cell_data_func(sink_combo.get_cells()[0], dim_unchanged, None)

    def fill_sinks(chosen):
        sink_combo.remove_all()
        sink_combo.append("", _("unchanged"))
        for sink in sinks:
            sink_combo.append(sink["name"], sink["desc"])
        if chosen and chosen not in {x["name"] for x in sinks}:
            sink_combo.append(chosen, _("{name} (not connected)").format(name=chosen))
        sink_combo.set_active_id(chosen or "")

    def check_layout():
        if support["layout"]:
            return
        text = layout_entry.get_text().strip()
        layout_warning.set_visible(bool(text) and parse_layout(text) is None)

    commands_help = _("They run with sh, from your home folder, and receive "
                      "$XFSPACES_WORKSPACE and $XFSPACES_WORKSPACE_NAME (this "
                      "workspace), $XFSPACES_FROM and $XFSPACES_TO (numbers "
                      "counting from 1). If one fails, the xfspaces log says so.")

    # "Al entrar" y "Al salir" del mismo ancho: los dos campos quedan alineados
    command_labels = Gtk.SizeGroup(mode=Gtk.SizeGroupMode.HORIZONTAL)

    def command_row(text):
        row = Gtk.Box(spacing=12)
        row.set_tooltip_text(commands_help)
        row_label = label(text)
        command_labels.add_widget(row_label)
        row.pack_start(row_label, False, False, 0)
        entry = Gtk.Entry(placeholder_text=_("command"))
        row.pack_start(entry, True, True, 0)
        ws_box.pack_start(row, False, False, 0)
        return entry

    commands_title = heading(_("Your own commands"))
    commands_title.set_tooltip_text(commands_help)
    ws_box.pack_start(commands_title, False, False, 6)
    enter = command_row(_("On entering"))
    leave = command_row(_("On leaving"))

    def flush(*_):
        if pending[0]:              # lo escrito y todavía no guardado
            GLib.source_remove(pending[0])
            save()

    def show(*_):
        flush()
        editing[0] = int(ws_combo.get_active_id() or 0)
        loading[0] = True
        c = load_actions().get(editing[0], {})
        dnd.set_active(bool(c.get("dnd")))
        pause.set_active(bool(c.get("pause")))
        layout_entry.set_text(c.get("layout", ""))
        fill_sinks(c.get("sink"))
        enter.set_text(c.get("enter", ""))
        leave.set_text(c.get("leave", ""))
        check_layout()
        loading[0] = False

    for entry in (layout_entry, enter, leave):
        entry.connect("changed", save_later)
        entry.connect("focus-out-event", lambda *_: (flush(), False)[1])
    ws_combo.connect("changed", show)
    box.connect("destroy", flush)
    show()
    details.set_sensitive(f["actions"])
    box.pack_start(details, False, False, 0)
