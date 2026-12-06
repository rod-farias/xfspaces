"""El proceso del daemon: si está corriendo, iniciarlo y detenerlo."""
import os
import signal
import subprocess
import sys
import time

from . import APP
from .paths import PID_FILE, program


def running_pid():
    try:
        with open(PID_FILE) as f:
            pid = int(f.read().strip())
        with open(f"/proc/{pid}/cmdline", "rb") as f:
            cmdline = f.read()
    except (FileNotFoundError, ValueError, ProcessLookupError, PermissionError):
        return None
    if APP.encode() in cmdline and b"daemon" in cmdline:
        return pid
    return None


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
