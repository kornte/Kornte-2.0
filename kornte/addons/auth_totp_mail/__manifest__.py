# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': '2FA Invite mail',
 'description': '\n'
                '2FA Invite mail\n'
                '===============\n'
                'Allow the users to invite another user to use Two-Factor authentication\n'
                'by sending an email to the target user. This email redirects them to:\n'
                '- the users security settings if the user is internal.\n'
                '- the portal security settings page if the user is not internal.\n'
                '    ',
 'depends': ['auth_totp', 'mail'],
 'category': 'Extra Tools',
 'auto_install': True,
 'data': ['data/ir_action_data.xml',
          'data/mail_template_data.xml',
          'data/security_notifications_template.xml',
          'views/res_config_settings_views.xml',
          'views/res_users_views.xml',
          'views/templates.xml'],
 'assets': {'web.assets_tests': ['auth_totp_mail/static/tests/**/*']},
 'author': 'Kornte Team',
 'license': 'LGPL-3'}
