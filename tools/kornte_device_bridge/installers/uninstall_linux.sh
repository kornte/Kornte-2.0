#!/usr/bin/env bash
set -euo pipefail
if command -v systemctl >/dev/null 2>&1; then
    systemctl --user disable --now kornte-device-bridge.service || true
fi
rm -f "$HOME/.config/systemd/user/kornte-device-bridge.service"
echo "Kornte Device Bridge user service removed."
