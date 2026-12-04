#!/bin/bash
# Instala xfspaces para el usuario actual. Si encuentra una instalación de
# sticky-windows (el nombre anterior del proyecto), la migra.
#   ./install.sh            instala y arranca el daemon
#   ./install.sh --panel    además agrega el ícono al panel (Generic Monitor)
#   ./install.sh --remove   detiene y desinstala todo (conserva la configuración)
# Si están las dependencias de compilación, también compila e instala el plugin
# del panel (panel-plugin/) en ~/.local.
set -eu

SRC_DIR=$(cd "$(dirname "$0")" && pwd)
BIN="$HOME/.local/bin/xfspaces"
CONF_DIR="${XDG_CONFIG_HOME:-$HOME/.config}"
APP_CONF="$CONF_DIR/xfspaces"
AUTOSTART="$CONF_DIR/autostart/xfspaces.desktop"
# Instalación anterior, con el nombre sticky-windows.
OLD_BIN="$HOME/.local/bin/sticky-windows"
OLD_CONF="$CONF_DIR/sticky-windows"
OLD_AUTOSTART="$CONF_DIR/autostart/sticky-windows.desktop"
XQ="xfconf-query -c xfce4-panel"
# El plugin del panel. xfce4-panel busca los plugins de ~/.local/share en
# ~/.local/<libdir del panel sin el prefijo>, p. ej. ~/.local/lib/x86_64-linux-gnu.
PLUGIN_DESKTOP="${XDG_DATA_HOME:-$HOME/.local/share}/xfce4/panel/plugins/xfspaces.desktop"
PLUGIN_BUILD="$SRC_DIR/build"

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

panel_running() { pgrep -u "$USER" -x xfce4-panel >/dev/null; }

# Cierra el panel, ejecuta la edición dada y lo vuelve a abrir.
# El panel guarda toda su configuración desde memoria al cerrarse o reiniciarse:
# un cambio hecho en xfconf con el panel abierto se pierde. Por eso se edita con
# el panel cerrado (y después de que guardó su estado).
with_panel_stopped() {
    local was_running=no
    if panel_running; then
        was_running=yes
        in_session timeout 10 xfce4-panel --quit || true
        for _ in $(seq 40); do panel_running || break; sleep 0.25; done
        if panel_running; then
            echo "ERROR: el panel no se cerró; no lo modifico." >&2
            return 1
        fi
    fi
    "$@"
    [ "$was_running" = yes ] || return 0
    in_session setsid -f xfce4-panel >/dev/null 2>&1
    for _ in $(seq 40); do panel_running && return 0; sleep 0.25; done
    echo "ERROR: el panel no volvió a arrancar. Ejecuta 'xfce4-panel &' a mano." >&2
    return 1
}

backup_panel() {
    mkdir -p "$APP_CONF"
    PANEL_BACKUP="$APP_CONF/panel-backup-$(date +%Y%m%d-%H%M%S).txt"
    $XQ -l -v > "$PANEL_BACKUP"
}

# Id del plugin genmon que ejecuta el comando dado ("<ruta> genmon"), si existe.
genmon_plugin_id() {
    $XQ -l -v 2>/dev/null | awk -v b="$1" '
        $1 ~ /^\/plugins\/plugin-[0-9]+\/command$/ && index($0, b " genmon") {
            split($1, p, "/"); sub("plugin-", "", p[3]); print p[3]; exit }'
}
panel_plugin_id() { genmon_plugin_id "$BIN"; }

# Nombres de los paneles (panel-1, panel-2...). /panels guarda solo los números.
panel_names() { $XQ -p /panels 2>/dev/null | grep -E '^[0-9]+$' | sed 's/^/panel-/'; }

# Reemplaza el arreglo plugin-ids de un panel por los ids dados.
set_plugin_ids() {
    panel=$1; shift
    args=""
    for i in "$@"; do args="$args -t int -s $i"; done
    # shellcheck disable=SC2086
    $XQ -p "/panels/$panel/plugin-ids" --force-array $args
}

# Ids de los plugins xfspaces (el del panel, no el genmon) agregados a algún panel.
xfspaces_plugin_ids() {
    $XQ -l -v 2>/dev/null | awk '$1 ~ /^\/plugins\/plugin-[0-9]+$/ && $2 == "xfspaces" {
        sub("/plugins/plugin-", "", $1); print $1 }'
}

