# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'IoT Base',
 'version': '2.0.1.0',
 'category': 'Hidden',
 'description': '\nBase tools required by all IoT related modules.\n===============================================\n',
 'depends': ['web'],
 'installable': True,
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'assets': {'web.assets_backend': ['iot_base/static/src/network_utils/*', 'iot_base/static/src/device_controller.js']},
 'website': ''}
