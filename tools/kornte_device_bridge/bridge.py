#!/usr/bin/env python3
# Copyright (c) 2026. Kornte Biometrics / Kornte ERP.
# SPDX-License-Identifier: LicenseRef-KPL-1
"""Kornte Local Device Bridge v2.0.0 (Standalone, Multi-Workstation Hardware Service).

Architecture:
- Runs locally on each workstation that has USB fingerprint readers, serial
  scanners, or OS-integrated biometric sensors.
- Binds strictly to ``127.0.0.1`` for low-latency browser-local capture (with
  explicit CORS allowlist + Bearer pairing token).
- Maintains an authenticated outbound heartbeat & command-polling connection to
  its paired Kornte ERP instance with automatic exponential-backoff reconnection,
  allowing remote ERP servers to manage multiple workstation bridges.
"""
import argparse
import hmac
import importlib.util
import json
import logging
import os
import platform
import secrets
import sys
import threading
import time
import types
import urllib.error
import urllib.parse
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Dict, Optional
from urllib.parse import urlparse

_REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if _REPO_ROOT not in sys.path:
    sys.path.insert(0, _REPO_ROOT)


def _load_usb_discovery():
    """Load pure-Python usb_discovery & biometric_adapters without triggering Kornte ORM."""
    svc_dir = os.path.join(_REPO_ROOT, "addons", "kornte_biometrics", "services")
    pkg = types.ModuleType("_kornte_bio_services")
    pkg.__path__ = [svc_dir]
    sys.modules["_kornte_bio_services"] = pkg

    a_spec = importlib.util.spec_from_file_location(
        "_kornte_bio_services.biometric_adapters",
        os.path.join(svc_dir, "biometric_adapters.py"),
    )
    a_mod = importlib.util.module_from_spec(a_spec)
    sys.modules["_kornte_bio_services.biometric_adapters"] = a_mod
    a_spec.loader.exec_module(a_mod)

    u_spec = importlib.util.spec_from_file_location(
        "_kornte_bio_services.usb_discovery",
        os.path.join(svc_dir, "usb_discovery.py"),
    )
    u_mod = importlib.util.module_from_spec(u_spec)
    sys.modules["_kornte_bio_services.usb_discovery"] = u_mod
    u_spec.loader.exec_module(u_mod)
    return u_mod.discover_local_usb_and_biometric_devices


discover_local_usb_and_biometric_devices = _load_usb_discovery()
from tools.kornte_device_bridge.adapters import digitalpersona, hikvision, os_biometric, probe_all_adapters, secugen, zkteco  # noqa: E402

BRIDGE_VERSION = "2.0.0"
PROTOCOL_VERSION = "2"
DEFAULT_CONFIG_PATH = os.path.expanduser("~/.kornte_device_bridge.json")

_logger = logging.getLogger("kornte_device_bridge")


def _load_config(config_path: str) -> Dict:
    cfg = {
        "bridge_uid": "",
        "bridge_name": f"{platform.node() or 'Workstation'} Bridge",
        "pairing_token": "",
        "erp_url": "",
        "company_id": 0,
        "allowed_origins": ["http://localhost:7082", "http://127.0.0.1:7082"],
    }
    if os.path.isfile(config_path):
        try:
            with open(config_path, encoding="utf-8") as fh:
                loaded = json.load(fh)
            if isinstance(loaded, dict):
                cfg.update(loaded)
        except Exception:
            pass
    changed = False
    if not cfg.get("bridge_uid"):
        cfg["bridge_uid"] = f"BRG-{uuid.uuid4().hex[:12].upper()}"
        changed = True
    if not cfg.get("pairing_token"):
        cfg["pairing_token"] = secrets.token_urlsafe(32)
        changed = True
    if changed:
        _save_config(config_path, cfg)
    return cfg


def _save_config(config_path: str, cfg: Dict) -> None:
    try:
        os.makedirs(os.path.dirname(os.path.abspath(config_path)), exist_ok=True)
        with open(config_path, "w", encoding="utf-8") as fh:
            json.dump(cfg, fh, indent=2)
        try:
            os.chmod(config_path, 0o600)
        except Exception:
            pass
    except Exception as exc:
        _logger.warning("Could not persist bridge config to %s: %s", config_path, exc)


