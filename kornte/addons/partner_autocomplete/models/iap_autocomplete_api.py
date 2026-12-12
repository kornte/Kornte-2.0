# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

import logging

from kornte import api, exceptions, models, modules, _
from kornte.addons.iap.tools import iap_tools
from requests.exceptions import HTTPError

_logger = logging.getLogger(__name__)


class IapAutocompleteApi(models.AbstractModel):
    _name = 'iap.autocomplete.api'
    _description = 'External Provider Partner Autocomplete API'

    @api.model
    def _contact_iap(self, local_endpoint, action, params, timeout=15):
        """Send autocomplete requests through the company-scoped provider router.

        No Odoo IAP endpoint, account token, or database UUID is sent. External
        providers for service key ``partner_autocomplete`` must accept this
        normalized payload and return the legacy autocomplete response shape.
        """
        if modules.module.current_test:
            raise exceptions.ValidationError(_('External autocomplete is unavailable in test mode.'))
        company = self.env.company
        if not company.partner_directory_external_enabled:
            raise exceptions.UserError(_('External directory search is disabled for this company.'))
        return self.env['iap.router'].dispatch('partner_autocomplete', {
            'endpoint': local_endpoint,
            'action': action,
            'params': dict(params or {}),
            'context': {
                'language': self.env.lang,
                'country_code': company.country_id.code,
                'zip': company.zip,
            },
            'timeout': timeout,
        })

    @api.model
    def _request_partner_autocomplete(self, action, params, timeout=15):
        """Return provider data or a stable, user-visible failure reason."""
        # The new directory uses the explicit, normalized search API instead.
        # Do not silently run obsolete domain/DUNS/GST enrichment paths.
        if action not in ('search_by_name', 'search_by_vat'):
            return False, _('Legacy automatic enrichment is unavailable. Select a directory result instead.')
        try:
            results = self._contact_iap('/api/dnb/1', action, params, timeout=timeout)
        except exceptions.ValidationError:
            return False, _('External autocomplete is unavailable in test mode.')
        except (ConnectionError, HTTPError, exceptions.AccessError, exceptions.UserError) as exception:
            _logger.warning('External autocomplete provider error: %s', type(exception).__name__)
            return False, _('The external autocomplete provider could not complete the request.')
        except iap_tools.InsufficientCreditError as exception:
            _logger.warning('External provider billing error: %s', type(exception).__name__)
            return False, _('The external provider reported a billing error.')
        return results, False
