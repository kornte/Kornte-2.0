# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'Hardware Proxy',
 'category': 'Hidden',
 'sequence': 6,
 'summary': 'Connect the Web Client to Hardware Peripherals',
 'website': '',
 'description': '\n'
                'Hardware Poxy\n'
                '=============\n'
                '\n'
                'This module allows you to remotely use peripherals connected to this server.\n'
                '\n'
                'This modules only contains the enabling framework. The actual devices drivers\n'
                'are found in other modules that must be installed separately.\n'
                '\n',
 'assets': {'iot_drivers.assets': ['iot_drivers/static/**/*']},
 'installable': False,
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'version': '2.0.1.0'}