def _erp_json_request(erp_url: str, path: str, payload: Optional[Dict] = None, token: str = "", timeout: int = 10) -> Dict:
    base = (erp_url or "").strip().rstrip("/")
    if not base:
        return {"ok": False, "error": "ERP URL is not configured."}
    url = f"{base}{path}"
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = None
    method = "GET"
    if payload is not None:
        method = "POST"
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return json.loads(raw) if raw else {"ok": True}
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        try:
            err = json.loads(body)
        except Exception:
            err = {"ok": False, "error": body or str(exc)}
        err.setdefault("ok", False)
        err["http_status"] = exc.code
        return err
    except Exception as exc:
        return {"ok": False, "error": str(exc)}


def pair_with_erp(config_path: str, erp_url: str, pairing_code: str, bridge_name: str = "") -> Dict:
    """Complete secure one-time pairing with a Kornte ERP instance."""
    cfg = _load_config(config_path)
    clean_url = (erp_url or "").strip().rstrip("/")
    if not clean_url:
        return {"ok": False, "error": "ERP URL is required."}
    adapters = probe_all_adapters()
    payload = {
        "pairing_code": (pairing_code or "").strip(),
        "bridge_uid": cfg["bridge_uid"],
        "bridge_name": bridge_name or cfg.get("bridge_name") or f"{platform.node()} Bridge",
        "bridge_version": BRIDGE_VERSION,
        "protocol_version": PROTOCOL_VERSION,
        "os_platform": platform.system().lower(),
        "os_release": platform.release(),
        "architecture": platform.machine(),
        "hostname": platform.node(),
        "local_url": f"http://127.0.0.1:{cfg.get('port', 8765)}",
        "capabilities": _summarize_capabilities(adapters),
        "driver_status": adapters,
    }
    res = _erp_json_request(clean_url, "/api/v1/biometrics/bridge/pair", payload=payload)
    if res.get("ok"):
        cfg["erp_url"] = clean_url
        cfg["pairing_token"] = res.get("bridge_token") or cfg["pairing_token"]
        cfg["company_id"] = res.get("company_id") or 0
        cfg["bridge_name"] = res.get("bridge_name") or payload["bridge_name"]
        parsed = urllib.parse.urlparse(clean_url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        origins = set(cfg.get("allowed_origins") or [])
        origins.add(origin)
        cfg["allowed_origins"] = sorted(origins)
        _save_config(config_path, cfg)
    return res


def _summarize_capabilities(adapters: Dict[str, Dict]) -> Dict:
    return {
        "usb_discovery": True,
        "lan_probe": True,
        "secugen_capture": bool(adapters.get("secugen", {}).get("runtime_ready")),
        "zkteco_tcp": True,
        "zkteco_usb": bool(adapters.get("zkteco", {}).get("runtime_ready")),
        "digitalpersona_usb": bool(adapters.get("digitalpersona", {}).get("runtime_ready")),
        "hikvision_isapi": True,
        "os_biometric_detect": bool(adapters.get("os_biometric", {}).get("runtime_ready")),
    }


def _execute_capture(data: Dict) -> Dict:
    category = (data.get("device_category") or "").strip()
    adapter_code = (data.get("adapter_code") or "").strip().lower()
    if category == "laptop_reader" or adapter_code in ("wbf_laptop_reader", "linux_fprintd_reader"):
        return {
            "ok": False,
            "error_code": "WINDOWS_HELLO_AUTH_ONLY",
            "error": (
                "This laptop's built-in sensor is exposed through OS authentication (Windows Hello / fprintd) "
                "only and does not export portable raw fingerprint templates. Use a supported USB enrollment "
                "scanner (SecuGen, ZKTeco ZK9500, HID DigitalPersona U.are.U) or an approved biometric terminal."
            ),
        }
    if "secugen" in adapter_code:
        return secugen.capture_fingerprint(
            timeout_ms=int(data.get("timeout_ms") or 10000),
            quality=int(data.get("min_quality") or 50),
        )
    if "zkteco" in adapter_code:
        return zkteco.capture_fingerprint()
    if "digitalpersona" in adapter_code:
        return digitalpersona.capture_fingerprint()
    return {
        "ok": False,
        "error_code": "VENDOR_SDK_NOT_ATTACHED",
        "error": (
            f"Vendor SDK runtime for adapter '{adapter_code or 'unknown'}' is not installed on this bridge host. "
            "Install the vendor SDK or enroll directly on the biometric terminal."
        ),
    }


def _execute_device_test(data: Dict) -> Dict:
    ip = (data.get("ip_address") or "").strip()
    port = int(data.get("port") or 4370)
    protocol = (data.get("protocol") or "").strip().lower()
    if ip:
        if "hikvision" in protocol or port in (80, 443, 8000):
            res = hikvision.test_network_terminal(ip, port=port, use_https=(port == 443))
            if res.get("ok"):
                return {"ok": True, "result": res}
        res = zkteco.test_network_terminal(ip, port=port, timeout=2.0)
        return {"ok": bool(res.get("ok")), "result": res}
    disc = discover_local_usb_and_biometric_devices()
    return {"ok": True, "local_devices": disc.get("devices", [])}


class BridgeSyncWorker(threading.Thread):
    """Outbound ERP heartbeat, discovery sync, and command-poll worker with auto-reconnect."""

    def __init__(self, state_ref: Dict, config_path: str):
        super().__init__(daemon=True)
        self.state = state_ref
        self.config_path = config_path
        self._stop_event = threading.Event()

    def stop(self):
        self._stop_event.set()

    def run(self):
        backoff = 5
        while not self._stop_event.is_set():
            cfg = self.state["config"]
            erp_url = (cfg.get("erp_url") or "").strip()
            token = (cfg.get("pairing_token") or "").strip()
            if not erp_url or not token:
                self.state["erp_connected"] = False
                self._stop_event.wait(5)
                continue

            try:
                adapters = probe_all_adapters()
                disc = discover_local_usb_and_biometric_devices()
                hb = _erp_json_request(
                    erp_url,
                    "/api/v1/biometrics/bridge/heartbeat",
                    payload={
                        "bridge_uid": cfg["bridge_uid"],
                        "bridge_version": BRIDGE_VERSION,
                        "protocol_version": PROTOCOL_VERSION,
                        "os_platform": platform.system().lower(),
                        "os_release": platform.release(),
                        "architecture": platform.machine(),
                        "hostname": platform.node(),
                        "capabilities": _summarize_capabilities(adapters),
                        "driver_status": adapters,
                        "discovered_devices": disc.get("devices", []),
                        "uptime_seconds": int(time.time() - self.state["started_at"]),
                    },
                    token=token,
                    timeout=8,
                )
                if hb.get("ok"):
                    self.state["erp_connected"] = True
                    self.state["last_erp_sync"] = time.time()
                    self.state["last_erp_error"] = ""
                    backoff = 5
                    self._poll_and_run_commands(erp_url, cfg["bridge_uid"], token)
                else:
                    self.state["erp_connected"] = False
                    self.state["last_erp_error"] = hb.get("error") or "Heartbeat rejected"
                    backoff = min(60, backoff * 2)
            except Exception as exc:
                self.state["erp_connected"] = False
                self.state["last_erp_error"] = str(exc)
                backoff = min(60, backoff * 2)

            self._stop_event.wait(backoff if not self.state["erp_connected"] else 20)

    def _poll_and_run_commands(self, erp_url: str, bridge_uid: str, token: str):
        res = _erp_json_request(
            erp_url,
            f"/api/v1/biometrics/bridge/commands/poll?bridge_uid={urllib.parse.quote(bridge_uid)}",
            token=token,
            timeout=8,
        )
        for cmd in res.get("commands", []):
            cmd_id = cmd.get("id")
            ctype = cmd.get("command_type")
            params = cmd.get("params") or {}
            if ctype == "discover":
                out = {"ok": True, **discover_local_usb_and_biometric_devices()}
            elif ctype == "test_device":
                out = _execute_device_test(params)
            elif ctype == "capture":
                out = _execute_capture(params)
            elif ctype == "diagnostics":
                out = {"ok": True, "adapters": probe_all_adapters()}
            else:
                out = {"ok": False, "error": f"Unsupported command_type: {ctype}"}
            _erp_json_request(
                erp_url,
                "/api/v1/biometrics/bridge/commands/ack",
                payload={"bridge_uid": bridge_uid, "command_id": cmd_id, "result": out},
                token=token,
                timeout=8,
            )


class KornteBridgeHandler(BaseHTTPRequestHandler):
    server_version = f"KornteDeviceBridge/{BRIDGE_VERSION}"

    def _cors_origin(self):
        origin = self.headers.get("Origin", "").strip()
        allowed = set(self.server.bridge_state["config"].get("allowed_origins") or [])
        if origin and origin in allowed:
            return origin
        return ""

    def _send_json(self, code: int, payload: dict):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        cors = self._cors_origin()
        if cors:
            self.send_header("Access-Control-Allow-Origin", cors)
            self.send_header("Vary", "Origin")
        self.send_header("Access-Control-Allow-Headers", "Authorization, Content-Type")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.end_headers()
        self.wfile.write(body)

    def _check_auth(self) -> bool:
        auth = self.headers.get("Authorization", "")
        if not auth.startswith("Bearer "):
            self._send_json(401, {"ok": False, "error": "Missing Bearer pairing token."})
            return False
        supplied = auth[7:].strip()
        expected = self.server.bridge_state["config"].get("pairing_token") or ""
        if not expected or not hmac.compare_digest(supplied, expected):
            self._send_json(403, {"ok": False, "error": "Invalid pairing token."})
            return False
        return True

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", "0") or 0)
        if length <= 0:
            return {}
        raw = self.rfile.read(min(length, 1024 * 1024))
        try:
            return json.loads(raw.decode("utf-8"))
        except Exception:
            return {}

    def do_OPTIONS(self):
        self._send_json(204, {})

    def do_GET(self):
        path = urlparse(self.path).path
        st = self.server.bridge_state
        cfg = st["config"]
        if path == "/health":
            adapters = probe_all_adapters()
            return self._send_json(200, {
                "ok": True,
                "service": "kornte_device_bridge",
                "version": BRIDGE_VERSION,
                "protocol_version": PROTOCOL_VERSION,
                "bridge_uid": cfg.get("bridge_uid"),
                "bridge_name": cfg.get("bridge_name"),
                "paired": bool(cfg.get("erp_url")),
                "erp_connected": bool(st.get("erp_connected")),
                "os": platform.system().lower(),
                "os_release": platform.release(),
                "architecture": platform.machine(),
                "hostname": platform.node(),
                "capabilities": _summarize_capabilities(adapters),
                "uptime_seconds": int(time.time() - st["started_at"]),
            })
        if not self._check_auth():
            return
        if path == "/devices/discover":
            disc = discover_local_usb_and_biometric_devices()
            return self._send_json(200, {"ok": True, "bridge_uid": cfg.get("bridge_uid"), **disc})
        if path == "/diagnostics":
            adapters = probe_all_adapters()
            disc = discover_local_usb_and_biometric_devices()
            return self._send_json(200, {
                "ok": True,
                "bridge_uid": cfg.get("bridge_uid"),
                "version": BRIDGE_VERSION,
                "os": platform.system().lower(),
                "hostname": platform.node(),
                "erp_url": cfg.get("erp_url") or "",
                "erp_connected": bool(st.get("erp_connected")),
                "last_erp_error": st.get("last_erp_error") or "",
                "adapters": adapters,
                "devices_detected": len(disc.get("devices", [])),
                "devices": disc.get("devices", []),
            })
        if path == "/update/check":
            erp_url = cfg.get("erp_url") or ""
            if not erp_url:
                return self._send_json(200, {"ok": True, "current_version": BRIDGE_VERSION, "update_available": False})
            res = _erp_json_request(erp_url, "/api/v1/biometrics/bridge/version", token=cfg.get("pairing_token", ""))
            latest = res.get("latest_version") or BRIDGE_VERSION
            return self._send_json(200, {
                "ok": True,
                "current_version": BRIDGE_VERSION,
                "latest_version": latest,
                "update_available": latest != BRIDGE_VERSION,
                "download_url": res.get("download_url") or "",
            })
        return self._send_json(404, {"ok": False, "error": f"Unknown endpoint: {path}"})

    def do_POST(self):
        path = urlparse(self.path).path
        data = self._read_json()
        if path == "/pair":
            if not self._check_auth():
                return
            res = pair_with_erp(
                self.server.config_path,
                data.get("erp_url") or "",
                data.get("pairing_code") or "",
                data.get("bridge_name") or "",
            )
            if res.get("ok"):
                self.server.bridge_state["config"] = _load_config(self.server.config_path)
            return self._send_json(200 if res.get("ok") else 400, res)

        if not self._check_auth():
            return
        if path == "/devices/test":
            return self._send_json(200, _execute_device_test(data))
        if path == "/biometric/capture":
            return self._send_json(200, _execute_capture(data))
        return self._send_json(404, {"ok": False, "error": f"Unknown endpoint: {path}"})

    def log_message(self, format, *args):
        return


def main():
    parser = argparse.ArgumentParser(description="Kornte Local Device Bridge v2.0")
    sub = parser.add_subparsers(dest="command")

    run_p = sub.add_parser("run", help="Run the Kornte Device Bridge daemon")
    for p in (parser, run_p):
        p.add_argument("--host", default="127.0.0.1")
        p.add_argument("--port", type=int, default=8765)
        p.add_argument("--token", default="")
        p.add_argument("--allow-origin", action="append", default=[])
        p.add_argument("--config", default=DEFAULT_CONFIG_PATH)

    pair_p = sub.add_parser("pair", help="Pair this workstation bridge with Kornte ERP")
    pair_p.add_argument("--server", required=True, help="Kornte ERP base URL (e.g. https://erp.example.com)")
    pair_p.add_argument("--code", required=True, help="One-time pairing code from Biometrics -> Bridge Management")
    pair_p.add_argument("--name", default="", help="Friendly workstation bridge name")
    pair_p.add_argument("--config", default=DEFAULT_CONFIG_PATH)

    st_p = sub.add_parser("status", help="Show local bridge pairing and adapter status")
    st_p.add_argument("--config", default=DEFAULT_CONFIG_PATH)

    diag_p = sub.add_parser("diagnostics", help="Run full hardware & driver diagnostics")
    diag_p.add_argument("--config", default=DEFAULT_CONFIG_PATH)

    args = parser.parse_args()
    cmd = args.command or "run"

    if cmd == "pair":
        res = pair_with_erp(args.config, args.server, args.code, args.name)
        print(json.dumps(res, indent=2))
        sys.exit(0 if res.get("ok") else 1)

    if cmd == "status":
        cfg = _load_config(args.config)
        print(json.dumps({
            "bridge_uid": cfg.get("bridge_uid"),
            "bridge_name": cfg.get("bridge_name"),
            "version": BRIDGE_VERSION,
            "paired": bool(cfg.get("erp_url")),
            "erp_url": cfg.get("erp_url") or "",
            "adapters": probe_all_adapters(),
        }, indent=2))
        return

    if cmd == "diagnostics":
        cfg = _load_config(args.config)
        print(json.dumps({
            "bridge_uid": cfg.get("bridge_uid"),
            "version": BRIDGE_VERSION,
            "os": platform.system().lower(),
            "adapters": probe_all_adapters(),
            "discovery": discover_local_usb_and_biometric_devices(),
        }, indent=2))
        return

    cfg = _load_config(args.config)
    if getattr(args, "token", ""):
        cfg["pairing_token"] = args.token.strip()
    if getattr(args, "allow_origin", None):
        cfg["allowed_origins"] = sorted(set(cfg.get("allowed_origins") or []) | set(args.allow_origin))
    cfg["port"] = args.port
    _save_config(args.config, cfg)

    state = {
        "config": cfg,
        "started_at": time.time(),
        "erp_connected": False,
        "last_erp_sync": 0,
        "last_erp_error": "",
    }
    worker = BridgeSyncWorker(state, args.config)
    worker.start()

    httpd = ThreadingHTTPServer((args.host, args.port), KornteBridgeHandler)
    httpd.bridge_state = state
    httpd.config_path = args.config
    print(f"Kornte Device Bridge v{BRIDGE_VERSION} ({cfg['bridge_uid']}) listening on http://{args.host}:{args.port}")
    print(f"Pairing Token: {cfg['pairing_token']}")
    print(f"ERP Paired: {cfg.get('erp_url') or 'Not paired yet (run `pair` subcommand)'}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        worker.stop()
        httpd.shutdown()


if __name__ == "__main__":
    main()
