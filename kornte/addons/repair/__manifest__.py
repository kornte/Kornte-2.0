# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Repairs',
 'version': '2.0.1.0',
 'sequence': 230,
 'category': 'Supply Chain',
 'summary': 'Repair damaged products',
 'description': '\n'
                'The aim is to have a complete module to manage all products repairs.\n'
                '====================================================================\n'
                '\n'
                'The following topics are covered by this module:\n'
                '------------------------------------------------------\n'
                '    * Add/remove products in the reparation\n'
                '    * Impact for stocks\n'
                '    * Warranty concept\n'
                '    * Repair quotation report\n'
                '    * Notes for the technician and for the final customer\n',
 'depends': ['sale_stock', 'sale_management'],
 'data': ['security/ir.model.access.csv',
          'security/repair_security.xml',
          'wizard/stock_warn_insufficient_qty_views.xml',
          'views/product_views.xml',
          'views/stock_move_views.xml',
          'views/repair_views.xml',
          'views/sale_order_views.xml',
          'views/stock_lot_views.xml',
          'views/stock_picking_views.xml',
          'views/stock_warehouse_views.xml',
          'report/repair_reports.xml',
          'report/repair_templates_repair_order.xml',
          'data/repair_data.xml'],
 'demo': ['data/repair_demo.xml'],
 'post_init_hook': '_create_warehouse_data',
 'installable': True,
 'application': True,
 'assets': {'web.assets_backend': ['repair/static/src/**/*'], 'web.assets_tests': ['repair/static/tests/tours/*.js']},
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': ''}
