# -*- coding: utf-8 -*-
"""Reject the retired Odoo IAP OAuth callback route."""

from werkzeug.exceptions import Forbidden

from kornte import http

from .main import MicrosoftOutlookController


class MicrosoftOutlookIapDisabledController(MicrosoftOutlookController):
    @http.route('/microsoft_outlook/iap_confirm', type='http', auth='user')
    def microsoft_outlook_iap_callback(self, **kwargs):
        raise Forbidden()
