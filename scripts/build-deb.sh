#!/usr/bin/env bash
# Build a Debian/Ubuntu .deb (noarch) with dpkg-deb.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

NAME=grab
VERSION=1.1.0
ARCH=all

STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT

mkdir -p "$STAGE/DEBIAN" "$STAGE/usr/bin" "$STAGE/usr/share/grab" \
         "$STAGE/usr/share/applications" "$STAGE/usr/share/icons/hicolor"

install -m 755 app.py "$STAGE/usr/share/grab/app.py"

cat > "$STAGE/usr/bin/$NAME" <<'EOF'
#!/usr/bin/env bash
exec python3 /usr/share/grab/app.py "$@"
EOF
chmod 755 "$STAGE/usr/bin/$NAME"

install -m 644 packaging/grab.desktop "$STAGE/usr/share/applications/grab.desktop"
cp -r packaging/hicolor/. "$STAGE/usr/share/icons/hicolor/"

install -m 644 packaging/debian/control "$STAGE/DEBIAN/control"

mkdir -p build/deb
dpkg-deb --build --root-owner-group "$STAGE" "build/deb/${NAME}_${VERSION}_${ARCH}.deb"
echo "Built build/deb/${NAME}_${VERSION}_${ARCH}.deb"
