# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

from kornte import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    partner_directory_external_enabled = fields.Boolean(
        related='company_id.partner_directory_external_enabled', readonly=False,
        string='Allow explicit external directory searches')

    def action_manage_company_directory_providers(self):
        return self.env['iap.account'].action_open_service_providers('partner_autocomplete')
