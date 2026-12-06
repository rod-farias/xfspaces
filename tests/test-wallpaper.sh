#!/bin/bash
# Prueba los fondos por workspace del daemon de xfspaces sobre un canal de
# xfconf de prueba. No toca el fondo real ni el daemon que esté corriendo.
# Uso: tests/test-wallpaper.sh [carpeta-de-trabajo]
set -u
HERE=$(cd "$(dirname "$0")" && pwd)
ROOT=$(dirname "$HERE")
WORK=${1:-$(mktemp -d)}
CH=xfspaces-test
export XFSPACES_CHANNEL=$CH XFSPACES_CONFIG=$WORK/cfg XFSPACES_STATE=$WORK/state \
       XFSPACES_FAKE_ACTIVE=$WORK/active XFSPACES_DATA=$WORK/data \
       XFSPACES_PIDFILE=$WORK/xfspaces.pid
mkdir -p "$XFSPACES_CONFIG"
features() { echo "{\"assign\": false, \"launch\": false, \"wallpaper\": $1}" > "$XFSPACES_CONFIG/features.json"; }
features true
: > "$WORK/marks.tsv"
PASS=0 FAIL=0

# Monitores reales, 3 workspaces (0, 1, 2).
MONITORS=$(xfconf-query -c xfce4-desktop -l | sed -n 's|^/backdrop/screen0/monitor\([^/]*\)/workspace[0-9]*/last-image$|\1|p' | sort -u)
key() { echo "/backdrop/screen0/monitor$1/workspace$2/last-image"; }

reset_channel() {
    xfconf-query -c $CH -p /backdrop -r -R 2>/dev/null
    for m in $MONITORS; do for w in 0 1 2; do
        xfconf-query -c $CH -p "$(key "$m" $w)" -n -t string -s A.jpg
    done; done
}

# Imitación fiel del bucle de Variety (scripts/set_wallpaper, sección XFCE).
variety() {
    echo -e "$(date +%s.%N)\tMARK\text-$1" >> "$WORK/marks.tsv"
    for i in $(xfconf-query -c $CH -p /backdrop -l | grep -E -e "screen.*/monitor.*image-path$" -e "screen.*/monitor.*/last-image$"); do
        xfconf-query -c $CH -p "$i" -n -t string -s ""
        xfconf-query -c $CH -p "$i" -s ""
        xfconf-query -c $CH -p "$i" -s "$1"
    done
    sleep 1.2
}

# Cambio deliberado: un solo workspace, todos sus monitores (diálogo o rotación de xfdesktop).
manual() {
    echo -e "$(date +%s.%N)\tMARK\tmanual-$2" >> "$WORK/marks.tsv"
    for m in $MONITORS; do xfconf-query -c $CH -p "$(key "$m" "$1")" -s "$2"; done
    sleep 1.2
}

# expect "descripción" A B C  -> ws0 debe ser A, ws1 B, ws2 C, en todos los monitores
expect() {
    local desc=$1; shift
    local w=0 bad=""
    for want in "$@"; do
        for m in $MONITORS; do
            got=$(xfconf-query -c $CH -p "$(key "$m" $w)")
            [ "$got" = "$want" ] || bad="$bad ws$w/$m=$got(esperado $want)"
        done
        w=$((w + 1))
    done
    if [ -z "$bad" ]; then echo "  PASS  $desc"; PASS=$((PASS + 1))
    else echo "  FAIL  $desc:$bad"; FAIL=$((FAIL + 1)); fi
}

start_guard() { python3 "$ROOT/bin/xfspaces" daemon 2>> "$WORK/guard.log" & GUARD=$!; sleep 1.5; }
stop_guard() { kill $GUARD; wait $GUARD 2>/dev/null; }
mode() { echo "$1" > "$XFSPACES_CONFIG/wallpaper.json"; rm -rf "$XFSPACES_STATE"; echo "== $2"; }

python3 "$HERE/xfconf-recorder.py" $CH > "$WORK/events.tsv" 2>/dev/null & REC=$!

# ---------------------------------------------------------------- per-workspace
reset_channel
mode '{"mode": "per-workspace", "fixed": [1]}' "Modo por workspace (ws1 rechaza)"
start_guard
variety V1.jpg;      expect "Variety V1: ws0 y ws2 la aceptan, ws1 no"   V1.jpg A.jpg  V1.jpg
manual 1 M1.jpg;     expect "Cambio manual en ws1 se respeta"           V1.jpg M1.jpg V1.jpg
variety V2.jpg;      expect "Variety V2: ws1 conserva su cambio manual"  V2.jpg M1.jpg V2.jpg
stop_guard

