# -*- coding: utf-8 -*-
from kornte.exceptions import AccessError, ValidationError
from kornte.tests import TransactionCase, tagged


@tagged('post_install', '-at_install')
class TestIapRouter(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        cls.service = cls.env['iap.service'].create({
            'name': 'Assistant Chat',
            'technical_name': 'assistant_chat_test',
        })
        cls.provider_main = cls.env['iap.provider'].create({
            'name': 'Main Mock', 'code': 'main_mock', 'adapter_code': 'mock',
            'sequence': 10,
        })
        cls.provider_alt = cls.env['iap.provider'].create({
            'name': 'Alt Mock', 'code': 'alt_mock', 'adapter_code': 'mock',
            'sequence': 20,
        })
        cls.service.write({
            'provider_ids': [(6, 0, [cls.provider_main.id, cls.provider_alt.id])],
            'default_provider_id': cls.provider_main.id,
        })

    def test_dispatch_uses_default_provider(self):
        result = self.env['iap.router'].dispatch(
            'assistant_chat_test', {'mock_response': 'hello'})
        self.assertEqual(result['text'], 'hello')
        self.assertEqual(result['provider'], 'Main Mock')
        call = self.env['iap.call'].search(
            [('service_id', '=', self.service.id)], order='id desc', limit=1)
        self.assertEqual(call.state, 'success')
        self.assertEqual(call.provider_id, self.provider_main)

    def test_dispatch_explicit_provider_choice(self):
        result = self.env['iap.router'].dispatch(
            'assistant_chat_test', {'mock_response': 'hi'}, provider='alt_mock')
        self.assertEqual(result['provider'], 'Alt Mock')
        by_record = self.env['iap.router'].dispatch(
            'assistant_chat_test', {}, provider=self.provider_alt)
        self.assertEqual(by_record['provider'], 'Alt Mock')

    def test_user_preference_wins_over_default(self):
        self.env['iap.router'].set_provider_preference(
            'assistant_chat_test', 'alt_mock', scope='user')
        result = self.env['iap.router'].dispatch('assistant_chat_test', {})
        self.assertEqual(result['provider'], 'Alt Mock')
        providers = self.env['iap.router'].available_providers('assistant_chat_test')
        alt = next(item for item in providers if item['code'] == 'alt_mock')
        self.assertTrue(alt['is_user_preference'])

    def test_failover_to_next_provider(self):
        failing = self.env['iap.provider'].create({
            'name': 'Failing', 'code': 'failing', 'sequence': 1,
            'adapter_code': 'openai_compatible',
            'base_url': 'https://example.com/v1/chat/completions',
            'model_name': 'test-model',
            'credential_parameter': 'iap.test_missing_credential',
        })
        self.service.write({
            'provider_ids': [(4, failing.id)],
            'default_provider_id': failing.id,
        })
        result = self.env['iap.router'].dispatch(
            'assistant_chat_test', {'messages': [{'role': 'user', 'content': 'hi'}]})
        self.assertEqual(result['provider'], 'Main Mock')
        states = self.env['iap.call'].search(
            [('service_id', '=', self.service.id)], order='id desc', limit=2).mapped('state')
        self.assertEqual(states, ['success', 'failed'])

    def test_group_gate(self):
        user = self.env['res.users'].create({
            'name': 'IAP Tester', 'login': 'iap_tester',
            'group_ids': [(6, 0, [self.env.ref('base.group_user').id])],
        })
        self.service.allowed_group_ids = [(6, 0, [self.env.ref('base.group_system').id])]
        with self.assertRaises(AccessError):
            self.env['iap.router'].with_user(user).dispatch('assistant_chat_test', {})

    def test_direct_preference_mutations_enforce_owner_and_service_policy(self):
        User = self.env['res.users'].with_context(no_reset_password=True)
        group = self.env.ref('base.group_user')
        alice = User.create({'name': 'Preference Alice', 'login': 'iap_pref_alice',
                             'group_ids': [(6, 0, [group.id])]})
        bob = User.create({'name': 'Preference Bob', 'login': 'iap_pref_bob',
                           'group_ids': [(6, 0, [group.id])]})
        pref = self.env['iap.provider.preference'].create({
            'user_id': alice.id, 'company_id': self.company.id,
            'service_id': self.service.id, 'provider_id': self.provider_main.id,
        }).with_user(alice)
        pref.write({'provider_id': self.provider_alt.id})
        with self.assertRaises(AccessError):
            pref.write({'user_id': bob.id})
        with self.assertRaises(AccessError):
            pref.write({'user_id': False})
        self.service.allow_user_choice = False
        with self.assertRaises(AccessError):
            pref.write({'provider_id': self.provider_main.id})
        self.service.allow_user_choice = True
        self.service.allowed_group_ids = [(6, 0, [self.env.ref('base.group_system').id])]
        with self.assertRaises(AccessError):
            pref.write({'provider_id': self.provider_main.id})

    def test_preference_cannot_be_transferred_outside_allowed_companies(self):
        other_company = self.env['res.company'].with_context(install_mode=True).create({
            'name': 'Preference Isolation Company',
        })
        other_provider = self.env['iap.provider'].create({
            'name': 'Other Company Mock', 'adapter_code': 'mock',
            'company_id': other_company.id, 'service_ids': [(4, self.service.id)],
        })
        admin = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Company A Administrator', 'login': 'iap_company_a_admin',
            'company_id': self.company.id, 'company_ids': [(6, 0, [self.company.id])],
            'group_ids': [(6, 0, [self.env.ref('base.group_user').id,
                                  self.env.ref('base.group_system').id])],
        })
        pref = self.env['iap.provider.preference'].create({
            'company_id': self.company.id, 'service_id': self.service.id,
            'provider_id': self.provider_main.id,
        }).with_user(admin).with_context(allowed_company_ids=[self.company.id])
        with self.assertRaises(AccessError):
            pref.write({'company_id': other_company.id, 'provider_id': other_provider.id})

    def test_disabling_choice_ignores_existing_user_preference(self):
        user = self.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Choice Tester', 'login': 'iap_choice_tester',
            'group_ids': [(6, 0, [self.env.ref('base.group_user').id])],
        })
        self.env['iap.provider.preference'].create({
            'company_id': self.company.id, 'service_id': self.service.id,
            'provider_id': self.provider_main.id,
        })
        router = self.env['iap.router'].with_user(user)
        router.set_provider_preference('assistant_chat_test', self.provider_alt.id)
        self.assertEqual(router.dispatch('assistant_chat_test', {})['provider'], self.provider_alt.name)
        self.service.allow_user_choice = False
        self.assertEqual(router.dispatch('assistant_chat_test', {})['provider'], self.provider_main.name)
        with self.assertRaises(AccessError):
            router.set_provider_preference('assistant_chat_test', self.provider_alt.id)

    def test_legacy_service_key_must_not_conflict(self):
        with self.assertRaises(ValidationError):
            self.env['orb.iap.service'].create({
                'name': 'Conflicting keys', 'code': 'legacy_one',
                'technical_name': 'different_key',
            })

    def test_legacy_orb_alias_dispatch(self):
        service = self.env['orb.iap.service'].create({
            'name': 'Legacy Assistant', 'code': 'legacy_assistant_test',
        })
        provider = self.env['orb.iap.provider'].create({
            'name': 'Legacy Mock', 'adapter_code': 'mock',
        })
        service.provider_ids = [(6, 0, [provider.id])]
        # The unified and legacy registries are the same table.
        self.assertEqual(service.id, self.env['iap.service'].browse(service.id).id)
        result = self.env['orb.iap.router'].dispatch(
            'legacy_assistant_test', {'mock_response': 'legacy ok'})
        self.assertEqual(result['text'], 'legacy ok')
        self.assertEqual(self.env['orb.iap.call'].search_count(
            [('service_id', '=', service.id)]), 1)
