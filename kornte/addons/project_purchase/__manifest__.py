# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Project Purchase',
 'version': '2.0.1.0',
 'summary': 'Monitor purchase in project',
 'category': 'Services/Project',
 'depends': ['purchase', 'project_account'],
 'demo': ['data/project_purchase_demo.xml'],
 'data': ['views/project_project.xml', 'views/purchase_order.xml'],
 'assets': {'web.assets_backend': ['project_purchase/static/src/product_catalog/kanban_record.js']},
 'auto_install': True,
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': ''}
