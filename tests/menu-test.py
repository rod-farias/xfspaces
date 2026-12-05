#!/usr/bin/env python3
"""Prueba el menú del panel con teclado y mouse simulados (XTest).

Usa una configuración aislada y devuelve el puntero a su lugar al terminar.
Uso: menu-test.py carpeta-de-trabajo
"""
import json
import os
import subprocess
import sys
import time

from Xlib import X, XK, display
from Xlib.ext import xtest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = sys.argv[1]
CFG = os.path.join(WORK, "cfg")
os.makedirs(CFG, exist_ok=True)
DESK = os.path.join(WORK, "Escritorio")
os.makedirs(DESK, exist_ok=True)
open(os.path.join(DESK, "uno.txt"), "w").close()
# Escritorio y carpetas de íconos falsos: el menú nunca toca los tuyos.
env = dict(os.environ, XFSPACES_CONFIG=CFG, XFSPACES_STATE=os.path.join(WORK, "state"),
           XFSPACES_PIDFILE=os.path.join(WORK, "x.pid"), XFSPACES_DESKTOP=DESK,
           XFSPACES_DESKTOPS=os.path.join(WORK, "desktops"))
d = display.Display()
root = d.screen().root
start = root.query_pointer()
fails = 0


def key(name, times=1):
    code = d.keysym_to_keycode(XK.string_to_keysym(name))
    for _ in range(times):
        xtest.fake_input(d, X.KeyPress, code)
        xtest.fake_input(d, X.KeyRelease, code)
        d.sync()
        time.sleep(0.12)


def click_here():
    xtest.fake_input(d, X.ButtonPress, 1)
    xtest.fake_input(d, X.ButtonRelease, 1)
    d.sync()


def keyboard_grabbed():
    """¿Otro cliente (el menú) tiene el teclado? Si no, las teclas irían a otra ventana."""
    status = root.grab_keyboard(False, X.GrabModeAsync, X.GrabModeAsync, X.CurrentTime)
    if status == X.GrabSuccess:
        d.ungrab_keyboard(X.CurrentTime)
        d.sync()
        return False
    return True


def open_menu():
    p = subprocess.Popen([sys.executable, os.path.join(ROOT, "xfspaces"), "menu"], env=env,
                         stderr=subprocess.DEVNULL)
    time.sleep(1.5)
    if not keyboard_grabbed():
        p.kill()
        print("  ABORTADO  el menú no tomó el teclado; no envío teclas a otras ventanas")
        sys.exit(2)
    return p


def closed(p, timeout=2.0):
    try:
        p.wait(timeout)
        return True
    except subprocess.TimeoutExpired:
        p.kill()
        return False


def check(desc, ok):
    global fails
    print(f"  {'PASS' if ok else 'FAIL'}  {desc}")
    fails += not ok


def conf(name):
    try:
        return json.load(open(os.path.join(CFG, name)))
    except FileNotFoundError:
        return {}


try:
    p = open_menu(); key("Escape")
    check("Escape cierra el menú", closed(p))

    p = open_menu(); click_here()      # sobre la ventanita de anclaje, fuera del menú
    check("Un clic fuera del menú lo cierra", closed(p))

    # Elementos activables, en orden: Reanudar, Activado, Aplicaciones recordadas
    # (ventanas fijas), Activado, Abrir donde se lanzó, Aplicaciones (workspace
    # de cada aplicación), Desactivado, Por workspace, Intercalado, Solo el
    # workspace visible.
    p = open_menu(); key("Down", 8); key("Return")
    check("Elegir 'Por workspace' cierra el menú", closed(p))
    check("…y activa los fondos en modo por workspace",
          conf("features.json").get("wallpaper") is True
          and conf("wallpaper.json").get("mode") == "per-workspace")

    p = open_menu(); key("Down", 2); key("Return")
    closed(p)
    check("Desmarcar 'Activado' desactiva las ventanas fijas",
          conf("features.json").get("sticky") is False)

    # Workspace de cada aplicación: olvidar una desde su submenú, y desactivarlo.
    with open(os.path.join(CFG, "assign.json"), "w") as f:
        json.dump({"gimp": {"name": "GIMP", "workspace": 0}}, f)
    p = open_menu(); key("Down", 6); key("Right"); key("Return")
    closed(p)
    check("Olvidar una aplicación de 'Workspace de cada aplicación'", conf("assign.json") == {})

    p = open_menu(); key("Down", 4); key("Return")
    closed(p)
    check("Desmarcar 'Activado' desactiva el workspace de cada aplicación",
          conf("features.json").get("assign") is False)

    p = open_menu(); key("Down", 5); key("Return")
    closed(p)
    check("Desmarcar 'Abrir donde se lanzó' lo desactiva",
          conf("features.json").get("launch") is False)

    # Submenú "Workspaces fijos": tras los 4 modos viene ese submenú (sensible ahora).
    p = open_menu(); key("Down", 11); key("Right"); key("Return")
    closed(p)
    check("Marcar el primer workspace como fijo", conf("wallpaper.json").get("fixed") == [0])

    p = open_menu(); key("Down", 7); key("Return")
    closed(p)
    check("Elegir 'Desactivado' apaga los fondos", conf("features.json").get("wallpaper") is False)

    # Con los fondos desactivados, sus submenús no son seleccionables: el 11º es
    # "Activado" de los íconos y el 12º, "Comunes a todos los workspaces".
    p = open_menu(); key("Down", 11); key("Return")
    closed(p)
    check("Marcar 'Activado' activa los íconos por workspace",
          conf("features.json").get("icons") is True)

    p = open_menu(); key("Down", 12); key("Right"); key("Return")
    closed(p)
    check("Marcar un archivo como común a todos", conf("icons.json").get("shared") == ["uno.txt"])

    p = open_menu(); key("Down", 11); key("Return")
    closed(p)
    check("Desmarcar 'Activado' desactiva los íconos", conf("features.json").get("icons") is False)
finally:
    root.warp_pointer(start.root_x, start.root_y)
    d.sync()
sys.exit(1 if fails else 0)
