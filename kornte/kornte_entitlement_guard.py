# -*- coding: utf-8 -*-
"""Core Server-Side Canonical Premium Application Registry & Loader Guard.

Resides in the core ``kornte`` package so removing ``pro_engine`` from a premium
module's ``__manifest__.py`` or editing its ``license`` field CANNOT reclassify a
canonical Kornte premium (KPL-1) application as open-source.

Open-source / community / OCA / core ``LGPL-3`` modules (including upstream
``AGPL-3`` ``field_service`` provenance) are NEVER placed in ``CANONICAL_KPL1_MODULES``.
"""

from __future__ import annotations

import hashlib
import logging
import os

_logger = logging.getLogger(__name__)

# Control-plane / bootstrap modules that remain accessible to administrators so
# customers can always sign in, view trials, import signed leases, and manage accounts.
BOOTSTRAP_EXEMPT_MODULES: frozenset[str] = frozenset({
    "pro_engine",
    "kornte_marketplace",
    "kornte_admin",
})

# Kornte-operated products with preserved upstream open-source license lineage.
# Classified as Kornte products in ownership registry, NEVER subject to KPL-1 locking.
KORNTE_OPERATED_OSS_MODULES: frozenset[str] = frozenset({
    "field_service",
})

# Canonical frozen set of all 122 KPL-1 custom modules (server-authoritative).
# Tampering with a module's local __manifest__.py cannot remove it from this set.
CANONICAL_KPL1_MODULES: frozenset[str] = frozenset({
    "accounting", "amazon_studio", "appointments", "appraisal", "approvals",
    "audiocast", "barcode", "compliance", "crm_enterprise",
    "dashboards_pro", "doc_design", "documents", "facility_services", "helpdesk",
    "hr_governace", "ke_autopayments", "ke_mpesa", "kornte_admin", "kornte_ai",
    "kornte_conferencing", "kornte_connect", "kornte_construction", "kornte_convene",
    "kornte_cctv",
    "kornte_creators", "kornte_energy", "kornte_farm", "kornte_federation",
    "kornte_hotel", "kornte_identity_access", "kornte_insurance", "kornte_iot", "kornte_legal",
    "kornte_logistics", "kornte_marketplace", "kornte_paas", "kornte_properties",
    "kornte_saas", "kornte_sacco", "kornte_school", "kornte_tours", "kornte_trade",
    "korntecare_ayrh", "korntecare_billing", "korntecare_blood_bank",
    "korntecare_cardiology", "korntecare_core", "korntecare_cssd",
    "korntecare_dental", "korntecare_dialysis", "korntecare_emergency",
    "korntecare_endoscopy", "korntecare_ent_audiology", "korntecare_icu",
    "korntecare_inpatient", "korntecare_laboratory", "korntecare_maternity",
    "korntecare_mental_health", "korntecare_mortuary", "korntecare_nursing",
    "korntecare_nutrition", "korntecare_oncology", "korntecare_ophthalmology",
    "korntecare_outreach", "korntecare_paediatrics", "korntecare_pathology",
    "korntecare_pharmacy", "korntecare_radiology", "korntecare_rehabilitation",
    "korntecare_telemedicine", "korntecare_theatre", "kra_etims", "loan",
    "loan_enterprise", "mailbox", "maintenance_mro", "marketing", "mrp_planning",
    "mrp_plm", "partner_kyc", "payroll", "payroll_account", "payroll_ke",
    "pettycash", "planning", "planning_project", "planning_sale",
    "pos_enterprise", "pro_engine", "project_enterprise", "purchase_enterprise",
    "quality_control", "referral", "referral_recruitment", "rental",
    "rental_enterprise", "sales_enterprise", "shopify_studio", "sign",
    "stock_enterprise", "studio", "subscription", "subscription_account",
    "subscription_sale", "tenders", "tenders_accounting", "tenders_purchase",
    "timesheet_grid", "ultra_advocacy", "ultra_attendance", "ultra_donations",
    "ultra_events", "ultra_learning", "ultra_memberships", "ultra_research",
    "voip", "volunteers", "volunteers_planning", "web_gantt", "web_map",
    "web_mobile", "whatsapp", "wp_studio",
})

# Non-bootstrap premium modules subject to mandatory runtime entitlement enforcement.
ENFORCED_PREMIUM_MODULES: frozenset[str] = CANONICAL_KPL1_MODULES - BOOTSTRAP_EXEMPT_MODULES

# Internal pre-dependency of pro_engine itself (only exempt while installing pro_engine directly
# to avoid a circular manifest dependency graph).
PRO_ENGINE_PRE_DEPS: frozenset[str] = frozenset({"kornte_ai"})

# Minimum compatible Pro Engine semantic version required by v6.1+ premium applications.
MINIMUM_PRO_ENGINE_VERSION: str = "2.1.0"

