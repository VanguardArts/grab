#!/usr/bin/env bash
# Build a self-contained AppImage. Intended to run in CI (needs network +
# appimagetool); Qt's native libs are large, so this pins them via pip.
#
# Adapted from the python-appimage toolchain:
#   https://github.com/niess/python-appimage
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

NAME=grab
VERSION=1.0.0
WORK="build/appimage/AppDir"
mkdir -p "$WORK/usr"

# 1. Python + deps into a relocatable prefix.
python3 -m venv "$WORK/usr"
PIP="$WORK/usr/bin/pip"
"$PIP" install --no-compile PySide6 yt-dlp

# 2. App payload + entry point.
install -m 755 app.py "$WORK/usr/share/grab/app.py"
install -m 644 packaging/grab.desktop "$WORK/grab.desktop"
install -m 644 packaging/grab.svg "$WORK/grab.svg"

cat > "$WORK/AppRun" <<'EOF'
#!/usr/bin/env bash
HERE="$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")"
exec "$HERE/usr/bin/python3" "$HERE/usr/share/grab/app.py" "$@"
EOF
chmod +x "$WORK/AppRun"

# 3. Package with appimagetool (assume it is on PATH in CI).
command -v appimagetool >/dev/null || {
  echo "appimagetool not found; skipping final AppImage assembly." >&2
  echo "AppDir ready at: $WORK" >&2
  exit 0
}
mkdir -p build/appimage
appimagetool "$WORK" "build/appimage/${NAME}-${VERSION}-x86_64.AppImage"
echo "Built build/appimage/${NAME}-${VERSION}-x86_64.AppImage"
