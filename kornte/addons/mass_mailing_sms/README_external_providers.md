# External SMS and IAP provider changes

No additional SMS addon is used. The existing `iap` and `mass_mailing_sms`
modules now route services to externally configured providers; the SMS path has
no Odoo IAP fallback.

## SMS providers

`mass_mailing_sms` supports:

- **Twilio SMS** — configure Twilio Account SID, the System Parameter key that
  holds the Auth Token, and either a Twilio From number or Messaging Service
  SID. Messages use Twilio's HTTPS Messages API with HTTP Basic authentication.
- **External SMS JSON Gateway** — configure a trusted HTTPS endpoint and the
  System Parameter key for its bearer token; the gateway follows the normalized
  JSON batch contract.

Queued SMS, including SMS Marketing campaigns, always use the external provider
router. If no provider is active for the sending company, messages fail rather
than falling back to Odoo's stock SMS client. Automatic provider failover is
suppressed for the `sms` service to avoid duplicate billable deliveries after
ambiguous timeouts. Configure an `iap.service` with technical key `sms`, attach
an active provider for the same company, and set a default provider.

## Removing Odoo-hosted IAP

The existing `iap` module keeps its local service/provider registry and router.
The built-in Odoo credit-cloud adapter is removed from provider selection and
dispatch. Legacy account pages no longer fetch Odoo balances, rotate tokens
remotely, or link to Odoo credit purchases. Legacy direct JSON-RPC calls require
an explicitly configured external HTTPS endpoint; Odoo-hosted `odoo.com` and
`orbinet.com` domains are blocked. New integrations should use `iap.router` and
an external provider adapter.

Lead enrichment now routes through the `reveal` service and partner autocomplete
through `partner_autocomplete`; neither sends Odoo account tokens or database
UUIDs. Gmail and Outlook no longer use Odoo's OAuth token proxy; configure direct
Google/Microsoft OAuth credentials. Remaining legacy IAP-JSON-RPC integrations
must use an explicitly configured external-compatible endpoint or be migrated
to provider routing; they no longer silently contact Odoo.

## Validation and rollout

Local Python AST/compile, XML parsing, and manifest-literal checks passed. No
Odoo runtime upgrade or live Twilio send is performed here. Configure a Twilio
or gateway provider and test with a controlled destination before resuming
campaigns. Provider authentication tokens belong in system parameters, never
in source files or provider-record fields.
