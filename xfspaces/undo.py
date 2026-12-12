"""Deshacer al quitar un workspace: vuelve a su lugar con todo lo suyo.

Al quitarlo (renumber.py) se anota lo que solo era de él: su nombre, fondo y
acciones, que se borran, y cuáles de las ventanas, íconos y aplicaciones del
vecino que lo recibió eran suyos. Deshacer es agregar uno en el mismo lugar y
devolverle eso, salvo lo que cambió mientras tanto (una ventana que moviste a
otra parte se queda ahí).

Se recuerda el último, hasta que otra renumeración cambie los lugares o se
cierre la sesión (UNDO_FILE está en la carpeta de la sesión).
"""
import os
import subprocess
import sys

from .i18n import _
from .icons import DesktopIcons, busy_entries, visible_entries
from .paths import UNDO_FILE, program
from .renumber import insert_mapping, renumber_paused, wallpaper_properties
from .settings import auto_name, load_actions, load_assign, load_auto, load_icons, load_wallpaper
from .util import read_json

NOTIFY_MS = 10000


def _windows(screen, n):
    """Las ventanas que se mueven con el workspace n."""
    from gi.repository import Wnck
    return [w.get_xid() for w in screen.get_windows()
            if w.get_workspace() is not None and w.get_workspace().get_number() == n
            and not w.is_pinned()
            and w.get_window_type() not in (Wnck.WindowType.DESKTOP, Wnck.WindowType.DOCK)]


def _icons(k):
    """Los íconos del workspace k: {su nombre: el nombre con que queda en el
    vecino} (la renumeración anota los que cambian por estar repetidos)."""
    icons = DesktopIcons()
    held = icons.state["held"]
    if icons.state["owner"] is None:
        return {}
    names = {n for n, who in held.items() if who == k}
    names.update(visible_entries(icons.ws_dir(k)))
    if icons.state["owner"] == k:
        others = set(load_icons()["shared"]) | {n for n, who in held.items() if who != k}
        names.update(n for n in visible_entries(icons.desktop) if n not in others)
    return {n: n for n in sorted(names)}


def removal_record(screen, plan, k):
    """Lo que hay que anotar del workspace k antes de quitarlo con ese plan."""
    active = screen.get_active_workspace()
    wp = load_wallpaper()
    return {"workspace": k, "name": screen.get_workspace(k).get_name(),
            "neighbor": plan["mapping"][str(k)],
            "active": active is not None and active.get_number() == k,
            "windows": _windows(screen, k),
            "icons": _icons(k),
            "wallpapers": [[prefix, rest, text]
                           for prefix, n, rest, text in wallpaper_properties() if n == k],
            "wallpaper_conf": [c for c in ("fixed", "interleave") if k in wp[c]],
            "actions": load_actions().get(k),
            "assign": [key for key, rule in load_assign().items() if rule["workspace"] == k],
            "fixed": load_auto()["fixed"], "fixed_after": plan["fixed"]}


def last_removal():
    """Lo anotado del último workspace quitado, o None."""
    record = read_json(UNDO_FILE)
    return record if isinstance(record.get("workspace"), int) else None


def fixed_again(record, now):
    """Cuántos fijos hay después de deshacer (now: los de ahora, o None)."""
    before = record["fixed"]
    if now is None or before is None:
        return now
    if now == record["fixed_after"]:
        return before
    return now + (record["workspace"] < before)     # cambió mientras tanto


def restore_plan(plan, record, screen, k):
    """Completa el plan de agregar un workspace en k con lo que era suyo."""
    neighbor = record["neighbor"]               # su número ahora
    new_neighbor = plan["mapping"].get(str(neighbor), neighbor)
    prefix = load_auto()["prefix"]
    name = record["name"]
    plan["names"][k] = auto_name(k, prefix) if name == auto_name(record["workspace"], prefix) \
        else name
    here = {str(xid) for xid in _windows(screen, neighbor)}
    plan["windows"].update({str(xid): k for xid in record["windows"] if str(xid) in here})
    active = screen.get_active_workspace()
    if record["active"] and active is not None and active.get_number() == neighbor:
        plan["active"] = k
    for prop, rest, text in record["wallpapers"]:
        if f"{prop}{k}" not in plan["wallpaper_reset"]:
            plan["wallpaper_reset"].append(f"{prop}{k}")
        plan["wallpaper_set"][f"{prop}{k}{rest}"] = text
    for conf in record["wallpaper_conf"]:
        plan["wallpaper_conf"][conf] = sorted({*plan["wallpaper_conf"][conf], k})
    if record["actions"]:
        plan["actions"][str(k)] = record["actions"]
    for key in record["assign"]:
        if key in plan["assign"] and plan["assign"][key]["workspace"] == new_neighbor:
            plan["assign"][key]["workspace"] = k
    plan["give_icons"] = {"from": new_neighbor, "to": k, "names": record["icons"]}


