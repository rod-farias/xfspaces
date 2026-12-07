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


def menu_rect(p):
    """El rectángulo del menú abierto por el proceso p: su ventana visible más
    grande (la otra es la ventanita de 1×1 donde se ancla)."""
    pid_atom = d.intern_atom("_NET_WM_PID")
    best = None
    for w in root.query_tree().children:
        try:
            if w.get_attributes().map_state != X.IsViewable:
                continue
            prop = w.get_full_property(pid_atom, X.AnyPropertyType)
            if not prop or prop.value[0] != p.pid:
                continue
            g = w.get_geometry()
        except Exception:
            continue
        if best is None or g.width * g.height > best[2] * best[3]:
            best = (g.x, g.y, g.width, g.height)
    return best


def click_outside(p):
    """Un clic fuera del menú (a su izquierda o a su derecha, donde haya lugar),
    no sobre la ventanita de anclaje, que es del mismo proceso."""
    rect = menu_rect(p)
    if rect is None:
        return
    x, y, w, h = rect
    sw = d.screen().width_in_pixels
    cx = x - 40 if x >= 40 else min(x + w + 40, sw - 1)
    xtest.fake_input(d, X.MotionNotify, x=cx, y=y + h // 2)
    d.sync()
    time.sleep(0.1)
    click_here()


def keyboard_grabbed():
    """¿Otro cliente (el menú) tiene el teclado? Si no, las teclas irían a otra ventana."""
    status = root.grab_keyboard(False, X.GrabModeAsync, X.GrabModeAsync, X.CurrentTime)
    if status == X.GrabSuccess:
        d.ungrab_keyboard(X.CurrentTime)
        d.sync()
        return False
    return True


def open_menu():
    """Abre el menú y espera a que esté en pantalla y tenga el teclado (con
    el sistema ocupado tarda más): si no lo logra, no envía teclas, que
    irían a otra ventana."""
    p = subprocess.Popen([sys.executable, os.path.join(ROOT, "bin", "xfspaces"), "menu"], env=env,
                         stderr=subprocess.DEVNULL)
    end = time.time() + 15
    while time.time() < end and p.poll() is None and menu_rect(p) is None:
        time.sleep(0.2)
    # ya en pantalla: el teclado lo toma enseguida (no se prueba seguido, que
    # tomarlo un momento para ver si está libre le haría fallar el suyo)
    for _attempt in range(10):
        time.sleep(0.4)
        if p.poll() is None and menu_rect(p) is not None and keyboard_grabbed():
            time.sleep(0.2)
            return p
    p.kill()
    print("  ABORTADO  el menú no apareció o no tomó el teclado; no envío teclas a otras "
          "ventanas")
    sys.exit(2)


def closed(p, timeout=6.0):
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

    p = open_menu(); click_outside(p)
    check("Un clic fuera del menú lo cierra", closed(p))
    root.warp_pointer(start.root_x, start.root_y)
    d.sync()

    # Las casillas, contadas desde abajo (lo de arriba depende de cuántos
    # workspaces hay y de lo guardado): Propiedades, Atajos, Acciones, Fondos,
    # Íconos, Workspaces automáticos y Workspace de cada aplicación.
    p = open_menu(); key("Up", 7); key("Return")
    check("Desmarcar 'Workspace de cada aplicación' cierra el menú", closed(p))
    check("…y lo desactiva", conf("features.json").get("assign") is False)

    p = open_menu(); key("Up", 6); key("Return")
    closed(p)
    check("Marcar 'Workspaces automáticos' los activa", conf("features.json").get("auto") is True)

    p = open_menu(); key("Up", 5); key("Return")
    closed(p)
    check("Marcar 'Íconos por workspace' los activa",
          conf("features.json").get("icons") is True)

    p = open_menu(); key("Up", 5); key("Return")
    closed(p)
    check("Desmarcarlo los desactiva", conf("features.json").get("icons") is False)

    p = open_menu(); key("Up", 4); key("Return")
    closed(p)
    check("Marcar 'Fondos por workspace' los activa en modo por workspace",
          conf("features.json").get("wallpaper") is True
          and conf("wallpaper.json").get("mode") == "per-workspace")

    p = open_menu(); key("Up", 4); key("Return")
    closed(p)
    check("Desmarcarlo apaga los fondos", conf("features.json").get("wallpaper") is False)

    p = open_menu(); key("Up", 3); key("Return")
    closed(p)
    check("Desmarcar 'Acciones por workspace' las desactiva",
          conf("features.json").get("actions") is False)
finally:
    root.warp_pointer(start.root_x, start.root_y)
    d.sync()
sys.exit(1 if fails else 0)
