# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Automation Rules',
 'version': '2.0.1.0',
 'category': 'Sales/Sales',
 'description': '\n'
                'This module allows to implement automation rules for any object.\n'
                '================================================================\n'
                '\n'
                'Use automation rules to automatically trigger actions for various screens.\n'
                '\n'
                '**Example:** A lead created by a specific user may be automatically set to a specific\n'
                'Sales Team, or an opportunity which still has status pending after 14 days might\n'
                'trigger an automatic reminder email.\n'
                '    ',
 'depends': ['base', 'digest', 'resource', 'mail', 'sms'],
 'data': ['security/ir.model.access.csv',
          'data/base_automation_data.xml',
          'data/digest_data.xml',
          'views/base_automation_views.xml',
          'views/ir_actions_server_views.xml'],
 'assets': {'web.assets_backend': ['base_automation/static/src/**/*'],
            'web.assets_unit_tests': ['base_automation/static/tests/**/*']},
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': ''}
