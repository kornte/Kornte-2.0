# Part of Odoo. See LICENSE file for full copyright and licensing details.

from kornte import fields, models


class IapCall(models.Model):
    """Metadata-only audit record of a routed provider call.

    Request and response bodies are deliberately never stored — only the
    service, provider, user, outcome, timing and (on failure) the exception
    category.
    """
    _name = 'iap.call'
    _description = 'Provider Call Record'
    _order = 'create_date desc, id desc'

    request_key = fields.Char(required=True, readonly=True, index=True,
                              help='Shared by every attempt of a dispatched request.')
    service_id = fields.Many2one('iap.service', required=True, readonly=True,
                                 ondelete='restrict', index=True)
    service_key = fields.Char(related='service_id.technical_name', store=True,
                              index=True, string='Service Key')
    company_id = fields.Many2one('res.company', readonly=True, index=True,
                                 default=lambda self: self.env.company,
                                 help='Company that initiated the call; retained if a provider changes.')
    provider_id = fields.Many2one('iap.provider', readonly=True,
                                  ondelete='set null', index=True)
    user_id = fields.Many2one('res.users', readonly=True, ondelete='set null')
    state = fields.Selection([('success', 'Completed'), ('failed', 'Failed')],
                             required=True, readonly=True, index=True)
    duration_ms = fields.Integer(readonly=True)
    request_size = fields.Integer(readonly=True, string='Request Size (bytes)')
    error_type = fields.Char(readonly=True,
                             help='Exception category only; request and response '
                                  'content are never stored.')
