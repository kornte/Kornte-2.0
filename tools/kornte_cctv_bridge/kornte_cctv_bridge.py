#!/usr/bin/env python3
# SPDX-License-Identifier: LicenseRef-KPL-1
"""Kornte Local ONVIF / RTSP CCTV Bridge v1.0.0 (§7.1, §7.2, §7.3).

Deploys on the customer's site LAN / camera VLAN beside the NVR/DVR/IP cameras
(Hikvision, Dahua, Uniview, Axis, generic ONVIF/RTSP).

Responsibilities:
- TCP/RTSP reachability probing of cameras and NVRs (honest online/offline reporting).
- Outbound HTTPS heartbeat + health & storage telemetry sync to ``kornte_cctv``.
- METADATA-ONLY recording segment indexing (strictly rejects raw video BLOBs).
- Analytics event push into ``kornte.security.event`` (motion, line-crossing, tamper, ANPR).
- Zero plaintext camera passwords uploaded to Kornte ERP (secrets remain local).

Browser live-view note: Browsers cannot play raw RTSP directly. Pair this bridge
with a local media relay (e.g. MediaMTX or go2rtc) publishing authenticated
HLS/WebRTC endpoints, and set ``media_relay_base_url`` on the recorder.
"""

from __future__ import annotations

import argparse
import json
import logging
import socket
import sys
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

LOG = logging.getLogger("kornte_cctv_bridge")


def validate_config(cfg: dict[str, Any]) -> None:
    for key in ("kornte_url", "recorder_code", "bridge_token", "recorder_host"):
        if not str(cfg.get(key) or "").strip():
            raise ValueError(f"Missing required config key: {key}")
    for cam in (cfg.get("cameras") or []):
        if not cam.get("code") or not cam.get("host"):
            raise ValueError("Each camera entry requires 'code' and 'host'.")


def probe_tcp(host: str, port: int, timeout: float = 2.0) -> tuple[bool, str]:
    try:
        with socket.create_connection((host, int(port)), timeout=timeout):
            return True, f"TCP {host}:{port} reachable"
    except OSError as exc:
        return False, f"TCP {host}:{port} unreachable: {exc}"


def _http_post(url: str, headers: dict[str, str], payload: dict, timeout: int = 15) -> tuple[int, dict]:
    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(url, data=data, method="POST")
    req.add_header("Content-Type", "application/json; charset=utf-8")
    for k, v in headers.items():
        req.add_header(k, v)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            return resp.status, json.loads(raw) if raw else {}
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        try:
            return exc.code, json.loads(raw)
        except ValueError:
            return exc.code, {"error": raw[:200]}


class KornteCctvBridge:
    def __init__(self, cfg: dict[str, Any]):
        validate_config(cfg)
        self.base_url = cfg["kornte_url"].rstrip("/")
        self.recorder_code = cfg["recorder_code"].strip()
        self.recorder_host = cfg["recorder_host"].strip()
        self.recorder_port = int(cfg.get("recorder_rtsp_port", 554))
        self.cameras = list(cfg.get("cameras") or [])
        self.poll_interval = max(5, int(cfg.get("poll_interval_seconds", 15)))
        self.headers = {
            "X-Kornte-Recorder-Code": self.recorder_code,
            "Authorization": f"Bearer {cfg['bridge_token'].strip()}",
        }

    def probe_and_sync_heartbeat(self) -> tuple[int, dict]:
        nvr_ok, nvr_msg = probe_tcp(self.recorder_host, self.recorder_port, timeout=1.5)
        cam_statuses = []
        for cam in self.cameras:
            cok, cmsg = probe_tcp(cam["host"], int(cam.get("rtsp_port", 554)), timeout=1.5)
            cam_statuses.append({
                "code": cam["code"],
                "status": "online" if cok else "offline",
                "message": cmsg,
            })
        payload = {
            "status": "online" if nvr_ok else "offline",
            "storage_health": "unknown",
            "message": nvr_msg,
            "cameras": cam_statuses,
        }
        return _http_post(f"{self.base_url}/api/v1/cctv/bridge/heartbeat", self.headers, payload)

    def sync_segment_metadata(self, segments: list[dict]) -> tuple[int, dict]:
        # Client-side guard: never transmit video BLOB keys!
        for s in segments:
            for forbidden in ("video_bytes", "video_base64", "mp4_data", "blob"):
                if forbidden in s:
                    raise ValueError(f"Forbidden raw video field '{forbidden}' — metadata only!")
        return _http_post(
            f"{self.base_url}/api/v1/cctv/bridge/segments/sync",
            self.headers,
            {"segments": segments},
        )

    def push_event(self, camera_code: str, category: str, severity: str, summary: str) -> tuple[int, dict]:
        return _http_post(
            f"{self.base_url}/api/v1/cctv/bridge/events/push",
            self.headers,
            {"camera_code": camera_code, "category": category, "severity": severity, "summary": summary},
        )


