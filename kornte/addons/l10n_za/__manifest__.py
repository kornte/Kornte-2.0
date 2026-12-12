# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'South Africa - Accounting',
 'icon': '/l10n_za/static/description/icon.png',
 'countries': ['za'],
 'version': '2.0.1.0',
 'category': 'Accounting/Localizations/Account Charts',
 'description': '\n'
                'This is the latest basic South African localisation necessary to run Kornte in ZA:\n'
                '================================================================================\n'
                '    - a generic chart of accounts\n'
                '    - SARS VAT Ready Structure',
 'author': 'Kornte Team',
 'website': '',
 'depends': ['account', 'base_vat'],
 'auto_install': ['account'],
 'data': ['data/account.account.tag.csv', 'data/account_tax_report_data.xml'],
 'demo': ['demo/demo_company.xml'],
 'license': 'LGPL-3'}
