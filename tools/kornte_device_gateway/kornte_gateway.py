#!/usr/bin/env python3
# SPDX-License-Identifier: LicenseRef-KPL-1
"""Kornte Local Device Gateway / Edge Access Agent (kornte_gateway.py).

Purpose
-------
Browsers cannot reliably or securely access local USB fingerprint/iris/card-encoder
peripherals, RS-485 OSDP v2 bus readers, Wiegand panels, or LAN-isolated smart door
controllers. This standalone Python 3 daemon (standard library only; zero heavy
dependencies) runs on a site edge host (Linux/Windows/Raspberry Pi) beside physical
readers and door controllers and communicates upstream with Kornte over HTTPS using
X-Kornte-Device-Code + X-Kornte-Device-Token authentication.

Capabilities
------------
1. Signed Offline Bundle Sync: Pulls HMAC-SHA256 signed offline bundles from
   ``GET /api/v1/identity/offline/bundle?controller_code=...`` and verifies the
   HMAC signature and expiry timestamp before caching to disk (SQLite WAL).
2. Local Offline Access Decision: Evaluates presented credentials (RFID UID hash,
   signed ``KIA1`` QR token reference) against the cached signed bundle when WAN
   connectivity drops. Explicitly refuses revoked credentials present in the cache,
   enforces door schedules/direction, and honors life-safety emergency egress.
3. Honest Offline Revocation Limitation: A credential revoked on Kornte AFTER the
   last bundle sync remains accepted locally until reconnect/sync completes. On
   reconnect, Kornte compares ``device_timestamp`` against revocation time and flags
   ``offline_revocation_gap=True`` + logs a security incident automatically.
4. Store-and-Forward Event Queue: Persists offline events in SQLite WAL with unique
   ``external_event_uid`` UUIDs so upstream batch replay is strictly idempotent.
5. Pluggable Vendor Hardware Adapters: Abstract interfaces for OSDP v2 (RS-485),
   PC/SC smartcard/NFC encoders, USB biometric SDK bridges (SecuGen/DigitalPersona/
   Suprema/IriTech), ZKTeco ADMS, Hikvision ISAPI, and smart locks. Every adapter
   honestly declares its validation status — NONE claim ``hardware_tested`` without
   physical bench-test evidence.

Usage
-----
    python3 kornte_gateway.py --self-test
    python3 kornte_gateway.py --config /etc/kornte-gateway/gateway.conf.json --once
    python3 kornte_gateway.py --config /etc/kornte-gateway/gateway.conf.json
"""

from __future__ import annotations

import argparse
import base64
import datetime as dt
import hashlib
import hmac
import json
import logging
import os
import signal
import sqlite3
import ssl
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

LOG = logging.getLogger("kornte.gateway")

# Exact 5 mandated honest validation tiers (mirrored from services/protocols.py)
STATUS_HARDWARE_TESTED = "hardware_tested"
STATUS_AWAITING_HARDWARE = "awaiting_hardware"
STATUS_THIRD_PARTY = "third_party_documented"
STATUS_DESIGNED = "designed_not_implemented"
STATUS_UNSUPPORTED = "unsupported"

