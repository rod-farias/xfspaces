"""Renumerar workspaces: quitar uno del medio, agregar uno en medio o cambiar
el orden, con todo lo suyo."""
import os
import re

from .i18n import _
from .icons import DesktopIcons
from .paths import (ACTIONS_FILE, DESKTOP_CHANNEL, PREVIOUS_FILE, RENUMBER_FILE, UNDO_FILE,
                    WALLPAPER_FILE)
from .process import start_daemon, stop_daemon
from .settings import (auto_name, load_actions, load_assign, load_auto, load_features,
                       load_wallpaper, save_assign, save_auto, save_wallpaper)
from .util import log, read_json, remove_file, write_json
from .x11 import wait_for_count, x11_session
from .xfconf import xfconf_call

# Todo lo que se guarda por número de workspace se lleva a su número nuevo:
# las ventanas, los nombres (xfwm4), los fondos (xfdesktop), los íconos del
# escritorio, el workspace de cada aplicación, las acciones, los fondos fijos o
# intercalados y la cantidad de fijos. Un mapa dice el número nuevo de cada
# viejo; los quitados se juntan con otro (el mismo número nuevo) y pierden su
# nombre, su fondo y sus acciones; uno agregado (un número nuevo que no es de
# ninguno viejo) empieza vacío, con su número por nombre. Primero se calcula todo (el plan, guardado
# en RENUMBER_FILE) y después se aplica paso a paso: cada paso deja el
# resultado final y se puede repetir, así que un cambio cortado se retoma.

RENUMBER_STEPS = ["wallpapers", "windows", "count", "names", "icons", "files"]
WS_PROP_RE = re.compile(r"^(/backdrop/.*/workspace)(\d+)(/.*)$")


def _remap(value, mapping):
    """El número nuevo de un workspace (los que no están en el mapa, igual)."""
    return mapping.get(value, value) if isinstance(value, int) and not isinstance(value, bool) \
        else value


def wallpaper_properties():
    """Los fondos por workspace de xfdesktop: (principio de la propiedad, número
    del workspace, resto, valor como texto)."""
    from gi.repository import Gio, GLib
    try:
        raw = xfconf_call(Gio.bus_get_sync(Gio.BusType.SESSION, None), "GetAllProperties",
                          GLib.Variant("(ss)", (DESKTOP_CHANNEL, "/backdrop")),
                          "(a{sv})").get_child_value(0)
    except GLib.Error:
        return
    for i in range(raw.n_children()):
        entry = raw.get_child_value(i)
        m = WS_PROP_RE.match(entry.get_child_value(0).get_string())
        if m:
            yield (m.group(1), int(m.group(2)), m.group(3),
                   entry.get_child_value(1).get_variant().print_(True))


def renumber_plan(screen, mapping, removed, new_count, fixed=None):
    """El plan para pasar del número viejo de cada workspace al nuevo
    (mapping: {viejo: nuevo}, todos los que hay). removed: los que se juntan
    con otro y desaparecen. fixed: cuántos son fijos después, si se sabe."""
    from gi.repository import Gio, GLib, Wnck
    count = screen.get_workspace_count()
    active = screen.get_active_workspace()
    kept = [o for o in range(count) if o not in removed]
    plan = {"mapping": {str(k): v for k, v in mapping.items()}, "removed": sorted(removed),
            "new_count": new_count, "done": [], "icons_phase": None,
            # al agregar, primero la cantidad: las ventanas van a un workspace que
            # todavía no existe
            "steps": (["count"] + [s for s in RENUMBER_STEPS if s != "count"]
                      if new_count > count else RENUMBER_STEPS)}
    inserted = sorted(set(range(new_count)) - set(mapping.values()))
    # ventanas: su workspace nuevo (las siempre visibles, no)
    plan["windows"] = {str(w.get_xid()): mapping[w.get_workspace().get_number()]
                       for w in screen.get_windows()
                       if w.get_workspace() is not None and not w.is_pinned()
                       and w.get_window_type() not in (Wnck.WindowType.DESKTOP,
                                                       Wnck.WindowType.DOCK)}
    plan["active"] = mapping[active.get_number()] if active else 0
    # nombres: los de los que quedan, en su lugar nuevo
    names = [screen.get_workspace(i).get_name() for i in range(count)]
    new_names = [""] * new_count
    for o in kept:
        new_names[mapping[o]] = names[o]
    for n in inserted:
        new_names[n] = str(n + 1)
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    # la lista de xfwm4 guarda también los nombres de workspaces ya quitados:
    # esos siguen después, corridos igual
    try:
        stored = [str(x) for x in (xfconf_call(
            bus, "GetProperty", GLib.Variant("(ss)", ("xfwm4", "/general/workspace_names")),
            "(v)").unpack()[0] or [])]
    except GLib.Error:
        stored = []
    plan["names"] = new_names + stored[count:]
    # fondos: las propiedades de cada workspace en su número nuevo
    reset, new_props = set(), {}
    for prefix, old, rest, text in wallpaper_properties():
        if old >= count or (mapping.get(old, old) == old and old not in removed):
            continue
        reset.add(f"{prefix}{old}")
        if old not in removed:
            new_props[f"{prefix}{mapping[old]}{rest}"] = text
    plan["wallpaper_reset"] = sorted(reset)
    plan["wallpaper_set"] = new_props
    # archivos de xfspaces
    rules = load_assign()
    for rule in rules.values():
        rule["workspace"] = _remap(rule["workspace"], mapping)
    plan["assign"] = rules
    actions = load_actions()
    plan["actions"] = {str(mapping[n]): c for n, c in actions.items()
                       if n in mapping and n not in removed}
    wp = load_wallpaper()
    plan["wallpaper_conf"] = dict(wp, **{k: sorted({mapping[n] for n in wp[k]
                                                    if n in mapping and n not in removed})
                                         for k in ("fixed", "interleave")})
    known, fixed = fixed, load_auto()["fixed"]
    if known is not None:
        fixed = known
    elif fixed is not None:
        # quitar uno fijo baja la cantidad; agregar uno entre los fijos, o justo
        # después del último, la sube (uno vacío después de ellos se quitaría)
        fixed = max(1, fixed - sum(1 for r in removed if r < fixed)
                    + sum(1 for n in inserted if n <= fixed))
    plan["fixed"] = fixed
    if fixed is not None and load_features()["auto"]:
        # los automáticos que se corren llevan el nombre de su número nuevo
        # (AUTO5 pasa a AUTO4), salvo los renombrados a mano
        prefix = load_auto()["prefix"]
        for o in kept:
            if mapping[o] >= fixed and names[o] == auto_name(o, prefix):
                plan["names"][mapping[o]] = auto_name(mapping[o], prefix)
        for n in inserted:
            if n >= fixed:
                plan["names"][n] = auto_name(n, prefix)
    return plan


