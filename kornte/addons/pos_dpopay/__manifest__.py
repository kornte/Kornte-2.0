# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'PoS DPO Pay',
 'category': 'Sales/Point of Sale',
 'sequence': 6,
 'summary': 'Integrate your POS with DPO payment terminal.',
 'description': '\n'
                'Allow DPO POS payments\n'
                '==============================\n'
                '\n'
                'It supports all currencies supported by the terminal device — primarily for use in the **African '
                'region**.\n'
                'It enables customers to pay for their orders using debit/credit cards and Mobile Money through DPO '
                'POS terminals.\n'
                'A DPO merchant account is required to process transactions.\n'
                'Features include:\n'
                '\n'
                '* Quick payments by swiping, scanning, or tapping your credit/debit card or Mobile Money (Airtel '
                'Money / M-Pesa) at the payment terminal.\n'
                '* Supported cards: Visa, MasterCard, American Express etc.\n'
                '    ',
 'data': ['views/pos_payment_method_views.xml', 'views/pos_payment_views.xml'],
 'depends': ['point_of_sale'],
 'assets': {'point_of_sale._assets_pos': ['pos_dpopay/static/src/**/*']},
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': '',
 'version': '2.0.1.0'}
