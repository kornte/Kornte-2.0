# Part of Odoo. See LICENSE file for full copyright and licensing details.
{
 'name': 'Partner Autocomplete',
 'summary': "Auto-complete partner companies' data with external providers",
 'version': '2.0.3.0',
 'description': """
Search a local company directory and, when explicitly enabled, an external
provider. Former hosted credit services are not used.
""",
 'category': 'Hidden/Tools',
 'depends': ['iap_mail'],
 'data': ['security/ir.model.access.csv', 'security/directory_security.xml',
          'views/company_directory_views.xml', 'views/res_company_views.xml',
          'views/res_config_settings_views.xml', 'data/iap_service_data.xml'],
 'auto_install': True,
 'assets': {'web.assets_backend': ['partner_autocomplete/static/src/scss/*',
                                   'partner_autocomplete/static/src/js/*',
                                   'partner_autocomplete/static/src/xml/*'],
            'web.jsvat_lib': ['partner_autocomplete/static/lib/**/*'],
            'web.assets_unit_tests': ['partner_autocomplete/static/tests/**/*']},
 'author': 'Kornte Team',
 'license': 'LGPL-3',
 'website': ''}
