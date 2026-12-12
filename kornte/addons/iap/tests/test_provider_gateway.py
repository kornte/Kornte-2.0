from kornte.exceptions import UserError
from kornte.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestProviderGateway(TransactionCase):
    def test_mock_provider_returns_normalized_result_without_logging_payload(self):
        service = self.env["orb.iap.service"].create({
            "name": "Test Chat Service", "code": "test_chat", "category": "ai",
            "allowed_group_ids": [(6, 0, [self.env.ref("base.group_user").id])],
        })
        provider = self.env["orb.iap.provider"].create({
            "name": "Local Test Provider", "adapter_code": "mock", "service_ids": [(6, 0, service.ids)],
        })
        result = self.env["orb.iap.router"].dispatch("test_chat", {
            "messages": [{"role": "user", "content": "private test text"}],
            "mock_response": "Test response",
        })
        self.assertEqual(result["text"], "Test response")
        call = self.env["orb.iap.call"].search([("service_id", "=", service.id)], limit=1)
        self.assertEqual(call.state, "success")
        self.assertEqual(call.provider_id, provider)
        self.assertFalse(hasattr(call, "payload"))

    def test_gateway_rejects_oversized_payload(self):
        service = self.env["orb.iap.service"].create({
            "name": "Oversize Test", "code": "oversize_test", "category": "ai",
        })
        with self.assertRaises(UserError):
            self.env["orb.iap.router"].dispatch("oversize_test", {"data": "x" * 1_000_001})
