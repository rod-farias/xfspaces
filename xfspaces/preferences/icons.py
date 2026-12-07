"""Propiedades → Escritorio, arriba: los íconos por workspace."""
from gi.repository import Gtk

from ..i18n import _
from ..icons import IconsError, desktop_dir, set_icons_feature, visible_entries
from ..settings import load_features, load_icons, toggle_shared
from .widgets import heading, label, scrolled, switch_row


def section(box):
    """La sección, al final de box."""
    f = load_features()
    warning = label("", wrap=True)
    common = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
    busy = [False]

    def set_on(on):
        if busy[0]:
            return
        message = set_icons_feature(on, wait=False)
        if isinstance(message, IconsError):
            busy[0] = True
            sw.set_active(False)
            busy[0] = False
        warning.set_text(message or "")
        warning.set_visible(bool(message))
        common_box.set_sensitive(load_features()["icons"])

    sw = switch_row(box, _("Each workspace has its own desktop icons"), f["icons"], set_on,
                    _("Each workspace has its own desktop: what you leave on one "
                      "workspace's desktop does not appear on the others."), bold=True)
    box.pack_start(warning, False, False, 0)
    # Carpeta personal, Papelera, dispositivos...: los dibuja xfdesktop según
    # su configuración, no son archivos de la carpeta del escritorio.
    box.pack_start(label(_("XFCE's own icons (Home, Trash, devices…) always "
                           "appear on every workspace."), dim=True, wrap=True),
                   False, False, 0)

    common_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
    common_heading = heading(_("Desktop icons shared by all workspaces"))
    common_heading.set_margin_top(12)
    common_box.pack_start(common_heading, False, False, 0)
    shared = set(load_icons()["shared"])
    entries = sorted(set(visible_entries(desktop_dir())) | shared, key=str.lower)
    for name in entries:
        check = Gtk.CheckButton(label=name, active=name in shared, margin_start=6)
        check.connect("toggled", lambda w, n=name: toggle_shared(n, w.get_active()))
        common.add(check)
    placeholder = label(_("The desktop is empty"), dim=True)
    placeholder.set_margin_start(6)
    placeholder.show()
    common.set_placeholder(placeholder)
    common_box.pack_start(scrolled(common, 160), True, True, 0)
    common_box.set_sensitive(f["icons"])
    box.pack_start(common_box, True, True, 0)
    box.connect("map", lambda *_: warning.set_visible(bool(warning.get_text())))
