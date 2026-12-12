# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Portal Rating',
 'category': 'Services',
 'version': '2.0.1.0',
 'description': '\n'
                'Bridge module adding rating capabilities on portal. It includes notably\n'
                'inclusion of rating directly within the customer portal discuss widget.\n'
                '        ',
 'depends': ['portal', 'rating'],
 'data': ['views/rating_rating_views.xml', 'views/portal_templates.xml', 'views/rating_templates.xml'],
 'auto_install': True,
 'assets': {'web.assets_frontend': ['portal_rating/static/src/scss/portal_rating.scss',
                                    'portal_rating/static/src/xml/portal_chatter.xml',
                                    'portal_rating/static/src/interactions/**/*',
                                    'portal_rating/static/src/xml/portal_rating_composer.xml',
                                    'portal_rating/static/src/xml/portal_tools.xml'],
            'web.assets_unit_tests_setup': ['portal_rating/static/src/interactions/**/*',
                                            'portal_rating/static/src/xml/**/*'],
            'portal.assets_chatter': ['portal_rating/static/src/chatter/frontend/**/*'],
            'portal.assets_chatter_style': ['portal_rating/static/src/scss/portal_rating.scss']},
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': ''}
