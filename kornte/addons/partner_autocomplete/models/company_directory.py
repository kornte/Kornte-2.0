# Company-directory records are local data, separate from existing contacts.
import re

from kornte import api, fields, models, _
from kornte.exceptions import ValidationError


class PartnerAutocompleteDirectory(models.Model):
    _name = 'partner.autocomplete.directory'
    _description = 'Company Directory Entry'
    _order = 'name, id'

    name = fields.Char(required=True, index=True, string='Company Name')
    company_id = fields.Many2one(
        'res.company', required=True, default=lambda self: self.env.company,
        index=True, string='Owning Company', ondelete='cascade')
    active = fields.Boolean(default=True)
    country_id = fields.Many2one('res.country', string='Country')
    state_id = fields.Many2one('res.country.state', string='State / County',
                               domain="[('country_id', '=', country_id)]")
    street = fields.Char()
    street2 = fields.Char()
    city = fields.Char()
    zip = fields.Char(string='Postal Code')
    vat = fields.Char(string='VAT / Tax ID')
    vat_key = fields.Char(compute='_compute_vat_key', store=True, index=True)
    company_registry = fields.Char(string='Company Registration Number')
    email = fields.Char()
    phone = fields.Char()
    website = fields.Char()
    source_name = fields.Char(string='Source / Dataset')
    source_reference = fields.Char(string='Source Reference')

    @api.depends('vat')
    def _compute_vat_key(self):
        for entry in self:
            entry.vat_key = re.sub(r'[^A-Za-z0-9]', '', entry.vat or '').upper()

    @api.constrains('country_id', 'state_id')
    def _check_country_state(self):
        for entry in self:
            if entry.state_id and entry.state_id.country_id != entry.country_id:
                raise ValidationError(_('The state / county must belong to the selected country.'))
