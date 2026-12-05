#!/usr/bin/env python3
"""Prueba los íconos por workspace sobre un escritorio falso (no toca el tuyo).

Parte 1: la clase DesktopIcons directamente (mover, abiertos, comunes,
         interrupciones, desactivar, protecciones).
Parte 2: el daemon completo, con el workspace activo simulado en un archivo.
Uso: tests/test-icons.py [carpeta-de-trabajo]
"""
import hashlib
import importlib.machinery
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix="xfspaces-icons-")
DESK, STORE, CFG = (os.path.join(WORK, d) for d in ("Escritorio", "desktops", "cfg"))
os.environ.update(XFSPACES_DESKTOP=DESK, XFSPACES_DESKTOPS=STORE, XFSPACES_CONFIG=CFG,
                  XFSPACES_STATE=os.path.join(WORK, "state"),
                  XFSPACES_PIDFILE=os.path.join(WORK, "xfspaces.pid"))

loader = importlib.machinery.SourceFileLoader("xfspaces", os.path.join(ROOT, "xfspaces"))
spec = importlib.util.spec_from_loader("xfspaces", loader)
xf = importlib.util.module_from_spec(spec)
loader.exec_module(xf)
xf.log = lambda msg: LOG.append(msg)
LOG = []
fails = 0


def check(desc, ok):
    global fails
    print(f"  {'PASS' if ok else 'FAIL'}  {desc}")
    fails += not ok


def write(folder, name, text=None):
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, name), "w") as f:
        f.write(text if text is not None else name)


def desk():
    return sorted(os.listdir(DESK))


def stored(n):
    return sorted(os.listdir(os.path.join(STORE, str(n)))) if os.path.isdir(
        os.path.join(STORE, str(n))) else []


def fingerprint(*folders):
    """Todos los archivos (contenido incluido) bajo las carpetas, sin importar dónde."""
    out = []
    for folder in folders:
        for dirpath, _dirs, files in os.walk(folder):
            for f in files:
                p = os.path.join(dirpath, f)
                if f == "state.json" or os.path.islink(p):
                    continue
                out.append(hashlib.sha1(open(p, "rb").read()).hexdigest())
    return sorted(out)


def reset():
    subprocess.run(["rm", "-rf", DESK, STORE, CFG])
    os.makedirs(DESK)


# ---------------------------------------------------------------- parte 1
print("== Parte 1: DesktopIcons")
reset()
write(DESK, "informe.odt")
write(DESK, "Socofin.desktop")
write(DESK, ".oculto")
os.makedirs(os.path.join(DESK, "proyecto", "sub"))
write(os.path.join(DESK, "proyecto", "sub"), "dato.txt")
os.symlink("/no/existe", os.path.join(DESK, "enlace-roto"))
before = fingerprint(DESK)

icons = xf.DesktopIcons()
check("Se puede activar sobre el escritorio falso", icons.problem() is None)
icons.enable(0)
check("Al activar en ws0, el escritorio no cambia",
      desk() == [".oculto", "Socofin.desktop", "enlace-roto", "informe.odt", "proyecto"])

icons.switch(1)
check("Al pasar a ws1, el escritorio queda vacío (salvo los ocultos)", desk() == [".oculto"])
check("…y los íconos de ws0 quedan en la carpeta 1 (carpetas y enlaces incluidos)",
      stored(1) == ["Socofin.desktop", "enlace-roto", "informe.odt", "proyecto"])

write(DESK, "solo-trabajo.txt")
write(DESK, "informe.odt", "versión de TRABAJO")
icons.switch(0)
check("Al volver a ws0, vuelven sus íconos",
      desk() == [".oculto", "Socofin.desktop", "enlace-roto", "informe.odt", "proyecto"])
check("…con su propio contenido (mismo nombre en ws1 no se mezcla)",
      open(os.path.join(DESK, "informe.odt")).read() == "informe.odt")
check("…y los de ws1 quedan en la carpeta 2", stored(2) == ["informe.odt", "solo-trabajo.txt"])

for _ in range(20):
    icons.switch(1)
    icons.switch(0)
