# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Sales Teams',
 'version': '2.0.1.1',
 'category': 'Sales/Sales',
 'summary': 'Sales Teams',
 'description': '\n'
                'Using this application you can manage Sales Teams with CRM and/or Sales\n'
                '=======================================================================\n'
                ' ',
 'website': '',
 'depends': ['base', 'mail'],
 'data': ['security/sales_team_security.xml',
          'security/ir.model.access.csv',
          'data/crm_team_data.xml',
          'views/crm_tag_views.xml',
          'views/crm_team_views.xml',
          'views/crm_team_member_views.xml',
          'views/mail_activity_views.xml'],
 'demo': ['data/crm_team_demo.xml', 'data/crm_tag_demo.xml'],
 'installable': True,
 'assets': {'web.assets_backend': ['sales_team/static/src/**/*'],
            'web.assets_unit_tests': ['sales_team/static/tests/**/*']},
 'author': 'Kornte Team',
 'license': 'LGPL-3'}
