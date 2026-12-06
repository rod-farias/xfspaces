#!/usr/bin/env python3
"""Prueba la lista de Propiedades → Workspaces (Tus workspaces) en el
escritorio real: agrega tres workspaces al final (A, B, C) y, desde la lista,
cambia un nombre, sube uno, agrega uno, lo quita y reordena; con los
workspaces automáticos, mira la línea entre fijos y automáticos y los botones
Dejar fijo / Dejar automático. Configuración aislada; tus workspaces no se
tocan. Tu daemon (si está corriendo) se pausa durante la prueba y se vuelve a
iniciar al final, que deja la cantidad de workspaces, sus nombres y el
workspace activo como estaban.
Uso: test-workspace-list.py carpeta-de-trabajo [captura.png]
"""
import json
import os
import shutil
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROG = os.path.join(ROOT, "bin", "xfspaces")
WORK = os.path.abspath(sys.argv[1])
SHOT = sys.argv[2] if len(sys.argv) > 2 else None
shutil.rmtree(WORK, ignore_errors=True)
CFG = os.path.join(WORK, "cfg")
for d in ("cfg", "desktops", "Escritorio", "state", "autostart"):
    os.makedirs(os.path.join(WORK, d))
REAL_ENV = dict(os.environ)
os.environ.update(XFSPACES_CONFIG=CFG, XFSPACES_STATE=os.path.join(WORK, "state"),
                  XFSPACES_PIDFILE=os.path.join(WORK, "x.pid"),
                  XFSPACES_AUTOSTART=os.path.join(WORK, "autostart"),
                  XFSPACES_DESKTOP=os.path.join(WORK, "Escritorio"),
                  XFSPACES_DESKTOPS=os.path.join(WORK, "desktops"),
                  XFSPACES_CHANNEL="xfspaces-test-desktop", LANGUAGE="en")


def write_cfg(name, data):
    with open(os.path.join(CFG, name), "w") as f:
        json.dump(data, f)


def read_fixed():
    with open(os.path.join(CFG, "auto.json")) as f:
        return json.load(f)["fixed"]


write_cfg("features.json", {"auto": False})
sys.path.insert(0, ROOT)
from xfspaces.x11 import gi_init  # noqa: E402

gi_init()
from gi.repository import GdkX11, Gtk, Wnck  # noqa: E402

from xfspaces.paths import set_program  # noqa: E402
from xfspaces.preferences.wslist import WorkspaceList  # noqa: E402

set_program(PROG)
screen = Wnck.Screen.get_default()
invisible = Gtk.Invisible()
fails = 0


def pump(secs=0.2):
    end = time.time() + secs
    while time.time() < end:
        while Gtk.events_pending():
            Gtk.main_iteration()
        time.sleep(0.01)


def wait(cond, secs=15):
    end = time.time() + secs
    while time.time() < end:
        pump(0.1)
        if cond():
            return True
    return False


def check(what, ok, detail=""):
    global fails
    print(("ok   " if ok else "FAIL ") + what + (f" ({detail})" if not ok else ""))
    fails += not ok


def xf(*args):
    return subprocess.run(["xfconf-query", "-c", "xfwm4", *args], capture_output=True,
                          text=True).stdout


def names():
    return [ln for ln in xf("-p", "/general/workspace_names").splitlines()[2:] if ln.strip()]


def set_names(lst):
    args = []
    for n in lst:
        args += ["-t", "string", "-s", n]
    xf("-p", "/general/workspace_names", *args)


def count():
    pump(0.05)
    return screen.get_workspace_count()


pump(0.3)
S = count()
start_names = names()
start_active = screen.get_active_workspace().get_number()
was_running = subprocess.run([PROG, "status"], env=REAL_ENV, capture_output=True).returncode == 0
if was_running:
    subprocess.run([PROG, "stop"], env=REAL_ENV, capture_output=True)
