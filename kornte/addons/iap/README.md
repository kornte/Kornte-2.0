# In-App Services and Providers (`iap`)

The existing `iap` module is the local registry and router for external service
providers. It no longer calls the Odoo-hosted IAP service or exposes the
Kornte/Odoo credit-cloud adapter. No extra SMS addon is introduced; SMS
provider support lives in the existing `mass_mailing_sms` module.

## External provider routing

Applications call a stable service key through the router:

```python
result = self.env['iap.router'].dispatch(
    'assistant_chat',
    {'messages': [{'role': 'user', 'content': 'Summarise this order.'}]},
)
```

Providers are configured per company. Secrets remain in system parameters;
provider records store only the parameter key. The router supports mock,
OpenAI-compatible, Anthropic, generic REST/JSON, and module-provided adapters.
The `kornte_credits` adapter is disabled. Legacy direct IAP JSON-RPC calls
require an explicitly configured external endpoint; Odoo and Kornte-hosted
endpoints are blocked.

SMS is dispatched through service key `sms`. `mass_mailing_sms` supplies a
Twilio adapter (Account SID, Auth Token setting key, and either a From number
or Messaging Service SID) plus a normalized JSON gateway adapter. SMS has no
Odoo IAP fallback and automatic failover is disabled to avoid duplicate,
billable sends after ambiguous provider timeouts. The legacy core SMS
JSON-RPC/account-verification endpoints are blocked; use provider settings
instead of the old sender-verification flow.

## Legacy credit accounts

The `iap.account` model remains for database/API compatibility, but its pages
no longer fetch Odoo-hosted balances, rotate tokens remotely, or link to Odoo
credit purchase pages. Billing and balances are managed at the configured
external provider. Configure providers under the local In-App Services menu.

Gmail and Outlook OAuth no longer use Odoo-hosted token proxies. Configure each
provider's OAuth Client ID and Client Secret directly; if absent, mail-server
authorization stops with a setup message rather than calling IAP.

Partner Autocomplete and company enrichment are also external-provider services.
Configure service key `partner_autocomplete` (company autocomplete) or `reveal`
(mail-plugin enrichment). These routes no longer send Odoo account tokens or
database UUIDs. Providers must return the response shape expected by the
existing Odoo screens; without a provider, autocomplete/enrichment is
unavailable but local partner entry remains available.

## Network policy

The legacy `iap_tools.iap_jsonrpc` transport has no vendor default and rejects
Odoo/Kornte domains. A manually configured non-vendor HTTPS endpoint remains
available for legacy-compatible integrations; new services should use
`iap.router` and a registered provider adapter. Provider HTTP calls use HTTPS,
do not follow redirects, use bounded timeouts, and do not log credentials or
request/response bodies.

## Validation status

Source-level Python/XML checks are run locally. No Odoo server upgrade or live
provider delivery test is implied by this source change. Before enabling
campaigns, configure a provider, test credentials, and send a controlled SMS.
