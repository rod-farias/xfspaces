"""Comandos de workspaces: back, go, move, urgent, new, remove, reorder, auto
y actions."""
import sys

from ..describe import describe_action, describe_actions, describe_auto
from ..i18n import _
from ..paths import PREVIOUS_FILE, RENUMBER_FILE
from ..process import running_pid
from ..renumber import (insert_mapping, remove_mapping, renumber_paused, renumber_resume,
                        reorder_mapping)
from ..settings import (actions_limit, auto_name, load_actions, load_auto, load_features, save_auto,
                        set_auto_prefix, set_feature, workspace_names, ws_label)
from ..shortcuts import ShortcutError, accel_text, bind_command_shortcut
from ..undo import last_removal, notify_removal, offer_undo, removal_record, undo_removal
from ..util import read_json
from ..x11 import empty_workspace, target_workspace, x11_session
from .usage import usage_error


def previous_workspace():
    """El workspace en que estabas antes del actual (lo anota el daemon), o None."""
    previous = read_json(PREVIOUS_FILE).get("previous") if running_pid() else None
    return previous if isinstance(previous, int) and not isinstance(previous, bool) else None


def bind(which, title):
    """--bind: le da al comando un atajo de teclado (la primera tecla libre)."""
    result = bind_command_shortcut(which)
    if isinstance(result, ShortcutError):
        print(result, file=sys.stderr)
        return 1
    print(title.format(keys=accel_text(result)))
    return 0


def cmd_back(args):
    """Vuelve al workspace anterior: el último en que estuviste antes del
    actual. Lo sabe el daemon, que anota cada cambio. Con --bind, le asigna
    un atajo de teclado."""
    if args == ["--bind"]:
        return bind("back", _("xfspaces back: {keys}"))
    if args:
        return usage_error()
    if not running_pid():
        print(_("xfspaces is paused: the previous workspace is only known while it runs."),
              file=sys.stderr)
        return 1
    previous = previous_workspace()
    if previous is None:
        print(_("There is no previous workspace yet."), file=sys.stderr)
        return 1
    x = x11_session()
    if x is None:
        return 1
    ws = x.screen.get_workspace(previous)
    if ws is None:
        print(_("The previous workspace no longer exists."), file=sys.stderr)
        return 1
    if ws != x.screen.get_active_workspace():
        ws.activate(x.time())
        x.flush()
    return 0


def cmd_go(args):
    """Va a un workspace; si ya estás en él, vuelve al anterior (como
    workspace_auto_back_and_forth de i3)."""
    if len(args) != 1:
        return usage_error()
    x = x11_session()
    if x is None:
        return 1
    ws = target_workspace(x.screen, args[0])
    if ws is None:
        return 1
    if ws == x.screen.get_active_workspace() and args[0] not in ("next", "prev"):
        previous = previous_workspace()
        if previous is None or x.screen.get_workspace(previous) is None:
            return 0
        ws = x.screen.get_workspace(previous)
    ws.activate(x.time())
    x.flush()
    return 0


def cmd_move(args):
    """Lleva la ventana activa a un workspace; con --follow, va con ella."""
    follow = "--follow" in args
    rest = [a for a in args if a != "--follow"]
    if len(rest) != 1:
        return usage_error()
    x = x11_session()
    if x is None:
        return 1
    ws = target_workspace(x.screen, rest[0])
    if ws is None:
        return 1
    from gi.repository import Wnck
    win = x.screen.get_active_window()
    if win is None or win.get_window_type() in (Wnck.WindowType.DESKTOP, Wnck.WindowType.DOCK):
        print(_("There is no active window."), file=sys.stderr)
        return 1
    if win.is_pinned():
        win.unpin()             # como xfwm4: deja de estar en todos
    win.move_to_workspace(ws)
    if follow:
        t = x.time()
        ws.activate(t)
        win.activate(t)
    x.flush()
    return 0


def cmd_urgent(args):
    """Va a la ventana que pide atención (la de más arriba, si son varias)."""
    if args == ["--bind"]:
        return bind("urgent", _("xfspaces urgent: {keys}"))
    if args:
        return usage_error()
    x = x11_session()
    if x is None:
        return 1
    active = x.screen.get_active_window()
    waiting = [w for w in reversed(x.screen.get_windows_stacked())
               if w.needs_attention() and w != active]
    if not waiting:
        print(_("No window needs attention."), file=sys.stderr)
        return 1
    win, t = waiting[0], x.time()
    if not win.is_pinned() and win.get_workspace() is not None:
        win.get_workspace().activate(t)
    win.activate(t)
    x.flush()
    return 0


def cmd_new(args):
    """Va a un workspace vacío: el último, si está vacío (con los workspaces
    automáticos, el de repuesto); si no, agrega uno al final. Con --move,
    lleva la ventana activa."""
    if args not in ([], ["--move"]):
        return usage_error()
    x = x11_session()
    if x is None:
        return 1
    from gi.repository import Wnck
    window = x.screen.get_active_window() if args else None
    if window is not None and (window.get_window_type() in (Wnck.WindowType.DESKTOP,
                                                            Wnck.WindowType.DOCK)
                               or window.is_pinned()):
        window = None             # el escritorio, o una ventana que ya está en todos
    last = empty_workspace(x.screen, exclude=window)
    if last is None:
        print(_("Could not add a workspace."), file=sys.stderr)
        return 1
    stamp = x.time()
    if window is not None:
        window.move_to_workspace(last)
    last.activate(stamp)
    if window is not None:
        window.activate(stamp)
    x.flush()
    return 0


