# -*- coding: utf-8 -*-
# Part of Kornte. See LICENSE file for full copyright and licensing details.
"""Open-source Attendance Overview powered by the framework-native ``kornte.dashboard.base``.

Provides the authoritative Attendance Overview experience natively for pure
open-source ``hr_attendance`` installations without requiring any premium addon.
When ``ultra_attendance`` is installed, it hides the base Overview menu and
replaces it with the extended biometric/device/request Overview (zero duplication).
"""
from datetime import datetime, time

from kornte import api, fields, models
from kornte.exceptions import AccessError


class HrAttendanceOverview(models.AbstractModel):
    _name = "hr.attendance.overview"
    _inherit = "kornte.dashboard.base"
    _description = "Attendance Operations Overview"

    def _cc_require_dashboard_access(self):
        if not self.env.user.has_group("hr_attendance.group_hr_attendance_officer"):
            raise AccessError(self.env._("Attendance Officer access is required to view this overview."))
        return True

    @api.model
    def _cc_build(self, filters):
        _ = self.env._
        company = self.env.company
        today = fields.Date.context_today(self)
        day_start = fields.Datetime.to_string(datetime.combine(today, time.min))

        emp_domain = [("active", "=", True), ("company_id", "=", company.id)]
        total_employees = self._cc_count("hr.employee", emp_domain) or 0
        present_domain = [("employee_id.company_id", "=", company.id), ("check_out", "=", False)]
        present_count = self._cc_count("hr.attendance", present_domain) or 0
        not_clocked_in = max(total_employees - present_count, 0)

        today_domain = [("employee_id.company_id", "=", company.id), ("check_in", ">=", day_start)]
        today_count = self._cc_count("hr.attendance", today_domain) or 0
        today_completed = self._cc_count(
            "hr.attendance",
            today_domain + [("check_out", "!=", False)],
        ) or 0
        presence_rate = self._cc_pct(present_count, total_employees)

        overtime_count = 0
        if "hr.attendance.overtime" in self.env and self._cc_model("hr.attendance.overtime") is not None:
            overtime_count = self._cc_count(
                "hr.attendance.overtime",
                [("employee_id.company_id", "=", company.id), ("date", ">=", today.replace(day=1))],
            ) or 0

        recent_att = self._cc_search(
            "hr.attendance",
            today_domain,
            order="check_in desc",
            limit=8,
        ) or self.env["hr.attendance"]
        recent_rows = [
            self._cc_row(
                rec.employee_id.name or _("Employee"),
                _("Checked out") if rec.check_out else _("Currently clocked in"),
                badge={
                    "label": _("Checked Out") if rec.check_out else _("Present"),
                    "tone": "muted" if rec.check_out else "success",
                },
                value=self._cc_dt(rec.check_in),
                fmt="datetime",
                action=self._cc_act_record("hr.attendance", rec.id),
                icon="fa-clock-o",
            )
            for rec in recent_att
        ]

        open_att = self._cc_search(
            "hr.attendance",
            present_domain,
            order="check_in desc",
            limit=8,
        ) or self.env["hr.attendance"]
        present_rows = [
            self._cc_row(
                rec.employee_id.name or _("Employee"),
                rec.employee_id.department_id.name or _("No department"),
                badge={"label": _("Active"), "tone": "success"},
                value=self._cc_dt(rec.check_in),
                fmt="datetime",
                action=self._cc_act_record("hr.attendance", rec.id),
                icon="fa-user-circle-o",
            )
            for rec in open_att
        ]

        dept_groups = self._cc_group(
            "hr.attendance",
            present_domain,
            "department_id",
            aggregates=("__count",),
            limit=6,
        )
        dept_bars = [
            self._cc_bar(
                dept.name if dept else _("Unassigned"),
                count,
                total=present_count or 1,
                fmt="int",
                tone="success",
            )
            for dept, count in dept_groups
        ]

        return {
            "header": {
                "eyebrow": _("WORKFORCE OPERATIONS"),
                "title": _("Attendance Operations"),
                "description": _("One governed view of live workforce presence, daily check-ins, and overtime."),
            },
            "kpis": [
                self._cc_kpi(
                    _("Present Now"), present_count, "int",
                    sub=_("Active clocked-in staff"), tone="success",
                    action=self._cc_act_model("hr.attendance", _("Present Now"), present_domain),
                ),
                self._cc_kpi(
                    _("Active Workforce"), total_employees, "int",
                    sub=_("In selected company"), tone="info",
                    action=self._cc_act_xmlid("hr_attendance.hr_employee_attendance_action_kanban"),
                ),
                self._cc_kpi(
                    _("Today's Check-Ins"), today_count, "int",
                    sub=_("Recorded today"), tone="accent",
                    action=self._cc_act_model("hr.attendance", _("Today's Check-Ins"), today_domain),
                ),
                self._cc_kpi(
                    _("Completed Shifts"), today_completed, "int",
                    sub=_("Checked out today"), tone="muted",
                    action=self._cc_act_model(
                        "hr.attendance", _("Completed Today"), today_domain + [("check_out", "!=", False)]
                    ),
                ),
                self._cc_kpi(
                    _("Presence Rate"), presence_rate, "pct",
                    sub=_("Live workforce ratio"), tone="success",
                ),
            ],
            "links": [
                self._cc_link(
                    _("Attendance Records"), "fa-clock-o",
                    self._cc_act_xmlid("hr_attendance.hr_attendance_action"),
                ),
                self._cc_link(
                    _("Employees"), "fa-users",
                    self._cc_act_xmlid("hr_attendance.hr_employee_attendance_action_kanban"),
                ),
                self._cc_link(
                    _("Reporting"), "fa-bar-chart",
                    self._cc_act_xmlid("hr_attendance.hr_attendance_reporting"),
                ),
            ],
            "kpi_groups": [
                self._cc_kpi_group(
                    _("Workforce Presence"), "fa-users",
                    [
                        self._cc_kpi(
                            _("Present Now"), present_count, "int",
                            sub=_("Currently clocked in"), tone="success",
                            action=self._cc_act_model("hr.attendance", _("Present Now"), present_domain),
                        ),
                        self._cc_kpi(
                            _("Not Clocked In"), not_clocked_in, "int",
                            sub=_("Remaining workforce"), tone="warning",
                            action=self._cc_act_xmlid("hr_attendance.hr_employee_attendance_action_kanban"),
                        ),
                        self._cc_kpi(
                            _("Presence Rate"), presence_rate, "pct",
                            sub=_("Active vs total staff"), tone="info",
                        ),
                    ],
                ),
                self._cc_kpi_group(
                    _("Daily Activity & Overtime"), "fa-calendar-check-o",
                    [
                        self._cc_kpi(
                            _("Today's Check-Ins"), today_count, "int",
                            sub=_("Started today"), tone="success",
                            action=self._cc_act_model("hr.attendance", _("Today's Check-Ins"), today_domain),
                        ),
                        self._cc_kpi(
                            _("Completed Today"), today_completed, "int",
                            sub=_("Clocked out shifts"), tone="info",
                        ),
                        self._cc_kpi(
                            _("Overtime Entries"), overtime_count, "int",
                            sub=_("Recorded this month"), tone="warning" if overtime_count else "success",
                        ),
                    ],
                ),
            ],
            "sections": [[
                self._cc_panel(
                    "rows", _("Recent Check-Ins"), 4,
                    icon="fa-clock-o",
                    action=self._cc_act_xmlid("hr_attendance.hr_attendance_action"),
                    empty=_("No attendance records today."),
                    items=recent_rows,
                ),
                self._cc_panel(
                    "rows", _("Currently Present"), 4,
                    icon="fa-user-circle-o",
                    action=self._cc_act_model("hr.attendance", _("Present Now"), present_domain),
                    empty=_("No staff currently clocked in."),
                    items=present_rows,
                ),
                self._cc_panel(
                    "bars", _("Presence by Department"), 4,
                    icon="fa-sitemap",
                    action=self._cc_act_xmlid("hr_attendance.hr_attendance_reporting"),
                    empty=_("No active department check-ins."),
                    items=dept_bars,
                ),
            ]],
        }
