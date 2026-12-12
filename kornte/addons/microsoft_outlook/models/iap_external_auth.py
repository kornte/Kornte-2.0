# -*- coding: utf-8 -*-
"""Require direct Microsoft OAuth credentials; never use Odoo IAP as a proxy."""

from kornte import models, _
from kornte.exceptions import UserError


class MicrosoftOutlookMixinExternalOAuth(models.AbstractModel):
    _inherit = 'microsoft.outlook.mixin'

    _DEFAULT_OUTLOOK_IAP_ENDPOINT = ''

    def _require_microsoft_oauth_credentials(self):
        config = self.env['ir.config_parameter'].sudo()
        if not (config.get_param('microsoft_outlook_client_id')
                and config.get_param('microsoft_outlook_client_secret')):
            raise UserError(_(
                'Configure a Microsoft OAuth Client ID and Client Secret. '
                'Odoo-hosted Outlook IAP authentication is disabled.'
            ))

    def open_microsoft_outlook_uri(self):
        self._require_microsoft_oauth_credentials()
        return super().open_microsoft_outlook_uri()

    def _fetch_outlook_access_token(self, refresh_token):
        self._require_microsoft_oauth_credentials()
        return super()._fetch_outlook_access_token(refresh_token)

    def _fetch_outlook_token(self, grant_type, **values):
        self._require_microsoft_oauth_credentials()
        return super()._fetch_outlook_token(grant_type, **values)

    def _fetch_outlook_access_token_iap(self, refresh_token):
        raise UserError(_(
            'Odoo-hosted Outlook IAP authentication is disabled. '
            'Configure Microsoft OAuth credentials directly.'
        ))
