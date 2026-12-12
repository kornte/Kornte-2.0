# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Web Routing',
 'summary': 'Web Routing',
 'sequence': 9100,
 'category': 'Hidden',
 'description': '\nProposes advanced routing options not available in web or base to keep\nbase modules simple.\n',
 'data': ['views/http_routing_template.xml', 'views/res_lang_views.xml'],
 'post_init_hook': '_post_init_hook',
 'depends': ['web'],
 'author': 'Kornte Team',
 'license': 'LGPL-3'}