win = None
try:
    screen.change_workspace_count(S + 3)
    wait(lambda: count() == S + 3)
    set_names(start_names[:S] + ["A", "B", "C"] + start_names[S + 3:])
    pump(0.5)
    win = Gtk.Window(title="test-workspace-list")
    win.set_default_size(460, 420)
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, border_width=12)
    win.add(box)
    wl = WorkspaceList(box)
    win.show_all()
    pump(1)

    def rows():
        return [r[2].get_text() for r in wl.rows]

    def done(expected):
        return wait(lambda: not wl.busy) and wait(lambda: rows()[S:] == expected, 5)

    print("== Sin workspaces automáticos")
    check("la lista muestra todos", len(rows()) == S + 3 and rows()[S:] == ["A", "B", "C"],
          rows())
    check("el resumen de uno vacío", wl.rows[S][3].get_text() == "Empty",
          wl.rows[S][3].get_text())
    entry = wl.rows[S][2]
    entry.grab_focus()
    entry.set_text("A2")
    entry.activate()
    check("cambiar el nombre", wait(lambda: names()[S] == "A2", 5), names())
    win.set_focus(None)
    pump(0.3)
    wl.listbox.select_row(wl.rows[S + 2][0])
    wl.move(-1)
    check("subir C", done(["A2", "C", "B"]), rows())
    check("C sigue elegido", wl.selected() == S + 1, wl.selected())
    wl.listbox.select_row(wl.rows[S][0])
    wl.add_b.clicked()
    check("agregar uno después de A2", done(["A2", str(S + 2), "C", "B"]), rows())
    wl.run("remove", S + 1)             # lo que hace Quitar, sin el diálogo
    check("quitarlo", done(["A2", "C", "B"]), rows())
    wl.run("reorder", S + 2, S)         # lo que hace soltar B sobre A2
    check("arrastrar B al lugar de A2", done(["B", "A2", "C"]), rows())

    print("== Con workspaces automáticos (solo la lista: el daemon está en pausa)")
    write_cfg("auto.json", {"fixed": S + 1})
    write_cfg("features.json", {"auto": True})
    pump(1)
    check("la línea va antes del primer automático",
          all((r[0].get_header() is not None) == (i == S + 1) for i, r in enumerate(wl.rows)))
    wl.listbox.select_row(wl.rows[S + 2][0])
    pump(0.2)
    check("un automático no se agrega ni se quita",
          not wl.add_b.get_sensitive() and not wl.remove_b.get_sensitive())
    check("ni se le cambia el nombre", not wl.rows[S + 2][2].get_editable())
    check("Keep as fixed", wl.fixed_b.get_label() == "Keep as fixed"
          and wl.fixed_b.get_sensitive(), wl.fixed_b.get_label())
    wl.listbox.select_row(wl.rows[S][0])
    pump(0.2)
    check("el último fijo no baja", not wl.down_b.get_sensitive())
    if SHOT:
        pump(0.3)
        subprocess.run(["import", "-window", hex(win.get_window().get_xid()), SHOT])
    wl.listbox.select_row(wl.rows[S + 2][0])
    wl.fixed_b.clicked()
    pump(0.5)
    check("dejarlo fijo (y el automático de antes)", read_fixed() == S + 3, read_fixed())
    wl.listbox.select_row(wl.rows[S + 2][0])
    pump(0.2)
    check("Make automatic", wl.fixed_b.get_label() == "Make automatic"
          and wl.fixed_b.get_sensitive(), wl.fixed_b.get_label())
    wl.fixed_b.clicked()
    pump(0.5)
    check("dejarlo automático", read_fixed() == S + 2, read_fixed())
    wl.listbox.select_row(wl.rows[S + 1][0])
    wl.add_b.clicked()
    check("agregar uno después del último fijo",
          wait(lambda: not wl.busy) and wait(lambda: len(rows()) == S + 4, 5), rows())
    check("queda fijo", read_fixed() == S + 3, read_fixed())
finally:
    if win is not None:
        win.destroy()
    pump(0.3)
    if count() != S:
        screen.change_workspace_count(S)
        wait(lambda: count() == S, 5)
    if names() != start_names:
        set_names(start_names)
    screen.get_workspace(start_active).activate(
        GdkX11.x11_get_server_time(invisible.get_window()))
    pump(0.5)
    subprocess.run(["xfconf-query", "-c", "xfspaces-test-desktop", "-p", "/", "-R", "-r"],
                   capture_output=True)
    if was_running:
        subprocess.run([PROG, "start"], env=REAL_ENV, capture_output=True)
check("la cantidad de workspaces quedó como estaba", count() == S, count())
check("los nombres quedaron como estaban", names() == start_names, names())
check("el workspace activo quedó como estaba",
      screen.get_active_workspace().get_number() == start_active)
if was_running:
    check("tu daemon volvió a iniciarse", subprocess.run(
        [PROG, "status"], env=REAL_ENV, capture_output=True).returncode == 0)
print("== Resultado:", "todo PASS" if not fails else f"{fails} FAIL")
sys.exit(1 if fails else 0)
