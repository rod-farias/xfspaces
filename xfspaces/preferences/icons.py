"""Propiedades → Íconos: los íconos por workspace."""
from gi.repository import Gtk

from ..i18n import _
from ..icons import IconsError, desktop_dir, set_icons_feature, visible_entries
from ..panel import refresh_genmon
from ..settings import load_features, load_icons, toggle_shared
from .widgets import heading, label, page, scrolled, switch_row


def build(nb, base, names):
    """La pestaña, en el cuaderno nb (base: el plugin del panel, o None)."""
    f = load_features()
    box = page(nb, _("Icons"))
    box.pack_start(heading(_("Per-workspace desktop icons")), False, False, 0)
    box.pack_start(label(_("Each workspace has its own desktop: what you leave on one "
                           "workspace's desktop does not appear on the others."),
                         dim=True, wrap=True), False, False, 0)
    warning = label("", wrap=True)
    common = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
    busy = [False]

    def set_on(on):
        if busy[0]:
            return
        message = set_icons_feature(on, wait=False)
        refresh_genmon()
        if isinstance(message, IconsError):
            busy[0] = True
            sw.set_active(False)
            busy[0] = False
        warning.set_text(message or "")
        warning.set_visible(bool(message))
        common_box.set_sensitive(load_features()["icons"])

    sw = switch_row(box, _("Enabled"), f["icons"], set_on)
    box.pack_start(warning, False, False, 0)

    common_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    common_box.pack_start(heading(_("Shared by all workspaces")), False, False, 6)
    shared = set(load_icons()["shared"])
    entries = sorted(set(visible_entries(desktop_dir())) | shared, key=str.lower)
    for name in entries:
        check = Gtk.CheckButton(label=name, active=name in shared, margin_start=6)
        check.connect("toggled", lambda w, n=name: (toggle_shared(n, w.get_active()),
                                                    refresh_genmon()))
        common.add(check)
    placeholder = label(_("The desktop is empty"), dim=True)
    placeholder.set_margin_start(6)
    placeholder.show()
    common.set_placeholder(placeholder)
    common_box.pack_start(scrolled(common, 160), True, True, 0)
    common_box.set_sensitive(f["icons"])
    box.pack_start(common_box, True, True, 0)
    box.connect("map", lambda *_: warning.set_visible(bool(warning.get_text())))
