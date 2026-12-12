# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Margins by Products',
 'category': 'Sales/Sales',
 'description': '\n'
                'Adds a reporting menu in products that computes sales, purchases, margins and other interesting '
                'indicators based on invoices.\n'
                '=============================================================================================================================\n'
                '\n'
                'The wizard to launch the report has several options to help you get the data you need.\n',
 'depends': ['account'],
 'data': ['security/ir.model.access.csv', 'wizard/product_margin_view.xml', 'views/product_product_views.xml'],
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': '',
 'version': '2.0.1.0',
 'assets': {}}
