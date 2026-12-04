#!/bin/bash
# Prueba las ventanas fijas recordadas con un daemon aislado.
# El daemon real (si corre) se pausa durante la prueba: también vería las
# ventanas de prueba y las agregaría a tu lista real.
# Uso: tests/test-sticky.sh [carpeta-de-trabajo]
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(dirname "$HERE")
WORK=${1:-$(mktemp -d)}
REAL_RUNNING=no
REAL_PIDFILE="${XDG_RUNTIME_DIR:-/tmp}/xfspaces.pid"
if "$ROOT/xfspaces" status >/dev/null 2>&1; then
    REAL_RUNNING=yes
    # El mismo programa que corría (normalmente ~/.local/bin/xfspaces), para reanudarlo.
    REAL_BIN=$(tr '\0' '\n' < "/proc/$(cat "$REAL_PIDFILE")/cmdline" | sed -n 2p)
    "$ROOT/xfspaces" stop >/dev/null
fi
SESSION_PID=$(pgrep -u "$USER" -x xfce4-session | head -1)
resume_real() {
    [ "$REAL_RUNNING" = yes ] || return 0
    # Con el entorno de la sesión XFCE, no el de quien ejecuta la prueba.
    local -a envv; mapfile -d '' envv < "/proc/$SESSION_PID/environ"
    (cd "$HOME" && env -i "${envv[@]}" "$REAL_BIN" start >/dev/null)
}
trap resume_real EXIT

export XFSPACES_CONFIG=$WORK/cfg XFSPACES_STATE=$WORK/state XFSPACES_PIDFILE=$WORK/xfspaces.pid
mkdir -p "$XFSPACES_CONFIG"
python3 "$ROOT/xfspaces" daemon 2> "$WORK/daemon.log" & DAEMON=$!
sleep 1.5
FAIL=0
echo "== Ventanas fijas activadas"
python3 "$HERE/sticky-window.py" "$XFSPACES_CONFIG/sticky.json" on 2>/dev/null || FAIL=1
"$ROOT/xfspaces" sticky forget stickytest >/dev/null 2>&1
"$ROOT/xfspaces" sticky off >/dev/null; sleep 0.5
echo "== Ventanas fijas desactivadas"
python3 "$HERE/sticky-window.py" "$XFSPACES_CONFIG/sticky.json" off 2>/dev/null || FAIL=1
kill $DAEMON; wait $DAEMON 2>/dev/null
[ $FAIL = 0 ] && echo "== Resultado: todo PASS" || echo "== Resultado: hay FAIL (registro: $WORK/daemon.log)"
exit $FAIL
