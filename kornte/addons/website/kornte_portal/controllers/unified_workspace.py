# -*- coding: utf-8 -*-
"""Unified Multi-Role Portal Workspace Controller (Kornte v6.5.0).

Implements real, complete, server-side-authorised workflows across:
  - Unified Requests & Approvals (`/workspace/requests*`)
  - Manager & Supervisor Team Hub (`/workspace/team*`)
  - Customer Self-Service Hub (`/workspace/customer*`)
  - Supplier & Vendor Self-Service Hub (`/workspace/supplier*`)
  - Partner / Other External Hub (`/workspace/partner`)
  - Notifications & Activity Center (`/workspace/notifications*`)
  - Portal Administration Console (`/workspace/admin*`, sysadmin only)
  - Employee Self-Service extensions (attendance punch, leave cancel, appraisals)

Operates 100% independently of ``kornte_ai`` and uses ZERO manual role-switching.
"""
import base64
import logging
import os
from datetime import timedelta
from urllib.parse import quote_plus

from werkzeug.exceptions import Forbidden, NotFound

from kornte import _, fields, http
from kornte.exceptions import AccessError, UserError, ValidationError
from kornte.http import content_disposition, request

from kornte.addons.website.kornte_portal.controllers.workspace import PartnerWorkspace
from kornte.addons.website.kornte_portal.models.portal_request import (
    CANCELLABLE_STATES,
    EDITABLE_STATES,
    REQUEST_STAGES,
    REQUEST_TYPES,
    REVIEWABLE_STATES,
    TYPE_TO_AUDIENCE,
)

_logger = logging.getLogger(__name__)

_ALLOWED_UPLOAD_EXTS = {
    ".pdf", ".png", ".jpg", ".jpeg", ".webp", ".gif",
    ".doc", ".docx", ".xls", ".xlsx", ".csv", ".txt", ".odt", ".ods", ".rtf",
}
_MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB


