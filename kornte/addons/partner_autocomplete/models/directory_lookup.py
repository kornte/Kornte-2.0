"""Company directory search: local under user permissions, optional external on demand."""
import re
from urllib.parse import urlsplit

from kornte import api, models, _
from kornte.exceptions import AccessError, UserError

MAX_RESULTS = 12
MAX_QUERY_LENGTH = 120


def _clean_text(value, limit=255):
    if not isinstance(value, str):
        return ''
    # No control characters or multiline strings enter form fields or labels.
    return ' '.join(value.split())[:limit]


def _safe_website(value):
    value = _clean_text(value, 255)
    if not value:
        return ''
    if '://' not in value:
        value = 'https://' + value
    try:
        parsed = urlsplit(value)
        if parsed.scheme.lower() not in ('http', 'https') or not parsed.hostname or parsed.username or parsed.password:
            return ''
        if any(char in value for char in ('\\', '<', '>', '"', "'")):
            return ''
        return value
    except ValueError:
        return ''


class PartnerDirectoryLookup(models.Model):
    _inherit = 'res.partner'

    @api.model
    def _directory_query(self, query, kind):
        if kind not in ('name', 'vat'):
            raise UserError(_('Choose a name or VAT / tax ID search.'))
        query = _clean_text(query, MAX_QUERY_LENGTH)
        if len(query) < 3:
            raise UserError(_('Enter at least three characters to search the company directory.'))
        return query

    @api.model
    def _directory_country(self, country_id):
        # False means company country; 0 deliberately means all countries.
        if country_id is False or country_id is None:
            return self.env.company.country_id
        if isinstance(country_id, bool) or not isinstance(country_id, int) or country_id < 0:
            raise UserError(_('Invalid directory country.'))
        if country_id == 0:
            return self.env['res.country']
        country = self.env['res.country'].browse(country_id).exists()
        if not country:
            raise UserError(_('The selected directory country does not exist.'))
        country.check_access('read')
        return country

    @api.model
    def _directory_suggestion(self, raw, source):
        if not isinstance(raw, dict):
            return False
        values = {}
        for key in ('name', 'street', 'street2', 'city', 'zip', 'vat',
                    'company_registry', 'email', 'phone'):
            if value := _clean_text(raw.get(key)):
                values[key] = value
        if not values.get('name'):
            return False
        if website := _safe_website(raw.get('website')):
            values['website'] = website
        country_code = _clean_text(raw.get('country_code'), 2).upper()
        if re.fullmatch(r'[A-Z]{2}', country_code):
            values['country_code'] = country_code
        state_code = _clean_text(raw.get('state_code'), 35).upper()
        if re.fullmatch(r'[A-Z0-9-]{1,35}', state_code or ''):
            values['state_code'] = state_code
        # Resolve only known, permitted locations; never accept provider-supplied IDs.
        values = self._iap_replace_location_codes(values)
        values['directory_source'] = _clean_text(source, 100)
        values['source_reference'] = _clean_text(raw.get('source_reference'), 100)
        return values

    @api.model
    def _directory_external_provider(self):
        if not self.env.company.partner_directory_external_enabled:
            return False
        router = self.env['iap.router']
        try:
            service = router._get_service('partner_autocomplete')
            router._check_access(service)
            provider = router._resolve_providers(service)[0]
        except (UserError, AccessError, IndexError):
            return False
        return provider if provider.adapter_code in ('gleif', 'generic_rest') else False

    @api.model
    def partner_directory_search(self, query, country_id=False, kind='name'):
        """Search local imported data only. No provider request occurs here."""
        query = self._directory_query(query, kind)
        country = self._directory_country(country_id)
        # Undo any adapter/router sudo: local directory records are searched as the caller.
        directory = self.env['partner.autocomplete.directory'].sudo(False)
        directory.check_access('read')
        domain = [('company_id', '=', self.env.company.id)]
        if country:
            domain.append(('country_id', '=', country.id))
        if kind == 'vat':
            vat_key = re.sub(r'[^A-Za-z0-9]', '', query).upper()
            if len(vat_key) < 3:
                raise UserError(_('Enter at least three letters or digits of the tax ID.'))
            domain.append(('vat_key', 'ilike', vat_key))
        else:
            domain.append(('name', 'ilike', query))
        suggestions = []
        for entry in directory.search(domain, limit=MAX_RESULTS):
            raw = {field: entry[field] for field in (
                'name', 'street', 'street2', 'city', 'zip', 'vat',
                'company_registry', 'email', 'phone', 'website', 'source_reference')}
            raw.update({'country_code': entry.country_id.code, 'state_code': entry.state_id.code})
            suggestion = self._directory_suggestion(raw, entry.source_name or _('Local directory'))
            if suggestion:
                suggestions.append(suggestion)
        return {
            'results': suggestions,
            'external_available': bool(self._directory_external_provider()),
            'country_filtered': bool(country),
        }

    @api.model
    def partner_directory_search_external(self, query, country_id=False, kind='name', user_confirmed=False):
        """Explicit user action. The search terms and country are sent externally.

        The flag records the caller's explicit assertion; integrations must
        obtain confirmation themselves and must not treat it as proof of a
        displayed dialog or as a durable consent record.
        """
        if user_confirmed is not True:
            raise AccessError(_('Confirm sharing the search with the external provider first.'))
        query = self._directory_query(query, kind)
        country = self._directory_country(country_id)
        # Require the same user access as the local search before a billable request.
        self.env['partner.autocomplete.directory'].sudo(False).check_access('read')
        provider = self._directory_external_provider()
        if not provider:
            raise UserError(_('External directory search is disabled or no compatible provider is configured for this company.'))
        if kind == 'vat' and provider.adapter_code == 'gleif':
            raise UserError(_('GLEIF supports legal-name search here, not VAT lookup. Search by company name instead.'))
        body = {'action': 'search_by_%s' % kind, 'query': query,
                'country_code': country.code if country else ''}
        result = self.env['iap.router'].dispatch('partner_autocomplete', {
            'body': body, 'user_confirmed': True,
        })
        if not isinstance(result, dict) or not isinstance(result.get('data'), list):
            raise UserError(_('The external directory returned an unsupported response.'))
        suggestions = []
        for raw in result['data'][:MAX_RESULTS]:
            suggestion = self._directory_suggestion(raw, 'GLEIF' if provider.adapter_code == 'gleif' else _('External directory'))
            if suggestion:
                suggestions.append(suggestion)
        return suggestions

    # Legacy autocomplete RPC entry points are local-only; VIES is not called.
    @api.model
    def autocomplete_by_name(self, query, query_country_id, timeout=15):
        return self.partner_directory_search(query, query_country_id, 'name')['results']

    @api.model
    def autocomplete_by_vat(self, vat, query_country_id, timeout=15):
        return self.partner_directory_search(vat, query_country_id, 'vat')['results']

