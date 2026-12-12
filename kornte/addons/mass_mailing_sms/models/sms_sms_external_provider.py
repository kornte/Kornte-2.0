# -*- coding: utf-8 -*-
# Part of Odoo. See LICENSE file for full copyright and licensing details.

import re
import requests
from urllib.parse import quote

from kornte import api, fields, models, _
from kornte.addons.iap.models.iap_provider import _check_public_https_endpoint
from kornte.addons.sms.tools.sms_api import SmsApiBase
from kornte.exceptions import AccessError, UserError, ValidationError
from kornte.tools.mail import TEXT_URL_REGEX


class SmsSms(models.Model):
    _inherit = 'sms.sms'

    mailing_id = fields.Many2one('mailing.mailing', string='Mass Mailing')
    # Linking to another field than the comodel id allows to use the ORM to create
    # "linked" records (see _prepare_sms_values) without adding a foreign key.
    # See commit message for why this is useful.
    mailing_trace_ids = fields.One2many('mailing.trace', 'sms_id_int', string='Statistics')

    def _update_body_short_links(self):
        """Override to tweak shortened URLs by adding statistics ids, allowing to
        find customer back once clicked.
        """
        res = dict.fromkeys(self.ids, False)
        for sms in self:
            if not sms.mailing_id or not sms.body:
                res[sms.id] = sms.body
                continue

            body = sms.body
            for url in set(re.findall(TEXT_URL_REGEX, body)):
                if url.startswith(sms.get_base_url() + '/r/'):
                    body = re.sub(re.escape(url) + r'(?![\w@:%.+&~#=/-])', url + f'/s/{sms.id}', body)
            res[sms.id] = body
        return res

    def _split_by_api(self):
        """Route every queued SMS through configured external providers.

        There is deliberately no stock SmsApi fallback: that client calls the
        Odoo-hosted IAP SMS endpoint. Company grouping is retained so provider
        credentials and service preferences stay company-scoped.
        """
        batches_by_company = {}
        for sms in self:
            company = sms._get_sms_company() or self.env.company
            if company.id not in batches_by_company:
                batches_by_company[company.id] = [company, self.browse()]
            batches_by_company[company.id][1] |= sms

        for company, company_sms in batches_by_company.values():
            company_sms = company_sms.with_company(company)
            yield IapRoutedSmsApi(company_sms.env), company_sms


class IapRoutedSmsApi(SmsApiBase):
    """SmsApi-compatible client backed by the unified IAP router."""

    PROVIDER_TO_SMS_FAILURE_TYPE = SmsApiBase.PROVIDER_TO_SMS_FAILURE_TYPE | {
        'insufficient_credit': 'sms_credit',
        'country_not_supported': 'sms_country_not_supported',
        'unregistered': 'sms_acc',
        'duplicate_message': 'sms_duplicate',
    }

    def _send_sms_batch(self, messages, delivery_reports_url=False):
        try:
            response = self.env['iap.router'].dispatch('sms', {
                'messages': messages,
                'delivery_reports_url': delivery_reports_url,
            })
        except UserError:
            # A missing or failing external provider is an SMS delivery failure;
            # never fall back to Odoo IAP.
            return [{'uuid': number['uuid'], 'state': 'server_error'}
                    for message in messages
                    for number in message.get('numbers', [])
                    if number.get('uuid')]
        if isinstance(response, list):
            results = response
        elif isinstance(response, dict):
            results = response.get('results')
            if results is None and isinstance(response.get('result'), list):
                results = response['result']
        else:
            results = None

        if not isinstance(results, list):
            results = []

        expected_uuids = [
            number['uuid']
            for message in messages
            for number in message.get('numbers', [])
            if number.get('uuid')
        ]
        accepted_states = {
            'processing', 'success', 'sent', 'delivered', 'server_error',
            'unregistered', 'insufficient_credit', 'wrong_number_format',
            'duplicate_message', 'country_not_supported',
        }
        result_by_uuid = {}
        for result in results:
            if (isinstance(result, dict)
                    and result.get('uuid') in expected_uuids
                    and result.get('state') in accepted_states):
                # Ignore gateway extras to keep the legacy SMS response small.
                result_by_uuid.setdefault(result['uuid'], {
                    'uuid': result['uuid'],
                    'state': result['state'],
                })

        return [result_by_uuid.get(sms_uuid, {
            'uuid': sms_uuid,
            'state': 'server_error',
            'failure_reason': 'The selected provider did not return a result for this message.',
        }) for sms_uuid in expected_uuids]


