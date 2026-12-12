# -*- coding: utf-8 -*-
"""Native Project & Task Portal Controller (Kornte v6.0.0 §5).

Eliminates unnecessary backend redirections by delivering real, server-authorized
project and task collaboration directly inside the portal:
  * Project overview, KPIs, progress %, milestones, List/Kanban/Deadlines views
  * Create permitted task requests & submit change requests
  * Inline task stage/status updates (supports AJAX JSON & standard POST)
  * Deliverable submission, customer approval, blocker report, clarification
  * Validated file attachment upload & access-checked download (10 MB cap)
  * Strictly public comment chatter (internal ``mail.mt_note`` never exposed!)
"""
import base64
import json
import logging
import os

from werkzeug.exceptions import Forbidden, NotFound

from kornte import _, fields, http
from kornte.exceptions import AccessError, MissingError, UserError, ValidationError
from kornte.http import request

from kornte.addons.portal.controllers.portal import pager as portal_pager
from kornte.addons.website.kornte_portal.controllers.workspace import PartnerWorkspace

_logger = logging.getLogger(__name__)

_MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024  # 10 MB
_BLOCKED_EXTENSIONS = {".exe", ".bat", ".cmd", ".sh", ".ps1", ".php", ".js", ".mjs", ".msi", ".dll", ".scr"}


