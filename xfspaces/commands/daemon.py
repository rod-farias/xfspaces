"""Comandos del daemon: start, stop, status, toggle y el tooltip del ícono de
estado del plugin del panel."""
import sys

from ..autostart import daemon_autostart
from ..describe import (describe_actions, describe_auto, describe_icons, describe_wallpaper,
                        status_lines)
from ..i18n import _, ngettext
from ..process import never_started, running_pid, start_daemon, start_first_time, stop_daemon
from ..settings import load_assign, load_features
from .usage import usage_error


def cmd_daemon():
    from ..daemon import run_daemon
    return run_daemon()


def cmd_start(args):
    if args == ["--first-time"]:
        # el plugin del panel, al cargarse: solo si xfspaces recién se instaló
        start_first_time()
        return 0
    if args:
        return usage_error()
    if running_pid():
        print(_("The daemon is already running."))
        return 0
    if start_daemon():
        print(_("Daemon started."))
        return 0
    print(_("Could not start the daemon (try: xfspaces daemon)."), file=sys.stderr)
    return 1


def cmd_stop():
    if not stop_daemon():
        print(_("The daemon is not running."))
        return 0
    print(_("Daemon stopped."))
    return 0


def cmd_status():
    pid = running_pid()
    f = load_features()
    print(_("Daemon: {state}").format(
        state=_("running (pid {pid})").format(pid=pid) if pid else
        _("not started yet (xfspaces start)") if never_started() else _("stopped")))
    print(_("Start with the session: {state}").format(
        state=_("on") if daemon_autostart() else _("off")))
    n = len(load_assign())
    print(ngettext("Application workspaces: {state} ({n} app)",
                   "Application workspaces: {state} ({n} apps)", n).format(
        state=_("on") if f["assign"] else _("off"), n=n))
    print(_("Open where launched: {state}").format(state=_("on") if f["launch"] else _("off")))
    print(_("Bring back windows their application moves: {state}").format(
        state=_("on") if f["launch-keep"] else _("off")))
    print(_("Per-workspace wallpapers: {mode}").format(mode=describe_wallpaper()))
    print(_("Per-workspace desktop icons: {state}").format(state=describe_icons()))
    print(_("Automatic workspaces: {state}").format(state=describe_auto(f)))
    print(_("Remember the active window: {state}").format(
        state=_("on") if f["focus"] else _("off")))
    print(_("Workspace actions: {state}").format(state=describe_actions(f)))
    print(_("Workspace name on screen: {state}").format(
        state=_("on") if f["osd"] else _("off")))
    print(_("Full screen on its own workspace: {state}").format(
        state=_("on") if f["fullscreen"] else _("off")))
    return 0 if pid else 3


def cmd_toggle():
    rc = cmd_stop() if running_pid() else cmd_start([])
    return rc


def cmd_tooltip():
    """El tooltip del indicador de estado del plugin del panel, en texto plano."""
    print("\n".join(status_lines(running_pid() is not None, never_started())))
    return 0