# ---------------------------------------------------------------- interleave
reset_channel
mode '{"mode": "interleave", "interleave": [0, 2]}' "Modo intercalado entre ws0 y ws2 (ws1 fijo)"
start_guard
variety V1.jpg;      expect "1er cambio: solo ws0"                       V1.jpg A.jpg  A.jpg
variety V2.jpg;      expect "2º cambio: solo ws2"                        V1.jpg A.jpg  V2.jpg
variety V3.jpg;      expect "3er cambio: vuelve a ws0"                   V3.jpg A.jpg  V2.jpg
stop_guard; start_guard
variety V4.jpg;      expect "Tras reiniciar el guardián, sigue el turno (ws2)" V3.jpg A.jpg V4.jpg
manual 2 M2.jpg;     expect "Cambio manual en ws2 se respeta"            V3.jpg A.jpg  M2.jpg
variety V5.jpg;      expect "El cambio manual no consume turno (ws0)"    V5.jpg A.jpg  M2.jpg
stop_guard

reset_channel
mode '{"mode": "interleave"}' "Modo intercalado sin lista (todos los workspaces)"
start_guard
variety V1.jpg;      expect "1er cambio: ws0"                            V1.jpg A.jpg  A.jpg
variety V2.jpg;      expect "2º cambio: ws1"                             V1.jpg V2.jpg A.jpg
variety V3.jpg;      expect "3er cambio: ws2"                            V1.jpg V2.jpg V3.jpg
variety V4.jpg;      expect "4º cambio: vuelve a ws0"                    V4.jpg V2.jpg V3.jpg
stop_guard

# ---------------------------------------------------------------- visible
reset_channel
mode '{"mode": "visible"}' "Modo workspace visible"
start_guard
echo 1 > "$WORK/active"; variety V1.jpg; expect "Viendo ws1: solo ws1"   A.jpg  V1.jpg A.jpg
echo 0 > "$WORK/active"; variety V2.jpg; expect "Viendo ws0: solo ws0"   V2.jpg V1.jpg A.jpg
echo 2 > "$WORK/active"; manual 0 M0.jpg; expect "Cambio manual en ws0 (sin estar ahí) se respeta" M0.jpg V1.jpg A.jpg
stop_guard

# ---------------------------------------------------------------- activar en vivo
reset_channel
mode '{"mode": "per-workspace", "fixed": [1]}' "Activar y desactivar sin reiniciar el daemon"
features false
start_guard
variety V1.jpg;      expect "Desactivado: Variety cambia todos"           V1.jpg V1.jpg V1.jpg
features true; sleep 0.5
variety V2.jpg;      expect "Activado en vivo: ws1 fijo conserva V1"     V2.jpg V1.jpg V2.jpg
swm=$(xfconf-query -c $CH -p /backdrop/single-workspace-mode 2>/dev/null)
[ "$swm" = false ] && { echo "  PASS  Desmarca 'Aplicar a todos los espacios de trabajo'"; PASS=$((PASS + 1)); } \
                   || { echo "  FAIL  single-workspace-mode = '$swm'"; FAIL=$((FAIL + 1)); }
echo '{"mode": "interleave"}' > "$XFSPACES_CONFIG/wallpaper.json"; rm -rf "$XFSPACES_STATE"
variety V3.jpg;      expect "Cambio de modo en vivo: intercalado, ws0"   V3.jpg V1.jpg V2.jpg
features false; sleep 0.5
variety V4.jpg;      expect "Desactivado en vivo: Variety cambia todos"   V4.jpg V4.jpg V4.jpg
stop_guard
features true

