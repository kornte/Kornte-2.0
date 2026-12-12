# -*- coding: utf-8 -*-
"""Require direct Google OAuth credentials; never use Odoo IAP as a proxy."""

from kornte import models, _
from kornte.exceptions import UserError


class GoogleGmailMixinExternalOAuth(models.AbstractModel):
    _inherit = 'google.gmail.mixin'

    _DEFAULT_GMAIL_IAP_ENDPOINT = ''

    def _require_google_oauth_credentials(self):
        config = self.env['ir.config_parameter'].sudo()
        if not (config.get_param('google_gmail_client_id')
                and config.get_param('google_gmail_client_secret')):
            raise UserError(_(
                'Configure a Google OAuth Client ID and Client Secret. '
                'Odoo-hosted Gmail IAP authentication is disabled.'
            ))

    def open_google_gmail_uri(self):
        self._require_google_oauth_credentials()
        return super().open_google_gmail_uri()

    def _fetch_gmail_access_token(self, refresh_token):
        self._require_google_oauth_credentials()
        return super()._fetch_gmail_access_token(refresh_token)

    def _fetch_gmail_token(self, grant_type, **values):
        self._require_google_oauth_credentials()
        return super()._fetch_gmail_token(grant_type, **values)

    def _fetch_gmail_access_token_iap(self, refresh_token):
        raise UserError(_(
            'Odoo-hosted Gmail IAP authentication is disabled. '
            'Configure Google OAuth credentials directly.'
        ))
