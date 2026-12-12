# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Contacts',
 'category': 'Sales',
 'sequence': 150,
 'summary': 'Centralize your address book',
 'description': '\n'
                'This module gives you a quick view of your contacts directory, accessible from your home page.\n'
                'You can track your vendors, customers and other contacts.\n',
 'depends': ['base', 'mail'],
 'data': ['views/contact_views.xml'],
 'application': True,
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'assets': {'web.assets_tests': ['contacts/static/tests/tours/**/*']},
 'demo': ['data/mail_demo.xml']}
