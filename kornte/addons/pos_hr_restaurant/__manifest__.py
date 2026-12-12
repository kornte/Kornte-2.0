# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'POS HR Restaurant',
 'version': '2.0.1.0',
 'category': 'Sales/Point of Sale',
 'summary': 'Link module between pos_hr and pos_restaurant',
 'description': '\nThis module adapts the behavior of the PoS when the pos_hr and pos_restaurant are installed.\n',
 'depends': ['pos_hr', 'pos_restaurant'],
 'auto_install': True,
 'assets': {'point_of_sale._assets_pos': ['pos_hr_restaurant/static/src/**/*'],
            'web.assets_tests': ['pos_hr_restaurant/static/tests/**/*']},
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': ''}
