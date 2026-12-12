# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Base import',
 'description': '\n'
                'New extensible file import for Kornte\n'
                '======================================\n'
                '\n'
                "Re-implement Kornte's file import system:\n"
                '\n'
                '* Server side, the previous system forces most of the logic into the\n'
                '  client which duplicates the effort (between clients), makes the\n'
                '  import system much harder to use without a client (direct RPC or\n'
                '  other forms of automation) and makes knowledge about the\n'
                '  import/export system much harder to gather as it is spread over\n'
                '  3+ different projects.\n'
                '\n'
                '* In a more extensible manner, so users and partners can build their\n'
                '  own front-end to import from other file formats (e.g. OpenDocument\n'
                '  files) which may be simpler to handle in their work flow or from\n'
                '  their data production sources.\n'
                '\n'
                '* In a module, so that administrators and users of Kornte who do not\n'
                '  need or want an online import can avoid it being available to users.\n',
 'depends': ['web'],
 'version': '1.0',
 'category': 'Hidden/Tools',
 'installable': True,
 'auto_install': True,
 'data': ['security/base_import_security.xml', 'security/ir.model.access.csv'],
 'assets': {'web.assets_backend': ['base_import/static/src/**/*.scss',
                                   'base_import/static/src/**/*.js',
                                   'base_import/static/src/**/*.xml'],
            'web.assets_unit_tests': ['base_import/static/tests/**/*.test.js']},
 'author': 'Kornte Team',
 'license': 'LGPL-3'}
