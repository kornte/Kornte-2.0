# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Two-Factor Authentication (TOTP)',
 'description': '\n'
                'Two-Factor Authentication (TOTP)\n'
                '================================\n'
                'Allows users to configure two-factor authentication on their user account\n'
                'for extra security, using time-based one-time passwords (TOTP).\n'
                '\n'
                'Once enabled, the user will need to enter a 6-digit code as provided\n'
                'by their authenticator app before being granted access to the system.\n'
                'All popular authenticator apps are supported.\n'
                '\n'
                'Note: logically, two-factor prevents password-based RPC access for users\n'
                'where it is enabled. In order to be able to execute RPC scripts, the user\n'
                'can setup API keys to replace their main password.\n'
                '    ',
 'depends': ['web'],
 'category': 'Extra Tools',
 'auto_install': True,
 'data': ['security/security.xml',
          'security/ir.model.access.csv',
          'data/ir_action_data.xml',
          'views/res_users_views.xml',
          'views/templates.xml',
          'wizard/auth_totp_wizard_views.xml'],
 'assets': {'web.assets_backend': ['auth_totp/static/src/**/*'], 'web.assets_tests': ['auth_totp/static/tests/**/*']},
 'author': 'Kornte Team',
 'license': 'LGPL-3'}
