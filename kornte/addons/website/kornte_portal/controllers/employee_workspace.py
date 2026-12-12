# -*- coding: utf-8 -*-
"""Employee Self-Service Workspace inside Kornte Portal (v6.0.0 §4.2).

Reuses native HR, Leave, Attendance, Expense, Payroll and Project backend models
with strict server-side record isolation: every route resolves the active
``hr.employee`` belonging to ``request.env.user`` in their allowed companies and
rejects non-employees or cross-employee access attempts with HTTP 403/404.
"""
import logging
from datetime import timedelta

from werkzeug.exceptions import Forbidden, NotFound

from kornte import _, fields, http
from kornte.exceptions import AccessError, UserError, ValidationError
from kornte.http import request

from kornte.addons.website.kornte_portal.controllers.workspace import PartnerWorkspace

_logger = logging.getLogger(__name__)

# Self-service editable personal fields ONLY (never salary, contract, job, dept)
_EDITABLE_PROFILE_FIELDS = (
    "private_phone",
    "private_email",
    "emergency_contact",
    "emergency_phone",
)


class EmployeeWorkspace(PartnerWorkspace):
    """Dedicated role-aware Employee Self-Service portal routes."""

    def _require_employee(self):
        """Return the signed-in user's active ``hr.employee`` or raise 403."""
        user = request.env.user
        if not user or user._is_public() or "hr.employee" not in request.env.registry.models:
            raise Forbidden()
        employee = request.env["hr.employee"].sudo().search([
            ("user_id", "=", user.id),
            ("active", "=", True),
            ("company_id", "in", user.company_ids.ids),
        ], limit=1)
        if not employee:
            raise Forbidden()
        return employee

    @staticmethod
    def _has_model(name):
        return name in request.env.registry.models

    @http.route(["/workspace/employee"], type="http", auth="user", website=False)
    def employee_home(self, **kw):
        employee = self._require_employee()
        user = request.env.user

        # Assigned tasks summary (reuses project.task)
        my_tasks = []
        open_task_count = 0
        if self._has_model("project.task"):
            Task = request.env["project.task"].sudo()
            domain = [
                ("user_ids", "in", [user.id]),
                ("active", "=", True),
                ("has_template_ancestor", "=", False),
            ]
            if "state" in Task._fields:
                open_domain = domain + [("state", "not in", ("1_done", "1_canceled"))]
            else:
                open_domain = domain
            open_task_count = Task.search_count(open_domain)
            my_tasks = Task.search(open_domain, order="date_deadline asc, priority desc, id desc", limit=8)

        # Leave summary
        pending_leaves = 0
        has_leave = self._has_model("hr.leave")
        if has_leave:
            pending_leaves = request.env["hr.leave"].sudo().search_count([
                ("employee_id", "=", employee.id),
                ("state", "in", ("confirm", "validate1")),
            ])

        # Attendance summary (last 7 days)
        recent_attendance = 0
        has_attendance = self._has_model("hr.attendance")
        if has_attendance:
            since = fields.Datetime.now() - timedelta(days=7)
            recent_attendance = request.env["hr.attendance"].sudo().search_count([
                ("employee_id", "=", employee.id),
                ("check_in", ">=", since),
            ])

        # Expense summary
        open_expenses = 0
        has_expense = self._has_model("hr.expense")
        if has_expense:
            open_expenses = request.env["hr.expense"].sudo().search_count([
                ("employee_id", "=", employee.id),
                ("state", "in", ("draft", "reported", "submitted", "approved")),
            ])

        has_payslip = self._has_model("hr.payslip")
        return self._workspace_render(
            "website.employee_workspace_home",
            "employee_home",
            _("Employee Self-Service"),
            employee=employee,
            my_tasks=my_tasks,
            open_task_count=open_task_count,
            pending_leaves=pending_leaves,
            recent_attendance=recent_attendance,
            open_expenses=open_expenses,
            has_leave=has_leave,
            has_attendance=has_attendance,
            has_expense=has_expense,
            has_payslip=has_payslip,
        )

    @http.route(["/workspace/employee/profile"], type="http", auth="user", website=False, methods=["GET", "POST"], csrf=True)
    def employee_profile(self, **post):
        employee = self._require_employee()
        saved = False
        error = None
        if request.httprequest.method == "POST":
            vals = {}
            for fname in _EDITABLE_PROFILE_FIELDS:
                if fname in employee._fields and fname in post:
                    vals[fname] = (post.get(fname) or "").strip()[:160]
            if vals:
                try:
                    employee.sudo().write(vals)
                    saved = True
                except (AccessError, UserError, ValidationError) as exc:
                    error = str(exc)
        return self._workspace_render(
            "website.employee_workspace_profile",
            "employee_profile",
            _("My HR Profile"),
            employee=employee,
            saved=saved,
            error=error,
        )

    @http.route(["/workspace/employee/leave"], type="http", auth="user", website=False, methods=["GET", "POST"], csrf=True)
    def employee_leave(self, **post):
        employee = self._require_employee()
        if not self._has_model("hr.leave"):
            raise NotFound()
        Leave = request.env["hr.leave"].sudo()
        LeaveType = request.env["hr.leave.type"].sudo()
        leave_types = LeaveType.search([
            "|", ("company_id", "=", False), ("company_id", "=", employee.company_id.id),
        ], order="sequence, name")
        saved = False
        error = None
        if request.httprequest.method == "POST":
            try:
                lt_id = int(post.get("holiday_status_id") or 0)
                date_from = (post.get("request_date_from") or "").strip()
                date_to = (post.get("request_date_to") or date_from).strip()
                note = (post.get("name") or "").strip()[:300]
                if not lt_id or lt_id not in leave_types.ids:
                    raise ValidationError(_("Please choose a valid leave type."))
                if not date_from or not date_to:
                    raise ValidationError(_("Please provide both start and end dates."))
                if date_to < date_from:
                    raise ValidationError(_("End date cannot be earlier than start date."))
                vals = {
                    "employee_id": employee.id,
                    "holiday_status_id": lt_id,
                    "request_date_from": date_from,
                    "request_date_to": date_to,
                    "name": note or _("Self-service leave request"),
                }
                Leave.with_context(leave_skip_state_check=False).create(vals)
                saved = True
            except (ValueError, AccessError, UserError, ValidationError) as exc:
                error = str(exc)

        allocations = []
        if self._has_model("hr.leave.allocation"):
            allocations = request.env["hr.leave.allocation"].sudo().search([
                ("employee_id", "=", employee.id),
                ("state", "=", "validate"),
            ], order="id desc", limit=20)
        leaves = Leave.search([("employee_id", "=", employee.id)], order="date_from desc, id desc", limit=30)
        return self._workspace_render(
            "website.employee_workspace_leave",
            "employee_leave",
            _("Leave & Time Off"),
            employee=employee,
            leave_types=leave_types,
            allocations=allocations,
            leaves=leaves,
            saved=saved,
            error=error,
        )

    @http.route(["/workspace/employee/attendance"], type="http", auth="user", website=False, methods=["GET", "POST"], csrf=True)
    def employee_attendance(self, **post):
        employee = self._require_employee()
        if not self._has_model("hr.attendance"):
            raise NotFound()
        saved = False
        error = None
        if request.httprequest.method == "POST":
            # Never alter signed attendance rows directly — log a formal correction request
            corr_date = (post.get("correction_date") or "").strip()[:40]
            corr_type = (post.get("correction_type") or "missed_punch").strip()[:40]
            reason = (post.get("reason") or "").strip()[:800]
            if not corr_date or not reason:
                error = _("Please provide the date and explanation for your attendance correction request.")
            else:
                try:
                    employee.sudo().message_post(
                        body=_(
                            "[Employee Self-Service Attendance Correction Request]\n"
                            "Date: %(d)s | Type: %(t)s\nReason: %(r)s",
                            d=corr_date, t=corr_type, r=reason,
                        ),
                        message_type="comment",
                        subtype_xmlid="mail.mt_comment",
                        author_id=request.env.user.partner_id.id,
                    )
                    if "kornte.portal.request" in request.env.registry.models:
                        request.env["kornte.portal.request"].sudo().create({
                            "name": _("Attendance correction (%s · %s)") % (corr_date, corr_type),
                            "request_type": "attendance_correction",
                            "audience": "employee",
                            "state": "submitted",
                            "description": _("Date: %s\nType: %s\nReason: %s") % (corr_date, corr_type, reason),
                            "company_id": employee.company_id.id,
                            "partner_id": request.env.user.partner_id.id,
                            "requester_user_id": request.env.user.id,
                            "assigned_user_id": employee.parent_id.user_id.id if employee.parent_id and employee.parent_id.user_id else False,
                            "employee_ref_id": employee.id,
                            "department_name": employee.department_id.name if employee.department_id else "",
                            "due_date": corr_date if len(corr_date) == 10 else False,
                        })
                    saved = True
                except Exception as exc:
                    _logger.warning("Attendance correction post failed: %s", exc)
                    error = _("Could not submit correction request. Please contact HR.")

        attendances = request.env["hr.attendance"].sudo().search([
            ("employee_id", "=", employee.id),
        ], order="check_in desc, id desc", limit=30)
        calendar = employee.resource_calendar_id
        schedule_lines = calendar.attendance_ids[:14] if calendar else []
        return self._workspace_render(
            "website.employee_workspace_attendance",
            "employee_attendance",
            _("Attendance & Shifts"),
            employee=employee,
            attendances=attendances,
            calendar=calendar,
            schedule_lines=schedule_lines,
            saved=saved,
            error=error,
        )

    @http.route(["/workspace/employee/expenses"], type="http", auth="user", website=False, methods=["GET", "POST"], csrf=True)
    def employee_expenses(self, **post):
        employee = self._require_employee()
        if not self._has_model("hr.expense"):
            raise NotFound()
        Expense = request.env["hr.expense"].sudo()
        products = request.env["product.product"].sudo().search([
            ("can_be_expensed", "=", True),
        ], order="name", limit=50)
        saved = False
        error = None
        if request.httprequest.method == "POST":
            try:
                name = (post.get("name") or "").strip()[:200]
                amount = float(post.get("total_amount") or 0)
                exp_date = (post.get("date") or str(fields.Date.context_today(employee))).strip()
                prod_id = int(post.get("product_id") or 0)
                if not name or amount <= 0:
                    raise ValidationError(_("Please enter a description and positive amount."))
                if products and prod_id not in products.ids:
                    prod_id = products[0].id
                vals = {
                    "name": name,
                    "employee_id": employee.id,
                    "company_id": employee.company_id.id,
                    "date": exp_date,
                }
                if prod_id:
                    vals["product_id"] = prod_id
                if "total_amount_currency" in Expense._fields:
                    vals["total_amount_currency"] = amount
                elif "total_amount" in Expense._fields:
                    vals["total_amount"] = amount
                if "unit_amount" in Expense._fields and "total_amount_currency" not in vals:
                    vals["unit_amount"] = amount
                Expense.create(vals)
                saved = True
            except (ValueError, AccessError, UserError, ValidationError) as exc:
                error = str(exc)

        expenses = Expense.search([("employee_id", "=", employee.id)], order="date desc, id desc", limit=30)
        return self._workspace_render(
            "website.employee_workspace_expenses",
            "employee_expenses",
            _("Expenses"),
            employee=employee,
            products=products,
            expenses=expenses,
            saved=saved,
            error=error,
        )

    @http.route(["/workspace/employee/payslips"], type="http", auth="user", website=False)
    def employee_payslips(self, **kw):
        employee = self._require_employee()
        if not self._has_model("hr.payslip"):
            raise NotFound()
        payslips = request.env["hr.payslip"].sudo().search([
            ("employee_id", "=", employee.id),
            ("state", "in", ("done", "paid")),
        ], order="date_to desc, id desc", limit=24)
        return self._workspace_render(
            "website.employee_workspace_payslips",
            "employee_payslips",
            _("Payslips"),
            employee=employee,
            payslips=payslips,
        )

    @http.route(["/workspace/employee/announcements"], type="http", auth="user", website=False)
    def employee_announcements(self, **kw):
        employee = self._require_employee()
        # Surface recent non-internal company messages posted on the company record
        notices = request.env["mail.message"].sudo().search([
            ("model", "=", "res.company"),
            ("res_id", "=", employee.company_id.id),
            ("message_type", "=", "comment"),
            ("is_internal", "=", False),
        ], order="date desc, id desc", limit=15)
        docs = request.env["ir.attachment"].sudo().search([
            ("res_model", "=", "res.company"),
            ("res_id", "=", employee.company_id.id),
            ("public", "=", True),
        ], order="create_date desc, id desc", limit=20)
        return self._workspace_render(
            "website.employee_workspace_announcements",
            "employee_announcements",
            _("Announcements & Documents"),
            employee=employee,
            notices=notices,
            docs=docs,
        )
