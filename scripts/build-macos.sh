#!/usr/bin/env bash
# Build a macOS .app bundle (and a zip of it) with PyInstaller.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."

python3 -m pip install --upgrade pip pyinstaller pyside6
pyinstaller --noconfirm --windowed --name Grab app.py

(cd dist && zip -r -y Grab-macos.zip Grab.app)
echo "Built dist/Grab.app and dist/Grab-macos.zip"
