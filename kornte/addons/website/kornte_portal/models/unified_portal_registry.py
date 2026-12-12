# -*- coding: utf-8 -*-
"""Unified Multi-Role Identity & Portal Navigation Registry (Kornte v6.5.0).

Automatically resolves every active relationship carried by the signed-in user
(Employee, Manager/Supervisor, Customer, Supplier/Vendor, Business Partner,
Member, Administrator) on a single account without any manual role-switching
buttons. Runs 100% independently of ``kornte_ai``.
"""
import logging
from datetime import timedelta

from kornte import _, api, fields, models

_logger = logging.getLogger(__name__)


class UnifiedPortalRegistry(models.AbstractModel):
    _inherit = "portal.workspace.registry"

    # ------------------------------------------------------------------
    # Safe availability & relationship helpers
    # ------------------------------------------------------------------
    @api.model
    def _is_kornte_ai_portal_available(self):
        """Return True ONLY when optional ``kornte_ai`` is installed & enabled."""
        if not self._model_available("kornte.ai.agent"):
            return False
        user = self.env.user
        if not user or user._is_public():
            return False
        enabled = self.env["ir.config_parameter"].sudo().get_param(
            "kornte_ai.portal_assistant_enabled", "1"
        )
        return str(enabled).strip().lower() not in ("0", "false", "no", "off")

    @api.model
    def _get_user_employee(self):
        user = self.env.user
        if not user or user._is_public() or not self._model_available("hr.employee"):
            return self.env["res.partner"].browse()
        return self.env["hr.employee"].sudo().search([
            ("user_id", "=", user.id),
            ("active", "=", True),
            ("company_id", "in", user.company_ids.ids),
        ], limit=1)

    @api.model
    def _get_direct_reports(self, employee=None):
        """Return active hr.employee records directly reporting to ``employee``."""
        if not self._model_available("hr.employee"):
            return self.env["res.partner"].browse()
        emp = employee if employee is not None else self._get_user_employee()
        if not emp:
            return self.env["hr.employee"].sudo().browse()
        Emp = self.env["hr.employee"].sudo()
        managed_depts = self.env["hr.department"].sudo().search([
            ("manager_id", "=", emp.id),
            ("company_id", "in", self.env.user.company_ids.ids),
        ]) if self._model_available("hr.department") else []
        dept_ids = managed_depts.ids if managed_depts else []
        domain = [
            ("active", "=", True),
            ("id", "!=", emp.id),
            ("company_id", "in", self.env.user.company_ids.ids),
        ]
        if dept_ids:
            domain += ["|", ("parent_id", "=", emp.id), ("department_id", "in", dept_ids)]
        else:
            domain += [("parent_id", "=", emp.id)]
        return Emp.search(domain, order="name asc")

    @api.model
    def _has_customer_relationship(self, partner):
        comm = partner.commercial_partner_id
        if (partner.customer_rank or 0) > 0 or (comm.customer_rank or 0) > 0:
            return True
        cids = self.env.user.company_ids.ids or [self.env.company.id]
        if self._model_available("sale.order"):
            if self.env["sale.order"].sudo().search_count([
                ("partner_id", "child_of", comm.id), ("company_id", "in", cids),
            ], limit=1):
                return True
        if self._model_available("account.move"):
            if self.env["account.move"].sudo().search_count([
                ("commercial_partner_id", "=", comm.id),
                ("move_type", "in", ("out_invoice", "out_refund")),
                ("state", "=", "posted"),
                ("company_id", "in", cids),
            ], limit=1):
                return True
        return False

    @api.model
    def _has_supplier_relationship(self, partner):
        comm = partner.commercial_partner_id
        if (partner.supplier_rank or 0) > 0 or (comm.supplier_rank or 0) > 0:
            return True
        cids = self.env.user.company_ids.ids or [self.env.company.id]
        if self._model_available("purchase.order"):
            if self.env["purchase.order"].sudo().search_count([
                ("partner_id", "child_of", comm.id), ("company_id", "in", cids),
            ], limit=1):
                return True
        if self._model_available("account.move"):
            if self.env["account.move"].sudo().search_count([
                ("commercial_partner_id", "=", comm.id),
                ("move_type", "in", ("in_invoice", "in_refund")),
                ("state", "=", "posted"),
                ("company_id", "in", cids),
            ], limit=1):
                return True
        return False

    @api.model
    def _has_partner_external_relationship(self, partner):
        """True for members, resellers, contractors, project collaborators, etc."""
        comm = partner.commercial_partner_id
        if self._model_available("membership.member"):
            if self.env["membership.member"].sudo().search_count([("partner_id", "child_of", comm.id)], limit=1):
                return True
        if self._model_available("crm.lead") and "partner_assigned_id" in self.env["crm.lead"]._fields:
            if self.env["crm.lead"].sudo().search_count([("partner_assigned_id", "child_of", comm.id)], limit=1):
                return True
        if self._model_available("project.project"):
            if self.env["project.project"].sudo().search_count([("partner_id", "child_of", comm.id)], limit=1):
                return True
        return bool(self._portal_group_modules())

    @api.model
    def get_unread_notification_count(self):
        user = self.env.user
        if not user or user._is_public():
            return 0
        count = 0
        if self._model_available("mail.notification"):
            try:
                domain = [
                    ("res_partner_id", "=", user.partner_id.id),
                    ("is_read", "=", False),
                ]
                if user.share:
                    domain.append(("mail_message_id.is_internal", "=", False))
                count += self.env["mail.notification"].sudo().search_count(domain)
            except Exception:
                pass
        return count

    @api.model
    def get_pending_approvals_count(self, employee=None):
        user = self.env.user
        if not user or user._is_public() or user.share:
            return 0
        cids = user.company_ids.ids or [self.env.company.id]
        total = 0
        reports = self._get_direct_reports(employee)
        if reports and self._model_available("hr.leave"):
            total += self.env["hr.leave"].sudo().search_count([
                ("employee_id", "in", reports.ids),
                ("state", "in", ("confirm", "validate1")),
                ("company_id", "in", cids),
            ])
        if self._model_available("kornte.portal.request"):
            Req = self.env["kornte.portal.request"].sudo()
            if user.has_group("base.group_system"):
                total += Req.search_count([
                    ("state", "in", ("submitted", "under_review")),
                    ("company_id", "in", cids),
                ])
            else:
                emp_ids = reports.ids if reports else []
                dom = [
                    ("state", "in", ("submitted", "under_review")),
                    ("company_id", "in", cids),
                    ("requester_user_id", "!=", user.id),
                ]
                if emp_ids:
                    dom += ["|", ("assigned_user_id", "=", user.id), ("employee_ref_id", "in", emp_ids)]
                else:
                    dom += [("assigned_user_id", "=", user.id)]
                total += Req.search_count(dom)
        return total

    @api.model
    def get_identity_context(self, partner=None):
        user = self.env.user
        partner = partner or user.partner_id
        emp = self._get_user_employee()
        reports = self._get_direct_reports(emp) if emp else self.env["res.partner"].browse()
        is_admin = bool(user.has_group("base.group_system"))
        is_internal = bool(user.has_group("base.group_user"))
        is_employee = bool(emp)
        is_manager = bool(reports)
        is_customer = self._has_customer_relationship(partner)
        is_supplier = self._has_supplier_relationship(partner)
        is_partner_ext = self._has_partner_external_relationship(partner)
        open_reqs = 0
        if self._model_available("kornte.portal.request"):
            cids = user.company_ids.ids or [self.env.company.id]
            open_reqs = self.env["kornte.portal.request"].sudo().search_count([
                ("requester_user_id", "=", user.id),
                ("company_id", "in", cids),
                ("state", "in", ("draft", "submitted", "under_review", "awaiting_info", "in_progress")),
            ])
        return {
            "user_id": user.id,
            "partner_id": partner.id,
            "commercial_partner_id": partner.commercial_partner_id.id,
            "company_id": self.env.company.id,
            "company_name": self.env.company.name,
            "is_admin": is_admin,
            "is_internal": is_internal,
            "is_portal": bool(user.share),
            "is_employee": is_employee,
            "employee_id": emp.id if emp else False,
            "employee_job": (emp.job_title or (emp.job_id.name if "job_id" in emp._fields and emp.job_id else "")) if emp else "",
            "employee_dept": (emp.department_id.name if "department_id" in emp._fields and emp.department_id else "") if emp else "",
            "employee_manager": (emp.parent_id.name if "parent_id" in emp._fields and emp.parent_id else "") if emp else "",
            "is_manager": is_manager,
            "direct_report_count": len(reports) if emp else 0,
            "is_customer": is_customer,
            "is_supplier": is_supplier,
            "is_partner_external": is_partner_ext,
            "unread_notifications": self.get_unread_notification_count(),
            "pending_approvals": self.get_pending_approvals_count(emp) if is_internal else 0,
            "open_requests": open_reqs,
            "ai_available": self._is_kornte_ai_portal_available(),
        }

    # ------------------------------------------------------------------
    # Automatic multi-relationship role badges (NO manual toggles)
    # ------------------------------------------------------------------
    @api.model
    def get_roles(self, partner):
        ctx = self.get_identity_context(partner)
        roles, seen = [], set()

        def add(key, name, icon, kind, sequence):
            if key in seen:
                return
            seen.add(key)
            roles.append({"key": key, "name": name, "icon": icon, "kind": kind, "sequence": sequence})

        if ctx["is_admin"]:
            add("admin", _("Administrator"), "fa-shield", "internal", 5)
        if ctx["is_manager"]:
            add("manager", _("Manager (%s)") % ctx["direct_report_count"], "fa-sitemap", "internal", 8)
        if ctx["is_employee"]:
            add("employee", _("Employee"), "fa-id-badge", "internal", 12)
        elif ctx["is_internal"]:
            add("internal", _("Team Member"), "fa-briefcase", "internal", 12)
        if ctx["is_customer"]:
            add("customer", _("Customer"), "fa-shopping-bag", "base", 20)
        if ctx["is_supplier"]:
            add("vendor", _("Supplier / Vendor"), "fa-truck", "base", 25)
        if ctx["is_partner_external"] and not (ctx["is_customer"] or ctx["is_supplier"]):
            add("partner_ext", _("Partner / External"), "fa-handshake-o", "vertical", 30)
        elif ctx["is_partner_external"]:
            add("partner_ext", _("Partner"), "fa-handshake-o", "vertical", 30)
        if not roles and ctx["is_portal"]:
            add("portal", _("External Contact"), "fa-user-circle", "base", 35)

        granting = self._portal_role_group_ids()
        if granting:
            groups = self.env.user.sudo().group_ids.filtered(lambda g: g.id in granting)
            for g in groups.sorted(lambda g: (g.sequence, g.name or "")):
                add(f"group_{g.id}", g.name, self._role_icon(g.name), "vertical", 40 + (g.sequence or 0))
        return sorted(roles, key=lambda r: r["sequence"])[:8]

    # ------------------------------------------------------------------
    # Unified grouped navigation (zero duplicates, zero unauthorised links)
    # ------------------------------------------------------------------
    @api.model
    def _extension_navigation(self, partner):
        sections = list(super()._extension_navigation(partner) or [])
        ctx = self.get_identity_context(partner)

        # 1. Manager & Supervisor Team Hub (only for managers with direct reports)
        if ctx["is_manager"]:
            sections.append({
                "key": "team_management",
                "name": _("Team & Management"),
                "icon": "fa-sitemap",
                "sequence": 18,
                "items": [
                    {
                        "key": "team_overview",
                        "name": _("Team Overview"),
                        "url": "/workspace/team",
                        "icon": "fa-users",
                        "description": _("Direct reports, attendance, leave approvals and task assignment."),
                        "sequence": 10,
                    },
                    {
                        "key": "team_approvals",
                        "name": _("Pending Approvals"),
                        "url": "/workspace/requests?scope=review",
                        "icon": "fa-check-square-o",
                        "description": _("Review, approve, reject or return team and portal requests."),
                        "sequence": 20,
                    },
                ],
            })

        # 2. Customer Self-Service Hub (only when account has customer relationship)
        if ctx["is_customer"]:
            cust_items = [
                {
                    "key": "customer_hub",
                    "name": _("Customer Overview"),
                    "url": "/workspace/customer",
                    "icon": "fa-shopping-bag",
                    "description": _("Quotes, orders, invoices, payment proof and support tickets."),
                    "sequence": 5,
                },
                {
                    "key": "customer_quote_req",
                    "name": _("Request Quotation"),
                    "url": "/workspace/requests/new?type=quotation_request",
                    "icon": "fa-plus-circle",
                    "description": _("Request pricing for products or services."),
                    "sequence": 60,
                },
                {
                    "key": "customer_pay_proof",
                    "name": _("Submit Payment Proof"),
                    "url": "/workspace/requests/new?type=payment_evidence",
                    "icon": "fa-upload",
                    "description": _("Upload bank transfer or mobile-money receipt for verification."),
                    "sequence": 70,
                },
            ]
            sections.append({
                "key": "customer_desk",
                "name": _("Customer Portal"),
                "icon": "fa-shopping-bag",
                "sequence": 26,
                "items": cust_items,
            })

        # 3. Supplier & Vendor Hub (only when supplier relationship OR procurement admin)
        if ctx["is_supplier"] or (ctx["is_admin"] and self._model_available("purchase.order")):
            sections.append({
                "key": "supplier_desk",
                "name": _("Supplier Desk"),
                "icon": "fa-truck",
                "sequence": 28,
                "items": [
                    {
                        "key": "supplier_hub",
                        "name": _("Supplier Overview"),
                        "url": "/workspace/supplier",
                        "icon": "fa-truck",
                        "description": _("Purchase orders, RFQs, vendor bills, deliveries and compliance."),
                        "sequence": 10,
                    },
                    {
                        "key": "supplier_compliance",
                        "name": _("Compliance & Certs"),
                        "url": "/workspace/requests/new?type=supplier_compliance",
                        "icon": "fa-certificate",
                        "description": _("Upload tax clearance, insurance and supplier documents."),
                        "sequence": 20,
                    },
                    {
                        "key": "supplier_invoice_sub",
                        "name": _("Submit Invoice"),
                        "url": "/workspace/requests/new?type=supplier_invoice",
                        "icon": "fa-file-text-o",
                        "description": _("Submit supplier invoice documents linked to a purchase order."),
                        "sequence": 30,
                    },
                ],
            })

        # 4. Partner / Other External Workspace
        if ctx["is_partner_external"] and not ctx["is_internal"]:
            sections.append({
                "key": "partner_hub_section",
                "name": _("Partner Workspace"),
                "icon": "fa-handshake-o",
                "sequence": 29,
                "items": [
                    {
                        "key": "partner_hub",
                        "name": _("Partner Overview"),
                        "url": "/workspace/partner",
                        "icon": "fa-handshake-o",
                        "description": _("Agreements, shared projects, events, referrals and documents."),
                        "sequence": 10,
                    },
                ],
            })

        # 5. Unified Requests, Approvals & Notifications (available to all signed-in users)
        req_items = [
            {
                "key": "workspace_requests",
                "name": _("My Requests"),
                "url": "/workspace/requests",
                "icon": "fa-inbox",
                "description": _("Track status, attachments and approval history across all requests."),
                "sequence": 10,
            },
            {
                "key": "workspace_request_new",
                "name": _("New Request"),
                "url": "/workspace/requests/new",
                "icon": "fa-paper-plane-o",
                "description": _("Submit an HR, customer, supplier or service request."),
                "sequence": 15,
            },
            {
                "key": "workspace_notifications",
                "name": _("Notifications"),
                "url": "/workspace/notifications",
                "icon": "fa-bell-o",
                "description": _("Unread alerts, request status updates and activity reminders."),
                "sequence": 20,
            },
        ]
        sections.append({
            "key": "requests_hub",
            "name": _("Requests & Alerts"),
            "icon": "fa-inbox",
            "sequence": 22,
            "items": req_items,
        })

        # 6. Optional AI Assistant (hidden automatically when kornte_ai is absent/disabled)
        if ctx["ai_available"]:
            sections.append({
                "key": "ai_assistant",
                "name": _("AI Assistant"),
                "icon": "fa-magic",
                "sequence": 82,
                "items": [
                    {
                        "key": "workspace_ai",
                        "name": _("Work Assistant"),
                        "url": "/workspace/ai",
                        "icon": "fa-comments-o",
                        "description": _("Identity-aware assistant grounded in your authorised records."),
                        "sequence": 10,
                    },
                ],
            })

        # 7. Portal Administration (strictly system administrators only)
        if ctx["is_admin"]:
            sections.append({
                "key": "portal_admin",
                "name": _("Administration"),
                "icon": "fa-sliders",
                "sequence": 850,
                "items": [
                    {
                        "key": "workspace_admin",
                        "name": _("Portal Admin Console"),
                        "url": "/workspace/admin",
                        "icon": "fa-shield",
                        "description": _("User access, app availability, error monitoring and audit trails."),
                        "sequence": 10,
                    },
                ],
            })

        return sections

    @api.model
    def get_navigation(self, partner):
        """Deduplicate sections that share the same visible label (e.g., two 'Services' groups)."""
        raw = super().get_navigation(partner)
        by_label = {}
        ordered = []
        for sec in raw:
            label_key = str(sec.get("name") or "").strip().casefold()
            if label_key in by_label:
                existing = by_label[label_key]
                seen_urls = {it.get("url") for it in existing["items"]}
                for it in sec.get("items", []):
                    if it.get("url") not in seen_urls:
                        existing["items"].append(it)
                        seen_urls.add(it.get("url"))
                existing["active"] = bool(existing.get("active") or sec.get("active"))
                existing["direct"] = False
            else:
                copy_sec = dict(sec)
                copy_sec["items"] = list(sec.get("items", []))
                by_label[label_key] = copy_sec
                ordered.append(copy_sec)
        # Filter out broken or unapplicable vertical entries cleanly
        for sec in ordered:
            sec["items"].sort(key=lambda x: (x.get("sequence", 100), str(x.get("name", ""))))
        return [s for s in ordered if s["items"]]

    @api.model
    def get_account_page(self, partner):
        """Build rich, automatic, relationship-aware overview payload for ``/my``."""
        data = super().get_account_page(partner)
        ctx = self.get_identity_context(partner)
        user = self.env.user
        comm = partner.commercial_partner_id
        cids = user.company_ids.ids or [self.env.company.id]

        # Build crisp, semantic, role-relevant KPI cards (max 4 primary cards)
        kpis = []
        if ctx["is_manager"] or ctx["is_admin"]:
            kpis.append({
                "key": "kpi_approvals",
                "title": _("Pending Approvals"),
                "value": str(ctx["pending_approvals"]),
                "subtitle": _("Awaiting your review") if ctx["pending_approvals"] else _("All caught up"),
                "icon": "fa-check-square-o",
                "url": "/workspace/requests?scope=review" if not ctx["is_manager"] else "/workspace/team",
                "tone": "amber" if ctx["pending_approvals"] else "teal",
            })
        if ctx["is_employee"]:
            open_tasks = 0
            if self._model_available("project.task"):
                Task = self.env["project.task"].sudo()
                dom = [("user_ids", "in", [user.id]), ("active", "=", True)]
                if "has_template_ancestor" in Task._fields:
                    dom.append(("has_template_ancestor", "=", False))
                if "state" in Task._fields:
                    dom.append(("state", "not in", ("1_done", "1_canceled")))
                open_tasks = Task.search_count(dom)
            kpis.append({
                "key": "kpi_tasks",
                "title": _("Assigned Tasks"),
                "value": str(open_tasks),
                "subtitle": _("Active work items"),
                "icon": "fa-tasks",
                "url": "/workspace/tasks",
                "tone": "blue",
            })
            if self._model_available("hr.leave"):
                emp_id = ctx["employee_id"]
                pending_lv = self.env["hr.leave"].sudo().search_count([
                    ("employee_id", "=", emp_id), ("state", "in", ("confirm", "validate1")),
                ])
                kpis.append({
                    "key": "kpi_leave",
                    "title": _("Leave Requests"),
                    "value": str(pending_lv),
                    "subtitle": _("Pending approval") if pending_lv else _("View balances & apply"),
                    "icon": "fa-calendar-check-o",
                    "url": "/workspace/employee/leave",
                    "tone": "teal",
                })
        if ctx["is_customer"]:
            inv_count = 0
            if self._model_available("account.move"):
                inv_count = self.env["account.move"].sudo().search_count([
                    ("commercial_partner_id", "=", comm.id),
                    ("move_type", "=", "out_invoice"),
                    ("state", "=", "posted"),
                    ("payment_state", "in", ("not_paid", "partial")),
                    ("company_id", "in", cids),
                ])
            kpis.append({
                "key": "kpi_cust_inv",
                "title": _("Open Invoices"),
                "value": str(inv_count),
                "subtitle": _("Unpaid or partial"),
                "icon": "fa-file-text-o",
                "url": "/workspace/customer",
                "tone": "amber" if inv_count else "teal",
            })
            if self._model_available("sale.order"):
                so_count = self.env["sale.order"].sudo().search_count([
                    ("partner_id", "child_of", comm.id),
                    ("state", "in", ("sent", "sale")),
                    ("company_id", "in", cids),
                ])
                kpis.append({
                    "key": "kpi_cust_so",
                    "title": _("Orders & Quotes"),
                    "value": str(so_count),
                    "subtitle": _("Active sales documents"),
                    "icon": "fa-shopping-bag",
                    "url": "/my/orders",
                    "tone": "blue",
                })
        if ctx["is_supplier"]:
            po_count = 0
            if self._model_available("purchase.order"):
                po_count = self.env["purchase.order"].sudo().search_count([
                    ("partner_id", "child_of", comm.id),
                    ("state", "in", ("sent", "purchase")),
                    ("company_id", "in", cids),
                ])
            kpis.append({
                "key": "kpi_sup_po",
                "title": _("Purchase Orders"),
                "value": str(po_count),
                "subtitle": _("RFQs & confirmed POs"),
                "icon": "fa-truck",
                "url": "/workspace/supplier",
                "tone": "violet",
            })
            if self._model_available("account.move"):
                bill_count = self.env["account.move"].sudo().search_count([
                    ("commercial_partner_id", "=", comm.id),
                    ("move_type", "=", "in_invoice"),
                    ("state", "=", "posted"),
                    ("payment_state", "in", ("not_paid", "partial")),
                    ("company_id", "in", cids),
                ])
                kpis.append({
                    "key": "kpi_sup_bills",
                    "title": _("Open Bills"),
                    "value": str(bill_count),
                    "subtitle": _("Awaiting settlement"),
                    "icon": "fa-credit-card",
                    "url": "/workspace/supplier",
                    "tone": "amber" if bill_count else "teal",
                })

        # Always add Open Requests & Unread Alerts so every account sees real live KPIs
        kpis.append({
            "key": "kpi_requests",
            "title": _("My Open Requests"),
            "value": str(ctx["open_requests"]),
            "subtitle": _("Submitted & in progress"),
            "icon": "fa-inbox",
            "url": "/workspace/requests",
            "tone": "teal",
        })
        kpis.append({
            "key": "kpi_alerts",
            "title": _("Unread Alerts"),
            "value": str(ctx["unread_notifications"]),
            "subtitle": _("Messages & updates"),
            "icon": "fa-bell-o",
            "url": "/workspace/notifications",
            "tone": "violet" if ctx["unread_notifications"] else "slate",
        })

        # Deduplicate & cap to 4 crisp KPI cards
        data["account_widgets"] = kpis[:4]

        # Tailored Quick Actions (strictly matching authorised relationships)
        quick = []
        if ctx["is_employee"]:
            if self._model_available("hr.leave"):
                quick.append({"key": "qa_leave", "name": _("Apply for Leave"), "url": "/workspace/employee/leave", "icon": "fa-calendar-plus-o"})
            if self._model_available("hr.attendance"):
                quick.append({"key": "qa_att", "name": _("Attendance & Shifts"), "url": "/workspace/employee/attendance", "icon": "fa-clock-o"})
        if ctx["is_manager"]:
            quick.append({"key": "qa_team", "name": _("Review Team"), "url": "/workspace/team", "icon": "fa-users"})
        if ctx["is_customer"]:
            quick.append({"key": "qa_quote", "name": _("Request Quotation"), "url": "/workspace/requests/new?type=quotation_request", "icon": "fa-file-text-o"})
            quick.append({"key": "qa_pay", "name": _("Upload Payment Proof"), "url": "/workspace/requests/new?type=payment_evidence", "icon": "fa-upload"})
            quick.append({"key": "qa_support", "name": _("Open Support Ticket"), "url": "/workspace/requests/new?type=customer_support", "icon": "fa-life-ring"})
        if ctx["is_supplier"]:
            quick.append({"key": "qa_sup_po", "name": _("View Purchase Orders"), "url": "/workspace/supplier", "icon": "fa-truck"})
            quick.append({"key": "qa_sup_cert", "name": _("Upload Compliance Doc"), "url": "/workspace/requests/new?type=supplier_compliance", "icon": "fa-certificate"})
        quick.append({"key": "qa_req", "name": _("New Request"), "url": "/workspace/requests/new", "icon": "fa-paper-plane-o"})
        if ctx["ai_available"]:
            quick.append({"key": "qa_ai", "name": _("Ask AI Assistant"), "url": "/workspace/ai", "icon": "fa-magic"})
        if ctx["is_admin"]:
            quick.append({"key": "qa_admin", "name": _("Portal Admin"), "url": "/workspace/admin", "icon": "fa-shield"})
        data["account_quick_actions"] = quick[:7]

        # Recent own requests for the live activity snapshot on /my
        recent_reqs = []
        if self._model_available("kornte.portal.request"):
            recent_reqs = self.env["kornte.portal.request"].sudo().search([
                ("requester_user_id", "=", user.id),
                ("company_id", "in", cids),
            ], order="create_date desc, id desc", limit=5)

        data["identity_context"] = ctx
        data["recent_portal_requests"] = recent_reqs
        return data
