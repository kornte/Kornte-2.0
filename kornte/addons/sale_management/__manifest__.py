# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Sales',
 'version': '2.0.1.0',
 'category': 'Sales',
 'sequence': 5,
 'summary': 'From quotations to invoices',
 'description': '\n'
                'Manage sales quotations and orders\n'
                '==================================\n'
                '\n'
                'This application allows you to manage your sales goals in an effective and efficient manner by '
                'keeping track of all sales orders and history.\n'
                '\n'
                'It handles the full sales workflow:\n'
                '\n'
                '* **Quotation** -> **Sales order** -> **Invoice**\n'
                '\n'
                'Preferences (only with Warehouse Management installed)\n'
                '------------------------------------------------------\n'
                '\n'
                'If you also installed the Warehouse Management, you can deal with the following preferences:\n'
                '\n'
                '* Shipping: Choice of delivery at once or partial delivery\n'
                '* Invoicing: choose how invoices will be paid\n'
                '* Incoterms: International Commercial terms\n'
                '\n'
                '\n'
                'With this module you can personnalize the sales order and invoice report with\n'
                'categories, subtotals or page-breaks.\n'
                '\n'
                'The Dashboard for the Sales Manager will include\n'
                '------------------------------------------------\n'
                '* My Quotations\n'
                '* Monthly Turnover (Graph)\n'
                '    ',
 'website': '',
 'depends': ['sale', 'digest'],
 'data': ['data/digest_data.xml',
          'security/ir.model.access.csv',
          'security/sale_management_security.xml',
          'views/sale_order_template_views.xml',
          'views/digest_views.xml',
          'views/res_config_settings_views.xml',
          'views/sale_order_views.xml',
          'views/sale_portal_templates.xml',
          'views/sale_management_menus.xml'],
 'demo': ['data/sale_order_template_demo.xml'],
 'assets': {'web.assets_backend': ['sale_management/static/src/fields/**/*'],
            'web.assets_frontend': ['sale_management/static/src/interactions/**/*'],
            'web.assets_tests': ['sale_management/static/tests/tours/**/*'],
            'web.assets_unit_tests': ['sale_management/static/tests/**/*.test.js']},
 'application': True,
 'pre_init_hook': 'pre_init_hook',
 'post_init_hook': 'post_init_hook',
 'uninstall_hook': 'uninstall_hook',
 'author': 'Kornte Team',
 'license': 'LGPL-3'}
