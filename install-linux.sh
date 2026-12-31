#!/usr/bin/env bash
# Adds Odojo to the applications menu, so it opens like any other app (no terminal).
# Run once from the Odojo folder:  bash install-linux.sh
set -e
src="$(cd "$(dirname "$0")" && pwd)"
dest="$HOME/.local/share/odojo"
apps="$HOME/.local/share/applications"
mkdir -p "$dest" "$apps"
rm -rf "$dest/devkit"
cp -r "$src/devkit" "$src/start.sh" "$dest/"
cat > "$apps/odojo.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Odojo
Comment=Where Odoo developers train
Exec=bash "$dest/start.sh"
Icon=$dest/devkit/icon.svg
Terminal=false
Categories=Development;
DESKTOP
chmod +x "$apps/odojo.desktop"
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$apps" >/dev/null 2>&1 || true
echo "Odojo is now in your applications menu."
echo "To remove it later: bash \"$dest/start.sh\" --uninstall, then delete $dest and $apps/odojo.desktop"
