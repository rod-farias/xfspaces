"""Exportar e importar la configuración desde Propiedades → xfspaces: lo mismo
que xfspaces export e import, eligiendo el archivo en una ventana."""
import os
import time

from gi.repository import GLib, Gtk

from ..backup import BackupError, action_commands, export_settings, import_settings, read_backup
from ..i18n import _
from ..menu import panel_plugin_base
from ..paths import program
from .widgets import label


def backup_row(box, base):
    """La fila con los dos botones (base: el plugin del panel, o None)."""
    row = Gtk.Box(spacing=6)
    row.set_tooltip_text(_("Saves all the settings of xfspaces, with the options of the "
                           "switcher, to one file, or brings them back from it. The same as "
                           "«xfspaces export» and «xfspaces import» in a terminal."))
    row.pack_start(label(_("Back up the settings")), True, True, 0)
    for text, action in ((_("Import…"), choose_import), (_("Export…"), choose_export)):
        button = Gtk.Button(label=text, valign=Gtk.Align.CENTER)
        button.connect("clicked", lambda b, run=action: run(b.get_toplevel(), base))
        row.pack_end(button, False, False, 0)
    box.pack_start(row, False, False, 0)


def choose_file(parent, title, action, accept, name=None):
    """El archivo elegido, o None."""
    dialog = Gtk.FileChooserDialog(title=title, transient_for=parent, modal=True, action=action)
    dialog.add_button(_("_Cancel"), Gtk.ResponseType.CANCEL)
    dialog.add_button(accept, Gtk.ResponseType.ACCEPT)
    dialog.set_default_response(Gtk.ResponseType.ACCEPT)
    dialog.set_current_folder(GLib.get_home_dir())
    if name:
        dialog.set_current_name(name)
        dialog.set_do_overwrite_confirmation(True)
    for text, pattern in ((_("Settings files (*.json)"), "*.json"), (_("All files"), "*")):
        found = Gtk.FileFilter()
        found.set_name(text)
        found.add_pattern(pattern)
        dialog.add_filter(found)
    path = dialog.get_filename() if dialog.run() == Gtk.ResponseType.ACCEPT else None
    dialog.destroy()
    return path


def message(parent, kind, text, detail, *buttons):
    """Un mensaje; buttons: (texto, respuesta), la primera la de por defecto."""
    dialog = Gtk.MessageDialog(transient_for=parent, modal=True, message_type=kind,
                               buttons=Gtk.ButtonsType.NONE, text=text)
    dialog.format_secondary_text(detail)
    for button, response in buttons:
        dialog.add_button(button, response)
    dialog.set_default_response(buttons[0][1])
    answer = dialog.run()
    dialog.destroy()
    return answer


def failed(parent, text, error):
    message(parent, Gtk.MessageType.ERROR, text, str(error),
            (_("_Close"), Gtk.ResponseType.CLOSE))


def choose_export(parent, base):
    path = choose_file(parent, _("Export the settings"), Gtk.FileChooserAction.SAVE,
                       _("_Export"), time.strftime("xfspaces-%Y-%m-%d.json"))
    if path is None:
        return
    try:
        export_settings(path, base or panel_plugin_base())
    except (BackupError, OSError) as e:
        failed(parent, _("The settings were not exported"), e)


def choose_import(parent, base):
    path = choose_file(parent, _("Import settings"), Gtk.FileChooserAction.OPEN, _("_Open"))
    if path is None:
        return
    try:
        data = read_backup(path)
    except BackupError as e:
        failed(parent, _("The settings were not imported"), e)
        return
    detail = _("The settings of xfspaces and of the switcher are replaced with those of this "
               "file. The current ones are kept, so you can undo it.")
    commands = action_commands(data["settings"].get("actions", {}))
    if commands:                # se van a ejecutar: se ven antes de aceptar
        detail += "\n\n" + "\n".join([_("Its workspace actions run these commands:"), *commands])
    if message(parent, Gtk.MessageType.QUESTION,
               _("Import «{name}»?").format(name=os.path.basename(path)), detail,
               (_("_Cancel"), Gtk.ResponseType.CANCEL),
               (_("_Import"), Gtk.ResponseType.OK)) == Gtk.ResponseType.OK:
        apply(parent, base, path)


def apply(parent, base, path):
    """Importa path, dice cómo quedó (con un botón para deshacerlo) y vuelve a
    abrir Propiedades, que muestra lo de antes."""
    try:
        before, warnings = import_settings(path, base or panel_plugin_base())
        detail = "\n\n".join([*warnings, _("The previous settings are in {path}").format(
            path=before)])
        if message(parent, Gtk.MessageType.WARNING if warnings else Gtk.MessageType.INFO,
                   _("Settings imported"), detail, (_("_Close"), Gtk.ResponseType.CLOSE),
                   (_("_Undo"), Gtk.ResponseType.REJECT)) == Gtk.ResponseType.REJECT:
            _again, warnings = import_settings(before, base or panel_plugin_base())
            if warnings:
                message(parent, Gtk.MessageType.WARNING, _("The previous settings are back"),
                        "\n\n".join(warnings), (_("_Close"), Gtk.ResponseType.CLOSE))
    except (BackupError, OSError) as e:
        failed(parent, _("The settings could not be imported completely"), e)
    reopen(base)


def reopen(base):
    """Este mismo proceso, desde el principio: así ninguna pestaña queda con lo
    de antes, ni lo vuelve a guardar al cerrarse."""
    args = [program(), "preferences", "--page", "system"]
    os.execv(args[0], args + (["--panel-plugin", base] if base else []))
