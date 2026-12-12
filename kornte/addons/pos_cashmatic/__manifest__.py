# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'POS Cashmatic Cash Machines',
 'category': 'Sales/Point of Sale',
 'summary': 'Integrate your POS with a cash matic automatic cash payment device',
 'depends': ['point_of_sale'],
 'installable': True,
 'data': ['views/pos_payment_method_views.xml'],
 'assets': {'point_of_sale._assets_pos': ['pos_cashmatic/static/src/**/*'],
            'web.assets_unit_tests': ['pos_cashmatic/static/tests/**/*',
                                      'pos_cashmatic/static/src/cashmatic_service.js']},
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': '',
 'version': '2.0.1.0'}
