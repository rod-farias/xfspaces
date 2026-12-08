"""El diálogo de Propiedades: una pestaña por módulo de este paquete."""
import re
import sys

from ..commands.usage import usage_error
from ..i18n import _
from ..process import start_first_time
from ..settings import workspace_names
from ..x11 import gi_init


def cmd_preferences(args):
    """Diálogo de Propiedades del plugin del panel: las opciones del menú del
    ícono, y las del selector de workspaces si se indica --panel-plugin.
    --page PESTAÑA (el nombre de su módulo, como workspaces) la abre en esa
    pestaña, también si el diálogo ya estaba abierto."""
    base = None
    page = None
    args = list(args)
    while args:
        if (len(args) >= 2 and args[0] == "--panel-plugin"
                and re.fullmatch(r"/plugins/plugin-\d+", args[1])):
            base = args[1]
        elif len(args) >= 2 and args[0] == "--page" and re.fullmatch(r"[a-z]+", args[1]):
            page = args[1]
        else:
            return usage_error()
        del args[:2]

    # Recién instalado, xfspaces aún no corre (el paquete no puede iniciarlo en
    # la sesión): quien abre Propiedades quiere usarlo.
    start_first_time()
    gi_init()
    from gi.repository import Gio, GLib, Gtk

    from . import actions, applications, desktop, selector, shortcuts, system, workspaces

    # Las pestañas, en orden: lo de los workspaces primero y, al final, lo del
    # programa mismo (xfspaces). Selector, solo con el plugin del panel.
    pages = [selector, workspaces, applications, desktop, actions, shortcuts, system]
    # Una sola ventana: si ya está abierta, el segundo proceso solo la trae al frente.
    app = Gtk.Application(application_id="cl.ffr.xfspaces.preferences",
                          flags=Gio.ApplicationFlags.FLAGS_NONE)
    names = workspace_names()
    tabs = {}                   # módulo -> la pestaña en el cuaderno
    wanted = [page]

    def show_wanted():
        if wanted[0] in tabs:
            nb, child = tabs[wanted[0]]
            nb.set_current_page(nb.page_num(child))
        wanted[0] = None

    def activate(application):
        windows = application.get_windows()
        if windows:
            show_wanted()
            windows[0].present()
            return
        dialog = Gtk.Dialog(title=_("xfspaces Settings"), application=application)
        dialog.set_icon_name("xfspaces")
        dialog.set_default_size(460, 520)
        dialog.add_button(_("_Close"), Gtk.ResponseType.CLOSE)
        dialog.connect("response", lambda d, _r: d.destroy())
        nb = Gtk.Notebook(border_width=6)
        for module in pages:
            n = nb.get_n_pages()
            module.build(nb, base, names)
            if nb.get_n_pages() > n:
                tabs[module.__name__.rsplit(".", 1)[-1]] = (nb, nb.get_nth_page(n))
        dialog.get_content_area().pack_start(nb, True, True, 0)
        dialog.show_all()
        show_wanted()

    # La pestaña pedida por un segundo proceso, con el diálogo ya abierto.
    show_page = Gio.SimpleAction.new("show-page", GLib.VariantType.new("s"))

    def on_show_page(_action, param):
        wanted[0] = param.get_string()
        activate(app)
    show_page.connect("activate", on_show_page)
    app.add_action(show_page)
    app.connect("activate", activate)
    if page is not None:
        app.register(None)
        if app.get_is_remote():
            app.activate_action("show-page", GLib.Variant("s", page))
            app.get_dbus_connection().flush_sync(None)
            return 0
    return app.run([sys.argv[0]])