def cmd_remove(args):
    """Quita un workspace (el actual, o WS) de cualquier lugar de la lista. Con
    --undo, lo devuelve; --notify lo ofrece en una notificación (interno)."""
    if len(args) > 1:
        return usage_error()
    if args == ["--undo"]:
        return undo_remove()
    if args == ["--notify"]:
        return notify_remove()
    if read_json(RENUMBER_FILE).get("mapping"):
        renumber_resume()
    x = x11_session()
    if x is None:
        return 1
    screen = x.screen
    count = screen.get_workspace_count()
    ws = target_workspace(screen, args[0]) if args else screen.get_active_workspace()
    if ws is None:
        return 1
    if count < 2:
        print(_("The only workspace cannot be removed."), file=sys.stderr)
        return 1
    k = ws.get_number()
    name = ws.get_name()
    neighbor = screen.get_workspace(k - 1 if k > 0 else k + 1).get_name()
    if renumber_paused(x, remove_mapping(count, k), {k}, count - 1,
                       complete=lambda plan: plan.update(undo=removal_record(screen, plan, k))):
        print(_("Removed «{name}»; its windows went to «{neighbor}».").format(
            name=name, neighbor=neighbor))
        if sys.stdout.isatty():
            print(_("To undo it: {command}").format(command="xfspaces remove --undo"))
        else:
            offer_undo()        # desde un atajo, el menú, el panel o Propiedades
    return 0


def undo_remove():
    """Devuelve el último workspace quitado, con lo suyo."""
    if read_json(RENUMBER_FILE).get("mapping"):
        renumber_resume()
    record = last_removal()
    if record is None:
        print(_("There is no removed workspace to bring back."), file=sys.stderr)
        return 1
    x = x11_session()
    if x is None:
        return 1
    n = undo_removal(x, record)
    if n is not None:
        print(_("«{name}» is back, as workspace {n}.").format(name=record["name"], n=n + 1))
    return 0


def notify_remove():
    record = last_removal()
    if record is None:
        return 1
    neighbor = ws_label(record["neighbor"], workspace_names())
    # otro workspace quitado mientras tanto tiene su propia notificación
    if notify_removal(record, neighbor) and last_removal() == record:
        return undo_remove()
    return 0


def cmd_insert(args):
    """Agrega un workspace después del actual (o de WS), como «Agregar un
    workspace junto al actual» de xfwm4, pero con todo lo de los siguientes
    en orden."""
    if len(args) > 1:
        return usage_error()
    if read_json(RENUMBER_FILE).get("mapping"):
        renumber_resume()
    x = x11_session()
    if x is None:
        return 1
    screen = x.screen
    count = screen.get_workspace_count()
    ws = target_workspace(screen, args[0]) if args else screen.get_active_workspace()
    if ws is None:
        return 1
    k = ws.get_number() + 1
    if renumber_paused(x, insert_mapping(count, k), set(), count + 1):
        print(_("Added workspace {n} after «{name}».").format(n=k + 1, name=ws.get_name()))
    return 0


def cmd_reorder(args):
    """Lleva un workspace a otro lugar de la lista, con todo lo suyo."""
    if len(args) != 2:
        return usage_error()
    if read_json(RENUMBER_FILE).get("mapping"):
        renumber_resume()
    x = x11_session()
    if x is None:
        return 1
    count = x.screen.get_workspace_count()
    ws = target_workspace(x.screen, args[0])
    if ws is None:
        return 1
    if not args[1].isdigit() or not 1 <= int(args[1]) <= count:
        print(_("The position must be a number from 1 to {n}.").format(n=count), file=sys.stderr)
        return 1
    frm, to = ws.get_number(), int(args[1]) - 1
    if frm == to:
        return 0
    name = ws.get_name()
    if renumber_paused(x, reorder_mapping(count, frm, to), set(), count):
        print(_("«{name}» is now workspace {n}.").format(name=name, n=to + 1))
    return 0


def cmd_auto(args):
    f = load_features()
    if not args:
        print(_("Automatic workspaces: {state}").format(state=describe_auto(f)))
        return 0
    if args in (["on"], ["off"]):
        set_feature("auto", args[0] == "on")
    elif len(args) == 2 and args[0] == "fixed" and args[1].isdigit() and int(args[1]) >= 1:
        save_auto({"fixed": int(args[1])})
    elif args[:1] == ["prefix"] and len(args) <= 2:
        prefix = set_auto_prefix(args[1] if len(args) == 2 else "")
        fixed = load_auto()["fixed"] or max(1, len(workspace_names()))
        print(_("New automatic workspaces are named like {example}.").format(
            example=auto_name(fixed, prefix)))
        return 0
    else:
        return usage_error()
    print(_("Automatic workspaces: {state}").format(state=describe_auto()))
    return 0


def cmd_actions(args):
    if args in (["on"], ["off"]):
        set_feature("actions", args[0] == "on")
    elif args:
        return usage_error()
    print(_("Workspace actions: {state}").format(state=describe_actions()))
    names = workspace_names()
    limit = actions_limit()
    for n, conf in sorted(load_actions().items()):
        inactive = limit is not None and n >= limit
        print(f"  {ws_label(n, names)}: {describe_action(conf)}"
              + (" " + _("(inactive: not a fixed workspace)") if inactive else ""))
    return 0