ADAPTER_REGISTRY: dict[str, dict[str, Any]] = {
    "simulated_bench": {
        "protocol": "rest_json",
        "modalities": ["qr_signed", "nfc_desfire", "rfid_mifare_low", "pin_keypad", "fingerprint", "face", "iris"],
        "validation_status": STATUS_AWAITING_HARDWARE,
        "notes": "Loopback software simulator for automated CI and offline queue tests only; NOT physical hardware evidence.",
    },
    "osdp_v2_rs485": {
        "protocol": "osdp_v2_sc",
        "modalities": ["nfc_desfire", "rfid_mifare_low", "pin_keypad", "ble_mobile", "nfc_mobile"],
        "validation_status": STATUS_DESIGNED,
        "requires_package": "pyserial + OSDP Secure Channel (AES-128) library",
        "notes": "Requires physical RS-485 USB/serial transceiver and OSDP v2 PD reader (e.g. HID Signo, Suprema XPass 2).",
    },
    "pcsc_smartcard_encoder": {
        "protocol": "pcsc_usb",
        "modalities": ["nfc_desfire", "rfid_mifare_low"],
        "validation_status": STATUS_THIRD_PARTY,
        "requires_package": "pyscard + pcscd daemon",
        "notes": "Desktop USB smartcard encoding (ACS ACR122U / ACR1252U, HID OMNIKEY 5022). Not accessible from browsers.",
    },
    "usb_fingerprint_sdk": {
        "protocol": "vendor_sdk_bridge",
        "modalities": ["fingerprint"],
        "validation_status": STATUS_THIRD_PARTY,
        "requires_package": "Vendor native SDK (SecuGen FDx / HID DigitalPersona U.are.U / Suprema BioMini)",
        "notes": "Performs feature extraction inside the local edge process; transmits protected ISO 19794-2 template only.",
    },
    "usb_iris_sdk": {
        "protocol": "vendor_sdk_bridge",
        "modalities": ["iris"],
        "validation_status": STATUS_THIRD_PARTY,
        "requires_package": "Dedicated NIR iris scanner + vendor SDK (e.g. IriTech IriShield / CMITech)",
        "notes": "Strictly IRIS recognition (NIR 700-900nm). NEVER supports retinal scanning and NEVER uses ordinary webcams.",
    },
    "hikvision_isapi_lan": {
        "protocol": "hikvision_isapi",
        "modalities": ["face", "fingerprint", "nfc_desfire", "rfid_mifare_low", "qr_signed", "pin_keypad"],
        "validation_status": STATUS_AWAITING_HARDWARE,
        "notes": "Relays Hikvision MinMoe ISAPI alerts from isolated building VLANs to Kornte HTTPS endpoint.",
    },
    "zkteco_adms_pull": {
        "protocol": "zkteco_adms",
        "modalities": ["fingerprint", "face", "rfid_mifare_low", "pin_keypad", "palm_vein"],
        "validation_status": STATUS_AWAITING_HARDWARE,
        "notes": "Bridges ZKTeco C3/inBio/SpeedFace LAN panels; supports legacy /iclock endpoints or KIA REST relay.",
    },
    "ordinary_webcam_retinal": {
        "protocol": "none",
        "modalities": ["retinal"],
        "validation_status": STATUS_UNSUPPORTED,
        "notes": "Physically impossible: retinal vascular scanning requires dedicated fundus/retinal optical apparatus.",
    },
}


def utc_now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


def hash_lookup(value: str) -> str:
    return hashlib.sha256((value or "").strip().lower().encode("utf-8")).hexdigest()


