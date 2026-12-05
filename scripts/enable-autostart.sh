#!/usr/bin/env bash
# Enable launch-at-login via an XDG autostart entry (absolute binary path).
set -euo pipefail

NAME=grab
PREFIX="${PREFIX:-$HOME/.local}"
EXEC="$PREFIX/bin/$NAME"
DEST="$HOME/.config/autostart/$NAME.desktop"

mkdir -p "$HOME/.config/autostart"
cat > "$DEST" <<EOF
[Desktop Entry]
Type=Application
Name=Grab
Exec=$EXEC
X-GNOME-Autostart-enabled=true
EOF

echo "Autostart enabled: $DEST"