def run_self_test() -> int:
    results: list[tuple[str, bool, str]] = []

    def check(name: str, cond: bool, detail: str = ""):
        results.append((name, bool(cond), detail))

    try:
        validate_config({})
        check("reject_empty_config", False)
    except ValueError:
        check("reject_empty_config", True)

    # Start loopback listener to emulate an online RTSP port
    sock_srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock_srv.bind(("127.0.0.1", 0))
    sock_srv.listen(5)
    open_port = sock_srv.getsockname()[1]

    received: list[tuple[str, dict]] = []

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            return

        def do_POST(self):
            if self.headers.get("Authorization") != "Bearer kcb_test_token":
                self.send_response(401)
                self.end_headers()
                return
            ln = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(ln).decode("utf-8") or "{}")
            received.append((self.path, body))
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"status":"ok"}')

    http_srv = HTTPServer(("127.0.0.1", 0), Handler)
    hport = http_srv.server_address[1]
    t = threading.Thread(target=http_srv.serve_forever, daemon=True)
    t.start()

    try:
        # Allocate and immediately close a port so it is guaranteed unreachable
        closed_s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        closed_s.bind(("127.0.0.1", 0))
        closed_port = closed_s.getsockname()[1]
        closed_s.close()

        br = KornteCctvBridge({
            "kornte_url": f"http://127.0.0.1:{hport}",
            "recorder_code": "NVR-TEST-01",
            "bridge_token": "kcb_test_token",
            "recorder_host": "127.0.0.1",
            "recorder_rtsp_port": open_port,
            "cameras": [
                {"code": "CAM-ON", "host": "127.0.0.1", "rtsp_port": open_port},
                {"code": "CAM-OFF", "host": "127.0.0.1", "rtsp_port": closed_port},
            ],
        })
        st, _ = br.probe_and_sync_heartbeat()
        check("heartbeat_200", st == 200)
        hb_body = received[0][1]
        cam_map = {c["code"]: c["status"] for c in hb_body["cameras"]}
        check("honest_online_camera_detected", cam_map.get("CAM-ON") == "online", str(cam_map))
        check("honest_offline_camera_detected", cam_map.get("CAM-OFF") == "offline", str(cam_map))

        # Segment metadata allowed
        st_seg, _ = br.sync_segment_metadata([{
            "camera_code": "CAM-ON",
            "nvr_track_ref": "TRK-001",
            "start_at": "2026-12-04 08:00:00",
            "end_at": "2026-12-04 08:15:00",
            "size_mb_estimate": 142.5,
        }])
        check("metadata_segment_sync_200", st_seg == 200)

        # Video BLOB strictly rejected client-side
        try:
            br.sync_segment_metadata([{"camera_code": "CAM-ON", "video_base64": "AAAA"}])
            check("reject_video_blob_upload", False)
        except ValueError:
            check("reject_video_blob_upload", True)

        # Analytics event push
        st_ev, _ = br.push_event("CAM-ON", "line_crossing", "high", "Perimeter line crossed")
        check("analytics_event_push_200", st_ev == 200)

        # Unauthorized token -> 401
        bad_br = KornteCctvBridge({
            "kornte_url": f"http://127.0.0.1:{hport}",
            "recorder_code": "NVR-TEST-01",
            "bridge_token": "wrong",
            "recorder_host": "127.0.0.1",
            "recorder_rtsp_port": open_port,
        })
        bad_st, _ = bad_br.probe_and_sync_heartbeat()
        check("unauthorized_token_401", bad_st == 401)
    finally:
        http_srv.shutdown()
        http_srv.server_close()
        sock_srv.close()

    passed = sum(1 for _, ok, _ in results if ok)
    for name, ok, det in results:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" ({det})" if det else ""))
    print(f"CCTV BRIDGE SELF-TEST: {passed}/{len(results)} PASS")
    return 0 if passed == len(results) else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Kornte Local ONVIF/RTSP CCTV Bridge")
    parser.add_argument("--config", help="Path to JSON configuration file")
    parser.add_argument("--once", action="store_true", help="Probe once and exit")
    parser.add_argument("--self-test", action="store_true", help="Run offline loopback self-test")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    if args.self_test:
        return run_self_test()
    if not args.config:
        parser.error("--config is required unless --self-test is passed.")
    br = KornteCctvBridge(json.loads(Path(args.config).read_text(encoding="utf-8")))
    if args.once:
        br.probe_and_sync_heartbeat()
        return 0
    while True:
        try:
            br.probe_and_sync_heartbeat()
        except Exception as exc:
            LOG.error("Bridge loop error: %s", exc)
        time.sleep(br.poll_interval)


if __name__ == "__main__":
    sys.exit(main())
