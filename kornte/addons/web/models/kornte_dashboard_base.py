# -*- coding: utf-8 -*-
# Part of Kornte. See LICENSE file for full copyright and licensing details.
"""Framework-native Kornte Dashboard base model (``kornte.dashboard.base``).

Provides a zero-dependency, LGPL-3, spec-driven server builder natively inside
the core ``web`` module so both open-source and premium applications can build
consistent, permission-aware Overviews without depending on any other app.

Example::

    class MyOverview(models.AbstractModel):
        _name = "my.app.overview"
        _inherit = "kornte.dashboard.base"
        _description = "My App Overview"

        @api.model
        def _cc_build(self, filters):
            return {
                "header": {
                    "eyebrow": "OPERATIONS",
                    "title": "My App Overview",
                    "description": "Live operational status and key actions.",
                },
                "kpis": [self._cc_kpi("Open Items", 12, "int", sub="Active now", tone="success")],
                "links": [self._cc_link("Records", "fa-list", self._cc_act_xmlid("my_app.action_records"))],
                "kpi_groups": [
                    self._cc_kpi_group("Status Breakdown", "fa-th-large", [
                        self._cc_kpi("Active", 10, "int", sub="On track", tone="success"),
                        self._cc_kpi("At Risk", 2, "int", sub="Needs attention", tone="warning"),
                    ]),
                ],
                "sections": [[
                    self._cc_panel("rows", "Recent Activity", 12, icon="fa-clock-o", items=[]),
                ]],
            }

Mount via an ``ir.actions.client`` record with ``tag = "kornte.dashboard"`` and
``params = {"model": "my.app.overview"}``.
"""
import logging
from datetime import date, datetime, timedelta

from dateutil.relativedelta import relativedelta

from kornte import api, fields, models
from kornte.exceptions import AccessError

_logger = logging.getLogger(__name__)

TONES = ("accent", "success", "warning", "danger", "info", "muted")
ACCENTS = ("teal", "emerald", "navy", "indigo", "blue", "violet", "amber", "rose", "cyan", "slate", "orange")
FORMATS = ("int", "number", "money", "pct", "days", "hours", "date", "datetime", "text")

STATE_TONES = {
    "success": {
        "done", "approved", "validated", "paid", "posted", "accepted", "confirmed_paid",
        "completed", "closed", "active", "in_progress_ok", "sale", "won", "returned",
        "reconciled", "submitted_ok", "published", "hired", "signed", "awarded",
        "received", "transmitted", "success", "online", "ok", "present",
    },
    "info": {
        "confirm", "confirmed", "submitted", "to_approve", "waiting", "sent", "open",
        "in_progress", "progress", "scheduled", "assigned", "running", "ongoing",
        "pending", "review", "in_review", "ready", "planned", "reserved", "picked_up",
        "processing", "queued",
    },
    "warning": {
        "draft_warning", "overdue", "late", "expiring", "at_risk", "on_hold", "hold",
        "partial", "partially_paid", "to_renew", "suspended", "escalated", "warning",
        "retry", "disputed", "degraded", "maintenance",
    },
    "danger": {
        "cancel", "cancelled", "canceled", "refused", "rejected", "failed", "error",
        "blocked", "lost", "expired", "terminated", "churned", "damaged", "blocker",
        "critical", "breach", "offline", "alarm",
    },
}


