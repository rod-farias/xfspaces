"""La ventana de «Buscar problemas» (Propiedades → xfspaces): lo mismo que
xfspaces doctor, con un ícono por resultado y un botón para copiarlo."""
from gi.repository import Gdk, GLib, Gtk

from ..commands.doctor import ERROR, NOTE, OK, WARNING, diagnose, report, summary
from ..i18n import _
from .widgets import heading, label, scrolled

ICONS = {OK: "object-select-symbolic", NOTE: "dialog-information-symbolic",
         WARNING: "dialog-warning-symbolic", ERROR: "dialog-error-symbolic"}
COPY, AGAIN = 1, 2


def result_row(level, text, fix):
    row = Gtk.Box(spacing=10)
    row.pack_start(Gtk.Image(icon_name=ICONS[level], icon_size=Gtk.IconSize.MENU,
                             valign=Gtk.Align.START, margin_top=1), False, False, 0)
    texts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
    texts.pack_start(label(text, wrap=True), False, False, 0)
    if fix:
        texts.pack_start(label(f"→ {fix}", dim=True, wrap=True), False, False, 0)
    row.pack_start(texts, True, True, 0)
    return row


def show_diagnosis(parent):
    """Revisa y muestra el resultado, en una ventana sobre parent."""
    dialog = Gtk.Dialog(title=_("Check for problems"), transient_for=parent, modal=True)
    dialog.set_default_size(440, 400)
    copy = dialog.add_button(_("C_opy"), COPY)
    copy.set_tooltip_text(_("Copies this as text, to include it when you report a problem"))
    dialog.add_button(_("Check _again"), AGAIN)
    dialog.add_button(_("_Close"), Gtk.ResponseType.CLOSE)
    dialog.set_default_response(Gtk.ResponseType.CLOSE)
    area = dialog.get_content_area()
    area.set_border_width(12)
    area.set_spacing(8)
    title = heading("")
    area.pack_start(title, False, False, 0)
    rows = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, border_width=8)
    area.pack_start(scrolled(rows, 240), True, True, 0)
    results = []

    def check():
        results[:] = diagnose()
        for child in rows.get_children():
            child.destroy()
        for result in results:
            rows.pack_start(result_row(*result), False, False, 0)
        rows.show_all()
        title.set_markup(f"<b>{GLib.markup_escape_text(summary(results))}</b>")

    def on_response(_dialog, response):
        if response == COPY:
            clipboard = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
            clipboard.set_text(report(results), -1)
            clipboard.store()           # sigue copiado al cerrar Propiedades
        elif response == AGAIN:
            check()
        else:
            dialog.destroy()
    dialog.connect("response", on_response)
    check()
    dialog.show_all()
    return dialog
