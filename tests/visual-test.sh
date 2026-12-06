#!/bin/bash
# Prueba visual de los fondos por workspace sobre el escritorio REAL, con un
# daemon de xfspaces aislado (su propia configuración y pidfile).
# Respalda la configuración, muestra el escritorio, graba la pantalla a 60 fps
# mientras Variety cambia el fondo, y al final restaura todo.
# Uso: ./visual-test.sh carpeta-de-trabajo
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(dirname "$HERE")
WORK=$1; mkdir -p "$WORK"
CH=xfce4-desktop

# Entorno real de la sesión XFCE (no el de VS Code/snap).
SP=$(pgrep -u "$USER" -x xfce4-session | head -1)
mapfile -d '' SESSION_ENV < "/proc/$SP/environ"
# exec: el PID de "S cmd &" es el del propio comando, así kill lo detiene de verdad.
S() { (cd "$HOME" && exec env -i "${SESSION_ENV[@]}" "$@"); }
stop_guard() { [ -n "${GUARD:-}" ] && kill "$GUARD" 2>/dev/null && wait "$GUARD" 2>/dev/null; GUARD=; }

export XFSPACES_CONFIG=$WORK/cfg XFSPACES_STATE=$WORK/state XFSPACES_DATA=$WORK/data \
       XFSPACES_PIDFILE=$WORK/xfspaces.pid
mkdir -p "$XFSPACES_CONFIG"
echo '{"assign": false, "launch": false, "wallpaper": true}' > "$XFSPACES_CONFIG/features.json"
GEOM=$(S xrandr --query | sed -n 's/.* connected \(primary \)\?\([0-9]*x[0-9]*\)+0+0.*/\2/p' | head -1)

# Dos daemons con los fondos activados se pelearían entre sí.
if (cd "$HOME" && env -u XFSPACES_CONFIG -u XFSPACES_PIDFILE -u XFSPACES_STATE -u XFSPACES_DATA \
        "$ROOT/bin/xfspaces" status 2>/dev/null | grep -q "^Daemon: activo") &&
   grep -q '"wallpaper": true' "${XDG_CONFIG_HOME:-$HOME/.config}/xfspaces/features.json" 2>/dev/null; then
    echo "Tu daemon de xfspaces tiene los fondos activados; desactívalos para la prueba." >&2; exit 1
fi

# ---------------------------------------------------------------- respaldo
cp ~/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-desktop.xml "$WORK/xfce4-desktop.xml.bak"
xfconf-query -c $CH -l -v | grep -E '/workspace[0-9]+/last-image ' > "$WORK/last-image.bak"
SWM_BEFORE=$(xfconf-query -c $CH -p /backdrop/single-workspace-mode 2>/dev/null || echo ABSENT)
# Imagen original según Variety (sus "copied-wallpaper" son temporales: no sirven para restaurar).
ORIG=$(grep -o "Setting file info to: [^']*" ~/.config/variety/variety.log | tail -1 | sed 's/Setting file info to: //')
[ -f "$ORIG" ] || { echo "No encuentro la imagen original de Variety ($ORIG); no sigo." >&2; exit 1; }
echo "Respaldo en $WORK (single-workspace-mode antes: $SWM_BEFORE)"
echo "Imagen original: $ORIG"

restore() {
    stop_guard; sleep 0.5
    # Que Variety vuelva a poner la imagen original (la encola y avanza a ella).
    S variety "$ORIG" >/dev/null 2>&1; sleep 1.5
    S variety --next >/dev/null 2>&1; sleep 3
    if ! grep -o "Setting file info to: [^']*" ~/.config/variety/variety.log | tail -1 | grep -qF "$ORIG"; then
        echo "Variety no volvió a la imagen original; apunto el fondo directo a ella."
        while read -r k _; do xfconf-query -c $CH -p "$k" -s "$ORIG"; done < "$WORK/last-image.bak"
    fi
    if [ "$SWM_BEFORE" = ABSENT ]; then xfconf-query -c $CH -p /backdrop/single-workspace-mode -r 2>/dev/null
    else xfconf-query -c $CH -p /backdrop/single-workspace-mode -s "$SWM_BEFORE"; fi
    S python3 "$HERE/show-desktop.py" off
    echo "Configuración restaurada."
}
trap restore EXIT

