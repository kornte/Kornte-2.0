# -*- coding: utf-8 -*-
"""Unified Portal Request, Approval & Error Monitoring Models (Kornte v6.5.0).

Lives inside core ``website.kornte_portal`` with ZERO dependency on ``kornte_ai``
or vertical addons so every standard portal request workflow works everywhere.
"""
import json
import logging

from kornte import _, api, fields, models
from kornte.exceptions import AccessError, UserError, ValidationError

_logger = logging.getLogger(__name__)

# Tailored workflow stage definitions per request category
REQUEST_STAGES = [
    ("draft", "Draft"),
    ("submitted", "Submitted"),
    ("under_review", "Under Review"),
    ("awaiting_info", "Awaiting Information"),
    ("approved", "Approved"),
    ("rejected", "Rejected"),
    ("in_progress", "In Progress"),
    ("completed", "Completed"),
    ("cancelled", "Cancelled"),
]

REQUEST_TYPES = [
    ("profile_update", "Employee Profile Update"),
    ("employment_letter", "Employment Letter / HR Document"),
    ("attendance_correction", "Attendance Correction"),
    ("hr_enquiry", "HR & Payroll Enquiry"),
    ("quotation_request", "Customer Quotation Request"),
    ("payment_evidence", "Payment Evidence Verification"),
    ("customer_support", "Customer Support / Complaint"),
    ("service_request", "Service / Appointment Request"),
    ("supplier_compliance", "Supplier Compliance Document"),
    ("supplier_invoice", "Supplier Invoice Submission"),
    ("supplier_delivery", "Supplier Delivery Update"),
    ("supplier_enquiry", "Supplier / Procurement Enquiry"),
    ("partner_enquiry", "Partner / External Request"),
    ("general", "General Operational Request"),
]

AUDIENCE_TYPES = [
    ("employee", "Employee"),
    ("customer", "Customer"),
    ("supplier", "Supplier / Vendor"),
    ("partner", "Business Partner"),
    ("internal", "Internal / Admin"),
]

TYPE_TO_AUDIENCE = {
    "profile_update": "employee",
    "employment_letter": "employee",
    "attendance_correction": "employee",
    "hr_enquiry": "employee",
    "quotation_request": "customer",
    "payment_evidence": "customer",
    "customer_support": "customer",
    "service_request": "customer",
    "supplier_compliance": "supplier",
    "supplier_invoice": "supplier",
    "supplier_delivery": "supplier",
    "supplier_enquiry": "supplier",
    "partner_enquiry": "partner",
    "general": "internal",
}

EDITABLE_STATES = ("draft", "awaiting_info")
CANCELLABLE_STATES = ("draft", "submitted", "awaiting_info")
REVIEWABLE_STATES = ("submitted", "under_review", "awaiting_info")