def give_icons(give):
    """Devuelve al workspace sus íconos, que están entre los del vecino. Se
    puede repetir: los que ya volvieron no están."""
    icons = DesktopIcons()
    owner, held = icons.state["owner"], icons.state["held"]
    if owner is None:
        return
    folder = icons.desktop if owner == give["from"] else icons.ws_dir(give["from"])
    desk = set(visible_entries(icons.desktop))
    busy = busy_entries(icons.desktop, desk)
    shared = set(load_icons()["shared"])
    for name, now in give["names"].items():
        if now in desk and (held.get(now) == give["from"]
                            or (owner == give["from"] and now in busy and now not in held
                                and now not in shared)):
            held[now] = give["to"]          # abierto: se queda, y va con él al cerrarse
        elif os.path.lexists(os.path.join(folder, now)) and not (
                folder == icons.desktop and (now in shared or now in held)):
            icons.move_as(folder, now, icons.ws_dir(give["to"]), name)
    icons._save()


def undo_removal(x, record):
    """Devuelve el workspace quitado. Su número, o None si quedó a medias."""
    count = x.screen.get_workspace_count()
    k = min(record["workspace"], count)         # los del final se pueden haber quitado
    done = renumber_paused(x, insert_mapping(count, k), set(), count + 1,
                           fixed=fixed_again(record, load_auto()["fixed"]),
                           complete=lambda plan: restore_plan(plan, record, x.screen, k))
    return k if done else None

# ================================================================ la notificación


def offer_undo():
    """La notificación con «Deshacer», desde otro proceso: este termina, y
    quien lo llamó (el menú, el panel, Propiedades) no tiene que esperarla."""
    subprocess.Popen([sys.executable, program(), "remove", "--notify"],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)


def notify_removal(record, neighbor):
    """Muestra la notificación y espera a que se cierre. ¿Se eligió deshacer?"""
    from gi.repository import Gio, GLib
    name = path = "org.freedesktop.Notifications"
    path = "/" + path.replace(".", "/")
    chosen, shown, loop = [], [None], GLib.MainLoop()

    def on_signal(_bus, _sender, _path, _iface, signal_name, params):
        if shown[0] is None or params.unpack()[0] != shown[0]:
            return
        if signal_name == "ActionInvoked":
            chosen.append(params.unpack()[1])
        loop.quit()

    try:
        bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)

        def call(method, args, reply):
            return bus.call_sync(name, path, name, method, args, GLib.VariantType(reply),
                                 Gio.DBusCallFlags.NONE, 5000, None).unpack()[0]
        if "actions" not in call("GetCapabilities", None, "(as)"):
            return False
        for signal_name in ("ActionInvoked", "NotificationClosed"):
            bus.signal_subscribe(name, name, signal_name, path, None,
                                 Gio.DBusSignalFlags.NONE, on_signal)
        shown[0] = call("Notify", GLib.Variant("(susssasa{sv}i)", (
            "xfspaces", 0, "xfspaces", _("Removed «{name}»").format(name=record["name"]),
            GLib.markup_escape_text(_("Its windows went to «{neighbor}».").format(
                neighbor=neighbor)),
            ["undo", _("Undo")], {"transient": GLib.Variant("b", True)}, NOTIFY_MS)), "(u)")
    except GLib.Error:
        return False                        # sin notificaciones: queda el comando
    # por si nadie avisa que se cerró (en no molestar ni se muestra)
    GLib.timeout_add(NOTIFY_MS * 6, loop.quit)
    loop.run()
    return chosen == ["undo"]