class ProjectWorkspace(PartnerWorkspace):
    # ------------------------------------------------------------------ helpers
    @staticmethod
    def _public_messages(model_name, res_id, limit=40):
        """Return ONLY public customer-safe messages; NEVER expose internal notes."""
        note_subtype = request.env.ref("mail.mt_note", raise_if_not_found=False)
        domain = [
            ("model", "=", model_name),
            ("res_id", "=", res_id),
            ("message_type", "in", ("comment", "email")),
            ("is_internal", "=", False),
        ]
        if note_subtype:
            domain.append(("subtype_id", "!=", note_subtype.id))
        return request.env["mail.message"].sudo().search(domain, order="date desc, id desc", limit=limit)

    @staticmethod
    def _task_attachments(task):
        """Return attachments linked to ``task`` safely."""
        return request.env["ir.attachment"].sudo().search([
            ("res_model", "=", "project.task"),
            ("res_id", "=", task.id),
            ("type", "=", "binary"),
        ], order="create_date desc, id desc", limit=40)

    @staticmethod
    def _can_mutate_task(task):
        """Server-side check: who may change stage/submit deliverables natively in portal."""
        user = request.env.user
        if not user or user._is_public():
            return False
        if user.has_group("project.group_project_user") or user.has_group("base.group_system"):
            return True
        if user in task.user_ids:
            return True
        # Collaborating portal user when project permits portal collaboration
        partner = user.partner_id
        project = task.project_id.sudo()
        if project.privacy_visibility == "portal":
            if hasattr(project, "collaborator_ids") and partner in project.collaborator_ids.mapped("partner_id"):
                return True
            if task.partner_id and (task.partner_id == partner or task.partner_id.commercial_partner_id == partner.commercial_partner_id):
                return True
            if project.partner_id and (project.partner_id == partner or project.partner_id.commercial_partner_id == partner.commercial_partner_id):
                return True
        return False

    @staticmethod
    def _can_create_project_task(project):
        user = request.env.user
        if not user or user._is_public():
            return False
        if user.has_group("project.group_project_user") or user.has_group("base.group_system"):
            return True
        partner = user.partner_id
        proj = project.sudo()
        if proj.privacy_visibility == "portal":
            if proj.partner_id and proj.partner_id.commercial_partner_id == partner.commercial_partner_id:
                return True
            if hasattr(proj, "collaborator_ids") and partner in proj.collaborator_ids.mapped("partner_id"):
                return True
        return False

    @staticmethod
    def _is_task_closed(task):
        state = getattr(task, "state", "") or ""
        if state in ("1_done", "1_canceled"):
            return True
        return bool(task.stage_id and getattr(task.stage_id, "fold", False))

    def _project_stats(self, tasks, milestones):
        total = len(tasks)
        closed = sum(1 for t in tasks if self._is_task_closed(t))
        today = fields.Date.context_today(request.env.user)
        overdue = sum(
            1 for t in tasks
            if not self._is_task_closed(t) and t.date_deadline and t.date_deadline.date() < today
            if hasattr(t.date_deadline, "date")
        ) if total else 0
        pct = int(round((closed * 100.0) / total)) if total else 0
        reached = sum(1 for m in milestones if getattr(m, "is_reached", False))
        return {
            "total": total,
            "open": total - closed,
            "closed": closed,
            "overdue": overdue,
            "pct": pct,
            "milestones_total": len(milestones),
            "milestones_reached": reached,
        }

    # ------------------------------------------------------------------ routes
    @http.route(["/workspace/projects", "/workspace/projects/page/<int:page>"], type="http", auth="user", website=False)
    def workspace_projects(self, page=1, q="", **kw):
        if "project.project" not in request.env.registry.models:
            raise NotFound()
        Project = request.env["project.project"]
        domain = self._prepare_project_domain() if hasattr(self, "_prepare_project_domain") else []
        query = (q or "").strip()
        if query:
            domain = list(domain) + [("name", "ilike", query)]
        count = Project.search_count(domain)
        pager = portal_pager(url="/workspace/projects", total=count, page=page, step=self._items_per_page, url_args={"q": query} if query else None)
        projects = Project.search(domain, order="name, id", limit=self._items_per_page, offset=pager["offset"])
        request.session["my_projects_history"] = projects.ids[:100]

        progress_map = {}
        Task = request.env["project.task"].sudo()
        for proj in projects:
            ptasks = Task.search([("project_id", "=", proj.id), ("has_template_ancestor", "=", False)])
            total = len(ptasks)
            closed = sum(1 for t in ptasks if self._is_task_closed(t))
            progress_map[proj.id] = {
                "total": total,
                "closed": closed,
                "pct": int(round((closed * 100.0) / total)) if total else 0,
            }

        return self._workspace_render(
            "website.workspace_projects",
            "workspace_projects",
            _("My Projects"),
            projects=projects,
            progress_map=progress_map,
            search_q=query,
            pager=pager,
        )

    @http.route(["/workspace/projects/<int:project_id>"], type="http", auth="user", website=False)
    def workspace_project_detail(self, project_id, view="list", q="", **kw):
        if not all(name in request.env.registry.models for name in ("project.project", "project.task")):
            raise NotFound()
        try:
            project = self._document_check_access("project.project", project_id)
        except (AccessError, MissingError):
            raise NotFound()
        if project.is_template:
            raise NotFound()

        task_domain = [
            ("project_id", "=", project.id),
            ("has_template_ancestor", "=", False),
        ]
        query = (q or "").strip()
        if query:
            task_domain.append(("name", "ilike", query))

        tasks = request.env["project.task"].search(task_domain, order="sequence, priority desc, date_deadline asc, id")
        stages = request.env["project.task.type"].sudo().search(
            [("project_ids", "in", [project.id])], order="sequence, id"
        )
        kanban_columns = []
        for st in stages:
            kanban_columns.append((st, tasks.filtered(lambda t, sid=st.id: t.stage_id.id == sid)))
        unstaged = tasks.filtered(lambda t: not t.stage_id or t.stage_id not in stages)
        if unstaged:
            kanban_columns.append((None, unstaged))

        milestones = (
            request.env["project.milestone"].sudo().search([("project_id", "=", project.id)], order="deadline asc, id")
            if "project.milestone" in request.env.registry.models
            else []
        )
        stats = self._project_stats(tasks, milestones)
        messages = self._public_messages("project.project", project.id)
        active_view = view if view in ("list", "kanban", "deadlines") else "list"
        return self._workspace_render(
            "website.workspace_project_detail",
            "workspace_projects",
            project.name,
            project=project,
            tasks=tasks,
            stages=stages,
            kanban_columns=kanban_columns,
            milestones=milestones,
            stats=stats,
            messages=messages,
            active_view=active_view,
            search_q=query,
            can_create_task=self._can_create_project_task(project),
            is_internal_user=request.env.user.has_group("base.group_user"),
            notice=kw.get("notice"),
            error=kw.get("error"),
        )

    @http.route(["/workspace/projects/<int:project_id>/tasks/create"], type="http", auth="user", website=False, methods=["POST"], csrf=True)
    def workspace_project_create_task(self, project_id, **post):
        try:
            project = self._document_check_access("project.project", project_id)
        except (AccessError, MissingError):
            raise NotFound()
        if not self._can_create_project_task(project):
            raise Forbidden()
        name = (post.get("name") or "").strip()[:200]
        if not name:
            return request.redirect(f"/workspace/projects/{project_id}?error=Task+title+is+required")
        desc = (post.get("description") or "").strip()[:4000]
        priority = "1" if post.get("priority") == "1" else "0"
        deadline = (post.get("date_deadline") or "").strip() or False
        vals = {
            "name": name,
            "project_id": project.id,
            "partner_id": project.partner_id.id or request.env.user.partner_id.id,
            "description": desc,
            "priority": priority,
        }
        if deadline:
            vals["date_deadline"] = deadline
        first_stage = request.env["project.task.type"].sudo().search(
            [("project_ids", "in", [project.id])], order="sequence, id", limit=1
        )
        if first_stage:
            vals["stage_id"] = first_stage.id
        task = request.env["project.task"].sudo().create(vals)
        task.message_post(
            body=_("Task created from Kornte Portal by %s.", request.env.user.name),
            message_type="comment",
            subtype_xmlid="mail.mt_comment",
            author_id=request.env.user.partner_id.id,
        )
        return request.redirect(f"/workspace/tasks/{task.id}?notice=Task+created+successfully")

    @http.route(["/workspace/projects/<int:project_id>/comment"], type="http", auth="user", website=False, methods=["POST"], csrf=True)
    def workspace_project_comment(self, project_id, **post):
        try:
            project = self._document_check_access("project.project", project_id)
        except (AccessError, MissingError):
            raise NotFound()
        body = (post.get("body") or "").strip()[:4000]
        kind = (post.get("kind") or "comment").strip()
        if not body:
            return request.redirect(f"/workspace/projects/{project_id}?error=Message+cannot+be+empty")
        prefix = "[Change Request] " if kind == "change_request" else ""
        project.sudo().message_post(
            body=prefix + body,
            message_type="comment",
            subtype_xmlid="mail.mt_comment",
            author_id=request.env.user.partner_id.id,
        )
        label = "Change+request+submitted" if kind == "change_request" else "Comment+posted"
        return request.redirect(f"/workspace/projects/{project_id}?notice={label}")

    @http.route(["/workspace/tasks", "/workspace/tasks/page/<int:page>"], type="http", auth="user", website=False)
    def workspace_tasks(self, page=1, q="", status="all", **kw):
        if "project.task" not in request.env.registry.models:
            raise NotFound()
        Task = request.env["project.task"]
        domain = [("project_id", "!=", False), ("has_template_ancestor", "=", False)]
        query = (q or "").strip()
        if query:
            domain.append(("name", "ilike", query))
        if status == "mine":
            domain.append(("user_ids", "in", [request.env.user.id]))
        elif status == "open" and "state" in Task._fields:
            domain.append(("state", "not in", ("1_done", "1_canceled")))
        elif status == "done" and "state" in Task._fields:
            domain.append(("state", "=", "1_done"))
        count = Task.search_count(domain)
        pager = portal_pager(
            url="/workspace/tasks",
            total=count,
            page=page,
            step=self._items_per_page,
            url_args={"q": query, "status": status},
        )
        tasks = Task.search(domain, order="priority desc, date_deadline asc, id desc", limit=self._items_per_page, offset=pager["offset"])
        request.session["my_tasks_history"] = tasks.ids[:100]
        return self._workspace_render(
            "website.workspace_tasks",
            "workspace_tasks",
            _("My Tasks"),
            tasks=tasks,
            search_q=query,
            status_filter=status,
            pager=pager,
        )

    @http.route(["/workspace/tasks/<int:task_id>"], type="http", auth="user", website=False)
    def workspace_task_detail(self, task_id, **kw):
        if "project.task" not in request.env.registry.models:
            raise NotFound()
        try:
            task = self._document_check_access("project.task", task_id)
        except (AccessError, MissingError):
            raise NotFound()
        stages = request.env["project.task.type"].sudo().search(
            [("project_ids", "in", [task.project_id.id])], order="sequence, id"
        ) if task.project_id else request.env["project.task.type"]
        messages = self._public_messages("project.task", task.id)
        attachments = self._task_attachments(task)
        timesheets = []
        if "account.analytic.line" in request.env.registry.models and hasattr(task, "timesheet_ids"):
            timesheets = task.sudo().timesheet_ids[:20]
        return self._workspace_render(
            "website.workspace_task_detail",
            "workspace_tasks",
            task.name,
            task=task,
            stages=stages,
            messages=messages,
            attachments=attachments,
            timesheets=timesheets,
            can_mutate=self._can_mutate_task(task),
            is_internal_user=request.env.user.has_group("base.group_user"),
            notice=kw.get("notice"),
            error=kw.get("error"),
        )

    @http.route(["/workspace/tasks/<int:task_id>/stage"], type="http", auth="user", website=False, methods=["POST"], csrf=True)
    def workspace_task_update_stage(self, task_id, **post):
        try:
            task = self._document_check_access("project.task", task_id)
        except (AccessError, MissingError):
            raise NotFound()
        if not self._can_mutate_task(task):
            raise Forbidden()
        try:
            stage_id = int(post.get("stage_id") or 0)
        except ValueError:
            stage_id = 0
        stage = request.env["project.task.type"].sudo().search([
            ("id", "=", stage_id),
            ("project_ids", "in", [task.project_id.id]),
        ], limit=1)
        if not stage:
            if request.httprequest.headers.get("X-Requested-With") == "XMLHttpRequest":
                return request.make_json_response({"ok": False, "error": "Invalid stage"}, status=400)
            return request.redirect(f"/workspace/tasks/{task_id}?error=Invalid+stage")
        old_name = task.stage_id.name or "-"
        task.sudo().write({"stage_id": stage.id})
        task.sudo().message_post(
            body=_("Stage updated from '%(old)s' to '%(new)s' via portal.", old=old_name, new=stage.name),
            message_type="comment",
            subtype_xmlid="mail.mt_comment",
            author_id=request.env.user.partner_id.id,
        )
        if request.httprequest.headers.get("X-Requested-With") == "XMLHttpRequest":
            return request.make_json_response({"ok": True, "stage_id": stage.id, "stage_name": stage.name})
        return request.redirect(f"/workspace/tasks/{task_id}?notice=Stage+updated")

    @http.route(["/workspace/tasks/<int:task_id>/action"], type="http", auth="user", website=False, methods=["POST"], csrf=True)
    def workspace_task_workflow_action(self, task_id, **post):
        try:
            task = self._document_check_access("project.task", task_id)
        except (AccessError, MissingError):
            raise NotFound()
        if not self._can_mutate_task(task):
            raise Forbidden()
        action_type = (post.get("action_type") or "").strip()
        note = (post.get("note") or "").strip()[:2000]
        labels = {
            "submit_deliverable": ("Deliverable Submitted", "03_approved"),
            "approve_deliverable": ("Deliverable Approved", "1_done"),
            "report_blocker": ("Blocker Reported", "02_changes_requested"),
            "request_clarification": ("Clarification Requested", None),
        }
        if action_type not in labels:
            return request.redirect(f"/workspace/tasks/{task_id}?error=Unsupported+action")
        title, target_state = labels[action_type]
        if target_state and "state" in task._fields:
            valid_states = {k for k, _ in task._fields["state"].selection}
            if target_state in valid_states:
                task.sudo().write({"state": target_state})
        msg = f"[{title}]" + (f" {note}" if note else f" Submitted by {request.env.user.name}.")
        task.sudo().message_post(
            body=msg,
            message_type="comment",
            subtype_xmlid="mail.mt_comment",
            author_id=request.env.user.partner_id.id,
        )
        return request.redirect(f"/workspace/tasks/{task_id}?notice={title.replace(' ', '+')}")

    @http.route(["/workspace/tasks/<int:task_id>/comment"], type="http", auth="user", website=False, methods=["POST"], csrf=True)
    def workspace_task_comment(self, task_id, **post):
        try:
            task = self._document_check_access("project.task", task_id)
        except (AccessError, MissingError):
            raise NotFound()
        body = (post.get("body") or "").strip()[:4000]
        if not body:
            return request.redirect(f"/workspace/tasks/{task_id}?error=Comment+cannot+be+empty")
        task.sudo().message_post(
            body=body,
            message_type="comment",
            subtype_xmlid="mail.mt_comment",
            author_id=request.env.user.partner_id.id,
        )
        return request.redirect(f"/workspace/tasks/{task_id}?notice=Comment+posted")

    @http.route(["/workspace/tasks/<int:task_id>/attachments"], type="http", auth="user", website=False, methods=["POST"], csrf=True)
    def workspace_task_upload_attachment(self, task_id, **post):
        try:
            task = self._document_check_access("project.task", task_id)
        except (AccessError, MissingError):
            raise NotFound()
        if not self._can_mutate_task(task):
            raise Forbidden()
        upload = request.httprequest.files.get("file")
        if not upload or not upload.filename:
            return request.redirect(f"/workspace/tasks/{task_id}?error=Please+choose+a+file")
        filename = os.path.basename(upload.filename)[:180]
        ext = os.path.splitext(filename)[1].lower()
        if ext in _BLOCKED_EXTENSIONS:
            return request.redirect(f"/workspace/tasks/{task_id}?error=File+type+not+allowed")
        raw = upload.read(_MAX_ATTACHMENT_BYTES + 1)
        if len(raw) > _MAX_ATTACHMENT_BYTES:
            return request.redirect(f"/workspace/tasks/{task_id}?error=File+exceeds+10MB+limit")
        att = request.env["ir.attachment"].sudo().create({
            "name": filename,
            "datas": base64.b64encode(raw),
            "res_model": "project.task",
            "res_id": task.id,
            "public": False,
        })
        task.sudo().message_post(
            body=_("Uploaded file attachment: %s", filename),
            attachment_ids=[att.id],
            message_type="comment",
            subtype_xmlid="mail.mt_comment",
            author_id=request.env.user.partner_id.id,
        )
        return request.redirect(f"/workspace/tasks/{task_id}?notice=File+uploaded")

    @http.route(["/workspace/tasks/<int:task_id>/attachments/<int:att_id>"], type="http", auth="user", website=False)
    def workspace_task_download_attachment(self, task_id, att_id, **kw):
        try:
            task = self._document_check_access("project.task", task_id)
        except (AccessError, MissingError):
            raise NotFound()
        att = request.env["ir.attachment"].sudo().search([
            ("id", "=", att_id),
            ("res_model", "=", "project.task"),
            ("res_id", "=", task.id),
        ], limit=1)
        if not att or not att.datas:
            raise NotFound()
        data = base64.b64decode(att.datas)
        safe_name = os.path.basename(att.name or f"attachment-{att.id}").replace('"', "")
        return request.make_response(
            data,
            headers=[
                ("Content-Type", att.mimetype or "application/octet-stream"),
                ("Content-Disposition", f'attachment; filename="{safe_name}"'),
                ("X-Content-Type-Options", "nosniff"),
            ],
        )