# ---------------------------------------------------------------- archivos reales
# Imita a Variety: crea una copia temporal nueva, la aplica y borra la anterior.
IMG=$WORK/img; mkdir -p "$IMG"
PREV=""
variety_file() {
    echo "$1" > "$IMG/tmp-$1.jpg"
    variety "$IMG/tmp-$1.jpg"
    [ -n "$PREV" ] && rm -f "$PREV"
    PREV="$IMG/tmp-$1.jpg"
    sleep 0.5
}
reset_files() {
    rm -rf "$IMG" "$WORK/data"; mkdir -p "$IMG"
    echo "$1" > "$IMG/tmp-$1.jpg"; PREV="$IMG/tmp-$1.jpg"
    xfconf-query -c $CH -p /backdrop -r -R 2>/dev/null
    for m in $MONITORS; do for w in 0 1 2; do
        xfconf-query -c $CH -p "$(key "$m" $w)" -n -t string -s "$IMG/tmp-$1.jpg"
    done; done
}
# expect_content "desc" c0 c1 c2: el archivo de cada clave existe y contiene cN
expect_content() {
    local desc=$1; shift
    local w=0 bad=""
    for want in "$@"; do
        for m in $MONITORS; do
            f=$(xfconf-query -c $CH -p "$(key "$m" $w)")
            got=$(cat "$f" 2>/dev/null || echo "<no existe>")
            [ "$got" = "$want" ] || bad="$bad ws$w/$m=$got(esperado $want)"
        done
        w=$((w + 1))
    done
    if [ -z "$bad" ]; then echo "  PASS  $desc"; PASS=$((PASS + 1))
    else echo "  FAIL  $desc:$bad"; FAIL=$((FAIL + 1)); fi
}

reset_files v0
mode '{"mode": "interleave"}' "Archivos reales: intercalado, el servicio borra la imagen anterior"
start_guard
variety_file v1; expect_content "v1 a ws0; ws1 y ws2 conservan v0 aunque se borró"   v1 v0 v0
variety_file v2; expect_content "v2 a ws1; ws0 conserva v1 aunque se borró"          v1 v2 v0
variety_file v3; expect_content "v3 a ws2"                                           v1 v2 v3
stop_guard; start_guard
variety_file v4; expect_content "Tras reiniciar, las copias siguen y v4 va a ws0"   v4 v2 v3
n=$(ls "$WORK/data" | wc -l)
[ "$n" -le 3 ] && { echo "  PASS  Copias de respaldo sin acumularse ($n archivos)"; PASS=$((PASS + 1)); } \
               || { echo "  FAIL  Se acumulan copias ($n archivos)"; FAIL=$((FAIL + 1)); }
stop_guard

reset_files v0
mode '{"mode": "per-workspace", "fixed": [1]}' "Archivos reales: por workspace, ws1 fijo"
start_guard
variety_file v1; expect_content "ws1 fijo conserva v0 aunque se borró"               v1 v0 v1
variety_file v2; expect_content "Segundo cambio: ws1 sigue con v0"                   v2 v0 v2
mf=$(xfconf-query -c $CH -p "$(key "$(echo "$MONITORS" | head -1)" 1)")
echo "    (ws1 apunta a: $mf)"
stop_guard

kill $REC; wait 2>/dev/null
xfconf-query -c $CH -p /backdrop -r -R

echo "== Exposición a fondos ajenos (tiempo que una clave tuvo una imagen que luego se deshizo)"
python3 - "$WORK/events.tsv" "$WORK/marks.tsv" <<'EOF'
import sys
ev = sorted((float(t), p, v) for f in sys.argv[1:] for t, p, v in
            (l.rstrip("\n").split("\t") for l in open(f) if l.strip()))
marks = [t for t, p, v in ev if p == "MARK"]
worst, n = 0.0, 0
for i, (t0, p0, v0) in enumerate(e for e in ev if e[1] == "MARK"):
    if not v0.startswith("ext-"):
        continue
    t1 = marks[i + 1] if i + 1 < len(marks) else float("inf")
    before = {}
    for t, p, v in ev:
        if t < t0 and p != "MARK": before[p] = v
    win = [(t, p, v) for t, p, v in ev if t0 < t < t1 and p != "MARK"]
    for p in {p for _, p, _ in win}:
        seq = [(t, v) for t, q, v in win if q == p]
        if seq[-1][1] != before.get(p):
            continue                    # clave que aceptó el cambio
        n += 1
        bad = None
        for t, v in seq:
            if v != before.get(p) and bad is None: bad = t
            if v == before.get(p) and bad is not None:
                worst = max(worst, t - bad); bad = None
print(f"  {n} claves protegidas en ráfagas externas; peor exposición: {worst*1000:.1f} ms")
EOF
echo "== Resultado: $PASS PASS, $FAIL FAIL   (registro del guardián: $WORK/guard.log)"
[ $FAIL -eq 0 ]
