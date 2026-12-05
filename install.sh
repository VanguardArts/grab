#!/usr/bin/env bash
# Portable installer. Default prefix is ~/.local (no root needed); override
# with `PREFIX=/usr/local ./install.sh` or `./install.sh --prefix /usr/local`.
set -euo pipefail

HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
NAME=grab
PREFIX="${PREFIX:-$HOME/.local}"
AUTOSTART=0

while [ $# -gt 0 ]; do
  case "$1" in
    -a|--autostart) AUTOSTART=1 ;;
    --prefix) PREFIX="$2"; shift ;;
    *) echo "Unknown option: $1" >&2; exit 2 ;;
  esac
  shift
done

BINDIR="$PREFIX/bin"
SHAREDIR="$PREFIX/share"
APPDIR="$SHAREDIR/$NAME"
APPSDIR="$SHAREDIR/applications"
ICONDIR="$SHAREDIR/icons/hicolor"

mkdir -p "$BINDIR" "$APPDIR" "$APPSDIR" "$ICONDIR"

# App source.
install -m 755 "$HERE/app.py" "$APPDIR/app.py"

# Launcher (absolute path so it works even if $BINDIR is not on PATH).
cat > "$BINDIR/$NAME" <<EOF
#!/usr/bin/env bash
exec python3 "$APPDIR/app.py" "\$@"
EOF
chmod +x "$BINDIR/$NAME"

# Desktop entry (absolute Exec).
cat > "$APPSDIR/$NAME.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=$NAME
Comment=Download videos with yt-dlp
Exec=$BINDIR/$NAME
Icon=$NAME
Terminal=false
Categories=AudioVideo;Network;
EOF

# Icon set: svg + all hicolor PNG sizes.
cp -r "$HERE/packaging/hicolor/." "$ICONDIR/"

echo "Installed $NAME to $PREFIX"

if [ "$AUTOSTART" = 1 ]; then
  "$HERE/scripts/enable-autostart.sh"
  echo "Autostart enabled."
fi

echo "Run with: $BINDIR/$NAME"
