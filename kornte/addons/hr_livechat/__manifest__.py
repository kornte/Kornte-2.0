# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'HR - Livechat',
 'version': '2.0.1.0',
 'category': 'Human Resources',
 'description': '\nBridge between HR and Livechat.',
 'depends': ['hr', 'im_livechat'],
 'data': ['views/discuss_channel_views.xml',
          'views/im_livechat_channel_member_history_views.xml',
          'views/im_livechat_report_channel_views.xml'],
 'auto_install': True,
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': ''}
