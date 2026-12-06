"""El daemon: reacciona a las ventanas y los workspaces mientras dura la sesión.

Cada característica es una clase de este paquete que recibe el Daemon (la
pantalla, las características activadas y las demás partes) y conecta sus
señales de libwnck al crearse. El orden de creación es el orden en que
reaccionan a una misma señal (por ejemplo, al cambiar de workspace).
"""
import os
import sys

from ..i18n import _
from ..process import running_pid
from ..util import log
from ..x11 import gi_init


def run_daemon():
    if running_pid():
        log(_("a daemon is already running"))
        return 0
    gi_init()
    from gi.repository import Wnck
    if Wnck.Screen.get_default() is None:
        print(_("No X11 screen."), file=sys.stderr)
        return 1
    from .core import Daemon
    return Daemon(os.getpid()).run()
