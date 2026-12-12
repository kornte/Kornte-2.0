# -*- coding: utf-8 -*-
"""iap 2.0: fold the retired ``orb_iap`` gateway data into the unified models.

* ``orb_iap_provider`` rows become ``iap.provider`` records.
* ``orb_iap_service`` rows are merged into ``iap.service`` by service key
  (``code`` -> ``technical_name``); provider links and allowed groups are
  re-pointed to the unified records. ``orb_iap_provider.code`` did not
  exist before, providers are keyed by name+company when re-run.
* ``orb_iap_call`` rows are copied to ``iap.call``.
* Stale records of the old split UI (separate "Provider Gateway" root menu,
  routed-service views/actions, superseded access rows) are removed; the
  unified UI lives under the single IAP root menu.

The physical ``orb_iap_*`` tables are left in place (read-only history);
the ``orb.iap.*`` compatibility models read the new unified tables.
"""
import logging

from kornte import SUPERUSER_ID, api

_logger = logging.getLogger(__name__)

_VALID_ADAPTERS = {'mock', 'openai_compatible', 'anthropic', 'generic_rest',
                   'kornte_credits'}

_STALE_XMLIDS = (
    'menu_iap_provider_gateway',
    'menu_iap_routed_services',
    'menu_iap_provider_calls',
    'action_iap_routed_services',
    'view_iap_routed_service_list',
    'view_iap_routed_service_form',
    'access_iap_routed_service_manager',
    'access_iap_provider_call_manager',
)


def _table_exists(cr, table):
    cr.execute("SELECT to_regclass(%s)", (table,))
    return cr.fetchone()[0] is not None


def _rows(cr, table):
    cr.execute('SELECT * FROM "%s"' % table)
    columns = [desc[0] for desc in cr.description]
    return [dict(zip(columns, row)) for row in cr.fetchall()]


def _migrate_gateway_data(env):
    cr = env.cr
    if not _table_exists(cr, 'orb_iap_provider'):
        return
    Provider = env['iap.provider'].sudo()
    Service = env['iap.service'].sudo()

    provider_map = {}
    for row in _rows(cr, 'orb_iap_provider'):
        existing = Provider.search([
            ('name', '=', row['name']), ('company_id', '=', row['company_id']),
        ], limit=1)
        if existing:
            provider_map[row['id']] = existing.id
            continue
        adapter = row.get('adapter_code')
        provider_map[row['id']] = Provider.create({
            'name': row['name'],
            'adapter_code': adapter if adapter in _VALID_ADAPTERS else 'mock',
            'sequence': row.get('sequence') or 10,
            'active': row.get('active', True),
            'company_id': row['company_id'],
            'model_name': row.get('model_name'),
            'base_url': row.get('base_url'),
            'credential_parameter': row.get('credential_parameter'),
            'timeout_seconds': row.get('timeout_seconds') or 25,
            'last_success_at': row.get('last_success_at'),
            'last_error_at': row.get('last_error_at'),
            'last_error_type': row.get('last_error_type'),
        }).id

    if not _table_exists(cr, 'orb_iap_service'):
        return
    group_links = {}
    if _table_exists(cr, 'orb_iap_service_group_rel'):
        for row in _rows(cr, 'orb_iap_service_group_rel'):
            group_links.setdefault(row['service_id'], []).append(row['group_id'])
    provider_links = {}
    if _table_exists(cr, 'orb_iap_service_provider_rel'):
        for row in _rows(cr, 'orb_iap_service_provider_rel'):
            provider_links.setdefault(row['service_id'], []).append(row['provider_id'])

    service_map = {}
    for row in _rows(cr, 'orb_iap_service'):
        code = row['code']
        service = Service.search([('technical_name', '=', code)], limit=1)
        values = {
            'category': row.get('category') or 'other',
            'failover_enabled': row.get('failover_enabled', True),
        }
        if row.get('company_id'):
            values['company_id'] = row['company_id']
        if service:
            service.write(values)
        else:
            service = Service.create({
                'name': row['name'],
                'technical_name': code,
                'description': row['name'],
                **values,
            })
        service_map[row['id']] = service.id
        provider_ids = [provider_map[pid] for pid in provider_links.get(row['id'], [])
                        if pid in provider_map]
        if provider_ids:
            service.provider_ids = [(6, 0, provider_ids)]
            if not service.default_provider_id:
                service.default_provider_id = provider_ids[0]
        if group_links.get(row['id']):
            service.allowed_group_ids = [(6, 0, group_links[row['id']])]

    if _table_exists(cr, 'orb_iap_call'):
        Call = env['iap.call'].sudo()
        for row in _rows(cr, 'orb_iap_call'):
            if row['service_id'] not in service_map:
                continue
            if Call.search_count([('request_key', '=', row['request_key']),
                                  ('service_id', '=', service_map[row['service_id']]),
                                  ('create_date', '=', row['create_date'])]):
                continue
            Call.create({
                'request_key': row['request_key'],
                'service_id': service_map[row['service_id']],
                'provider_id': provider_map.get(row.get('provider_id')),
                'user_id': row.get('user_id'),
                'state': row['state'],
                'duration_ms': row.get('duration_ms'),
                'request_size': row.get('request_size'),
                'error_type': row.get('error_type'),
            })


def _cleanup_legacy_gateway_records(env):
    for xmlid in _STALE_XMLIDS:
        record = env.ref('iap.%s' % xmlid, raise_if_not_found=False)
        if record:
            record.sudo().unlink()


def migrate(cr, version):
    if not version:
        return
    env = api.Environment(cr, SUPERUSER_ID, {})
    try:
        _migrate_gateway_data(env)
    except Exception:  # noqa: BLE001 - never block the upgrade on legacy data
        _logger.exception('iap 2.0 gateway data migration failed; '
                          'legacy orb_iap_* tables were left untouched.')
    _cleanup_legacy_gateway_records(env)
