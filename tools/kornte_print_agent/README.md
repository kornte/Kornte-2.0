# Kornte Local Card Print Agent (`v1.0.0`)

Lightweight, stdlib-only local workstation daemon that securely bridges **Kornte Doc Design** (`doc.card.print.job`) to USB or LAN plastic card printers installed via OS drivers (CUPS on Linux/macOS, Windows Print Spooler on Windows).

## Security Model
- Authenticates via per-printer bearer token (`Authorization: Bearer kpa_...` + `X-Kornte-Printer-Code`).
- Plaintext token is displayed once in Kornte (`Doc Design -> Card Printing -> Registered Card Printers -> Generate / Rotate Agent Token`) and stored **only as SHA-256 hash**.
- Outbound HTTPS polling only — no inbound port required on the reception workstation.
- **Honest Encoding Guard**: If a job requests `desfire_ev2` or `contact_chip` electronic encoding without a configured vendor PC/SC encoder SDK bridge, the agent explicitly reports `failed` instead of falsely marking encoding complete.
- **Access Invariant**: Printing a physical badge NEVER grants access on its own.

## Quick Verification
```bash
python3 /opt/kornte/tools/kornte_print_agent/kornte_print_agent.py --self-test
```
