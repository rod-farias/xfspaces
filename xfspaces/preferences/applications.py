"""Propiedades → Aplicaciones: el workspace de cada aplicación y abrir donde
se lanzó."""
from gi.repository import Gtk

from ..commands.features import assign_set
from ..i18n import _
from ..settings import (STICKY, assign_key, load_assign, load_features, rule_class, rule_label,
                        save_assign, set_feature, ws_label)
from ..xfconf import get_property, set_string, watch_property
from .widgets import heading, indented, label, page, scrolled, switch_row

# xfwm4: qué hace cuando una ventana pide el foco estando en otro workspace
ACTIVATE = ("xfwm4", "/general/activate_action")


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

    def assign_changed(on):
        set_feature("assign", on)
        first_row.set_sensitive(on)
        update_bring()

    switch_row(box, _("Open applications on specific workspaces"), f["assign"],
               assign_changed,
               _("Each application in the list opens on its workspace, even if "
                 "you launch it from another one or it starts on its own at "
                 "login, or always visible, on all workspaces. The workspace can "
                 "also be chosen by right-clicking an icon in the switcher (icons "
                 "view). Checking «Always on Visible Workspace» in a window's "
                 "menu applies only to that window."), bold=True)

    # Solo la primera ventana: desmarcarlo lleva también las ventanas que abras
    # a propósito en otro workspace; se pide confirmar y queda una advertencia,
    # un ícono junto al interruptor con el texto en el tooltip. Va bajo la
    # característica, con sangría, y solo se puede cambiar con ella activada.
    first_row = indented(Gtk.Box(spacing=12))
    first_row.set_sensitive(f["assign"])
    first_row.pack_start(label(_("Only the first window of each application")),
                         True, True, 0)
    first_row.set_tooltip_text("\n\n".join((
        _("The application's next windows stay where you open them."),
        _("Always visible applications are so with all their windows."))))
    first_only = Gtk.Switch(active=f["assign-first-only"], valign=Gtk.Align.CENTER)
    first_row.pack_end(first_only, False, False, 0)
    first_warning = Gtk.Image.new_from_icon_name("dialog-warning-symbolic",
                                                 Gtk.IconSize.MENU)
    first_warning.set_tooltip_text(
        _("All windows of these applications go to their workspace, even those you "
          "open on another one on purpose: it may cause unwanted window behavior."))
    first_warning.set_no_show_all(True)
    first_warning.set_visible(not f["assign-first-only"])
    first_row.pack_end(first_warning, False, False, 0)
    box.pack_start(first_row, False, False, 0)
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
    first_only.connect("notify::active", first_only_changed)
    switch_row(box, _("Open unmanaged applications on the workspace where they were launched"),
               f["launch"],
               lambda on: (set_feature("launch", on), update_bring()), "\n\n".join((
                   _("If you launch an application and switch workspaces while it loads, "
                     "its window opens on the workspace where you launched it (not the "
                     "one you are viewing). The applications in the list below go to "
                     "their workspace."),
                   _("It does not work with Flatpak applications, nor with a new window "
                     "of an application that was already open if you request it from a "
                     "terminal."))))
    switch_row(box, _("Bring back windows that their application moves to another workspace"),
               f["launch-keep"],
               lambda on: set_feature("launch-keep", on), "\n\n".join((
                   _("Some applications move their window to another workspace right after "
                     "opening it: Firefox, for example, puts it back where it was the last "
                     "time. If that happens in the first seconds, the window goes back to "
                     "the workspace where it was launched (or to its application's), and "
                     "so do you if the window manager took you with it."),
                   _("Only once per window: later moves are left alone."))))

    # Con "traer la ventana al workspace actual" en xfwm4, una aplicación que
    # pide el foco (al hacer clic en su notificación, por ejemplo) sale de su
    # workspace: un aviso, con un botón para cambiar esa opción.
    bring = Gtk.Box(spacing=12, margin_top=6)
    bring.pack_start(Gtk.Image.new_from_icon_name("dialog-warning-symbolic",
                                                  Gtk.IconSize.MENU), False, False, 0)
    bring.pack_start(label(_("The window manager brings a window to the current workspace "
                             "when it asks for focus (for example, when you click one of its "
                             "notifications), so an application can leave its workspace."),
                           wrap=True), True, True, 0)
    bring_button = Gtk.Button(label=_("Switch to its workspace instead"),
                              valign=Gtk.Align.CENTER)
    bring_button.set_tooltip_text(
        _("Changes «When a window raises itself» in Window Manager Tweaks → Focus: you go "
          "to the window's workspace, and the window stays there."))
    bring_button.connect("clicked", lambda _b: set_string(*ACTIVATE, "switch"))
    bring.pack_end(bring_button, False, False, 0)
    for child in bring.get_children():
        child.show_all()
    bring.set_no_show_all(True)       # se ve solo cuando corresponde
    box.pack_start(bring, False, False, 0)

    def update_bring():
        on = load_features()
        # sin la propiedad, xfwm4 usa su valor por omisión, que es "bring"
        bring.set_visible((on["assign"] or on["launch"])
                          and get_property(*ACTIVATE) in ("bring", None))
    update_bring()
    unwatch = watch_property(*ACTIVATE, update_bring)
    box.connect("destroy", lambda _w: unwatch())

    # La lista, bajo una línea que la separa de las opciones.
    box.pack_start(Gtk.Separator(margin_top=12, margin_bottom=6), False, False, 0)
    box.pack_start(heading(_("Applications assigned to workspaces")), False, False, 0)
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
