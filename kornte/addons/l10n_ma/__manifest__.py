# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Morocco - Accounting',
 'icon': '/l10n_ma/static/description/icon.png',
 'countries': ['ma'],
 'author': 'Kornte Team',
 'category': 'Accounting/Localizations/Account Charts',
 'description': '\n'
                'This is the base module to manage the accounting chart for Morocco.\n'
                '\n'
                'This module has been built with the help of Caudigef.\n',
 'depends': ['base', 'account'],
 'auto_install': ['account'],
 'data': ['data/account_tax_report_data.xml', 'views/res_partner_views.xml', 'views/res_company_views.xml'],
 'demo': ['demo/demo_company.xml'],
 'license': 'LGPL-3',
 'website': '',
 'version': '2.0.1.0'}
