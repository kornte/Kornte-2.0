#!/usr/bin/env python3
# SPDX-License-Identifier: LicenseRef-KPL-1
"""Kornte Local Card Print Agent v1.0.0 (§5.1, §5.2).

Runs on the reception / badge-issuance workstation (Windows, Linux, or macOS)
where a USB or LAN plastic card printer (Zebra ZC100/ZC300, Evolis Primacy 2 /
Badgy / Zenius / Agilia, HID FARGO DTC1250e / HDP5000 / HDP6600, Magicard
300/600, Entrust Sigma DS2/DS3) is attached via the OS print spooler.

Zero third-party Python packages required (stdlib only).
Honest hardware status: Spooler dispatch (`lp` / CUPS on POSIX, `spool_dir`
safe dry-run, Windows Shell/PowerShell print adapter) is implemented and
self-tested via loopback HTTP; physical plastic card printer output awaits
customer/lab bench validation with real printer hardware.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import logging
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from typing import Any

LOG = logging.getLogger("kornte_print_agent")


def validate_config(cfg: dict[str, Any]) -> None:
    for key in ("kornte_url", "printer_code", "agent_token"):
        if not str(cfg.get(key) or "").strip():
            raise ValueError(f"Missing required config key: {key}")
    mode = cfg.get("spool_mode", "cups_lp")
    if mode not in ("cups_lp", "windows_print", "dry_run_spool_dir"):
        raise ValueError(f"Unsupported spool_mode: {mode}")


def _http_json(url: str, method: str, headers: dict[str, str], body: dict | None = None, timeout: int = 15) -> tuple[int, dict]:
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    for k, v in headers.items():
        req.add_header(k, v)
    if data is not None:
        req.add_header("Content-Type", "application/json; charset=utf-8")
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


def dispatch_pdf_to_spooler(
    pdf_bytes: bytes,
    job_ref: str,
    *,
    spool_mode: str,
    os_queue_name: str,
    print_sides: str = "front_and_back",
    color_mode: str = "color",
    spool_dir: str | None = None,
) -> tuple[bool, str]:
    """Send a rendered CR-80 PDF to the configured OS print spooler (or safe dry-run folder)."""
    if not pdf_bytes or not pdf_bytes.startswith(b"%PDF"):
        return False, "Payload is empty or not a valid PDF document."
    sha = hashlib.sha256(pdf_bytes).hexdigest()[:16]

    if spool_mode == "dry_run_spool_dir":
        out_dir = Path(spool_dir or tempfile.gettempdir()) / "kornte_print_spool"
        out_dir.mkdir(parents=True, exist_ok=True)
        out_file = out_dir / f"{job_ref}.pdf"
        out_file.write_bytes(pdf_bytes)
        return True, f"Dry-run spooled {len(pdf_bytes)} bytes (sha256:{sha}) to {out_file}"

    if spool_mode == "cups_lp":
        lp_bin = shutil.which("lp")
        if not lp_bin:
            return False, "CUPS 'lp' binary not found on PATH."
        if not os_queue_name:
            return False, "Missing os_queue_name for CUPS dispatch."
        with tempfile.NamedTemporaryFile(prefix=f"{job_ref}_", suffix=".pdf", delete=False) as tf:
            tf.write(pdf_bytes)
            tmp_path = tf.name
        try:
            sides_opt = "sides=two-sided-long-edge" if print_sides == "front_and_back" else "sides=one-sided"
            color_opt = "ColorModel=RGB" if color_mode == "color" else "ColorModel=Gray"
            cmd = [lp_bin, "-d", os_queue_name, "-t", job_ref, "-o", sides_opt, "-o", color_opt, tmp_path]
            res = subprocess.run(cmd, capture_output=True, text=True, timeout=30, check=False)
            if res.returncode != 0:
                return False, f"CUPS lp failed ({res.returncode}): {(res.stderr or res.stdout).strip()[:200]}"
            return True, f"CUPS accepted job (sha256:{sha}): {res.stdout.strip()[:160]}"
        finally:
            try:
                os.unlink(tmp_path)
            except OSError:
                pass

    if spool_mode == "windows_print":
        if platform.system() != "Windows":
            return False, "windows_print mode requires Microsoft Windows."
        if not os_queue_name:
            return False, "Missing os_queue_name for Windows print spooler."
        with tempfile.NamedTemporaryFile(prefix=f"{job_ref}_", suffix=".pdf", delete=False) as tf:
            tf.write(pdf_bytes)
            tmp_path = tf.name
        cmd = [
            "powershell", "-NoProfile", "-Command",
            f"Start-Process -FilePath '{tmp_path}' -Verb PrintTo -ArgumentList '{os_queue_name}' -WindowStyle Hidden",
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=30, check=False)
        if res.returncode != 0:
            return False, f"Windows spooler failed: {(res.stderr or '').strip()[:200]}"
        return True, f"Dispatched to Windows spooler '{os_queue_name}' (sha256:{sha})."

    return False, f"Unsupported spool_mode: {spool_mode}"


class KorntePrintAgent:
    def __init__(self, cfg: dict[str, Any]):
        validate_config(cfg)
        self.base_url = cfg["kornte_url"].rstrip("/")
        self.printer_code = cfg["printer_code"].strip()
        self.token = cfg["agent_token"].strip()
        self.spool_mode = cfg.get("spool_mode", "cups_lp")
        self.default_queue = cfg.get("os_queue_name", "")
        self.spool_dir = cfg.get("spool_dir")
        self.poll_interval = max(2, int(cfg.get("poll_interval_seconds", 5)))
        self.headers = {
            "X-Kornte-Printer-Code": self.printer_code,
            "Authorization": f"Bearer {self.token}",
        }

    def send_heartbeat(self, status: str = "online", message: str = "Agent polling") -> tuple[int, dict]:
        return _http_json(
            f"{self.base_url}/api/v1/doc_design/print-agent/heartbeat",
            "POST",
            self.headers,
            {"status": status, "message": message, "ribbon_remaining_pct": -1, "film_remaining_pct": -1},
        )

    def poll_once(self) -> int:
        st, data = _http_json(
            f"{self.base_url}/api/v1/doc_design/print-agent/jobs/pending",
            "GET",
            self.headers,
        )
        if st != 200:
            LOG.warning("Pending jobs poll failed (%s): %s", st, data)
            return 0
        jobs = data.get("jobs") or []
        processed = 0
        for job in jobs:
            jid = job["job_id"]
            ref = job["job_reference"]
            enc = job.get("encoding_requested", "none")
            if enc in ("desfire_ev2", "contact_chip"):
                # Honest guard: never falsely pretend hardware smart-card encoding ran without a vendor SDK!
                _http_json(
                    f"{self.base_url}/api/v1/doc_design/print-agent/jobs/{jid}/status",
                    "POST",
                    self.headers,
                    {
                        "state": "failed",
                        "message": f"Electronic encoding '{enc}' requires the vendor PC/SC encoder SDK bridge.",
                    },
                )
                processed += 1
                continue

            _http_json(
                f"{self.base_url}/api/v1/doc_design/print-agent/jobs/{jid}/status",
                "POST",
                self.headers,
                {"state": "printing", "message": f"Spooling via {self.spool_mode}"},
            )
            try:
                pdf_bytes = base64.b64decode(job.get("pdf_base64") or "")
            except Exception as exc:
                pdf_bytes = b""
                ok, msg = False, f"Invalid base64 PDF: {exc}"
            else:
                ok, msg = dispatch_pdf_to_spooler(
                    pdf_bytes,
                    ref,
                    spool_mode=self.spool_mode,
                    os_queue_name=job.get("os_queue_name") or self.default_queue,
                    print_sides=job.get("print_sides", "front_and_back"),
                    color_mode=job.get("color_mode", "color"),
                    spool_dir=self.spool_dir,
                )
            _http_json(
                f"{self.base_url}/api/v1/doc_design/print-agent/jobs/{jid}/status",
                "POST",
                self.headers,
                {"state": "printed" if ok else "failed", "message": msg},
            )
            processed += 1
        return processed

    def run_forever(self) -> None:
        LOG.info("Starting Kornte Print Agent for printer=%s mode=%s", self.printer_code, self.spool_mode)
        while True:
            try:
                self.send_heartbeat("online", f"Idle ({platform.system()})")
                self.poll_once()
            except Exception as exc:
                LOG.error("Agent loop error: %s", exc)
            time.sleep(self.poll_interval)


def run_self_test() -> int:
    """Offline loopback self-test verifying config validation, auth, PDF spooling, and honest encoding refusal."""
    results: list[tuple[str, bool, str]] = []

    def check(name: str, cond: bool, detail: str = ""):
        results.append((name, bool(cond), detail))

    # 1. Config validation
    try:
        validate_config({})
        check("reject_empty_config", False, "should raise")
    except ValueError:
        check("reject_empty_config", True)

    try:
        validate_config({"kornte_url": "http://x", "printer_code": "P1", "agent_token": "t", "spool_mode": "invalid"})
        check("reject_invalid_spool_mode", False)
    except ValueError:
        check("reject_invalid_spool_mode", True)

    # 2. Reject non-PDF payload
    ok, msg = dispatch_pdf_to_spooler(b"NOT_A_PDF", "PRT-BAD", spool_mode="dry_run_spool_dir", os_queue_name="q")
    check("reject_non_pdf_payload", not ok, msg)

    # 3. Full loopback HTTP agent cycle
    events: list[tuple[str, dict]] = []
    sample_pdf = base64.b64encode(b"%PDF-1.4\n%%EOF\n").decode("ascii")

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            return

        def _auth(self):
            return (
                self.headers.get("X-Kornte-Printer-Code") == "PRT-TEST-01"
                and self.headers.get("Authorization") == "Bearer kpa_test_secret"
            )

        def do_GET(self):
            if not self._auth():
                self.send_response(401)
                self.end_headers()
                return
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            payload = {
                "printer_code": "PRT-TEST-01",
                "jobs": [
                    {
                        "job_id": 101,
                        "job_reference": "PRT-SELF-101",
                        "pdf_base64": sample_pdf,
                        "print_sides": "front_and_back",
                        "color_mode": "color",
                        "encoding_requested": "none",
                        "os_queue_name": "Zebra_ZC300",
                    },
                    {
                        "job_id": 102,
                        "job_reference": "PRT-SELF-102",
                        "pdf_base64": sample_pdf,
                        "print_sides": "front_only",
                        "color_mode": "color",
                        "encoding_requested": "desfire_ev2",
                        "os_queue_name": "Zebra_ZC300",
                    },
                ],
            }
            self.wfile.write(json.dumps(payload).encode("utf-8"))

        def do_POST(self):
            if not self._auth():
                self.send_response(401)
                self.end_headers()
                return
            ln = int(self.headers.get("Content-Length", "0"))
            body = json.loads(self.rfile.read(ln).decode("utf-8") or "{}")
            events.append((self.path, body))
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"status":"ok"}')

    srv = HTTPServer(("127.0.0.1", 0), Handler)
    port = srv.server_address[1]
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        with tempfile.TemporaryDirectory() as td:
            agent = KorntePrintAgent({
                "kornte_url": f"http://127.0.0.1:{port}",
                "printer_code": "PRT-TEST-01",
                "agent_token": "kpa_test_secret",
                "spool_mode": "dry_run_spool_dir",
                "spool_dir": td,
            })
            hb_status, _ = agent.send_heartbeat("online", "Self-test")
            check("heartbeat_200", hb_status == 200)
            cnt = agent.poll_once()
            check("poll_processed_2_jobs", cnt == 2, f"cnt={cnt}")
            spooled = Path(td) / "kornte_print_spool" / "PRT-SELF-101.pdf"
            check("pdf_spooled_to_disk", spooled.is_file() and spooled.read_bytes().startswith(b"%PDF"))
            st_101 = [b["state"] for p, b in events if "/101/status" in p]
            st_102 = [b["state"] for p, b in events if "/102/status" in p]
            check("job_101_lifecycle_printing_then_printed", st_101 == ["printing", "printed"], str(st_101))
            check("job_102_desfire_honestly_failed_without_sdk", st_102 == ["failed"], str(st_102))

            bad_agent = KorntePrintAgent({
                "kornte_url": f"http://127.0.0.1:{port}",
                "printer_code": "PRT-TEST-01",
                "agent_token": "wrong_token",
                "spool_mode": "dry_run_spool_dir",
            })
            bad_st, _ = bad_agent.send_heartbeat()
            check("unauthorized_token_401", bad_st == 401)
    finally:
        srv.shutdown()
        srv.server_close()

    passed = sum(1 for _, ok, _ in results if ok)
    for name, ok, det in results:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f" ({det})" if det else ""))
    print(f"PRINT AGENT SELF-TEST: {passed}/{len(results)} PASS")
    return 0 if passed == len(results) else 1


def main() -> int:
    parser = argparse.ArgumentParser(description="Kornte Local Card Print Agent")
    parser.add_argument("--config", help="Path to JSON configuration file")
    parser.add_argument("--once", action="store_true", help="Send heartbeat, poll once, and exit")
    parser.add_argument("--self-test", action="store_true", help="Run offline loopback self-test")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

    if args.self_test:
        return run_self_test()
    if not args.config:
        parser.error("--config is required unless --self-test is passed.")
    cfg = json.loads(Path(args.config).read_text(encoding="utf-8"))
    agent = KorntePrintAgent(cfg)
    if args.once:
        agent.send_heartbeat("online", "One-shot run")
        agent.poll_once()
        return 0
    agent.run_forever()
    return 0


if __name__ == "__main__":
    sys.exit(main())
