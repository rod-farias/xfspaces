#!/usr/bin/env python3
"""Prueba el workspace de cada aplicación con un daemon aislado y ventanas propias.

- Una aplicación con workspace: su primera ventana va ahí; la segunda se queda
  donde se abre (o también va, sin "solo la primera ventana").
- Si después vuelve al workspace activo (xfwm4 la trae cuando la aplicación
  pide el foco), se la devuelve a su workspace; movida a otro, se queda.
  Con «devolver las ventanas que su aplicación mueve», si se mueve a otro en
  sus primeros segundos, también vuelve (el resto de la prueba va sin esa
  opción, que prueba test-launch.py).
- Una aplicación siempre visible: todas sus ventanas nuevas quedan fijas.
- Marcar "siempre visible" en una ventana no agrega su aplicación a la lista.
- Las ventanas fijas recordadas de antes (sticky.json) pasan a la lista.
- Reglas por título: una ventana cuyo título cumple una va a su workspace,
  antes que la regla de la aplicación, también si el título cambia después
  de abrirse (como al cargar una página), pero no pasado el plazo. Y la
  línea de comandos: --title, list y forget.

No cambia de workspace ni mueve otras ventanas (lo comprueba). Tu daemon se
pausa durante la prueba (también reacciona a las ventanas de prueba) y vuelve
a iniciarse al final.
Uso: test-assign.py carpeta-de-trabajo
"""
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Wnck", "3.0")
from gi.repository import Gtk, Wnck  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = sys.argv[1] if len(sys.argv) > 1 else tempfile.mkdtemp(prefix="xfspaces-assign-")
CFG = os.path.join(WORK, "cfg")
os.makedirs(CFG, exist_ok=True)
os.makedirs(os.path.join(WORK, "Escritorio"), exist_ok=True)
env = dict(os.environ, XFSPACES_CONFIG=CFG, XFSPACES_STATE=os.path.join(WORK, "state"),
           XFSPACES_PIDFILE=os.path.join(WORK, "x.pid"),
           XFSPACES_DESKTOP=os.path.join(WORK, "Escritorio"),
           XFSPACES_DESKTOPS=os.path.join(WORK, "desktops"),
           XFSPACES_DATA=os.path.join(WORK, "data"))
XFSPACES = [sys.executable, os.path.join(ROOT, "bin", "xfspaces")]


def pump(seconds):
    end = time.time() + seconds
    while time.time() < end:
        while Gtk.events_pending():
            Gtk.main_iteration()
        time.sleep(0.02)


screen = Wnck.Screen.get_default()
screen.force_update()
fails = 0


def check(desc, ok):
    global fails
    print(f"  {'PASS' if ok else 'FAIL'}  {desc}")
    fails += not ok


def where():
    screen.force_update()
    return {w.get_xid(): (w.get_workspace().get_name() if w.get_workspace() else None)
            for w in screen.get_windows()}


def features(**values):
    with open(os.path.join(CFG, "features.json"), "w") as f:
        json.dump({"launch-keep": False, **values}, f)


def assign(*args):
    subprocess.run(XFSPACES + ["assign", *args], env=env, stdout=subprocess.DEVNULL, check=True)


def rules():
    try:
        return json.load(open(os.path.join(CFG, "assign.json")))
    except FileNotFoundError:
        return {}


opened = []


def open_window(cls, title=None, instance=None):
    """Una ventana de la clase cls (y la instancia, si no es la misma);
    devuelve su WnckWindow."""
    w = Gtk.Window(title=title or f"xfspaces-{cls}")
    w.set_wmclass(instance or cls, cls.capitalize())
    w.set_default_size(200, 100)
    w.show_all()
    opened.append(w)
    pump(1.2)
    xid = w.get_window().get_xid()
    screen.force_update()
    return next(x for x in screen.get_windows() if x.get_xid() == xid)


def retitle(win, title):
    """Cambia el título de la ventana (como un navegador al cargar la página)."""
    for w in opened:
        if w.get_window() and w.get_window().get_xid() == win.get_xid():
            w.set_title(title)
    pump(1.0)


def close_all():
    for w in opened:
        w.destroy()
    opened.clear()
    pump(0.5)