class IapProviderSms(models.Model):
    _inherit = 'iap.provider'

    adapter_code = fields.Selection(
        selection_add=[
            ('sms_json', 'External SMS JSON Gateway'),
            ('twilio_sms', 'Twilio SMS'),
        ],
        ondelete={
            'sms_json': 'set default',
            'twilio_sms': 'set default',
        },
    )
    sms_sender_id = fields.Char(
        string='SMS Sender ID / Twilio From Number',
        help='Sender ID for the JSON gateway or the Twilio From number in E.164 format.',
    )
    twilio_account_sid = fields.Char(string='Twilio Account SID')
    twilio_messaging_service_sid = fields.Char(string='Twilio Messaging Service SID')

    @api.constrains('base_url', 'adapter_code', 'timeout_seconds', 'model_name',
                    'credential_parameter', 'sms_sender_id', 'twilio_account_sid',
                    'twilio_messaging_service_sid')
    def _check_provider_configuration(self):
        super()._check_provider_configuration()
        for provider in self:
            if provider.adapter_code == 'sms_json':
                _check_public_https_endpoint(provider.base_url)
                if not provider.credential_parameter:
                    raise ValidationError(_('Set a system-parameter key for the SMS gateway API credential.'))
            elif provider.adapter_code == 'twilio_sms':
                if not provider.twilio_account_sid or not provider.credential_parameter:
                    raise ValidationError(_('Set the Twilio Account SID and the system-parameter key holding its Auth Token.'))
                if not provider.sms_sender_id and not provider.twilio_messaging_service_sid:
                    raise ValidationError(_('Set a Twilio From number or Messaging Service SID.'))

    def action_validate_sms_configuration(self):
        self.ensure_one()
        if not self.env.user.has_group('base.group_system'):
            raise AccessError(_('Only administrators can validate SMS providers.'))
        if self.adapter_code == 'sms_json':
            _check_public_https_endpoint(self.base_url)
            self.env['iap.provider.adapter'].sudo()._credentials(self)
        elif self.adapter_code == 'twilio_sms':
            if not self.twilio_account_sid or not self.credential_parameter:
                raise UserError(_('Set the Twilio Account SID and Auth Token setting key.'))
            self.env['iap.provider.adapter'].sudo()._credentials(self)
            if not self.sms_sender_id and not self.twilio_messaging_service_sid:
                raise UserError(_('Set a Twilio From number or Messaging Service SID.'))
        else:
            raise UserError(_('This validation action is only available for external SMS providers.'))
        return True


