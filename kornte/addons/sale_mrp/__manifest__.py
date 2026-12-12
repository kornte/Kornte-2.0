# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Sales and MRP Management',
 'version': '2.0.1.0',
 'category': 'Sales/Sales',
 'description': '\n'
                'This module provides facility to the user to install mrp and sales modulesat a time.\n'
                '====================================================================================\n'
                '\n'
                'It is basically used when we want to keep track of production orders generated\n'
                'from sales order. It adds sales name and sales Reference on production order.\n'
                '    ',
 'depends': ['mrp', 'sale_stock'],
 'data': ['security/ir.model.access.csv',
          'views/mrp_production_views.xml',
          'views/sale_order_views.xml',
          'views/sale_portal_templates.xml'],
 'installable': True,
 'auto_install': True,
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': ''}
