# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Timesheet when on Time Off',
 'version': '2.0.1.0',
 'category': 'Human Resources',
 'summary': 'Schedule timesheet when on time off',
 'description': '\n'
                'Bridge module to integrate leaves in timesheet\n'
                '================================================\n'
                '\n'
                'This module allows to automatically log timesheets when employees are\n'
                'on leaves. Project and task can be configured company-wide.\n'
                '    ',
 'depends': ['hr_timesheet', 'hr_holidays'],
 'data': ['views/res_config_settings_views.xml', 'views/project_task_views.xml', 'security/ir.model.access.csv'],
 'demo': ['data/holiday_timesheets_demo.xml'],
 'installable': True,
 'auto_install': True,
 'post_init_hook': 'post_init',
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': ''}
