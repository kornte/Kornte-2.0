# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Sales Expense',
 'version': '2.0.1.0',
 'category': 'Sales/Sales',
 'summary': 'Quotation, Sales Orders, Delivery & Invoicing Control',
 'description': '\n'
                'Reinvoice Employee Expense\n'
                '==========================\n'
                '\n'
                'Create some products for which you can re-invoice the costs.\n'
                'This module allow to reinvoice employee expense, by setting the SO directly on the expense.\n',
 'depends': ['sale_management', 'hr_expense'],
 'data': ['data/sale_expense_data.xml',
          'views/product_view.xml',
          'views/hr_expense_views.xml',
          'views/sale_order_views.xml'],
 'installable': True,
 'auto_install': True,
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': ''}
