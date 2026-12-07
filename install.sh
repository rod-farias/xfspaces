#!/bin/bash
# Instala xfspaces para el usuario actual. Si encuentra una instalación de
# sticky-windows (el nombre anterior del proyecto), la migra.
#   ./install.sh            instala y arranca el daemon
#   ./install.sh --panel    además agrega el plugin al panel, en lugar del
#                           selector de workspaces de XFCE
#   ./install.sh --remove   detiene y desinstala todo (conserva la configuración)
# Si están las dependencias de compilación, también compila e instala el plugin
# del panel (panel-plugin/) en ~/.local.
set -eu

SRC_DIR=$(cd "$(dirname "$0")" && pwd)
BIN="$HOME/.local/bin/xfspaces"
# El paquete de Python (xfspaces/): bin/xfspaces lo busca en ../lib/xfspaces.
LIB_DIR="$HOME/.local/lib/xfspaces"
CONF_DIR="${XDG_CONFIG_HOME:-$HOME/.config}"
APP_CONF="$CONF_DIR/xfspaces"
AUTOSTART="$CONF_DIR/autostart/xfspaces.desktop"
# El ícono en la bandeja de estado (xfspaces tray on), si se activó.
TRAY_AUTOSTART="$CONF_DIR/autostart/xfspaces-tray.desktop"
# Instalación anterior, con el nombre sticky-windows.
OLD_BIN="$HOME/.local/bin/sticky-windows"
OLD_CONF="$CONF_DIR/sticky-windows"
OLD_AUTOSTART="$CONF_DIR/autostart/sticky-windows.desktop"
XQ="xfconf-query -c xfce4-panel"
# El plugin del panel. xfce4-panel busca los plugins de ~/.local/share en
# ~/.local/<libdir del panel sin el prefijo>, p. ej. ~/.local/lib/x86_64-linux-gnu.
PLUGIN_DESKTOP="${XDG_DATA_HOME:-$HOME/.local/share}/xfce4/panel/plugins/xfspaces.desktop"
PLUGIN_BUILD="$SRC_DIR/build"
LOCALE_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/locale"
# El lanzador de Propiedades, en el menú de aplicaciones y en el Gestor de
# configuración de XFCE (data/xfspaces-preferences.desktop).
LAUNCHER="${XDG_DATA_HOME:-$HOME/.local/share}/applications/xfspaces-preferences.desktop"
# El ícono de xfspaces (icons/): a color y simbólico.
ICON_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/scalable/apps"

