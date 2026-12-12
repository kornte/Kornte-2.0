# -*- coding: utf-8 -*-
"""Dark mode trigger.

Kornte ERP never asks the browser for ``web.assets_web_dark``: ``ir.http.color_scheme()``
answers "light", and the preference that flips it ships with the paid edition. The browser cookie
``color_scheme`` (set by the user, or by ``static/src/js/dark_scheme.js`` when the operating system
asks for a dark colour scheme) is honoured here instead, so the native dark bundle is served and
every screen of this application — back office, portal and website — is dark.
"""
from kornte import models 
from kornte .http import request 


class IrHttp (models .AbstractModel ):
    _inherit ="ir.http"

    def color_scheme (self ):
        if request :
        # An application that offers its own light/dark choice to its own visitors
        # (Kornte Sign does, with ``kornte_sign_theme``) lists that cookie here, so one
        # choice drives every screen of the application.
            for name in ("color_scheme",):
                cookie =request .cookies .get (name )
                if cookie in ("light","dark"):
                    return cookie 
        return super ().color_scheme ()
