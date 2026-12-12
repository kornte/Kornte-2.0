# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'POS Self Order Stripe',
 'summary': 'Addon for the Self Order App that allows customers to pay by Stripe.',
 'category': 'Sales/Point Of Sale',
 'depends': ['pos_stripe', 'pos_self_order'],
 'auto_install': True,
 'data': ['views/assets_stripe.xml'],
 'assets': {'pos_self_order.assets': ['pos_self_order_stripe/static/src/**/*'],
            'pos_self_order.assets_tests': ['pos_self_order_stripe/static/tests/tours/**/*']},
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': '',
 'version': '2.0.1.0'}
