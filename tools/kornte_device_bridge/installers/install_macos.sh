#!/usr/bin/env bash
set -euo pipefail
SERVER_URL="${1:-}"
PAIRING_CODE="${2:-}"
BRIDGE_NAME="${3:-$(scutil --get ComputerName 2>/dev/null || hostname) Bridge}"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../../.." && pwd)"
BRIDGE_PY="$REPO_ROOT/tools/kornte_device_bridge/bridge.py"

if [ -n "$SERVER_URL" ] && [ -n "$PAIRING_CODE" ]; then
    python3 "$BRIDGE_PY" pair --server "$SERVER_URL" --code "$PAIRING_CODE" --name "$BRIDGE_NAME"
fi

mkdir -p "$HOME/Library/LaunchAgents"
PLIST="$HOME/Library/LaunchAgents/com.kornte.device.bridge.plist"
sed "s|__BRIDGE_PY__|$BRIDGE_PY|g" "$SCRIPT_DIR/com.kornte.device.bridge.plist" > "$PLIST"
launchctl unload "$PLIST" 2>/dev/null || true
launchctl load "$PLIST"
sleep 2
curl -fsS http://127.0.0.1:8765/health && echo ""
