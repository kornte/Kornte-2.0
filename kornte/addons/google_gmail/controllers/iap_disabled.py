# -*- coding: utf-8 -*-
"""Reject the retired Odoo IAP OAuth callback route."""

from werkzeug.exceptions import Forbidden

from kornte import http

from .main import GoogleGmailController


class GoogleGmailIapDisabledController(GoogleGmailController):
    @http.route('/google_gmail/iap_confirm', type='http', auth='user')
    def google_gmail_iap_callback(self, **kwargs):
        raise Forbidden()