# Mensajes traducidos (gettext, po/): la traducción se compila a una carpeta
# temporal, para que el instalador ya hable el idioma del escritorio. Sin
# gettext.sh o msgfmt, los mensajes quedan en inglés.
export TEXTDOMAIN=xfspaces
LOCALE_TMP=$(mktemp -d)
trap 'rm -rf "$LOCALE_TMP"' EXIT
if command -v msgfmt >/dev/null; then
    for po in "$SRC_DIR"/po/*.po; do
        lang=$(basename "$po" .po)
        mkdir -p "$LOCALE_TMP/$lang/LC_MESSAGES"
        msgfmt -o "$LOCALE_TMP/$lang/LC_MESSAGES/xfspaces.mo" "$po" 2>/dev/null || true
    done
fi
export TEXTDOMAINDIR="$LOCALE_TMP"
if command -v gettext.sh >/dev/null; then
    # shellcheck disable=SC1091
    . gettext.sh
else
    gettext() { printf '%s' "$1"; }
    eval_gettext() { eval "printf '%s' \"$1\""; }
fi

# Instala el programa: el paquete (en una carpeta nueva que después reemplaza a
# la anterior, sin mezclar archivos de dos versiones) y el lanzador.
program_install() {
    local f
    rm -rf "$LIB_DIR.new"
    (cd "$SRC_DIR" && find xfspaces -name '*.py') | while read -r f; do
        install -D -m 644 "$SRC_DIR/$f" "$LIB_DIR.new/$f"
    done
    rm -rf "$LIB_DIR"
    mv "$LIB_DIR.new" "$LIB_DIR"
    install -m 755 "$SRC_DIR/bin/xfspaces" "$BIN"
}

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
            echo "$(gettext "ERROR: the panel did not close; I am not modifying it.")" >&2
            return 1
        fi
    fi
    "$@"
    [ "$was_running" = yes ] || return 0
    in_session setsid -f xfce4-panel >/dev/null 2>&1
    for _ in $(seq 40); do panel_running && return 0; sleep 0.25; done
    echo "$(gettext "ERROR: the panel did not start again. Run 'xfce4-panel &' by hand.")" >&2
    return 1
}

backup_panel() {
    mkdir -p "$APP_CONF"
    PANEL_BACKUP="$APP_CONF/panel-backup-$(date +%Y%m%d-%H%M%S).txt"
    $XQ -l -v > "$PANEL_BACKUP"
}

# Ids de los Generic Monitor que ejecutan "xfspaces genmon" (o "sticky-windows
# genmon"): el indicador de antes del plugin del panel. El comando ya no
# existe, así que el instalador los quita.
genmon_ids() {
    $XQ -l -v 2>/dev/null | awk '
        $1 ~ /^\/plugins\/plugin-[0-9]+\/command$/ \
            && $0 ~ /[ \/](xfspaces|sticky-windows) genmon *$/ {
            split($1, p, "/"); sub("plugin-", "", p[3]); print p[3] }'
}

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

# Ids de los plugins xfspaces agregados a algún panel.
xfspaces_plugin_ids() {
    $XQ -l -v 2>/dev/null | awk '$1 ~ /^\/plugins\/plugin-[0-9]+$/ && $2 == "xfspaces" {
        sub("/plugins/plugin-", "", $1); print $1 }'
}

# Quita del panel los plugins con los ids dados (con respaldo).
edit_remove() {
    backup_panel
    remove_ids "$@"
}

remove_ids() {
    local id panel ids
    for id in "$@"; do
        [ -n "$id" ] || continue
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
    ids="$(genmon_ids) $(xfspaces_plugin_ids)"
    [ -n "${ids// /}" ] || return 0
    # shellcheck disable=SC2086
    with_panel_stopped edit_remove $ids
    echo "$(eval_gettext 'xfspaces removed from the panel. Panel backup: $PANEL_BACKUP')"
}

# Compila e instala el plugin del panel en ~/.local. Devuelve 1 si no se pudo.
plugin_install() {
    local missing="" pkg libdir prefix old new
    command -v meson >/dev/null && command -v ninja >/dev/null || missing="meson ninja-build"
    # libxfce4panel-2.0-dev requiere libxfce4ui-2 en su .pc, pero en Ubuntu no
    # depende de libxfce4ui-2-dev: sin él, pkg-config no encuentra el panel.
    for pkg in libxfce4panel-2.0:libxfce4panel-2.0-dev libxfce4ui-2:libxfce4ui-2-dev \
               libxfconf-0:libxfconf-0-dev libwnck-3.0:libwnck-3-dev gtk+-3.0:libgtk-3-dev; do
        pkg-config --exists "${pkg%%:*}" 2>/dev/null || missing="$missing ${pkg##*:}"
    done
    if [ -n "$missing" ]; then
        echo "$(gettext "Panel plugin: not built; packages are missing. To install them:")"
        echo "  sudo apt install build-essential$missing && ./install.sh${1:+ $1}"
        return 1
    fi
    libdir=$(pkg-config --variable=libdir libxfce4panel-2.0)
    prefix=$(pkg-config --variable=prefix libxfce4panel-2.0)
    libdir=${libdir#"$prefix"/}
    old=$(cat "$HOME/.local/$libdir/xfce4/panel/plugins/libxfspaces.so" 2>/dev/null | md5sum)
    if [ -f "$PLUGIN_BUILD/build.ninja" ]; then
        meson setup --reconfigure "$PLUGIN_BUILD" "$SRC_DIR" --prefix="$HOME/.local" \
            --libdir="$libdir" --buildtype=release -Dprogram=false >/dev/null
    else
        meson setup "$PLUGIN_BUILD" "$SRC_DIR" --prefix="$HOME/.local" \
            --libdir="$libdir" --buildtype=release -Dprogram=false >/dev/null
    fi
    # solo el plugin: el programa lo instala este script. Una carpeta de
    # compilación anterior a la opción puede quedar con ella encendida.
    meson configure "$PLUGIN_BUILD" -Dprogram=false >/dev/null
    ninja -C "$PLUGIN_BUILD" >/dev/null
    meson install -C "$PLUGIN_BUILD" --no-rebuild >/dev/null
    # lo que dejó una compilación con la opción encendida (no lo lee nadie)
    rm -f "$HOME/.local/etc/xdg/autostart/xfspaces.desktop"
    rmdir -p "$HOME/.local/etc/xdg/autostart" 2>/dev/null || true
    new=$(md5sum < "$HOME/.local/$libdir/xfce4/panel/plugins/libxfspaces.so")
    if [ "$old" != "$new" ] && panel_running; then
        # El panel detecta plugins nuevos (y carga los cambiados) al reiniciar.
        in_session xfce4-panel -r || true
    fi
    if [ -z "$(xfspaces_plugin_ids)" ] && [ "${1:-}" != "--panel" ]; then
        echo "$(gettext "Panel plugin installed. Add it with ./install.sh --panel or in")"
        echo "$(gettext "Panel → Add New Items → xfspaces.")"
    else
        echo "$(gettext "Panel plugin installed.")"
    fi
}

# Las traducciones (po/), en ~/.local/share/locale: las que se compilaron al
# empezar. También las instala la compilación del plugin (meson).
locale_install() {
    local mo lang
    for mo in "$LOCALE_TMP"/*/LC_MESSAGES/xfspaces.mo; do
        [ -f "$mo" ] || continue
        lang=$(basename "$(dirname "$(dirname "$mo")")")
        install -D -m 644 "$mo" "$LOCALE_DIR/$lang/LC_MESSAGES/xfspaces.mo"
    done
}