class IapSmsProviderAdapter(models.AbstractModel):
    _inherit = 'iap.provider.adapter'

    @api.model
    def _adapter_registry(self):
        registry = super()._adapter_registry()
        registry['sms_json'] = self._execute_sms_json
        registry['twilio_sms'] = self._execute_sms_twilio
        return registry

    @api.model
    def _execute_sms_twilio(self, provider, payload, service=None):
        """Send messages through Twilio's Messages REST API.

        Credentials are kept in ``ir.config_parameter``; requests use HTTP Basic
        authentication and the fixed Twilio HTTPS host. A batch is sent one
        destination at a time because Twilio's API creates one Message resource
        per destination. Automatic provider failover is disabled for the SMS
        service to avoid duplicate billable sends after an ambiguous timeout.
        """
        messages = payload.get('messages')
        if not isinstance(messages, list) or not messages:
            raise UserError(_('The SMS service requires at least one message.'))
        sid = (provider.twilio_account_sid or '').strip()
        token = self._credentials(provider)
        if not sid or not token:
            raise UserError(_('Twilio credentials are not configured.'))
        endpoint = 'https://api.twilio.com/2010-04-01/Accounts/%s/Messages.json' % quote(sid, safe='')
        results = []
        for message in messages:
            if not isinstance(message, dict) or not isinstance(message.get('numbers'), list):
                raise UserError(_('The SMS batch has an invalid message structure.'))
            body = message.get('content')
            if not isinstance(body, str):
                raise UserError(_('Every SMS message must contain text.'))
            for number in message['numbers']:
                sms_uuid = number.get('uuid') if isinstance(number, dict) else False
                destination = number.get('number') if isinstance(number, dict) else False
                if not sms_uuid or not destination:
                    continue
                data = {'To': destination, 'Body': body}
                if provider.twilio_messaging_service_sid:
                    data['MessagingServiceSid'] = provider.twilio_messaging_service_sid
                else:
                    data['From'] = provider.sms_sender_id
                response = False
                try:
                    response = requests.post(
                        endpoint, data=data, auth=(sid, token),
                        timeout=provider.timeout_seconds, allow_redirects=False,
                    )
                    if 200 <= response.status_code < 300:
                        results.append({'uuid': sms_uuid, 'state': 'processing'})
                        provider.sudo().write({
                            'last_success_at': fields.Datetime.now(),
                            'last_error_type': False,
                        })
                    else:
                        twilio_error = {}
                        try:
                            twilio_error = response.json()
                        except ValueError:
                            pass
                        error_code = twilio_error.get('code') if isinstance(twilio_error, dict) else None
                        state = 'wrong_number_format' if error_code in (21211, 21212, 21612) else 'server_error'
                        results.append({'uuid': sms_uuid, 'state': state})
                        provider.sudo().write({
                            'last_error_at': fields.Datetime.now(),
                            'last_error_type': 'TwilioHTTP%s' % response.status_code,
                        })
                except requests.RequestException as exc:
                    results.append({'uuid': sms_uuid, 'state': 'server_error'})
                    provider.sudo().write({
                        'last_error_at': fields.Datetime.now(),
                        'last_error_type': type(exc).__name__,
                    })
                finally:
                    if response:
                        response.close()
        return {'results': results, 'provider': provider.name}

    @api.model
    def _execute_sms_json(self, provider, payload, service=None):
        """Send a normalized SMS batch to an HTTPS JSON gateway.

        Gateway contract: accept ``messages`` and optional ``sender_id`` and
        ``delivery_reports_url`` JSON properties. Return a JSON list or a dict
        with ``results``; each result must include the original UUID and a state
        understood by the SMS layer.
        """
        messages = payload.get('messages')
        if not isinstance(messages, list) or not messages:
            raise UserError(_('The SMS gateway requires at least one message.'))
        expected_uuids = set()
        for message in messages:
            if not isinstance(message, dict) or not isinstance(message.get('numbers'), list):
                raise UserError(_('The SMS batch has an invalid message structure.'))
            for number in message['numbers']:
                if not isinstance(number, dict) or not number.get('uuid') or not number.get('number'):
                    raise UserError(_('Every SMS destination must have a number and UUID.'))
                expected_uuids.add(number['uuid'])

        body = {'messages': messages}
        if provider.sms_sender_id:
            body['sender_id'] = provider.sms_sender_id
        if payload.get('delivery_reports_url'):
            body['delivery_reports_url'] = payload['delivery_reports_url']

        response = self._request(
            provider,
            provider.base_url,
            {
                'Authorization': 'Bearer %s' % self._credentials(provider),
                'Content-Type': 'application/json',
            },
            body,
        )
        if isinstance(response, list):
            results = response
        elif isinstance(response, dict):
            results = response.get('results')
            if results is None and isinstance(response.get('result'), list):
                results = response['result']
        else:
            results = None

        valid_states = {
            'processing', 'success', 'sent', 'delivered', 'server_error',
            'unregistered', 'insufficient_credit', 'wrong_number_format',
            'duplicate_message', 'country_not_supported',
        }
        if not isinstance(results, list):
            raise UserError(_('The SMS gateway response must contain a results list.'))
        for result in results:
            if (not isinstance(result, dict)
                    or result.get('uuid') not in expected_uuids
                    or result.get('state') not in valid_states):
                raise UserError(_('The SMS gateway returned an invalid result.'))
        return {'results': results, 'provider': provider.name}
