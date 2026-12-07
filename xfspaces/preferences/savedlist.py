"""Propiedades → Workspaces → Workspaces guardados: los que se guardaron para
después (xfspaces save, el menú de xfspaces o el del panel). Se cambia el
nombre de uno, se restaura (xfspaces restore: en un workspace vacío o en el
actual) o se olvida."""
from gi.repository import Gio, GLib, Gtk, Pango

from ..i18n import _
from ..paths import SAVED_FILE, program
from ..settings import load_saved, save_saved
from .widgets import heading, label


def apps_line(item):
    """Fecha y aplicaciones de un guardado, en una línea."""
    apps = ", ".join(a.get("name", "?") for a in item["apps"])
    return f"{item.get('time', '?')} · {apps}" if item.get("time") else apps


def apps_tooltip(item):
    """Cada aplicación con el título que tenía su ventana."""
    lines = [_("Saved from «{workspace}»").format(workspace=item.get("workspace") or "?")]
    for app in item["apps"]:
        title = app.get("title")
        name = app.get("name", "?")
        lines.append(f"• {name}" + (f" — {title}" if title and title != name else ""))
    return "\n".join(lines)


class SavedList:
    """La lista y sus botones, dentro de box."""

    def __init__(self, box):
        self.rows = []                  # [(fila, nombre, resumen)]
        self.busy = False

        title = heading(_("Saved workspaces"))
        title.set_margin_top(12)
        box.pack_start(title, False, False, 0)
        self.listbox = Gtk.ListBox(selection_mode=Gtk.SelectionMode.BROWSE)
        self.listbox.set_tooltip_text(
            _("Workspaces saved for later, from the xfspaces menu, the panel or with "
              "xfspaces save: only their applications are noted. Click a name to change "
              "it."))
        empty = label(_("No saved workspaces. Save one from the xfspaces menu, the panel, "
                        "or with the button below the list of your workspaces."),
                      dim=True, wrap=True)
        empty.set_margin_start(8)
        empty.set_margin_end(8)
        empty.set_margin_top(8)
        empty.set_margin_bottom(8)
        empty.show()
        self.listbox.set_placeholder(empty)
        self.listbox.connect("row-selected", lambda *_a: self.update_buttons())
        sc = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, min_content_height=110,
                                shadow_type=Gtk.ShadowType.IN)
        sc.add(self.listbox)
        box.pack_start(sc, False, False, 0)
        # alta para 3 guardados completos: se mide una fila (depende del tema)
        self.listbox.connect("size-allocate", lambda _lb, _a: self.fit_height(sc))

        bar = Gtk.Box(spacing=4)
        self.restore_b = Gtk.Button(label=_("Restore"))
        self.restore_b.set_tooltip_text(
            _("Opens its applications on an empty workspace and goes there. Then it is "
              "no longer on this list, unless \"Keep it\" is on."))
        self.restore_b.connect("clicked", lambda _b: self.restore(here=False))
        bar.pack_start(self.restore_b, False, False, 0)
        self.here_b = Gtk.Button(label=_("Restore here"))
        self.here_b.set_tooltip_text(_("Opens its applications on the current workspace"))
        self.here_b.connect("clicked", lambda _b: self.restore(here=True))
        bar.pack_start(self.here_b, False, False, 0)
        self.forget_b = Gtk.Button.new_from_icon_name("user-trash-symbolic", Gtk.IconSize.BUTTON)
        self.forget_b.set_tooltip_text(_("Forget it (its applications stay closed)"))
        self.forget_b.connect("clicked", lambda _b: self.forget())
        bar.pack_start(self.forget_b, False, False, 0)
        self.spinner = Gtk.Spinner()
        bar.pack_start(self.spinner, False, False, 0)
        self.keep = Gtk.CheckButton(label=_("Keep it"))
        self.keep.set_tooltip_text(
            _("After restoring it, keep it on the list, to open the same applications "
              "again another time"))
        bar.pack_end(self.keep, False, False, 0)
        box.pack_start(bar, False, False, 0)
        self.message = label("", dim=True, wrap=True)
        self.message.set_no_show_all(True)
        box.pack_start(self.message, False, False, 0)

        # saved.json cambia también desde fuera (el menú, el panel, la terminal)
        self.monitor = Gio.File.new_for_path(SAVED_FILE).monitor_file(
            Gio.FileMonitorFlags.NONE, None)
        self.monitor.connect("changed", lambda *_a: self.refresh())
        self.refresh()

    # ------------------------------------------------------------ estado
    def selected(self):
        row = self.listbox.get_selected_row()
        return row.get_index() if row is not None else None

    def refresh(self):
        items = load_saved()
        keep = self.selected()
        while len(self.rows) > len(items):
            self.rows.pop()[0].destroy()
        while len(self.rows) < len(items):
            self.rows.append(self.new_row())
        for (row, entry, summary), item in zip(self.rows, items):
            if not entry.has_focus():
                entry.set_text(item["name"])
            summary.set_text(apps_line(item))
            row.set_tooltip_text(apps_tooltip(item))
        if self.rows and self.listbox.get_selected_row() is None:
            n = min(keep, len(self.rows) - 1) if keep is not None else 0
            self.listbox.select_row(self.rows[n][0])
        self.update_buttons()
        return GLib.SOURCE_REMOVE

    def new_row(self):
        row = Gtk.ListBoxRow()
        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, border_width=2)
        entry = Gtk.Entry(has_frame=False, hexpand=True)
        entry.connect("activate", lambda e: self.rename(row, e))
        entry.connect("focus-out-event", lambda e, _ev: self.rename(row, e) or False)
        entry.connect("focus-in-event", lambda _e, _ev: self.listbox.select_row(row) or False)
        vbox.pack_start(entry, False, False, 0)
        summary = label("", dim=True)
        summary.set_ellipsize(Pango.EllipsizeMode.END)
        summary.set_margin_start(2)
        vbox.pack_start(summary, False, False, 0)
        row.add(vbox)
        row.show_all()
        self.listbox.add(row)
        return (row, entry, summary)

    def fit_height(self, sc, visible=3):
        if not self.rows:
            return
        height = self.rows[0][0].get_allocated_height()
        if height > 1 and height * visible + 2 != sc.get_min_content_height():
            sc.set_min_content_height(height * visible + 2)

    def update_buttons(self):
        on = self.selected() is not None and not self.busy
        for b in (self.restore_b, self.here_b, self.forget_b):
            b.set_sensitive(on)

    def show_message(self, text):
        self.message.set_text(text)
        self.message.set_visible(bool(text))

    # ------------------------------------------------------------ cambios
    def rename(self, row, entry):
        n = row.get_index()
        items = load_saved()
        if not 0 <= n < len(items):
            return
        name = entry.get_text().strip()
        if not name:
            entry.set_text(items[n]["name"])
            return
        if name == items[n]["name"]:
            return
        if any(i != n and item["name"].lower() == name.lower()
               for i, item in enumerate(items)):
            self.show_message(_("There is already a saved workspace named «{name}».").format(
                name=name))
            entry.set_text(items[n]["name"])
            return
        self.show_message("")
        items[n]["name"] = name
        save_saved(items)

    def forget(self):
        n = self.selected()
        items = load_saved()
        if n is None or n >= len(items):
            return
        ask = Gtk.MessageDialog(
            transient_for=self.listbox.get_toplevel(), modal=True,
            message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.NONE,
            text=_("Forget «{name}»?").format(name=items[n]["name"]))
        ask.format_secondary_text(_("Its applications will no longer be on this list, to "
                                    "open them again."))
        ask.add_button(_("_Cancel"), Gtk.ResponseType.CANCEL)
        ask.add_button(_("_Forget"), Gtk.ResponseType.OK)
        ask.set_default_response(Gtk.ResponseType.CANCEL)
        answer = ask.run()
        ask.destroy()
        items = load_saved()            # pudo cambiar mientras se preguntaba
        if answer == Gtk.ResponseType.OK and n < len(items):
            items.pop(n)
            save_saved(items)
            self.refresh()

    def restore(self, here):
        """xfspaces restore N, sin trabar el diálogo."""
        n = self.selected()
        if n is None or self.busy:
            return
        args = [program(), "restore", str(n + 1)]
        args += ["--here"] if here else []
        args += ["--keep"] if self.keep.get_active() else []
        try:
            proc = Gio.Subprocess.new(args, Gio.SubprocessFlags.STDOUT_SILENCE
                                      | Gio.SubprocessFlags.STDERR_PIPE)
        except GLib.Error as e:
            self.show_message(e.message)
            return
        self.busy = True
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
            self.show_message((err or "").strip())
            self.refresh()
        proc.communicate_utf8_async(None, None, done)


def build_saved(box):
    return SavedList(box)
