#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
DATA_DIR="$HOME/.local/share/live-mich-wallpaper"
APP_DIR="$DATA_DIR/app"
APPS_DIR="$HOME/.local/share/applications"
ICONS_DIR="$HOME/.local/share/icons"
DESKTOP_FILE="$APPS_DIR/live-mich-wallpaper.desktop"

echo "Instalando dependencias..."
sudo apt install -y mpv python3-gi python3-gi-cairo python3-cairo gir1.2-gtk-3.0 gir1.2-wnck-3.0

echo "Copiando la aplicación..."
mkdir -p "$DATA_DIR/videos" "$APP_DIR"
rm -rf "$APP_DIR/live_mich_wallpaper"
cp -r "$PROJECT_DIR/src/live_mich_wallpaper" "$APP_DIR/"
find "$APP_DIR" -name "__pycache__" -type d -prune -exec rm -rf {} +

echo "Instalando el icono..."
mkdir -p "$ICONS_DIR"
cp -r "$PROJECT_DIR/src/live_mich_wallpaper/assets/icons/hicolor" "$ICONS_DIR/"
gtk-update-icon-cache -f -t "$ICONS_DIR/hicolor" >/dev/null 2>&1 || true

echo "Creando el lanzador..."
mkdir -p "$APPS_DIR"
cat > "$DESKTOP_FILE" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Live Mich Wallpaper
Comment=Usa videos como fondo de escritorio animado
Exec=env PYTHONPATH="$APP_DIR" python3 -m live_mich_wallpaper
Icon=live-mich-wallpaper
Terminal=false
Categories=Settings;GTK;
StartupWMClass=Live-mich-wallpaper
DESKTOP

update-desktop-database "$APPS_DIR" >/dev/null 2>&1 || true

echo "Listo. Busca \"Live Mich Wallpaper\" en el menú de aplicaciones."