xfconf-query -c $CH -p /backdrop/single-workspace-mode -n -t bool -s false
S python3 "$HERE/show-desktop.py" on
sleep 1.5

values() {
    xfconf-query -c $CH -l -v | grep -E 'monitorHDMI-A-1/workspace[0-9]+/last-image ' |
    while read -r k v; do
        w=$(echo "$k" | grep -o 'workspace[0-9]*'); e=$([ -f "$v" ] && echo "" || echo " (¡NO EXISTE!)")
        case "$v" in "$XFSPACES_DATA"/*) v="copia:$(basename "$v")";; *) v=$(basename "$v");; esac
        echo "$w=$v$e"
    done
}

# record NOMBRE ACCIÓN...: graba 7 s mientras se ejecuta la acción
record() {
    local name=$1; shift
    S ffmpeg -loglevel error -y -f x11grab -draw_mouse 0 -framerate 60 -video_size "$GEOM" -i :0 -t 7 \
        -c:v libx264 -preset ultrafast -qp 0 "$WORK/$name.mkv" &
    local rec=$!
    sleep 1
    "$@"
    wait $rec
    python3 "$HERE/analyze-frames.py" "$WORK/$name.mkv" "$name"
    echo "    fondos ahora: $(values | tr '\n' ' ')"
}

next() { S variety --next >/dev/null 2>&1; }
start_guard() {
    echo "$1" > "$XFSPACES_CONFIG/wallpaper.json"; rm -rf "$XFSPACES_STATE"
    stop_guard
    # Sin pasar por la función S: un "función &" crea otra subshell y $! no sería el guardián.
    (cd "$HOME" && exec env -i "${SESSION_ENV[@]}" XFSPACES_CONFIG="$XFSPACES_CONFIG" \
        XFSPACES_STATE="$XFSPACES_STATE" XFSPACES_DATA="$XFSPACES_DATA" \
        XFSPACES_PIDFILE="$XFSPACES_PIDFILE" python3 "$ROOT/bin/xfspaces" daemon \
        >/dev/null 2>> "$WORK/guard.log") & GUARD=$!
    sleep 1
}

echo "Workspace visible: $(S python3 -c 'import gi;gi.require_version("Wnck","3.0");gi.require_version("Gtk","3.0");from gi.repository import Gtk,Wnck;s=Wnck.Screen.get_default();s.force_update();print(s.get_active_workspace().get_name())' 2>/dev/null)"
echo "Inicial: $(values | tr '\n' ' ')"

echo "== 0) Sin guardián: Variety cambia el fondo (referencia)"
record 0-baseline next

echo "== 1) Por workspace, TRABAJO (ws1) rechaza: no debe cambiar"
start_guard '{"mode": "per-workspace", "fixed": [1]}'
record 1-per-workspace next

echo "== 2a) Intercalado, 1er turno a CASA: TRABAJO no debe cambiar"
start_guard '{"mode": "interleave"}'
record 2a-interleave-casa next
echo "== 2b) Intercalado, 2º turno a TRABAJO: debe cambiar"
record 2b-interleave-trabajo next

echo "== 2c) Intercalado, 3er turno a CASA: Variety borra la imagen de TRABAJO; TRABAJO no debe quedar en blanco"
record 2c-interleave-borrado next

echo "== 3) Visible (estás en TRABAJO): TRABAJO cambia, CASA no"
start_guard '{"mode": "visible"}'
before_casa=$(values | grep workspace0)
record 3-visible next
[ "$(values | grep workspace0)" = "$before_casa" ] && echo "    CASA sin cambios: OK" || echo "    CASA cambió: FALLO"

stop_guard
echo "== Registro del guardián"; sed 's/^/  /' "$WORK/guard.log" | grep -v Deprecation
