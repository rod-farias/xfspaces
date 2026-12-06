"""Propiedades → Selector, abajo: los colores y la letra del selector de
workspaces."""
from gi.repository import Gdk, GLib, Gtk

from ..i18n import _
from .pager import STYLE_PROPOSED, STYLE_STATES, panel_get, panel_set
from .widgets import heading, label, switch_row


def section(box, base):
    """La sección, al final de box (base: el plugin del panel)."""
    box.pack_start(Gtk.Separator(margin_top=6, margin_bottom=6), False, False, 0)
    # Encendido, el estilo de la tabla; apagado, el del sistema. El título va
    # en negrita, como el de una sección.
    custom = switch_row(box, _("Custom style"), panel_get(f"{base}/custom-style", False),
                        lambda on: (panel_set(f"{base}/custom-style", on), sync()),
                        _("It applies to the buttons, the single button and the "
                          "miniatures. In the miniatures, a background with "
                          "transparency tints the wallpaper. Off, the switcher uses "
                          "the system style."))
    title = custom.get_parent().get_children()[0]
    title.set_markup(f"<b>{GLib.markup_escape_text(title.get_text())}</b>")

    grid = Gtk.Grid(row_spacing=6, column_spacing=12, margin_start=18, margin_top=6)
    for col, (_state, title) in enumerate(STYLE_STATES, 1):
        w = heading(title)
        w.set_hexpand(True)
        grid.attach(w, col, 0, 1, 1)
    unchecked = _("Unchecked, the option stays as in the system, except the background "
                  "with the mouse over: that one is computed from the background and the "
                  "text so the text stays readable.")
    system_font = Gtk.Settings.get_default().get_property("gtk-font-name")

    def cell(key, chooser, get_value):
        """Casilla y selector: sin marcar, el atributo queda como en el tema."""
        check = Gtk.CheckButton(active=bool(panel_get(f"{base}/{key}", "")))
        check.set_tooltip_text(unchecked)

        def changed(*_args):
            chooser.set_sensitive(check.get_active())
            panel_set(f"{base}/{key}", get_value() if check.get_active() else None)
        check.connect("toggled", changed)
        chooser.set_sensitive(check.get_active())
        cell_box = Gtk.Box(spacing=6)
        cell_box.pack_start(check, False, False, 0)
        cell_box.pack_start(chooser, True, True, 0)
        return cell_box, check, changed

    def color_cell(key):
        rgba = Gdk.RGBA()
        if not rgba.parse(panel_get(f"{base}/{key}", "") or STYLE_PROPOSED[key]):
            rgba.parse(STYLE_PROPOSED[key])
        chooser = Gtk.ColorButton.new_with_rgba(rgba)
        chooser.set_use_alpha(True)
        cell_box, check, changed = cell(key, chooser, lambda: chooser.get_rgba().to_string())
        chooser.connect("color-set", lambda *_: check.get_active() and changed())
        return cell_box

    def font_cell(key):
        chooser = Gtk.FontButton(font=panel_get(f"{base}/{key}", "") or system_font,
                                 use_font=True, show_size=True)
        cell_box, check, changed = cell(key, chooser, chooser.get_font)
        chooser.connect("font-set", lambda *_: check.get_active() and changed())
        return cell_box

    rows = [(_("Background"), "background", color_cell),
            (_("Background with the mouse over"), "hover-background", color_cell),
            (_("Font (family, style and size)"), "font", font_cell),
            (_("Text color"), "color", color_cell)]
    for row, (text, attr, make) in enumerate(rows, 1):
        grid.attach(label(text), 0, row, 1, 1)
        for col, (state, _title) in enumerate(STYLE_STATES, 1):
            grid.attach(make(f"{state}-{attr}"), col, row, 1, 1)
    box.pack_start(grid, False, False, 0)

    def sync(*_args):
        grid.set_sensitive(custom.get_active())
    sync()
