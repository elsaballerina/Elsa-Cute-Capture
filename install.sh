#!/usr/bin/env bash
set -e

APP_DIR="$HOME/.local/share/elsa-cute-capture"
BIN_DIR="$HOME/.local/bin"
DESKTOP_DIR="$HOME/.local/share/applications"

mkdir -p "$APP_DIR" "$BIN_DIR" "$DESKTOP_DIR"

if [ -f "./dist/Elsa-Cute-Capture" ]; then
    cp "./dist/Elsa-Cute-Capture" "$BIN_DIR/elsa-cute-capture"
    chmod +x "$BIN_DIR/elsa-cute-capture"
    EXEC_CMD="$BIN_DIR/elsa-cute-capture"
else
    cp "./elsa-cute-capture.py" "$APP_DIR/elsa-cute-capture.py"
    chmod +x "$APP_DIR/elsa-cute-capture.py"
    ln -sf "$APP_DIR/elsa-cute-capture.py" "$BIN_DIR/elsa-cute-capture"
    EXEC_CMD="$BIN_DIR/elsa-cute-capture"
fi

cat << DESKTOP > "$DESKTOP_DIR/io.github.elsaballerina.ElsaCuteCapture.desktop"
[Desktop Entry]
Type=Application
Name=Elsa-Cute-Capture
Comment=Capture and hardware control utility for Elgato Game Capture HD60 X
Exec=$EXEC_CMD
Icon=video-display
Terminal=false
Categories=AudioVideo;Video;Recorder;GTK;
StartupNotify=true
DESKTOP

update-desktop-database "$DESKTOP_DIR" 2>/dev/null || true
echo "Installed Elsa-Cute-Capture! You can now launch it from your Application Menu or run: elsa-cute-capture"
