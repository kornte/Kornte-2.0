# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Passkeys Portal',
 'version': '1.0',
 'summary': 'Passkeys for portal users',
 'description': '\n'
                'The implementation of Passkeys using the webauthn protocol.\n'
                '===========================================================\n'
                '\n'
                'Passkeys are a secure alternative to a username and a password.\n'
                'When a user logs in with a Passkey, MFA will not be required.\n',
 'category': 'Hidden/Tools',
 'depends': ['auth_passkey', 'portal'],
 'data': ['views/templates.xml'],
 'assets': {'web.assets_frontend': ['auth_passkey_portal/static/src/**'],
            'web.assets_tests': ['auth_passkey_portal/static/tests/tours/*.js']},
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'auto_install': True}
