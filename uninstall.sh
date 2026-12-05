#!/usr/bin/env bash
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
NAME=grab
PREFIX="${PREFIX:-$HOME/.local}"

BINDIR="$PREFIX/bin"
SHAREDIR="$PREFIX/share"

"$HERE/scripts/disable-autostart.sh" 2>/dev/null || true

rm -f "$BINDIR/$NAME"
rm -rf "$SHAREDIR/$NAME"
rm -f "$SHAREDIR/applications/$NAME.desktop"
rm -f "$SHAREDIR/icons/hicolor/scalable/apps/$NAME.svg"
rm -f "$SHAREDIR/icons/hicolor"/*/apps/"$NAME.png"

echo "Uninstalled $NAME from $PREFIX"
