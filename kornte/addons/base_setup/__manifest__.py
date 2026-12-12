# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Initial Setup Tools',
 'version': '2.0.1.0.1',
 'category': 'Hidden',
 'description': '\n'
                'This module helps to configure the system at the installation of a new database.\n'
                '================================================================================\n'
                '\n'
                'Shows you a list of applications features to install from.\n'
                '\n'
                '    ',
 'depends': ['base', 'web'],
 'data': ['data/base_setup_data.xml', 'views/res_config_settings_views.xml', 'views/res_partner_views.xml'],
 'assets': {'web.assets_backend': ['base_setup/static/src/views/**/*']},
 'auto_install': True,
 'installable': True,
 'author': 'Kornte Team',
 'license': 'LGPL-3'}
