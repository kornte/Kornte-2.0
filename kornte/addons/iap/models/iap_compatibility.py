# -*- coding: utf-8 -*-
"""Backward-compatibility aliases for the retired ``orb_iap`` addon.

The provider gateway used to live in its own module with ``orb.iap.*``
model names. Those models are now thin aliases of the unified
``iap.service`` / ``iap.provider`` / ``iap.call`` models and share the
same database tables, so existing records, integrations and calling
code (``env['orb.iap.router'].dispatch(code, payload)``) keep working
unchanged. New development must use the canonical ``iap.*`` API.
"""

from kornte import api, fields, models, _
from kornte.exceptions import ValidationError


class OrbIapService(models.Model):
    _name = 'orb.iap.service'
    _description = 'Routed Service (Compatibility)'
    _inherit = 'iap.service'
    _table = 'iap_service'
    # Compatibility alias only: the canonical iap.service owns the schema
    # (tables, relation tables, columns). _auto=False is what allows this
    # model to legally share iap.service's many2many relation tables.
    _auto = False

    code = fields.Char(related='technical_name', readonly=False,
                       string='Legacy Service Key',
                       help='Compatibility alias of the service technical name.')
    provider_ids = fields.Many2many(
        'orb.iap.provider', 'orb_iap_service_provider_rel', 'service_id',
        'provider_id', string='Available Providers')

    @api.model_create_multi
    def create(self, vals_list):
        # Related fields are written after INSERT; the shared table requires
        # technical_name at INSERT time. Translate the existing legacy key
        # before creation rather than relying on the related-field inverse.
        normalized = []
        for values in vals_list:
            values = dict(values)
            if 'code' in values:
                code = values.pop('code')
                if values.get('technical_name') and code != values['technical_name']:
                    raise ValidationError(_('The legacy service code and service key must match.'))
                values.setdefault('technical_name', code)
            normalized.append(values)
        return super().create(normalized)


class OrbIapProvider(models.Model):
    _name = 'orb.iap.provider'
    _description = 'Service Provider (Compatibility)'
    _inherit = 'iap.provider'
    _table = 'iap_provider'
    _auto = False  # alias of iap.provider; see OrbIapService

    service_ids = fields.Many2many(
        'orb.iap.service', 'orb_iap_service_provider_rel', 'provider_id',
        'service_id', string='Services')


class OrbIapCall(models.Model):
    _name = 'orb.iap.call'
    _description = 'Provider Call Record (Compatibility)'
    _inherit = 'iap.call'
    _table = 'iap_call'
    _auto = False  # alias of iap.call; see OrbIapService

    service_id = fields.Many2one('orb.iap.service', required=True, readonly=True,
                                 ondelete='restrict', index=True)
    provider_id = fields.Many2one('orb.iap.provider', readonly=True,
                                  ondelete='set null', index=True)


class OrbIapProviderAdapter(models.AbstractModel):
    _name = 'orb.iap.provider.adapter'
    _description = 'Provider Adapter Registry (Compatibility)'
    _inherit = 'iap.provider.adapter'

    @api.model
    def execute(self, provider, payload):
        return super().execute(provider, payload)


class OrbIapRouter(models.AbstractModel):
    _name = 'orb.iap.router'
    _description = 'Multi-Provider Service Router (Compatibility)'
    _inherit = 'iap.router'

    @api.model
    def dispatch(self, service_code, payload=None, provider=None):
        """Legacy entry point; see ``iap.router.dispatch``."""
        return super().dispatch(service_code, payload, provider=provider)
