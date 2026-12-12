# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Egypt - Accounting',
 'website': '',
 'icon': '/l10n_eg/static/description/icon.png',
 'countries': ['eg'],
 'description': '\n'
                'Egypt Accounting Module\n'
                '==============================================================================\n'
                'Egypt Accounting Basic Charts and Localization.\n'
                '\n'
                'Activates:\n'
                '\n'
                '- Chart of Accounts\n'
                '- Taxes\n'
                '- VAT Return\n'
                '- Withholding Tax Report\n'
                '- Schedule Tax Report\n'
                '- Other Taxes Report\n'
                '- Fiscal Positions\n'
                '    ',
 'category': 'Accounting/Localizations/Account Charts',
 'version': '2.0.1.0',
 'depends': ['account'],
 'auto_install': ['account'],
 'data': ['data/account_tax_report_data.xml', 'views/account_tax.xml'],
 'demo': ['demo/demo_company.xml', 'demo/demo_partner.xml'],
 'author': 'Kornte Team',
 'license': 'LGPL-3'}