class UnifiedPortalWorkspace(PartnerWorkspace):
    """Multi-role authenticated workspace controllers."""

    @staticmethod
    def _has_model(name):
        return name in request.env.registry.models

    def _identity(self):
        return request.env["portal.workspace.registry"].get_identity_context(request.env.user.partner_id)

    def _save_upload(self, file_storage, res_model, res_id, max_bytes=_MAX_UPLOAD_BYTES):
        """Validate & store an uploaded file as an ``ir.attachment`` (returns record or raises ValidationError)."""
        if not file_storage or not getattr(file_storage, "filename", ""):
            return False
        raw_name = os.path.basename(file_storage.filename).strip()[:180]
        ext = os.path.splitext(raw_name)[1].lower()
        if ext not in _ALLOWED_UPLOAD_EXTS:
            raise ValidationError(
                _("Unsupported file type '%s'. Allowed: PDF, images, CSV, TXT, Word and Excel files.") % (ext or "none")
            )
        data = file_storage.read(max_bytes + 1)
        if not data:
            raise ValidationError(_("Uploaded file is empty."))
        if len(data) > max_bytes:
            raise ValidationError(_("File exceeds the 10 MB size limit."))
        return request.env["ir.attachment"].sudo().create({
            "name": raw_name,
            "datas": base64.b64encode(data),
            "res_model": res_model,
            "res_id": res_id,
            "mimetype": getattr(file_storage, "mimetype", None) or "application/octet-stream",
            "company_id": request.env.company.id,
        })

    def _allowed_request_types_for_user(self, ctx):
        """Return ONLY request categories appropriate for this user's real relationships."""
        allowed = []
        type_map = dict(REQUEST_TYPES)

        def pick(*keys):
            for k in keys:
                if k in type_map and all(x[0] != k for x in allowed):
                    allowed.append((k, type_map[k]))

        if ctx["is_employee"]:
            pick("profile_update", "employment_letter", "attendance_correction", "hr_enquiry")
        if ctx["is_customer"]:
            pick("quotation_request", "payment_evidence", "customer_support", "service_request")
        if ctx["is_supplier"]:
            pick("supplier_compliance", "supplier_invoice", "supplier_delivery", "supplier_enquiry")
        if ctx["is_partner_external"]:
            pick("partner_enquiry")
        if ctx["is_internal"]:
            pick("general")
        if not allowed:
            pick("customer_support", "service_request", "partner_enquiry", "general")
        return allowed

    # ==================================================================
    # 1. UNIFIED REQUESTS & APPROVALS
    # ==================================================================
    @http.route(["/workspace/requests"], type="http", auth="user", website=False, methods=["GET"])
    def workspace_requests_list(self, scope="mine", state="", rtype="", q="", **kw):
        user = request.env.user
        ctx = self._identity()
        cids = user.company_ids.ids or [request.env.company.id]
        Req = request.env["kornte.portal.request"].sudo()
        reg = request.env["portal.workspace.registry"]

        can_review_any = bool(ctx["is_manager"] or ctx["is_admin"] or ctx["is_internal"])
        if scope == "review" and not can_review_any:
            scope = "mine"

        if scope == "review":
            if ctx["is_admin"]:
                domain = [("company_id", "in", cids)]
            else:
                reports = reg._get_direct_reports()
                emp_ids = reports.ids if reports else []
                domain = [("company_id", "in", cids), ("requester_user_id", "!=", user.id)]
                if emp_ids:
                    domain += ["|", ("assigned_user_id", "=", user.id), ("employee_ref_id", "in", emp_ids)]
                else:
                    domain += [("assigned_user_id", "=", user.id)]
        elif scope == "org" and (ctx["is_customer"] or ctx["is_supplier"] or ctx["is_partner_external"]):
            domain = [
                ("company_id", "in", cids),
                ("commercial_partner_id", "=", user.partner_id.commercial_partner_id.id),
                ("audience", "in", ("customer", "supplier", "partner")),
            ]
        else:
            scope = "mine"
            domain = [("company_id", "in", cids), ("requester_user_id", "=", user.id)]

        if state and state in dict(REQUEST_STAGES):
            domain.append(("state", "=", state))
        if rtype and rtype in dict(REQUEST_TYPES):
            domain.append(("request_type", "=", rtype))
        q_clean = (q or "").strip()[:100]
        if q_clean:
            domain += ["|", "|", ("name", "ilike", q_clean), ("reference", "ilike", q_clean), ("reference_external", "ilike", q_clean)]

        records = Req.search(domain, order="create_date desc, id desc", limit=100)

        counts = {
            "mine": Req.search_count([("company_id", "in", cids), ("requester_user_id", "=", user.id)]),
            "pending_review": ctx["pending_approvals"],
            "drafts": Req.search_count([("company_id", "in", cids), ("requester_user_id", "=", user.id), ("state", "=", "draft")]),
            "awaiting": Req.search_count([("company_id", "in", cids), ("requester_user_id", "=", user.id), ("state", "=", "awaiting_info")]),
        }
        return self._workspace_render(
            "website.workspace_requests_list",
            "workspace_requests",
            _("Requests & Approvals"),
            identity=ctx,
            records=records,
            scope=scope,
            filter_state=state,
            filter_type=rtype,
            search_q=q_clean,
            can_review_any=can_review_any,
            stages=REQUEST_STAGES,
            stage_map=dict(REQUEST_STAGES),
            type_map=dict(REQUEST_TYPES),
            allowed_types=self._allowed_request_types_for_user(ctx),
            counts=counts,
            notice=kw.get("notice"),
            error=kw.get("error"),
        )

    @http.route(["/workspace/requests/new"], type="http", auth="user", website=False, methods=["GET", "POST"], csrf=True)
    def workspace_request_new(self, **post):
        user = request.env.user
        ctx = self._identity()
        allowed_types = self._allowed_request_types_for_user(ctx)
        allowed_keys = {k for k, _ in allowed_types}
        pre_type = (post.get("type") or post.get("request_type") or (allowed_types[0][0] if allowed_types else "general")).strip()
        if pre_type not in allowed_keys:
            pre_type = allowed_types[0][0] if allowed_types else "general"

        # Optional related invoice / PO selectors strictly scoped to the user
        cids = user.company_ids.ids or [request.env.company.id]
        comm = user.partner_id.commercial_partner_id
        my_invoices = []
        my_pos = []
        if ctx["is_customer"] and self._has_model("account.move"):
            my_invoices = request.env["account.move"].sudo().search([
                ("commercial_partner_id", "=", comm.id),
                ("move_type", "=", "out_invoice"),
                ("state", "=", "posted"),
                ("company_id", "in", cids),
            ], order="invoice_date desc, id desc", limit=25)
        if ctx["is_supplier"] and self._has_model("purchase.order"):
            my_pos = request.env["purchase.order"].sudo().search([
                ("partner_id", "child_of", comm.id),
                ("company_id", "in", cids),
            ], order="date_order desc, id desc", limit=25)

        error = False
        if request.httprequest.method == "POST":
            try:
                rtype = (post.get("request_type") or "").strip()
                if rtype not in allowed_keys:
                    raise ValidationError(_("Please choose a valid request category for your account."))
                subject = (post.get("name") or "").strip()[:200]
                desc = (post.get("description") or "").strip()[:5000]
                if not subject:
                    raise ValidationError(_("Subject is required."))
                if not desc:
                    raise ValidationError(_("Please provide details describing your request."))
                priority = post.get("priority") if post.get("priority") in ("0", "1", "2") else "0"
                action_mode = "draft" if post.get("save_mode") == "draft" else "submitted"
                amount_val = 0.0
                if (post.get("amount") or "").strip():
                    try:
                        amount_val = float(post.get("amount"))
                        if amount_val < 0:
                            raise ValidationError(_("Amount cannot be negative."))
                    except ValueError:
                        raise ValidationError(_("Amount must be a valid number."))

                assigned_uid = False
                emp_ref_id = ctx["employee_id"] or 0
                dept_name = ctx["employee_dept"] or ""
                if TYPE_TO_AUDIENCE.get(rtype) == "employee" and emp_ref_id and self._has_model("hr.employee"):
                    emp = request.env["hr.employee"].sudo().browse(emp_ref_id).exists()
                    if emp and emp.parent_id and emp.parent_id.user_id:
                        assigned_uid = emp.parent_id.user_id.id

                linked_model = False
                linked_res_id = 0
                linked_display = (post.get("linked_display") or "").strip()[:120]
                inv_id_raw = (post.get("invoice_id") or "").strip()
                po_id_raw = (post.get("po_id") or "").strip()
                if inv_id_raw.isdigit() and ctx["is_customer"] and self._has_model("account.move"):
                    inv = request.env["account.move"].sudo().search([
                        ("id", "=", int(inv_id_raw)),
                        ("commercial_partner_id", "=", comm.id),
                        ("move_type", "=", "out_invoice"),
                        ("company_id", "in", cids),
                    ], limit=1)
                    if inv:
                        linked_model, linked_res_id, linked_display = "account.move", inv.id, inv.name
                elif po_id_raw.isdigit() and ctx["is_supplier"] and self._has_model("purchase.order"):
                    po = request.env["purchase.order"].sudo().search([
                        ("id", "=", int(po_id_raw)),
                        ("partner_id", "child_of", comm.id),
                        ("company_id", "in", cids),
                    ], limit=1)
                    if po:
                        linked_model, linked_res_id, linked_display = "purchase.order", po.id, po.name

                req_rec = request.env["kornte.portal.request"].sudo().create({
                    "name": subject,
                    "request_type": rtype,
                    "audience": TYPE_TO_AUDIENCE.get(rtype, "customer"),
                    "state": action_mode,
                    "priority": priority,
                    "description": desc,
                    "company_id": request.env.company.id,
                    "partner_id": user.partner_id.id,
                    "requester_user_id": user.id,
                    "assigned_user_id": assigned_uid,
                    "employee_ref_id": emp_ref_id,
                    "department_name": dept_name,
                    "due_date": (post.get("due_date") or "").strip() or False,
                    "expiry_date": (post.get("expiry_date") or "").strip() or False,
                    "reference_external": (post.get("reference_external") or "").strip()[:100],
                    "amount": amount_val,
                    "linked_model": linked_model,
                    "linked_res_id": linked_res_id,
                    "linked_display": linked_display,
                })

                upload = request.httprequest.files.get("attachment")
                if upload and upload.filename:
                    att = self._save_upload(upload, "kornte.portal.request", req_rec.id)
                    if att:
                        req_rec._add_log("attachment", _("Attached document: %s") % att.name)

                msg = _("Saved draft %s.") % req_rec.reference if action_mode == "draft" else _("Request %s submitted.") % req_rec.reference
                return request.redirect(f"/workspace/requests/{req_rec.id}?notice={quote_plus(msg)}")
            except (ValidationError, UserError, AccessError) as exc:
                error = str(exc)

        return self._workspace_render(
            "website.workspace_request_new",
            "workspace_request_new",
            _("New Request"),
            identity=ctx,
            allowed_types=allowed_types,
            selected_type=pre_type,
            my_invoices=my_invoices,
            my_pos=my_pos,
            form_data=post,
            error=error,
        )

    @http.route(["/workspace/requests/<int:req_id>"], type="http", auth="user", website=False, methods=["GET"])
    def workspace_request_detail(self, req_id, **kw):
        rec = request.env["kornte.portal.request"].sudo().browse(req_id).exists()
        if not rec:
            raise NotFound()
        if not rec._can_user_view(request.env.user):
            raise Forbidden()
        ctx = self._identity()
        is_owner = rec.requester_user_id.id == request.env.user.id
        can_review = rec._can_user_review(request.env.user)
        can_edit = (is_owner or ctx["is_admin"]) and rec.state in EDITABLE_STATES
        can_cancel = (is_owner or ctx["is_admin"]) and rec.state in CANCELLABLE_STATES
        logs = rec.log_ids
        if request.env.user.share:
            logs = logs.filtered(lambda l: not l.is_internal)
        return self._workspace_render(
            "website.workspace_request_detail",
            "workspace_requests",
            f"{rec.reference} · {rec.name}",
            identity=ctx,
            rec=rec,
            logs=logs,
            attachments=rec.get_portal_attachments(),
            stage_map=dict(REQUEST_STAGES),
            type_map=dict(REQUEST_TYPES),
            is_owner=is_owner,
            can_review=can_review,
            can_edit=can_edit,
            can_cancel=can_cancel,
            is_reviewable=rec.state in REVIEWABLE_STATES,
            notice=kw.get("notice"),
            error=kw.get("error"),
        )

    @http.route(["/workspace/requests/<int:req_id>/action"], type="http", auth="user", website=False, methods=["POST"], csrf=True)
    def workspace_request_action(self, req_id, **post):
        rec = request.env["kornte.portal.request"].sudo().browse(req_id).exists()
        if not rec:
            raise NotFound()
        user = request.env.user
        if not rec._can_user_view(user):
            raise Forbidden()
        act = (post.get("action") or "").strip()
        note = (post.get("note") or "").strip()[:3000]
        is_owner = rec.requester_user_id.id == user.id
        is_sys = user.has_group("base.group_system")
        rec_as_user = rec.with_user(user)
        try:
            if act == "edit":
                if not (is_owner or is_sys) or rec.state not in EDITABLE_STATES:
                    raise Forbidden()
                subject = (post.get("name") or rec.name).strip()[:200]
                desc = (post.get("description") or rec.description or "").strip()[:5000]
                if not subject or not desc:
                    raise ValidationError(_("Subject and details cannot be empty."))
                vals = {"name": subject, "description": desc}
                if "reference_external" in post:
                    vals["reference_external"] = (post.get("reference_external") or "").strip()[:100]
                rec.write(vals)
                rec._add_log("edited", _("Updated request details."), actor=user)
                msg = _("Request updated.")
            elif act == "submit":
                if not (is_owner or is_sys):
                    raise Forbidden()
                rec.sudo().with_context(uid=user.id).action_submit(note=note)
                msg = _("Request submitted for review.")
            elif act == "cancel":
                if not (is_owner or is_sys):
                    raise Forbidden()
                rec.action_cancel(note=note)
                msg = _("Request cancelled.")
            elif act == "review":
                if not rec._can_user_review(user):
                    raise Forbidden()
                rec.action_start_review(note=note)
                msg = _("Marked as Under Review.")
            elif act == "return":
                if not rec._can_user_review(user):
                    raise Forbidden()
                rec.action_request_info(note=note)
                msg = _("Returned to requester for additional information.")
            elif act == "approve":
                if not rec._can_user_review(user):
                    raise Forbidden()
                rec.action_approve(note=note)
                msg = _("Request approved.")
            elif act == "reject":
                if not rec._can_user_review(user):
                    raise Forbidden()
                rec.action_reject(note=note)
                msg = _("Request rejected.")
            elif act == "progress":
                if not rec._can_user_review(user):
                    raise Forbidden()
                rec.action_in_progress(note=note)
                msg = _("Marked as In Progress.")
            elif act == "complete":
                if not rec._can_user_review(user):
                    raise Forbidden()
                rec.action_complete(note=note)
                msg = _("Request completed.")
            elif act == "comment":
                if not note:
                    raise ValidationError(_("Comment cannot be empty."))
                internal_flag = bool(post.get("is_internal")) and (not user.share) and rec._can_user_review(user)
                rec._add_log("comment", note, is_internal=internal_flag, actor=user)
                msg = _("Internal note recorded.") if internal_flag else _("Comment posted.")
            elif act == "upload":
                upload = request.httprequest.files.get("attachment")
                att = self._save_upload(upload, "kornte.portal.request", rec.id)
                if not att:
                    raise ValidationError(_("Please choose a file to upload."))
                rec._add_log("attachment", _("Uploaded file: %s") % att.name, actor=user)
                msg = _("Attachment '%s' uploaded.") % att.name
            else:
                raise ValidationError(_("Unsupported action."))
            return request.redirect(f"/workspace/requests/{rec.id}?notice={quote_plus(msg)}")
        except Forbidden:
            raise
        except (ValidationError, UserError, AccessError) as exc:
            return request.redirect(f"/workspace/requests/{rec.id}?error={quote_plus(str(exc))}")

    @http.route(["/workspace/requests/<int:req_id>/attachment/<int:att_id>"], type="http", auth="user", website=False)
    def workspace_request_attachment_download(self, req_id, att_id, **kw):
        rec = request.env["kornte.portal.request"].sudo().browse(req_id).exists()
        if not rec:
            raise NotFound()
        if not rec._can_user_view(request.env.user):
            raise Forbidden()
        att = request.env["ir.attachment"].sudo().search([
            ("id", "=", att_id),
            ("res_model", "=", "kornte.portal.request"),
            ("res_id", "=", rec.id),
        ], limit=1)
        if not att or not att.datas:
            raise NotFound()
        raw = base64.b64decode(att.datas)
        return request.make_response(
            raw,
            headers=[
                ("Content-Type", "application/octet-stream"),
                ("Content-Disposition", content_disposition(att.name or "attachment")),
                ("X-Content-Type-Options", "nosniff"),
            ],
        )

    # ==================================================================
    # 2. MANAGER & SUPERVISOR TEAM WORKSPACE
    # ==================================================================
    def _require_manager(self):
        user = request.env.user
        if not user or user._is_public() or user.share:
            raise Forbidden()
        reg = request.env["portal.workspace.registry"]
        emp = reg._get_user_employee()
        reports = reg._get_direct_reports(emp) if emp else request.env["hr.employee"].sudo().browse()
        if not reports and not user.has_group("base.group_system"):
            raise Forbidden()
        return emp, reports

    @http.route(["/workspace/team"], type="http", auth="user", website=False, methods=["GET"])
    def workspace_team(self, **kw):
        emp, reports = self._require_manager()
        cids = request.env.user.company_ids.ids or [request.env.company.id]
        report_ids = reports.ids
        pending_leaves = []
        recent_leaves = []
        if report_ids and self._has_model("hr.leave"):
            Leave = request.env["hr.leave"].sudo()
            pending_leaves = Leave.search([
                ("employee_id", "in", report_ids),
                ("state", "in", ("confirm", "validate1")),
                ("company_id", "in", cids),
            ], order="request_date_from asc, id desc", limit=40)
            recent_leaves = Leave.search([
                ("employee_id", "in", report_ids),
                ("state", "in", ("validate", "refuse")),
                ("company_id", "in", cids),
            ], order="write_date desc, id desc", limit=15)

        today_att = []
        checked_in_count = 0
        if report_ids and self._has_model("hr.attendance"):
            since = fields.Datetime.now() - timedelta(days=7)
            today_att = request.env["hr.attendance"].sudo().search([
                ("employee_id", "in", report_ids),
                ("check_in", ">=", since),
            ], order="check_in desc", limit=40)
            checked_in_count = request.env["hr.attendance"].sudo().search_count([
                ("employee_id", "in", report_ids),
                ("check_out", "=", False),
            ])

        team_tasks = []
        projects = []
        report_uids = [r.user_id.id for r in reports if r.user_id]
        if self._has_model("project.task"):
            Task = request.env["project.task"].sudo()
            if report_uids:
                dom = [("user_ids", "in", report_uids), ("active", "=", True)]
                if "has_template_ancestor" in Task._fields:
                    dom.append(("has_template_ancestor", "=", False))
                team_tasks = Task.search(dom, order="date_deadline asc, id desc", limit=25)
            projects = request.env["project.project"].sudo().search([
                ("active", "=", True),
                "|", ("company_id", "=", False), ("company_id", "in", cids),
            ], order="name asc", limit=40)

        team_requests = request.env["kornte.portal.request"].sudo().search([
            ("company_id", "in", cids),
            ("requester_user_id", "!=", request.env.user.id),
            ("state", "in", ("submitted", "under_review", "awaiting_info")),
            "|",
            ("employee_ref_id", "in", report_ids or [0]),
            ("assigned_user_id", "=", request.env.user.id),
        ], order="create_date desc", limit=25)

        appraisals = []
        if report_ids and self._has_model("hr.appraisal"):
            appraisals = request.env["hr.appraisal"].sudo().search([
                ("employee_id", "in", report_ids),
            ], order="id desc", limit=15)

        return self._workspace_render(
            "website.workspace_team",
            "team_overview",
            _("Team & Management"),
            manager_emp=emp,
            reports=reports,
            pending_leaves=pending_leaves,
            recent_leaves=recent_leaves,
            today_att=today_att,
            checked_in_count=checked_in_count,
            team_tasks=team_tasks,
            projects=projects,
            team_requests=team_requests,
            appraisals=appraisals,
            stage_map=dict(REQUEST_STAGES),
            type_map=dict(REQUEST_TYPES),
            notice=kw.get("notice"),
            error=kw.get("error"),
        )

    @http.route(["/workspace/team/leave/<int:leave_id>/decide"], type="http", auth="user", website=False, methods=["POST"], csrf=True)
    def workspace_team_leave_decide(self, leave_id, **post):
        emp, reports = self._require_manager()
        if not self._has_model("hr.leave"):
            raise NotFound()
        leave = request.env["hr.leave"].sudo().browse(leave_id).exists()
        if not leave:
            raise NotFound()
        # Strict reporting-line check & zero self-approval
        if leave.employee_id.id not in reports.ids:
            raise Forbidden()
        if emp and leave.employee_id.id == emp.id:
            raise Forbidden()
        decision = (post.get("decision") or "").strip()
        comment = (post.get("comment") or "").strip()[:1000]
        try:
            leave_su = leave.sudo().with_user(1)
            if decision == "approve":
                if leave_su.state == "confirm" and hasattr(leave_su, "action_approve"):
                    leave_su.action_approve()
                elif leave_su.state == "validate1" and hasattr(leave_su, "action_validate"):
                    leave_su.action_validate()
                elif hasattr(leave_su, "action_validate"):
                    leave_su.action_validate()
                if comment and hasattr(leave_su, "message_post"):
                    leave_su.message_post(body=_("[Manager Decision: Approved] %s") % comment, author_id=request.env.user.partner_id.id)
                msg = _("Leave request approved for %s.") % leave.employee_id.name
            elif decision == "refuse":
                if not comment:
                    raise ValidationError(_("Please include a brief reason when refusing leave."))
                if hasattr(leave_su, "action_refuse"):
                    leave_su.action_refuse()
                if hasattr(leave_su, "message_post"):
                    leave_su.message_post(body=_("[Manager Decision: Refused] %s") % comment, author_id=request.env.user.partner_id.id)
                msg = _("Leave request refused for %s.") % leave.employee_id.name
            else:
                raise ValidationError(_("Invalid decision."))
            return request.redirect(f"/workspace/team?notice={quote_plus(msg)}")
        except (ValidationError, UserError, AccessError) as exc:
            return request.redirect(f"/workspace/team?error={quote_plus(str(exc))}")

    @http.route(["/workspace/team/tasks/assign"], type="http", auth="user", website=False, methods=["POST"], csrf=True)
    def workspace_team_task_assign(self, **post):
        _emp, reports = self._require_manager()
        if not self._has_model("project.task"):
            raise NotFound()
        try:
            title = (post.get("name") or "").strip()[:200]
            assignee_emp_id = int(post.get("employee_id") or 0)
            project_id = int(post.get("project_id") or 0)
            deadline = (post.get("date_deadline") or "").strip() or False
            desc = (post.get("description") or "").strip()[:3000]
            if not title:
                raise ValidationError(_("Task title is required."))
            target_emp = reports.filtered(lambda r: r.id == assignee_emp_id)[:1]
            if not target_emp or not target_emp.user_id:
                raise ValidationError(_("Please pick a direct report with an active user account."))
            vals = {
                "name": title,
                "user_ids": [(6, 0, [target_emp.user_id.id])],
                "description": desc,
                "date_deadline": deadline,
                "company_id": target_emp.company_id.id,
            }
            if project_id:
                proj = request.env["project.project"].sudo().browse(project_id).exists()
                if proj and (not proj.company_id or proj.company_id.id in request.env.user.company_ids.ids):
                    vals["project_id"] = proj.id
            request.env["project.task"].sudo().create(vals)
            return request.redirect(f"/workspace/team?notice={quote_plus(_('Task assigned to %s.') % target_emp.name)}")
        except (ValueError, ValidationError, UserError, AccessError) as exc:
            return request.redirect(f"/workspace/team?error={quote_plus(str(exc))}")

    # ==================================================================
    # 3. EMPLOYEE SELF-SERVICE EXTENSIONS (punch, leave cancel, appraisals)
    # ==================================================================
    @http.route(["/workspace/employee/attendance/punch"], type="http", auth="user", website=False, methods=["POST"], csrf=True)
    def workspace_employee_attendance_punch(self, **post):
        reg = request.env["portal.workspace.registry"]
        emp = reg._get_user_employee()
        if not emp or not self._has_model("hr.attendance"):
            raise Forbidden()
        Att = request.env["hr.attendance"].sudo()
        open_att = Att.search([("employee_id", "=", emp.id), ("check_out", "=", False)], order="check_in desc", limit=1)
        now = fields.Datetime.now()
        try:
            if open_att:
                open_att.with_context(
                    ultra_attendance_override_reason=_("Employee portal self-service check-out")
                ).write({"check_out": now})
                msg = _("Checked out at %s.") % now.strftime("%H:%M")
            else:
                Att.with_context(
                    ultra_attendance_override_reason=_("Employee portal self-service check-in")
                ).create({"employee_id": emp.id, "check_in": now})
                msg = _("Checked in at %s.") % now.strftime("%H:%M")
            return request.redirect(f"/workspace/employee/attendance?notice={quote_plus(msg)}")
        except (ValidationError, UserError, AccessError) as exc:
            return request.redirect(f"/workspace/employee/attendance?error={quote_plus(str(exc))}")

    @http.route(["/workspace/employee/leave/<int:leave_id>/cancel"], type="http", auth="user", website=False, methods=["POST"], csrf=True)
    def workspace_employee_leave_cancel(self, leave_id, **post):
        reg = request.env["portal.workspace.registry"]
        emp = reg._get_user_employee()
        if not emp or not self._has_model("hr.leave"):
            raise Forbidden()
        leave = request.env["hr.leave"].sudo().browse(leave_id).exists()
        if not leave or leave.employee_id.id != emp.id:
            raise Forbidden()
        if leave.state not in ("draft", "confirm"):
            return request.redirect(f"/workspace/employee/leave?error={quote_plus(_('Only pending leave requests can be cancelled.'))}")
        try:
            leave_su = leave.sudo().with_user(1)
            if leave_su.state == "draft":
                leave_su.unlink()
            elif hasattr(leave_su, "action_refuse"):
                leave_su.action_refuse()
                if hasattr(leave_su, "message_post"):
                    leave_su.message_post(
                        body=_("[Cancelled by employee via Kornte Portal]"),
                        author_id=request.env.user.partner_id.id,
                    )
            else:
                leave_su.unlink()
            return request.redirect(f"/workspace/employee/leave?notice={quote_plus(_('Leave request cancelled.'))}")
        except (ValidationError, UserError, AccessError) as exc:
            return request.redirect(f"/workspace/employee/leave?error={quote_plus(str(exc))}")

    # ==================================================================
    # 4. CUSTOMER SELF-SERVICE WORKSPACE
    # ==================================================================
    @http.route(["/workspace/customer"], type="http", auth="user", website=False, methods=["GET"])
    def workspace_customer(self, q="", tab="overview", **kw):
        user = request.env.user
        ctx = self._identity()
        if not ctx["is_customer"] and not ctx["is_admin"]:
            raise Forbidden()
        comm = user.partner_id.commercial_partner_id
        cids = user.company_ids.ids or [request.env.company.id]
        q_clean = (q or "").strip()[:100]

        quotes, orders, invoices, tickets = [], [], [], []
        open_balance = 0.0
        currency = request.env.company.currency_id

        if self._has_model("sale.order"):
            SO = request.env["sale.order"].sudo()
            base_so = [("partner_id", "child_of", comm.id), ("company_id", "in", cids)]
            if q_clean:
                base_so.append(("name", "ilike", q_clean))
            quotes = SO.search(base_so + [("state", "in", ("sent", "cancel"))], order="date_order desc", limit=25)
            orders = SO.search(base_so + [("state", "in", ("sale", "done"))], order="date_order desc", limit=25)

        if self._has_model("account.move"):
            AM = request.env["account.move"].sudo()
            inv_dom = [
                ("commercial_partner_id", "=", comm.id),
                ("move_type", "in", ("out_invoice", "out_refund")),
                ("state", "=", "posted"),
                ("company_id", "in", cids),
            ]
            if q_clean:
                inv_dom.append(("name", "ilike", q_clean))
            invoices = AM.search(inv_dom, order="invoice_date desc, id desc", limit=30)
            open_balance = sum(
                inv.amount_residual if inv.move_type == "out_invoice" else -inv.amount_residual
                for inv in invoices
                if inv.payment_state in ("not_paid", "partial")
            )

        if self._has_model("helpdesk.ticket"):
            HT = request.env["helpdesk.ticket"].sudo()
            t_dom = [("partner_id", "child_of", comm.id)]
            if "company_id" in HT._fields:
                t_dom.append(("company_id", "in", cids))
            if q_clean:
                t_dom.append(("name", "ilike", q_clean))
            tickets = HT.search(t_dom, order="create_date desc, id desc", limit=20)

        customer_requests = request.env["kornte.portal.request"].sudo().search([
            ("commercial_partner_id", "=", comm.id),
            ("audience", "=", "customer"),
            ("company_id", "in", cids),
        ], order="create_date desc", limit=20)

        return self._workspace_render(
            "website.workspace_customer",
            "customer_hub",
            _("Customer Overview"),
            identity=ctx,
            quotes=quotes,
            orders=orders,
            invoices=invoices,
            tickets=tickets,
            customer_requests=customer_requests,
            open_balance=round(open_balance, 2),
            currency=currency,
            search_q=q_clean,
            stage_map=dict(REQUEST_STAGES),
            type_map=dict(REQUEST_TYPES),
            notice=kw.get("notice"),
            error=kw.get("error"),
        )

    # ==================================================================
    # 5. SUPPLIER & VENDOR SELF-SERVICE WORKSPACE
    # ==================================================================
    def _require_supplier(self):
        ctx = self._identity()
        if not ctx["is_supplier"] and not ctx["is_admin"]:
            raise Forbidden()
        return ctx

    @http.route(["/workspace/supplier"], type="http", auth="user", website=False, methods=["GET"])
    def workspace_supplier(self, q="", **kw):
        ctx = self._require_supplier()
        user = request.env.user
        comm = user.partner_id.commercial_partner_id
        cids = user.company_ids.ids or [request.env.company.id]
        q_clean = (q or "").strip()[:100]

        rfqs, pos, bills = [], [], []
        pending_payable = 0.0
        currency = request.env.company.currency_id

        if self._has_model("purchase.order"):
            PO = request.env["purchase.order"].sudo()
            base_po = [("partner_id", "child_of", comm.id), ("company_id", "in", cids)]
            if q_clean:
                base_po.append(("name", "ilike", q_clean))
            rfqs = PO.search(base_po + [("state", "in", ("draft", "sent"))], order="date_order desc", limit=25)
            pos = PO.search(base_po + [("state", "in", ("purchase", "done"))], order="date_order desc", limit=30)

        if self._has_model("account.move"):
            AM = request.env["account.move"].sudo()
            bill_dom = [
                ("commercial_partner_id", "=", comm.id),
                ("move_type", "in", ("in_invoice", "in_refund")),
                ("state", "=", "posted"),
                ("company_id", "in", cids),
            ]
            if q_clean:
                bill_dom += ["|", ("name", "ilike", q_clean), ("ref", "ilike", q_clean)]
            bills = AM.search(bill_dom, order="invoice_date desc, id desc", limit=30)
            pending_payable = sum(
                b.amount_residual if b.move_type == "in_invoice" else -b.amount_residual
                for b in bills
                if b.payment_state in ("not_paid", "partial")
            )

        compliance_docs = request.env["kornte.portal.request"].sudo().search([
            ("commercial_partner_id", "=", comm.id),
            ("request_type", "=", "supplier_compliance"),
            ("company_id", "in", cids),
        ], order="create_date desc", limit=20)
        supplier_requests = request.env["kornte.portal.request"].sudo().search([
            ("commercial_partner_id", "=", comm.id),
            ("audience", "=", "supplier"),
            ("company_id", "in", cids),
        ], order="create_date desc", limit=25)

        return self._workspace_render(
            "website.workspace_supplier",
            "supplier_hub",
            _("Supplier Desk"),
            identity=ctx,
            rfqs=rfqs,
            pos=pos,
            bills=bills,
            compliance_docs=compliance_docs,
            supplier_requests=supplier_requests,
            pending_payable=round(pending_payable, 2),
            currency=currency,
            search_q=q_clean,
            stage_map=dict(REQUEST_STAGES),
            type_map=dict(REQUEST_TYPES),
            notice=kw.get("notice"),
            error=kw.get("error"),
        )

    @http.route(["/workspace/supplier/order/<int:po_id>"], type="http", auth="user", website=False, methods=["GET"])
    def workspace_supplier_order_detail(self, po_id, **kw):
        ctx = self._require_supplier()
        if not self._has_model("purchase.order"):
            raise NotFound()
        comm = request.env.user.partner_id.commercial_partner_id
        cids = request.env.user.company_ids.ids or [request.env.company.id]
        po = request.env["purchase.order"].sudo().browse(po_id).exists()
        if not po or po.company_id.id not in cids:
            raise NotFound()
        # Strict isolation: supplier sees ONLY their own commercial partner's PO (zero competing suppliers!)
        if po.partner_id.commercial_partner_id.id != comm.id and not ctx["is_admin"]:
            raise Forbidden()

        updates = request.env["kornte.portal.request"].sudo().search([
            ("linked_model", "=", "purchase.order"),
            ("linked_res_id", "=", po.id),
            ("commercial_partner_id", "=", po.partner_id.commercial_partner_id.id),
        ], order="create_date desc", limit=20)
        return self._workspace_render(
            "website.workspace_supplier_order_detail",
            "supplier_hub",
            f"PO {po.name}",
            identity=ctx,
            po=po,
            updates=updates,
            stage_map=dict(REQUEST_STAGES),
            notice=kw.get("notice"),
            error=kw.get("error"),
        )

    @http.route(["/workspace/supplier/order/<int:po_id>/acknowledge"], type="http", auth="user", website=False, methods=["POST"], csrf=True)
    def workspace_supplier_order_ack(self, po_id, **post):
        ctx = self._require_supplier()
        if not self._has_model("purchase.order"):
            raise NotFound()
        user = request.env.user
        comm = user.partner_id.commercial_partner_id
        cids = user.company_ids.ids or [request.env.company.id]
        po = request.env["purchase.order"].sudo().browse(po_id).exists()
        if not po or po.company_id.id not in cids:
            raise NotFound()
        if po.partner_id.commercial_partner_id.id != comm.id and not ctx["is_admin"]:
            raise Forbidden()

        eta = (post.get("eta_date") or "").strip()[:32]
        tracking = (post.get("tracking_ref") or "").strip()[:120]
        note = (post.get("note") or "").strip()[:1500]
        action_kind = "delivery" if post.get("kind") == "delivery" else "ack"
        subject = (
            _("Delivery update for %s") % po.name if action_kind == "delivery"
            else _("Purchase Order acknowledged: %s") % po.name
        )
        summary = (
            f"Order: {po.name}\n"
            + (f"Expected delivery: {eta}\n" if eta else "")
            + (f"Dispatch / Tracking ref: {tracking}\n" if tracking else "")
            + (f"Notes: {note}" if note else _("Confirmed via Supplier Portal."))
        )
        req_rec = request.env["kornte.portal.request"].sudo().create({
            "name": subject,
            "request_type": "supplier_delivery",
            "audience": "supplier",
            "state": "submitted",
            "description": summary,
            "due_date": eta or False,
            "reference_external": tracking,
            "company_id": po.company_id.id,
            "partner_id": user.partner_id.id,
            "requester_user_id": user.id,
            "linked_model": "purchase.order",
            "linked_res_id": po.id,
            "linked_display": po.name,
        })
        if action_kind == "ack" and "partner_ref" in po._fields and tracking and not po.partner_ref:
            po.write({"partner_ref": tracking})
        msg = _("Delivery update %s recorded.") % req_rec.reference if action_kind == "delivery" else _("Purchase order %s acknowledged (%s).") % (po.name, req_rec.reference)
        return request.redirect(f"/workspace/supplier/order/{po.id}?notice={quote_plus(msg)}")

    # ==================================================================
    # 6. PARTNER / OTHER EXTERNAL WORKSPACE
    # ==================================================================
    @http.route(["/workspace/partner"], type="http", auth="user", website=False, methods=["GET"])
    def workspace_partner_hub(self, **kw):
        user = request.env.user
        ctx = self._identity()
        comm = user.partner_id.commercial_partner_id
        cids = user.company_ids.ids or [request.env.company.id]
        projects, leads, member = [], [], False
        if self._has_model("project.project"):
            projects = request.env["project.project"].sudo().search([
                ("partner_id", "child_of", comm.id), ("active", "=", True),
            ], order="id desc", limit=15)
        if self._has_model("crm.lead") and "partner_assigned_id" in request.env["crm.lead"]._fields:
            leads = request.env["crm.lead"].sudo().search([
                ("partner_assigned_id", "child_of", comm.id),
            ], order="create_date desc", limit=15)
        if self._has_model("membership.member"):
            member = request.env["membership.member"].sudo().search([
                ("partner_id", "child_of", comm.id),
            ], limit=1)
        reqs = request.env["kornte.portal.request"].sudo().search([
            ("commercial_partner_id", "=", comm.id),
            ("audience", "=", "partner"),
            ("company_id", "in", cids),
        ], order="create_date desc", limit=15)
        return self._workspace_render(
            "website.workspace_partner_hub",
            "partner_hub",
            _("Partner Workspace"),
            identity=ctx,
            projects=projects,
            leads=leads,
            member=member,
            partner_requests=reqs,
            stage_map=dict(REQUEST_STAGES),
        )

    # ==================================================================
    # 7. NOTIFICATIONS & ACTIVITY CENTER
    # ==================================================================
    @http.route(["/workspace/notifications"], type="http", auth="user", website=False, methods=["GET"])
    def workspace_notifications(self, **kw):
        user = request.env.user
        ctx = self._identity()
        cids = user.company_ids.ids or [request.env.company.id]
        notifs = []
        if self._has_model("mail.notification"):
            dom = [("res_partner_id", "=", user.partner_id.id)]
            if user.share:
                dom.append(("mail_message_id.is_internal", "=", False))
            notifs = request.env["mail.notification"].sudo().search(dom, order="id desc", limit=35)

        activities = []
        if not user.share and self._has_model("mail.activity"):
            activities = request.env["mail.activity"].sudo().search([
                ("user_id", "=", user.id),
            ], order="date_deadline asc, id desc", limit=20)

        log_dom = [
            ("company_id", "in", cids),
            "|",
            ("request_id.requester_user_id", "=", user.id),
            ("request_id.assigned_user_id", "=", user.id),
        ]
        if user.share:
            log_dom.insert(0, ("is_internal", "=", False))
        recent_logs = request.env["kornte.portal.request.log"].sudo().search(
            log_dom, order="create_date desc, id desc", limit=25
        )
        return self._workspace_render(
            "website.workspace_notifications",
            "workspace_notifications",
            _("Notifications & Activity"),
            identity=ctx,
            notifs=notifs,
            activities=activities,
            recent_logs=recent_logs,
            stage_map=dict(REQUEST_STAGES),
            notice=kw.get("notice"),
        )

    @http.route(["/workspace/notifications/read"], type="http", auth="user", website=False, methods=["POST"], csrf=True)
    def workspace_notifications_mark_read(self, **post):
        user = request.env.user
        if self._has_model("mail.notification"):
            dom = [("res_partner_id", "=", user.partner_id.id), ("is_read", "=", False)]
            nid = (post.get("notification_id") or "").strip()
            if nid.isdigit():
                dom.append(("id", "=", int(nid)))
            request.env["mail.notification"].sudo().search(dom).write({"is_read": True})
        return request.redirect(f"/workspace/notifications?notice={quote_plus(_('Notifications marked as read.'))}")

    # ==================================================================
    # 8. PORTAL ADMINISTRATION CONSOLE (sysadmin ONLY)
    # ==================================================================
    @http.route(["/workspace/admin"], type="http", auth="user", website=False, methods=["GET", "POST"], csrf=True)
    def workspace_admin(self, **post):
        user = request.env.user
        if not user.has_group("base.group_system"):
            raise Forbidden()

        if request.httprequest.method == "POST":
            action = (post.get("action") or "").strip()
            if action == "toggle_portal_ai":
                new_val = "1" if post.get("enabled") == "1" else "0"
                request.env["ir.config_parameter"].sudo().set_param("kornte_ai.portal_assistant_enabled", new_val)
                label = _("Portal AI assistant enabled.") if new_val == "1" else _("Portal AI assistant disabled. All normal portal workflows continue independently.")
                return request.redirect(f"/workspace/admin?notice={quote_plus(label)}")
            if action == "resolve_error":
                eid = (post.get("error_id") or "").strip()
                if eid.isdigit():
                    err_rec = request.env["kornte.portal.error.log"].sudo().browse(int(eid)).exists()
                    if err_rec:
                        err_rec.write({"resolved": True, "resolution_note": (post.get("note") or _("Resolved by administrator")).strip()[:200]})
                return request.redirect(f"/workspace/admin?notice={quote_plus(_('Error log entry marked resolved.'))}")

        cids = user.company_ids.ids or [request.env.company.id]
        Users = request.env["res.users"].sudo()
        internal_users = Users.search_count([("active", "=", True), ("share", "=", False)])
        portal_users = Users.search_count([("active", "=", True), ("share", "=", True)])
        recent_users = Users.search([("active", "=", True)], order="id desc", limit=20)

        Req = request.env["kornte.portal.request"].sudo()
        pending_reqs = Req.search([("company_id", "in", cids), ("state", "in", ("submitted", "under_review"))], order="create_date desc", limit=15)
        total_reqs = Req.search_count([("company_id", "in", cids)])

        ErrLog = request.env["kornte.portal.error.log"].sudo()
        open_errors = ErrLog.search([("company_id", "in", cids), ("resolved", "=", False)], order="id desc", limit=20)

        # Optional portal app availability check
        app_specs = [
            ("hr", "HR & Employee Profiles"),
            ("hr_holidays", "Leave & Time Off"),
            ("hr_attendance", "Attendance & Shifts"),
            ("hr_expense", "Expenses"),
            ("sale", "Sales & Quotations"),
            ("purchase", "Procurement & Supplier Portal"),
            ("account", "Invoicing & Payments"),
            ("project", "Projects & Tasks"),
            ("helpdesk", "Support Desk"),
            ("documents", "Documents"),
            ("ultra_memberships", "Memberships"),
            ("ultra_learning", "Learning & Training"),
            ("ultra_events", "Events"),
            ("kornte_trade", "Trade & RFQs"),
            ("kornte_logistics", "Logistics & Tracking"),
            ("korntecare_core", "KornteCare Health Portal"),
            ("kornte_ai", "Kornte AI (Optional Layer)"),
        ]
        installed_set = set(
            request.env["ir.module.module"].sudo().search([
                ("name", "in", [a[0] for a in app_specs]), ("state", "=", "installed")
            ]).mapped("name")
        )
        apps_matrix = [{"code": c, "label": l, "installed": c in installed_set} for c, l in app_specs]

        # Optional AI telemetry (strictly zero dependency if kornte_ai is absent)
        ai_installed = self._has_model("kornte.ai.agent")
        ai_portal_enabled = request.env["portal.workspace.registry"]._is_kornte_ai_portal_available()
        ai_stats = {"installed": ai_installed, "portal_enabled": ai_portal_enabled, "agents": 0, "requests": 0, "proposals": 0, "providers": 0}
        if ai_installed:
            ai_stats["agents"] = request.env["kornte.ai.agent"].sudo().search_count([("active", "=", True)])
            ai_stats["requests"] = request.env["kornte.ai.request"].sudo().search_count([("company_id", "in", cids)])
            ai_stats["proposals"] = request.env["kornte.ai.action.proposal"].sudo().search_count([("company_id", "in", cids), ("state", "=", "pending_approval")])
            ai_stats["providers"] = request.env["kornte.ai.provider"].sudo().search_count([("enabled", "=", True), ("company_id", "in", cids)])

        return self._workspace_render(
            "website.workspace_admin",
            "workspace_admin",
            _("Portal Administration"),
            internal_users=internal_users,
            portal_users=portal_users,
            recent_users=recent_users,
            pending_reqs=pending_reqs,
            total_reqs=total_reqs,
            open_errors=open_errors,
            apps_matrix=apps_matrix,
            ai_stats=ai_stats,
            stage_map=dict(REQUEST_STAGES),
            type_map=dict(REQUEST_TYPES),
            notice=post.get("notice") or request.params.get("notice"),
        )