class IapDirectoryPolicy(models.AbstractModel):
    _inherit = 'iap.router'

    @api.model
    def dispatch(self, service_key, payload=None, provider=None):
        if service_key == 'partner_autocomplete':
            if not self.env.company.partner_directory_external_enabled:
                raise AccessError(_('External directory search is disabled for this company.'))
            # The public router is also callable over RPC. Require a caller's
            # affirmative confirmation and a strictly minimal request shape.
            # This flag is an assertion, not proof that a human saw a dialog.
            if not isinstance(payload, dict) or set(payload) != {'body', 'user_confirmed'} or not isinstance(payload.get('body'), dict):
                raise UserError(_('The directory request has an unsupported format.'))
            if payload.get('user_confirmed') is not True:
                raise AccessError(_('Confirm sharing the search with the external provider first.'))
            body = payload['body']
            if set(body) != {'action', 'query', 'country_code'} or body.get('action') not in ('search_by_name', 'search_by_vat'):
                raise UserError(_('The directory request has an unsupported action.'))
            query = body.get('query')
            country = body.get('country_code')
            if not isinstance(query, str) or _clean_text(query, MAX_QUERY_LENGTH) != query or len(query) < 3:
                raise UserError(_('The directory request has an invalid search text.'))
            if not isinstance(country, str) or (country and not re.fullmatch(r'[A-Z]{2}', country)):
                raise UserError(_('The directory request has an invalid country code.'))
        return super().dispatch(service_key, payload=payload, provider=provider)
