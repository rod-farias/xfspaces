"""Guardar un workspace para después (como en ChromeOS): sus aplicaciones se
anotan y después se vuelven a abrir."""
import os

from .i18n import _
from .settings import find_saved, load_saved, save_saved
from .x11 import empty_workspace, x11_session


def desktop_apps():
    """Las aplicaciones (.desktop): {id: DesktopAppInfo}."""
    import gi
    try:
        gi.require_version("GioUnix", "2.0")
        from gi.repository import GioUnix
        cls = GioUnix.DesktopAppInfo
    except (ValueError, ImportError):
        from gi.repository import Gio
        cls = Gio.DesktopAppInfo
    return {a.get_id(): a for a in cls.get_all() if a.get_id()}, cls


def app_of_window(win, apps):
    """Cómo volver a abrir la aplicación de una ventana: su .desktop (por la
    clase de la ventana, como lo hacen los paneles) o, si no tiene, el comando
    de su proceso y su carpeta."""
    classes = {c.lower() for c in (win.get_class_group_name(), win.get_class_instance_name())
               if c}
    for app_id, app in apps.items():
        wm = (app.get_startup_wm_class() or "").lower()
        base = app_id[:-len(".desktop")].lower() if app_id.endswith(".desktop") else app_id
        if wm in classes or base in classes or base.rsplit(".", 1)[-1] in classes:
            return {"name": app.get_name(), "desktop": app_id}
    pid = win.get_pid()
    try:
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            argv = [a.decode(errors="replace") for a in f.read().split(b"\0") if a]
        cwd = os.readlink(f"/proc/{pid}/cwd")
    except OSError:
        return None
    if not argv:
        return None
    return {"name": win.get_class_group_name() or os.path.basename(argv[0]),
            "command": argv, "cwd": cwd}


def restore_saved(token, keep=False, here=False):
    """Abre las aplicaciones de un workspace guardado en un workspace vacío
    (o en el actual, con here) y va a él. Devuelve un mensaje de error o None."""
    items = load_saved()
    i = find_saved(items, token)
    if i is None:
        return _("Nothing saved as «{name}».").format(name=token)
    item = items[i]
    x = x11_session()
    if x is None:
        return _("No X11 screen.")
    from gi.repository import Gdk, GLib
    _apps, desktop_info = desktop_apps()
    ws = x.screen.get_active_workspace() if here else empty_workspace(x.screen)
    if ws is None:
        return _("Could not add a workspace.")
    t = x.time()
    ws.activate(t)
    x.flush()
    ctx = Gdk.Display.get_default().get_app_launch_context()
    ctx.set_desktop(ws.get_number())
    ctx.set_timestamp(t)
    failed = []
    # sin la salida de este comando: las aplicaciones no escriben en la terminal
    flags = (GLib.SpawnFlags.SEARCH_PATH | GLib.SpawnFlags.STDOUT_TO_DEV_NULL
             | GLib.SpawnFlags.STDERR_TO_DEV_NULL)
    for app in item["apps"]:
        try:
            if app.get("desktop"):
                info = desktop_info.new(app["desktop"])
                if info is None or not info.launch_uris_as_manager([], ctx, flags, None, None,
                                                                   None, None):
                    failed.append(app.get("name", "?"))
            elif app.get("command"):
                GLib.spawn_async(app["command"], working_directory=app.get("cwd") or None,
                                 flags=flags | GLib.SpawnFlags.STDIN_FROM_DEV_NULL)
        except GLib.Error:
            failed.append(app.get("name", "?"))
    x.flush()
    if not keep:
        items.pop(i)
        save_saved(items)
    if failed:
        return _("Could not open: {apps}").format(apps=", ".join(failed))
    return None