class KorntePortalRequest(models.Model):
    _name = "kornte.portal.request"
    _description = "Kornte Unified Portal Request & Approval"
    _order = "create_date desc, id desc"
    _check_company_auto = True

    reference = fields.Char(
        string="Reference",
        required=True,
        copy=False,
        readonly=True,
        index=True,
        default="New",
    )
    name = fields.Char(string="Subject", required=True, index=True)
    request_type = fields.Selection(REQUEST_TYPES, string="Category", required=True, default="general", index=True)
    audience = fields.Selection(AUDIENCE_TYPES, string="Relationship Scope", required=True, default="customer", index=True)
    state = fields.Selection(REQUEST_STAGES, string="Status", required=True, default="draft", index=True)
    priority = fields.Selection(
        [("0", "Normal"), ("1", "High"), ("2", "Urgent")],
        string="Priority",
        default="0",
        required=True,
    )
    description = fields.Text(string="Details")
    payload_json = fields.Text(string="Structured Details (JSON)", default="{}")
    company_id = fields.Many2one(
        "res.company",
        string="Company",
        required=True,
        default=lambda self: self.env.company,
        index=True,
    )
    partner_id = fields.Many2one(
        "res.partner",
        string="Contact / Organisation",
        required=True,
        default=lambda self: self.env.user.partner_id,
        index=True,
    )
    commercial_partner_id = fields.Many2one(
        "res.partner",
        related="partner_id.commercial_partner_id",
        store=True,
        index=True,
        readonly=True,
    )
    requester_user_id = fields.Many2one(
        "res.users",
        string="Submitted By",
        required=True,
        default=lambda self: self.env.user,
        index=True,
    )
    assigned_user_id = fields.Many2one(
        "res.users",
        string="Assigned Reviewer",
        index=True,
    )
    decided_by_id = fields.Many2one("res.users", string="Reviewed By", readonly=True)
    decided_at = fields.Datetime(string="Reviewed On", readonly=True)
    decision_note = fields.Text(string="Review / Decision Note")
    submitted_at = fields.Datetime(string="Submitted On", readonly=True)
    due_date = fields.Date(string="Target Date")
    expiry_date = fields.Date(string="Document Expiry Date")
    reference_external = fields.Char(string="External Ref / Receipt / Invoice No.")
    amount = fields.Float(string="Amount", digits=(16, 2))
    currency_id = fields.Many2one(
        "res.currency",
        string="Currency",
        default=lambda self: self.env.company.currency_id,
    )
    linked_model = fields.Char(string="Related Model", index=True)
    linked_res_id = fields.Integer(string="Related Record ID", index=True)
    linked_display = fields.Char(string="Related Document")
    employee_ref_id = fields.Integer(string="Employee ID", index=True)
    department_name = fields.Char(string="Department")
    log_ids = fields.One2many("kornte.portal.request.log", "request_id", string="Audit History")
    attachment_count = fields.Integer(compute="_compute_attachment_count", string="Attachments")

    def _compute_attachment_count(self):
        Att = self.env["ir.attachment"].sudo()
        for rec in self:
            rec.attachment_count = Att.search_count([
                ("res_model", "=", self._name),
                ("res_id", "=", rec.id),
            ])

    def get_portal_attachments(self):
        self.ensure_one()
        return self.env["ir.attachment"].sudo().search([
            ("res_model", "=", self._name),
            ("res_id", "=", self.id),
        ], order="id desc")

    def get_payload_dict(self):
        self.ensure_one()
        try:
            data = json.loads(self.payload_json or "{}")
            return data if isinstance(data, dict) else {}
        except (TypeError, ValueError):
            return {}

    @api.model_create_multi
    def create(self, vals_list):
        year = fields.Date.context_today(self).year
        for vals in vals_list:
            rtype = vals.get("request_type") or "general"
            if not vals.get("audience"):
                vals["audience"] = TYPE_TO_AUDIENCE.get(rtype, "customer")
            if not vals.get("reference") or vals["reference"] == "New":
                last = self.sudo().search(
                    [("reference", "=like", f"KPR-{year}-%")],
                    order="id desc",
                    limit=1,
                )
                seq = 1
                if last and last.reference:
                    try:
                        seq = int(last.reference.rsplit("-", 1)[-1]) + 1
                    except ValueError:
                        seq = (last.id or 0) + 1
                vals["reference"] = f"KPR-{year}-{seq:04d}"
        records = super().create(vals_list)
        for rec in records:
            rec._add_log("created", _("Request %s created (%s).") % (rec.reference, rec._state_label(rec.state)), is_internal=False)
            if rec.state == "submitted" and not rec.submitted_at:
                rec.sudo().write({"submitted_at": fields.Datetime.now()})
        return records

    def _state_label(self, state_code=None):
        code = state_code or self.state
        return dict(REQUEST_STAGES).get(code, code or "")

    def _type_label(self):
        self.ensure_one()
        return dict(REQUEST_TYPES).get(self.request_type, self.request_type or "")

    def _add_log(self, action_key, note, is_internal=False, actor=None):
        self.ensure_one()
        user = actor or self.env.user
        self.env["kornte.portal.request.log"].sudo().create({
            "request_id": self.id,
            "company_id": self.company_id.id,
            "user_id": user.id,
            "author_name": user.partner_id.name or user.name,
            "action_key": action_key,
            "state_after": self.state,
            "note": (note or "").strip()[:4000],
            "is_internal": bool(is_internal),
        })

    def _can_user_review(self, user=None):
        self.ensure_one()
        u = user or self.env.user
        if not u or u._is_public() or u.share:
            return False
        if self.company_id.id not in u.company_ids.ids:
            return False
        # Never allow self-approval of own employee/general requests unless sole system admin
        is_sys = u.has_group("base.group_system")
        if self.requester_user_id.id == u.id and not is_sys:
            return False
        if is_sys:
            return True
        if self.assigned_user_id and self.assigned_user_id.id == u.id:
            return True
        # Manager reviewing direct report's employee request
        if self.audience == "employee" and self.employee_ref_id and "hr.employee" in self.env.registry.models:
            emp = self.env["hr.employee"].sudo().browse(self.employee_ref_id).exists()
            mgr_emp = self.env["hr.employee"].sudo().search([
                ("user_id", "=", u.id), ("active", "=", True), ("company_id", "=", self.company_id.id)
            ], limit=1)
            if emp and mgr_emp and (
                (emp.parent_id and emp.parent_id.id == mgr_emp.id)
                or (emp.department_id and emp.department_id.manager_id.id == mgr_emp.id)
            ):
                return True
        return False

    def _can_user_view(self, user=None):
        self.ensure_one()
        u = user or self.env.user
        if not u or u._is_public():
            return False
        if self.company_id.id not in u.company_ids.ids:
            return False
        if u.has_group("base.group_system"):
            return True
        if self.requester_user_id.id == u.id:
            return True
        if self.assigned_user_id and self.assigned_user_id.id == u.id:
            return True
        # Commercial partner access ONLY for non-employee external scopes
        if self.audience in ("customer", "supplier", "partner"):
            if self.commercial_partner_id.id == u.partner_id.commercial_partner_id.id:
                return True
        return self._can_user_review(u)

    def _check_transition(self, allowed_from, target, action_label):
        self.ensure_one()
        if self.state not in allowed_from:
            raise UserError(
                _("Cannot %s request %s while status is '%s'.")
                % (action_label, self.reference, self._state_label())
            )
        self.state = target

    def action_submit(self, note=""):
        for rec in self:
            rec._check_transition(("draft", "awaiting_info"), "submitted", _("submit"))
            rec.submitted_at = fields.Datetime.now()
            rec._add_log("submitted", note or _("Submitted for review."))

    def action_start_review(self, note=""):
        for rec in self:
            if not rec._can_user_review():
                raise AccessError(_("You are not authorised to review this request."))
            rec._check_transition(("submitted", "awaiting_info"), "under_review", _("start review on"))
            if not rec.assigned_user_id:
                rec.assigned_user_id = self.env.user
            rec._add_log("under_review", note or _("Marked as under review."))

    def action_request_info(self, note=""):
        for rec in self:
            if not rec._can_user_review():
                raise AccessError(_("You are not authorised to return this request."))
            if not (note or "").strip():
                raise ValidationError(_("Please explain what additional information or correction is required."))
            rec._check_transition(("submitted", "under_review"), "awaiting_info", _("return"))
            rec.decision_note = note.strip()
            rec._add_log("returned", note.strip())

    def action_approve(self, note=""):
        for rec in self:
            if not rec._can_user_review():
                raise AccessError(_("You are not authorised to approve this request."))
            rec._check_transition(("submitted", "under_review", "awaiting_info"), "approved", _("approve"))
            rec.write({
                "decided_by_id": self.env.user.id,
                "decided_at": fields.Datetime.now(),
                "decision_note": (note or "").strip(),
            })
            rec._add_log("approved", (note or "").strip() or _("Approved."))

    def action_reject(self, note=""):
        for rec in self:
            if not rec._can_user_review():
                raise AccessError(_("You are not authorised to reject this request."))
            if not (note or "").strip():
                raise ValidationError(_("Please provide a reason when rejecting a request."))
            rec._check_transition(("submitted", "under_review", "awaiting_info"), "rejected", _("reject"))
            rec.write({
                "decided_by_id": self.env.user.id,
                "decided_at": fields.Datetime.now(),
                "decision_note": note.strip(),
            })
            rec._add_log("rejected", note.strip())

    def action_in_progress(self, note=""):
        for rec in self:
            if not rec._can_user_review():
                raise AccessError(_("You are not authorised to progress this request."))
            rec._check_transition(("submitted", "under_review", "approved"), "in_progress", _("start work on"))
            rec._add_log("in_progress", (note or "").strip() or _("Work started."))

    def action_complete(self, note=""):
        for rec in self:
            if not rec._can_user_review():
                raise AccessError(_("You are not authorised to complete this request."))
            rec._check_transition(("approved", "in_progress", "under_review"), "completed", _("complete"))
            rec.write({
                "decided_by_id": rec.decided_by_id.id or self.env.user.id,
                "decided_at": fields.Datetime.now(),
                "decision_note": (note or rec.decision_note or "").strip(),
            })
            rec._add_log("completed", (note or "").strip() or _("Marked as completed."))

    def action_cancel(self, note=""):
        for rec in self:
            u = self.env.user
            if rec.requester_user_id.id != u.id and not u.has_group("base.group_system"):
                raise AccessError(_("Only the requester or an administrator can cancel this request."))
            rec._check_transition(CANCELLABLE_STATES, "cancelled", _("cancel"))
            rec._add_log("cancelled", (note or "").strip() or _("Cancelled by requester."))


