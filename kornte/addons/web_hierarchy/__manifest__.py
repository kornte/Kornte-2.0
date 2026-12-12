# Part of Kornte. See LICENSE file for full copyright and licensing details.
{'name': 'Web Hierarchy',
 'category': 'Hidden',
 'version': '1.0',
 'description': '\n'
                'Kornte Web Hierarchy view\n'
                '=========================\n'
                '\n'
                'This module adds a new view called to be able to define a view to display\n'
                'an organization such as an Organization Chart for employees for instance.\n'
                '        ',
 'depends': ['web'],
 'assets': {'web.assets_backend_lazy': ['web_hierarchy/static/src/**/*',
                                        ('remove', 'web_hierarchy/static/src/hierarchy.variables.dark.scss')],
            'web.assets_backend_lazy_dark': [('before',
                                              'web_hierarchy/static/src/hierarchy.variables.scss',
                                              'web_hierarchy/static/src/hierarchy.variables.dark.scss')],
            'web.assets_unit_tests': ['web_hierarchy/static/tests/**/*']},
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': ''}
