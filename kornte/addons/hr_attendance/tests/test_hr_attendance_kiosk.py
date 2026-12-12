# Part of Odoo. See LICENSE file for full copyright and licensing details.
import json

from kornte.tests.common import tagged, HttpCase
from unittest.mock import patch
from kornte.http import Request


@tagged('post_install', '-at_install', 'hr_attendance_overtime')
class TestHrAttendanceKiosk(HttpCase):
    """ Tests for kiosk """

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company_A = cls.env['res.company'].create({'name': 'company_A'})
        cls.company_B = cls.env['res.company'].create({'name': 'company_B'})

        cls.department_A = cls.env['hr.department'].create({'name': 'department_A', 'company_id': cls.company_B.id})

        cls.employee_A = cls.env['hr.employee'].create({
            'name': 'employee_A',
             'company_id': cls.company_B.id,
             'department_id': cls.department_A.id,
        })
        cls.employee_B = cls.env['hr.employee'].create({
            'name': 'employee_B',
            'company_id': cls.company_A.id,
            'department_id': cls.department_A.id,
        })

    def test_employee_count_kiosk(self):
        # the mock need to return a None value which can be converted into a Reponse object
        with patch.object(Request, "render", return_value=None) as render:
            self.url_open(self.company_B.attendance_kiosk_url)

        render.assert_called_once()
        _template, kiosk_info = render.call_args[0]
        kiosk_info = kiosk_info['kiosk_backend_info']
        self.assertEqual(kiosk_info['company_name'], 'company_B')
        self.assertEqual(kiosk_info['departments'][0]['count'], 1)

    def test_employee_infos_on_kiosk(self):
        with patch.object(Request, "render", return_value=None) as render:
            self.url_open(self.company_B.attendance_kiosk_url)
        _template, kiosk_info = render.call_args[0]

        kiosk_info = kiosk_info['kiosk_backend_info']
        token = kiosk_info.get('token')
        domain = ['&', ('department_id', '=', self.department_A.id), ('name', 'ilike', 'employee')]

        # search the employee with department
        response = self.url_open(
            url='/hr_attendance/employees_infos',
            data=json.dumps({
                'params': {
                    'token': token,
                    'limit': 10,
                    'offset': 0,
                    'domain': domain,
                }
            }),
            headers={'Content-Type': 'application/json'},
        )
        result = json.loads(response.content).get('result')
        self.assertTrue(result['records'])

    def _rpc(self, path, params):
        resp = self.url_open(
            url=path,
            data=json.dumps({'jsonrpc': '2.0', 'method': 'call', 'params': params, 'id': 1}),
            headers={'Content-Type': 'application/json'},
        )
        return json.loads(resp.content).get('result')

    def test_kornte_identify_and_confirm_workflow(self):
        """Identify MUST NOT auto-punch; confirm enforces expected_action, idempotency, PIN, and inactive checks."""
        emp = self.env['hr.employee'].create({
            'name': 'Mary Wanjiku',
            'company_id': self.company_B.id,
            'department_id': self.department_A.id,
            'barcode': 'RFID-MW-0099',
            'pin': '4321',
            'job_title': 'Administrator',
        })
        inactive_emp = self.env['hr.employee'].create({
            'name': 'Archived Staff',
            'company_id': self.company_B.id,
            'barcode': 'RFID-ARCH-01',
            'active': False,
        })
        token = self.company_B.attendance_kiosk_key

        # Configure flexible 24/7 policy for test determinism (passes on weekends/any hour)
        if 'ultra.attendance.policy' in self.env:
            self.env['ultra.attendance.policy'].sudo().create({
                'name': 'Kiosk Test Open Policy',
                'company_id': self.company_B.id,
                'sequence': 1,
                'require_schedule': False,
                'enforce_shift_window': False,
                'require_geofence': False,
                'require_registered_device': False,
                'early_checkout_mode': 'allow',
                'restrict_early_clock_in': False,
            })

        # 1. Identify by barcode does NOT create an attendance row
        before_cnt = self.env['hr.attendance'].search_count([('employee_id', '=', emp.id)])
        res = self._rpc('/hr_attendance/identify_employee', {'token': token, 'identifier': 'rfid-mw-0099', 'method': 'rfid'})
        self.assertEqual(res['status'], 'ok')
        self.assertEqual(res['employee']['id'], emp.id)
        self.assertEqual(res['employee']['next_action'], 'check_in')
        self.assertEqual(self.env['hr.attendance'].search_count([('employee_id', '=', emp.id)]), before_cnt)

        # 2. Identify unknown / empty / inactive returns explicit error_codes
        bad = self._rpc('/hr_attendance/identify_employee', {'token': token, 'identifier': 'NO-SUCH-TAG', 'method': 'rfid'})
        self.assertEqual(bad['error_code'], 'not_found')
        empty = self._rpc('/hr_attendance/identify_employee', {'token': token, 'identifier': '   ', 'method': 'rfid'})
        self.assertEqual(empty['error_code'], 'empty_identifier')
        inact = self._rpc('/hr_attendance/identify_employee', {'token': token, 'identifier': 'RFID-ARCH-01', 'method': 'rfid'})
        self.assertEqual(inact['error_code'], 'inactive_employee')
        self.assertEqual(inact['employee']['id'], inactive_emp.id)

        # 3. Confirm Check In with idempotency key & work_mode
        conf_in = self._rpc('/hr_attendance/kiosk_confirm_attendance', {
            'token': token,
            'employee_id': emp.id,
            'expected_action': 'check_in',
            'method': 'rfid',
            'work_mode': 'office',
            'idempotency_key': 'test-idem-key-001',
        })
        self.assertEqual(conf_in['status'], 'ok', msg=f"conf_in={conf_in}")
        self.assertEqual(conf_in['recorded_action'], 'check_in')
        self.assertEqual(conf_in['employee']['attendance_state'], 'checked_in')
        self.assertEqual(self.env['hr.attendance'].search_count([('employee_id', '=', emp.id)]), before_cnt + 1)

        # 4. Duplicate Check In replay (same idempotency key) & stale expected_action both blocked
        dup1 = self._rpc('/hr_attendance/kiosk_confirm_attendance', {
            'token': token,
            'employee_id': emp.id,
            'expected_action': 'check_in',
            'method': 'rfid',
            'idempotency_key': 'test-idem-key-001',
        })
        self.assertEqual(dup1['error_code'], 'duplicate_attendance')
        dup2 = self._rpc('/hr_attendance/kiosk_confirm_attendance', {
            'token': token,
            'employee_id': emp.id,
            'expected_action': 'check_in',
            'method': 'rfid',
            'idempotency_key': 'test-idem-key-002',
        })
        self.assertEqual(dup2['error_code'], 'duplicate_attendance')
        self.assertEqual(self.env['hr.attendance'].search_count([('employee_id', '=', emp.id)]), before_cnt + 1)

        # 5. Break start/end when ultra_attendance is installed
        if 'ultra.attendance.break' in self.env:
            br_start = self._rpc('/hr_attendance/kiosk_toggle_break', {
                'token': token, 'employee_id': emp.id, 'action': 'start', 'break_type': 'rest',
            })
            self.assertEqual(br_start['status'], 'ok')
            self.assertEqual(br_start['employee']['presence_state'], 'on_break')
            br_end = self._rpc('/hr_attendance/kiosk_toggle_break', {
                'token': token, 'employee_id': emp.id, 'action': 'end',
            })
            self.assertEqual(br_end['status'], 'ok')
            self.assertEqual(br_end['employee']['presence_state'], 'on_site')

        # 6. PIN enforcement on check out
        self.company_B.attendance_kiosk_use_pin = True
        bad_pin = self._rpc('/hr_attendance/kiosk_confirm_attendance', {
            'token': token,
            'employee_id': emp.id,
            'expected_action': 'check_out',
            'pin_code': '9999',
            'method': 'manual',
            'idempotency_key': 'test-idem-key-003',
        })
        self.assertEqual(bad_pin['error_code'], 'invalid_pin')

        conf_out = self._rpc('/hr_attendance/kiosk_confirm_attendance', {
            'token': token,
            'employee_id': emp.id,
            'expected_action': 'check_out',
            'pin_code': '4321',
            'method': 'manual',
            'idempotency_key': 'test-idem-key-004',
        })
        self.assertEqual(conf_out['status'], 'ok')
        self.assertEqual(conf_out['recorded_action'], 'check_out')
        self.assertEqual(conf_out['employee']['attendance_state'], 'checked_out')

        # 7. Check ultra_attendance verification method sync
        if 'ua_in_verification_method' in self.env['hr.attendance']._fields:
            att = self.env['hr.attendance'].search([('employee_id', '=', emp.id)], order='id desc', limit=1)
            self.assertEqual(att.ua_in_verification_method, 'rfid')
            self.assertEqual(att.ua_out_verification_method, 'pin')
            self.assertEqual(att.ua_in_work_mode, 'office')

        # 8. Live status & search_query by barcode
        status_res = self._rpc('/hr_attendance/kiosk_status', {'token': token})
        self.assertEqual(status_res['status'], 'ok')
        self.assertGreaterEqual(status_res['summary']['total_employees'], 2)
        search_res = self._rpc('/hr_attendance/employees_infos', {
            'token': token, 'limit': 10, 'offset': 0, 'domain': [], 'search_query': 'RFID-MW-0099',
        })
        self.assertEqual(len(search_res['records']), 1)
        self.assertEqual(search_res['records'][0]['id'], emp.id)

