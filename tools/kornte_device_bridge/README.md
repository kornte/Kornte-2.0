# Kornte Device Bridge v2.0.0

Standalone, multi-workstation local hardware bridge enabling Kornte ERP (`kornte_biometrics`, `ultra_attendance`, and `kornte_iot`) to discover and interact with USB fingerprint readers, OS biometric sensors, and local LAN terminals.

## Installation & Auto-Start

### Windows (PowerShell)
```powershell
powershell -ExecutionPolicy Bypass -File tools\kornte_device_bridge\installers\install_windows.ps1 `
  -ServerUrl "https://erp.example.com" -PairingCode "KBG-XXXXXXXX"
```

### Linux (systemd + udev)
```bash
sudo bash tools/kornte_device_bridge/installers/install_linux.sh "https://erp.example.com" "KBG-XXXXXXXX"
```

### macOS (LaunchAgent)
```bash
bash tools/kornte_device_bridge/installers/install_macos.sh "https://erp.example.com" "KBG-XXXXXXXX"
```

## Pairing & Multi-Workstation Architecture

1. In Kornte ERP, open **Biometrics -> Doors & Hardware -> Local Device Bridges**, create a bridge record, and click **Generate Pairing Code**.
2. Run the printed pairing command on the target workstation:
   ```bash
   python tools/kornte_device_bridge/bridge.py pair --server "https://erp.example.com" --code "KBG-XXXXXXXX"
   ```
3. The bridge receives a scoped Bearer token, stores it with `0600` permissions in `~/.kornte_device_bridge.json`, and maintains an outbound heartbeat + command-polling loop with automatic exponential-backoff reconnection.
4. Local browser capture binds strictly to `127.0.0.1:8765` with an explicit CORS origin allowlist.

## Diagnostics & CLI

```bash
python tools/kornte_device_bridge/bridge.py status
python tools/kornte_device_bridge/bridge.py diagnostics
```

## Supported Adapters

- **SecuGen**: WebAPI (`SGIBioSrv` on `8443`/`8000`) & FDx SDK Pro (`sgfplib.dll` / `libsgfplib.so`)
- **ZKTeco**: K40 / iClock LAN TCP/UDP `4370` + ZKFinger SDK v10+ (`zkfp.dll` / `libzkfp.so`)
- **HID DigitalPersona**: U.are.U RTE/SDK (`dpfpdd.dll` / `libfprint`)
- **Hikvision**: ISAPI HTTP/HTTPS network terminals
- **OS Biometrics**: Windows Biometric Framework (`winbio.dll` / `WbioSrvc`) & Linux `fprintd` (authentication/enrollment-only; never permitted as attendance terminals).
