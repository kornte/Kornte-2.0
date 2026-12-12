# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Partnership / Membership',
 'version': '2.0.1.0',
 'category': 'Sales/CRM',
 'description': '\n'
                'This module allows you to manage all operations for managing memberships and partnerships.\n'
                '==========================================================================================\n'
                '\n'
                'You can easily assign grade to members/partners, with a specific pricelist.\n'
                '    ',
 'depends': ['crm', 'sale'],
 'data': ['security/ir.model.access.csv',
          'data/res_partner_grade_data.xml',
          'views/res_config_settings_views.xml',
          'views/res_partner_views.xml',
          'views/res_partner_grade_views.xml',
          'views/product_template_views.xml',
          'views/product_pricelist_views.xml',
          'views/partnership_menu.xml'],
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': ''}