check("Tras 40 cambios no se perdió ni se duplicó ningún archivo",
      fingerprint(DESK, STORE) == sorted(before + fingerprint(os.path.join(STORE, "2"))))

# Archivo abierto
holder = subprocess.Popen([sys.executable, "-c",
                           "import sys,time; f=open(sys.argv[1]); time.sleep(30)",
                           os.path.join(DESK, "informe.odt")])
time.sleep(0.3)
icons.switch(1)
check("Un archivo abierto no se mueve al cambiar de workspace", "informe.odt" in desk()
      and open(os.path.join(DESK, "informe.odt")).read() == "informe.odt")
check("…y el de igual nombre de ws1 llega con otro nombre, sin pisarlo",
      "informe (2).odt" in desk())
icons.switch(0)
check("Volviendo a ws0, el archivo abierto sigue ahí", "informe.odt" in desk())
holder.kill()
holder.wait()
icons.switch(1)
icons.switch(0)
check("Cerrado, vuelve a ser de ws0 (no se fue a ws1)", "informe.odt" in desk()
      and open(os.path.join(DESK, "informe.odt")).read() == "informe.odt")

# Abierto en ws0, se cambia a ws1, se cierra en ws1, se cambia a ws0... y a ws1 otra vez
holder = subprocess.Popen([sys.executable, "-c",
                           "import sys,time; f=open(sys.argv[1]); time.sleep(30)",
                           os.path.join(DESK, "Socofin.desktop")])
time.sleep(0.3)
icons.switch(1)
holder.kill()
holder.wait()
icons.switch(0)
check("Abierto en ws0 y cerrado estando en ws1: vuelve a ws0", "Socofin.desktop" in desk()
      and "Socofin.desktop" not in stored(2))

# Comunes
xf.save_icons({"shared": ["Socofin.desktop"]})
icons.switch(1)
check("Un ícono común se ve en todos los workspaces", "Socofin.desktop" in desk())
xf.save_icons({"shared": []})
icons.switch(0)

# Interrupción: el estado dice "a medias" (fase 1) con la mitad ya movida
state = json.load(open(os.path.join(STORE, "state.json")))
check("El estado se guarda en disco", state["owner"] == 0 and state["moving"] is None)
xf.move_noreplace(os.path.join(DESK, "proyecto"), os.path.join(STORE, "1", "proyecto"))
state["moving"] = {"from": 0, "to": 1, "phase": 1}
json.dump(state, open(os.path.join(STORE, "state.json"), "w"))
icons2 = xf.DesktopIcons()
icons2.enable(1)
check("Un cambio interrumpido se completa al arrancar",
      "proyecto" in stored(1) and "solo-trabajo.txt" in desk() and "informe.odt" in stored(1))
icons2.switch(0)
icons = icons2

# Workspace que ya no existe
write(os.path.join(STORE, "5"), "huerfano.txt")
icons.adopt_orphans(2)
check("Los íconos de un workspace eliminado pasan al escritorio", "huerfano.txt" in desk())
os.remove(os.path.join(DESK, "huerfano.txt"))

# move_noreplace nunca pisa
write(WORK, "a.txt", "A")
write(WORK, "b.txt", "B")
try:
    xf.move_noreplace(os.path.join(WORK, "a.txt"), os.path.join(WORK, "b.txt"))
    pisado = True
except FileExistsError:
    pisado = False
check("move_noreplace no pisa un archivo existente",
      not pisado and open(os.path.join(WORK, "b.txt")).read() == "B")

# Desactivar
icons.disable()
check("Al desactivar, todos los íconos vuelven al escritorio",
      sorted(n for n in desk() if not n.startswith(".")) == [
          "Socofin.desktop", "enlace-roto", "informe (2).odt", "informe.odt", "proyecto",
          "solo-trabajo.txt"])
check("…sin perder ningún archivo", fingerprint(DESK) == sorted(
    before + [hashlib.sha1(b"versi\xc3\xb3n de TRABAJO").hexdigest(),
              hashlib.sha1(b"solo-trabajo.txt").hexdigest()]))
