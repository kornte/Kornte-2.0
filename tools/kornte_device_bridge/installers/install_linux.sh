#!/usr/bin/env bash
set -euo pipefail

SERVER_URL="${1:-}"
PAIRING_CODE="${2:-}"
BRIDGE_NAME="${3:-$(hostname) Bridge}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../../.." && pwd)"
BRIDGE_PY="$REPO_ROOT/tools/kornte_device_bridge/bridge.py"

echo "=== Kornte Device Bridge v2.0.0 Linux Installer ==="
command -v python3 >/dev/null 2>&1 || { echo "python3 is required."; exit 1; }

if [ -n "$SERVER_URL" ] && [ -n "$PAIRING_CODE" ]; then
    python3 "$BRIDGE_PY" pair --server "$SERVER_URL" --code "$PAIRING_CODE" --name "$BRIDGE_NAME"
fi

if [ "$(id -u)" -eq 0 ]; then
    cp "$SCRIPT_DIR/99-kornte-biometrics.rules" /etc/udev/rules.d/99-kornte-biometrics.rules
    udevadm control --reload-rules && udevadm trigger || true
    echo "Installed USB udev rules to /etc/udev/rules.d/99-kornte-biometrics.rules"
else
    echo "Note: Run with sudo to install USB udev rules (/etc/udev/rules.d/99-kornte-biometrics.rules) if USB readers require non-root access."
fi

mkdir -p "$HOME/.config/systemd/user"
sed "s|/opt/kornte/tools/kornte_device_bridge/bridge.py|$BRIDGE_PY|g" "$SCRIPT_DIR/kornte-device-bridge.service" > "$HOME/.config/systemd/user/kornte-device-bridge.service"

if command -v systemctl >/dev/null 2>&1; then
    systemctl --user daemon-reload
    systemctl --user enable --now kornte-device-bridge.service
    sleep 2
    curl -fsS http://127.0.0.1:8765/health && echo ""
else
    echo "systemd not available; start manually with: python3 $BRIDGE_PY run"
fi