def _renumber_icons(plan, mapping):
    """Las carpetas de íconos (desktops/N) a su número nuevo; las de un
    workspace quitado se juntan con las del que lo recibe. Primero todas las
    que cambian pasan a un nombre temporal (fase A) y después a su lugar
    (fase B): así un cambio cortado se retoma sin mezclar nada."""
    icons = DesktopIcons()
    if not os.path.isdir(icons.store):
        return
    if icons.state.get("moving"):
        icons._recover()                        # un cambio de workspace a medias
    owner = icons.state.get("owner")
    owner_new = mapping.get(owner, owner) if owner is not None else None
    changed = [o for o, n in mapping.items() if n != o]
    # con qué nombre quedan los del que se quita, para poder deshacerlo
    undo = plan.get("undo") or {"workspace": None, "icons": {}}

    def move(o, src, name, dest):
        target = icons.move_as(src, name, dest)
        if o == undo["workspace"] and target and name in undo["icons"]:
            undo["icons"][name] = target

    def tmp(o):
        return os.path.join(icons.store, f".renumber-{o}")

    if plan["icons_phase"] is None:
        for o in changed:
            if os.path.isdir(icons.ws_dir(o)) and not os.path.exists(tmp(o)):
                os.rename(icons.ws_dir(o), tmp(o))
        plan["icons_phase"] = "A"
        write_json(RENUMBER_FILE, plan)
    for o in changed:
        if not os.path.isdir(tmp(o)):
            continue
        # al workspace que queda con el escritorio, al escritorio; si no, a su carpeta
        dest = icons.desktop if owner_new is not None and mapping[o] == owner_new \
            else icons.ws_dir(mapping[o])
        for name in os.listdir(tmp(o)):
            move(o, tmp(o), name, dest)
        try:
            os.rmdir(tmp(o))
        except OSError:
            pass
    # si el escritorio es de uno de los dos que se juntan (el quitado o el que
    # lo recibe), lo guardado del otro va también al escritorio
    if owner is not None and owner_new in [mapping[r] for r in plan["removed"]] \
            and os.path.isdir(icons.ws_dir(owner_new)) and not os.path.exists(tmp(owner_new)):
        for name in os.listdir(icons.ws_dir(owner_new)):
            move(owner_new, icons.ws_dir(owner_new), name, icons.desktop)
    icons.state["owner"] = owner_new
    icons.state["held"] = {k: mapping.get(v, v) for k, v in icons.state["held"].items()}
    icons._save()


