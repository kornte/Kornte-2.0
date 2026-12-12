# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'MTO Sale <-> Purchase',
 'version': '2.0.1.0',
 'category': 'Sales/Sales',
 'summary': 'SO/PO relation in case of MTO',
 'description': '\n'
                'Add relation information between Sale Orders and Purchase Orders if Make to Order (MTO) is activated '
                'on one sold product.\n',
 'depends': ['sale_stock', 'purchase_stock', 'sale_purchase'],
 'data': ['views/purchase_order_views.xml'],
 'installable': True,
 'auto_install': True,
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': ''}
