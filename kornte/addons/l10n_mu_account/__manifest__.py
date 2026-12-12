# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Mauritius - Accounting',
 'version': '2.0.1.0',
 'countries': ['mu'],
 'icon': '/l10n_mu_account/static/description/icon.png',
 'category': 'Accounting/Localizations/Account Charts',
 'description': '\n'
                'This is the base module to manage the accounting chart for the Republic of Mauritius in Kornte.\n'
                '==============================================================================================\n'
                '    - Chart of accounts\n'
                '    - Taxes\n'
                '    - Fiscal positions\n'
                '    - Default settings\n'
                '    ',
 'author': 'Kornte Team',
 'depends': ['account'],
 'auto_install': ['account'],
 'data': ['data/tax_report-mu.xml', 'views/report_invoice.xml'],
 'demo': ['demo/demo_company.xml'],
 'license': 'LGPL-3',
 'website': ''}
