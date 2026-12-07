#!/usr/bin/env bash
set -uo pipefail

DATA_DIR="$HOME/.local/share/live-mich-wallpaper"
PID_FILE="$DATA_DIR/daemon.pid"
APPS_DIR="$HOME/.local/share/applications"
DESKTOP_FILE="$APPS_DIR/live-mich-wallpaper.desktop"
ICONS_DIR="$HOME/.local/share/icons/hicolor"
AUTOSTART_FILE="${XDG_CONFIG_HOME:-$HOME/.config}/autostart/live-mich-wallpaper.desktop"

is_our_daemon() {
    local arguments
    arguments="$(tr '\0' '\n' < "/proc/$1/cmdline" 2>/dev/null)" || return 1
    grep -qx -- "--daemon" <<< "$arguments" && grep -q "live_mich_wallpaper" <<< "$arguments"
}

stop_daemon() {
    [ -f "$PID_FILE" ] || return 0
    local pid
    pid="$(tr -dc '0-9' < "$PID_FILE")"
    [ -n "$pid" ] && is_our_daemon "$pid" || return 0
    echo "Deteniendo el wallpaper animado..."
    kill -TERM "$pid" 2>/dev/null
    for _ in $(seq 50); do
        is_our_daemon "$pid" || return 0
        sleep 0.1
    done
    kill -KILL "$pid" 2>/dev/null
}

stop_daemon

echo "Eliminando el autoinicio, el lanzador y el icono..."
rm -f "$AUTOSTART_FILE" "$DESKTOP_FILE"
rm -f "$ICONS_DIR"/*/apps/live-mich-wallpaper.png
gtk-update-icon-cache -f -t "$ICONS_DIR" >/dev/null 2>&1 || true
update-desktop-database "$APPS_DIR" >/dev/null 2>&1 || true

if [ -d "$DATA_DIR" ]; then
    read -r -p "¿Borrar también los videos guardados y la biblioteca en $DATA_DIR? [s/N] " ANSWER
    case "$ANSWER" in
        [sS]|[sS][iI]|[sS][íÍ])
            rm -rf "$DATA_DIR"
            echo "Datos eliminados."
            ;;
        *)
            rm -rf "$DATA_DIR/app"
            rm -f "$DATA_DIR/daemon.pid" "$DATA_DIR/daemon.log"
            echo "Se conservaron los videos y la biblioteca en $DATA_DIR."
            ;;
    esac
fi

echo "Live Mich Wallpaper se ha desinstalado."
