# -*- coding: utf-8 -*-
# External-provider replacement for the former Odoo IAP lead-enrichment call.

from kornte import models, api


class IapEnrichApi(models.AbstractModel):
    _name = 'iap.enrich.api'
    _description = 'External Provider Lead Enrichment API'

    @api.model
    def _request_enrich(self, lead_emails):
        """Request lead enrichment through a company-configured provider.

        Configure a provider for service key ``reveal`` (for example, a
        Generic REST/JSON adapter pointed at the chosen enrichment vendor).
        No Odoo IAP account token, database UUID, or Odoo-hosted endpoint is
        used. The provider is responsible for returning the expected mapping
        from lead IDs to enrichment data.
        """
        return self.env['iap.router'].dispatch('reveal', {
            'domains': lead_emails,
        })
