"""Backfill audit ownership where a historic provider is still available.

Global services had no company on their call records. Provider ownership may
have changed since those calls; unresolved rows remain hidden from normal users.
"""

from urllib.parse import urlparse


def migrate(cr, version):
    # The old vendor-cleanup migration used an invalid version folder in this
    # release; repeat the idempotent cleanup for existing 2.0.2.0 databases.
    keys = ('iap.endpoint', 'sms.endpoint', 'enrich.endpoint',
            'iap.partner_autocomplete.endpoint', 'mail.server.gmail.iap.endpoint',
            'mail.server.outlook.iap.endpoint')
    cr.execute('SELECT key, value FROM ir_config_parameter WHERE key = ANY(%s)', (list(keys),))
    for key, value in cr.fetchall():
        host = (urlparse(value or '').hostname or '').lower().rstrip('.')
        if any(host == domain or host.endswith('.' + domain) for domain in ('odoo.com', 'orbinet.com')):
            cr.execute('DELETE FROM ir_config_parameter WHERE key = %s', (key,))
    cr.execute("UPDATE iap_provider SET active = FALSE, adapter_code = 'mock' WHERE adapter_code = 'kornte_credits'")
    cr.execute("""
        UPDATE iap_call AS c SET company_id = p.company_id
          FROM iap_provider AS p
         WHERE c.provider_id = p.id AND c.company_id IS NULL
           AND p.company_id IS NOT NULL
    """)
