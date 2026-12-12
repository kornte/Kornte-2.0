# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Accounting - MRP',
 'version': '2.0.1.0',
 'category': 'Supply Chain/Manufacturing',
 'summary': 'Analytic accounting in Manufacturing',
 'description': '\n'
                'Analytic Accounting in MRP\n'
                '==========================\n'
                '\n'
                '* Cost structure report\n'
                '\n'
                'Also, allows to compute the cost of the product based on its BoM, using the costs of its components '
                'and work center operations.\n'
                'It adds a button on the product itself but also an action in the list view of the products.\n'
                'If the automated inventory valuation is active, the necessary accounting entries will be created.\n'
                '\n',
 'website': '',
 'depends': ['mrp', 'stock_account'],
 'data': ['security/ir.model.access.csv',
          'views/product_views.xml',
          'views/mrp_production_views.xml',
          'views/analytic_account_views.xml',
          'views/account_move_views.xml',
          'views/mrp_workcenter_views.xml',
          'report/report_mrp_templates.xml',
          'wizard/mrp_wip_accounting.xml'],
 'demo': ['data/mrp_account_demo.xml'],
 'assets': {'web.assets_backend': ['mrp_account/static/src/**/*']},
 'installable': True,
 'auto_install': True,
 'post_init_hook': '_configure_journals',
 'author': 'Kornte Team',
 'license': 'LGPL-3'}
