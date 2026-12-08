from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

import requests

from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tests import HttpCase, TransactionCase, tagged
from odoo.tests.common import new_test_user

from odoo.addons.partner_random_import.models.partner_random_import import MAX_IMPORT_TOTAL

PATCH_TARGET = (
    'odoo.addons.partner_random_import.models.partner_random_import.requests.get'
)


def _sample_users():
    return [
        {
            'name': {'title': 'Mr', 'first': 'John', 'last': 'Doe'},
            'email': 'John.Doe@Example.COM',
            'phone': '555-0101',
            'location': {
                'street': {'number': 42, 'name': 'Oak Street'},
                'city': 'Austin',
                'postcode': 78701,
            },
            'login': {'uuid': 'uuid-us-1', 'username': 'johndoe'},
            'nat': 'US',
        },
        {
            'name': {'title': 'Ms', 'first': 'Alice', 'last': 'Smith'},
            'email': 'alice@example.co.uk',
            'phone': '020-7946-0192',
            'location': {
                'street': {'number': 10, 'name': 'Downing Street'},
                'city': 'London',
                'postcode': 'SW1A 2AA',
            },
            'login': {'uuid': 'uuid-gb-2', 'username': 'alices'},
            'nat': 'GB',
        },
    ]


def _mock_response(results):
    resp = MagicMock()
    resp.raise_for_status.return_value = None
    resp.json.return_value = {'results': results, 'info': {}}
    return resp