check("…y las carpetas de los workspaces se borran", stored(1) == [] and stored(2) == [])
check("…y el estado queda limpio", not xf.DesktopIcons().in_use())

# Protecciones
home_icons = xf.DesktopIcons(desktop=os.path.expanduser("~"))
check("Se niega si el escritorio es la carpeta personal", home_icons.problem() is not None)
check("Se niega si el escritorio no existe",
      xf.DesktopIcons(desktop=os.path.join(WORK, "no-existe")).problem() is not None)
inside = xf.DesktopIcons(store=os.path.join(DESK, "guardados"))
check("Se niega si la carpeta de guardado está dentro del escritorio",
      inside.problem() is not None)
if os.path.isdir("/dev/shm") and os.stat("/dev/shm").st_dev != os.stat(WORK).st_dev:
    other = xf.DesktopIcons(store=tempfile.mkdtemp(dir="/dev/shm"))
    check("Se niega si la carpeta de guardado está en otro disco", other.problem() is not None)
    os.rmdir(other.store)

# ---------------------------------------------------------------- parte 2
print("== Parte 2: el daemon")
reset()
write(DESK, "casa.txt")
ACTIVE = os.path.join(WORK, "active")
with open(ACTIVE, "w") as f:
    f.write("0")
env = dict(os.environ, XFSPACES_FAKE_ACTIVE=ACTIVE)
BIN = [sys.executable, os.path.join(ROOT, "xfspaces")]
xf.write_json(os.path.join(CFG, "features.json"),
              {"assign": False, "launch": False, "wallpaper": False, "icons": False})
daemon = subprocess.Popen(BIN + ["daemon"], env=env,
                          stderr=open(os.path.join(WORK, "daemon.log"), "w"))
time.sleep(1.5)


def set_active(n):
    with open(ACTIVE + ".tmp", "w") as f:
        f.write(str(n))
    os.replace(ACTIVE + ".tmp", ACTIVE)
    time.sleep(0.6)


def run(*args):
    return subprocess.run(BIN + list(args), env=env, capture_output=True, text=True)


try:
    set_active(1)
    check("Desactivado, cambiar de workspace no mueve nada", desk() == ["casa.txt"])
    set_active(0)
    run("icons", "on")
    time.sleep(0.6)
    check("'xfspaces icons on' lo activa en vivo", xf.DesktopIcons().in_use())
    set_active(1)
    check("Con el daemon, cambiar a ws1 guarda los íconos de ws0",
          desk() == [] and stored(1) == ["casa.txt"])
    write(DESK, "trabajo.txt")
    set_active(0)
    check("…y volver a ws0 los trae", desk() == ["casa.txt"] and stored(2) == ["trabajo.txt"])
    r = run("icons", "share", "casa.txt")
    set_active(1)
    check("'xfspaces icons share' deja un ícono en todos", r.returncode == 0
          and desk() == ["casa.txt", "trabajo.txt"])
    run("icons", "unshare", "casa.txt")
    r = run("icons", "share", "no-existe.txt")
    check("'share' de algo que no está en el escritorio da error", r.returncode == 1)
    r = run("icons", "off")
    check("'xfspaces icons off' junta todo en el escritorio (con el daemon)",
          r.returncode == 0 and desk() == ["casa.txt", "trabajo.txt"]
          and not xf.DesktopIcons().in_use())
    run("icons", "on")
    time.sleep(0.6)
    set_active(0)
    check("Reactivado en ws1, los íconos actuales quedan en ws1",
          desk() == [] and stored(2) == ["casa.txt", "trabajo.txt"])
finally:
    daemon.terminate()
    daemon.wait()

r = run("icons", "off")
check("'xfspaces icons off' sin daemon también junta todo",
      r.returncode == 0 and desk() == ["casa.txt", "trabajo.txt"])
r = run("icons", "bogus")
check("Un subcomando desconocido da error", r.returncode == 2)

print("== Resultado: " + ("todo PASS" if not fails else f"{fails} FAIL (registro: {WORK})"))
sys.exit(1 if fails else 0)
