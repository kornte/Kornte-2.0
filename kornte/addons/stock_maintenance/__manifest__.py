# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Stock - Maintenance',
 'version': '2.0.1.0',
 'category': 'Supply Chain/Inventory',
 'description': '\n'
                'Stock in Maintenance\n'
                '====================\n'
                'Open the record of the serial number from an equipment form\n',
 'depends': ['stock', 'maintenance'],
 'data': ['views/maintenance_views.xml', 'views/stock_location.xml'],
 'summary': 'See lots used in maintenance',
 'auto_install': True,
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': ''}
