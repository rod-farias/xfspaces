"""Propiedades → Escritorio, abajo: los fondos por workspace."""
from gi.repository import Gtk

from ..i18n import _
from ..settings import load_features, load_wallpaper, save_wallpaper, set_wallpaper_mode, ws_label
from .widgets import indented, label, switch_row


def section(box, names):
    """La sección, al final de box (names: los nombres de los workspaces)."""
    f = load_features()
    wp = load_wallpaper()
    # Un interruptor en negrita activa la característica, con una nota visible
    # que dice que solo rige para los fondos que cambia un programa externo.
    # Debajo, con sangría, los modos (la explicación de cada uno, en el tooltip
    # de su botón); solo se pueden elegir con la característica activada.
    current_mode = [wp["mode"]]

    def set_on(on):
        set_wallpaper_mode(current_mode[0] if on else "off")
        modes.set_sensitive(on)

    switch_row(box, _("Per-workspace rotating wallpapers"), f["wallpaper"], set_on,
               _("Off, xfspaces does not intervene: each new wallpaper is applied on "
                 "all workspaces, as usual."), bold=True)
    box.pack_start(label(_("Only for wallpapers that an external program changes "
                           "every so often (Variety, WallpaperDownloader, a script "
                           "with xfconf-query…): choose on which "
                           "workspaces each new one is applied. The wallpapers you "
                           "choose yourself in Settings → Desktop are always "
                           "respected."), dim=True, wrap=True),
                   False, False, 0)
    modes = indented(Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6))
    modes.set_sensitive(f["wallpaper"])
    box.pack_start(modes, False, False, 0)
    choices = [("per-workspace", _("Per workspace"),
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
            check.connect("toggled", toggled)
            sub.add(check)
        return sub

    def update_sensitivity():
        for mode, sub in subs.items():
            sub.set_sensitive(mode == current_mode[0])

    def chosen(w, mode):
        if not w.get_active():
            return
        current_mode[0] = mode
        set_wallpaper_mode(mode)
        update_sensitivity()

    for mode, title, desc in choices:
        radio = Gtk.RadioButton(label=title, group=group, active=mode == current_mode[0])
        radio.set_tooltip_text(desc)
        group = group or radio
        radio.connect("toggled", chosen, mode)
        modes.pack_start(radio, False, False, 0)
        if mode == "per-workspace":
            modes.pack_start(indented(label(_("Fixed workspaces:")), 2), False, False, 0)
            subs[mode] = indented(workspace_checks("fixed", wp["fixed"]), 2)
            modes.pack_start(subs[mode], False, False, 0)
        elif mode == "interleave":
            modes.pack_start(indented(label(_("Taking part:")), 2), False, False, 0)
            subs[mode] = indented(workspace_checks(
                "interleave", wp["interleave"] or range(len(names))), 2)
            modes.pack_start(subs[mode], False, False, 0)
    update_sensitivity()
