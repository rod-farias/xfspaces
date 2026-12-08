"""El daemon: reacciona a las ventanas y los workspaces mientras dura la sesión.

Cada característica es una clase de este paquete que recibe el Daemon (la
pantalla, las características activadas y las demás partes) y conecta sus
señales de libwnck al crearse. El orden de creación es el orden en que
reaccionan a una misma señal (por ejemplo, al cambiar de workspace).
"""
import fcntl
import os
import sys
import time

from ..i18n import _
from ..paths import DAEMON_LOCK
from ..process import running_pid
from ..util import log
from ..x11 import wnck_screen


def take_lock(tries=30):
    """El candado del daemon, abierto, o None si otro lo tiene. Se reintenta
    un rato (tries décimas): uno que se reinicia termina de soltarlo un momento
    después de borrar su PID."""
    f = open(DAEMON_LOCK, "w")
    for attempt in range(tries):
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return f
        except OSError:
            if running_pid() or attempt == tries - 1:
                break
            time.sleep(0.1)
    f.close()
    return None


def run_daemon():
    if running_pid():
        log(_("a daemon is already running"))
        return 0
    lock = take_lock()      # se suelta al terminar el proceso
    if lock is None:
        log(_("a daemon is already running"))
        return 0
    if wnck_screen() is None:
        print(_("No X11 screen."), file=sys.stderr)
        return 1
    from .core import Daemon
    return Daemon(os.getpid()).run()
