"""Propiedades → Workspaces → Tus workspaces: la lista de workspaces, como la
de XFCE (Configuración → Espacios de trabajo), pero en cualquier lugar: se
cambia el nombre, se agrega, se quita o se cambia de orden uno, y cada
workspace se lleva lo suyo (lo hacen xfspaces insert, remove y reorder). Con
los workspaces automáticos, los fijos van arriba y los automáticos debajo."""
import shutil

from gi.repository import Gdk, Gio, GLib, Gtk, Pango

from ..i18n import _, ngettext
from ..icons import DesktopIcons, visible_entries
from ..paths import AUTO_FILE, FEATURES_FILE, program
from ..settings import (load_actions, load_assign, load_auto, load_features, load_icons,
                        load_wallpaper, save_auto)
from ..x11 import wnck_screen
from ..xfconf import set_workspace_name
from .widgets import heading, label

ROW_TARGET = "XFSPACES_WORKSPACE_ROW"


def icon_count(icons, n):
    """Cuántos íconos propios tiene el workspace n en el escritorio."""
    count = len(visible_entries(icons.ws_dir(n)))
    count += sum(1 for v in icons.state["held"].values() if v == n)
    if icons.state["owner"] == n:
        others = set(load_icons()["shared"]) | set(icons.state["held"])
        count += sum(1 for name in visible_entries(icons.desktop) if name not in others)
    return count


def summaries(screen, count, fixed):
    """Lo que tiene cada workspace, en una línea: ventanas, aplicaciones,
    fondo fijo, íconos del escritorio y acciones."""
    from gi.repository import Wnck
    f = load_features()
    windows = [0] * count
    for w in screen.get_windows():
        ws = w.get_workspace()
        if ws is not None and not w.is_pinned() and w.get_window_type() not in (
                Wnck.WindowType.DESKTOP, Wnck.WindowType.DOCK) and ws.get_number() < count:
            windows[ws.get_number()] += 1
    apps = [[] for _n in range(count)]
    for rule in load_assign().values():
        ws = rule.get("workspace")
        if isinstance(ws, int) and not isinstance(ws, bool) and 0 <= ws < count \
                and rule["name"] not in apps[ws]:
            apps[ws].append(rule["name"])
    wp = load_wallpaper()
    actions = load_actions()
    icons = DesktopIcons() if f["icons"] else None
    result = []
    for n in range(count):
        parts = []
        if windows[n]:
            parts.append(ngettext("{n} window", "{n} windows", windows[n]).format(n=windows[n]))
        if apps[n]:
            shown = ", ".join(apps[n][:3]) + (", …" if len(apps[n]) > 3 else "")
            parts.append(_("opens {apps}").format(apps=shown))
        if f["wallpaper"] and wp["mode"] == "per-workspace" and n in wp["fixed"]:
            parts.append(_("fixed wallpaper"))
        if icons is not None:
            k = icon_count(icons, n)
            if k:
                parts.append(ngettext("{n} desktop icon", "{n} desktop icons", k).format(n=k))
        if f["actions"] and n in actions and (fixed is None or n < fixed):
            parts.append(_("actions"))
        result.append(" · ".join(parts) or _("Empty"))
    return result


