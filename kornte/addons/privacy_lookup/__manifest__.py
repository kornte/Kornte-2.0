# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Privacy',
 'category': 'Hidden',
 'version': '2.0.1.0',
 'depends': ['mail'],
 'data': ['wizard/privacy_lookup_wizard_views.xml',
          'views/privacy_log_views.xml',
          'security/ir.model.access.csv',
          'data/ir_actions_server_data.xml'],
 'auto_install': True,
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': ''}
