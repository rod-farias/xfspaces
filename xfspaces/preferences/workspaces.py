"""Propiedades → Workspaces: la lista de workspaces, los automáticos, el
nombre en pantalla, la pantalla completa, la ventana activa y los workspaces
guardados."""
from gi.repository import GLib, Gtk

from ..i18n import _
from ..settings import (AUTO_PREFIX_MAX, auto_name, load_auto, load_features, set_auto_prefix,
                        set_feature)
from .savedlist import build_saved
from .widgets import indented, label, page, switch_row
from .wslist import build_list


def build(nb, base, names):
    """La pestaña, en el cuaderno nb (base: el plugin del panel, o None)."""
    f = load_features()
    box = page(nb, _("Workspaces"), scroll=True)
    build_list(box)

    def auto_changed(on):
        set_feature("auto", on)
        prefix_row.set_sensitive(on)

    auto = switch_row(box, _("Enable automatic workspaces"), f["auto"],
                      auto_changed, "\n\n".join((
                          _("The \"+\" of the switcher creates a workspace at the end "
                            "(you can also drag a window onto it). When the ones at the "
                            "end are left empty and you are not on them, they are "
                            "removed after a few seconds."),
                          _("A workspace counts as used while it has windows (also "
                            "minimized ones, not those always visible), its own desktop "
                            "icons, or an application launched from it that is still "
                            "loading."))))
    auto.get_parent().set_margin_top(12)        # separado de la lista
    prefix_row = indented(auto_prefix_row())
    prefix_row.set_sensitive(f["auto"])
    box.pack_start(prefix_row, False, False, 0)
    switch_row(box, _("Show the workspace name on screen when switching"), f["osd"],
               lambda on: set_feature("osd", on),
               _("For a moment, in the middle of the screen, with a dot for each "
                 "workspace."))
    switch_row(box, _("Full screen windows go to their own workspace"), f["fullscreen"],
               lambda on: set_feature("fullscreen", on),
               _("Like on macOS: a window that goes full screen moves to an "
                 "empty workspace at the end, and you go with it; when it "
                 "leaves full screen, it comes back. If it was alone on its "
                 "workspace, it stays there."))
    switch_row(box, _("Remember the active window of each workspace"), f["focus"],
               lambda on: set_feature("focus", on),
               _("When you return to a workspace, the window you were using "
                 "there gets the focus back and comes to the front, even if "
                 "you activated an always visible window on another "
                 "workspace in the meantime."))
    build_saved(box)


def auto_prefix_row():
    """El prefijo del nombre de los automáticos, con un ejemplo al lado (el
    nombre que tendría el próximo). Se guarda al dejar de escribir."""
    row = Gtk.Box(spacing=12)
    row.set_tooltip_text(_("New automatic workspaces are named with this text and their "
                           "number: with AUTO, AUTO4; with a space after it, AUTO 4. "
                           "Empty, just the number. Those named this way take the new "
                           "text; those you renamed keep their name."))
    row.pack_start(label(_("Name of the automatic ones")), False, False, 0)
    entry = Gtk.Entry(text=load_auto()["prefix"], max_length=AUTO_PREFIX_MAX,
                      width_chars=10, placeholder_text=_("no prefix"))
    example = label("", dim=True)
    row.pack_end(example, False, False, 0)
    row.pack_end(entry, False, False, 0)
    pending = [0]

    def next_number():
        conf = load_auto()
        return conf["fixed"] or 1

    def show_example(*_a):
        name = auto_name(next_number(), entry.get_text().lstrip())
        example.set_text(_("→ {name}").format(name=name))

    def save():
        pending[0] = 0
        set_auto_prefix(entry.get_text())
        return False

    def changed(_e):
        show_example()
        if pending[0]:
            GLib.source_remove(pending[0])
        pending[0] = GLib.timeout_add(700, save)

    def flush(*_a):
        if pending[0]:
            GLib.source_remove(pending[0])
            save()
        return False

    entry.connect("changed", changed)
    entry.connect("focus-out-event", flush)
    entry.connect("destroy", flush)
    show_example()
    return row