def renumber_run(plan, x):
    """Aplica los pasos del plan que faltan, guardando el avance (x: un
    X11)."""
    from gi.repository import Gio, GLib, Gtk, Wnck
    screen = x.screen
    mapping = {int(k): v for k, v in plan["mapping"].items()}
    stop_after = os.environ.get("XFSPACES_RENUMBER_STOP_AFTER")   # solo para pruebas
    bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    for step in plan.get("steps", RENUMBER_STEPS):
        if step in plan["done"]:
            continue
        if step == "wallpapers":
            for prefix in plan["wallpaper_reset"]:
                try:
                    xfconf_call(bus, "ResetProperty",
                                GLib.Variant("(ssb)", (DESKTOP_CHANNEL, prefix, True)))
                except GLib.Error:
                    pass
            for prop, text in sorted(plan["wallpaper_set"].items()):
                xfconf_call(bus, "SetProperty", GLib.Variant(
                    "(ssv)", (DESKTOP_CHANNEL, prop, GLib.Variant.parse(None, text, None, None))))
        elif step == "windows":
            for xid, target in plan["windows"].items():
                win = Wnck.Window.get(int(xid))
                ws = screen.get_workspace(target)
                if win is not None and ws is not None and win.get_workspace() != ws \
                        and not win.is_pinned():
                    win.move_to_workspace(ws)
            ws = screen.get_workspace(plan["active"])
            if ws is not None:
                ws.activate(x.time())
            while Gtk.events_pending():
                Gtk.main_iteration()
        elif step == "count":
            if screen.get_workspace_count() != plan["new_count"]:
                screen.change_workspace_count(plan["new_count"])
                wait_for_count(screen, lambda n: n == plan["new_count"], 60)
        elif step == "names":
            xfconf_call(bus, "SetProperty", GLib.Variant("(ssv)", (
                "xfwm4", "/general/workspace_names",
                GLib.Variant("av", [GLib.Variant("s", n) for n in plan["names"]]))))
        elif step == "icons":
            _renumber_icons(plan, mapping)
            if plan.get("give_icons"):
                from .undo import give_icons
                give_icons(plan["give_icons"])
        elif step == "files":
            save_assign(plan["assign"])
            if os.path.exists(ACTIONS_FILE) or plan["actions"]:
                write_json(ACTIONS_FILE, {"workspaces": plan["actions"]})
            if os.path.exists(WALLPAPER_FILE):
                save_wallpaper(plan["wallpaper_conf"])
            if plan["fixed"] is not None:
                save_auto({"fixed": plan["fixed"]})
            remove_file(PREVIOUS_FILE)
        plan["done"].append(step)
        write_json(RENUMBER_FILE, plan)
        if stop_after == step:
            return False
    if plan.get("undo"):
        write_json(UNDO_FILE, plan["undo"])
    else:
        remove_file(UNDO_FILE)          # los lugares cambiaron
    os.remove(RENUMBER_FILE)
    return True


def renumber_resume(x=None):
    """Termina un cambio de numeración que quedó a medias (x: un X11, o
    None para abrir uno). ¿Había uno?"""
    plan = read_json(RENUMBER_FILE)
    if not plan.get("mapping"):
        return False
    x = x or x11_session()
    if x is None:
        return False
    log(_("resuming an interrupted workspace renumbering"))
    plan.pop("undo", None)      # lo anotado pudo quedar incompleto, o de otra sesión
    renumber_run(plan, x)
    return True


def remove_mapping(count, k):
    """Quitar el workspace k: sus ventanas y sus íconos van al de la izquierda
    (al de la derecha si es el primero), y los de después bajan un número."""
    t = k - 1 if k > 0 else k + 1
    mapping = {o: (o if o < k else o - 1) for o in range(count) if o != k}
    mapping[k] = mapping[t]
    return mapping


def insert_mapping(count, k):
    """Agregar un workspace en el lugar k: los de k en adelante suben un
    número."""
    return {o: (o if o < k else o + 1) for o in range(count)}


def renumber_paused(x, mapping, removed, new_count, fixed=None, complete=None):
    """Planea y aplica una renumeración con el daemon en pausa (que nada
    reaccione a los cambios intermedios), y lo vuelve a iniciar. complete: una
    función que completa el plan antes de aplicarlo. ¿Terminó?"""
    was_running = stop_daemon(tries=50)
    try:
        plan = renumber_plan(x.screen, mapping, removed, new_count, fixed)
        if complete:
            complete(plan)
        write_json(RENUMBER_FILE, plan)
        done = renumber_run(plan, x)
        x.flush()
    finally:
        if was_running:
            start_daemon()
    return done


def reorder_mapping(count, frm, to):
    """Llevar el workspace frm al lugar to: los de en medio se corren uno."""
    mapping = {}
    for o in range(count):
        if o == frm:
            mapping[o] = to
        elif frm < to and frm < o <= to:
            mapping[o] = o - 1
        elif to < frm and to <= o < frm:
            mapping[o] = o + 1
        else:
            mapping[o] = o
    return mapping
