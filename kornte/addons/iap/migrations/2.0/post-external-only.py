# -*- coding: utf-8 -*-
"""Remove persisted Odoo-hosted IAP endpoint settings on upgrade."""
from urllib.parse import urlparse

_VENDOR_DOMAINS = ('odoo.com', 'orbinet.com')
_ENDPOINT_KEYS = (
    'iap.endpoint',
    'sms.endpoint',
    'enrich.endpoint',
    'iap.partner_autocomplete.endpoint',
    'mail.server.gmail.iap.endpoint',
    'mail.server.outlook.iap.endpoint',
)


def _is_vendor_endpoint(value):
    host = (urlparse(value or '').hostname or '').lower()
    return any(host == domain or host.endswith('.' + domain) for domain in _VENDOR_DOMAINS)


def migrate(cr, version):
    if not version:
        return
    cr.execute(
        'SELECT key, value FROM ir_config_parameter WHERE key = ANY(%s)',
        (list(_ENDPOINT_KEYS),),
    )
    for key, value in cr.fetchall():
        if _is_vendor_endpoint(value):
            cr.execute('DELETE FROM ir_config_parameter WHERE key = %s', (key,))
    # Disable and neutralize the legacy Odoo credit-cloud adapter records.
    cr.execute("""
        UPDATE iap_provider
           SET active = FALSE,
               adapter_code = 'mock'
         WHERE adapter_code = 'kornte_credits'
    """)
