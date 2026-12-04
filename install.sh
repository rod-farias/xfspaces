#!/bin/bash
# Instala sticky-windows para el usuario actual.
#   ./install.sh            instala y arranca el daemon
#   ./install.sh --panel    además agrega el ícono al panel (Generic Monitor)
#   ./install.sh --remove   detiene y desinstala todo (conserva la lista recordada)
set -eu

SRC_DIR=$(cd "$(dirname "$0")" && pwd)
BIN="$HOME/.local/bin/sticky-windows"
CONF_DIR="${XDG_CONFIG_HOME:-$HOME/.config}"
AUTOSTART="$CONF_DIR/autostart/sticky-windows.desktop"
XQ="xfconf-query -c xfce4-panel"

# Ejecuta un comando con el entorno real de la sesión XFCE. Evita heredar
# variables ajenas (p. ej. las de un VS Code instalado como snap), que pueden
# impedir que el panel vuelva a arrancar.
in_session() {
    local sp
    sp=$(pgrep -u "$USER" -x xfce4-session | head -1)
    if [ -n "$sp" ] && [ -r "/proc/$sp/environ" ]; then
        local -a envv
        mapfile -d '' envv < "/proc/$sp/environ"
        (cd "$HOME" && env -i "${envv[@]}" "$@")
    else
        "$@"
    fi
}

# Reinicia el panel y comprueba que vuelva; si no, lo lanza de nuevo.
restart_panel() {
    in_session timeout 10 xfce4-panel -r || true
    for _ in 1 2 3 4 5 6 7 8 9 10; do
        sleep 0.5
        pgrep -u "$USER" -x xfce4-panel >/dev/null && return 0
    done
    echo "El panel no volvió solo; lanzándolo de nuevo..."
    in_session setsid -f xfce4-panel >/dev/null 2>&1
    sleep 2
    pgrep -u "$USER" -x xfce4-panel >/dev/null || {
        echo "ERROR: el panel no arrancó. Ejecuta 'xfce4-panel &' a mano." >&2
        return 1
    }
}

# Id del plugin genmon que ejecuta sticky-windows, si existe.
panel_plugin_id() {
    $XQ -l -v 2>/dev/null | awk -v b="$BIN" '
        $1 ~ /^\/plugins\/plugin-[0-9]+\/command$/ && index($0, b " genmon") {
            split($1, p, "/"); sub("plugin-", "", p[3]); print p[3]; exit }'
}

# Reemplaza el arreglo plugin-ids de un panel por los ids dados.
set_plugin_ids() {
    panel=$1; shift
    args=""
    for i in "$@"; do args="$args -t int -s $i"; done
    # shellcheck disable=SC2086
    $XQ -p "/panels/$panel/plugin-ids" --force-array $args
}

panel_remove() {
    id=$(panel_plugin_id)
    [ -n "$id" ] || return 0
    for panel in $($XQ -p /panels | grep -o 'panel-[0-9]*' || true); do
        ids=$($XQ -p "/panels/$panel/plugin-ids" 2>/dev/null | grep -E '^[0-9]+$' || true)
        echo "$ids" | grep -qx "$id" || continue
        set_plugin_ids "$panel" $(echo "$ids" | grep -vx "$id")
    done
    $XQ -p "/plugins/plugin-$id" -r -R
    restart_panel
    echo "Ícono quitado del panel."
}

panel_add() {
    if [ -n "$(panel_plugin_id)" ]; then
        echo "El ícono ya está en el panel."
        return 0
    fi
    mkdir -p "$CONF_DIR/sticky-windows"
    backup="$CONF_DIR/sticky-windows/panel-backup-$(date +%Y%m%d-%H%M%S).txt"
    $XQ -l -v > "$backup"

    # Nuevo id: el mayor existente + 1.
    new=$($XQ -l | sed -n 's|^/plugins/plugin-\([0-9]*\)$|\1|p' | sort -n | tail -1)
    new=$((new + 1))

    # Panel y posición: justo antes de la bandeja del sistema; si no hay, al final del panel-1.
    tray=$($XQ -l -v | awk '$1 ~ /^\/plugins\/plugin-[0-9]+$/ && $2 == "systray" {
        sub("/plugins/plugin-", "", $1); print $1; exit }')
    target=panel-1
    if [ -n "$tray" ]; then
        for panel in $($XQ -p /panels | grep -o 'panel-[0-9]*'); do
            if $XQ -p "/panels/$panel/plugin-ids" | grep -qx "$tray"; then target=$panel; break; fi
        done
    fi

    $XQ -p "/plugins/plugin-$new" -n -t string -s genmon
    $XQ -p "/plugins/plugin-$new/command" -n -t string -s "$BIN genmon"
    $XQ -p "/plugins/plugin-$new/update-period" -n -t int -s 5000
    $XQ -p "/plugins/plugin-$new/use-label" -n -t bool -s false

    ids=$($XQ -p "/panels/$target/plugin-ids" | grep -E '^[0-9]+$')
    newids=""
    placed=no
    for i in $ids; do
        if [ "$i" = "$tray" ] && [ $placed = no ]; then newids="$newids $new"; placed=yes; fi
        newids="$newids $i"
    done
    [ $placed = yes ] || newids="$newids $new"
    # shellcheck disable=SC2086
    set_plugin_ids "$target" $newids

    restart_panel
    echo "Ícono agregado en $target (plugin-$new). Respaldo del panel: $backup"
}

if [ "${1:-}" = "--remove" ]; then
    panel_remove
    [ -x "$BIN" ] && "$BIN" stop || true
    rm -f "$BIN" "$AUTOSTART"
    echo "Desinstalado. La lista sigue en $CONF_DIR/sticky-windows/apps.json"
    exit 0
fi

mkdir -p "$(dirname "$BIN")" "$(dirname "$AUTOSTART")"
install -m 755 "$SRC_DIR/sticky-windows" "$BIN"

cat > "$AUTOSTART" <<EOF
[Desktop Entry]
Type=Application
Name=Ventanas fijas recordadas
Comment=Recuerda qué apps se muestran en todos los workspaces
Exec=$BIN daemon
Icon=view-pin
Terminal=false
OnlyShowIn=XFCE;
X-GNOME-Autostart-enabled=true
EOF

"$BIN" stop >/dev/null
in_session "$BIN" start

[ "${1:-}" = "--panel" ] && panel_add

case ":$PATH:" in
    *":$HOME/.local/bin:"*) ;;
    *) echo "Aviso: ~/.local/bin no está en tu PATH; usa $BIN" ;;
esac
echo "Listo. Actívalo/desactívalo en Sesión e inicio → Autoarranque de aplicaciones."
