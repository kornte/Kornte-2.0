# Part of Odoo. See LICENSE file for full copyright and licensing details.

import datetime
import hmac
import re
import threading
import time

from requests.exceptions import RequestException

from kornte.service.common import exp_version
from kornte import http, _
from kornte.http import request
from kornte.exceptions import AccessError, ConcurrencyError, UserError, ValidationError
from kornte.fields import Domain, Datetime
from kornte.tools import float_round, py_to_js_locale, SQL
from kornte.tools.image import image_data_uri

_IDEMPOTENCY_LOCK = threading.Lock()
_IDEMPOTENCY_CACHE = {}  # (db, company_id, employee_id, key) -> (monotonic_ts, action)
_IDEMPOTENCY_TTL_SECONDS = 300.0
_IDEMPOTENCY_MAX_ENTRIES = 2048

_EMP_CODE_RE = re.compile(r"^EMP[-_]?0*(\d+)$", re.IGNORECASE)

_WORK_MODES_PUBLIC = [
    {"key": "office", "label": "On-site / Facility"},
    {"key": "field", "label": "Field Operations"},
    {"key": "remote", "label": "Remote Telework"},
    {"key": "hybrid", "label": "Hybrid Modality"},
    {"key": "site", "label": "Worksite"},
]


def _prune_and_check_idempotency(cache_key):
    now = time.monotonic()
    with _IDEMPOTENCY_LOCK:
        if len(_IDEMPOTENCY_CACHE) > _IDEMPOTENCY_MAX_ENTRIES:
            expired = [k for k, (ts, _act) in _IDEMPOTENCY_CACHE.items() if now - ts > _IDEMPOTENCY_TTL_SECONDS]
            for k in expired:
                _IDEMPOTENCY_CACHE.pop(k, None)
        entry = _IDEMPOTENCY_CACHE.get(cache_key)
        if entry and (now - entry[0]) <= _IDEMPOTENCY_TTL_SECONDS:
            return entry[1]
    return None


def _store_idempotency(cache_key, action):
    with _IDEMPOTENCY_LOCK:
        _IDEMPOTENCY_CACHE[cache_key] = (time.monotonic(), action)


def _compute_initials(name):
    parts = [p for p in (name or "").strip().split() if p]
    if not parts:
        return "?"
    if len(parts) == 1:
        return parts[0][:1].upper()
    return (parts[0][:1] + parts[-1][:1]).upper()


def _format_employee_code(employee):
    ident = getattr(employee, "identification_id", False)
    if ident and str(ident).strip():
        return str(ident).strip()
    if employee.barcode and str(employee.barcode).strip():
        return str(employee.barcode).strip()
    return f"EMP-{employee.id:04d}"


def _has_real_photo(img_b64):
    """Return (has_photo, data_uri) ignoring auto-generated Odoo single-letter SVG placeholders."""
    if not img_b64:
        return False, False
    uri = image_data_uri(img_b64)
    if not uri or uri.startswith("data:image/svg+xml"):
        return False, uri
    return True, uri


def _has_ultra_attendance():
    return (
        "ultra.attendance.break" in request.env
        and "ultra.attendance.device" in request.env
        and "ultra.attendance.policy" in request.env
    )


def _get_public_devices(company):
    if not _has_ultra_attendance():
        return []
    devices = request.env["ultra.attendance.device"].sudo().search(
        [("company_id", "=", company.id), ("active", "=", True)],
        order="state asc, name asc, id asc",
        limit=50,
    )
    return [
        {
            "id": d.id,
            "name": d.name,
            "device_code": d.device_code,
            "manufacturer": dict(d._fields["manufacturer"].selection).get(d.manufacturer, d.manufacturer),
            "protocol": dict(d._fields["protocol"].selection).get(d.protocol, d.protocol),
            "state": d.state,
            "last_seen_at": Datetime.to_string(d.last_seen_at) if d.last_seen_at else False,
            "location_name": d.location_id.name if d.location_id else "",
        }
        for d in devices
    ]


def _get_open_break_map(attendance_ids):
    if not attendance_ids or "ultra.attendance.break" not in request.env:
        return {}
    open_breaks = request.env["ultra.attendance.break"].sudo().search(
        [("attendance_id", "in", list(attendance_ids)), ("state", "=", "open")],
        order="started_at desc, id desc",
    )
    out = {}
    for br in open_breaks:
        out.setdefault(br.attendance_id.id, br)
    return out


