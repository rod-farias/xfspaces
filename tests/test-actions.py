#!/usr/bin/env python3
"""Prueba las acciones de cada workspace en el escritorio real.

Usa un daemon aislado (configuración, PID y carpetas propias, solo con las
acciones activas) que no toca nada tuyo: No molestar va a un canal xfconf de
prueba, la distribución del teclado a un setxkbmap falso, la salida de audio a
un pactl y un wpctl falsos y la música a un reproductor MPRIS falso de este
mismo proceso (tus reproductores no se pausan). También prueba que, sin esos
programas, sus acciones no se aplican.
Cambia entre el workspace activo y el siguiente, y al final vuelve al de antes.
Uso: test-actions.py carpeta-de-trabajo
"""
import json
import os
import shutil
import signal
import subprocess
import sys
import time

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkX11", "3.0")
gi.require_version("Wnck", "3.0")
from gi.repository import GdkX11, Gio, GLib, Gtk, Wnck  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PROG = os.path.join(ROOT, "bin", "xfspaces")
WORK = os.path.abspath(sys.argv[1])
CFG = os.path.join(WORK, "cfg")
os.makedirs(CFG, exist_ok=True)
CHANNEL = "xfspaces-test-notifyd"
KBD = os.path.join(WORK, "kbd")            # el estado del setxkbmap falso
AUDIO = os.path.join(WORK, "audio")        # la salida de audio de los falsos
CMDS = os.path.join(WORK, "cmds")          # lo que escriben los comandos propios
PLAYER = "org.mpris.MediaPlayer2.xfspacestest"
WAIT = 0.5 + 0.7                           # ACTIONS_DELAY_MS y un margen

screen = Wnck.Screen.get_default()
invisible = Gtk.Invisible()
invisible.realize()
fails = 0


def pump(seconds=0.0):
    end = time.time() + seconds
    while True:
        while Gtk.events_pending():
            Gtk.main_iteration()
        if time.time() >= end:
            break
        time.sleep(0.02)
    screen.force_update()


def go(n, wait=WAIT):
    screen.get_workspace(n).activate(GdkX11.x11_get_server_time(invisible.get_window()))
    pump(wait)


def check(what, ok, detail=""):
    global fails
    print(("ok   " if ok else "FAIL ") + what + (f" ({detail})" if detail and not ok else ""))
    fails += not ok


def dnd():
    return subprocess.run(["xfconf-query", "-c", CHANNEL, "-p", "/do-not-disturb"],
                          capture_output=True, text=True).stdout.strip()


def kbd(value=None):
    if value is not None:
        with open(KBD, "w") as f:
            f.write(value)
    with open(KBD) as f:
        return f.read()


def cmds():
    try:
        with open(CMDS) as f:
            return f.read().splitlines()
    except FileNotFoundError:
        return []


# setxkbmap falso: guarda "layout variant" en KBD
fake = os.path.join(WORK, "setxkbmap")
with open(fake, "w") as f:
    f.write(f"""#!/bin/sh
if [ "$1" = -query ]; then
    read l v < "{KBD}"
    echo "rules:      evdev"; echo "layout:     $l"; [ -n "$v" ] && echo "variant:    $v"
    exit 0
fi
echo "$2 $4" > "{KBD}"
""")
os.chmod(fake, 0o755)
kbd("latam")

