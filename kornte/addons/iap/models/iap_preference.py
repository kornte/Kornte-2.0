# Part of Odoo. See LICENSE file for full copyright and licensing details.

from kornte import api, fields, models, _
from kornte.exceptions import AccessError, ValidationError


class IapProviderPreference(models.Model):
    """Who prefers which provider for a service.

    A row without a user is the company-wide preference; a row with a user
    is that user's personal preference and wins over the company one. The
    router resolves: explicit choice → user preference → company
    preference → service default → provider sequence.
    """
    _name = 'iap.provider.preference'
    _description = 'Provider Preference'
    _order = 'service_id, user_id, id'

    user_id = fields.Many2one('res.users', index=True, ondelete='cascade',
                              help='Empty for the company-wide preference.')
    company_id = fields.Many2one('res.company', required=True, index=True,
                                 default=lambda self: self.env.company)
    service_id = fields.Many2one('iap.service', required=True, index=True,
                                 ondelete='cascade')
    provider_id = fields.Many2one('iap.provider', required=True,
                                  ondelete='cascade')
    scope = fields.Selection([('user', 'User'), ('company', 'Company')],
                             compute='_compute_scope', string='Scope')
    name = fields.Char(compute='_compute_name')

    @api.model
    def _check_assignment(self, values):
        """Validate the *resulting* scope before any non-sudo mutation.

        Record rules check the old row on write, so they alone do not prevent
        an owner from transferring that row to another user or company. Direct
        ORM calls must also respect the router's user-choice and group policy.
        """
        company_id = values.get('company_id')
        if (not isinstance(company_id, int) or isinstance(company_id, bool)
                or company_id not in self.env.companies.ids):
            raise AccessError(_('The preference company is not in your allowed companies.'))
        if self.env.user.has_group('base.group_system'):
            return
        if values.get('user_id') != self.env.uid:
            raise AccessError(_('You may only manage your own provider preference.'))
        service_id = values.get('service_id')
        provider_id = values.get('provider_id')
        if any(not isinstance(value, int) or isinstance(value, bool) or value <= 0
               for value in (service_id, provider_id)):
            raise AccessError(_('Select an allowed service and provider.'))
        service = self.env['iap.service'].sudo().browse(service_id).exists()
        provider = self.env['iap.provider'].sudo().browse(provider_id).exists()
        if (not service or not service.active or not service.allow_user_choice
                or (service.company_id and service.company_id.id != company_id)):
            raise AccessError(_('User provider choice is not available for this service.'))
        self.env['iap.router']._check_access(service)
        if (not provider or not provider.active or provider.company_id.id != company_id
                or provider not in service.provider_ids):
            raise AccessError(_('This provider is not available for the service and company.'))

    @api.model_create_multi
    def create(self, vals_list):
        if not self.env.su:
            defaults = self.default_get(['company_id', 'user_id', 'service_id', 'provider_id'])
            for values in vals_list:
                self._check_assignment({**defaults, **values})
        return super().create(vals_list)

    def write(self, vals):
        if not self.env.su:
            # Check the original rows as well as the resulting assignment.
            self.check_access('write')
            for preference in self:
                values = {
                    'company_id': preference.company_id.id,
                    'user_id': preference.user_id.id,
                    'service_id': preference.service_id.id,
                    'provider_id': preference.provider_id.id,
                }
                values.update(vals)
                self._check_assignment(values)
        return super().write(vals)

    @api.depends('user_id')
    def _compute_scope(self):
        for preference in self:
            preference.scope = 'user' if preference.user_id else 'company'

    @api.depends('service_id', 'provider_id', 'user_id')
    def _compute_name(self):
        for preference in self:
            who = preference.user_id.name if preference.user_id else _('Company')
            preference.name = _('%s: %s → %s', who, preference.service_id.name,
                                preference.provider_id.name)

    @api.constrains('company_id', 'service_id', 'provider_id')
    def _check_provider_usable(self):
        for preference in self:
            if preference.provider_id.company_id != preference.company_id:
                raise ValidationError(_('The provider belongs to another company.'))
            if preference.provider_id not in preference.service_id.provider_ids:
                raise ValidationError(_('The provider is not available for this service.'))

    @api.constrains('user_id', 'company_id', 'service_id')
    def _check_single_preference(self):
        for preference in self:
            duplicate = self.search_count([
                ('id', '!=', preference.id),
                ('company_id', '=', preference.company_id.id),
                ('service_id', '=', preference.service_id.id),
                ('user_id', '=', preference.user_id.id),
            ])
            if duplicate:
                raise ValidationError(_('There is already a preference for this service and scope.'))
