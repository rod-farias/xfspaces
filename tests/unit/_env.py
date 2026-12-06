"""Lo común a las pruebas sin escritorio: el código fuente en sys.path y una
configuración aislada (en una carpeta temporal) antes de importar xfspaces,
que lee las variables XFSPACES_* al importarse. Así nunca tocan la tuya."""
import atexit
import json
import os
import shutil
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PROG = os.path.join(ROOT, "bin", "xfspaces")
if "XFSPACES_UNIT_WORK" not in os.environ:
    os.environ["XFSPACES_UNIT_WORK"] = tempfile.mkdtemp(prefix="xfspaces-unit-")
    atexit.register(shutil.rmtree, os.environ["XFSPACES_UNIT_WORK"], True)
WORK = os.environ["XFSPACES_UNIT_WORK"]
CFG = os.path.join(WORK, "cfg")
ENV = {
    "XFSPACES_CONFIG": CFG,
    "XFSPACES_STATE": os.path.join(WORK, "state"),
    "XFSPACES_DATA": os.path.join(WORK, "data"),
    "XFSPACES_PIDFILE": os.path.join(WORK, "run", "xfspaces.pid"),
    "XFSPACES_AUTOSTART": os.path.join(WORK, "autostart"),
    "XFSPACES_DESKTOP": os.path.join(WORK, "Escritorio"),
    "XFSPACES_DESKTOPS": os.path.join(WORK, "desktops"),
    "XFSPACES_CHANNEL": "xfspaces-unit-test-desktop",
    "XFSPACES_SHORTCUTS_CHANNEL": "xfspaces-unit-test-shortcuts",
    "LANGUAGE": "en", "LC_ALL": "C.UTF-8",
}
os.environ.update(ENV)
os.makedirs(os.path.join(WORK, "run"), exist_ok=True)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)
from xfspaces.x11 import gi_init  # noqa: E402

gi_init()       # las versiones de las bibliotecas, como el programa
# los nombres de los workspaces, como los publica el daemon (sin X no hay otros)
NAMES = ["CASA", "TRABAJO", "OCIO"]
NAMES_FILE = os.path.join(WORK, "run", "xfspaces-workspaces.json")


def reset():
    """Configuración vacía, con los nombres de los workspaces."""
    for d in (CFG, ENV["XFSPACES_STATE"], ENV["XFSPACES_AUTOSTART"]):
        shutil.rmtree(d, ignore_errors=True)
    os.makedirs(CFG)
    with open(NAMES_FILE, "w") as f:
        json.dump({"names": NAMES}, f)


def write(name, data):
    path = os.path.join(CFG, name)
    with open(path, "w", encoding="utf-8") as f:
        f.write(data if isinstance(data, str) else json.dumps(data))
    return path


def read(name):
    with open(os.path.join(CFG, name), encoding="utf-8") as f:
        return json.load(f)
