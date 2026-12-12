# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Product Availability Notifications',
 'category': 'Website/Website',
 'summary': 'Bridge module for Website sale comparison and wishlist',
 'description': '\nIt allows for comparing products from the wishlist\n    ',
 'depends': ['website_sale_comparison', 'website_sale_wishlist'],
 'data': ['views/templates.xml'],
 'assets': {'web.assets_frontend': ['website_sale_comparison_wishlist/static/src/**/*']},
 'auto_install': True,
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': '',
 'version': '2.0.1.0'}
