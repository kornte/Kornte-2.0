# Copyright (c) 2026. Kornte Biometrics / Kornte ERP.
# SPDX-License-Identifier: LicenseRef-KPL-1
"""OS-Integrated Biometric Interface Adapter (Windows WBF / Linux fprintd / macOS Touch ID).

Policy:
- Built-in laptop fingerprint sensors may ONLY be used for enrollment/local verification
  where the OS exposes a supported interface.
- They must NEVER be authorized as attendance check-in/check-out terminals.
- Windows Hello / NGC does NOT expose raw portable fingerprint templates.
"""
import os
import platform
import shutil
import subprocess
from typing import Dict


def probe_environment() -> Dict:
    sys_name = platform.system().lower()
    if sys_name == "windows":
        winbio = os.path.join(os.environ.get("WINDIR", r"C:\Windows"), "System32", "winbio.dll")
        svc_running = False
        try:
            out = subprocess.check_output(
                ["sc", "query", "WbioSrvc"],
                text=True,
                stderr=subprocess.DEVNULL,
                timeout=3,
            )
            svc_running = "RUNNING" in out.upper()
        except Exception:
            pass
        return {
            "adapter_code": "wbf_laptop_reader",
            "manufacturer": "Microsoft / OEM (WBF)",
            "driver_installed": os.path.isfile(winbio),
            "sdk_installed": os.path.isfile(winbio),
            "service_running": svc_running,
            "runtime_ready": os.path.isfile(winbio),
            "template_export_supported": False,
            "missing_components": [] if svc_running else ["Windows Biometric Service (WbioSrvc) not running"],
            "requires_admin": True if not svc_running else False,
            "install_instructions": (
                "Windows Biometric Framework (WBF) supports local Windows Hello authentication. "
                "It does not export raw portable fingerprint templates to external servers."
            ),
        }
    if sys_name == "linux":
        has_fprintd = bool(shutil.which("fprintd-list"))
        return {
            "adapter_code": "linux_fprintd_reader",
            "manufacturer": "libfprint / fprintd",
            "driver_installed": has_fprintd,
            "sdk_installed": has_fprintd,
            "service_running": has_fprintd,
            "runtime_ready": has_fprintd,
            "template_export_supported": False,
            "missing_components": [] if has_fprintd else ["fprintd / libfprint package"],
            "requires_admin": False,
            "install_instructions": "Install fprintd (`sudo apt install fprintd` or `dnf install fprintd`) for local OS biometric enrollment.",
        }
    return {
        "adapter_code": "os_biometric_generic",
        "manufacturer": platform.system(),
        "driver_installed": False,
        "sdk_installed": False,
        "runtime_ready": False,
        "template_export_supported": False,
        "missing_components": [f"OS biometric bridge not implemented for {platform.system()}"],
        "requires_admin": False,
        "install_instructions": "Use a supported USB enrollment reader or WebAuthn platform passkey.",
    }
