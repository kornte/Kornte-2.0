# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Microsoft Outlook',
 'version': '2.0.2.0',
 'category': 'Hidden',
 'description': 'Outlook support for incoming / outgoing mail servers with direct Microsoft OAuth',
 'depends': ['mail'],
 'data': ['views/fetchmail_server_views.xml',
          'views/ir_mail_server_views.xml',
          'views/res_config_settings_views.xml',
          'views/templates.xml'],
 'auto_install': True,
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': ''}
