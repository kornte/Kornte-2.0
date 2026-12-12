# -*- coding: utf-8 -*-
"""Keep legacy JSON-RPC integrations external-only; never default to Odoo."""
import ipaddress
import json
import uuid
from urllib.parse import urlparse

import requests

from kornte import _, exceptions
from . import iap_tools

_BLOCKED_VENDOR_DOMAINS = ('odoo.com', 'orbinet.com')
_MAX_RESPONSE_BYTES = 5_000_000


def _validate_external_url(url):
    parsed = urlparse(url or '')
    host = (parsed.hostname or '').lower().rstrip('.')
    if parsed.scheme != 'https' or not host or parsed.username or parsed.password:
        raise exceptions.AccessError(_(
            'Configure an external HTTPS IAP-compatible service endpoint; '
            'credentials must not be embedded in its URL.'
        ))
    if any(host == domain or host.endswith('.' + domain) for domain in _BLOCKED_VENDOR_DOMAINS):
        raise exceptions.AccessError(_(
            'Odoo-hosted IAP endpoints are disabled. Configure a non-Odoo provider.'
        ))
    try:
        ip = ipaddress.ip_address(host)
    except ValueError:
        ip = None
    if ip and (ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved):
        raise exceptions.AccessError(_('Private or local service endpoints are not allowed.'))
    if host in ('localhost',) or host.endswith('.local'):
        raise exceptions.AccessError(_('Private or local service endpoints are not allowed.'))
    return url


def _external_endpoint(env):
    url = env['ir.config_parameter'].sudo().get_param('iap.endpoint')
    if not url:
        raise exceptions.AccessError(_(
            'No external IAP-compatible endpoint is configured. Configure an '
            'external provider or use iap.router.'
        ))
    return _validate_external_url(url).rstrip('/')


def _external_jsonrpc(url, method='call', params=None, timeout=15):
    _validate_external_url(url)
    path = urlparse(url or '').path.lower()
    if '/api/sms/' in path or '/iap/sms/' in path or '/iap/message_send' in path:
        raise exceptions.AccessError(_(
            'Legacy SMS JSON-RPC endpoints are disabled. Configure an external SMS provider '
            'through the service router instead.'
        ))
    timeout = max(1, min(int(timeout or 15), 300))
    payload = {
        'jsonrpc': '2.0',
        'method': method,
        'params': params or {},
        'id': uuid.uuid4().hex,
    }
    response = False
    try:
        response = requests.post(
            url, json=payload, timeout=timeout, allow_redirects=False, stream=True,
        )
        if not 200 <= response.status_code < 300:
            raise requests.HTTPError('External endpoint returned HTTP %s' % response.status_code)
        declared_size = int(response.headers.get('Content-Length', '0') or 0)
        if declared_size > _MAX_RESPONSE_BYTES:
            raise ValueError('External response too large')
        chunks, total_size = [], 0
        for chunk in response.iter_content(chunk_size=64_000):
            total_size += len(chunk)
            if total_size > _MAX_RESPONSE_BYTES:
                raise ValueError('External response too large')
            chunks.append(chunk)
        data = json.loads(b''.join(chunks))
    except Exception:
        raise exceptions.AccessError(_(
            'The configured external service endpoint is unavailable. Check '
            'the provider configuration and try again.'
        )) from None
    finally:
        if response is not False and response is not None:
            response.close()

    if not isinstance(data, dict):
        raise exceptions.AccessError(_('The external service returned an invalid response.'))
    if 'error' in data:
        raw_error = data.get('error')
        error_data = raw_error.get('data') or {} if isinstance(raw_error, dict) else {}
        if str(error_data.get('name', '')).endswith('InsufficientCreditError'):
            credit_error = iap_tools.InsufficientCreditError(error_data.get('message', 'Insufficient external-service credit.'))
            credit_error.data = error_data
            raise credit_error
        raise exceptions.AccessError(_('The external service returned an error.'))
    return data.get('result')


def install_external_only_guard():
    """Replace the vendor default with a required, non-vendor endpoint."""
    iap_tools.DEFAULT_ENDPOINT = None
    iap_tools.iap_get_endpoint = _external_endpoint
    iap_tools.iap_jsonrpc = _external_jsonrpc
