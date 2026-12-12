# -*- coding: utf-8 -*-
import ipaddress
import json
import logging
from urllib.parse import urlparse

import requests

from kornte import api, fields, models, _
from kornte.addons.iap.tools import iap_tools
from kornte.exceptions import AccessError, UserError, ValidationError
from kornte.tools.urls import urljoin

_logger = logging.getLogger(__name__)


def _check_public_https_endpoint(url):
    """Reject obvious local/vendor endpoints; network egress controls are still required."""
    parsed = urlparse(url or '')
    if parsed.scheme != 'https' or not parsed.hostname or parsed.username or parsed.password:
        raise ValidationError(_('Configure a trusted HTTPS provider endpoint without embedded credentials.'))
    hostname = parsed.hostname.lower().rstrip('.')
    if any(hostname == domain or hostname.endswith('.' + domain)
           for domain in ('odoo.com', 'orbinet.com')):
        raise ValidationError(_('The former hosted service is disabled. Configure a different provider.'))
    try:
        literal_ip = ipaddress.ip_address(hostname)
    except ValueError:
        literal_ip = None
    if hostname in ('localhost', '127.0.0.1', '::1') or hostname.endswith('.local') or (
            literal_ip and (literal_ip.is_private or literal_ip.is_loopback
                            or literal_ip.is_link_local or literal_ip.is_reserved)):
        raise ValidationError(_('Local and private development endpoints are not accepted.'))


class IapProvider(models.Model):
    """A provider that can fulfil one or more ``iap.service`` records.

    Providers are company-scoped configuration: endpoint, model and the
    *name* of the system parameter holding the credential (the credential
    itself is never stored on this record). Which adapter talks to the
    provider is selected with ``adapter_code`` and executed through the
    ``iap.provider.adapter`` registry, which other modules can extend.
    """
    _name = 'iap.provider'
    _description = 'Service Provider'
    _inherit = ['mail.thread']
    _order = 'sequence, name, id'

    name = fields.Char(required=True, tracking=True)
    code = fields.Char(index=True, tracking=True,
                       help='Optional stable key applications can use to request this provider explicitly.')
    adapter_code = fields.Selection([
        ('mock', 'Test Provider (No External Call)'),
        ('openai_compatible', 'OpenAI-Compatible Chat API'),
        ('anthropic', 'Anthropic Messages API'),
        ('generic_rest', 'Generic REST/JSON API'),
        ('kornte_credits', 'Kornte Credits (In-App Purchases)'),
    ], required=True, default='mock', tracking=True, string='Provider Type')
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True, tracking=True)
    company_id = fields.Many2one('res.company', required=True,
                                 default=lambda self: self.env.company, index=True)
    service_ids = fields.Many2many(
        'iap.service', 'orb_iap_service_provider_rel', 'provider_id', 'service_id',
        string='Services')
    model_name = fields.Char(string='Model or Service Name')
    base_url = fields.Char(
        string='Provider Endpoint',
        help='Use an HTTPS endpoint for a trusted provider. Redirects are not followed.')
    credential_parameter = fields.Char(
        string='Credential Setting Key',
        help='Name of the system setting that stores the API credential. '
             'The credential itself is not stored on this record.')
    credit_service_name = fields.Char(
        string='Credit Service Key',
        help='For Kornte Credits providers: technical name of the credit '
             'service to charge. Defaults to the key of the called service.')
    timeout_seconds = fields.Integer(default=25, required=True)
    last_success_at = fields.Datetime(readonly=True)
    last_error_at = fields.Datetime(readonly=True)
    last_error_type = fields.Char(readonly=True)
    health_state = fields.Selection([
        ('unknown', 'Not Tested'), ('ok', 'Operational'), ('error', 'Failing'),
    ], compute='_compute_health_state', string='Health')

    @api.depends('last_success_at', 'last_error_at')
    def _compute_health_state(self):
        for provider in self:
            if provider.last_error_at and (not provider.last_success_at
                                           or provider.last_error_at > provider.last_success_at):
                provider.health_state = 'error'
            elif provider.last_success_at:
                provider.health_state = 'ok'
            else:
                provider.health_state = 'unknown'

    @api.constrains('code', 'company_id')
    def _check_code_unique(self):
        for provider in self:
            if provider.code and self.search_count([
                    ('id', '!=', provider.id), ('code', '=', provider.code),
                    ('company_id', '=', provider.company_id.id)]):
                raise ValidationError(_('Provider keys must be unique within a company.'))

    @api.constrains('company_id', 'service_ids')
    def _check_service_companies(self):
        for provider in self:
            if any(service.company_id and service.company_id != provider.company_id
                   for service in provider.service_ids):
                raise ValidationError(_('A provider can only serve services configured for the same company.'))

    @api.constrains('base_url', 'adapter_code', 'timeout_seconds', 'model_name', 'credential_parameter')
    def _check_provider_configuration(self):
        for provider in self:
            if provider.timeout_seconds < 1 or provider.timeout_seconds > 300:
                raise ValidationError(_('Provider timeout must be between 1 and 300 seconds.'))
            if provider.adapter_code in ('openai_compatible', 'anthropic'):
                _check_public_https_endpoint(provider.base_url)
                if not provider.model_name or not provider.credential_parameter:
                    raise ValidationError(_('Set the provider model and credential setting key.'))
            elif provider.adapter_code == 'generic_rest':
                _check_public_https_endpoint(provider.base_url)

    def action_test_connection(self):
        self.ensure_one()
        if not self.env.user.has_group('base.group_system'):
            raise AccessError(_('Only administrators can test service providers.'))
        self._check_provider_configuration()
        if self.adapter_code == 'generic_rest':
            if self.credential_parameter:
                self.env['iap.provider.adapter'].sudo()._credentials(self)
            return {
                'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'type': 'warning', 'sticky': True,
                           'message': _('Configuration checked locally. The remote endpoint has not been contacted or verified.')},
            }
        if self.adapter_code == 'mock':
            return {
                'type': 'ir.actions.client', 'tag': 'display_notification',
                'params': {'type': 'info', 'message': _('Test provider only; no network request was made.')},
            }
        if self.adapter_code == 'kornte_credits':
            raise UserError(_('Credit-cloud providers are disabled.'))
        # This is a real, potentially billable API call for chat adapters.
        self.env['iap.provider.adapter'].sudo().execute(
            self, {'messages': [{'role': 'user', 'content': 'Reply with OK'}], 'max_tokens': 5})
        return {
            'type': 'ir.actions.client', 'tag': 'display_notification',
            'params': {'type': 'success', 'message': _('The provider replied to the test request.')},
        }



