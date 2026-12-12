# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'HR Org Chart',
 'category': 'Human Resources',
 'version': '2.0.1.0',
 'description': '\n'
                'Org Chart Widget for HR\n'
                '=======================\n'
                '\n'
                'This module extend the employee form with a organizational chart.\n'
                '(N+1, N+2, direct subordinates)\n'
                '        ',
 'depends': ['hr', 'web_hierarchy'],
 'auto_install': ['hr'],
 'data': ['views/hr_department_views.xml', 'views/hr_employee_public_views.xml', 'views/hr_views.xml'],
 'assets': {'web._assets_primary_variables': ['hr_org_chart/static/src/scss/variables.scss'],
            'web.assets_backend': ['hr_org_chart/static/src/fields/*'],
            'web.assets_backend_lazy': ['hr_org_chart/static/src/views/**/*'],
            'web.assets_tests': ['hr_org_chart/static/tests/tours/*.js'],
            'web.assets_unit_tests': ['hr_org_chart/static/tests/**/*']},
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': ''}
