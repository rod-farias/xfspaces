"""Propiedades → xfspaces, la pestaña del programa mismo: xfspaces activo o
en pausa, si se inicia con la sesión, su ícono en la bandeja de estado, buscar
problemas, el respaldo de la configuración y, al pie, la versión, el sitio y sobre qué funciona."""
from gi.repository import Gio, GLib, Gtk

from .. import APP, HOMEPAGE, VERSION
from ..autostart import daemon_autostart, set_daemon_autostart
from ..i18n import _
from ..paths import PID_FILE
from ..process import never_started, running_pid, start_daemon, stop_daemon
from ..settings import load_features
from ..tray import PACKAGE as TRAY_PACKAGE
from ..tray import set_tray, tray_available
from .backup import backup_row
from .diagnosis import show_diagnosis
from .widgets import heading, label, page, switch_row


def build(nb, base, names):
    """La pestaña, en el cuaderno nb (base: el plugin del panel, o None)."""
    box = page(nb, "xfspaces")         # el programa mismo: no se traduce

    # Activo o en pausa: no es una opción que se guarde, sino lo que pasa
    # ahora (al iniciar sesión manda «Iniciar xfspaces al iniciar sesión").
    # Se sigue el archivo de PID, por si se pausa o se reanuda desde el menú,
    # la bandeja o xfspaces toggle con Propiedades abierto.
    status_row = Gtk.Box(spacing=12)
    status = heading("")
    toggle = Gtk.Button(valign=Gtk.Align.CENTER)
    status_row.pack_start(status, True, True, 0)
    status_row.pack_end(toggle, False, False, 0)
    box.pack_start(status_row, False, False, 0)

    def show_state(*_args):
        active = running_pid() is not None
        new = not active and never_started()
        status.set_markup("<b>{}</b>".format(GLib.markup_escape_text(
            _("xfspaces is active") if active else
            _("xfspaces has not been started yet") if new else _("xfspaces is paused"))))
        toggle.set_label(_("Pause") if active else _("Start") if new else _("Resume"))
        # qué hace xfspaces activo, o qué no pasa en pausa: en el tooltip del botón
        toggle.set_tooltip_text(
            _("It opens applications on their workspace and changes wallpapers, desktop "
              "icons and actions, along with the other options in these tabs. Pausing it "
              "stops all of that for a while; the switcher keeps working.") if active else
            _("Start it to open applications on their workspace and change wallpapers, "
              "desktop icons and actions, along with the other options in these tabs. "
              "From then on it also starts on its own at login, if it starts with the "
              "session.") if new else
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

    # xfspaces doctor, en una ventana.
    check_row = Gtk.Box(spacing=12, margin_top=6)
    check_row.set_tooltip_text(_("Looks for what may keep xfspaces from working and says how "
                                 "to fix it, without changing anything. The same as "
                                 "«xfspaces doctor» in a terminal."))
    check_row.pack_start(label(_("Check for problems")), True, True, 0)
    check_button = Gtk.Button(label=_("Check…"), valign=Gtk.Align.CENTER)
    check_button.connect("clicked", lambda b: show_diagnosis(b.get_toplevel()))
    check_row.pack_end(check_button, False, False, 0)
    box.pack_start(check_row, False, False, 0)
    backup_row(box, base)

    about(box)


def about(box):
    """Al pie de la pestaña, tras una línea: la versión, el sitio del proyecto
    y sobre qué funciona."""
    import platform

    from gi.repository import Wnck
    footer = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
    footer.pack_start(heading(f"{APP} {VERSION}"), False, False, 0)
    url = GLib.markup_escape_text(HOMEPAGE)
    link = Gtk.Label(xalign=0)
    link.set_markup(f'<a href="{url}">{url}</a>')       # alineado con el texto, no un botón
    footer.pack_start(link, False, False, 0)
    footer.pack_start(label(_("For XFCE in an X11 session: it does not work on Wayland. It does "
                              "not modify XFCE: it works alongside xfwm4, xfdesktop and the "
                              "panel through their settings (xfconf) and the window manager "
                              "standards (EWMH)."), dim=True, wrap=True), False, False, 0)
    versions = _("Made with Python {python}, GTK {gtk} and libwnck {wnck}; the panel plugin "
                 "is written in C.").format(
        python=platform.python_version(),
        gtk="{}.{}.{}".format(Gtk.get_major_version(), Gtk.get_minor_version(),
                              Gtk.get_micro_version()),
        wnck="{}.{}.{}".format(Wnck.MAJOR_VERSION, Wnck.MINOR_VERSION, Wnck.MICRO_VERSION))
    footer.pack_start(label(versions, dim=True, wrap=True), False, False, 0)
    footer.set_margin_top(6)
    box.pack_end(footer, False, False, 0)
    box.pack_end(Gtk.Separator(), False, False, 0)
