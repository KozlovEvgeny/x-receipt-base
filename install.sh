#!/usr/bin/env bash
set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
APPS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
ICONS_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor"

mkdir -p "$APPS_DIR" "$ICONS_DIR/256x256/apps" "$ICONS_DIR/scalable/apps"

cp "$APP_DIR/x-receipt-base.png" "$ICONS_DIR/256x256/apps/x-receipt-base.png"
cp "$APP_DIR/x-receipt-base.svg" "$ICONS_DIR/scalable/apps/x-receipt-base.svg"

desktop-file-install --dir="$APPS_DIR" "$APP_DIR/x-receipt-base.desktop"

if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "$APPS_DIR" || true
fi

if command -v gtk-update-icon-cache >/dev/null 2>&1 && [ -f "$ICONS_DIR/index.theme" ]; then
    gtk-update-icon-cache -f -t "$ICONS_DIR" || true
fi

echo "Приложение X Receipt Base зарегистрировано в $APPS_DIR"
