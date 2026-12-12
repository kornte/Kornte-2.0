# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Link Tracker',
 'category': 'Website/Website',
 'summary': 'Generate trackable & short URLs',
 'description': '\n'
                'Generate short links with analytics trackers (UTM) to share your pages through marketing campaigns.\n'
                'Those trackers can be used in Google Analytics to track clicks and visitors, or in Kornte reports to '
                'analyze the efficiency of those campaigns in terms of lead generation, related revenues (sales '
                'orders), recruitment, etc.\n'
                '    ',
 'version': '2.0.1.0',
 'depends': ['website', 'link_tracker'],
 'data': ['views/link_tracker_views.xml',
          'views/website_links_template.xml',
          'views/website_links_graphs.xml',
          'security/ir.model.access.csv'],
 'auto_install': True,
 'assets': {'web.assets_frontend': ['website_links/static/src/components/*.js',
                                    'website_links/static/src/interactions/*.js',
                                    'website_links/static/src/css/website_links.css',
                                    'website_links/static/src/xml/*.xml'],
            'web.assets_tests': ['website_links/static/tests/**/*'],
            'website.assets_editor': ['website_links/static/src/services/website_custom_menus.js']},
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': ''}
