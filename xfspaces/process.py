"""El proceso del daemon: si está corriendo, iniciarlo y detenerlo."""
import os
import signal
import subprocess
import sys
import time

from . import APP
from .paths import PID_FILE, TRAY_PID_FILE, program


def _running(pid_file, command):
    """El PID anotado en pid_file, si es un "xfspaces <command>" que sigue
    corriendo (no otro proceso que heredó el número)."""
    try:
        with open(pid_file) as f:
            pid = int(f.read().strip())
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            args = f.read().split(b"\0")
    except (OSError, ValueError):
        return None
    if any(APP.encode() in a for a in args) and command.encode() in args:
        return pid
    return None


def running_pid():
    """El PID del daemon, si está corriendo."""
    return _running(PID_FILE, "daemon")


def running_tray_pid():
    """El PID del ícono de la bandeja de estado, si está corriendo."""
    return _running(TRAY_PID_FILE, "tray")


def start_daemon():
    """Inicia el daemon en segundo plano. ¿Arrancó?"""
    subprocess.Popen([sys.executable, program(), "daemon"],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                     stderr=subprocess.DEVNULL, start_new_session=True)
    for _attempt in range(30):
        time.sleep(0.1)
        if running_pid():
            return True
    return False


def stop_daemon(tries=30):
    """Detiene el daemon y espera (un máximo de tries décimas) a que termine.
    ¿Estaba corriendo?"""
    pid = running_pid()
    if not pid:
        return False
    os.kill(pid, signal.SIGTERM)
    for _attempt in range(tries):
        time.sleep(0.1)
        if not running_pid():
            break
    return True
