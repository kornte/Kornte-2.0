# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'IBAN Bank Accounts',
 'category': 'Accounting/Accounting',
 'description': '\n'
                'This module installs the base for IBAN (International Bank Account Number) bank accounts and checks '
                "for it's validity.\n"
                '======================================================================================================================\n'
                '\n'
                'The ability to extract the correctly represented local accounts from IBAN accounts\n'
                'with a single statement.\n'
                '    ',
 'depends': ['account', 'web'],
 'data': ['views/partner_view.xml', 'views/setup_wizards_view.xml'],
 'assets': {'web.assets_backend': ['base_iban/static/src/components/**/*'],
            'web.assets_unit_tests': ['base_iban/static/src/tests/**/*']},
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': '',
 'demo': ['data/res_partner_bank_demo.xml']}
