#!/bin/bash
# Prueba visual de los íconos por workspace sobre el escritorio REAL.
#
# Un daemon aislado reparte íconos de prueba entre los workspaces 1 y 2; tus
# archivos del escritorio se marcan como "comunes" en su configuración, así que
# no se mueven. Graba la pantalla a 60 fps mientras cambia de workspace y mide
# cuánto tardan los íconos en cambiar. Usa "Mostrar escritorio" y al final
# devuelve las ventanas y el workspace en que estabas.
# Uso: tests/visual-icons.sh [carpeta-de-trabajo]
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(dirname "$HERE")
WORK=${1:-$(mktemp -d)}
mkdir -p "$WORK/frames"
DESK=$(python3 -c "
import importlib.machinery as m
print(m.SourceFileLoader('x', '$ROOT/xfspaces').load_module().desktop_dir())")

if grep -q '"icons": true' "${XDG_CONFIG_HOME:-$HOME/.config}/xfspaces/features.json" 2>/dev/null; then
    echo "Tu xfspaces tiene los íconos por workspace activados; desactívalos para la prueba." >&2
    exit 1
fi

export XFSPACES_CONFIG=$WORK/cfg XFSPACES_STATE=$WORK/state XFSPACES_PIDFILE=$WORK/xfspaces.pid
# Mismo disco que el escritorio (mover entre discos no es instantáneo).
export XFSPACES_DESKTOPS=$(mktemp -d "$HOME/.cache/xfspaces-visual-XXXX")
mkdir -p "$XFSPACES_CONFIG"
echo '{"assign": false, "launch": false, "wallpaper": false, "icons": true}' > "$XFSPACES_CONFIG/features.json"
python3 - "$DESK" "$XFSPACES_CONFIG/icons.json" <<'PYEND'
import json, os, sys
names = [n for n in os.listdir(sys.argv[1]) if not n.startswith(".")]
json.dump({"shared": names}, open(sys.argv[2], "w"))
PYEND

WS() { python3 - "$@" 2>/dev/null <<'PYEND'
import sys, time
import gi
gi.require_version("Gtk", "3.0"); gi.require_version("Wnck", "3.0")
from gi.repository import Gtk, Wnck
s = Wnck.Screen.get_default(); s.force_update()
a = sys.argv[1]
if a == "show":
    s.toggle_showing_desktop(sys.argv[2] == "on")
elif a == "active":
    print(s.get_active_workspace().get_number())
else:
    s.get_workspace(int(a)).activate(int(time.time()))
end = time.time() + 0.2
while time.time() < end:
    while Gtk.events_pending(): Gtk.main_iteration()
    time.sleep(0.01)
PYEND
}

launcher() {   # launcher NOMBRE ÍCONO
    printf '[Desktop Entry]\nType=Application\nName=%s\nExec=true\nIcon=%s\n' "$1" "$2" \
        > "$DESK/$1.desktop"
    chmod +x "$DESK/$1.desktop"
}

ORIG=$(WS active)
OTHER=$(( ORIG == 0 ? 1 : 0 ))
DAEMON=
cleanup() {
    [ -n "$DAEMON" ] && kill "$DAEMON" 2>/dev/null && wait "$DAEMON" 2>/dev/null
    python3 "$ROOT/xfspaces" icons off >/dev/null      # junta todo en el escritorio
    rm -f "$DESK"/xfspaces-prueba-*.desktop
    rm -rf "$XFSPACES_DESKTOPS"
    WS "$ORIG"; WS show off
}
trap cleanup EXIT

for i in 1 2 3; do launcher "xfspaces-prueba-A$i" face-smile; done
(exec python3 "$ROOT/xfspaces" daemon 2> "$WORK/daemon.log") & DAEMON=$!
sleep 1.5
WS show on
WS "$OTHER"; sleep 0.8
for i in 1 2 3; do launcher "xfspaces-prueba-B$i" face-cool; done
WS "$ORIG"; sleep 1.5

ffmpeg -loglevel error -y -f x11grab -framerate 60 -video_size 1920x1080 -i :0 \
    -t 9 -c:v libx264 -preset ultrafast -qp 0 "$WORK/rec.mkv" & REC=$!
sleep 1.5
for ws in "$OTHER" "$ORIG" "$OTHER" "$ORIG"; do
    date +%s.%N >> "$WORK/switches"
    WS "$ws"; sleep 1.5
done
wait $REC
echo "== Registro del daemon"; grep 'íconos:' "$WORK/daemon.log"
ffmpeg -loglevel error -i "$WORK/rec.mkv" -vf scale=480:270 "$WORK/frames/%04d.png"
python3 - "$WORK/frames" <<'PYEND'
"""Para cada cambio de workspace: cuántos cuadros pasan entre que cambia el fondo
y que los íconos quedan en su estado final, y qué se ve entremedio."""
import os, sys
from PIL import Image, ImageChops, ImageStat
d = sys.argv[1]
frames = sorted(os.listdir(d))
def img(i): return Image.open(os.path.join(d, frames[i])).convert("L")
def diff(a, b, box):
    return ImageStat.Stat(ImageChops.difference(a.crop(box), b.crop(box))).mean[0]
WALL = (240, 60, 480, 270)      # zona sin íconos: cambia con el fondo
ICONS = (12, 0, 240, 270)       # columnas de íconos
prev = img(0)
changes = []
for i in range(1, len(frames)):
    cur = img(i)
    w, k = diff(prev, cur, WALL), diff(prev, cur, ICONS)
    if w > 3 or k > 0.5:
        changes.append((i, round(w, 1), round(k, 2)))
    prev = cur
# Agrupa cambios cercanos (un cambio de workspace)
groups, g = [], []
for c in changes:
    if g and c[0] - g[-1][0] > 30:
        groups.append(g); g = []
    g.append(c)
if g: groups.append(g)
for n, g in enumerate(groups, 1):
    first, last = g[0][0], g[-1][0]
    wall = [c[0] for c in g if c[1] > 3]
    start = wall[0] if wall else first
    print(f"cambio {n}: fondo en el cuadro {start}, íconos estables en el {last} "
          f"→ {last - start} cuadros ({(last - start) * 1000 / 60:.0f} ms); "
          f"cuadros con cambios: {[c[0] for c in g]}")
PYEND
