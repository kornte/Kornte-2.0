# Part of Kornte. See LICENSE file for full copyright and licensing details.
{'name': 'Analytic Accounting',
 'version': '1.2',
 'category': 'Accounting/Accounting',
 'depends': ['base', 'mail', 'uom'],
 'description': '\n'
                'Module for defining analytic accounting object.\n'
                '===============================================\n'
                '\n'
                'In Kornte, analytic accounts are linked to general accounts but are treated\n'
                'totally independently. So, you can enter various different analytic operations\n'
                'that have no counterpart in the general financial accounts.\n'
                '    ',
 'data': ['security/analytic_security.xml',
          'security/ir.model.access.csv',
          'views/analytic_line_views.xml',
          'views/analytic_account_views.xml',
          'views/analytic_plan_views.xml',
          'views/analytic_distribution_model_views.xml',
          'data/analytic_data.xml'],
 'assets': {'web.assets_backend': ['analytic/static/src/components/**/*',
                                   'analytic/static/src/services/**/*',
                                   'analytic/static/src/views/**/*',
                                   ('remove', 'analytic/static/src/views/graph/**'),
                                   ('remove', 'analytic/static/src/views/pivot/**')],
            'web.assets_backend_lazy': ['analytic/static/src/views/graph/**', 'analytic/static/src/views/pivot/**'],
            'web.assets_unit_tests': ['analytic/static/tests/**/*']},
 'installable': True,
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'demo': ['data/analytic_account_demo.xml']}
