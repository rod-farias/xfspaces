"""El diálogo de Propiedades: una pestaña por módulo de este paquete."""
import re
import sys

from ..commands.usage import usage_error
from ..i18n import _
from ..settings import workspace_names
from ..x11 import gi_init


def cmd_preferences(args):
    """Diálogo de Propiedades del plugin del panel: las opciones del menú del
    ícono, y las del selector de workspaces si se indica --panel-plugin."""
    base = None
    if len(args) == 2 and args[0] == "--panel-plugin" and re.fullmatch(r"/plugins/plugin-\d+",
                                                                       args[1]):
        base = args[1]
    elif args:
        return usage_error()

    gi_init()
    from gi.repository import Gio, Gtk

    from . import actions, applications, general, icons, shortcuts, style, wallpapers, workspaces

    # Las pestañas, en orden. Estilo, solo con el plugin del panel.
    pages = [general, style if base else None, applications, wallpapers, icons, workspaces,
             actions, shortcuts]
    # Una sola ventana: si ya está abierta, el segundo proceso solo la trae al frente.
    app = Gtk.Application(application_id="cl.ffr.xfspaces.preferences",
                          flags=Gio.ApplicationFlags.FLAGS_NONE)
    names = workspace_names()

    def activate(application):
        windows = application.get_windows()
        if windows:
            windows[0].present()
            return
        dialog = Gtk.Dialog(title="xfspaces", application=application)
        dialog.set_icon_name("org.xfce.panel.pager")
        dialog.set_default_size(460, 520)
        dialog.add_button(_("_Close"), Gtk.ResponseType.CLOSE)
        dialog.connect("response", lambda d, _r: d.destroy())
        nb = Gtk.Notebook(border_width=6)
        for module in pages:
            if module:
                module.build(nb, base, names)
        dialog.get_content_area().pack_start(nb, True, True, 0)
        dialog.show_all()

    app.connect("activate", activate)
    return app.run([sys.argv[0]])
