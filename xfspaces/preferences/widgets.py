"""Piezas comunes de las pestañas de Propiedades."""
from gi.repository import GLib, Gtk

from ..panel import refresh_genmon


def label(text, dim=False, wrap=False):
    w = Gtk.Label(label=text, xalign=0)
    if dim:
        w.get_style_context().add_class("dim-label")
    if wrap:
        w.set_line_wrap(True)
        w.set_max_width_chars(52)
    return w


def heading(text):
    w = Gtk.Label(xalign=0)
    w.set_markup(f"<b>{GLib.markup_escape_text(text)}</b>")
    return w


def page(notebook, title):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, border_width=12)
    notebook.append_page(box, Gtk.Label(label=title))
    return box


def switch_row(box, text, active, on_change):
    row = Gtk.Box(spacing=12)
    row.pack_start(label(text), True, True, 0)
    sw = Gtk.Switch(active=active, valign=Gtk.Align.CENTER)
    sw.connect("notify::active", lambda w, _p: on_change(w.get_active()))
    row.pack_end(sw, False, False, 0)
    box.pack_start(row, False, False, 0)
    return sw


def indented(widget, level=1):
    widget.set_margin_start(18 * level)
    return widget


def scrolled(child, height):
    sc = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER,
                            min_content_height=height, shadow_type=Gtk.ShadowType.IN)
    sc.add(child)
    return sc


def after(fn):
    """Aplica un cambio y actualiza el ícono de Generic Monitor, si lo hay."""
    def run(*a):
        fn(*a)
        refresh_genmon()
    return run
