# Copyright (c) 2026. Kornte Biometrics / Kornte ERP.
# SPDX-License-Identifier: LicenseRef-KPL-1
"""Modular hardware adapter registry for Kornte Device Bridge."""
from typing import Dict

from . import digitalpersona, hikvision, os_biometric, secugen, zkteco


def probe_all_adapters() -> Dict[str, Dict]:
    return {
        "secugen": secugen.probe_environment(),
        "zkteco": zkteco.probe_environment(),
        "digitalpersona": digitalpersona.probe_environment(),
        "hikvision": hikvision.probe_environment(),
        "os_biometric": os_biometric.probe_environment(),
    }