def _get_company_presence_summary(company):
    Employee = request.env["hr.employee"].sudo()
    employees = Employee.search([("company_id", "=", company.id), ("active", "=", True)])
    total = len(employees)
    open_atts = request.env["hr.attendance"].sudo().search(
        [("employee_id", "in", employees.ids), ("check_out", "=", False)]
    ) if employees else request.env["hr.attendance"].sudo()
    open_break_map = _get_open_break_map(open_atts.ids)
    on_break = sum(1 for att in open_atts if att.id in open_break_map)
    checked_in = len(open_atts)
    on_site = sum(1 for att in open_atts if att.id not in open_break_map and att.in_mode == "kiosk")
    online = max(0, checked_in - on_break - on_site)
    return {
        "total_employees": total,
        "checked_in_count": checked_in,
        "on_site_count": on_site + online,
        "kiosk_on_site_count": on_site,
        "online_count": online,
        "on_break_count": on_break,
        "checked_out_count": max(0, total - checked_in),
    }


def _get_department_counts(company):
    deps = (
        request.env["hr.department"]
        .with_context(allowed_company_ids=[company.id])
        .sudo()
        .search_read(
            domain=[("company_id", "=", company.id)],
            fields=["id", "name", "total_employee"],
            order="name asc, id asc",
        )
    )
    return [{"id": dep["id"], "name": dep["name"], "count": dep["total_employee"]} for dep in deps]


def _check_pin(company, employee, pin_code):
    if not company.attendance_kiosk_use_pin:
        return True, None
    expected = (employee.pin or "").strip()
    provided = ("" if pin_code in (False, None) else str(pin_code)).strip()
    if not expected:
        if not provided:
            return True, None
        return False, _("This employee does not have a PIN configured. Please contact HR.")
    if not provided:
        return False, _("Please enter your PIN code to confirm attendance.")
    if not hmac.compare_digest(expected, provided):
        return False, _("Incorrect PIN code. Please verify and try again.")
    return True, None