# pactl y wpctl falsos, con dos salidas: parlantes y audifonos
fake_pactl = os.path.join(WORK, "pactl")
with open(fake_pactl, "w") as f:
    f.write(f"""#!/bin/sh
case "$1" in
    get-default-sink) cat "{AUDIO}" ;;
    set-default-sink) echo "$2" > "{AUDIO}" ;;
    list) printf 'Sink #1\\n\\tName: parlantes\\n\\tDescription: Parlantes\\n'
          printf 'Sink #2\\n\\tName: audifonos\\n\\tDescription: Audifonos\\n' ;;
esac
""")
fake_wpctl = os.path.join(WORK, "wpctl")
with open(fake_wpctl, "w") as f:
    f.write(f"""#!/bin/sh
name_of() {{ case $1 in 51) echo parlantes ;; 52) echo audifonos ;; 53) echo mic ;; esac; }}
id_of() {{ case $1 in parlantes) echo 51 ;; audifonos) echo 52 ;; esac; }}
case "$1" in
    status) cat <<'END'
PipeWire 'pipewire-0' [1.0.0]
 └─ Clients:
        33. WirePlumber                         [1.0.0]

Audio
 ├─ Devices:
 │      48. Audio Interno                       [alsa]
 │
 ├─ Sinks:
 │  *   51. Parlantes                           [vol: 0.40]
 │      52. Audifonos                           [vol: 0.40 MUTED]
 │
 ├─ Sources:
 │  *   53. Microfono                           [vol: 1.00]
 │
 └─ Streams:

Video
 ├─ Sinks:
 │      60. Camara                              [vol: 1.00]
END
    ;;
    inspect) if [ "$2" = @DEFAULT_AUDIO_SINK@ ]; then i=$(id_of "$(cat "{AUDIO}")"); else i=$2; fi
             echo "id $i, type PipeWire:Interface:Node"
             echo "  * node.description = \\"Salida $i\\""
             echo "  * node.name = \\"$(name_of $i)\\"" ;;
    set-default) name_of "$2" > "{AUDIO}" ;;
esac
""")
for x in (fake_pactl, fake_wpctl):
    os.chmod(x, 0o755)


def audio(value=None):
    if value is not None:
        with open(AUDIO, "w") as f:
            f.write(value + "\n")
    with open(AUDIO) as f:
        return f.read().strip()


audio("parlantes")
MISSING = os.path.join(WORK, "no-existe")

# reproductor MPRIS falso
XML = """<node><interface name="org.mpris.MediaPlayer2.Player">
<method name="Pause"/><method name="Play"/>
<property name="PlaybackStatus" type="s" access="read"/></interface></node>"""
player = {"status": "Playing"}


def on_call(_c, _s, _p, _i, method, _a, inv):
    player["status"] = "Paused" if method == "Pause" else "Playing"
    inv.return_value(None)


def on_get(_c, _s, _p, _i, _prop):
    return GLib.Variant("s", player["status"])


bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)
bus.register_object("/org/mpris/MediaPlayer2", Gio.DBusNodeInfo.new_for_xml(XML).interfaces[0],
                    on_call, on_get, None)
Gio.bus_own_name_on_connection(bus, PLAYER, Gio.BusNameOwnerFlags.NONE, None, None)
pump(0.5)

if subprocess.run(["xfconf-query", "-c", CHANNEL, "-l"], capture_output=True, text=True).stdout.strip():
    sys.exit(f"el canal xfconf {CHANNEL} ya existe")
pump()
if screen.get_workspace_count() < 2:
    sys.exit("hacen falta al menos 2 workspaces")
start = screen.get_active_workspace().get_number()
a, b = start, (start + 1) % screen.get_workspace_count()
log_line = 'echo "$XFSPACES_EVENT $XFSPACES_WORKSPACE $XFSPACES_FROM $XFSPACES_TO" >> ' + CMDS
with open(os.path.join(CFG, "actions.json"), "w") as f:
    json.dump({"workspaces": {
        str(a): {"leave": "exit 3"},
        str(b): {"dnd": True, "pause": True, "layout": "us(intl)", "sink": "audifonos",
                 "enter": log_line, "leave": log_line}}}, f)
env = dict(os.environ, XFSPACES_CONFIG=CFG, XFSPACES_STATE=os.path.join(WORK, "state"),
           XFSPACES_DATA=os.path.join(WORK, "data"), XFSPACES_PIDFILE=os.path.join(WORK, "x.pid"),
           XFSPACES_DESKTOP=os.path.join(WORK, "Escritorio"),
           XFSPACES_DESKTOPS=os.path.join(WORK, "desktops"), LANGUAGE="en",
           XFSPACES_NOTIFYD_CHANNEL=CHANNEL, XFSPACES_SETXKBMAP=fake, XFSPACES_MPRIS=PLAYER,
           XFSPACES_PACTL=fake_pactl, XFSPACES_WPCTL=MISSING)
