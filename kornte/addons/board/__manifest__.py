# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Dashboards',
 'version': '2.0.1.0',
 'category': 'Productivity',
 'sequence': 225,
 'summary': 'Build your own dashboards',
 'description': '\n'
                'Lets the user create a custom dashboard.\n'
                '========================================\n'
                '\n'
                'Allows users to create custom dashboard.\n'
                '    ',
 'depends': ['spreadsheet_dashboard'],
 'data': ['security/ir.model.access.csv', 'views/board_views.xml'],
 'assets': {'web.assets_backend': ['board/static/src/**/*.scss',
                                   'board/static/src/**/*.js',
                                   'board/static/src/**/*.xml'],
            'web.assets_unit_tests': ['board/static/tests/**/*.test.js']},
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': ''}
