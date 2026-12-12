# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Zambia - Accounting',
 'countries': ['zm'],
 'icon': '/l10n_zm_account/static/description/icon.png',
 'version': '2.0.1.0.0',
 'category': 'Accounting/Localizations/Account Charts',
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'description': '\n'
                'This is the basic Zambian localization necessary to run Kornte in ZM:\n'
                '================================================================================\n'
                '    - Chart of Accounts\n'
                '    - Taxes\n'
                '    - Fiscal Positions\n'
                '    - Default Settings\n'
                '    ',
 'depends': ['account'],
 'auto_install': ['account'],
 'data': ['data/account_tax_report_data.xml', 'views/report_invoice.xml'],
 'demo': ['demo/demo_company.xml'],
 'website': ''}
