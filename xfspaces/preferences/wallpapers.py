"""Propiedades → Fondos: los fondos por workspace."""
from gi.repository import Gtk

from ..i18n import _
from ..panel import refresh_genmon
from ..settings import load_features, load_wallpaper, save_wallpaper, set_wallpaper_mode, ws_label
from .widgets import heading, indented, label, page


def build(nb, base, names):
    """La pestaña, en el cuaderno nb (base: el plugin del panel, o None)."""
    f = load_features()
    wp = load_wallpaper()
    box = page(nb, _("Wallpapers"))
    box.pack_start(heading(_("Per-workspace wallpapers")), False, False, 0)
    box.pack_start(label(_("Where each new wallpaper set by an external service (Variety, "
                           "scripts…) is applied. Your changes in Settings → Desktop are "
                           "always respected."), dim=True, wrap=True), False, False, 0)
    current = wp["mode"] if f["wallpaper"] else "off"
    choices = [("off", _("Off"), _("On all workspaces, as usual")),
               ("per-workspace", _("Per workspace"),
                _("On all of them, except the fixed workspaces, which keep their wallpaper")),
               ("interleave", _("Interleaved"),
                _("On a single workspace, in turns")),
               ("visible", _("Only the visible workspace"),
                _("Only on the workspace you are viewing"))]
    group = None
    subs = {}

    def workspace_checks(key, selected):
        sub = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=4,
                          column_spacing=6, homogeneous=False)
        for n in range(len(names)):
            check = Gtk.CheckButton(label=ws_label(n, names), active=n in selected)

            def toggled(w, n=n):
                conf = load_wallpaper()
                chosen = set(conf[key] or (range(len(names)) if key == "interleave" else []))
                chosen = chosen | {n} if w.get_active() else chosen - {n}
                conf[key] = sorted(chosen)
                save_wallpaper(conf)
                refresh_genmon()
            check.connect("toggled", toggled)
            sub.add(check)
        return sub

    def update_sensitivity():
        for mode, sub in subs.items():
            sub.set_sensitive(mode == current_mode[0])

    current_mode = [current]

    def chosen(w, mode):
        if not w.get_active():
            return
        set_wallpaper_mode(mode)
        refresh_genmon()
        current_mode[0] = mode
        update_sensitivity()

    for mode, title, desc in choices:
        radio = Gtk.RadioButton(label=title, group=group, active=mode == current)
        group = group or radio
        radio.connect("toggled", chosen, mode)
        box.pack_start(radio, False, False, 0)
        box.pack_start(indented(label(desc, dim=True, wrap=True), 2), False, False, 0)
        if mode == "per-workspace":
            box.pack_start(indented(label(_("Fixed workspaces:")), 2), False, False, 0)
            subs[mode] = indented(workspace_checks("fixed", wp["fixed"]), 2)
            box.pack_start(subs[mode], False, False, 0)
        elif mode == "interleave":
            box.pack_start(indented(label(_("Taking part:")), 2), False, False, 0)
            subs[mode] = indented(workspace_checks(
                "interleave", wp["interleave"] or range(len(names))), 2)
            box.pack_start(subs[mode], False, False, 0)
    update_sensitivity()