class IapProviderAdapter(models.AbstractModel):
    """Adapter registry: maps ``iap.provider.adapter_code`` to a callable.

    Other modules extend the framework by inheriting this model, adding
    their code to the provider ``adapter_code`` selection
    (``selection_add``) and to :meth:`_adapter_registry`. Adapters receive
    the provider record and the request payload, and return a plain dict.
    Request and response bodies are never logged by the framework.
    """
    _name = 'iap.provider.adapter'
    _description = 'Provider Adapter Registry'

    @api.model
    def _adapter_registry(self):
        return {
            'mock': self._execute_mock,
            'openai_compatible': self._execute_openai_compatible,
            'anthropic': self._execute_anthropic,
            'generic_rest': self._execute_generic_rest,
            'kornte_credits': self._execute_kornte_credits,
        }

    @api.model
    def execute(self, provider, payload, service=None):
        handler = self._adapter_registry().get(provider.adapter_code)
        if not handler:
            raise UserError(_('No adapter is installed for this provider.'))
        return handler(provider, payload, service=service)

    # -- shared helpers ----------------------------------------------------
    @api.model
    def _credentials(self, provider):
        credential = self.env['ir.config_parameter'].sudo().get_param(provider.credential_parameter)
        if not credential:
            raise UserError(_('The provider credential setting is empty.'))
        return credential

    @api.model
    def _request(self, provider, url, headers, body):
        # Revalidate at execution too: existing database rows may predate the guard.
        _check_public_https_endpoint(url)
        response = False
        try:
            response = requests.post(url, headers=headers, json=body,
                                     timeout=provider.timeout_seconds,
                                     allow_redirects=False, stream=True)
            if not 200 <= response.status_code < 300:
                raise ValueError('Unexpected provider HTTP status')
            declared_size = int(response.headers.get('Content-Length', '0') or 0)
            if declared_size > 5_000_000:
                raise ValueError('Provider response too large')
            chunks, total_size = [], 0
            for chunk in response.iter_content(chunk_size=64_000):
                total_size += len(chunk)
                if total_size > 5_000_000:
                    raise ValueError('Provider response too large')
                chunks.append(chunk)
            data = json.loads(b''.join(chunks))
        except Exception as exc:
            provider.sudo().write({'last_error_at': fields.Datetime.now(),
                                   'last_error_type': type(exc).__name__})
            raise UserError(_('The provider request could not be completed. '
                              'Check provider health and try again.')) from None
        finally:
            if response is not False and response is not None:
                response.close()
        provider.sudo().write({'last_success_at': fields.Datetime.now(), 'last_error_type': False})
        return data

    # -- built-in adapters ---------------------------------------------------
    @api.model
    def _execute_mock(self, provider, payload, service=None):
        return {'text': payload.get('mock_response', 'Test provider response'),
                'provider': provider.name}

    @api.model
    def _execute_openai_compatible(self, provider, payload, service=None):
        if not isinstance(payload.get('messages'), list):
            raise UserError(_('A message list is required for this service.'))
        body = {'model': provider.model_name, 'messages': payload['messages']}
        for key in ('temperature', 'max_tokens', 'top_p'):
            if key in payload:
                body[key] = payload[key]
        data = self._request(provider, provider.base_url, {
            'Authorization': 'Bearer %s' % self._credentials(provider),
            'Content-Type': 'application/json',
        }, body)
        try:
            text = data['choices'][0]['message']['content']
        except (KeyError, IndexError, TypeError):
            raise UserError(_('The provider returned an unexpected response.')) from None
        return {'text': text, 'provider': provider.name,
                'model': data.get('model', provider.model_name)}

    @api.model
    def _execute_anthropic(self, provider, payload, service=None):
        messages = payload.get('messages')
        if not isinstance(messages, list):
            raise UserError(_('A message list is required for this service.'))
        body = {'model': provider.model_name, 'messages': messages,
                'max_tokens': payload.get('max_tokens', 1024)}
        if 'system' in payload:
            body['system'] = payload['system']
        if 'temperature' in payload:
            body['temperature'] = payload['temperature']
        data = self._request(provider, provider.base_url, {
            'x-api-key': self._credentials(provider),
            'anthropic-version': '2023-06-01',
            'content-type': 'application/json',
        }, body)
        try:
            text = '\n'.join(block['text'] for block in data['content'] if block.get('type') == 'text')
        except (KeyError, TypeError):
            raise UserError(_('The provider returned an unexpected response.')) from None
        return {'text': text, 'provider': provider.name,
                'model': data.get('model', provider.model_name)}

    @api.model
    def _execute_generic_rest(self, provider, payload, service=None):
        """POST JSON to the provider endpoint.

        Payload keys: ``body`` (JSON body, defaults to the payload itself),
        ``path`` (appended to the endpoint), ``headers`` (Accept or Accept-Language only).
        The parsed JSON response is returned as-is; non-object responses
        are wrapped in ``{'result': ...}``.
        """
        url = provider.base_url
        path = payload.get('path')
        if path:
            if not path.startswith('/'):
                raise UserError(_('The provider path must start with a slash.'))
            url = urljoin(url.rstrip('/') + '/', path.lstrip('/'))
        headers = {'Content-Type': 'application/json'}
        if provider.credential_parameter:
            headers['Authorization'] = 'Bearer %s' % self._credentials(provider)
        extra_headers = payload.get('headers') or {}
        if not isinstance(extra_headers, dict) or any(
                not isinstance(key, str) or key.lower() not in ('accept', 'accept-language')
                for key in extra_headers):
            raise UserError(_('Only Accept and Accept-Language request headers can be supplied.'))
        headers.update(extra_headers)
        body = payload.get('body')
        if body is None:
            body = {key: value for key, value in payload.items()
                    if key not in ('path', 'headers')}
        data = self._request(provider, url, headers, body)
        if not isinstance(data, dict):
            data = {'result': data}
        data.setdefault('provider', provider.name)
        return data

    @api.model
    def _execute_kornte_credits(self, provider, payload, service=None):
        """Call the Kornte credit cloud through the existing IAP machinery.

        Payload keys: ``route`` (e.g. ``/iap/1/...``), ``params`` (JSON-RPC
        params) and optionally ``service_name``. The credit account token is
        injected from ``iap.account`` exactly like direct application calls,
        so balances, token rotation and alerts keep working unchanged.
        """
        route = payload.get('route')
        if not route:
            raise UserError(_('A service route is required for credit-based calls.'))
        service_name = (payload.get('service_name') or provider.credit_service_name
                        or (service.technical_name if service else False))
        if not service_name:
            raise UserError(_('Set the credit service key on the provider.'))
        account = self.env['iap.account'].sudo().get(service_name)
        params = dict(payload.get('params') or {})
        params.setdefault('account_token', account.account_token)
        params.setdefault('dbuuid', self.env['ir.config_parameter'].sudo().get_param('database.uuid'))
        endpoint = iap_tools.iap_get_endpoint(self.env)
        result = iap_tools.iap_jsonrpc(urljoin(endpoint, route), params=params,
                                       timeout=provider.timeout_seconds)
        provider.sudo().write({'last_success_at': fields.Datetime.now(), 'last_error_type': False})
        return result if isinstance(result, dict) else {'result': result}
