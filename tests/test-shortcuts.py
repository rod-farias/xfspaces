#!/usr/bin/env python3
"""Prueba poner, cambiar y quitar los atajos de los comandos de xfspaces,
desde el código y desde Propiedades → Atajos (con eventos de teclado
sintéticos de GTK: no se presiona ninguna tecla de verdad).

Todo en un canal xfconf de prueba y una configuración aislada: tus atajos no
se tocan. Uso: test-shortcuts.py carpeta-de-trabajo
"""
import importlib.machinery
import importlib.util
import os
import runpy
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROG = os.path.join(ROOT, "xfspaces")
WORK = os.path.abspath(sys.argv[1])
CHANNEL = "xfspaces-test-shortcuts"
os.environ.update(XFSPACES_CONFIG=os.path.join(WORK, "cfg"),
                  XFSPACES_STATE=os.path.join(WORK, "state"),
                  XFSPACES_PIDFILE=os.path.join(WORK, "x.pid"), LANGUAGE="en",
                  XFSPACES_SHORTCUTS_CHANNEL=CHANNEL)
os.makedirs(os.environ["XFSPACES_CONFIG"], exist_ok=True)
loader = importlib.machinery.SourceFileLoader("xfspaces_mod", PROG)
spec = importlib.util.spec_from_loader("xfspaces_mod", loader)
xf = importlib.util.module_from_spec(spec)
loader.exec_module(xf)

import gi  # noqa: E402
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

fails = 0


def check(what, ok, detail=""):
    global fails
    print(("ok   " if ok else "FAIL ") + what + (f" ({detail})" if detail and not ok else ""))
    fails += not ok


def q(*args):
    return subprocess.run(["xfconf-query", "-c", CHANNEL, *args], capture_output=True,
                          text=True).stdout


def props():
    return dict(line.split(None, 1) for line in q("-l", "-v").splitlines())


if q("-l").strip():
    sys.exit(f"el canal xfconf {CHANNEL} ya existe")
try:
    for p, v in {"/xfwm4/custom/override": "true", "/commands/custom/override": "true",
                 "/xfwm4/custom/<Primary>F1": "workspace_1_key",
                 "/commands/custom/<Super>e": "thunar"}.items():
        q("-p", p, "-n", "-t", "bool" if v == "true" else "string", "-s", v)

    check("poner un atajo", xf.set_command_shortcut("urgent", "<Super>u") is None
          and props().get("/commands/custom/<Super>u", "").endswith("xfspaces urgent"),
          f"{props()}")
    r = xf.set_command_shortcut("back", "<Primary>F1")
    check("una tecla del gestor de ventanas está ocupada, y dice por qué",
          isinstance(r, xf.ShortcutError) and "Go to workspace 1" in r
          and "/commands/custom/<Primary>F1" not in props(), f"{r}")
    r = xf.set_command_shortcut("back", "<Super>e")
    check("una de otro comando también", isinstance(r, xf.ShortcutError) and "thunar" in r, f"{r}")
    check("cambiar la tecla quita la anterior",
          xf.set_command_shortcut("urgent", "<Alt><Super>u") is None
          and "/commands/custom/<Super>u" not in props()
          and props().get("/commands/custom/<Alt><Super>u", "").endswith("urgent"), f"{props()}")
    check("poner la misma tecla otra vez no choca consigo misma",
          xf.set_command_shortcut("urgent", "<Super><Alt>u") is None, f"{props()}")
    check("quitar el atajo", xf.set_command_shortcut("urgent", None) is None
          and not any(v.endswith("urgent") for v in props().values()), f"{props()}")
    xf.set_command_shortcut("new-move", "<Shift><Super>n")
    xf.set_command_shortcut("new", "<Super>n")
    got = props()
    check("new y new --move son atajos distintos",
          got.get("/commands/custom/<Shift><Super>n", "").endswith("new --move")
          and got.get("/commands/custom/<Super>n", "").endswith("new"), f"{got}")

    # el diálogo, con eventos sintéticos
    result = {}

    def find(widget, kind, text=None):
        if isinstance(widget, kind) and (text is None or (
                hasattr(widget, "get_label") and widget.get_label() == text)
                or (isinstance(widget, Gtk.Label) and widget.get_text() == text)):
            yield widget
        if isinstance(widget, Gtk.Container):
            for child in widget.get_children():
                yield from find(child, kind, text)

    def press(window, keyval, state):
        event = Gdk.Event.new(Gdk.EventType.KEY_PRESS)
        event.key.window = window.get_window()
        event.key.keyval = keyval
        event.key.state = state
        event.key.send_event = True
        window.emit("key-press-event", event)

    def step():
        for w in Gtk.Window.list_toplevels():
            if w.get_title() == "xfspaces" and w.get_mapped() and "dialog" not in result:
                result["dialog"] = w
                nb = next(find(w, Gtk.Notebook))
                for i in range(nb.get_n_pages()):
                    if nb.get_tab_label_text(nb.get_nth_page(i)) == "Shortcuts":
                        nb.set_current_page(i)
                        page = nb.get_nth_page(i)
                grid = [g for g in find(page, Gtk.Grid)
                        if any(True for _ in find(g, Gtk.Label, "Go to an empty workspace"))][-1]
                row = next(r for r in range(8) if grid.get_child_at(0, r).get_text()
                           == "Back to the previous workspace")
                result["keys"] = grid.get_child_at(1, row)

                def click():
                    grid.get_child_at(2, row).clicked()    # abre el diálogo (anidado)
                    result["after"] = result["keys"].get_text()
                    w.destroy()
                    return False
                GLib.idle_add(click)
                GLib.timeout_add(300, keys_step)
                return False
        return True

    def keys_step():
        """Primero solo la tecla Super (se ignora), después Super+B."""
        for w in Gtk.Window.list_toplevels():
            if w.get_title() == "Shortcut" and w.get_mapped():
                press(w, Gdk.KEY_Super_L, 0)
                press(w, Gdk.KEY_b, Gdk.ModifierType.SUPER_MASK)
                return False
        return True

    GLib.timeout_add(200, step)
    sys.argv = [PROG, "preferences"]
    try:
        runpy.run_path(PROG, run_name="__main__")
    except SystemExit:
        pass
    check("en Propiedades: Cambiar… lee Super+B y lo guarda",
          props().get("/commands/custom/<Super>b", "").endswith("xfspaces back")
          and result.get("after") == "Super+B", f"{result.get('after')} {props()}")
finally:
    q("-p", "/", "-R", "-r")
check("el canal de prueba se borró", not q("-l").strip())
sys.exit(1 if fails else 0)
