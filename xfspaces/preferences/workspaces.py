"""Propiedades → Workspaces: los workspaces automáticos, el nombre en
pantalla, la pantalla completa y la ventana activa."""
from gi.repository import Gtk

from ..i18n import _
from ..panel import refresh_genmon
from ..settings import load_auto, load_features, save_auto, set_feature
from .widgets import after, heading, label, page, switch_row


def build(nb, base, names):
    """La pestaña, en el cuaderno nb (base: el plugin del panel, o None)."""
    f = load_features()
    box = page(nb, _("Workspaces"))
    box.pack_start(heading(_("Automatic workspaces")), False, False, 0)
    box.pack_start(label(_("The \"+\" of the switcher creates a workspace at the end (you "
                           "can also drag a window onto it). When the ones at the end are "
                           "left empty and you are not on them, they are removed after a "
                           "few seconds."), dim=True, wrap=True), False, False, 0)

    def set_on(on):
        set_feature("auto", on)
        refresh_genmon()
        fixed_row.set_sensitive(on)
    switch_row(box, _("Enabled"), f["auto"], set_on)

    fixed_row = Gtk.Box(spacing=12)
    fixed_row.pack_start(label(_("Fixed workspaces")), True, True, 0)
    current = load_auto()["fixed"] or max(1, len(names))
    fixed = Gtk.SpinButton.new_with_range(1, 36, 1)
    fixed.set_value(current)
    fixed.set_valign(Gtk.Align.CENTER)
    fixed.connect("value-changed",
                  lambda w: (save_auto({"fixed": int(w.get_value())}), refresh_genmon()))
    fixed_row.pack_end(fixed, False, False, 0)
    fixed_row.set_sensitive(f["auto"])
    box.pack_start(fixed_row, False, False, 0)
    box.pack_start(label(_("The first ones (like HOME and WORK) are never added or removed; "
                           "the automatic ones come after them. Only empty workspaces at "
                           "the end are removed: one left empty in between stays until the "
                           "ones after it are empty too."), dim=True, wrap=True),
                   False, False, 0)
    box.pack_start(label(_("A workspace counts as used while it has windows (also "
                           "minimized ones, not those always visible), its own desktop "
                           "icons, or an application launched from it that is still "
                           "loading. To add or remove workspaces by hand, turn this off "
                           "first: otherwise xfspaces adjusts them again."),
                         dim=True, wrap=True), False, False, 0)

    box.pack_start(heading(_("When switching")), False, False, 6)
    switch_row(box, _("Show the workspace name on screen"), f["osd"],
               after(lambda on: set_feature("osd", on)))
    box.pack_start(label(_("For a moment, in the middle of the screen, with a dot for each "
                           "workspace."), dim=True, wrap=True), False, False, 0)
    switch_row(box, _("Full screen windows go to their own workspace"), f["fullscreen"],
               after(lambda on: set_feature("fullscreen", on)))
    box.pack_start(label(_("Like on macOS: a window that goes full screen moves to an "
                           "empty workspace at the end, and you go with it; when it "
                           "leaves full screen, it comes back. If it was alone on its "
                           "workspace, it stays there."), dim=True, wrap=True),
                   False, False, 0)

    box.pack_start(heading(_("Active window")), False, False, 6)
    switch_row(box, _("Remember the active window of each workspace"), f["focus"],
               after(lambda on: set_feature("focus", on)))
    box.pack_start(label(_("When you return to a workspace, the window you were using "
                           "there gets the focus back and comes to the front, even if "
                           "you activated an always visible window on another "
                           "workspace in the meantime."), dim=True, wrap=True),
                   False, False, 0)
