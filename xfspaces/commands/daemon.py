"""Comandos del daemon: start, stop, status, toggle y lo que muestran el
plugin del panel y Generic Monitor."""
import sys

from ..describe import (describe_actions, describe_auto, describe_icons, describe_wallpaper,
                        status_lines)
from ..i18n import _, ngettext
from ..panel import ICON, OPACITY_OFF, OPACITY_ON, refresh_genmon
from ..paths import program
from ..process import running_pid, start_daemon, stop_daemon
from ..settings import load_assign, load_features


def cmd_daemon():
    from ..daemon import run_daemon
    return run_daemon()


def cmd_start():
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
        state=_("running (pid {pid})").format(pid=pid) if pid else _("stopped")))
    n = len(load_assign())
    print(ngettext("Application workspaces: {state} ({n} app)",
                   "Application workspaces: {state} ({n} apps)", n).format(
        state=_("on") if f["assign"] else _("off"), n=n))
    print(_("Open where launched: {state}").format(state=_("on") if f["launch"] else _("off")))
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
    rc = cmd_stop() if running_pid() else cmd_start()
    refresh_genmon()
    return rc


def cmd_tooltip():
    """El tooltip del indicador de estado del plugin del panel, en texto plano."""
    print("\n".join(status_lines(running_pid() is not None)))
    return 0


def cmd_genmon():
    from xml.sax.saxutils import escape

    active = running_pid() is not None
    lines = status_lines(active)
    print(f"<icon>{ICON}</icon>")
    print("<css>#genmon_imagebutton, .genmon_imagebutton, #genmon_image, .genmon_image "
          f"{{ opacity: {OPACITY_ON if active else OPACITY_OFF}; }}</css>")
    print(f"<iconclick>{escape(program())} menu</iconclick>")
    print(f"<tool>{escape(chr(10).join(lines))}</tool>")
    return 0
