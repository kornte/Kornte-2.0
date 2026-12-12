# -*- coding: utf-8 -*-
import json
import logging
import time
import uuid

from kornte import api, fields, models, _
from kornte.exceptions import AccessError, UserError

_logger = logging.getLogger(__name__)
_MAX_REQUEST_BYTES = 1_000_000


class IapRouter(models.AbstractModel):
    """Single dispatch entry point for every routed in-app service.

    Applications call::

        result = env['iap.router'].dispatch('assistant_chat', {...})
        result = env['iap.router'].dispatch('assistant_chat', {...}, provider='openai_main')
        result = env['iap.router'].dispatch('assistant_chat', {...}, provider=provider_record)

    Provider resolution order: explicit choice → calling user's preference
    → company preference → service default → provider sequence. When
    failover is enabled on the service, remaining providers are tried in
    sequence order after a failure. Every attempt is written to the
    metadata-only ``iap.call`` audit log; payloads are never logged.
    """
    _name = 'iap.router'
    _description = 'In-App Service Router'

    @api.model
    def dispatch(self, service_key, payload=None, provider=None):
        if payload is None:
            payload = {}
        if not isinstance(payload, dict):
            raise UserError(_('The service request must be a structured object.'))
        try:
            request_size = len(json.dumps(payload, ensure_ascii=False,
                                          default=str).encode('utf-8'))
        except (TypeError, ValueError):
            raise UserError(_('The service request contains unsupported values.')) from None
        if request_size > _MAX_REQUEST_BYTES:
            raise UserError(_('The service request is too large.'))
        service = self._get_service(service_key)
        self._check_access(service)
        if provider and not service.allow_user_choice and not self.env.su and not self.env.user.has_group('base.group_system'):
            raise AccessError(_('Provider choice is disabled for this service.'))
        providers = self._resolve_providers(service, provider)
        request_key = str(uuid.uuid4())
        for candidate in providers:
            started = time.monotonic()
            try:
                result = self.env['iap.provider.adapter'].sudo().execute(
                    candidate, payload, service=service)
                self._log_attempt(service, candidate, request_key, 'success',
                                  request_size, started, False)
                return result
            except Exception as exc:  # noqa: BLE001 - failover boundary
                error_type = type(exc).__name__
                self._log_attempt(service, candidate, request_key, 'failed',
                                  request_size, started, error_type)
                _logger.warning('Service provider call failed: service=%s '
                                'provider=%s error=%s', service.technical_name,
                                candidate.name, error_type)
                if not service.failover_enabled:
                    break
        raise UserError(_('All configured providers failed. Reference: %s') % request_key)

    @api.model
    def available_providers(self, service_key):
        """Provider choices for user interfaces of calling applications."""
        service = self._get_service(service_key)
        self._check_access(service)
        if not service.allow_user_choice and not self.env.su \
                and not self.env.user.has_group('base.group_system'):
            raise AccessError(_('Provider choice is disabled for this service.'))
        preferred_user, preferred_company = self._find_preferences(service)
        return [{
            'id': provider.id,
            'code': provider.code or '',
            'name': provider.name,
            'adapter_code': provider.adapter_code,
            'is_default': provider == service.default_provider_id,
            'is_user_preference': provider == preferred_user,
            'is_company_preference': provider == preferred_company,
        } for provider in self._active_providers_for_company(service)]

    @api.model
    def set_provider_preference(self, service_key, provider_ref, scope='user'):
        """Persist the caller's (or the company's) preferred provider."""
        service = self._get_service(service_key)
        self._check_access(service)
        if not service.allow_user_choice and scope == 'user':
            raise AccessError(_('Provider choice is disabled for this service.'))
        if scope == 'company' and not self.env.user.has_group(
                'base.group_system'):
            raise AccessError(_('Only provider managers can set the company preference.'))
        if scope not in ('user', 'company'):
            raise UserError(_('Unknown preference scope.'))
        provider = self._resolve_explicit_provider(service, provider_ref)
        if not provider:
            raise UserError(_('This provider is not available for the service in the current company.'))
        Preference = self.env['iap.provider.preference'].sudo()
        user = self.env.user if scope == 'user' else False
        existing = Preference.search([
            ('company_id', '=', self.env.company.id),
            ('service_id', '=', service.id),
            ('user_id', '=', user.id if user else False),
        ], limit=1)
        values = {'provider_id': provider.id}
        if existing:
            existing.write(values)
            return existing.id
        return Preference.create({
            'user_id': user.id if user else False,
            'company_id': self.env.company.id,
            'service_id': service.id,
            **values,
        }).id

    @api.model
    def _get_service(self, service_key):
        service = self.env['iap.service'].sudo().search([
            ('technical_name', '=', service_key), ('active', '=', True),
        ])
        service = service.filtered(
            lambda item: not item.company_id or item.company_id == self.env.company)
        if not service:
            raise UserError(_('This service is not configured.'))
        return service.sorted(key=lambda item: item.company_id != self.env.company)[0]

    @api.model
    def _check_access(self, service):
        if self.env.su or not service.allowed_group_ids:
            return
        if not (service.allowed_group_ids & self.env.user.all_group_ids):
            raise AccessError(_('You are not allowed to use this service.'))

    @api.model
    def _find_preferences(self, service):
        Preference = self.env['iap.provider.preference'].sudo()
        base_domain = [('company_id', '=', self.env.company.id),
                       ('service_id', '=', service.id)]
        # A preference saved while choice was enabled must not continue to
        # override company policy after an administrator disables choice.
        user_pref = (Preference.search(base_domain + [('user_id', '=', self.env.user.id)], limit=1)
                     if service.allow_user_choice else Preference.browse())
        company_pref = Preference.search(base_domain + [('user_id', '=', False)], limit=1)
        return (user_pref.provider_id if user_pref else self.env['iap.provider'],
                company_pref.provider_id if company_pref else self.env['iap.provider'])

    @api.model
    def _active_providers_for_company(self, service):
        """Never resolve or expose another company's provider credentials."""
        return service.provider_ids.filtered(
            lambda provider: provider.active and provider.company_id == self.env.company,
        ).sorted(key=lambda provider: (provider.sequence, provider.id))

    @api.model
    def _resolve_explicit_provider(self, service, provider_ref):
        if not provider_ref:
            return self.env['iap.provider']
        actives = self._active_providers_for_company(service)
        if isinstance(provider_ref, models.BaseModel):
            candidate = provider_ref
        elif isinstance(provider_ref, int):
            candidate = actives.filtered(lambda item: item.id == provider_ref)
        else:
            candidate = actives.filtered(
                lambda item: item.code == provider_ref or item.name == provider_ref)
        return candidate if candidate and candidate in actives else self.env['iap.provider']

    @api.model
    def _resolve_providers(self, service, provider_ref=None):
        actives = self._active_providers_for_company(service)
        if not actives:
            raise UserError(_('No active providers are configured for this service in the current company.'))
        ordered = []
        explicit = self._resolve_explicit_provider(service, provider_ref)
        if provider_ref and not explicit:
            raise UserError(_('The requested provider is not available for this company and service.'))
        if explicit:
            ordered.append(explicit)
        else:
            user_pref, company_pref = self._find_preferences(service)
            for candidate in (user_pref, company_pref, service.default_provider_id):
                if candidate and candidate in actives and candidate not in ordered:
                    ordered.append(candidate)
        for candidate in actives:
            if candidate not in ordered:
                ordered.append(candidate)
        return ordered

    @api.model
    def _log_attempt(self, service, provider, request_key, state, request_size,
                     started, error_type):
        self.env['iap.call'].sudo().create({
            'request_key': request_key,
            'service_id': service.id,
            'provider_id': provider.id,
            'company_id': self.env.company.id,
            'user_id': self.env.user.id,
            'state': state,
            'duration_ms': max(round((time.monotonic() - started) * 1000), 0),
            'request_size': request_size,
            'error_type': error_type or False,
        })
