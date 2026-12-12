"""Optional, explicitly configured GLEIF LEI legal-name directory adapter."""
import json
import re

import requests

from kornte import api, fields, models, _
from kornte.exceptions import AccessError, UserError, ValidationError

GLEIF_ENDPOINT = 'https://api.gleif.org/api/v1/lei-records'
MAX_BYTES = 2_000_000


class IapProviderGLEIF(models.Model):
    _inherit = 'iap.provider'

    adapter_code = fields.Selection(selection_add=[('gleif', 'GLEIF Legal Entity Directory')],
                                    ondelete={'gleif': 'set default'})

    @api.constrains('adapter_code', 'service_ids')
    def _check_gleif_services(self):
        for provider in self.filtered(lambda p: p.adapter_code == 'gleif'):
            if any(service.technical_name != 'partner_autocomplete' for service in provider.service_ids):
                raise ValidationError(_('GLEIF providers can only serve Partner Autocomplete.'))

    def action_test_connection(self):
        self.ensure_one()
        if self.adapter_code != 'gleif':
            return super().action_test_connection()
        if not self.env.user.has_group('base.group_system'):
            raise AccessError(_('Only administrators can test service providers.'))
        result = self.env['iap.provider.adapter'].sudo().execute(self, {'body': {
            'action': 'search_by_name', 'query': 'Global Legal Entity Identifier Foundation',
            'country_code': '',
        }})
        if not result.get('data'):
            raise UserError(_('GLEIF replied but returned no test record. Check the provider and try later.'))
        return {'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'type': 'success', 'message': _('GLEIF replied to a live legal-name test.')}}


class IapProviderAdapterGLEIF(models.AbstractModel):
    _inherit = 'iap.provider.adapter'

    @api.model
    def _adapter_registry(self):
        return {**super()._adapter_registry(), 'gleif': self._execute_gleif}

    @api.model
    def _execute_gleif(self, provider, payload, service=None):
        if service and service.technical_name != 'partner_autocomplete':
            raise UserError(_('GLEIF is only available for partner directory search.'))
        body = payload.get('body') if isinstance(payload.get('body'), dict) else {}
        query = body.get('query')
        country = body.get('country_code') or ''
        if body.get('action') != 'search_by_name' or not isinstance(query, str) or not 3 <= len(query) <= 120:
            raise UserError(_('GLEIF requires a legal company name of at least three characters.'))
        if not isinstance(country, str) or (country and not re.fullmatch(r'[A-Z]{2}', country)):
            raise UserError(_('GLEIF country must be a two-letter country code.'))
        params = {'filter[entity.legalName]': query, 'page[size]': 12}
        if country:
            params['filter[entity.legalAddress.country]'] = country
        response = None
        try:
            response = requests.get(
                GLEIF_ENDPOINT, params=params,
                headers={'Accept': 'application/vnd.api+json', 'User-Agent': 'KornteERP-directory/1.0'},
                timeout=min(provider.timeout_seconds, 30), allow_redirects=False, stream=True)
            if not 200 <= response.status_code < 300:
                raise ValueError('Unexpected directory HTTP status')
            declared_size = int(response.headers.get('Content-Length', '0') or 0)
            if declared_size > MAX_BYTES:
                raise ValueError('Directory response too large')
            chunks, total = [], 0
            for chunk in response.iter_content(chunk_size=64_000):
                total += len(chunk)
                if total > MAX_BYTES:
                    raise ValueError('Directory response too large')
                chunks.append(chunk)
            document = json.loads(b''.join(chunks))
            if not isinstance(document, dict) or not isinstance(document.get('data'), list):
                raise ValueError('Invalid directory response')
        except Exception as exc:
            provider.sudo().write({'last_error_at': fields.Datetime.now(),
                                   'last_error_type': type(exc).__name__})
            raise UserError(_('GLEIF is unavailable or rate-limited. Try again later.')) from None
        finally:
            if response is not None:
                response.close()
        rows = []
        for record in document['data'][:12]:
            if not isinstance(record, dict) or not isinstance(record.get('attributes'), dict):
                continue
            attr = record['attributes']
            entity = attr.get('entity') if isinstance(attr.get('entity'), dict) else {}
            legal_name = entity.get('legalName') if isinstance(entity.get('legalName'), dict) else {}
            address = entity.get('legalAddress') if isinstance(entity.get('legalAddress'), dict) else {}
            lines = address.get('addressLines') if isinstance(address.get('addressLines'), list) else []
            rows.append({
                'name': legal_name.get('name'),
                'street': lines[0] if len(lines) > 0 else '',
                'street2': lines[1] if len(lines) > 1 else '',
                'city': address.get('city'), 'zip': address.get('postalCode'),
                'country_code': address.get('country'), 'state_code': address.get('region'),
                'company_registry': entity.get('registeredAs'),
                'source_reference': ('LEI ' + attr['lei']) if isinstance(attr.get('lei'), str) else '',
            })
        provider.sudo().write({'last_success_at': fields.Datetime.now(), 'last_error_type': False})
        return {'data': rows, 'provider': 'GLEIF'}
