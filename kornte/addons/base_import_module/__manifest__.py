# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Base import module',
 'description': '\n'
                'Import a custom data module\n'
                '===========================\n'
                '\n'
                'This module allows authorized users to import a custom data module (.xml files and static assests)\n'
                'for customization purpose.\n',
 'category': 'Hidden/Tools',
 'depends': ['web'],
 'installable': True,
 'auto_install': True,
 'data': ['security/ir.model.access.csv', 'views/base_import_module_view.xml', 'views/ir_module_views.xml'],
 'assets': {'web.assets_backend': ['base_import_module/static/src/**/*']},
 'author': 'Kornte Team',
 'license': 'LGPL-3'}