# El lanzador, con la ruta del programa (el menú de aplicaciones no siempre
# tiene ~/.local/bin en el PATH).
launcher_install() {
    local exe=$BIN
    case "$exe" in *" "*) exe="\"$exe\"" ;; esac
    mkdir -p "$(dirname "$LAUNCHER")"
    sed "s|@BIN@|$exe|" "$SRC_DIR/data/xfspaces-preferences.desktop" > "$LAUNCHER"
    chmod 644 "$LAUNCHER"
}

icons_install() {
    local f
    for f in "$SRC_DIR"/icons/*.svg; do
        install -D -m 644 "$f" "$ICON_DIR/$(basename "$f")"
    done
    # Con un caché de íconos, GTK no vería los nuevos hasta actualizarlo.
    if [ -f "$ICON_DIR/../../icon-theme.cache" ] && command -v gtk-update-icon-cache >/dev/null; then
        gtk-update-icon-cache -q -t -f "$ICON_DIR/../.." || true
    fi
    icons_refresh
}
icons_uninstall() {
    local f
    for f in "$SRC_DIR"/icons/*.svg; do
        rm -f "$ICON_DIR/$(basename "$f")"
    done
    icons_refresh
}

# Los programas abiertos (el panel, su bandeja) vuelven a mirar el tema solo
# si cambia la fecha de su carpeta: un ícono nuevo en scalable/apps no la
# cambia, y la bandeja mostraría vacío el ícono de pausa hasta reiniciar.
icons_refresh() {
    touch "$ICON_DIR/../.." 2>/dev/null || true
}

locale_uninstall() {
    local lang
    for lang in $(grep -v '^#' "$SRC_DIR/po/LINGUAS" 2>/dev/null); do
        rm -f "$LOCALE_DIR/$lang/LC_MESSAGES/xfspaces.mo"
    done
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

# Id del primer selector de workspaces de XFCE (pager), si hay uno.
pager_plugin_id() {
    $XQ -l -v 2>/dev/null | awk '$1 ~ /^\/plugins\/plugin-[0-9]+$/ && $2 == "pager" {
        sub("/plugins/plugin-", "", $1); print $1 }' | sort -n | head -1
}

# Agrega el plugin xfspaces al panel. Reemplaza al selector de XFCE (en su
# mismo lugar y con su configuración), si lo hay; si no, lo pone al principio
# del panel-1.
panel_add() {
    if [ -n "$(xfspaces_plugin_ids)" ]; then
        echo "$(gettext "The plugin is already on the panel.")"
        return 0
    fi
    with_panel_stopped edit_add
    echo "$added $(eval_gettext 'Panel backup: $PANEL_BACKUP')"
}

edit_add() {
    local new pager target panel ids newids key value
    backup_panel
    pager=$(pager_plugin_id)

    # Nuevo id: el mayor existente + 1.
    new=$($XQ -l | sed -n 's|^/plugins/plugin-\([0-9]*\)$|\1|p' | sort -n | tail -1)
    new=$((new + 1))
    $XQ -p "/plugins/plugin-$new" -n -t string -s xfspaces

    target=panel-1
    if [ -n "$pager" ]; then
        # Las mismas propiedades que el selector de XFCE.
        for key in workspace-scrolling wrap-workspaces miniature-view numbering; do
            value=$($XQ -p "/plugins/plugin-$pager/$key" 2>/dev/null) || continue
            $XQ -p "/plugins/plugin-$new/$key" -n -t bool -s "$value"
        done
        if value=$($XQ -p "/plugins/plugin-$pager/rows" 2>/dev/null); then
            $XQ -p "/plugins/plugin-$new/rows" -n -t uint -s "$value"
        fi
        for panel in $(panel_names); do
            if $XQ -p "/panels/$panel/plugin-ids" | grep -qx "$pager"; then target=$panel; break; fi
        done
    fi

    # En el lugar del selector, o al principio.
    ids=$($XQ -p "/panels/$target/plugin-ids" | grep -E '^[0-9]+$' || true)
    newids=""
    if [ -n "$pager" ] && echo "$ids" | grep -qx "$pager"; then
        for i in $ids; do
            if [ "$i" = "$pager" ]; then newids="$newids $new"; else newids="$newids $i"; fi
        done
    else
        newids="$new $ids"
    fi
    # shellcheck disable=SC2086
    set_plugin_ids "$target" $newids

    # Ya no está en plugin-ids: solo falta borrar su configuración.
    if [ -n "$pager" ]; then $XQ -p "/plugins/plugin-$pager" -r -R; fi

    added=$(eval_gettext 'Plugin added to $target (plugin-$new).')
    if [ -n "$pager" ]; then
        added="$added $(eval_gettext 'It replaces the XFCE switcher (plugin-$pager).')"
    fi
}

# ¿Se desactivó el Autoarranque? XFCE lo marca con Hidden=true en el .desktop.
autostart_hidden() {
    local f
    for f in "$AUTOSTART" "$OLD_AUTOSTART"; do
        [ -f "$f" ] && grep -qi '^Hidden=true' "$f" && return 0
    done
    return 1
}

# Cierra el ícono de la bandeja de estado, si está abierto (sin cambiar la
# opción: la configuración se conserva al desinstalar).
tray_stop() {
    local pid
    pid=$(cat "${XDG_RUNTIME_DIR:-/tmp}/xfspaces-tray.pid" 2>/dev/null) || return 0
    if tr '\0' ' ' < "/proc/$pid/cmdline" 2>/dev/null | grep -q 'xfspaces tray'; then
        kill "$pid" 2>/dev/null || true
    fi
}

# Migra una instalación de sticky-windows: lista, respaldos, panel y Autoarranque.
migrate_old() {
    [ -e "$OLD_BIN" ] || [ -d "$OLD_CONF" ] || [ -e "$OLD_AUTOSTART" ] || return 0
    echo "$(gettext "Migrating the previous installation (sticky-windows)...")"
    if [ -x "$OLD_BIN" ]; then in_session "$OLD_BIN" stop >/dev/null 2>&1 || true; fi
    if [ -d "$OLD_CONF" ]; then
        mkdir -p "$APP_CONF"
        if [ -f "$OLD_CONF/apps.json" ] && [ ! -f "$APP_CONF/sticky.json" ]; then
            cp "$OLD_CONF/apps.json" "$APP_CONF/sticky.json"
            echo "  $(eval_gettext 'list of sticky windows → $APP_CONF/sticky.json')"
        fi
        for f in "$OLD_CONF"/panel-backup-*.txt; do
            if [ -f "$f" ]; then mv "$f" "$APP_CONF/"; fi
        done
        if [ -f "$APP_CONF/sticky.json" ]; then rm -f "$OLD_CONF/apps.json"; fi
        rmdir "$OLD_CONF" 2>/dev/null ||
            echo "  $(eval_gettext '(files remain in $OLD_CONF; I am not deleting them)')"
    fi
    rm -f "$OLD_BIN" "$OLD_AUTOSTART"
}

# Quita del panel el ícono de Generic Monitor de una versión anterior: su
# comando (xfspaces genmon) ya no existe. Lo reemplaza el plugin del panel.
genmon_remove() {
    local ids
    ids=$(genmon_ids)
    [ -n "$ids" ] || return 0
    # shellcheck disable=SC2086
    with_panel_stopped edit_remove $ids
    echo "$(eval_gettext 'The Generic Monitor icon of xfspaces was removed from the panel: the panel plugin replaces it (./install.sh --panel). Panel backup: $PANEL_BACKUP')"
}

# ¿Está instalado el paquete .deb de xfspaces (en /usr)?
deb_installed() {
    command -v dpkg-query >/dev/null &&
        [ "$(dpkg-query -W -f '${db:Status-Status}' xfspaces 2>/dev/null)" = installed ]
}

if [ "${1:-}" = "--remove" ] && deb_installed; then
    # Se pasa al paquete: se borra solo esta instalación. El plugin queda en
    # el panel (el del paquete lo reemplaza), los íconos de cada workspace
    # quedan donde están y el daemon del paquete sigue con ellos.
    if [ -x "$BIN" ]; then in_session "$BIN" stop >/dev/null || true; fi
    tray_stop
    hidden=no
    if autostart_hidden; then hidden=yes; fi
    rm -f "$BIN" "$AUTOSTART" "$TRAY_AUTOSTART"
    rm -rf "$LIB_DIR"
    plugin_uninstall
    locale_uninstall
    icons_uninstall
    rm -f "$LAUNCHER"
    # rige la entrada de Autoarranque del paquete; si la tuya estaba apagada, sigue apagada
    if [ "$hidden" = yes ]; then /usr/bin/xfspaces autostart off >/dev/null || true; fi
    in_session /usr/bin/xfspaces start >/dev/null || true
    if grep -q '"tray": true' "$APP_CONF/features.json" 2>/dev/null; then
        in_session /usr/bin/xfspaces tray on >/dev/null || true
    fi
    echo "$(gettext "Removed the installation in ~/.local; the xfspaces package stays. Restart the panel (xfce4-panel -r) to load its plugin.")"
    exit 0
fi

if [ "${1:-}" != "--remove" ] && deb_installed; then
    echo "$(gettext "xfspaces is installed as a package (.deb). Use only one: update it with a newer package, or uninstall it (sudo apt remove xfspaces) before using install.sh.")" >&2
    exit 1
fi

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
    tray_stop
    rm -f "$BIN" "$AUTOSTART" "$TRAY_AUTOSTART"
    rm -rf "$LIB_DIR"
    plugin_uninstall
    locale_uninstall
    icons_uninstall
    rm -f "$LAUNCHER"
    echo "$(eval_gettext 'Uninstalled. The settings are still in $APP_CONF')"
    exit 0
fi

HIDDEN=no
if autostart_hidden; then HIDDEN=yes; fi

mkdir -p "$(dirname "$BIN")" "$(dirname "$AUTOSTART")"
program_install
locale_install
icons_install
launcher_install
migrate_old

{
    echo "[Desktop Entry]"
    echo "Type=Application"
    echo "Name=xfspaces"
    echo "Comment=Workspace improvements for XFCE: application workspaces, per-workspace wallpapers and icons"
    echo "Comment[es]=Mejoras de workspaces para XFCE: workspace de cada aplicación, fondos e íconos por workspace"
    echo "Exec=$BIN daemon"
    echo "Icon=xfspaces"
    echo "Terminal=false"
    echo "OnlyShowIn=XFCE;"
    echo "X-GNOME-Autostart-enabled=true"
    if [ "$HIDDEN" = yes ]; then echo "Hidden=true"; fi
} > "$AUTOSTART"
if [ "$HIDDEN" = yes ]; then echo "$(gettext "Autostart was turned off; I am leaving it off.")"; fi

in_session "$BIN" stop >/dev/null
in_session "$BIN" start
# El ícono de la bandeja, si está activado: de nuevo, con el programa nuevo.
if grep -q '"tray": true' "$APP_CONF/features.json" 2>/dev/null; then
    in_session "$BIN" tray on >/dev/null || true
fi

genmon_remove
if plugin_install "${1:-}"; then
    if [ "${1:-}" = "--panel" ]; then panel_add; fi
elif [ "${1:-}" = "--panel" ]; then
    echo "$(gettext "Not adding the plugin to the panel: install the packages above first.")"
fi

case ":$PATH:" in
    *":$HOME/.local/bin:"*) ;;
    *) echo "$(eval_gettext 'Warning: ~/.local/bin is not in your PATH; use $BIN')" ;;
esac
echo "$(gettext "Done. Turn it on/off in Session and Startup → Application Autostart.")"
