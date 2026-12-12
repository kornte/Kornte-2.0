# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Resource Mail',
 'version': '2.0.1.0',
 'category': 'Hidden',
 'description': 'Integrate features developped in Mail in use case involving resources instead of users',
 'depends': ['resource', 'mail'],
 'auto_install': True,
 'assets': {'web.assets_backend': ['resource_mail/static/src/**/*'],
            'web.assets_unit_tests': ['resource_mail/static/tests/**/*']},
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': ''}
