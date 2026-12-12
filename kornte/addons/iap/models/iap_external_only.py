# -*- coding: utf-8 -*-
"""Disable Odoo-hosted credit services while retaining local provider routing."""
import secrets

from kornte import api, fields, models, _
from kornte.exceptions import UserError, ValidationError


class IapProviderExternalOnly(models.Model):
    _inherit = 'iap.provider'

    @api.model
    def fields_get(self, allfields=None, attributes=None):
        """Keep the retired Odoo-credit adapter out of provider selectors.

        The canonical adapter field is defined by the provider model. Filtering
        the legacy entry in metadata avoids redeclaring its Selection field,
        which both caused registry warnings and also leaked the retired choice
        through the orb.iap.provider compatibility alias.
        """
        result = super().fields_get(allfields=allfields, attributes=attributes)
        adapter_field = result.get('adapter_code')
        if adapter_field and 'selection' in adapter_field:
            adapter_field['selection'] = [
                (code, label)
                for code, label in adapter_field['selection']
                if code != 'kornte_credits'
            ]
        return result

    @api.constrains('adapter_code')
    def _check_external_provider_adapter(self):
        if self.filtered(lambda record: record.adapter_code == 'kornte_credits'):
            raise ValidationError(_(
                'Odoo-hosted credit services are disabled. Configure an external provider instead.'
            ))

    def action_test_connection(self):
        if self.filtered(lambda record: record.adapter_code == 'kornte_credits'):
            raise UserError(_('Odoo-hosted credit services are disabled. Configure an external provider instead.'))
        return super().action_test_connection()


class IapProviderAdapterExternalOnly(models.AbstractModel):
    _inherit = 'iap.provider.adapter'

    @api.model
    def _adapter_registry(self):
        registry = super()._adapter_registry()
        registry.pop('kornte_credits', None)
        return registry

    @api.model
    def _execute_kornte_credits(self, provider, payload, service=None):
        # Block even an explicit/private call that bypasses adapter lookup.
        raise UserError(_('Odoo-hosted credit services are disabled. Configure an external provider instead.'))


class IapRouterExternalOnly(models.AbstractModel):
    _inherit = 'iap.router'

    @api.model
    def _resolve_providers(self, service, provider_ref=None):
        providers = super()._resolve_providers(service, provider_ref=provider_ref)
        # Do not duplicate billable SMS or disclose a directory query to a
        # second provider after an ambiguous failure.
        return providers[:1] if service.technical_name in ('sms', 'partner_autocomplete') else providers


class IapAccountExternalOnly(models.Model):
    _inherit = 'iap.account'

    def web_read(self, *args, **kwargs):
        # Do not query the remote IAP account service when opening account rows.
        return super().web_read(*args, **kwargs)

    def _get_account_information_from_iap(self):
        # The legacy account balance/state fields are retained for data
        # compatibility, but are no longer synchronized with an Odoo server.
        return None

    def write(self, vals):
        # Suppress the legacy remote warning-alert synchronization in the base
        # model. Provider credentials and status are managed locally instead.
        return super(IapAccountExternalOnly, self.with_context(disable_iap_update=True)).write(vals)

    def action_rotate_token(self):
        self.ensure_one()
        self.with_context(disable_iap_update=True).write({
            'account_token': secrets.token_urlsafe(32)[:43],
        })
        return True

    def _external_provider_action(self):
        service = self.service_id if len(self) == 1 else self.env['iap.service']
        domain = [('company_id', '=', self.env.company.id)]
        if service:
            domain.append(('service_ids', 'in', service.ids))
        return {
            'type': 'ir.actions.act_window',
            'name': _('External Service Providers'),
            'res_model': 'iap.provider',
            'view_mode': 'list,form',
            'domain': domain,
            'context': {'default_company_id': self.env.company.id},
        }

    def action_manage(self):
        return self._external_provider_action()

    def action_buy_credits(self):
        return self._external_provider_action()

    @api.model
    def get_credits_url(self, service_name, account_token=None):
        # Existing callers receive a local setup link, never a vendor URL.
        return '/web#model=iap.provider&view_type=list'

    @api.model
    def action_open_service_providers(self, service_name=False):
        if not self.env.user.has_group('base.group_system'):
            raise UserError(_('Only administrators can manage service providers.'))
        domain = [('company_id', '=', self.env.company.id)]
        context = {'default_company_id': self.env.company.id}
        if service_name:
            service = self.env['iap.router']._get_service(service_name)
            domain.append(('service_ids', 'in', service.ids))
            context['default_service_ids'] = [(6, 0, service.ids)]
        return {
            'type': 'ir.actions.act_window',
            'name': _('Service Providers'),
            'res_model': 'iap.provider',
            'view_mode': 'list,form',
            'domain': domain,
            'context': context,
        }

    @api.model
    def action_view_my_services(self):
        return {
            'type': 'ir.actions.act_window',
            'name': _('External Services'),
            'res_model': 'iap.service',
            'view_mode': 'list,form',
        }

    @api.model
    def get_credits(self, service_name):
        # External providers own their billing balances; no Odoo credit query.
        return -1

    @api.model
    def get_config_account_url(self):
        if not self.env.user.has_group('base.group_no_one'):
            return False
        return '/web#model=iap.provider&view_type=list'
