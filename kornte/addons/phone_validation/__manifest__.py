# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Phone Numbers Validation',
 'version': '2.0.2.1',
 'summary': 'Validate and format phone numbers',
 'sequence': 9999,
 'category': 'Hidden',
 'description': '\n'
                'Phone Numbers Validation\n'
                '========================\n'
                '\n'
                'This module adds the feature of validation and formatting phone numbers\n'
                'according to a destination country.\n'
                '\n'
                'It also adds phone blacklist management through a specific model storing\n'
                'blacklisted phone numbers.\n'
                '\n'
                'It adds mail.thread.phone mixin that handles sanitation and blacklist of\n'
                'records numbers. ',
 'data': ['security/ir.model.access.csv',
          'views/phone_blacklist_views.xml',
          'views/res_partner_views.xml',
          'wizard/phone_blacklist_remove_view.xml'],
 'depends': ['base', 'mail'],
 'auto_install': True,
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': ''}
