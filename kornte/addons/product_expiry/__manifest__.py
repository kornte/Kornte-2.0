# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Products Expiration Date',
 'category': 'Supply Chain/Inventory',
 'depends': ['stock'],
 'description': '\n'
                'Track different dates on products and production lots.\n'
                '======================================================\n'
                '\n'
                'Following dates can be tracked:\n'
                '-------------------------------\n'
                '    - end of life\n'
                '    - best before date\n'
                '    - removal date\n'
                '    - alert date\n'
                '\n'
                'Also implements the removal strategy First Expiry First Out (FEFO) widely used, for example, in food '
                'industries.\n',
 'data': ['security/ir.model.access.csv',
          'security/stock_security.xml',
          'views/production_lot_views.xml',
          'views/product_template_views.xml',
          'views/res_config_settings_views.xml',
          'views/stock_move_views.xml',
          'views/stock_quant_views.xml',
          'wizard/confirm_expiry_view.xml',
          'report/report_deliveryslip.xml',
          'report/report_lot_barcode.xml',
          'data/product_expiry_data.xml'],
 'post_init_hook': '_enable_tracking_numbers',
 'assets': {'web.assets_tests': ['product_expiry/static/tests/tours/*.js'],
            'web.assets_backend': ['product_expiry/static/src/**/*']},
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': '',
 'version': '2.0.1.0'}