class KorntePortalRequestLog(models.Model):
    _name = "kornte.portal.request.log"
    _description = "Kornte Portal Request Audit Log"
    _order = "create_date asc, id asc"
    _check_company_auto = True

    request_id = fields.Many2one("kornte.portal.request", required=True, ondelete="cascade", index=True)
    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company, index=True)
    user_id = fields.Many2one("res.users", required=True, default=lambda self: self.env.user)
    author_name = fields.Char(required=True)
    action_key = fields.Char(required=True, default="comment")
    state_after = fields.Selection(REQUEST_STAGES, string="Status After")
    note = fields.Text(required=True)
    is_internal = fields.Boolean(default=False, help="Internal review notes are never shown to external portal users.")


class KorntePortalErrorLog(models.Model):
    _name = "kornte.portal.error.log"
    _description = "Kornte Portal Error Monitoring Log"
    _order = "create_date desc, id desc"
    _check_company_auto = True

    company_id = fields.Many2one("res.company", required=True, default=lambda self: self.env.company, index=True)
    user_id = fields.Many2one("res.users", index=True)
    path = fields.Char(string="Route / URL", required=True, index=True)
    http_method = fields.Char(string="Method", default="GET")
    error_type = fields.Char(string="Exception Type", required=True)
    error_message = fields.Text(string="Error Summary")
    resolved = fields.Boolean(default=False, index=True)
    resolution_note = fields.Char(string="Resolution Note")

    @api.model
    def record_error(self, path, error_type, error_message, http_method="GET"):
        """Persist a real portal error telemetry record without suppressing exceptions."""
        try:
            with self.env.cr.savepoint():
                self.sudo().create({
                    "company_id": self.env.company.id,
                    "user_id": self.env.user.id if self.env.user and not self.env.user._is_public() else False,
                    "path": (path or "")[:255],
                    "http_method": (http_method or "GET")[:10],
                    "error_type": (error_type or "Error")[:120],
                    "error_message": (error_message or "")[:2000],
                })
        except Exception:
            _logger.debug("Could not persist portal error log entry", exc_info=True)