def daemon():
    p = subprocess.Popen(XFSPACES + ["daemon"], env=env, stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL)
    pump(2.0)
    return p


start = screen.get_active_workspace()
target = next(w for w in screen.get_workspaces() if w != start)
before = where()

# Lo de antes: una ventana fija recordada, que debe pasar a la lista.
with open(os.path.join(CFG, "sticky.json"), "w") as f:
    json.dump({"vieja": "Vieja"}, f)
features(assign=True, **{"assign-first-only": True})
# cortada con SIGTERM (timeout), la limpieza corre igual y tu daemon vuelve
signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))
real = [k for k in os.environ if k.startswith("XFSPACES_")] == [] and shutil.which("xfspaces")
real_env = {k: v for k, v in os.environ.items() if not k.startswith("XFSPACES_")}
was_running = real and subprocess.run([real, "status"], env=real_env,
                                      capture_output=True).returncode == 0
if was_running:
    subprocess.run([real, "stop"], env=real_env, capture_output=True)
p = daemon()
try:
    check("Las ventanas fijas de antes pasan a la lista como siempre visibles",
          rules().get("vieja", {}).get("workspace") == "sticky"
          and os.path.exists(os.path.join(CFG, "sticky.json.migrado"))
          and not os.path.exists(os.path.join(CFG, "sticky.json")))

    assign("Xfspaces-ws", str(target.get_number() + 1))
    one, two = open_window("xfspaces-ws"), open_window("xfspaces-ws")
    check(f"La primera ventana va a {target.get_name()}", one.get_workspace() == target)
    check(f"La segunda se queda en {start.get_name()}", two.get_workspace() == start)
    close_all()

    # xfwm4 con "traer la ventana al workspace actual": la aplicación pide el
    # foco al terminar de cargar y su ventana vuelve al workspace activo.
    one = open_window("xfspaces-ws")
    one.move_to_workspace(start)
    pump(1.0)
    check(f"Si vuelve al workspace activo, se la devuelve a {target.get_name()}",
          one.get_workspace() == target)
    third = next((w for w in screen.get_workspaces() if w not in (start, target)), None)
    if third is not None:
        one.move_to_workspace(third)
        pump(1.0)
        check(f"Movida a otro workspace ({third.get_name()}), se queda",
              one.get_workspace() == third)
        close_all()
        # la aplicación la mueve sola a otro workspace justo al abrirla
        features(assign=True, **{"assign-first-only": True, "launch-keep": True})
        pump(0.5)
        one = open_window("xfspaces-ws")
        one.move_to_workspace(third)
        pump(1.0)
        check(f"Con «devolver», si su aplicación la mueve a {third.get_name()}, vuelve a "
              f"{target.get_name()}", one.get_workspace() == target)
        features(assign=True, **{"assign-first-only": True})
        pump(0.5)
    close_all()

    features(assign=True, **{"assign-first-only": False})
    pump(0.5)
    one, two = open_window("xfspaces-ws"), open_window("xfspaces-ws")
    check("Sin «solo la primera ventana», las dos van a su workspace",
          one.get_workspace() == target and two.get_workspace() == target)
    close_all()
    features(assign=True, **{"assign-first-only": True})
    pump(0.5)

    assign("Xfspaces-fija", "siempre")
    one, two = open_window("xfspaces-fija"), open_window("xfspaces-fija")
    pump(0.5)
    check("Una aplicación siempre visible abre todas sus ventanas fijas",
          one.is_sticky() and two.is_sticky())
    close_all()

    other = open_window("xfspaces-libre")
    other.stick()
    pump(1.0)
    other.unstick()
    pump(0.5)
    check("Marcar «siempre visible» en una ventana no la agrega a la lista",
          "xfspaces-libre" not in rules())
    close_all()

    # Reglas por título
    assign("Xfspaces-web", str(target.get_number() + 1), "--title", "Correo")
    r = rules().get("xfspaces-web|correo", {})
    check("--title guarda una regla con la clase y el título",
          r.get("class") == "xfspaces-web" and r.get("title") == "Correo"
          and "xfspaces-web" not in rules())
    one = open_window("xfspaces-web", "Correo — Bandeja de entrada")
    check(f"Una ventana con ese título va a {target.get_name()}", one.get_workspace() == target)
    close_all()
    one = open_window("xfspaces-web", "Otra página")
    check("Con otro título (y sin regla de la aplicación) se queda", one.get_workspace() == start)
    close_all()
    one = open_window("xfspaces-web", "Cargando…")
    check("Mientras carga, se queda donde se abre", one.get_workspace() == start)
    retitle(one, "Correo — Bandeja de entrada")
    check("Cuando su título pasa a cumplir la regla, va a su workspace",
          one.get_workspace() == target)
    close_all()

    # la de la aplicación y una por título que la deja siempre visible
    assign("Xfspaces-web", str(target.get_number() + 1))
    assign("Xfspaces-web", "siempre", "--title", "Música")
    one = open_window("xfspaces-web", "Música — reproductor")
    pump(0.5)
    check("La regla por título va antes que la de la aplicación", one.is_sticky())
    close_all()
    one = open_window("xfspaces-web", "Cargando…")
    check("Sin ese título, la regla de la aplicación", one.get_workspace() == target
          and not one.is_sticky())
    retitle(one, "Música — reproductor")
    check("…y si después cumple la del título, queda siempre visible", one.is_sticky())
    close_all()
    one = open_window("xfspaces-web", "Música — reproductor")
    pump(0.5)
    two = open_window("xfspaces-web", "Cargando…")
    check("Siempre visible no cuenta como primera ventana de la aplicación",
          two.get_workspace() == target)
    close_all()

    # una aplicación web de Chromium: su propia instancia bajo la clase del navegador
    assign("crx_xfspacesprueba", str(target.get_number() + 1))
    web = open_window("xfspaces-navegador", "Una app web", instance="crx_xfspacesprueba")
    browser = open_window("xfspaces-navegador", "El navegador")
    check("Una regla con la instancia de la ventana (crx_…) la reconoce",
          web.get_workspace() == target and browser.get_workspace() == start)
    close_all()

    # el plazo: un título que llega tarde no mueve la ventana
    subprocess.run(XFSPACES + ["assign", "forget", "Xfspaces-web"], env=env,
                   stdout=subprocess.DEVNULL)
    check("forget sin --title olvida solo la regla de la aplicación",
          "xfspaces-web" not in rules() and "xfspaces-web|música" in rules()
          and "xfspaces-web|correo" in rules())
    one = open_window("xfspaces-web", "Cargando…")
    pump(16)
    retitle(one, "Correo — tarde")
    check("Pasado el plazo, un título nuevo ya no la mueve", one.get_workspace() == start)
    close_all()
    out = subprocess.run(XFSPACES + ["assign", "list"], env=dict(env, LANGUAGE="en"),
                         capture_output=True, text=True).stdout
    check("assign list muestra el título", "Xfspaces-web, title «Correo»" in out)
    subprocess.run(XFSPACES + ["assign", "forget", "Xfspaces-web", "--title", "correo"],
                   env=env, stdout=subprocess.DEVNULL)
    check("forget --title olvida solo esa regla",
          "xfspaces-web|correo" not in rules() and "xfspaces-web|música" in rules())
    bad = subprocess.run(XFSPACES + ["assign", "Xfspaces-web", "1", "--title", " "], env=env,
                         capture_output=True, text=True)
    check("Un título vacío es un error", bad.returncode != 0)

    features(assign=False, **{"assign-first-only": True})
    pump(0.5)
    one = open_window("xfspaces-ws")
    check("Desactivado, la ventana se queda donde se abre", one.get_workspace() == start)
    close_all()
finally:
    close_all()
    p.terminate()
    p.wait(5)
    after = where()
    moved = {hex(k): (before[k], after.get(k)) for k in before if after.get(k) != before[k]}
    check("Ninguna otra ventana cambió de workspace", not moved)
    screen.force_update()
    check("El workspace activo no cambió", screen.get_active_workspace() == start)
    if was_running:
        subprocess.run([real, "start"], env=real_env, capture_output=True)
        pump(0.3)
        check("Tu daemon volvió a iniciarse", subprocess.run(
            [real, "status"], env=real_env, capture_output=True).returncode == 0)
sys.exit(1 if fails else 0)