class WorkspaceList:
    """La lista y sus botones, dentro de box."""

    def __init__(self, box):
        self.screen = wnck_screen()
        self.rows = []                  # [(fila, número, nombre, resumen)]
        self.busy = False
        self.pending = 0
        self.watched = []               # (objeto, id) de las señales de cada workspace y ventana
        self.fixed_count = None
        self.has_windows = []           # por workspace: ¿tiene ventanas que guardar?

        box.pack_start(heading(_("Your workspaces")), False, False, 0)
        self.listbox = Gtk.ListBox(selection_mode=Gtk.SelectionMode.BROWSE)
        self.listbox.set_tooltip_text(
            _("Click a name to change it. Adding, removing or moving a "
              "workspace carries its windows, wallpaper, desktop icons, "
              "applications and actions with it; you can also drag it by "
              "its handle."))
        self.listbox.set_header_func(self.header)
        self.listbox.connect("row-selected", lambda *_a: self.update_buttons())
        self.listbox.drag_dest_set(Gtk.DestDefaults.ALL,
                                   [Gtk.TargetEntry.new(ROW_TARGET, Gtk.TargetFlags.SAME_APP, 0)],
                                   Gdk.DragAction.MOVE)
        self.listbox.connect("drag-motion", self.drag_motion)
        self.listbox.connect("drag-leave", lambda lb, _c, _t: lb.drag_unhighlight_row())
        self.listbox.connect("drag-data-received", self.drag_received)
        sc = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, min_content_height=230,
                                shadow_type=Gtk.ShadowType.IN)
        sc.add(self.listbox)
        box.pack_start(sc, False, False, 0)
        # Alta para que se vean 4 workspaces completos (con la línea de los
        # automáticos, si cae entre ellos): se mide, porque depende del tema y
        # de la letra. 230 hasta que la lista tenga tamaño.
        self.listbox.connect("size-allocate", lambda lb, _a: self.fit_height(sc))

        bar = Gtk.Box(spacing=4)

        def button(icon, tip, handler):
            b = Gtk.Button.new_from_icon_name(icon, Gtk.IconSize.BUTTON)
            b.set_tooltip_text(tip)
            b.connect("clicked", handler)
            bar.pack_start(b, False, False, 0)
            return b
        self.add_b = button("list-add-symbolic", _("Add a workspace after this one"),
                            lambda _b: self.run("insert", self.selected()))
        self.remove_b = button("list-remove-symbolic", _("Remove this workspace…"),
                               lambda _b: self.remove())
        self.up_b = button("go-up-symbolic", _("Move up"), lambda _b: self.move(-1))
        self.down_b = button("go-down-symbolic", _("Move down"), lambda _b: self.move(1))
        self.save_b = button("document-save-symbolic",
                             _("Save this workspace and close its windows…"),
                             lambda _b: self.save())
        self.fixed_b = Gtk.Button()
        self.fixed_b.connect("clicked", lambda _b: self.toggle_fixed())
        bar.pack_start(self.fixed_b, False, False, 6)
        self.spinner = Gtk.Spinner()
        bar.pack_start(self.spinner, False, False, 0)
        if shutil.which("xfwm4-workspace-settings"):
            xfce = Gtk.Button(label=_("XFCE options…"))
            xfce.set_tooltip_text(_("The XFCE workspace settings, for the margins"))
            xfce.connect("clicked", lambda _b: GLib.spawn_async(
                ["xfwm4-workspace-settings"], flags=GLib.SpawnFlags.SEARCH_PATH))
            bar.pack_end(xfce, False, False, 0)
        box.pack_start(bar, False, False, 0)
        self.message = label("", dim=True, wrap=True)
        self.message.set_no_show_all(True)
        box.pack_start(self.message, False, False, 0)

        if self.screen is not None:
            self.screen.connect("workspace-created", self.changed)
            self.screen.connect("workspace-destroyed", self.changed)
            self.screen.connect("window-opened", self.changed)
            self.screen.connect("window-closed", self.changed)
        # la cantidad de fijos y si los automáticos están activos
        self.monitors = []
        for path in (AUTO_FILE, FEATURES_FILE):
            m = Gio.File.new_for_path(path).monitor_file(Gio.FileMonitorFlags.NONE, None)
            m.connect("changed", self.changed)
            self.monitors.append(m)
        self.listbox.connect("destroy", lambda *_a: self.unwatch())
        self.refresh()

    # ------------------------------------------------------------ estado
    def fixed(self):
        """Cuántos son fijos, o None sin los workspaces automáticos."""
        if not load_features()["auto"]:
            return None
        return load_auto()["fixed"] or max(1, len(self.rows))

    def selected(self):
        row = self.listbox.get_selected_row()
        return row.get_index() if row is not None else None

    def unwatch(self):
        for obj, sid in self.watched:
            obj.disconnect(sid)
        self.watched = []

    def changed(self, *_args):
        """Algo cambió: se actualiza al rato, una vez (llegan en ráfagas)."""
        if self.pending:
            GLib.source_remove(self.pending)
        self.pending = GLib.timeout_add(200, self.refresh)

    def refresh(self):
        from gi.repository import Wnck
        self.pending = 0
        if self.screen is None:
            return GLib.SOURCE_REMOVE
        if self.busy:
            return GLib.SOURCE_REMOVE   # al terminar se vuelve a leer
        self.screen.force_update()
        workspaces = self.screen.get_workspaces()
        count = len(workspaces)
        self.unwatch()
        for ws in workspaces:
            self.watched.append((ws, ws.connect("name-changed", self.changed)))
        for w in self.screen.get_windows():
            self.watched.append((w, w.connect("workspace-changed", self.changed)))
        while len(self.rows) > count:
            self.rows.pop()[0].destroy()
        while len(self.rows) < count:
            self.rows.append(self.new_row())
        fixed = self.fixed()
        self.fixed_count = min(fixed, count) if fixed is not None else None
        lines = summaries(self.screen, count, fixed)
        self.has_windows = [any(w.get_workspace() == ws and not w.is_pinned()
                                and w.get_window_type() == Wnck.WindowType.NORMAL
                                for w in self.screen.get_windows()) for ws in workspaces]
        for n, ws in enumerate(workspaces):
            row, number, entry, summary = self.rows[n]
            number.set_text(str(n + 1))
            if not entry.has_focus():
                entry.set_text(ws.get_name())
            summary.set_text(lines[n])
            auto = fixed is not None and n >= fixed
            entry.set_editable(not auto)      # sin el cuadro de un campo desactivado
            entry.set_can_focus(not auto)
            row.handle.set_sensitive(not auto)
            for w in (number, entry):
                ctx = w.get_style_context()
                (ctx.add_class if auto else ctx.remove_class)("dim-label")
        self.listbox.invalidate_headers()
        if self.listbox.get_selected_row() is None and self.rows:
            active = self.screen.get_active_workspace()
            n = active.get_number() if active is not None else 0
            self.listbox.select_row(self.rows[min(n, count - 1)][0])
        self.update_buttons()
        return GLib.SOURCE_REMOVE

    def new_row(self):
        row = Gtk.ListBoxRow()
        hbox = Gtk.Box(spacing=8, border_width=2)
        handle = Gtk.EventBox()
        handle.add(Gtk.Image.new_from_icon_name("list-drag-handle-symbolic", Gtk.IconSize.MENU))
        handle.set_tooltip_text(_("Drag to change the order"))
        handle.drag_source_set(Gdk.ModifierType.BUTTON1_MASK,
                               [Gtk.TargetEntry.new(ROW_TARGET, Gtk.TargetFlags.SAME_APP, 0)],
                               Gdk.DragAction.MOVE)
        handle.connect("drag-begin", self.drag_begin, row)
        handle.connect("drag-data-get", lambda _w, _c, data, _i, _t: data.set(
            data.get_target(), 8, str(row.get_index()).encode()))
        hbox.pack_start(handle, False, False, 0)
        number = Gtk.Label(width_chars=2, xalign=1)
        hbox.pack_start(number, False, False, 0)
        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        entry = Gtk.Entry(has_frame=False, hexpand=True)
        entry.connect("activate", lambda e: self.rename(row, e))
        entry.connect("focus-out-event", self.focus_out, row)
        entry.connect("focus-in-event", self.focus_in, row)
        vbox.pack_start(entry, False, False, 0)
        summary = label("", dim=True)
        summary.set_ellipsize(Pango.EllipsizeMode.END)
        summary.set_margin_start(2)
        vbox.pack_start(summary, False, False, 0)
        hbox.pack_start(vbox, True, True, 0)
        row.add(hbox)
        row.handle = handle
        row.show_all()
        self.listbox.add(row)
        return (row, number, entry, summary)

    def focus_in(self, _entry, _event, row):
        self.listbox.select_row(row)
        return False

    def focus_out(self, entry, _event, row):
        self.rename(row, entry)
        return False

    def header(self, row, before):
        """La línea entre los fijos y los automáticos."""
        n = row.get_index()
        fixed = self.fixed_count
        if fixed is not None and n == fixed and before is not None:
            if row.get_header() is None:
                h = label(_("Automatic: they come and go on their own"), dim=True)
                h.set_margin_start(8)
                h.set_margin_top(6)
                h.set_tooltip_text(
                    _("The fixed ones (like HOME and WORK) are at the top of the list "
                      "and are never added or removed; the automatic ones come after "
                      "them. Select one and use \"Make fixed\" or \"Make "
                      "automatic\" to change where the line goes. Only empty "
                      "workspaces at the end are removed: one left empty in between "
                      "stays until the ones after it are empty too."))
                box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
                box.pack_start(Gtk.Separator(), False, False, 0)
                box.pack_start(h, False, False, 0)
                box.show_all()
                row.set_header(box)
        else:
            row.set_header(None)

    def fit_height(self, sc, visible=4):
        rows = self.listbox.get_children()[:visible]
        if not rows:
            return
        last = rows[-1].get_allocation()
        height = last.y + last.height + 2                   # +2: el borde
        if last.height > 1 and height != sc.get_min_content_height():
            sc.set_min_content_height(height)

    def update_buttons(self):
        n = self.selected()
        count = len(self.rows)
        fixed = self.fixed_count
        last = (fixed if fixed is not None else count) - 1      # el último que se mueve
        own = n is not None and n <= last and not self.busy
        self.add_b.set_sensitive(own)
        self.remove_b.set_sensitive(own and count > 1)
        self.up_b.set_sensitive(own and n > 0)
        self.down_b.set_sensitive(own and n < last)
        self.save_b.set_sensitive(n is not None and not self.busy and n < len(self.has_windows)
                                  and self.has_windows[n])
        self.fixed_b.set_visible(fixed is not None)
        if fixed is None or n is None:
            return
        if n >= fixed:
            self.fixed_b.set_label(_("Make fixed"))
            self.fixed_b.set_tooltip_text(
                _("It stays even when empty, like the ones above")
                if n == fixed else
                _("It stays even when empty, along with the automatic ones before it"))
            self.fixed_b.set_sensitive(not self.busy)
        else:
            self.fixed_b.set_label(_("Make automatic"))
            self.fixed_b.set_tooltip_text(
                _("Only the last fixed one can become automatic; if it is empty, it is "
                  "removed when you leave it"))
            self.fixed_b.set_sensitive(not self.busy and n == fixed - 1 and fixed > 1)

    # ------------------------------------------------------------ cambios
    def rename(self, row, entry):
        n = row.get_index()
        ws = self.screen.get_workspace(n) if self.screen is not None and n >= 0 else None
        if ws is None:
            return
        name = entry.get_text().strip()
        if not name:
            entry.set_text(ws.get_name())
        elif name != ws.get_name():
            set_workspace_name(n, name)

    def toggle_fixed(self):
        n, fixed = self.selected(), self.fixed_count
        if n is None or fixed is None:
            return
        save_auto({"fixed": n + 1 if n >= fixed else max(1, fixed - 1)})
        self.refresh()

    def move(self, step):
        n = self.selected()
        if n is not None:
            self.run("reorder", n, n + step)

    def remove(self):
        n = self.selected()
        if n is None or len(self.rows) < 2:
            return
        name = self.rows[n][2].get_text()
        neighbor = self.rows[n - 1 if n > 0 else n + 1][2].get_text()
        ask = Gtk.MessageDialog(
            transient_for=self.listbox.get_toplevel(), modal=True,
            message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.NONE,
            text=_("Remove «{name}»?").format(name=name))
        ask.format_secondary_text(_(
            "Its windows and desktop icons go to «{neighbor}». The workspaces after it move "
            "up one place, with their names, wallpapers, icons, applications and actions; "
            "its own name, wallpaper and actions are removed. Shortcuts like \"go to "
            "workspace 3\" then go to the one that is third. You can undo it right after.").format(
                neighbor=neighbor))
        ask.add_button(_("_Cancel"), Gtk.ResponseType.CANCEL)
        ask.add_button(_("_Remove"), Gtk.ResponseType.OK)
        ask.set_default_response(Gtk.ResponseType.CANCEL)
        answer = ask.run()
        ask.destroy()
        if answer == Gtk.ResponseType.OK:
            self.run("remove", n)

    def save(self):
        n = self.selected()
        if n is None:
            return
        ask = Gtk.MessageDialog(
            transient_for=self.listbox.get_toplevel(), modal=True,
            message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.NONE,
            text=_("Save «{name}» and close its windows?").format(
                name=self.rows[n][2].get_text()))
        ask.format_secondary_text(_(
            "Its applications are noted so you can open them again later, from the list of "
            "saved workspaces below, the xfspaces menu or with xfspaces restore. Only the "
            "applications are reopened: not their documents or tabs, unless the application "
            "restores them itself."))
        ask.add_button(_("_Cancel"), Gtk.ResponseType.CANCEL)
        ask.add_button(_("_Save and close"), Gtk.ResponseType.OK)
        ask.set_default_response(Gtk.ResponseType.OK)
        answer = ask.run()
        ask.destroy()
        if answer == Gtk.ResponseType.OK:
            self.run("save", n)

    def run(self, command, n, to=None):
        """xfspaces insert / remove / reorder / save, sin trabar el diálogo; después
        se selecciona el workspace que corresponde."""
        if n is None or self.busy:
            return
        args = [program(), command, str(n + 1)] + ([str(to + 1)] if to is not None else [])
        try:
            proc = Gio.Subprocess.new(args, Gio.SubprocessFlags.STDOUT_SILENCE
                                      | Gio.SubprocessFlags.STDERR_PIPE)
        except GLib.Error as e:
            self.show_message(e.message)
            return
        select = {"insert": n + 1, "remove": max(0, n - 1), "reorder": to, "save": n}[command]
        self.busy = True
        self.listbox.set_sensitive(False)
        self.update_buttons()
        self.spinner.start()
        self.show_message("")

        def done(p, result):
            try:
                _ok, _out, err = p.communicate_utf8_finish(result)
            except GLib.Error as e:
                err = e.message
            self.busy = False
            self.spinner.stop()
            self.listbox.set_sensitive(True)
            self.show_message((err or "").strip() if not p.get_successful() else "")
            self.refresh()
            if 0 <= select < len(self.rows):
                self.listbox.select_row(self.rows[select][0])
        proc.communicate_utf8_async(None, None, done)

    def show_message(self, text):
        self.message.set_text(text)
        self.message.set_visible(bool(text))

    # ------------------------------------------------------------ arrastrar
    def drag_begin(self, _handle, context, row):
        """Se arrastra la imagen de la fila."""
        import cairo
        self.listbox.select_row(row)
        alloc = row.get_allocation()
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, alloc.width, alloc.height)
        row.draw(cairo.Context(surface))
        Gtk.drag_set_icon_surface(context, surface)

    def target_row(self, y):
        """La fila donde se suelta (solo entre las que se mueven)."""
        row = self.listbox.get_row_at_y(y)
        last = (self.fixed_count if self.fixed_count is not None else len(self.rows)) - 1
        if row is None:
            return self.rows[last][0] if self.rows else None
        return row if row.get_index() <= last else self.rows[last][0]

    def drag_motion(self, lb, context, _x, y, time):
        row = self.target_row(y)
        if row is None:
            return False
        lb.drag_highlight_row(row)
        Gdk.drag_status(context, Gdk.DragAction.MOVE, time)
        return True

    def drag_received(self, lb, _context, _x, y, data, _info, _time):
        lb.drag_unhighlight_row()
        try:
            frm = int(data.get_data().decode())
        except (ValueError, UnicodeDecodeError):
            return
        row = self.target_row(y)
        if row is not None and row.get_index() != frm:
            self.run("reorder", frm, row.get_index())


def build_list(box):
    """La lista, si hay una pantalla X11 (libwnck)."""
    return WorkspaceList(box) if wnck_screen() is not None else None
