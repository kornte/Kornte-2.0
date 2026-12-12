# Kornte Local Device Gateway / Edge Access Agent

Browsers cannot reliably or securely access local USB fingerprint scanners, NIR iris cameras, PC/SC smartcard/DESFire encoders, RS-485 OSDP v2 buses, or VLAN-isolated smart door controllers.

`kornte_gateway.py` is a lightweight, zero-external-dependency Python 3 edge daemon that runs on a site host (Linux, Windows, or Raspberry Pi) next to physical readers/controllers and talks upstream to Kornte (`kornte_identity_access`) over HTTPS.

## Security & Architecture Properties
- **Authenticated HTTPS Upstream**: Authenticates via `X-Kornte-Device-Code` and `X-Kornte-Device-Token` headers.
- **HMAC-SHA256 Signed Offline Bundles**: Refuses tampered or unsigned offline bundles (`bundle_tampered` fail-closed).
- **Predictable QR Rejection**: Rejects raw employee IDs (`EMP-001`, numeric strings); accepts only zero-PII signed `KIA1.<payload>.<hmac>` tokens.
- **SQLite WAL Store-and-Forward**: Durable offline queue (`0600` file permissions) with idempotent `external_event_uid` replay.
- **Honest Offline Revocation Limit**: If a credential is revoked on Kornte *after* the last bundle sync while the site is disconnected, the gateway cannot know until reconnect. On replay, Kornte checks `device_timestamp > revoked_at` and automatically sets `offline_revocation_gap = True` and opens a `kia.security.incident`.
- **Fail-Safe Life-Safety Override**: When `trigger_emergency_evacuation(True)` fires (e.g. fire alarm relay interlock), outward `exit` is allowed regardless of network state or bundle expiry.

## Quick Verification (No Hardware Required)
```bash
python3 /opt/kornte/tools/kornte_device_gateway/kornte_gateway.py --self-test
python3 /opt/kornte/tools/kornte_device_gateway/kornte_gateway.py --list-adapters
```

## Honest Adapter Status
No physical adapter is marked `hardware_tested` until a real unit has been bench-tested with recorded serial number, firmware version, tester, date, and captured protocol trace.
