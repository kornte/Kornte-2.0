# Part of Odoo. See LICENSE file for full copyright and licensing details.
{'name': 'VAT Number Validation',
 'version': '1.0',
 'category': 'Accounting/Accounting',
 'description': '\n'
                "VAT validation for Partner's VAT numbers.\n"
                '=========================================\n'
                '\n'
                'After installing this module, values entered in the VAT field of Partners will\n'
                'be validated for all supported countries. The country is inferred from the\n'
                '2-letter country code that prefixes the VAT number, e.g. ``BE0477472701``\n'
                'will be validated using the Belgian rules.\n'
                '\n'
                'There are two different levels of VAT number validation:\n'
                '--------------------------------------------------------\n'
                '    * By default, a simple off-line check is performed using the known validation\n'
                '      rules for the country, usually a simple check digit. This is quick and \n'
                '      always available, but allows numbers that are perhaps not truly allocated,\n'
                '      or not valid anymore.\n'
                '\n'
                '    * When the "VAT VIES Check" option is enabled (in the configuration of the user\'s\n'
                '      Company), VAT numbers will be instead submitted to the online EU VIES\n'
                '      database, which will truly verify that the number is valid and currently\n'
                '      allocated to a EU company. This is a little bit slower than the simple\n'
                '      off-line check, requires an Internet connection, and may not be available\n'
                '      all the time. If the service is not available or does not support the\n'
                '      requested country (e.g. for non-EU countries), a simple check will be performed\n'
                '      instead.\n'
                '\n'
                'Supported countries currently include EU countries, and a few non-EU countries\n'
                'such as Chile, Colombia, Mexico, Norway or Russia. For unsupported countries,\n'
                'only the country code will be validated.\n'
                '    ',
 'depends': ['account'],
 'data': ['data/ir_cron.xml', 'views/res_config_settings_views.xml', 'views/res_partner_views.xml'],
 'author': 'Kornte Team',
 'license': 'LGPL-3'}
