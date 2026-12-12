# Part of Odoo. See LICENSE file for full copyright and licensing details.

from kornte import api, fields, models, _
from kornte.exceptions import ValidationError


class IapService(models.Model):
    """Unified in-app service.

    A service is the stable, application-facing key (``technical_name``) that
    other modules call. It routes to company-scoped ``iap.provider`` records
    with optional user/company preferences. Providers manage their own billing;
    the old credit-account fields remain only for existing database records.
    """
    _name = 'iap.service'
    _description = 'In-App Service'
    _inherit = ['mail.thread']
    _order = 'name, id'

    name = fields.Char(required=True, tracking=True)
    technical_name = fields.Char(readonly=True, required=True, index=True,
                                 string='Service Key',
                                 help='Stable key used by calling applications.')
    description = fields.Char(translate=True)
    unit_name = fields.Char(translate=True, default='Credits')
    integer_balance = fields.Boolean()
    category = fields.Selection([
        ('ai', 'Artificial Intelligence'),
        ('messaging', 'Messaging'),
        ('documents', 'Document Processing'),
        ('speech', 'Speech and Audio'),
        ('credits', 'Legacy Service'),
        ('other', 'Other Service'),
    ], required=True, default='other', tracking=True)
    active = fields.Boolean(default=True, tracking=True)
    company_id = fields.Many2one(
        'res.company', index=True, tracking=True,
        help='Leave empty for a service shared by all companies.')

    # -- Provider routing -------------------------------------------------
    provider_ids = fields.Many2many(
        'iap.provider', 'orb_iap_service_provider_rel', 'service_id', 'provider_id',
        string='Available Providers',
        help='Providers that can fulfil this service. The physical relation '
             'keeps its historical name so existing links survive upgrades.')
    default_provider_id = fields.Many2one(
        'iap.provider', string='Default Provider',
        help='Used when neither the caller nor a preference picks a provider.')
    allow_user_choice = fields.Boolean(
        string='Allow Provider Choice', default=True,
        help='When enabled, users and applications may choose among the '
             'available providers and save their own preference.')
    failover_enabled = fields.Boolean(
        string='Try the Next Provider on Failure', default=True)
    allowed_group_ids = fields.Many2many(
        'res.groups', 'orb_iap_service_group_rel', 'service_id', 'group_id',
        string='Allowed User Groups',
        default=lambda self: [(6, 0, [self.env.ref('base.group_user').id])],
        help='Users must belong to at least one of these groups to call the '
             'service through the provider router. Leave empty to allow everyone.')
    call_count = fields.Integer(compute='_compute_call_count', string='Calls')

    _unique_technical_name = models.Constraint(
        'UNIQUE(technical_name)',
        'Only one service can exist with a specific technical_name',
    )

    @api.constrains('technical_name')
    def _check_technical_name(self):
        for service in self:
            if service.technical_name and not service.technical_name.replace('_', '').replace('-', '').isalnum():
                raise ValidationError(_('Use letters, numbers, hyphens, and underscores in the service key.'))

    @api.constrains('company_id', 'provider_ids', 'default_provider_id')
    def _check_provider_companies(self):
        for service in self:
            if service.company_id and any(
                    provider.company_id != service.company_id for provider in service.provider_ids):
                raise ValidationError(_('A service can only use providers configured for the same company.'))
            if service.default_provider_id and service.default_provider_id not in service.provider_ids:
                raise ValidationError(_('The default provider must be one of the available providers.'))

    @api.depends('technical_name')
    @api.depends_context('company')
    def _compute_call_count(self):
        Call = self.env['iap.call'].sudo()
        for service in self:
            service.call_count = Call.search_count([
                ('service_id', '=', service.id), ('company_id', '=', self.env.company.id),
            ])

    def action_view_calls(self):
        self.ensure_one()
        action = self.env.ref('iap.action_iap_provider_calls').read()[0]
        action['domain'] = [('service_id', '=', self.id)]
        action['display_name'] = _('Calls — %s', self.name)
        return action
