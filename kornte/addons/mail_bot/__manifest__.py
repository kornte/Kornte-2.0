# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Chatbot',
 'version': '2.0.1.2',
 'category': 'Productivity/Discuss',
 'summary': 'Add Chatbot in conversations',
 'website': '',
 'depends': ['mail'],
 'auto_install': True,
 'installable': True,
 'data': ['views/res_users_views.xml', 'data/mailbot_data.xml'],
 'assets': {'web.assets_backend': ['mail_bot/static/src/scss/korntebot_style.scss']},
 'author': 'Kornte Team',
 'license': 'LGPL-3'}