class HrAttendance(http.Controller):
    @staticmethod
    def _get_company(token):
        company = request.env['res.company'].sudo().search([('attendance_kiosk_key', '=', token)])
        return company

    @staticmethod
    def _get_user_attendance_data(employee):
        response = {}
        if employee:
            response = {
                'id': employee.id,
                'hours_today': float_round(employee.hours_today, precision_digits=2),
                'hours_previously_today': float_round(employee.hours_previously_today, precision_digits=2),
                'last_attendance_worked_hours': float_round(employee.last_attendance_worked_hours, precision_digits=2),
                'last_check_in': employee.last_check_in,
                'attendance_state': employee.attendance_state,
                'display_systray': employee.company_id.attendance_from_systray,
                'device_tracking_enabled': employee.company_id.attendance_device_tracking,
            }
        return response

    @staticmethod
    def _get_employee_info_response(employee):
        response = {}
        if employee:
            employee = employee.sudo()
            last_att = employee.last_attendance_id
            open_att = request.env["hr.attendance"].sudo().search(
                [("employee_id", "=", employee.id), ("check_out", "=", False)],
                order="check_in desc",
                limit=1,
            )
            has_ultra = _has_ultra_attendance()
            open_break = None
            break_minutes = 0.0
            net_worked_hours = float_round(employee.hours_today, precision_digits=2)
            active_work_mode = "office"
            policy_name = ""
            last_event_id = False
            last_verification_method = False
            if has_ultra:
                if open_att:
                    br_map = _get_open_break_map([open_att.id])
                    br = br_map.get(open_att.id)
                    if br:
                        open_break = {
                            "id": br.id,
                            "break_type": br.break_type,
                            "break_type_label": dict(br._fields["break_type"].selection).get(br.break_type, br.break_type),
                            "started_at": Datetime.to_string(br.started_at) if br.started_at else False,
                        }
                    break_minutes = float_round(open_att.ua_break_minutes or 0.0, precision_digits=1)
                    net_worked_hours = float_round(open_att.ua_net_worked_hours or employee.hours_today, precision_digits=2)
                    active_work_mode = open_att.ua_in_work_mode or "office"
                    policy_name = open_att.ua_policy_id.name if open_att.ua_policy_id else ""
                    last_event_id = open_att.ua_in_event_id.id if open_att.ua_in_event_id else False
                    last_verification_method = open_att.ua_in_verification_method or False
                elif last_att:
                    break_minutes = float_round(last_att.ua_break_minutes or 0.0, precision_digits=1)
                    active_work_mode = last_att.ua_out_work_mode or last_att.ua_in_work_mode or "office"
                    policy_name = last_att.ua_policy_id.name if last_att.ua_policy_id else ""
                    last_event_id = last_att.ua_out_event_id.id if last_att.ua_out_event_id else (
                        last_att.ua_in_event_id.id if last_att.ua_in_event_id else False
                    )
                    last_verification_method = last_att.ua_out_verification_method or last_att.ua_in_verification_method or False
                if not policy_name:
                    pol = request.env["ultra.attendance.policy"].with_company(employee.company_id).sudo().get_for_employee(
                        employee, Datetime.now()
                    )
                    if pol:
                        policy_name = pol.name

            is_checked_in = bool(open_att)
            if is_checked_in:
                if open_break:
                    presence_state = "on_break"
                elif open_att.in_mode == "kiosk":
                    presence_state = "on_site"
                else:
                    presence_state = "online"
            else:
                presence_state = "checked_out"

            recent_punch_seconds = None
            ref_dt = None
            if open_att and open_att.check_in:
                ref_dt = open_att.check_in
            elif last_att:
                ref_dt = last_att.check_out or last_att.check_in
            if ref_dt:
                recent_punch_seconds = max(0, int((Datetime.now() - ref_dt).total_seconds()))

            has_custom_photo, avatar_uri = _has_real_photo(employee.image_256)
            job_label = employee.job_title or (employee.job_id.name if employee.job_id else "") or ""
            dept_name = employee.department_id.name if employee.department_id else ""

            response = {
                **HrAttendance._get_user_attendance_data(employee),
                'attendance_state': 'checked_in' if is_checked_in else 'checked_out',
                'employee_name': employee.name,
                'display_name': employee.display_name,
                'initials': _compute_initials(employee.name),
                'has_custom_photo': has_custom_photo,
                'employee_avatar': avatar_uri if has_custom_photo else False,
                'employee_code': _format_employee_code(employee),
                'department_id': employee.department_id.id if employee.department_id else False,
                'department_name': dept_name or _("Unassigned"),
                'job_title': job_label,
                'work_email': employee.work_email or "",
                'active': bool(employee.active),
                'employment_status': _("Active") if employee.active else _("Inactive"),
                'presence_state': presence_state,
                'next_action': 'check_out' if is_checked_in else 'check_in',
                'total_overtime': float_round(employee.total_overtime, precision_digits=2),
                'kiosk_delay': employee.company_id.attendance_kiosk_delay * 1000,
                'attendance': {
                    'check_in': last_att.check_in,
                    'check_out': last_att.check_out,
                },
                'overtime_today': sum(request.env['hr.attendance.overtime.line'].sudo().search([
                    ('employee_id', '=', employee.id), ('date', '=', datetime.date.today())
                ]).mapped('duration')) or 0,
                'use_pin': bool(employee.company_id.attendance_kiosk_use_pin),
                'has_pin': bool((employee.pin or "").strip()),
                'display_overtime': bool(employee.company_id.hr_attendance_display_overtime),
                'device_tracking_enabled': bool(employee.company_id.attendance_device_tracking),
                'has_ultra_attendance': has_ultra,
                'open_break': open_break,
                'break_minutes_today': break_minutes,
                'net_worked_hours': net_worked_hours,
                'active_work_mode': active_work_mode,
                'policy_name': policy_name,
                'last_event_id': last_event_id,
                'last_verification_method': last_verification_method,
                'recent_punch_seconds': recent_punch_seconds,
            }
        return response

    @staticmethod
    def _get_geoip_response(mode, latitude=False, longitude=False, device_tracking_enabled=True,
                            verification_method=None, work_mode=None, device_id=False):
        response = {'mode': mode}
        if verification_method:
            response['verification_method'] = verification_method
        if work_mode:
            response['work_mode'] = work_mode
        if device_id:
            response['device_id'] = device_id

        if not device_tracking_enabled:
            return response
        try:
            location = request.env['base.geocoder']._get_localisation(latitude, longitude)
        except (UserError, RequestException):
            location = _("Unknown")

        response.update({
            'location': location,
            'latitude': latitude or request.geoip.location.latitude or False,
            'longitude': longitude or request.geoip.location.longitude or False,
            'ip_address': request.geoip.ip,
            'browser': request.httprequest.user_agent.browser,
        })

        return response

    @staticmethod
    def _get_active_company(request):
        cids = request.httprequest.cookies.get('cids')
        if cids:
            return int(cids.split("-")[0])

        return request.env.company

    @http.route('/hr_attendance/kiosk_mode_menu/<int:company_id>', auth='user', type='http')
    def kiosk_menu_item_action(self, company_id):
        if request.env.user.has_group("hr_attendance.group_hr_attendance_user"):
            if self.has_password():
                request.session.logout(keep_db=True)
            return request.redirect(request.env['res.company'].browse(company_id).attendance_kiosk_url)
        else:
            return request.not_found()

    @http.route('/hr_attendance/get_employees_without_badge', type='jsonrpc', auth='public')
    def get_employees_without_badge(self, token, name=None, limit=20):
        """Fetch only employees without a badge (barcode)."""
        company = self._get_company(token)
        if company:
            domain = Domain([('barcode', '=', False), ('company_id', '=', company.id)])
            if name:
                domain = Domain.AND([domain, [('name', 'ilike', name)]])
            employee_list = request.env['hr.employee'].sudo().search_read(
                domain,
                ['id', 'name'],
                limit=limit,
            )
            return {'status': 'success', 'employees': employee_list}
        return {}

    @http.route('/hr_attendance/set_badge', type='jsonrpc', auth='public')
    def set_badge(self, employee_id, badge, token):
        company = self._get_company(token)
        if company:
            employee = request.env['hr.employee'].browse(employee_id)
            if employee:
                employee.write({'barcode': badge})
                return {'status': 'success'}
        return {}

    @http.route('/hr_attendance/create_employee', type='jsonrpc', auth='public')
    def create_employee(self, name, token):
        company = self._get_company(token)
        if company:
            request.env["hr.employee"].create({
                "name": name,
                "company_id": company.id,
            })
            return True
        return False

    @http.route('/hr_attendance/kiosk_keepalive', auth='user', type='jsonrpc')
    def kiosk_keepalive(self):
        request.session.touch()
        return {}

    @http.route(["/hr_attendance/<token>"], type='http', auth='public', website=True, sitemap=True)
    def open_kiosk_mode(self, token, from_trial_mode=False, mode=None):
        company = self._get_company(token)
        if not company:
            return request.not_found()

        department_list = _get_department_counts(company)
        summary = _get_company_presence_summary(company)
        has_password = self.has_password()
        if not from_trial_mode and has_password:
            request.session.logout(keep_db=True)
        if (from_trial_mode or (not has_password and not request.env.user.is_public)):
            kiosk_mode = "settings"
        else:
            kiosk_mode = company.attendance_kiosk_mode
        initial_screen = mode if mode in ("settings", "rfid", "barcode", "manual") else ""
        version_info = exp_version()
        return request.render(
            'hr_attendance.public_kiosk_mode',
            {
                'kiosk_backend_info': {
                    'token': token,
                    'company_id': company.id,
                    'company_name': company.name,
                    'departments': department_list,
                    'kiosk_mode': kiosk_mode,
                    'initial_screen': initial_screen,
                    'from_trial_mode': bool(from_trial_mode),
                    'barcode_source': company.attendance_barcode_source,
                    'device_tracking_enabled': bool(company.attendance_device_tracking),
                    'use_pin': bool(company.attendance_kiosk_use_pin),
                    'kiosk_delay': company.attendance_kiosk_delay * 1000,
                    'has_ultra_attendance': _has_ultra_attendance(),
                    'devices': _get_public_devices(company),
                    'work_modes': _WORK_MODES_PUBLIC,
                    'summary': summary,
                    'lang': py_to_js_locale(company.partner_id.lang or company.env.lang),
                    'server_version_info': version_info.get('server_version_info'),
                },
            }
        )

    @http.route('/hr_attendance/kiosk_status', type="jsonrpc", auth="public")
    def kiosk_status(self, token):
        """Return live department counts, presence headcount, and registered device states."""
        company = self._get_company(token)
        if not company:
            return {'status': 'error', 'error_code': 'invalid_token', 'message': _("Invalid kiosk access token.")}
        return {
            'status': 'ok',
            'departments': _get_department_counts(company),
            'summary': _get_company_presence_summary(company),
            'devices': _get_public_devices(company),
            'use_pin': bool(company.attendance_kiosk_use_pin),
            'kiosk_delay': company.attendance_kiosk_delay * 1000,
            'has_ultra_attendance': _has_ultra_attendance(),
            'server_time': Datetime.to_string(Datetime.now()),
        }

    @http.route('/hr_attendance/identify_employee', type="jsonrpc", auth="public")
    def identify_employee(self, token, employee_id=None, identifier=None, method='manual'):
        """Identify an employee for Person Verification WITHOUT creating an attendance record."""
        company = self._get_company(token)
        if not company:
            return {
                'status': 'error',
                'error_code': 'invalid_token',
                'message': _("This kiosk link is invalid or has been revoked. Please contact an administrator."),
            }

        Employee = request.env['hr.employee'].sudo()
        EmployeeAll = Employee.with_context(active_test=False)

        if employee_id is not None:
            try:
                emp_id = int(employee_id)
            except (TypeError, ValueError):
                return {
                    'status': 'error',
                    'error_code': 'not_found',
                    'message': _("Invalid employee reference. Please select an employee from the directory."),
                }
            employee = EmployeeAll.search([('id', '=', emp_id), ('company_id', '=', company.id)], limit=1)
            if not employee:
                return {
                    'status': 'error',
                    'error_code': 'not_found',
                    'message': _("Employee record could not be found for this company."),
                }
            if not employee.active:
                return {
                    'status': 'error',
                    'error_code': 'inactive_employee',
                    'message': _("%(name)s is currently inactive and cannot record attendance. Please contact HR.", name=employee.name),
                    'employee': self._get_employee_info_response(employee),
                }
            return {
                'status': 'ok',
                'method': method,
                'employee': self._get_employee_info_response(employee),
            }

        code = (identifier or "").strip()
        if not code:
            return {
                'status': 'error',
                'error_code': 'empty_identifier',
                'message': _("No badge ID or RFID token was received. Please scan again or identify manually."),
            }

        def _search_matches(model_env):
            # 1. Exact badge/barcode match (standard RFID/barcode)
            matches = model_env.search([('barcode', '=', code), ('company_id', '=', company.id)])
            if matches:
                return matches
            # 2. Case-insensitive exact barcode match
            matches = model_env.search([('barcode', '=ilike', code), ('company_id', '=', company.id)])
            if matches:
                return matches
            # 3. Registered biometric/RFID device mapping (ultra_attendance)
            if "ultra.attendance.device.employee" in request.env:
                mappings = request.env["ultra.attendance.device.employee"].sudo().search([
                    ("company_id", "=", company.id),
                    ("active", "=", True),
                    ("device_employee_code", "=ilike", code),
                ])
                mapped_ids = mappings.mapped("employee_id").ids
                if mapped_ids:
                    matches = model_env.search([('id', 'in', mapped_ids), ('company_id', '=', company.id)])
                    if matches:
                        return matches
            # 4. Identification ID (National / Staff ID)
            matches = model_env.search([('identification_id', '=ilike', code), ('company_id', '=', company.id)])
            if matches:
                return matches
            # 5. Formatted EMP-0001 code
            m = _EMP_CODE_RE.match(code)
            if m:
                emp_num = int(m.group(1))
                matches = model_env.search([('id', '=', emp_num), ('company_id', '=', company.id)])
                if matches:
                    return matches
            return model_env.browse()

        active_matches = _search_matches(Employee)
        if len(active_matches) == 1:
            return {
                'status': 'ok',
                'method': method,
                'matched_code': code,
                'employee': self._get_employee_info_response(active_matches),
            }
        if len(active_matches) > 1:
            return {
                'status': 'error',
                'error_code': 'ambiguous',
                'message': _("Multiple employees match identifier '%(code)s'. Please identify manually or contact HR to assign a unique badge.", code=code),
            }

        inactive_matches = _search_matches(EmployeeAll)
        if inactive_matches:
            emp = inactive_matches[0]
            return {
                'status': 'error',
                'error_code': 'inactive_employee',
                'message': _("%(name)s (%(code)s) is marked inactive and cannot record attendance. Please contact HR.", name=emp.name, code=code),
                'employee': self._get_employee_info_response(emp),
            }

        return {
            'status': 'error',
            'error_code': 'not_found',
            'message': _("No employee matches Badge / Token '%(code)s'. Check your badge or select Identify Manually.", code=code),
            'scanned_code': code,
        }

    @http.route('/hr_attendance/kiosk_confirm_attendance', type="jsonrpc", auth="public")
    def kiosk_confirm_attendance(
        self,
        token,
        employee_id,
        expected_action=None,
        pin_code=False,
        method='kiosk',
        work_mode='office',
        device_id=False,
        latitude=False,
        longitude=False,
        idempotency_key=None,
    ):
        """Explicitly confirm and persist an attendance Check In or Check Out with duplicate protection."""
        company = self._get_company(token)
        if not company:
            return {
                'status': 'error',
                'error_code': 'invalid_token',
                'message': _("Invalid kiosk token. Please reload the kiosk terminal."),
            }

        try:
            emp_id = int(employee_id)
        except (TypeError, ValueError):
            return {
                'status': 'error',
                'error_code': 'not_found',
                'message': _("Missing or invalid employee record."),
            }

        employee = request.env['hr.employee'].sudo().with_context(active_test=False).search(
            [('id', '=', emp_id), ('company_id', '=', company.id)], limit=1
        )
        if not employee:
            return {
                'status': 'error',
                'error_code': 'not_found',
                'message': _("Employee record could not be found."),
            }
        if not employee.active:
            return {
                'status': 'error',
                'error_code': 'inactive_employee',
                'message': _("%(name)s is inactive and cannot record attendance.", name=employee.name),
                'employee': self._get_employee_info_response(employee),
            }

        # Idempotency guard against accidental double-clicks or network retries
        idem_cache_key = None
        if idempotency_key:
            idem_clean = str(idempotency_key).strip()[:128]
            if idem_clean:
                idem_cache_key = (request.env.cr.dbname, company.id, employee.id, idem_clean)
                prior_action = _prune_and_check_idempotency(idem_cache_key)
                if prior_action:
                    return {
                        'status': 'error',
                        'error_code': 'duplicate_attendance',
                        'message': _(
                            "This attendance confirmation was already recorded for %(name)s. No duplicate entry was created.",
                            name=employee.name,
                        ),
                        'employee': self._get_employee_info_response(employee),
                    }

        # PIN check (when company enforces kiosk PIN)
        pin_ok, pin_msg = _check_pin(company, employee, pin_code)
        if not pin_ok:
            return {
                'status': 'error',
                'error_code': 'invalid_pin',
                'message': pin_msg,
                'employee': self._get_employee_info_response(employee),
            }

        # Acquire per-employee transaction lock when ultra_attendance is installed
        try:
            if hasattr(employee, "_ua_lock_attendance"):
                employee._ua_lock_attendance()
        except ConcurrencyError:
            return {
                'status': 'error',
                'error_code': 'busy',
                'message': _("Another attendance update is currently processing for this employee. Please retry in a moment."),
                'employee': self._get_employee_info_response(employee),
            }

        employee.invalidate_recordset(["attendance_state", "last_attendance_id"])
        open_att = request.env["hr.attendance"].sudo().search(
            [("employee_id", "=", employee.id), ("check_out", "=", False)],
            order="check_in desc",
            limit=1,
        )
        actual_action = "check_out" if open_att else "check_in"

        if expected_action in ("check_in", "check_out") and expected_action != actual_action:
            if expected_action == "check_in":
                dup_msg = _("%(name)s is already checked in. No duplicate check-in was recorded.", name=employee.name)
            else:
                dup_msg = _("%(name)s is already checked out. No duplicate check-out was recorded.", name=employee.name)
            return {
                'status': 'error',
                'error_code': 'duplicate_attendance',
                'message': dup_msg,
                'employee': self._get_employee_info_response(employee),
            }

        # Map UI method to ultra_attendance verification_method
        method_map = {
            "rfid": "rfid",
            "barcode": "barcode",
            "pin": "pin",
            "manual": "pin" if company.attendance_kiosk_use_pin else "kiosk",
            "kiosk": "kiosk",
            "nfc": "nfc",
        }
        ver_method = method_map.get((method or "").lower(), "kiosk")
        closed_open_break = False

        try:
            # If checking out while on an open break, close the break cleanly first so net hours are accurate
            if open_att and "ultra.attendance.break" in request.env:
                open_breaks = request.env["ultra.attendance.break"].sudo().search([
                    ("attendance_id", "=", open_att.id), ("state", "=", "open"),
                ])
                if open_breaks:
                    open_breaks.sudo().action_end()
                    closed_open_break = True

            geo_info = self._get_geoip_response(
                'kiosk',
                latitude=latitude,
                longitude=longitude,
                device_tracking_enabled=company.attendance_device_tracking,
                verification_method=ver_method,
                work_mode=work_mode or 'office',
                device_id=device_id or False,
            )
            employee.sudo()._attendance_action_change(geo_info)
        except ConcurrencyError:
            return {
                'status': 'error',
                'error_code': 'busy',
                'message': _("Concurrent attendance request detected. Please try again."),
                'employee': self._get_employee_info_response(employee),
            }
        except (UserError, AccessError, ValidationError) as err:
            return {
                'status': 'error',
                'error_code': 'policy_blocked',
                'message': str(err),
                'employee': self._get_employee_info_response(employee),
            }

        if idem_cache_key:
            _store_idempotency(idem_cache_key, actual_action)

        employee.invalidate_recordset(["attendance_state", "last_attendance_id", "hours_today"])
        refreshed = self._get_employee_info_response(employee)
        return {
            'status': 'ok',
            'recorded_action': actual_action,
            'recorded_at': Datetime.to_string(Datetime.now()),
            'verification_method': ver_method,
            'work_mode': work_mode or 'office',
            'closed_open_break': closed_open_break,
            'employee': refreshed,
            'summary': _get_company_presence_summary(company),
        }

    @http.route('/hr_attendance/kiosk_toggle_break', type="jsonrpc", auth="public")
    def kiosk_toggle_break(self, token, employee_id, action='start', break_type='rest', pin_code=False):
        """Start or end an ultra.attendance.break session directly from Person Verification."""
        company = self._get_company(token)
        if not company:
            return {'status': 'error', 'error_code': 'invalid_token', 'message': _("Invalid kiosk token.")}
        if "ultra.attendance.break" not in request.env:
            return {'status': 'error', 'error_code': 'unsupported', 'message': _("Break tracking is not enabled on this server.")}
        employee = request.env["hr.employee"].sudo().search(
            [("id", "=", int(employee_id)), ("company_id", "=", company.id), ("active", "=", True)], limit=1
        )
        if not employee:
            return {'status': 'error', 'error_code': 'not_found', 'message': _("Active employee not found.")}

        pin_ok, pin_msg = _check_pin(company, employee, pin_code)
        if not pin_ok:
            return {'status': 'error', 'error_code': 'invalid_pin', 'message': pin_msg, 'employee': self._get_employee_info_response(employee)}

        BreakModel = request.env["ultra.attendance.break"].sudo()
        try:
            if action == "start":
                if break_type not in ("meal", "rest", "personal", "other"):
                    break_type = "rest"
                BreakModel._start_for_employee(employee, break_type=break_type, source="kiosk")
                break_action = "break_started"
            elif action == "end":
                open_att = request.env["hr.attendance"].sudo().search(
                    [("employee_id", "=", employee.id), ("check_out", "=", False)],
                    order="check_in desc", limit=1,
                )
                open_break = BreakModel.search(
                    [("attendance_id", "=", open_att.id), ("state", "=", "open")], limit=1
                ) if open_att else BreakModel.browse()
                if not open_break:
                    return {
                        'status': 'error',
                        'error_code': 'duplicate_attendance',
                        'message': _("No open break session found for %(name)s.", name=employee.name),
                        'employee': self._get_employee_info_response(employee),
                    }
                open_break.sudo().action_end()
                break_action = "break_ended"
            else:
                return {'status': 'error', 'error_code': 'invalid_action', 'message': _("Unsupported break action.")}
        except (ConcurrencyError, UserError, AccessError, ValidationError) as err:
            return {
                'status': 'error',
                'error_code': 'policy_blocked',
                'message': str(err),
                'employee': self._get_employee_info_response(employee),
            }

        return {
            'status': 'ok',
            'recorded_action': break_action,
            'recorded_at': Datetime.to_string(Datetime.now()),
            'employee': self._get_employee_info_response(employee),
            'summary': _get_company_presence_summary(company),
        }

    @http.route('/hr_attendance/attendance_employee_data', type="jsonrpc", auth="public")
    def employee_attendance_data(self, token, employee_id):
        company = self._get_company(token)
        if company:
            employee = request.env['hr.employee'].sudo().browse(employee_id)
            if employee.company_id == company:
                return self._get_employee_info_response(employee)
        return {}

    def scan_barcode(self, token, barcode):
        return self.scan_barcode_with_geolocation(token, barcode)

    @http.route('/hr_attendance/attendance_barcode_scanned', type="jsonrpc", auth="public")
    def scan_barcode_with_geolocation(self, token, barcode, latitude=False, longitude=False):
        """Legacy endpoint preserved for API backwards compatibility and automated tests."""
        company = self._get_company(token)
        if company:
            employee = request.env['hr.employee'].sudo().search([('barcode', '=', barcode), ('company_id', '=', company.id)], limit=1)
            if employee:
                employee._attendance_action_change(
                    self._get_geoip_response(
                        'kiosk',
                        latitude=latitude,
                        longitude=longitude,
                        device_tracking_enabled=company.attendance_device_tracking,
                        verification_method='barcode',
                    )
                )
                return self._get_employee_info_response(employee)
        return {}

    @http.route('/hr_attendance/manual_selection', type="jsonrpc", auth="public")
    def manual_selection(self, token, employee_id, pin_code, latitude=False, longitude=False):
        """Legacy endpoint preserved for API backwards compatibility and automated tests."""
        company = self._get_company(token)
        if company:
            employee = request.env['hr.employee'].sudo().browse(employee_id)
            if employee.company_id == company and ((not company.attendance_kiosk_use_pin) or (employee.pin == pin_code)):
                employee.sudo()._attendance_action_change(
                    self._get_geoip_response(
                        'kiosk',
                        latitude=latitude,
                        longitude=longitude,
                        device_tracking_enabled=company.attendance_device_tracking,
                        verification_method='pin' if company.attendance_kiosk_use_pin else 'kiosk',
                    )
                )
                return self._get_employee_info_response(employee)
        return {}

    @http.route('/hr_attendance/employees_infos', type="jsonrpc", auth="public")
    def employees_infos(self, token, limit, offset, domain, search_query=None, status_filter=None):
        for condition in domain:
            if not isinstance(condition, (list, tuple)) or len(condition) != 3:
                continue
            field_name, operator, _value = condition  # Force '&' implicit syntax
            if field_name not in ('name', 'department_id') or operator not in ('=', 'ilike'):
                raise UserError(_(
                    "Invalid domain, use 'name' and/or 'department_id' fields "
                    "with '=' and/or 'ilike' operators.",
                ))

        company = self._get_company(token)
        if not company:
            return []

        base_domain = Domain(domain) & Domain('company_id', '=', company.id) & Domain('active', '=', True)

        q = (search_query or "").strip()
        if q:
            or_terms = [
                Domain('name', 'ilike', q),
                Domain('barcode', 'ilike', q),
                Domain('work_email', 'ilike', q),
                Domain('job_title', 'ilike', q),
                Domain('identification_id', 'ilike', q),
                Domain('department_id.name', 'ilike', q),
            ]
            m = _EMP_CODE_RE.match(q)
            if m:
                or_terms.append(Domain('id', '=', int(m.group(1))))
            elif q.isdigit():
                or_terms.append(Domain('id', '=', int(q)))
            search_dom = or_terms[0]
            for term in or_terms[1:]:
                search_dom = search_dom | term
            base_domain = base_domain & search_dom

        Employee = request.env['hr.employee'].sudo()

        if status_filter in ('on_site', 'on_break', 'checked_out'):
            all_candidates = Employee.search(base_domain, order="name, id")
            open_atts = request.env["hr.attendance"].sudo().search(
                [("employee_id", "in", all_candidates.ids), ("check_out", "=", False)]
            ) if all_candidates else request.env["hr.attendance"].sudo()
            open_by_emp = {att.employee_id.id: att for att in open_atts}
            open_break_map = _get_open_break_map(open_atts.ids)
            filtered_ids = []
            for emp in all_candidates:
                att = open_by_emp.get(emp.id)
                if status_filter == 'on_break' and att and att.id in open_break_map:
                    filtered_ids.append(emp.id)
                elif status_filter == 'on_site' and att and att.id not in open_break_map:
                    filtered_ids.append(emp.id)
                elif status_filter == 'checked_out' and not att:
                    filtered_ids.append(emp.id)
            total_len = len(filtered_ids)
            page_ids = filtered_ids[offset:offset + limit]
            employees = Employee.browse(page_ids)
        else:
            total_len = Employee.search_count(base_domain)
            employees = Employee.search(base_domain, limit=limit, offset=offset, order="name, id")
            open_atts = request.env["hr.attendance"].sudo().search(
                [("employee_id", "in", employees.ids), ("check_out", "=", False)]
            ) if employees else request.env["hr.attendance"].sudo()
            open_by_emp = {att.employee_id.id: att for att in open_atts}
            open_break_map = _get_open_break_map(open_atts.ids)

        employees_data = []
        for employee in employees:
            open_att = open_by_emp.get(employee.id)
            has_break = bool(open_att and open_att.id in open_break_map)
            if open_att:
                if has_break:
                    presence_state = "on_break"
                elif open_att.in_mode == "kiosk":
                    presence_state = "on_site"
                else:
                    presence_state = "online"
            else:
                presence_state = "checked_out"
            has_custom_photo, photo_uri = _has_real_photo(employee.image_128)
            job_label = employee.job_title or (employee.job_id.name if employee.job_id else "") or ""
            employees_data.append({
                'id': employee.id,
                'display_name': employee.display_name,
                'initials': _compute_initials(employee.display_name),
                'has_custom_photo': has_custom_photo,
                'job_id': employee.job_id.name or False,
                'job_title': job_label,
                'department_id': employee.department_id.id if employee.department_id else False,
                'department_name': employee.department_id.name if employee.department_id else "",
                'employee_code': _format_employee_code(employee),
                'avatar': photo_uri if has_custom_photo else image_data_uri(employee.avatar_128),
                'status': 'checked_in' if open_att else 'checked_out',
                'presence_state': presence_state,
                'mode': open_att.in_mode if open_att else employee.last_attendance_id.in_mode,
                'last_check_in': Datetime.to_string(open_att.check_in) if open_att and open_att.check_in else False,
                'active': bool(employee.active),
            })

        return {
            'records': employees_data,
            'length': total_len,
            'departments': _get_department_counts(company),
            'summary': _get_company_presence_summary(company),
        }

    @http.route('/hr_attendance/systray_check_in_out', type="jsonrpc", auth="user")
    def systray_attendance(self, latitude=False, longitude=False):
        employee = request.env.user.with_company(self._get_active_company(request)).employee_id
        geo_ip_response = self._get_geoip_response(mode='systray',
                                                  latitude=latitude,
                                                  longitude=longitude,
                                                  device_tracking_enabled=employee.company_id.attendance_device_tracking)
        employee._attendance_action_change(geo_ip_response)
        return self._get_employee_info_response(employee)

    @http.route('/hr_attendance/attendance_user_data', type="jsonrpc", auth="user", readonly=True)
    def user_attendance_data(self):
        employee = request.env.user.with_company(self._get_active_company(request)).employee_id
        return self._get_user_attendance_data(employee)

    def has_password(self):
        request.env.cr.execute(
            SQL('''
                SELECT COUNT(password)
                  FROM res_users
                 WHERE id=%(user_id)s
                   AND password IS NOT NULL
                 LIMIT 1
                ''', user_id=request.env.user.id))
        return bool(request.env.cr.fetchone()[0])

    @http.route('/hr_attendance/set_settings', type="jsonrpc", auth="public")
    def set_attendance_settings(self, token, mode):
        company = self._get_company(token)
        if company and mode in ('barcode', 'manual', 'barcode_manual'):
            if not request.env.user.is_public and request.env.user.has_group("hr_attendance.group_hr_attendance_manager"):
                company.sudo().attendance_kiosk_mode = mode
            elif not request.env.user.is_public:
                try:
                    request.env.user.company_id.attendance_kiosk_mode = mode
                except AccessError:
                    pass
            return {'status': 'ok', 'mode': mode}
        return {'status': 'error'}