LOG = os.path.join(WORK, "log")
# cortada con SIGTERM (timeout), la limpieza corre igual y tu daemon vuelve
signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))
RUNTIME = os.path.join(WORK, "x-actions.json")


def start_daemon(actions_on=True, auto=False, **tools):
    with open(os.path.join(CFG, "features.json"), "w") as f:
        json.dump({"assign": False, "launch": False, "wallpaper": False, "icons": False,
                   "auto": auto, "focus": False, "actions": actions_on, "osd": False,
                   "fullscreen": False}, f)
    d = subprocess.Popen([sys.executable, PROG, "daemon"], env=dict(env, **tools), stdout=subprocess.DEVNULL,
                         stderr=open(LOG, "a"))
    pump(1.5)
    return d


def stop_daemon(d):
    d.terminate()
    while d.poll() is None:            # mientras sale, el daemon le habla al reproductor
        pump(0.05)


def restored(what):
    check(what, dnd() in ("", "false") and kbd().split() == ["latam"]
          and player["status"] == "Playing" and audio() == "parlantes",
          f"dnd={dnd()!r} kbd={kbd()!r} música={player['status']} audio={audio()}")


daemon = start_daemon()
try:
    restored("en un workspace sin acciones no cambia nada")
    check("al arrancar no corre comandos del workspace sin comando de entrada", cmds() == [])

    go(b)
    check("al entrar: No molestar", dnd() == "true", dnd())
    check("al entrar: la distribución del teclado, con su variante",
          kbd().split() == ["us", "intl"], kbd())
    check("al entrar: la música en pausa", player["status"] == "Paused")
    check("al entrar: la salida de audio (con pactl)", audio() == "audifonos", audio())
    check("al entrar: su comando, con los números de los workspaces",
          cmds() == [f"enter {b + 1} {a + 1} {b + 1}"], cmds())

    go(a)
    restored("al salir todo vuelve a como estaba")
    check("al salir: su comando", cmds()[-1:] == [f"leave {b + 1} {b + 1} {a + 1}"], cmds())

    n = len(cmds())
    go(b, 0.15)
    go(a)
    check("pasar de largo no dispara nada", len(cmds()) == n and dnd() == "false",
          f"{cmds()[n:]} dnd={dnd()}")

    go(b)
    kbd("de")                           # lo cambias tú mientras estás ahí
    go(a)
    check("lo que cambiaste tú no se deshace", kbd().split() == ["de"], kbd())
    kbd("latam")

    go(b)
    stop_daemon(daemon)
    restored("al pausar xfspaces todo vuelve a como estaba")
    check("y borra su archivo", not os.path.exists(RUNTIME))

    daemon = start_daemon()
    go(b)
    with open(os.path.join(CFG, "features.json"), "w") as f:
        json.dump({"assign": False, "launch": False, "wallpaper": False, "icons": False,
                   "auto": False, "focus": False, "actions": False}, f)
    pump(0.8)
    restored("al apagarlas todo vuelve a como estaba")
    go(a)
    stop_daemon(daemon)
    with open(LOG) as f:
        log = f.read()
    check("un comando que falla queda en el registro", "failed (3): exit 3" in log)

    # con wpctl en lugar de pactl
    daemon = start_daemon(XFSPACES_PACTL=MISSING, XFSPACES_WPCTL=fake_wpctl)
    go(b)
    check("la salida de audio con wpctl", audio() == "audifonos", audio())
    go(a)
    check("y vuelve con wpctl", audio() == "parlantes", audio())
    with open(os.path.join(CFG, "actions.json")) as f:
        conf = json.load(f)
    conf["workspaces"][str(a)] = {"sink": "hdmi"}
    with open(os.path.join(CFG, "actions.json"), "w") as f:
        json.dump(conf, f)
    pump(0.8)
    check("una salida que no está conectada no cambia nada", audio() == "parlantes", audio())
    stop_daemon(daemon)

    # sin setxkbmap, pactl ni wpctl: esas acciones no se aplican, las demás sí
    daemon = start_daemon(XFSPACES_PACTL=MISSING, XFSPACES_WPCTL=MISSING,
                          XFSPACES_SETXKBMAP=MISSING)
    go(b)
    check("sin los programas, el teclado y el audio no cambian; no molestar sí",
          kbd().split() == ["latam"] and audio() == "parlantes" and dnd() == "true",
          f"kbd={kbd()!r} audio={audio()} dnd={dnd()}")
    check("y el daemon sigue corriendo", daemon.poll() is None)
    go(a)
    restored("y al salir vuelve lo que cambió")
    stop_daemon(daemon)

    # con workspaces automáticos, solo los fijos tienen acciones. El daemon
    # aislado puede cambiar la cantidad de workspaces: el tuyo se pausa en
    # este tramo, y al final la cantidad y los nombres quedan como estaban.
    if b == 0:
        print("(sin el tramo de workspaces automáticos: el siguiente es el primero)")
    else:
        real = shutil.which("xfspaces")
        real_env = {k: v for k, v in os.environ.items() if not k.startswith("XFSPACES_")}
        was_running = bool(real) and subprocess.run([real, "status"], env=real_env,
                                                    capture_output=True).returncode == 0
        if was_running:
            subprocess.run([real, "stop"], env=real_env, capture_output=True)
        start_count = screen.get_workspace_count()
        start_names = subprocess.run(["xfconf-query", "-c", "xfwm4", "-p",
                                      "/general/workspace_names"],
                                     capture_output=True, text=True).stdout
        try:
            with open(os.path.join(CFG, "auto.json"), "w") as f:
                json.dump({"fixed": b}, f)           # b no es fijo
            daemon = start_daemon(auto=True)
            go(b)
            check("con workspaces automáticos, uno que no es fijo no tiene acciones",
                  dnd() in ("", "false") and audio() == "parlantes", f"dnd={dnd()}")
            r = subprocess.run([sys.executable, PROG, "actions"], env=env, capture_output=True,
                               text=True)
            check("xfspaces actions dice que no se aplican",
                  "inactive: not a fixed workspace" in r.stdout, r.stdout)
            with open(os.path.join(CFG, "auto.json"), "w") as f:
                json.dump({"fixed": b + 1}, f)       # ahora sí es fijo
            pump(0.8)
            check("al pasar a ser fijo, se aplican", dnd() == "true" and audio() == "audifonos",
                  f"dnd={dnd()} audio={audio()}")
            go(a)
            restored("y al salir vuelve todo")
            stop_daemon(daemon)
        finally:
            if daemon.poll() is None:
                stop_daemon(daemon)
            pump(0.3)
            if screen.get_workspace_count() != start_count:
                screen.change_workspace_count(start_count)
                pump(1.0)
            names_now = subprocess.run(["xfconf-query", "-c", "xfwm4", "-p",
                                        "/general/workspace_names"],
                                       capture_output=True, text=True).stdout
            if names_now != start_names:
                args = []
                for name in [ln for ln in start_names.splitlines()[2:] if ln.strip()]:
                    args += ["-t", "string", "-s", name]
                subprocess.run(["xfconf-query", "-c", "xfwm4", "-p", "/general/workspace_names",
                                *args], capture_output=True)
            if was_running:
                subprocess.run([real, "start"], env=real_env, capture_output=True)
        check("la cantidad de workspaces quedó como estaba",
              screen.get_workspace_count() == start_count)
finally:
    if daemon.poll() is None:
        stop_daemon(daemon)
    go(start, 0.5)
    subprocess.run(["xfconf-query", "-c", CHANNEL, "-p", "/do-not-disturb", "-r"],
                   capture_output=True)
check("el workspace activo quedó como estaba",
      screen.get_active_workspace().get_number() == start)
sys.exit(1 if fails else 0)
