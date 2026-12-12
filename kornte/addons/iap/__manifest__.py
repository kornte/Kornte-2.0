# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

{
    'name': 'In-App Services and Providers',
    'category': 'Hidden/Tools',
    'version': '2.0.3.0',
    'summary': 'Local service registry and external-provider routing.',
    'description': """
One local service registry and provider router for external APIs.

Applications call services through iap.router. Providers can be selected per
company/user with credentials held in system parameters. Odoo-hosted IAP
credit-cloud endpoints and adapters are disabled. Legacy JSON-RPC integrations
require an explicitly configured non-Odoo external endpoint; new services use
registered external provider adapters. Legacy iap.account records remain for
compatibility but no longer synchronize balances with an Odoo server.
""",
    'depends': [
        'web',
        'base_setup',
        'mail',
    ],
    'data': [
        'data/services.xml',
        'security/security.xml',
        'security/ir.model.access.csv',
        'security/ir_rule.xml',
        'views/iap_views.xml',
        'views/iap_service_views.xml',
        'views/iap_provider_views.xml',
        'views/res_config_settings.xml',
    ],
    'auto_install': True,
    'assets': {
        'web.assets_backend': [
            'iap/static/src/**/*.js',
            'iap/static/src/**/*.xml',
        ],
    },
    'author': 'Kornte Team',
    'license': 'LGPL-3',
}