CANONICAL_REGISTRY_SHA256: str = hashlib.sha256(
    "\n".join(sorted(CANONICAL_KPL1_MODULES)).encode("utf-8")
).hexdigest()


def is_canonical_premium_module(module_name: str | None) -> bool:
    """Return True if ``module_name`` is a canonical KPL-1 module requiring Pro Engine."""
    code = (module_name or "").strip()
    return code in ENFORCED_PREMIUM_MODULES


def requires_pro_engine_dependency(module_name: str | None, license_code: str | None = None) -> bool:
    """Return True if installing ``module_name`` strictly requires ``pro_engine`` first.

    Covers every canonical KPL-1 module AND any module declaring license ``KPL-1``,
    excluding ``pro_engine`` itself. Open-source modules (LGPL-3, AGPL-3, MIT, etc.)
    including clean-room ``field_service`` return False.
    """
    code = (module_name or "").strip()
    if not code or code == "pro_engine" or code in KORNTE_OPERATED_OSS_MODULES:
        return False
    if code in CANONICAL_KPL1_MODULES:
        return True
    return (license_code or "").strip().upper() == "KPL-1"


def parse_module_version_tuple(version_str: str | None) -> tuple[int, ...]:
    """Parse a Kornte module version string (e.g. '2.0.2.1.0', '19.0.2.1.0', or '2.1.0') into ints.

    Strips leading platform series prefixes ('2.0.', '19.0.', etc.) when 5+ numeric parts exist.
    """
    raw = (version_str or "").strip()
    if not raw:
        return ()
    parts: list[int] = []
    for tok in raw.replace("-", ".").split("."):
        digits = "".join(ch for ch in tok if ch.isdigit())
        if digits:
            parts.append(int(digits))
    if len(parts) >= 5 and parts[0] in (1, 2, 3, 17, 18, 19, 20) and parts[1] == 0:
        parts = parts[2:]
    return tuple(parts)


def check_pro_engine_compatibility(
    installed_version: str | None,
    required_min: str | None = None,
) -> tuple[bool, str]:
    """Verify an installed ``pro_engine`` version meets the required minimum version."""
    min_ver = (required_min or MINIMUM_PRO_ENGINE_VERSION).strip()
    inst_t = parse_module_version_tuple(installed_version)
    req_t = parse_module_version_tuple(min_ver)
    if not inst_t:
        return (
            False,
            f"Installed 'pro_engine' reports no valid version (expected >= {min_ver}). "
            "Upgrade or repair 'pro_engine' before installing or upgrading premium applications.",
        )
    # Pad shorter tuple with zeros for accurate numeric comparison
    width = max(len(inst_t), len(req_t))
    inst_p = inst_t + (0,) * (width - len(inst_t))
    req_p = req_t + (0,) * (width - len(req_t))
    if inst_p < req_p:
        return (
            False,
            f"Installed 'pro_engine' version '{installed_version}' is incompatible "
            f"(minimum required: '{min_ver}'). Upgrade 'pro_engine' first.",
        )
    return True, "ok"


def verify_loaded_graph_pro_engine(registry, loaded_modules: set[str]) -> dict:
    """Inspect a loaded module graph for canonical KPL-1 modules loaded without ``pro_engine``.

    Sets ``registry._kornte_missing_pro_engine_modules`` so runtime callers can enforce
    read-only preservation even if a developer removed ``pro_engine`` from manifests.
    When ``KORNTE_STRICT_PRO_ENGINE_LOADER=1`` is set (production strict mode), refuses
    to boot a database that loads premium modules without ``pro_engine``.
    """
    premium_loaded = sorted(m for m in loaded_modules if m in ENFORCED_PREMIUM_MODULES)
    has_pro_engine = "pro_engine" in loaded_modules
    missing = [] if has_pro_engine else premium_loaded
    registry._kornte_missing_pro_engine_modules = frozenset(missing)
    registry._kornte_pro_engine_active = has_pro_engine

    if missing:
        msg = (
            f"SECURITY ALERT: {len(missing)} canonical KPL-1 premium module(s) loaded in DB "
            f"'{getattr(registry, 'db_name', '?')}' WITHOUT 'pro_engine' installed: "
            f"{missing[:10]}{'...' if len(missing) > 10 else ''}. "
            "Premium mutations are restricted; existing customer data remains readable."
        )
        _logger.error(msg)
        if os.environ.get("KORNTE_STRICT_PRO_ENGINE_LOADER") == "1":
            raise RuntimeError(msg)

    return {
        "pro_engine_active": has_pro_engine,
        "premium_loaded_count": len(premium_loaded),
        "unprotected_modules": missing,
        "registry_sha256": CANONICAL_REGISTRY_SHA256,
    }
