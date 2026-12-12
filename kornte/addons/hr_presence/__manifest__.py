# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Employee Presence Control',
 'version': '2.0.1.0',
 'category': 'Human Resources',
 'description': '\n'
                'Control Employees Presence\n'
                '==========================\n'
                '\n'
                'Based on:\n'
                '    * The IP Address\n'
                "    * The User's Session\n"
                '    * The Sent Emails\n'
                '\n'
                'Allows to contact directly the employee in case of unjustified absence.\n'
                '    ',
 'depends': ['hr', 'hr_holidays', 'sms'],
 'data': ['security/sms_security.xml',
          'security/ir.model.access.csv',
          'views/hr_employee_views.xml',
          'data/mail_template_data.xml',
          'data/sms_data.xml',
          'data/ir_cron.xml'],
 'installable': True,
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'assets': {'web.assets_backend': ['hr_presence/static/src/**/*']},
 'website': ''}
