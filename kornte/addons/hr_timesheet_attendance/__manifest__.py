# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Timesheets/attendances reporting',
 'description': '\n    Module linking the attendance module to the timesheet app.\n    ',
 'category': 'Human Resources/Attendances',
 'version': '2.0.1.1',
 'depends': ['hr_timesheet', 'hr_attendance'],
 'data': ['security/ir.model.access.csv',
          'security/hr_timesheet_attendance_report_security.xml',
          'report/hr_timesheet_attendance_report_view.xml'],
 'auto_install': True,
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': ''}
