# Part of Kornte. See LICENSE file for full copyright and licensing details.
{'name': 'Extended Addresses',
 'summary': 'Add extra fields on addresses',
 'sequence': 19,
 'version': '1.1',
 'category': 'Sales/Sales',
 'description': '\n'
                'Extended Addresses Management\n'
                '=============================\n'
                '\n'
                'This module provides the ability to choose a city from a list (in specific countries).\n'
                '\n'
                'It is primarily used for EDIs that might need a special city code.\n'
                '        ',
 'data': ['security/ir.model.access.csv',
          'views/base_address_extended.xml',
          'views/res_city_view.xml',
          'views/res_country_view.xml'],
 'depends': ['base', 'contacts'],
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': ''}
