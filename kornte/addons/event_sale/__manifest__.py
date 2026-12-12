# Part of Kornte. See LICENSE file for full copyright and licensing details.
{'name': 'Events Sales',
 'version': '2.0.1.3',
 'category': 'Marketing/Events',
 'website': '',
 'description': '\n'
                'Creating registration with sales orders.\n'
                '========================================\n'
                '\n'
                'This module allows you to automate and connect your registration creation with\n'
                'your main sale flow and therefore, to enable the invoicing feature of registrations.\n'
                '\n'
                'It defines a new kind of service products that offers you the possibility to\n'
                'choose an event category associated with it. When you encode a sales order for\n'
                'that product, you will be able to choose an existing event of that category and\n'
                'when you confirm your sales order it will automatically create a registration for\n'
                'this event.\n',
 'depends': ['event_product', 'sale_management'],
 'data': ['views/event_registration_views.xml',
          'views/event_views.xml',
          'views/product_template_views.xml',
          'views/sale_order_views.xml',
          'data/event_sale_data.xml',
          'data/mail_templates.xml',
          'report/event_sale_report_views.xml',
          'security/ir.model.access.csv',
          'security/ir_rule.xml',
          'security/event_security.xml',
          'wizard/event_edit_registration.xml',
          'wizard/event_configurator_views.xml'],
 'demo': ['data/event_sale_demo.xml', 'data/event_registration_demo.xml'],
 'installable': True,
 'auto_install': True,
 'assets': {'web.assets_backend': ['event_sale/static/src/**/*'],
            'web.assets_tests': ['event_sale/static/tests/tours/**/*']},
 'author': 'Kornte Team',
 'license': 'LGPL-3'}
