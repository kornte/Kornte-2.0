# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Sale Purchase',
 'summary': 'Sale based on service outsourcing.',
 'description': '\n'
                'Allows the outsourcing of services. This module allows one to sell services provided\n'
                'by external providers and will automatically generate purchase orders directed to the service '
                'seller.\n'
                '    ',
 'version': '2.0.1.0',
 'website': '',
 'category': 'Sales/Sales',
 'depends': ['sale', 'purchase'],
 'data': ['data/mail_templates.xml',
          'views/product_views.xml',
          'views/sale_order_views.xml',
          'views/purchase_order_views.xml'],
 'auto_install': True,
 'author': 'Kornte Team',
 'license': 'LGPL-3'}
