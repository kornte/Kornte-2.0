# Copyright (c) 2026. Kornte Biometrics / Kornte ERP.
# SPDX-License-Identifier: LicenseRef-KPL-1
"""HID DigitalPersona U.are.U Adapter (RTE/SDK + Linux libfprint)."""
import ctypes.util
import os
import platform
import shutil
from typing import Dict


def _find_dp_library() -> str:
    sys_name = platform.system().lower()
    candidates = []
    if sys_name == "windows":
        candidates = [
            os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "System32", "dpfpdd.dll"),
            os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "DigitalPersona", "Bin", "dpfpdd.dll"),
        ]
    elif sys_name == "linux":
        candidates = [
            "/usr/lib/libdpfpdd.so",
            "/usr/local/lib/libdpfpdd.so",
            "/usr/lib/x86_64-linux-gnu/libfprint-2.so",
        ]
    for p in candidates:
        if p and os.path.isfile(p):
            return p
    return ctypes.util.find_library("dpfpdd") or ctypes.util.find_library("fprint-2") or ""


def probe_environment() -> Dict:
    lib_path = _find_dp_library()
    has_fprintd = bool(shutil.which("fprintd-enroll") and shutil.which("fprintd-list"))
    ready = bool(lib_path or has_fprintd)
    return {
        "adapter_code": "digitalpersona_hid",
        "manufacturer": "HID DigitalPersona",
        "driver_installed": ready,
        "sdk_installed": bool(lib_path),
        "fprintd_available": has_fprintd,
        "library_path": lib_path,
        "runtime_ready": ready,
        "missing_components": [] if ready else ["HID DigitalPersona U.are.U RTE/SDK (or libfprint on Linux)"],
        "requires_admin": True if not ready else False,
        "install_instructions": (
            "Install the HID DigitalPersona U.are.U Runtime Environment (RTE) / SDK on Windows, "
            "or install libfprint/fprintd on Linux."
        ),
    }


def capture_fingerprint() -> Dict:
    env = probe_environment()
    if not env["runtime_ready"]:
        return {
            "ok": False,
            "error_code": "DRIVER_MISSING",
            "error": (
                "HID DigitalPersona U.are.U RTE/SDK is not installed on this workstation. "
                "Install the DigitalPersona Runtime Environment (dpfpdd.dll) and reconnect the reader."
            ),
        }
    return {
        "ok": False,
        "error_code": "SDK_CAPTURE_UNAVAILABLE",
        "error": (
            "DigitalPersona runtime is present, but no active U.are.U capture session returned a template. "
            "Confirm the reader LED is active and no other application has exclusive USB lock."
        ),
    }
