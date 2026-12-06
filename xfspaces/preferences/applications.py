"""Propiedades → Aplicaciones: el workspace de cada aplicación y abrir donde
se lanzó."""
from gi.repository import Gtk

from ..commands.features import assign_set
from ..i18n import _
from ..settings import (STICKY, assign_key, load_assign, load_features, rule_class, rule_label,
                        save_assign, set_feature, ws_label)
from .widgets import heading, indented, label, page, scrolled, switch_row


def open_apps():
    """Las aplicaciones con ventanas abiertas: {clase: nombre}, como las ve el daemon."""
    try:
        from gi.repository import Wnck
    except (ImportError, ValueError):
        return {}
    screen = Wnck.Screen.get_default()
    screen.force_update()
    apps = {}
    for w in screen.get_windows():
        name = w.get_class_group_name() or w.get_class_instance_name()
        if w.get_window_type() == Wnck.WindowType.NORMAL and name \
                and not w.is_skip_tasklist():
            apps.setdefault(name.lower(), name)
    return apps


def build(nb, base, names):
    """La pestaña, en el cuaderno nb (base: el plugin del panel, o None)."""
    f = load_features()
    box = page(nb, _("Applications"))
    box.pack_start(heading(_("Application workspaces")), False, False, 0)
    box.pack_start(label(_("Each application in the list opens on its workspace, even if "
                           "you launch it from another one or it starts on its own at "
                           "login, or always visible, on all workspaces. The workspace can "
                           "also be chosen by right-clicking an icon in the switcher (icons "
                           "view). Checking «Always on Visible Workspace» in a window's "
                           "menu applies only to that window."), dim=True, wrap=True),
                   False, False, 0)
    switch_row(box, _("Enabled"), f["assign"], lambda on: set_feature("assign", on))

    # Solo la primera ventana: desmarcarlo lleva también las ventanas que abras
    # a propósito en otro workspace; se pide confirmar y queda una advertencia.
    first_row = Gtk.Box(spacing=12)
    first_row.pack_start(label(_("Only the first window of each application")),
                         True, True, 0)
    first_row.set_tooltip_text(_("Always visible applications are so with all their "
                                 "windows."))
    first_only = Gtk.Switch(active=f["assign-first-only"], valign=Gtk.Align.CENTER)
    first_row.pack_end(first_only, False, False, 0)
    box.pack_start(first_row, False, False, 0)
    # marcado, la descripción; desmarcado, la advertencia en su lugar
    first_desc = indented(label(
        _("The application's next windows stay where you open them."),
        dim=True, wrap=True))
    first_desc.set_no_show_all(True)
    first_desc.set_visible(f["assign-first-only"])
    box.pack_start(first_desc, False, False, 0)
    first_warning = Gtk.Box(spacing=6, margin_start=18)
    first_warning.pack_start(Gtk.Image.new_from_icon_name(
        "dialog-warning-symbolic", Gtk.IconSize.MENU), False, False, 0)
    first_warning.pack_start(label(
        _("All windows of these applications go to their workspace, even those you "
          "open on another one on purpose: it may cause unwanted window behavior."),
        dim=True, wrap=True), True, True, 0)
    first_warning.set_no_show_all(True)
    first_warning.get_children()[0].show()
    first_warning.get_children()[1].show()
    first_warning.set_visible(not f["assign-first-only"])
    box.pack_start(first_warning, False, False, 0)
    reverting = [False]

    def first_only_changed(w, _p):
        if reverting[0]:
            return
        if not w.get_active():
            ask = Gtk.MessageDialog(
                transient_for=w.get_toplevel(), modal=True,
                message_type=Gtk.MessageType.WARNING, buttons=Gtk.ButtonsType.NONE,
                text=_("Unchecking this option may cause unwanted window behavior"))
            ask.format_secondary_text(
                _("Each new window of the applications in the list will be moved to its "
                  "workspace, even those you open on another one on purpose (for "
                  "example, a second Firefox window)."))
            ask.add_button(_("_Cancel"), Gtk.ResponseType.CANCEL)
            ask.add_button(_("_Uncheck"), Gtk.ResponseType.OK)
            ask.set_default_response(Gtk.ResponseType.CANCEL)
            answer = ask.run()
            ask.destroy()
            if answer != Gtk.ResponseType.OK:
                reverting[0] = True
                w.set_active(True)
                reverting[0] = False
                return
        set_feature("assign-first-only", w.get_active())
        first_warning.set_visible(not w.get_active())
        first_desc.set_visible(w.get_active())
    first_only.connect("notify::active", first_only_changed)
    switch_row(box, _("Open where launched"), f["launch"],
               lambda on: set_feature("launch", on))
    box.pack_start(indented(label(
        _("If you launch an application and switch workspaces while it loads, its window "
          "opens on the workspace where you launched it (not the one you are viewing). "
          "The applications in the list below go to their workspace."),
        dim=True, wrap=True)), False, False, 0)
    box.pack_start(indented(label(
        _("It does not work with Flatpak applications, nor with a new window of an "
          "application that was already open if you request it from a terminal."),
        dim=True, wrap=True)), False, False, 0)

    box.pack_start(heading(_("Applications")), False, False, 6)
    listbox = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
    placeholder = label(_("None"), dim=True)
    placeholder.set_margin_start(6)
    placeholder.show()
    listbox.set_placeholder(placeholder)

    def workspace_combo(selected):
        """Los workspaces y "Siempre visible" (en todos)."""
        combo = Gtk.ComboBoxText(valign=Gtk.Align.CENTER)
        count = max(len(names), selected + 1 if isinstance(selected, int) else 0)
        for n in range(count):
            combo.append(str(n), ws_label(n, names))
        combo.append(STICKY, _("Always visible"))
        combo.set_active_id(str(selected))
        return combo

    def combo_target(combo):
        value = combo.get_active_id()
        return value if value == STICKY else int(value)

    rows = {}

    def add_row(key, rule):
        row = Gtk.ListBoxRow()
        line = Gtk.Box(spacing=12, border_width=4)
        line.pack_start(label(rule_label(rule)), True, True, 6)
        combo = workspace_combo(rule["workspace"])
        combo.connect("changed", lambda w: assign_set(rule_class(key, rule), rule["name"],
                                                      combo_target(w), rule.get("title")))
        button = Gtk.Button(label=_("Forget"))

        def forget(_b):
            rules = load_assign()
            rules.pop(key, None)
            save_assign(rules)
            listbox.remove(row)
            rows.pop(key, None)
            fill_apps()
        button.connect("clicked", forget)
        line.pack_end(button, False, False, 0)
        line.pack_end(combo, False, False, 0)
        row.add(line)
        row.show_all()
        listbox.add(row)
        rows[key] = row

    for key, rule in sorted(load_assign().items(), key=lambda kv: rule_label(kv[1]).lower()):
        add_row(key, rule)
    box.pack_start(scrolled(listbox, 160), True, True, 0)

    # agregar una de las aplicaciones abiertas: toda la aplicación, o sus
    # ventanas con cierto título
    adder = Gtk.Grid(row_spacing=6, column_spacing=6)
    apps_combo = Gtk.ComboBoxText(hexpand=True)
    ws_combo = workspace_combo(0)
    add_button = Gtk.Button(label=_("Add"))
    title_entry = Gtk.Entry(hexpand=True, placeholder_text=_("Any title"))
    title_entry.set_tooltip_text(
        _("Only the windows whose title contains this text (upper or lower case does not "
          "matter), for example a web application that the browser opens with its own "
          "title. Rules with a title come before the one of the whole application. The "
          "title is watched for a few seconds after the window opens, because it often "
          "changes while it loads."))
    adder.attach(label(_("Open application:")), 0, 0, 1, 1)
    adder.attach(apps_combo, 1, 0, 1, 1)
    adder.attach(ws_combo, 2, 0, 1, 1)
    adder.attach(add_button, 3, 0, 1, 1)
    adder.attach(indented(label(_("With the title:"))), 0, 1, 1, 1)
    adder.attach(title_entry, 1, 1, 1, 1)
    box.pack_start(adder, False, False, 0)
    running = open_apps()

    def fill_apps():
        apps_combo.remove_all()
        for key, name in sorted(running.items(), key=lambda kv: kv[1].lower()):
            apps_combo.append(key, name)
        apps_combo.set_active(0)
        add_button.set_sensitive(apps_combo.get_active_id() is not None)

    def add_app(_b):
        app = apps_combo.get_active_id()
        if app is None:
            return
        title = title_entry.get_text().strip() or None
        key = assign_key(app, title)
        assign_set(app, running[app], combo_target(ws_combo), title)
        if key in rows:                 # ya estaba: queda con el workspace nuevo
            listbox.remove(rows.pop(key))
        add_row(key, load_assign()[key])
        title_entry.set_text("")
    add_button.connect("clicked", add_app)
    fill_apps()
