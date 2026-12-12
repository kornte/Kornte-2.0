# Copyright (c) 2026. Kornte Biometrics / Kornte ERP.
# SPDX-License-Identifier: LicenseRef-KPL-1
"""Hikvision ISAPI Network Terminal Adapter."""
import ssl
import urllib.error
import urllib.request
from typing import Dict


def probe_environment() -> Dict:
    return {
        "adapter_code": "hikvision_isapi",
        "manufacturer": "Hikvision",
        "driver_installed": True,
        "sdk_installed": True,
        "network_protocol_ready": True,
        "runtime_ready": True,
        "missing_components": [],
        "requires_admin": False,
        "install_instructions": "No local USB driver required. Connect Hikvision DS-K1T / MinMoe over LAN/TLS with ISAPI credentials.",
    }


def test_network_terminal(ip_address: str, port: int = 80, use_https: bool = False, timeout: float = 2.5) -> Dict:
    scheme = "https" if use_https or int(port or 80) == 443 else "http"
    url = f"{scheme}://{ip_address}:{int(port or 80)}/ISAPI/System/deviceInfo"
    ctx = ssl._create_unverified_context() if scheme == "https" else None
    req = urllib.request.Request(url, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            return {"ok": True, "protocol": "hikvision_isapi", "http_status": resp.status, "auth_required": False}
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            return {
                "ok": True,
                "protocol": "hikvision_isapi",
                "http_status": exc.code,
                "auth_required": True,
                "message": "Hikvision ISAPI endpoint reachable (Digest/Basic authentication required).",
            }
        return {"ok": False, "protocol": "hikvision_isapi", "http_status": exc.code, "error": str(exc)}
    except Exception as exc:
        return {"ok": False, "protocol": "hikvision_isapi", "error": f"Hikvision ISAPI unreachable at {url}: {exc}"}
