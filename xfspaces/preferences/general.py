"""Propiedades → General: xfspaces activo o en pausa y las opciones del
selector de workspaces del plugin del panel."""
import subprocess

from gi.repository import Gio, GLib, Gtk

from .. import APP, VERSION
from ..autostart import daemon_autostart, set_daemon_autostart
from ..i18n import _, ngettext
from ..paths import PID_FILE
from ..process import running_pid, start_daemon, stop_daemon
from ..settings import load_features
from ..tray import PACKAGE as TRAY_PACKAGE
from ..tray import set_tray, tray_available
from .pager import (BUTTON_WIDTH, ICONS_PADDING, ICONS_RESERVE, LABEL_ANGLES, LONG_NAME,
                    MAX_ICONS_RESERVE, MIN_LINE_BUTTONS, MIN_LINE_MINI, NAME_POSITIONS,
                    PAGER_DEFAULTS, panel_get, panel_set, plugin_panel)
from .widgets import heading, indented, label, page, switch_row


def build(nb, base, names):
    """La pestaña, en el cuaderno nb (base: el plugin del panel, o None)."""
    box = page(nb, _("General"))
    box.pack_start(heading(f"{APP} {VERSION}"), False, False, 0)

    # Activo o en pausa: no es una opción que se guarde, sino lo que pasa
    # ahora (al iniciar sesión manda «Iniciar xfspaces al iniciar sesión").
    # Se sigue el archivo de PID, por si se pausa o se reanuda desde el menú,
    # la bandeja o xfspaces toggle con Propiedades abierto.
    status_row = Gtk.Box(spacing=12)
    status = label("")
    toggle = Gtk.Button(valign=Gtk.Align.CENTER)
    status_row.pack_start(status, True, True, 0)
    status_row.pack_end(toggle, False, False, 0)
    box.pack_start(status_row, False, False, 0)
    state = label("", dim=True, wrap=True)
    box.pack_start(state, False, False, 0)

    def show_state(*_args):
        active = running_pid() is not None
        status.set_text(_("xfspaces is active") if active else _("xfspaces is paused"))
        toggle.set_label(_("Pause") if active else _("Resume"))
        state.set_text(
            _("It opens applications on their workspace and changes wallpapers, desktop "
              "icons and actions, along with the other options in these tabs. Pausing it "
              "stops all of that for a while; the switcher keeps working.") if active else
            _("Windows are not moved to their workspace, and wallpapers, desktop icons, "
              "actions and automatic workspaces do not change. The switcher keeps working. "
              "It starts again at the next login if it starts with the session."))
        return GLib.SOURCE_REMOVE

    def toggled(_b):
        if running_pid():
            stop_daemon()
        else:
            start_daemon()
        show_state()
    toggle.connect("clicked", toggled)
    show_state()
    pending = [0]

    def pid_changed(*_args):
        # el daemon escribe o borra su PID un momento antes o después de estar
        # listo o de terminar: se mira poco después
        if pending[0]:
            GLib.source_remove(pending[0])

        def later():
            pending[0] = 0
            return show_state()
        pending[0] = GLib.timeout_add(300, later)
    monitor = Gio.File.new_for_path(PID_FILE).monitor_file(Gio.FileMonitorFlags.NONE, None)
    monitor.connect("changed", pid_changed)
    status_row.pid_monitor = monitor        # vive lo que vive la pestaña

    # La casilla «xfspaces» de Sesión e inicio → Autoarranque de aplicaciones.
    autostart_note = label("", dim=True, wrap=True)

    def set_autostart(on):
        try:
            set_daemon_autostart(on)
            autostart_note.set_visible(False)
        except OSError as e:
            autostart_note.set_text(str(e))
            autostart_note.set_visible(True)
    autostart = switch_row(box, _("Start xfspaces when logging in"), daemon_autostart(),
                           set_autostart)
    autostart.get_parent().set_tooltip_text(
        _("The same as the «xfspaces» entry in Settings → Session and Startup → "
          "Application Autostart. Without it, xfspaces starts paused: resume it from "
          "its menu when you want it."))
    box.pack_start(autostart_note, False, False, 0)
    autostart_note.set_no_show_all(True)

    # El ícono en la bandeja de estado: de xfspaces, no de un plugin, así que
    # está también sin el plugin del panel.
    tray_note = label("", dim=True, wrap=True)

    def set_tray_icon(on):
        error = set_tray(on)
        tray_note.set_text(error or "")
        tray_note.set_visible(bool(error))
    tray = switch_row(box, _("Show the icon in the status tray"), load_features()["tray"],
                      set_tray_icon)
    box.pack_start(tray_note, False, False, 0)
    tray_note.set_no_show_all(True)
    if not tray_available():
        tray.set_sensitive(tray.get_active())     # para poder apagarlo, si quedó encendido
        tray_note.set_text(_("Needs the package {package}.").format(package=TRAY_PACKAGE))
        tray_note.set_visible(True)

    if base is None:
        return
    box.pack_start(Gtk.Separator(margin_top=6, margin_bottom=6), False, False, 0)
    box.pack_start(heading(_("Workspace switcher")), False, False, 0)
    conf = {k: panel_get(f"{base}/{k}", v) for k, v in PAGER_DEFAULTS.items()}

    grid = Gtk.Grid(row_spacing=6, column_spacing=12)
    row = 0

    def grid_row(text, widget):
        nonlocal row
        grid.attach(label(text), 0, row, 1, 1)
        widget.set_halign(Gtk.Align.END)
        widget.set_hexpand(True)
        grid.attach(widget, 1, row, 1, 1)
        row += 1
        return widget

    show_pager = Gtk.Switch(active=conf["show-pager"])
    show_pager.connect("notify::active",
                       lambda w, _p: panel_set(f"{base}/show-pager", w.get_active()))
    grid_row(_("Show the workspace switcher"), show_pager)

    look = Gtk.ComboBoxText()
    look.append("buttons", _("Buttons"))
    look.append("miniatures", _("Miniatures"))
    look.append("icons", _("Window icons"))
    look.append("single", _("Single button (the active workspace)"))
    look.set_active_id("single" if conf["single-button"] else
                       "icons" if conf["icon-view"] else
                       "miniatures" if conf["miniature-view"] else "buttons")
    grid_row(_("Appearance"), look)
    look_label = grid.get_child_at(0, row - 1)

    click = Gtk.ComboBoxText()
    click.append("next", _("Go to the next workspace"))
    click.append("list", _("Show the list of workspaces"))
    if not click.set_active_id(conf["click-action"]):
        click.set_active_id("next")
    click.connect("changed", lambda w: panel_set(f"{base}/click-action", w.get_active_id()))
    grid_row(_("On click"), click)
    click_label = indented(grid.get_child_at(0, row - 1))

    rows = Gtk.SpinButton.new_with_range(1, max(len(names), 1), 1)
    rows.set_value(conf["rows"])
    rows.connect("value-changed",
                 lambda w: panel_set(f"{base}/rows", int(w.get_value())))
    grid_row(_("Number of rows"), rows)
    rows_label = grid.get_child_at(0, row - 1)
    # Con más filas de las que caben en el panel, el plugin usa las que caben.
    panel_mode, panel_size = plugin_panel(base)
    if panel_mode == 1:
        # en un panel vertical, las filas de workspaces van como columnas
        rows_label.set_text(_("Number of columns"))
    rows_note = indented(label("", dim=True, wrap=True))
    grid.attach(rows_note, 0, row, 2, 1)
    row += 1

    def rows_fit():
        mini = look.get_active_id() in ("miniatures", "icons")
        return max(1, (panel_size + 1) // ((MIN_LINE_MINI if mini else MIN_LINE_BUTTONS) + 1))

    mini_names = Gtk.Switch(active=conf["miniature-names"])
    mini_names.connect("notify::active",
                       lambda w, _p: panel_set(f"{base}/miniature-names", w.get_active()))
    grid_row(_("Show the workspace name"), mini_names)
    mini_names_label = grid.get_child_at(0, row - 1)

    # Nombres largos o que terminan en número (como "Área de trabajo 1",
    # el de xfwm4) no caben en una miniatura: se acortan o queda el número.
    odd = [n for n in names
           if len(n) > LONG_NAME or (n.rstrip()[-1:] or "x").isdigit()]
    names_warning = Gtk.Box(spacing=6, margin_start=18)
    names_warning.pack_start(Gtk.Image.new_from_icon_name(
        "dialog-warning-symbolic", Gtk.IconSize.MENU), False, False, 0)
    if odd:
        names_warning.pack_start(label(
            _("Some names are long or end in a number, like «{name}». "
              "If they do not fit in the miniature they are shortened or only the "
              "workspace number is shown. Short names that differ from the start, "
              "like HOME or WORK, read better; change them in «Workspace settings…»."
              ).format(name=odd[0]), dim=True, wrap=True),
            True, True, 0)
    grid.attach(names_warning, 0, row, 2, 1)
    row += 1

    numbering_label = label(_("Show the workspace number"))
    numbering = Gtk.Switch(active=conf["numbering"], halign=Gtk.Align.END, hexpand=True)
    numbering.connect("notify::active",
                      lambda w, _p: panel_set(f"{base}/numbering", w.get_active()))
    grid.attach(numbering_label, 0, row, 1, 1)
    grid.attach(numbering, 1, row, 1, 1)
    row += 1

    # Dónde va el texto: en línea, arriba o abajo; automático según el
    # alto de un panel horizontal (en uno vertical, arriba).
    name_pos = Gtk.ComboBoxText()
    for value, text in NAME_POSITIONS:
        name_pos.append(value, text)
    if not name_pos.set_active_id(conf["name-position"]):
        name_pos.set_active_id(PAGER_DEFAULTS["name-position"])
    name_pos.connect("changed", lambda w: panel_set(f"{base}/name-position",
                                                    w.get_active_id()))
    grid_row(_("Text position"), name_pos)
    name_pos_label = grid.get_child_at(0, row - 1)
    name_pos_label.set_tooltip_text(
        _("Inline: over the miniature, or to the left of the icons. Automatic: above "
          "if it fits in the panel height, inline on a thin panel; on a vertical "
          "panel, above."))

    mini_bg = Gtk.Switch(active=conf["miniature-wallpaper"])
    mini_bg.connect("notify::active",
                    lambda w, _p: panel_set(f"{base}/miniature-wallpaper", w.get_active()))
    grid_row(_("Show the wallpaper in the miniatures"), mini_bg)
    mini_bg_label = grid.get_child_at(0, row - 1)

    icons_row = Gtk.Switch(active=conf["icons-single-row"])
    icons_row.connect("notify::active",
                      lambda w, _p: panel_set(f"{base}/icons-single-row", w.get_active()))
    grid_row(_("All icons in a single row"), icons_row)
    icons_row_label = grid.get_child_at(0, row - 1)

    hide_pinned = Gtk.Switch(active=conf["icons-hide-pinned"])
    hide_pinned.connect("notify::active",
                        lambda w, _p: panel_set(f"{base}/icons-hide-pinned", w.get_active()))
    grid_row(_("Hide icons of always visible windows"), hide_pinned)
    hide_pinned_label = grid.get_child_at(0, row - 1)

    hide_minimized = Gtk.Switch(active=conf["icons-hide-minimized"])
    hide_minimized.connect("notify::active", lambda w, _p: panel_set(
        f"{base}/icons-hide-minimized", w.get_active()))
    grid_row(_("Hide icons of minimized windows"), hide_minimized)
    hide_minimized_label = grid.get_child_at(0, row - 1)
    hide_minimized_label.set_tooltip_text(_("If not hidden, they are dimmed."))

    # Lugar reservado: cada workspace mide al menos lo de tantos íconos, así
    # el plugin no se agranda ni se achica (ni mueve lo demás del panel) con
    # cada aplicación que se abre o se cierra.
    reserve_label = label(_("Reserve space for icons"))
    reserve = Gtk.Switch(active=conf["icons-reserve"] > 0, halign=Gtk.Align.END, hexpand=True)
    grid.attach(reserve_label, 0, row, 1, 1)
    grid.attach(reserve, 1, row, 1, 1)
    row += 1
    reserve_label.set_tooltip_text(
        _("Each workspace keeps room for that many icons even with fewer applications, "
          "so the switcher does not change size, nor move the rest of the panel, every "
          "time an application opens or closes. It only grows when a workspace has "
          "more."))
    reserve_n_label = indented(label(_("Icons per workspace")))
    reserve_n = Gtk.SpinButton.new_with_range(1, MAX_ICONS_RESERVE, 1)
    reserve_n.set_value(conf["icons-reserve"] or ICONS_RESERVE)
    reserve_n.set_halign(Gtk.Align.END)
    grid.attach(reserve_n_label, 0, row, 1, 1)
    grid.attach(reserve_n, 1, row, 1, 1)
    row += 1

    def reserve_changed(*_args):
        panel_set(f"{base}/icons-reserve",
                  int(reserve_n.get_value()) if reserve.get_active() else 0)
        reserve_n.set_sensitive(reserve.get_active() and show_pager.get_active())
    reserve.connect("notify::active", reserve_changed)
    reserve_n.connect("value-changed", reserve_changed)

    window_menu = Gtk.Switch(active=conf["icons-window-menu"])
    window_menu.connect("notify::active",
                        lambda w, _p: panel_set(f"{base}/icons-window-menu", w.get_active()))
    grid_row(_("Right-click on an icon: window options"), window_menu)
    window_menu_label = grid.get_child_at(0, row - 1)

    icons_drag = Gtk.Switch(active=conf["icons-drag"])
    icons_drag.connect("notify::active",
                       lambda w, _p: panel_set(f"{base}/icons-drag", w.get_active()))
    grid_row(_("Dragging an icon to another workspace moves its window"), icons_drag)
    icons_drag_label = grid.get_child_at(0, row - 1)
    icons_drag_label.set_tooltip_text(
        _("Without this option an icon cannot be dragged, so a window is not "
          "moved by accident when clicking."))
    window_menu_label.set_tooltip_text(
        _("Minimize, maximize, move to another workspace, close… Outside the "
          "icons, right-click still opens the panel menu."))

    fixed_label = label(_("Fixed button width"))
    fixed = Gtk.Switch(active=conf["button-width"] > 0, halign=Gtk.Align.END, hexpand=True)
    grid.attach(fixed_label, 0, row, 1, 1)
    grid.attach(fixed, 1, row, 1, 1)
    row += 1
    width_label = indented(label(_("Width (pixels)")))
    width = Gtk.SpinButton.new_with_range(20, 1000, 1)
    width.set_value(conf["button-width"] or BUTTON_WIDTH)
    width.set_halign(Gtk.Align.END)
    grid.attach(width_label, 0, row, 1, 1)
    grid.attach(width, 1, row, 1, 1)
    row += 1

    angle_label = label(_("Button text"))
    angle = Gtk.ComboBoxText(halign=Gtk.Align.END, hexpand=True)
    for value, text in LABEL_ANGLES:
        angle.append(str(value), text)
    if not angle.set_active_id(str(conf["label-angle"])):
        angle.set_active_id(str(PAGER_DEFAULTS["label-angle"]))
    angle.connect("changed", lambda w: panel_set(f"{base}/label-angle",
                                                 int(w.get_active_id())))
    grid.attach(angle_label, 0, row, 1, 1)
    grid.attach(angle, 1, row, 1, 1)
    row += 1
    vertical = panel_mode == 1

    # Separación: propia de los botones y de la vista de íconos (las
    # miniaturas y el botón único no llevan). Sin elegirla, se muestra la
    # por defecto de la vista.
    padding_label = label(_("Spacing between workspaces (pixels)"))
    padding = Gtk.SpinButton.new_with_range(0, 50, 1)
    padding.set_halign(Gtk.Align.END)
    grid.attach(padding_label, 0, row, 1, 1)
    grid.attach(padding, 1, row, 1, 1)
    row += 1
    padding_syncing = False

    def padding_key():
        return "icons-padding" if look.get_active_id() == "icons" else "button-padding"

    def padding_value():
        value = conf[padding_key()]
        if value >= 0:
            return value
        return ICONS_PADDING if padding_key() == "icons-padding" else 0

    def padding_changed(w):
        if not padding_syncing:
            conf[padding_key()] = int(w.get_value())
            panel_set(f"{base}/{padding_key()}", conf[padding_key()])
    padding.set_value(padding_value())
    padding.connect("value-changed", padding_changed)

    separators = Gtk.Switch(active=conf["separators"])
    separators.connect("notify::active",
                       lambda w, _p: panel_set(f"{base}/separators", w.get_active()))
    grid_row(_("Separators between workspaces"), separators)
    grid.get_child_at(0, row - 1).set_tooltip_text(
        _("A thin, faint line in the panel text color between the workspaces and "
          "at the edges of the plugin (on a horizontal panel, the left and right "
          "ones; on a vertical one, the top and bottom ones)."))

    def width_changed(*_args):
        value = int(width.get_value()) if fixed.get_active() else 0
        panel_set(f"{base}/button-width", value)
        width.set_sensitive(fixed.get_active())
    fixed.connect("notify::active", width_changed)
    width.connect("value-changed", width_changed)

    def bool_row(text, key):
        sw = Gtk.Switch(active=conf[key])
        sw.connect("notify::active", lambda w, _p: panel_set(f"{base}/{key}", w.get_active()))
        return grid_row(text, sw)

    scrolling = bool_row(_("Switch workspaces with the mouse wheel"), "workspace-scrolling")
    wrap = bool_row(_("After the last one, go back to the first"), "wrap-workspaces")
    attention = bool_row(_("Mark workspaces with windows that need attention"), "attention")
    attention_label = grid.get_child_at(0, row - 1)
    attention_label.set_tooltip_text(
        _("A dot on the workspace (in the icon view, on the application's icon) when "
          "one of its windows asks for attention, for example a new message. Only on "
          "workspaces you are not viewing."))

    # Sin selector, el ícono de estado se muestra siempre: el interruptor se ve encendido
    # y bloqueado, sin tocar show-status, que vuelve a regir con el selector.
    show_status = Gtk.Switch(active=conf["show-status"])
    syncing = False

    def status_changed(w, _p):
        if not syncing:
            conf["show-status"] = w.get_active()
            panel_set(f"{base}/show-status", w.get_active())
    show_status.connect("notify::active", status_changed)
    grid_row(_("Show the icon next to the switcher"), show_status)
    status_label = grid.get_child_at(0, row - 1)

    def sync(*_args):
        nonlocal syncing, padding_syncing
        padding_syncing = True
        padding.set_value(padding_value())
        padding_syncing = False
        single = look.get_active_id() == "single"
        # el botón único también es un botón con texto
        buttons = look.get_active_id() == "buttons" or single
        pager = show_pager.get_active()
        miniatures = look.get_active_id() == "miniatures"
        icons = look.get_active_id() == "icons"
        # en una fila (solo en un panel horizontal) no hay filas de workspaces
        one_row = icons and not vertical and icons_row.get_active()
        for w in (fixed_label, fixed, width_label, width):
            w.set_visible(buttons)
        for w in (padding_label, padding):
            w.set_visible(icons or look.get_active_id() == "buttons")
        for w in (mini_names_label, mini_names):
            w.set_visible(miniatures or icons)
        for w in (mini_bg_label, mini_bg):
            w.set_visible(miniatures)
        names_warning.set_visible(bool(odd) and (miniatures or icons)
                                  and mini_names.get_active())
        for w in (icons_row_label, icons_row):
            w.set_visible(icons and not vertical)
        for w in (hide_pinned_label, hide_pinned, hide_minimized_label, hide_minimized,
                  reserve_label, reserve, reserve_n_label, reserve_n,
                  window_menu_label, window_menu, icons_drag_label, icons_drag):
            w.set_visible(icons)
        # sin el nombre, el número se muestra solo
        for w in (numbering_label, numbering):
            w.set_visible(buttons or miniatures or icons)
        for w in (name_pos_label, name_pos):
            w.set_visible((miniatures or icons)
                          and (mini_names.get_active() or numbering.get_active()))
        for w in (angle_label, angle):
            w.set_visible(buttons and vertical)
        for w in (click_label, click):
            w.set_visible(single)
        for w in (rows_label, rows):
            w.set_visible(not single and not one_row)
        fit = rows_fit()
        if panel_mode == 1:
            note = ngettext("On this panel ({size} pixels) {n} column fits with this "
                            "appearance: that one is used.",
                            "On this panel ({size} pixels) {n} columns fit with this "
                            "appearance: those are used.", fit)
        else:
            note = ngettext("On this panel ({size} pixels) {n} row fits with this "
                            "appearance: that one is used.",
                            "On this panel ({size} pixels) {n} rows fit with this "
                            "appearance: those are used.", fit)
        rows_note.set_text(note.format(size=panel_size, n=fit))
        rows_note.set_visible(not single and not one_row and rows.get_value() > fit)
        for w in (look_label, look, click_label, click, rows_label, rows,
                  mini_names_label, mini_names, mini_bg_label, mini_bg,
                  icons_row_label, icons_row, hide_pinned_label, hide_pinned,
                  window_menu_label, window_menu, icons_drag_label, icons_drag,
                  hide_minimized_label, hide_minimized, reserve_label, reserve,
                  reserve_n_label,
                  numbering_label, padding_label, padding, name_pos_label, name_pos,
                  numbering, fixed_label, fixed, width_label, angle_label, angle,
                  attention_label, attention):
            w.set_sensitive(pager)
        width.set_sensitive(pager and fixed.get_active())
        reserve_n.set_sensitive(pager and reserve.get_active())
        wrap.set_sensitive(scrolling.get_active())
        syncing = True
        show_status.set_active(conf["show-status"] or not pager)
        syncing = False
        show_status.set_sensitive(pager)
        status_label.set_sensitive(pager)

    def look_changed(w):
        # miniature-view es del selector nativo: el botón único va aparte
        panel_set(f"{base}/single-button", w.get_active_id() == "single")
        panel_set(f"{base}/icon-view", w.get_active_id() == "icons")
        if w.get_active_id() in ("buttons", "miniatures"):
            panel_set(f"{base}/miniature-view", w.get_active_id() == "miniatures")
        sync()
    look.connect("changed", look_changed)
    scrolling.connect("notify::active", sync)
    show_pager.connect("notify::active", sync)
    fixed.connect("notify::active", sync)
    mini_names.connect("notify::active", sync)
    numbering.connect("notify::active", sync)
    icons_row.connect("notify::active", sync)
    rows.connect("value-changed", sync)
    box.pack_start(grid, False, False, 0)

    settings = Gtk.Button(label=_("Workspace settings…"), halign=Gtk.Align.START,
                          margin_top=6)
    settings.connect("clicked", lambda *_: subprocess.Popen(
        ["xfwm4-workspace-settings"], start_new_session=True))
    box.pack_start(settings, False, False, 0)
    box.connect("map", sync)