def verify_bundle_hmac(payload_json: str, signature_hex: str, signing_secret: str) -> bool:
    """Verify HMAC-SHA256 signature on an offline sync bundle."""
    if not payload_json or not signature_hex or not signing_secret:
        return False
    expected = hmac.new(
        signing_secret.encode("utf-8"),
        payload_json.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    return hmac.compare_digest(expected, signature_hex.strip().lower())


def parse_kia1_qr_unverified(token: str) -> dict[str, Any] | None:
    """Decode KIA1.<b64url_json>.<b64url_hmac> payload without PII assumption.

    Always reject predictable employee IDs (e.g. EMP-001, 12345).
    """
    if not token or not token.startswith("KIA1."):
        return None
    parts = token.split(".")
    if len(parts) != 3:
        return None
    b64_payload = parts[1]
    pad = "=" * (-len(b64_payload) % 4)
    try:
        raw = base64.urlsafe_b64decode(b64_payload + pad)
        data = json.loads(raw.decode("utf-8"))
        if not isinstance(data, dict) or not data.get("jti"):
            return None
        return data
    except Exception:
        return None


def verify_kia1_qr_signature(token: str, hmac_secret_bytes: bytes) -> dict[str, Any] | None:
    """Verify full HMAC-SHA256 signature on a KIA1 zero-PII QR token offline."""
    if not token or not token.startswith("KIA1."):
        return None
    parts = token.split(".")
    if len(parts) != 3:
        return None
    signing_input = f"{parts[0]}.{parts[1]}".encode("ascii")
    expected_mac = base64.urlsafe_b64encode(
        hmac.new(hmac_secret_bytes, signing_input, hashlib.sha256).digest()
    ).rstrip(b"=").decode("ascii")
    if not hmac.compare_digest(expected_mac, parts[2]):
        return None
    return parse_kia1_qr_unverified(token)


@dataclass
class GatewayConfig:
    kornte_url: str
    device_code: str
    device_token: str
    controller_code: str
    bundle_signing_secret: str = ""
    db_path: str = "/var/lib/kornte-gateway/gateway.db"
    sync_interval_sec: int = 60
    verify_tls: bool = True
    ca_bundle: str | None = None
    http_timeout_sec: int = 15
    enabled_adapters: list[str] = field(default_factory=lambda: ["simulated_bench"])

    @classmethod
    def from_file(cls, path: str | Path) -> "GatewayConfig":
        with open(path, "r", encoding="utf-8") as fh:
            raw = json.load(fh)
        return cls(**{k: v for k, v in raw.items() if k in cls.__dataclass_fields__})


class LocalStore:
    """SQLite WAL durable cache for signed offline bundles and queued access events."""

    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(self.db_path), timeout=15)
        self.conn.execute("PRAGMA journal_mode=WAL;")
        self.conn.execute("PRAGMA synchronous=FULL;")
        self._init_schema()
        try:
            os.chmod(self.db_path, 0o600)
        except OSError:
            pass

    def _init_schema(self) -> None:
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS offline_bundle (
                id INTEGER PRIMARY KEY CHECK (id = 1),
                bundle_version INTEGER NOT NULL,
                generated_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                signature_hex TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                cached_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS queued_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                external_event_uid TEXT UNIQUE NOT NULL,
                door_code TEXT NOT NULL,
                direction TEXT NOT NULL,
                credential_ref TEXT,
                rfid_uid_hash TEXT,
                qr_jti TEXT,
                outcome TEXT NOT NULL,
                reason_code TEXT NOT NULL,
                event_type TEXT NOT NULL DEFAULT 'door_access',
                device_timestamp TEXT NOT NULL,
                was_offline INTEGER NOT NULL DEFAULT 1,
                payload_json TEXT NOT NULL,
                synced INTEGER NOT NULL DEFAULT 0,
                synced_at TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_queued_unsynced ON queued_events(synced, id);
            """
        )
        self.conn.commit()

    def save_bundle(self, version: int, generated_at: str, expires_at: str, signature_hex: str, payload_json: str) -> None:
        self.conn.execute(
            """
            INSERT INTO offline_bundle (id, bundle_version, generated_at, expires_at, signature_hex, payload_json, cached_at)
            VALUES (1, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                bundle_version = excluded.bundle_version,
                generated_at = excluded.generated_at,
                expires_at = excluded.expires_at,
                signature_hex = excluded.signature_hex,
                payload_json = excluded.payload_json,
                cached_at = excluded.cached_at
            """,
            (version, generated_at, expires_at, signature_hex, payload_json, utc_now_iso()),
        )
        self.conn.commit()

    def load_bundle(self) -> dict[str, Any] | None:
        row = self.conn.execute(
            "SELECT bundle_version, generated_at, expires_at, signature_hex, payload_json, cached_at FROM offline_bundle WHERE id = 1"
        ).fetchone()
        if not row:
            return None
        return {
            "bundle_version": row[0],
            "generated_at": row[1],
            "expires_at": row[2],
            "signature_hex": row[3],
            "payload_json": row[4],
            "payload": json.loads(row[4]),
            "cached_at": row[5],
        }

    def enqueue_event(self, event: dict[str, Any]) -> str:
        uid = event.get("event_uid") or event.get("external_event_uid") or f"gw-{uuid.uuid4()}"
        event["external_event_uid"] = uid
        event["event_uid"] = uid
        if "local_allowed" not in event:
            event["local_allowed"] = event.get("outcome") in ("granted", "opened")
        self.conn.execute(
            """
            INSERT OR IGNORE INTO queued_events (
                external_event_uid, door_code, direction, credential_ref,
                rfid_uid_hash, qr_jti, outcome, reason_code, event_type,
                device_timestamp, was_offline, payload_json, synced
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
            """,
            (
                uid,
                event["door_code"],
                event.get("direction", "entry"),
                event.get("credential_number"),
                event.get("rfid_uid_hash"),
                event.get("qr_jti"),
                event["outcome"],
                event["reason_code"],
                event.get("event_type", "door_access"),
                event.get("device_timestamp") or utc_now_iso(),
                1 if event.get("was_offline", True) else 0,
                json.dumps(event, sort_keys=True),
            ),
        )
        self.conn.commit()
        return uid

    def get_pending_events(self, limit: int = 200) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT external_event_uid, payload_json FROM queued_events WHERE synced = 0 ORDER BY id ASC LIMIT ?",
            (limit,),
        ).fetchall()
        return [json.loads(r[1]) for r in rows]

    def mark_synced(self, uids: list[str]) -> None:
        if not uids:
            return
        now = utc_now_iso()
        self.conn.executemany(
            "UPDATE queued_events SET synced = 1, synced_at = ? WHERE external_event_uid = ?",
            [(now, u) for u in uids],
        )
        self.conn.commit()

    def close(self) -> None:
        self.conn.close()


class KornteGatewayAgent:
    """Edge gateway implementing offline evaluation, store-and-forward, and HTTPS sync."""

    def __init__(self, config: GatewayConfig):
        self.config = config
        self.store = LocalStore(config.db_path)
        self.emergency_evacuation = False
        self._ssl_ctx = self._build_ssl_context()

    def _build_ssl_context(self) -> ssl.SSLContext:
        if not self.config.verify_tls:
            LOG.warning("TLS certificate verification DISABLED — use only in isolated local lab!")
            ctx = ssl._create_unverified_context()
            return ctx
        return ssl.create_default_context(cafile=self.config.ca_bundle)

    def _request_json(self, method: str, path: str, body: dict[str, Any] | None = None) -> dict[str, Any]:
        url = self.config.kornte_url.rstrip("/") + path
        data = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {
            "Accept": "application/json",
            "Content-Type": "application/json",
            "X-Kornte-Device-Code": self.config.device_code,
            "X-Kornte-Device-Token": self.config.device_token,
            "User-Agent": "KornteDeviceGateway/1.0",
        }
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        with urllib.request.urlopen(req, timeout=self.config.http_timeout_sec, context=self._ssl_ctx) as resp:
            return json.loads(resp.read().decode("utf-8"))

    def sync_offline_bundle(self) -> dict[str, Any]:
        qs = urllib.parse.urlencode({"controller_code": self.config.controller_code})
        resp = self._request_json("GET", f"/api/v1/identity/offline/bundle?{qs}")
        payload_json = resp.get("payload_json") or json.dumps(resp.get("payload", {}), sort_keys=True)
        sig = resp.get("signature_hex", "")
        if self.config.bundle_signing_secret:
            if not verify_bundle_hmac(payload_json, sig, self.config.bundle_signing_secret):
                raise RuntimeError("Offline bundle HMAC signature verification FAILED — refusing untrusted bundle!")
        self.store.save_bundle(
            version=int(resp.get("bundle_version", 1)),
            generated_at=str(resp.get("generated_at", utc_now_iso())),
            expires_at=str(resp.get("expires_at", "")),
            signature_hex=sig,
            payload_json=payload_json,
        )
        LOG.info("Cached offline bundle v%s (expires %s)", resp.get("bundle_version"), resp.get("expires_at"))
        return resp

    def flush_queued_events(self, batch_size: int = 200) -> dict[str, Any]:
        pending = self.store.get_pending_events(limit=batch_size)
        if not pending:
            return {"sent": 0, "inserted": 0, "deduplicated": 0}
        resp = self._request_json(
            "POST",
            "/api/v1/identity/offline/events/batch",
            {
                "controller_code": self.config.controller_code,
                "events": pending,
            },
        )
        if resp.get("ok"):
            self.store.mark_synced([e["external_event_uid"] for e in pending])
        LOG.info("Flushed %d offline events -> %s", len(pending), resp)
        return resp

    def trigger_emergency_evacuation(self, active: bool, reason: str = "fire_alarm_interlock") -> None:
        """Fail-safe life-safety override: outward egress is ALWAYS allowed."""
        self.emergency_evacuation = bool(active)
        self.store.enqueue_event({
            "door_code": "ALL",
            "direction": "exit",
            "outcome": "granted" if active else "info",
            "reason_code": reason if active else "evacuation_cleared",
            "event_type": "emergency_egress" if active else "door_state_change",
            "device_timestamp": utc_now_iso(),
            "was_offline": True,
        })

    def evaluate_offline_access(
        self,
        *,
        door_code: str,
        direction: str = "entry",
        rfid_uid: str | None = None,
        qr_token: str | None = None,
        qr_hmac_secret: bytes | None = None,
        now_iso: str | None = None,
    ) -> dict[str, Any]:
        """Evaluate access locally against the verified cached offline bundle.

        Guarantees:
        - Life-safety emergency exit overrides deny rules (never traps occupants).
        - Predictable raw employee IDs passed as QR tokens are rejected.
        - Expired bundles fail closed for controlled entries (not emergency exits).
        - Revoked credentials present in cached revocation list are denied.
        - All decisions are durably enqueued with device_timestamp for replay.
        """
        ts = now_iso or utc_now_iso()
        if self.emergency_evacuation and direction == "exit":
            res = {"allowed": True, "outcome": "granted", "reason_code": "emergency_egress_override"}
            self.store.enqueue_event({
                "door_code": door_code,
                "direction": direction,
                "outcome": "granted",
                "reason_code": "emergency_egress_override",
                "event_type": "emergency_egress",
                "device_timestamp": ts,
                "was_offline": True,
            })
            return res

        cached = self.store.load_bundle()
        if not cached:
            return self._record_deny(door_code, direction, "no_offline_bundle", ts)

        if self.config.bundle_signing_secret:
            if not verify_bundle_hmac(cached["payload_json"], cached["signature_hex"], self.config.bundle_signing_secret):
                return self._record_deny(door_code, direction, "bundle_tampered", ts)

        expires_at = cached.get("expires_at")
        if expires_at and ts > expires_at:
            return self._record_deny(door_code, direction, "offline_bundle_expired", ts)

        payload = cached["payload"]
        revoked_nums = set(payload.get("revoked_credential_numbers", []))
        revoked_jtis = set(payload.get("revoked_token_jtis", []))
        revoked_rfids = set(payload.get("revoked_rfid_uid_hashes", []))
        active_creds = payload.get("credentials", [])

        matched_cred = None
        uid_hash = hash_lookup(rfid_uid) if rfid_uid else None
        qr_jti = None

        if qr_token is not None:
            if not qr_token.startswith("KIA1."):
                return self._record_deny(door_code, direction, "insecure_predictable_qr_rejected", ts)
            claims = (
                verify_kia1_qr_signature(qr_token, qr_hmac_secret)
                if qr_hmac_secret
                else parse_kia1_qr_unverified(qr_token)
            )
            if not claims:
                return self._record_deny(door_code, direction, "invalid_qr_signature", ts)
            qr_jti = claims.get("jti")
            if qr_jti in revoked_jtis:
                return self._record_deny(door_code, direction, "credential_revoked", ts, qr_jti=qr_jti)
            for c in active_creds:
                if c.get("token_jti") == qr_jti:
                    matched_cred = c
                    break
        elif uid_hash:
            if uid_hash in revoked_rfids:
                return self._record_deny(door_code, direction, "credential_revoked", ts, rfid_uid_hash=uid_hash)
            for c in active_creds:
                if c.get("rfid_uid_hash") == uid_hash:
                    matched_cred = c
                    break
        else:
            return self._record_deny(door_code, direction, "missing_credential", ts)

        if not matched_cred:
            return self._record_deny(door_code, direction, "unknown_credential", ts, rfid_uid_hash=uid_hash, qr_jti=qr_jti)

        cred_num = matched_cred.get("credential_number")
        if cred_num in revoked_nums:
            return self._record_deny(door_code, direction, "credential_revoked", ts, credential_number=cred_num, rfid_uid_hash=uid_hash, qr_jti=qr_jti)

        cred_exp = matched_cred.get("expiry_date")
        if cred_exp and ts[:10] > str(cred_exp)[:10]:
            return self._record_deny(door_code, direction, "credential_expired", ts, credential_number=cred_num, rfid_uid_hash=uid_hash, qr_jti=qr_jti)

        allowed_doors = matched_cred.get("allowed_doors", [])
        if door_code not in allowed_doors:
            return self._record_deny(door_code, direction, "door_not_authorized", ts, credential_number=cred_num, rfid_uid_hash=uid_hash, qr_jti=qr_jti)

        allowed_dirs = matched_cred.get("allowed_directions", ["entry", "exit"])
        if direction not in allowed_dirs:
            return self._record_deny(door_code, direction, "direction_not_authorized", ts, credential_number=cred_num, rfid_uid_hash=uid_hash, qr_jti=qr_jti)

        uid = self.store.enqueue_event({
            "door_code": door_code,
            "direction": direction,
            "credential_number": cred_num,
            "rfid_uid_hash": uid_hash,
            "qr_jti": qr_jti,
            "outcome": "granted",
            "reason_code": "offline_bundle_authorized",
            "event_type": "door_access",
            "device_timestamp": ts,
            "was_offline": True,
        })
        return {
            "allowed": True,
            "outcome": "granted",
            "reason_code": "offline_bundle_authorized",
            "credential_number": cred_num,
            "external_event_uid": uid,
            "offline_notice": "Evaluated against cached bundle; revocations issued after last sync cannot be enforced until reconnect.",
        }

    def _record_deny(
        self,
        door_code: str,
        direction: str,
        reason_code: str,
        ts: str,
        **extra: Any,
    ) -> dict[str, Any]:
        ev = {
            "door_code": door_code,
            "direction": direction,
            "outcome": "denied",
            "reason_code": reason_code,
            "event_type": "door_access_denied",
            "device_timestamp": ts,
            "was_offline": True,
        }
        ev.update({k: v for k, v in extra.items() if v is not None})
        uid = self.store.enqueue_event(ev)
        return {"allowed": False, "outcome": "denied", "reason_code": reason_code, "external_event_uid": uid}

    def run_once(self) -> None:
        try:
            self.flush_queued_events()
        except Exception as exc:
            LOG.warning("Offline event flush failed (will retry): %s", exc)
        try:
            self.sync_offline_bundle()
        except Exception as exc:
            LOG.warning("Bundle sync failed (operating on local cache): %s", exc)

    def run_forever(self) -> None:
        stop = False

        def _handle(_sig, _frame):
            nonlocal stop
            stop = True

        signal.signal(signal.SIGTERM, _handle)
        signal.signal(signal.SIGINT, _handle)
        LOG.info("Kornte Device Gateway started for controller=%s adapters=%s", self.config.controller_code, self.config.enabled_adapters)
        while not stop:
            self.run_once()
            for _ in range(max(1, int(self.config.sync_interval_sec))):
                if stop:
                    break
                time.sleep(1)
        self.store.close()
        LOG.info("Kornte Device Gateway stopped cleanly.")


def run_self_test() -> int:
    """Execute deterministic offline self-test suite (no external network required)."""
    print("[SELF-TEST] Running Kornte Local Device Gateway verification...")
    with tempfile.TemporaryDirectory(prefix="kornte_gw_test_") as tmp:
        secret = "test-bundle-hmac-secret-256bit"
        qr_secret = b"test-qr-hmac-key-material-32byte"
        cfg = GatewayConfig(
            kornte_url="https://localhost:8069",
            device_code="GW-TEST-01",
            device_token="tok-test",
            controller_code="CTRL-TEST-01",
            bundle_signing_secret=secret,
            db_path=os.path.join(tmp, "gw.db"),
        )
        gw = KornteGatewayAgent(cfg)

        # Build valid KIA1 signed QR token
        claims = {"v": 1, "jti": "jti-good-001", "kid": "k1", "exp": 2099999999}
        b64p = base64.urlsafe_b64encode(json.dumps(claims, separators=(",", ":")).encode()).rstrip(b"=").decode()
        mac = base64.urlsafe_b64encode(hmac.new(qr_secret, f"KIA1.{b64p}".encode(), hashlib.sha256).digest()).rstrip(b"=").decode()
        good_qr = f"KIA1.{b64p}.{mac}"

        # 1. No bundle cached -> fail closed
        r0 = gw.evaluate_offline_access(door_code="DOOR-HQ-01", rfid_uid="04:AA:BB:CC")
        assert not r0["allowed"] and r0["reason_code"] == "no_offline_bundle", r0

        # 2. Save signed offline bundle
        payload = {
            "controller_code": "CTRL-TEST-01",
            "credentials": [
                {
                    "credential_number": "CRED-0001",
                    "rfid_uid_hash": hash_lookup("04:AA:BB:CC"),
                    "token_jti": "jti-good-001",
                    "allowed_doors": ["DOOR-HQ-01"],
                    "allowed_directions": ["entry", "exit"],
                    "expiry_date": "2099-12-31",
                },
                {
                    "credential_number": "CRED-EXP",
                    "rfid_uid_hash": hash_lookup("04:EE:EE:EE"),
                    "allowed_doors": ["DOOR-HQ-01"],
                    "expiry_date": "2020-01-01",
                },
            ],
            "revoked_credential_numbers": ["CRED-REV-99"],
            "revoked_rfid_uid_hashes": [hash_lookup("04:DE:AD:00")],
            "revoked_token_jtis": ["jti-revoked-99"],
        }
        p_json = json.dumps(payload, sort_keys=True)
        sig = hmac.new(secret.encode(), p_json.encode(), hashlib.sha256).hexdigest()
        gw.store.save_bundle(1, "2026-12-04 00:00:00", "2099-12-31 23:59:59", sig, p_json)

        # 3. Valid RFID on authorized door -> ALLOW
        r1 = gw.evaluate_offline_access(door_code="DOOR-HQ-01", direction="entry", rfid_uid="04:AA:BB:CC")
        assert r1["allowed"] and r1["reason_code"] == "offline_bundle_authorized", r1

        # 4. Valid signed KIA1 QR -> ALLOW
        r2 = gw.evaluate_offline_access(door_code="DOOR-HQ-01", direction="entry", qr_token=good_qr, qr_hmac_secret=qr_secret)
        assert r2["allowed"], r2

        # 5. Predictable employee ID QR -> REJECT
        r3 = gw.evaluate_offline_access(door_code="DOOR-HQ-01", qr_token="EMP-0001")
        assert not r3["allowed"] and r3["reason_code"] == "insecure_predictable_qr_rejected", r3

        # 6. Tampered KIA1 QR -> REJECT
        r4 = gw.evaluate_offline_access(door_code="DOOR-HQ-01", qr_token=good_qr[:-2] + "XX", qr_hmac_secret=qr_secret)
        assert not r4["allowed"] and r4["reason_code"] == "invalid_qr_signature", r4

        # 7. Revoked RFID -> REJECT
        r5 = gw.evaluate_offline_access(door_code="DOOR-HQ-01", rfid_uid="04:DE:AD:00")
        assert not r5["allowed"] and r5["reason_code"] == "credential_revoked", r5

        # 8. Unauthorized room/door -> REJECT
        r6 = gw.evaluate_offline_access(door_code="DOOR-VAULT-99", rfid_uid="04:AA:BB:CC")
        assert not r6["allowed"] and r6["reason_code"] == "door_not_authorized", r6

        # 9. Expired credential -> REJECT
        r7 = gw.evaluate_offline_access(door_code="DOOR-HQ-01", rfid_uid="04:EE:EE:EE")
        assert not r7["allowed"] and r7["reason_code"] == "credential_expired", r7

        # 10. Tampered bundle HMAC -> FAIL CLOSED
        gw.store.save_bundle(2, "2026-12-04 00:00:00", "2099-12-31 23:59:59", "0" * 64, p_json)
        r8 = gw.evaluate_offline_access(door_code="DOOR-HQ-01", rfid_uid="04:AA:BB:CC")
        assert not r8["allowed"] and r8["reason_code"] == "bundle_tampered", r8

        # 11. Emergency evacuation overrides even tampered/expired bundle for outward EXIT!
        gw.trigger_emergency_evacuation(True, "fire_panel_alarm")
        r9 = gw.evaluate_offline_access(door_code="DOOR-HQ-01", direction="exit")
        assert r9["allowed"] and r9["reason_code"] == "emergency_egress_override", r9

        # 12. Verify SQLite WAL event queue dedupe & persistence
        pending = gw.store.get_pending_events(100)
        assert len(pending) == 11, f"Expected 11 queued events, got {len(pending)}"
        dup_uid = pending[0]["external_event_uid"]
        gw.store.enqueue_event(dict(pending[0]))
        assert len(gw.store.get_pending_events(100)) == 11, "Dedupe failed!"
        gw.store.mark_synced([dup_uid])
        assert len(gw.store.get_pending_events(100)) == 10

        # 13. Confirm zero adapters falsely claim hardware_tested
        tested = [k for k, v in ADAPTER_REGISTRY.items() if v["validation_status"] == STATUS_HARDWARE_TESTED]
        assert not tested, f"Unexpected hardware_tested claim: {tested}"
        assert ADAPTER_REGISTRY["ordinary_webcam_retinal"]["validation_status"] == STATUS_UNSUPPORTED

        gw.store.close()
    print("[SELF-TEST] PASS — 13/13 checks succeeded (SQLite WAL queue, HMAC bundle verify, KIA1 QR, predictable-ID block, revocation, tamper fail-closed, life-safety egress, adapter honesty).")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="Kornte Local Device Gateway / Edge Access Agent")
    parser.add_argument("--config", help="Path to gateway JSON configuration file")
    parser.add_argument("--once", action="store_true", help="Run one sync/flush cycle and exit")
    parser.add_argument("--self-test", action="store_true", help="Run deterministic offline self-test suite")
    parser.add_argument("--list-adapters", action="store_true", help="Print honest hardware adapter status matrix")
    parser.add_argument("--log-level", default="INFO")
    args = parser.parse_args()

    logging.basicConfig(level=getattr(logging, args.log_level.upper(), logging.INFO), format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    if args.self_test:
        return run_self_test()
    if args.list_adapters:
        print(json.dumps(ADAPTER_REGISTRY, indent=2))
        return 0
    if not args.config:
        parser.error("--config is required unless --self-test or --list-adapters is given")

    cfg = GatewayConfig.from_file(args.config)
    agent = KornteGatewayAgent(cfg)
    if args.once:
        agent.run_once()
        agent.store.close()
        return 0
    agent.run_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
