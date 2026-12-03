#!/usr/bin/env bash
set -e

rm -rf "$HOME/.local/share/elsa-cute-capture"
rm -f "$HOME/.local/bin/elsa-cute-capture"
rm -f "$HOME/.local/share/applications/io.github.elsaballerina.ElsaCuteCapture.desktop"
update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true
echo "Uninstalled Elsa-Cute-Capture."
