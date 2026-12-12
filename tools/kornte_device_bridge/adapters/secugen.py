# Copyright (c) 2026. Kornte Biometrics / Kornte ERP.
# SPDX-License-Identifier: LicenseRef-KPL-1
"""SecuGen USB Fingerprint Adapter (WebAPI SGIBioSrv + FDx SDK Pro)."""
import ctypes
import ctypes.util
import json
import os
import platform
import urllib.error
import urllib.parse
import urllib.request
from typing import Dict

WEBAPI_ENDPOINTS = (
    "https://localhost:8443/SGIFPCapture",
    "http://localhost:8000/SGIFPCapture",
)


def _find_fdx_library() -> str:
    sys_name = platform.system().lower()
    candidates = []
    if sys_name == "windows":
        candidates = [
            os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "System32", "sgfplib.dll"),
            os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "SecuGen", "FDx SDK Pro for Windows", "bin", "x64", "sgfplib.dll"),
            os.path.join(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), "SecuGen", "FDx SDK Pro for Windows", "bin", "x64", "sgfplib.dll"),
        ]
    elif sys_name == "linux":
        candidates = [
            "/usr/local/lib/libsgfplib.so",
            "/usr/lib/libsgfplib.so",
            "/usr/lib/x86_64-linux-gnu/libsgfplib.so",
        ]
    for p in candidates:
        if p and os.path.isfile(p):
            return p
    found = ctypes.util.find_library("sgfplib")
    return found or ""


def _probe_webapi(timeout: float = 1.5) -> Dict:
    for url in WEBAPI_ENDPOINTS:
        try:
            req = urllib.request.Request(url.replace("/SGIFPCapture", "/SGIFPGetData") if False else url, method="OPTIONS")
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return {"running": True, "endpoint": url, "status": resp.status}
        except urllib.error.HTTPError as exc:
            # SGIBioSrv often responds 400/405 to OPTIONS/GET, which still proves it is listening.
            return {"running": True, "endpoint": url, "status": exc.code}
        except Exception:
            continue
    return {"running": False, "endpoint": "", "status": 0}


def probe_environment() -> Dict:
    lib_path = _find_fdx_library()
    webapi = _probe_webapi()
    ready = bool(lib_path or webapi["running"])
    missing = []
    if not ready:
        missing.append("SecuGen FDx SDK / WebAPI (SGIBioSrv)")
    return {
        "adapter_code": "secugen_hamster",
        "manufacturer": "SecuGen",
        "driver_installed": bool(lib_path or webapi["running"]),
        "sdk_installed": bool(lib_path),
        "webapi_running": bool(webapi["running"]),
        "webapi_endpoint": webapi["endpoint"],
        "library_path": lib_path,
        "runtime_ready": ready,
        "missing_components": missing,
        "requires_admin": False,
        "install_instructions": (
            "Install the official SecuGen Windows/Linux driver and SecuGen WebAPI (SGIBioSrv) "
            "or FDx SDK Pro. Administrator privileges are required once to install the USB driver."
        ),
    }


def capture_fingerprint(timeout_ms: int = 10000, quality: int = 50) -> Dict:
    webapi = _probe_webapi()
    if webapi["running"]:
        url = webapi["endpoint"]
        body = urllib.parse.urlencode({
            "Timeout": str(int(timeout_ms)),
            "Quality": str(int(quality)),
            "licstr": "",
            "templateFormat": "ISO",
        }).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=body,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=max(5, int(timeout_ms / 1000) + 3)) as resp:
                data = json.loads(resp.read().decode("utf-8", errors="replace"))
            if data.get("ErrorCode") == 0 and data.get("TemplateBase64"):
                return {
                    "ok": True,
                    "template_b64": data["TemplateBase64"],
                    "template_format": "ISO-19794-2",
                    "quality": int(data.get("ImageQuality") or 80),
                    "preview_bmp_b64": data.get("BMPBase64") or "",
                    "transport": "secugen_webapi",
                }
            return {
                "ok": False,
                "error_code": f"SECUGEN_ERR_{data.get('ErrorCode')}",
                "error": f"SecuGen WebAPI returned ErrorCode {data.get('ErrorCode')}. Ensure a finger is placed cleanly on the sensor.",
            }
        except Exception as exc:
            return {
                "ok": False,
                "error_code": "SECUGEN_WEBAPI_ERROR",
                "error": f"SecuGen WebAPI capture failed: {exc}",
            }

    lib_path = _find_fdx_library()
    if not lib_path:
        return {
            "ok": False,
            "error_code": "DRIVER_MISSING",
            "error": (
                "SecuGen driver / WebAPI (SGIBioSrv) is not detected on this workstation. "
                "Install SecuGen WebAPI or FDx SDK Pro, then reconnect the reader."
            ),
        }
    return {
        "ok": False,
        "error_code": "WEBAPI_SERVICE_STOPPED",
        "error": (
            f"SecuGen library found at '{lib_path}', but SGIBioSrv WebAPI is not running. "
            "Start the SecuGen WebAPI service to capture ISO-19794-2 templates."
        ),
    }
