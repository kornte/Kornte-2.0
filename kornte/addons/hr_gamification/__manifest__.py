# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'HR Gamification',
 'version': '2.0.1.0',
 'category': 'Human Resources',
 'depends': ['gamification', 'hr'],
 'description': 'Use the HR resources for the gamification process.\n'
                '\n'
                'The HR officer can now manage challenges and badges.\n'
                'This allow the user to send badges to employees instead of simple users.\n'
                'Badge received are displayed on the user profile.\n',
 'data': ['security/gamification_security.xml',
          'security/ir.model.access.csv',
          'wizard/gamification_badge_user_wizard_views.xml',
          'views/gamification_views.xml',
          'views/hr_employee_views.xml'],
 'auto_install': True,
 'assets': {'web.assets_backend': ['hr_gamification/static/src/**/*']},
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': ''}
