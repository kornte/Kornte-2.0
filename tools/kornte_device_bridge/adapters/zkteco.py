# Copyright (c) 2026. Kornte Biometrics / Kornte ERP.
# SPDX-License-Identifier: LicenseRef-KPL-1
"""ZKTeco Adapter (K40/iClock TCP/UDP 4370 Network Terminals + ZKFinger USB SDK)."""
import ctypes.util
import importlib.util
import os
import platform
from typing import Dict


def _load_biometric_scanner():
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
    path = os.path.join(repo_root, "addons", "ultra_attendance", "services", "biometric_scanner.py")
    spec = importlib.util.spec_from_file_location("kornte_bridge_biometric_scanner", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


probe_zkteco = _load_biometric_scanner().probe_zkteco


def _find_zkfinger_library() -> str:
    sys_name = platform.system().lower()
    candidates = []
    if sys_name == "windows":
        candidates = [
            os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "System32", "zkfp.dll"),
            os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "SysWOW64", "zkfp.dll"),
            os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "ZKTeco", "ZKFinger SDK", "zkfp.dll"),
            os.path.join(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)"), "ZKTeco", "ZKFinger SDK", "zkfp.dll"),
        ]
    elif sys_name == "linux":
        candidates = ["/usr/lib/libzkfp.so", "/usr/local/lib/libzkfp.so"]
    for p in candidates:
        if p and os.path.isfile(p):
            return p
    return ctypes.util.find_library("zkfp") or ""


def probe_environment() -> Dict:
    lib_path = _find_zkfinger_library()
    return {
        "adapter_code": "zkteco_usb_reader",
        "manufacturer": "ZKTeco",
        "driver_installed": bool(lib_path),
        "sdk_installed": bool(lib_path),
        "library_path": lib_path,
        "network_protocol_ready": True,  # TCP/UDP 4370 pure-Python probe requires no external DLL
        "runtime_ready": bool(lib_path),
        "missing_components": [] if lib_path else ["ZKTeco ZKFinger SDK v10+ (for USB readers like ZK9500/SLK20R)"],
        "requires_admin": True if not lib_path else False,
        "install_instructions": (
            "ZKTeco K40 / iClock LAN terminals communicate directly over TCP/UDP 4370 without a USB SDK. "
            "For ZKTeco USB readers (ZK9500, SLK20R, ZK4500), install the ZKTeco ZKFinger SDK v10+ driver "
            "with administrator privileges."
        ),
    }


def test_network_terminal(ip_address: str, port: int = 4370, timeout: float = 2.0, comm_key: int = 0) -> Dict:
    return probe_zkteco(ip_address, port=int(port or 4370), timeout=timeout, comm_key=comm_key)


def capture_fingerprint() -> Dict:
    lib_path = _find_zkfinger_library()
    if not lib_path:
        return {
            "ok": False,
            "error_code": "DRIVER_MISSING",
            "error": (
                "ZKTeco ZKFinger SDK (zkfp.dll / libzkfp.so) is not installed on this workstation. "
                "Install ZKTeco ZKFinger SDK v10+ and reconnect the USB reader, or enroll directly on a ZKTeco K40 terminal."
            ),
        }
    return {
        "ok": False,
        "error_code": "SDK_BINDING_REQUIRES_NATIVE_HOST",
        "error": (
            f"ZKTeco SDK detected at '{lib_path}', but interactive USB capture requires the vendor's active USB handle. "
            "Verify the reader is plugged in and not held exclusively by another process."
        ),
    }