@tagged('post_install', '-at_install')
class TestImportMappingAndUpsert(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.manager = new_test_user(
            cls.env,
            login='import_partner_mgr',
            groups='base.group_user,base.group_partner_manager',
        )
        cls.plain_user = new_test_user(
            cls.env,
            login='import_plain_user',
            groups='base.group_user',
        )

    def test_map_user_handles_mixed_postcode_and_missing_uuid(self):
        service = self.env['partner.random.import']
        us_id = self.env['res.country'].search([('code', '=', 'US')], limit=1).id
        gb_id = self.env['res.country'].search([('code', '=', 'GB')], limit=1).id
        country_map = {'US': us_id, 'GB': gb_id}

        raw_us, raw_gb = _sample_users()
        mapped_us = service._map_user(raw_us, country_map)
        self.assertEqual(mapped_us['name'], 'John Doe')
        self.assertEqual(mapped_us['email'], 'john.doe@example.com')
        self.assertEqual(mapped_us['street'], '42 Oak Street')
        self.assertEqual(mapped_us['zip'], '78701')
        self.assertEqual(mapped_us['country_id'], us_id)

        mapped_gb = service._map_user(raw_gb, country_map)
        self.assertEqual(mapped_gb['zip'], 'SW1A 2AA')
        self.assertEqual(mapped_gb['country_id'], gb_id)

        self.assertIsNone(service._map_user({'name': {'first': 'No', 'last': 'Id'}}, country_map))

    def test_import_users_is_idempotent_and_updates_changes(self):
        service = self.env['partner.random.import'].with_user(self.manager)
        sample = _sample_users()

        with patch(PATCH_TARGET, return_value=_mock_response(sample)):
            first = service.import_users(total=2)
        self.assertEqual(
            first, {'fetched': 2, 'created': 2, 'updated': 0, 'unchanged': 0, 'invalid': 0},
        )

        with patch(PATCH_TARGET, return_value=_mock_response(sample)):
            second = service.import_users(total=2)
        self.assertEqual(
            second, {'fetched': 2, 'created': 0, 'updated': 0, 'unchanged': 2, 'invalid': 0},
        )

        updated_sample = _sample_users()
        updated_sample[0]['name']['last'] = 'Updated'
        updated_sample[0]['location']['postcode'] = 78702
        with patch(PATCH_TARGET, return_value=_mock_response(updated_sample)):
            third = service.import_users(total=2)
        self.assertEqual(
            third, {'fetched': 2, 'created': 0, 'updated': 1, 'unchanged': 1, 'invalid': 0},
        )

        partner = self.env['res.partner'].search([
            ('external_source', '=', 'randomuser'),
            ('external_id', '=', 'uuid-us-1'),
        ])
        self.assertEqual(len(partner), 1)
        self.assertEqual(partner.name, 'John Updated')
        self.assertEqual(partner.zip, '78702')

    def test_import_users_handles_archived_partner_and_invalid_rows(self):
        service = self.env['partner.random.import'].with_user(self.manager)
        sample = _sample_users()

        with patch(PATCH_TARGET, return_value=_mock_response(sample)):
            service.import_users(total=2)

        archived = self.env['res.partner'].search([
            ('external_source', '=', 'randomuser'),
            ('external_id', '=', 'uuid-us-1'),
        ])
        archived.active = False

        mixed = _sample_users() + [{'name': {'first': 'Bad', 'last': 'Row'}}]
        with patch(PATCH_TARGET, return_value=_mock_response(mixed)):
            res = service.import_users(total=3)
        self.assertEqual(
            res, {'fetched': 3, 'created': 0, 'updated': 0, 'unchanged': 2, 'invalid': 1},
        )

    def test_import_users_denies_plain_user(self):
        with self.assertRaises(AccessError):
            self.env['partner.random.import'].with_user(self.plain_user).import_users(total=2)


@tagged('post_install', '-at_install')
class TestImportApi(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.manager = new_test_user(
            cls.env,
            login='api_import_mgr',
            groups='base.group_user,base.group_partner_manager',
        )
        cls.plain_user = new_test_user(
            cls.env,
            login='api_import_plain',
            groups='base.group_user',
        )

    def _bearer_headers(self, user):
        key = self.env['res.users.apikeys'].with_user(user)._generate(
            'rpc', 'Partner Import HTTP Test', datetime.now() + timedelta(hours=1),
        )
        return {'Authorization': f'Bearer {key}'}

    def test_import_endpoint_auth_validation_and_success(self):
        res = self.url_open('/partner_random_import/api/import', method='POST')
        self.assertEqual(res.status_code, 401)

        plain_headers = self._bearer_headers(self.plain_user)
        res = self.url_open('/partner_random_import/api/import', method='POST', headers=plain_headers)
        self.assertEqual(res.status_code, 403)

        mgr_headers = self._bearer_headers(self.manager)
        res = self.url_open(
            '/partner_random_import/api/import',
            json={'total': 0},
            headers=mgr_headers,
        )
        self.assertEqual(res.status_code, 400)

        with patch(PATCH_TARGET, side_effect=requests.exceptions.Timeout()):
            res = self.url_open(
                '/partner_random_import/api/import',
                json={'total': 2},
                headers=mgr_headers,
            )
        self.assertEqual(res.status_code, 502)

        sample = _sample_users()
        with patch(PATCH_TARGET, return_value=_mock_response(sample)):
            res = self.url_open(
                '/partner_random_import/api/import',
                json={'total': 2},
                headers=mgr_headers,
            )
        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(
            res.json(), {'fetched': 2, 'created': 2, 'updated': 0, 'unchanged': 0, 'invalid': 0},
        )

        with patch(PATCH_TARGET, return_value=_mock_response(sample)):
            res = self.url_open(
                '/partner_random_import/api/import',
                json={'total': 2},
                headers=mgr_headers,
            )
        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(
            res.json(), {'fetched': 2, 'created': 0, 'updated': 0, 'unchanged': 2, 'invalid': 0},
        )


@tagged('post_install', '-at_install')
class TestImportWizard(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.manager = new_test_user(
            cls.env,
            login='wizard_import_mgr',
            groups='base.group_user,base.group_partner_manager',
        )
        cls.plain_user = new_test_user(
            cls.env,
            login='wizard_import_plain',
            groups='base.group_user',
        )

    def test_wizard_returns_notification_with_summary(self):
        summary = {'created': 3, 'updated': 0, 'unchanged': 0, 'invalid': 0, 'fetched': 3}
        with patch(
            'odoo.addons.partner_random_import.models.partner_random_import'
            '.PartnerRandomImport.import_users',
            return_value=summary,
        ):
            action = self.env['partner.random.import.wizard'].with_user(self.manager).create(
                {'total': 3},
            ).action_import()
        self.assertEqual(action['tag'], 'display_notification')
        self.assertIn('Created: 3', action['params']['message'])
        self.assertEqual(action['params']['next']['tag'], 'soft_reload')

    def test_wizard_rejects_out_of_range_total(self):
        Wizard = self.env['partner.random.import.wizard'].with_user(self.manager)
        with self.assertRaises(ValidationError):
            Wizard.create({'total': 0})
        with self.assertRaises(ValidationError):
            Wizard.create({'total': MAX_IMPORT_TOTAL + 1})

    def test_wizard_and_import_deny_non_partner_manager(self):
        with self.assertRaises(AccessError):
            self.env['partner.random.import.wizard'].with_user(self.plain_user).create({'total': 5})
        with self.assertRaises(AccessError):
            self.env['partner.random.import'].with_user(self.plain_user).import_users(5)


@tagged('post_install', '-at_install')
class TestImportCron(TransactionCase):

    def test_cron_logs_service_errors_instead_of_raising(self):
        import_batch = (
            'odoo.addons.partner_random_import.models.partner_random_import'
            '.PartnerRandomImport._import_batch'
        )
        service_logger = 'odoo.addons.partner_random_import.models.partner_random_import'
        service = self.env['partner.random.import']
        with (
            patch(import_batch, side_effect=UserError('service down')),
            self.assertLogs(service_logger, level='WARNING'),
        ):
            service._cron_import_users()

    def test_cron_uses_configured_total(self):
        import_batch = (
            'odoo.addons.partner_random_import.models.partner_random_import'
            '.PartnerRandomImport._import_batch'
        )
        self.env['ir.config_parameter'].sudo().set_int(
            'partner_random_import.cron_total', 7,
        )
        with patch(import_batch, return_value={}) as mocked:
            self.env['partner.random.import']._cron_import_users()
        mocked.assert_called_once_with(7)