class KornteDashboardBase(models.AbstractModel):
    _name = "kornte.dashboard.base"
    _description = "Kornte Framework Dashboard Base"

    PERIODS = ("this_month", "last_month", "this_quarter", "this_year", "last_12")

    # ------------------------------------------------------------------
    # Public RPC entry point (called by the kornte.dashboard client action)
    # ------------------------------------------------------------------
    @api.model
    def kornte_dashboard(self, filters=None):
        """Return the complete permission-pruned dashboard specification."""
        filters = dict(filters or {})
        try:
            self._cc_require_dashboard_access()
            spec = self._cc_build(filters) or {}
            spec = self._cc_prune_inaccessible(spec) or {}
        except AccessError as error:
            _logger.info(
                "Kornte dashboard %s: access denied for uid %s: %s",
                self._name, self.env.uid, error,
            )
            spec = {
                "header": {
                    "eyebrow": self.env._("ACCESS CONTROL"),
                    "title": self._description,
                    "icon": "fa-lock",
                    "description": self.env._("You do not have access to the data behind this dashboard."),
                },
                "sections": [[
                    self._cc_panel(
                        "alerts",
                        self.env._("Access required"),
                        12,
                        icon="fa-lock",
                        items=[self._cc_alert(
                            self.env._("Ask your administrator to grant you the role for this application."),
                            "warning",
                            "fa-key",
                        )],
                    )
                ]],
            }
        spec.setdefault("header", {})
        spec["header"].setdefault("accent", "teal")
        spec.setdefault("kpis", [])
        for kpi in spec["kpis"]:
            if kpi.get("value") is False and kpi.get("fmt") in ("int", "number", "money"):
                kpi["value"] = 0
        for group in spec.get("kpi_groups") or []:
            for kpi in group.get("items") or []:
                if kpi.get("value") is False and kpi.get("fmt") in ("int", "number", "money"):
                    kpi["value"] = 0
        spec.setdefault("sections", [])
        company = self.env.company
        company_id = spec.pop("currency_company_id", None)
        if company_id and company_id in self.env.companies.ids:
            company = self.env["res.company"].browse(company_id)
        currency = company.currency_id
        spec["currency"] = {
            "symbol": currency.symbol or currency.name,
            "position": currency.position or "before",
            "digits": currency.decimal_places,
            "name": currency.name,
        }
        spec["updated"] = fields.Datetime.to_string(fields.Datetime.now())
        spec["company"] = company.display_name
        return spec

    def _cc_require_dashboard_access(self):
        """Override in subclasses restricted to specific security groups."""
        return True

    def _cc_action_accessible(self, action):
        """Return True if the current user can read the action target."""
        if not action:
            return True
        kind = action.get("type")
        model = action.get("model") if kind in ("model", "record") else False
        if kind == "xmlid":
            target = self.env.ref(action.get("xmlid"), raise_if_not_found=False)
            if not target:
                return False
            target = target.sudo()
            if target._name == "ir.actions.act_window":
                model = target.res_model
            elif target._name == "ir.actions.client":
                params = target.params or {}
                dashboard_model = params.get("model") if isinstance(params, dict) else False
                if dashboard_model and dashboard_model in self.env:
                    try:
                        self.env[dashboard_model]._cc_require_dashboard_access()
                    except AccessError:
                        return False
                    return True
                menus = self.env["ir.ui.menu"].sudo().search([
                    ("action", "=", "%s,%s" % (target._name, target.id)),
                    ("active", "=", True),
                ])
                if not menus:
                    return True
                user_groups = self.env.user.all_group_ids
                return any(not menu.group_ids or bool(menu.group_ids & user_groups) for menu in menus)
            else:
                return False
        elif kind in ("url", "method"):
            return True if kind == "url" else bool(action.get("model") and self._cc_model(action["model"]) is not None)
        return bool(model and self._cc_model(model) is not None)

    def _cc_prune_inaccessible(self, value):
        """Strip links, buttons, rows, and panels whose target is inaccessible."""
        if isinstance(value, list):
            return [
                item for item in (self._cc_prune_inaccessible(item) for item in value)
                if item is not None
            ]
        if not isinstance(value, dict):
            return value
        if value.get("action") and not self._cc_action_accessible(value["action"]):
            return None
        result = dict(value)
        for key in ("items", "rows", "actions", "links", "kpis", "kpi_groups", "sections"):
            if key in result:
                original = result[key]
                result[key] = self._cc_prune_inaccessible(original)
                if key in ("items", "rows") and original and not result[key] and result.get("type"):
                    return None
        return result

    def _cc_build(self, filters):  # pragma: no cover
        raise NotImplementedError

    # ------------------------------------------------------------------
    # Access-safe data helpers
    # ------------------------------------------------------------------
    def _cc_model(self, model):
        """Return recordset for ``model`` if installed and readable, else None."""
        if model not in self.env:
            return None
        records = self.env[model]
        try:
            return records if records.has_access("read") else None
        except AccessError:
            return None

    def _cc_count(self, model, domain=None):
        records = self._cc_model(model)
        return records.search_count(domain or []) if records is not None else None

    def _cc_sum(self, model, field, domain=None):
        records = self._cc_model(model)
        if records is None or field not in records._fields:
            return None
        return records._read_group(domain or [], [], ["%s:sum" % field])[0][0] or 0.0

    def _cc_group(self, model, domain, groupby, aggregates=("__count",), order=None, limit=None):
        records = self._cc_model(model)
        if records is None:
            return []
        return records._read_group(
            domain or [],
            [groupby] if isinstance(groupby, str) else list(groupby),
            list(aggregates),
            order=order,
            limit=limit,
        )

    def _cc_search(self, model, domain=None, order=None, limit=8):
        records = self._cc_model(model)
        return records.search(domain or [], order=order, limit=limit) if records is not None else None

    def _cc_company_domain(self, model, field="company_id"):
        records = self.env[model] if model in self.env else None
        if records is None or field not in records._fields:
            return []
        if records._fields[field].required:
            return [(field, "in", self.env.companies.ids)]
        return [(field, "in", self.env.companies.ids + [False])]

    # ------------------------------------------------------------------
    # Periods & time ranges
    # ------------------------------------------------------------------
    def _cc_period_options(self):
        _ = self.env._
        return [
            ["this_month", _("This month")],
            ["last_month", _("Last month")],
            ["this_quarter", _("This quarter")],
            ["this_year", _("This year")],
            ["last_12", _("Last 12 months")],
        ]

    def _cc_period(self, key):
        today = fields.Date.context_today(self)
        if key == "last_month":
            end = today.replace(day=1) - timedelta(days=1)
            return end.replace(day=1), end
        if key == "this_quarter":
            start = date(today.year, 3 * ((today.month - 1) // 3) + 1, 1)
            return start, start + relativedelta(months=3, days=-1)
        if key == "this_year":
            return date(today.year, 1, 1), date(today.year, 12, 31)
        if key == "last_12":
            start = today.replace(day=1) - relativedelta(months=11)
            return start, start + relativedelta(months=12, days=-1)
        start = today.replace(day=1)
        return start, start + relativedelta(months=1, days=-1)

    def _cc_months(self, count=6, end=None):
        end = end or fields.Date.context_today(self)
        first = end.replace(day=1)
        out = []
        for i in range(count - 1, -1, -1):
            start = first - relativedelta(months=i)
            out.append((start, start + relativedelta(months=1, days=-1), start.strftime("%b %Y")))
        return out

    # ------------------------------------------------------------------
    # Labels & semantic tones
    # ------------------------------------------------------------------
    def _cc_label(self, records_or_model, field, value):
        model = self.env[records_or_model] if isinstance(records_or_model, str) else records_or_model
        fld = model._fields.get(field)
        if not fld or value in (None, False):
            return value or ""
        if fld.type == "selection":
            return dict(fld._description_selection(self.env)).get(value, value)
        return value

    @staticmethod
    def _cc_tone(value):
        value = (value or "").lower()
        for tone, values in STATE_TONES.items():
            if value in values:
                return tone
        return "muted"

    def _cc_badge(self, record, field="state"):
        value = record[field]
        return {"label": self._cc_label(record, field, value), "tone": self._cc_tone(value)}

    # ------------------------------------------------------------------
    # Action descriptors
    # ------------------------------------------------------------------
    @staticmethod
    def _cc_act_model(model, name, domain=None, views=("list", "form"), context=None):
        return {
            "type": "model",
            "model": model,
            "name": name,
            "domain": list(domain or []),
            "views": list(views),
            "context": context or {},
        }

    @staticmethod
    def _cc_act_record(model, res_id):
        return {"type": "record", "model": model, "id": res_id}

    @staticmethod
    def _cc_act_xmlid(xmlid):
        return {"type": "xmlid", "xmlid": xmlid}

    @staticmethod
    def _cc_act_url(url):
        return {"type": "url", "url": url}

    # ------------------------------------------------------------------
    # Building blocks
    # ------------------------------------------------------------------
    @staticmethod
    def _cc_kpi(label, value, fmt="int", sub=None, tone=None, icon=None, action=None):
        return {
            "label": label,
            "value": value,
            "fmt": fmt,
            "sub": sub,
            "tone": tone,
            "icon": icon,
            "action": action,
        }

    @staticmethod
    def _cc_kpi_group(title, icon=None, items=None):
        return {"title": title, "icon": icon, "items": list(items or [])}

    @staticmethod
    def _cc_link(label, icon, action):
        return {"label": label, "icon": icon, "action": action}

    @staticmethod
    def _cc_button(label, icon, action, primary=False):
        return {"label": label, "icon": icon, "action": action, "primary": primary}

    @staticmethod
    def _cc_filter(key, label, options, value):
        return {"key": key, "label": label, "type": "select", "options": options, "value": value}

    @staticmethod
    def _cc_panel(kind, title, span=6, action=None, empty=None, icon=None, **kw):
        panel = {
            "type": kind,
            "title": title,
            "span": span,
            "action": action,
            "empty": empty,
            "icon": icon,
        }
        panel.update(kw)
        return panel

    @staticmethod
    def _cc_row(title, subtitle=None, badge=None, value=None, fmt=None, action=None, icon=None):
        return {
            "title": title,
            "subtitle": subtitle,
            "badge": badge,
            "value": value,
            "fmt": fmt,
            "action": action,
            "icon": icon,
        }

    @staticmethod
    def _cc_bar(label, value, total=None, fmt="int", sub=None, tone=None, action=None):
        pct = (100.0 * value / total) if total else 0.0
        return {
            "label": label,
            "value": value,
            "pct": round(max(0.0, min(100.0, pct)), 1),
            "fmt": fmt,
            "sub": sub,
            "tone": tone,
            "action": action,
        }

    @staticmethod
    def _cc_dataset(label, data, tone="accent", kind=None):
        return {"label": label, "data": [round(v or 0.0, 2) for v in data], "tone": tone, "kind": kind}

    @staticmethod
    def _cc_col(key, label, fmt="text", align=None):
        return {
            "key": key,
            "label": label,
            "fmt": fmt,
            "align": align or ("end" if fmt not in ("text", "date", "datetime") else "start"),
        }

    @staticmethod
    def _cc_metric(label, value, fmt="int", tone=None, sub=None, action=None):
        return {"label": label, "value": value, "fmt": fmt, "tone": tone, "sub": sub, "action": action}

    @staticmethod
    def _cc_alert(text, tone="warning", icon="fa-exclamation-triangle", action=None):
        return {"text": text, "tone": tone, "icon": icon, "action": action}

    @staticmethod
    def _cc_progress(label, value, target, fmt="int", tone=None, sub=None, action=None):
        pct = (100.0 * value / target) if target else 0.0
        if tone is None:
            tone = "success" if pct >= 100 else "warning" if pct >= 70 else "danger"
        return {
            "label": label,
            "value": value,
            "target": target,
            "pct": round(pct, 1),
            "fmt": fmt,
            "tone": tone,
            "sub": sub,
            "action": action,
        }

    @staticmethod
    def _cc_pct(part, whole):
        return round(100.0 * part / whole, 1) if whole else 0.0

    @staticmethod
    def _cc_dt(value):
        if isinstance(value, datetime):
            return fields.Datetime.to_string(value)
        if isinstance(value, date):
            return fields.Date.to_string(value)
        return value or None

    @staticmethod
    def _cc_and(*domains):
        out = []
        for domain in domains:
            out += list(domain or [])
        return out