# Quita del panel los plugins con los ids dados.
edit_remove() {
    local id panel ids
    backup_panel
    for id in "$@"; do
        for panel in $(panel_names); do
            ids=$($XQ -p "/panels/$panel/plugin-ids" 2>/dev/null | grep -E '^[0-9]+$' || true)
            echo "$ids" | grep -qx "$id" || continue
            # shellcheck disable=SC2046
            set_plugin_ids "$panel" $(echo "$ids" | grep -vx "$id")
        done
        $XQ -p "/plugins/plugin-$id" -r -R
    done
}

# Quita el ícono genmon y los plugins xfspaces: sin sus archivos, el panel
# mostraría un diálogo de error por cada uno.
panel_remove() {
    local ids
    ids="$(panel_plugin_id) $(xfspaces_plugin_ids)"
    [ -n "${ids// /}" ] || return 0
    # shellcheck disable=SC2086
    with_panel_stopped edit_remove $ids
    echo "xfspaces quitado del panel. Respaldo del panel: $PANEL_BACKUP"
}

# Compila e instala el plugin del panel en ~/.local. Devuelve 1 si no se pudo.
plugin_install() {
    local missing="" pkg libdir prefix old new
    command -v meson >/dev/null && command -v ninja >/dev/null || missing="meson ninja-build"
    for pkg in libxfce4panel-2.0:libxfce4panel-2.0-dev libxfconf-0:libxfconf-0-dev \
               libwnck-3.0:libwnck-3-dev gtk+-3.0:libgtk-3-dev; do
        pkg-config --exists "${pkg%%:*}" 2>/dev/null || missing="$missing ${pkg##*:}"
    done
    if [ -n "$missing" ]; then
        echo "Plugin del panel: no se compila; faltan paquetes. Para instalarlo:"
        echo "  sudo apt install build-essential$missing && ./install.sh"
        return 1
    fi
    libdir=$(pkg-config --variable=libdir libxfce4panel-2.0)
    prefix=$(pkg-config --variable=prefix libxfce4panel-2.0)
    libdir=${libdir#"$prefix"/}
    old=$(cat "$HOME/.local/$libdir/xfce4/panel/plugins/libxfspaces.so" 2>/dev/null | md5sum)
    if [ -f "$PLUGIN_BUILD/build.ninja" ]; then
        meson setup --reconfigure "$PLUGIN_BUILD" "$SRC_DIR" --prefix="$HOME/.local" \
            --libdir="$libdir" --buildtype=release >/dev/null
    else
        meson setup "$PLUGIN_BUILD" "$SRC_DIR" --prefix="$HOME/.local" \
            --libdir="$libdir" --buildtype=release >/dev/null
    fi
    ninja -C "$PLUGIN_BUILD" >/dev/null
    meson install -C "$PLUGIN_BUILD" --no-rebuild >/dev/null
    new=$(md5sum < "$HOME/.local/$libdir/xfce4/panel/plugins/libxfspaces.so")
    if [ "$old" != "$new" ] && panel_running; then
        # El panel detecta plugins nuevos (y carga los cambiados) al reiniciar.
        in_session xfce4-panel -r || true
    fi
    echo "Plugin del panel instalado. Agrégalo en Panel → Añadir nuevos elementos → xfspaces."
}

plugin_uninstall() {
    local libdir prefix
    rm -f "$PLUGIN_DESKTOP"
    if pkg-config --exists libxfce4panel-2.0 2>/dev/null; then
        libdir=$(pkg-config --variable=libdir libxfce4panel-2.0)
        prefix=$(pkg-config --variable=prefix libxfce4panel-2.0)
        rm -f "$HOME/.local/${libdir#"$prefix"/}/xfce4/panel/plugins/libxfspaces.so"
    else
        rm -f "$HOME"/.local/lib/*/xfce4/panel/plugins/libxfspaces.so \
              "$HOME"/.local/lib/xfce4/panel/plugins/libxfspaces.so
    fi
}

panel_add() {
    if [ -n "$(panel_plugin_id)" ]; then
        echo "El ícono ya está en el panel."
        return 0
    fi
    with_panel_stopped edit_add
    echo "Ícono agregado en $target (plugin-$new). Respaldo del panel: $PANEL_BACKUP"
}

edit_add() {
    backup_panel
    # Nuevo id: el mayor existente + 1.
    new=$($XQ -l | sed -n 's|^/plugins/plugin-\([0-9]*\)$|\1|p' | sort -n | tail -1)
    new=$((new + 1))

    # Panel y posición: justo antes de la bandeja del sistema; si no hay, al final del panel-1.
    tray=$($XQ -l -v | awk '$1 ~ /^\/plugins\/plugin-[0-9]+$/ && $2 == "systray" {
        sub("/plugins/plugin-", "", $1); print $1; exit }')
    target=panel-1
    if [ -n "$tray" ]; then
        for panel in $(panel_names); do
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
}

# ¿Se desactivó el Autoarranque? XFCE lo marca con Hidden=true en el .desktop.
autostart_hidden() {
    local f
    for f in "$AUTOSTART" "$OLD_AUTOSTART"; do
        [ -f "$f" ] && grep -qi '^Hidden=true' "$f" && return 0
    done
    return 1
}

# Migra una instalación de sticky-windows: lista, respaldos, panel y Autoarranque.
migrate_old() {
    [ -e "$OLD_BIN" ] || [ -d "$OLD_CONF" ] || [ -e "$OLD_AUTOSTART" ] || return 0
    echo "Migrando la instalación anterior (sticky-windows)..."
    if [ -x "$OLD_BIN" ]; then in_session "$OLD_BIN" stop >/dev/null 2>&1 || true; fi
    if [ -d "$OLD_CONF" ]; then
        mkdir -p "$APP_CONF"
        if [ -f "$OLD_CONF/apps.json" ] && [ ! -f "$APP_CONF/sticky.json" ]; then
            cp "$OLD_CONF/apps.json" "$APP_CONF/sticky.json"
            echo "  lista de ventanas fijas → $APP_CONF/sticky.json"
        fi
        for f in "$OLD_CONF"/panel-backup-*.txt; do
            if [ -f "$f" ]; then mv "$f" "$APP_CONF/"; fi
        done
        if [ -f "$APP_CONF/sticky.json" ]; then rm -f "$OLD_CONF/apps.json"; fi
        rmdir "$OLD_CONF" 2>/dev/null || echo "  (quedan archivos en $OLD_CONF; no los borro)"
    fi
    rm -f "$OLD_BIN" "$OLD_AUTOSTART"
}

# El ícono del panel de sticky-windows pasa a ejecutar el comando nuevo.
edit_migrate() {
    local old
    backup_panel
    old=$(genmon_plugin_id "$OLD_BIN")
    [ -n "$old" ] || return 0
    $XQ -p "/plugins/plugin-$old/command" -s "$BIN genmon"
}

migrate_panel() {
    [ -n "$(genmon_plugin_id "$OLD_BIN")" ] || return 0
    with_panel_stopped edit_migrate
    echo "  ícono del panel → $BIN genmon (respaldo: $PANEL_BACKUP)"
}

if [ "${1:-}" = "--remove" ]; then
    panel_remove
    if [ -x "$BIN" ]; then
        # Los íconos guardados de otros workspaces vuelven al escritorio.
        if grep -q '"icons": true' "$APP_CONF/features.json" 2>/dev/null ||
           [ -d "${XDG_DATA_HOME:-$HOME/.local/share}/xfspaces/desktops" ]; then
            in_session "$BIN" icons off || true
        fi
        in_session "$BIN" stop || true
    fi
    rm -f "$BIN" "$AUTOSTART"
    plugin_uninstall
    echo "Desinstalado. La configuración sigue en $APP_CONF"
    exit 0
fi

HIDDEN=no
if autostart_hidden; then HIDDEN=yes; fi

mkdir -p "$(dirname "$BIN")" "$(dirname "$AUTOSTART")"
install -m 755 "$SRC_DIR/xfspaces" "$BIN"
migrate_old

{
    echo "[Desktop Entry]"
    echo "Type=Application"
    echo "Name=xfspaces"
    echo "Comment=Mejoras de workspaces para XFCE: ventanas fijas recordadas, fondos e íconos por workspace"
    echo "Exec=$BIN daemon"
    echo "Icon=view-pin"
    echo "Terminal=false"
    echo "OnlyShowIn=XFCE;"
    echo "X-GNOME-Autostart-enabled=true"
    if [ "$HIDDEN" = yes ]; then echo "Hidden=true"; fi
} > "$AUTOSTART"
if [ "$HIDDEN" = yes ]; then echo "El Autoarranque estaba desactivado; lo dejo desactivado."; fi

in_session "$BIN" stop >/dev/null
in_session "$BIN" start

migrate_panel
if [ "${1:-}" = "--panel" ]; then panel_add; fi
plugin_install || true

case ":$PATH:" in
    *":$HOME/.local/bin:"*) ;;
    *) echo "Aviso: ~/.local/bin no está en tu PATH; usa $BIN" ;;
esac
echo "Listo. Actívalo/desactívalo en Sesión e inicio → Autoarranque de aplicaciones."
