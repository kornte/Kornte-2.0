# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Landed Costs On MO',
 'version': '2.0.1.0',
 'summary': 'Landed Costs on Manufacturing Order',
 'description': '\n'
                'This module allows you to easily add extra costs on manufacturing order \n'
                'and decide the split of these costs among their stock moves in order to \n'
                'take them into account in your stock valuation.\n'
                '    ',
 'depends': ['stock_landed_costs', 'mrp'],
 'category': 'Supply Chain/Manufacturing',
 'data': ['views/stock_landed_cost_views.xml'],
 'auto_install': True,
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': ''}
