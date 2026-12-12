# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Spreadsheet dashboard for live chat',
 'version': '2.0.1.0',
 'category': 'Productivity/Dashboard',
 'summary': 'Spreadsheet',
 'description': 'Spreadsheet',
 'depends': ['spreadsheet_dashboard', 'im_livechat'],
 'data': ['data/livechat_ongoing_sessions_actions.xml', 'data/dashboards.xml'],
 'installable': True,
 'auto_install': ['im_livechat'],
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': ''}
