# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Transifex integration',
 'version': '2.0.1.0',
 'summary': 'Add a link to edit a translation in Transifex',
 'category': 'Hidden/Tools',
 'description': '\n'
                'Transifex integration\n'
                '=====================\n'
                'This module will add a link to the Transifex project in the translation view.\n'
                'The purpose of this module is to speed up translations of the main modules.\n'
                '\n'
                'To work, Kornte uses Transifex configuration files `.tx/config` to detect the\n'
                'project source. Custom modules will not be translated (as not published on\n'
                'the main Transifex project).\n'
                '\n'
                'The language the user tries to translate must be activated on the Transifex\n'
                'project.\n'
                '        ',
 'data': ['data/transifex_data.xml', 'views/code_translation_views.xml', 'security/ir.model.access.csv'],
 'assets': {'web.assets_backend': ['transifex/static/src/views/fields/translation_dialog.xml',
                                   'transifex/static/src/views/*.js',
                                   'transifex/static/src/views/*.xml']},
 'depends': ['base', 'web'],
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': ''}
