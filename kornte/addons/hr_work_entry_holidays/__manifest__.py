# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Time Off in Payslips',
 'version': '2.0.1.0',
 'category': 'Human Resources/Payroll',
 'sequence': 95,
 'summary': 'Manage Time Off in Payslips',
 'description': '\n'
                'Manage Time Off in Payslips\n'
                '============================\n'
                '\n'
                'This application allows you to integrate time off in payslips.\n'
                '    ',
 'depends': ['hr_holidays', 'hr_work_entry'],
 'data': ['data/hr_leave_type_data.xml', 'views/hr_leave_views.xml', 'views/hr_leave_type_views.xml'],
 'demo': ['data/hr_payroll_holidays_demo.xml'],
 'installable': True,
 'auto_install': True,
 'post_init_hook': '_validate_existing_work_entry',
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': ''}
