# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Testing the Import/Export invoices with UBL/CII',
 'version': '2.0.1.0',
 'category': 'Accounting/Accounting',
 'description': '\n'
                "This module tests the module 'account_edi_ubl_cii', it is separated since dependencies to some\n"
                "localizations were required. Its name begins with 'l10n' to not overload runbot.\n"
                '\n'
                'The test files are separated by sources, they were taken from:\n'
                '\n'
                '* the factur-x doc (form the FNFE)\n'
                '* the peppol-bis-invoice-3 doc (the github repository: '
                'https://github.com/OpenPEPPOL/peppol-bis-invoice-3/tree/master/rules/examples contains examples)\n'
                '* odoo, these files pass all validation tests (using ecosio or the FNFE validator)\n'
                '\n'
                'We test that the external examples are correctly imported (currency, total amount and total tax '
                'match).\n'
                'We also test that generating xml from odoo with given parameters gives exactly the same xml as the '
                'expected,\n'
                'valid ones.\n'
                '    ',
 'depends': ['account_edi_ubl_cii', 'l10n_fr_account', 'l10n_be', 'l10n_de', 'l10n_nl', 'l10n_au'],
 'installable': True,
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': ''}
