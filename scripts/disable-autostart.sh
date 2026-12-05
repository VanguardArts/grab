#!/usr/bin/env bash
# Disable launch-at-login.
set -euo pipefail

rm -f "$HOME/.config/autostart/grab.desktop"
echo "Autostart disabled"
