# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Drop Shipping',
 'version': '2.0.1.0',
 'category': 'Supply Chain/Inventory',
 'summary': 'Drop Shipping',
 'description': '\n'
                'Manage drop shipping orders\n'
                '===========================\n'
                '\n'
                'This module adds a pre-configured Drop Shipping operation type\n'
                'as well as a procurement route that allow configuring Drop\n'
                'Shipping products and orders.\n'
                '\n'
                'When drop shipping is used the goods are directly transferred\n'
                'from vendors to customers (direct delivery) without\n'
                "going through the retailer's warehouse. In this case no\n"
                'internal transfer document is needed.\n'
                '\n',
 'depends': ['sale_purchase_stock'],
 'data': ['data/stock_data.xml',
          'views/sale_order_views.xml',
          'views/stock_picking_views.xml',
          'views/purchase_order_views.xml'],
 'demo': ['data/stock_dropshipping_demo.xml'],
 'uninstall_hook': 'uninstall_hook',
 'installable': True,
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': ''}
