"""Propiedades → Workspaces: la lista de workspaces, los automáticos, el
nombre en pantalla, la pantalla completa y la ventana activa."""
from ..i18n import _
from ..settings import load_features, set_feature
from .widgets import page, switch_row
from .wslist import build_list


def build(nb, base, names):
    """La pestaña, en el cuaderno nb (base: el plugin del panel, o None)."""
    f = load_features()
    box = page(nb, _("Workspaces"), scroll=True)
    build_list(box)
    auto = switch_row(box, _("Enable automatic workspaces"), f["auto"],
                      lambda on: set_feature("auto", on), "\n\n".join((
                          _("The \"+\" of the switcher creates a workspace at the end "
                            "(you can also drag a window onto it). When the ones at the "
                            "end are left empty and you are not on them, they are "
                            "removed after a few seconds."),
                          _("A workspace counts as used while it has windows (also "
                            "minimized ones, not those always visible), its own desktop "
                            "icons, or an application launched from it that is still "
                            "loading."))))
    auto.get_parent().set_margin_top(12)        # separado de la lista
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
