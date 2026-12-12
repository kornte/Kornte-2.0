# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Website Partner',
 'category': 'Website/Website',
 'summary': 'Partner module for website',
 'version': '2.0.0.1',
 'description': '\nThis is a base module. It holds website-related stuff for Contact model (res.partner).\n    ',
 'depends': ['website'],
 'data': ['views/res_partner_views.xml', 'views/website_partner_templates.xml', 'data/website_partner_data.xml'],
 'demo': ['data/website_partner_demo.xml'],
 'installable': True,
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': ''}
