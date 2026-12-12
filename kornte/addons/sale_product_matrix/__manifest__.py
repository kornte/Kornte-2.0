# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Sale Matrix',
 'summary': 'Add variants to Sales Order through a grid entry.',
 'description': '\n'
                'This module allows to fill Sales Order rapidly\n'
                'by choosing product variants quantity through a Grid Entry.\n'
                '    ',
 'category': 'Sales/Sales',
 'version': '2.0.1.0',
 'depends': ['sale', 'product_matrix'],
 'data': ['views/product_template_views.xml', 'views/sale_order_views.xml', 'report/sale_report_templates.xml'],
 'demo': ['data/product_matrix_demo.xml'],
 'assets': {'web.assets_backend': ['sale_product_matrix/static/src/**/*']},
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': ''}
