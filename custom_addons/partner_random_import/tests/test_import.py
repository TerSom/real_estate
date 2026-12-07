from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch

import requests

from odoo.exceptions import AccessError
from odoo.tests import HttpCase, TransactionCase, tagged
from odoo.tests.common import new_test_user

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
        self.assertEqual(first, {'fetched': 2, 'created': 2, 'updated': 0, 'skipped': 0})

        with patch(PATCH_TARGET, return_value=_mock_response(sample)):
            second = service.import_users(total=2)
        self.assertEqual(second, {'fetched': 2, 'created': 0, 'updated': 0, 'skipped': 2})

        updated_sample = _sample_users()
        updated_sample[0]['name']['last'] = 'Updated'
        updated_sample[0]['location']['postcode'] = 78702
        with patch(PATCH_TARGET, return_value=_mock_response(updated_sample)):
            third = service.import_users(total=2)
        self.assertEqual(third, {'fetched': 2, 'created': 0, 'updated': 1, 'skipped': 1})

        partner = self.env['res.partner'].search([
            ('external_source', '=', 'randomuser'),
            ('external_id', '=', 'uuid-us-1'),
        ])
        self.assertEqual(len(partner), 1)
        self.assertEqual(partner.name, 'John Updated')
        self.assertEqual(partner.zip, '78702')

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
        self.assertEqual(res.json(), {'fetched': 2, 'created': 2, 'updated': 0, 'skipped': 0})

        with patch(PATCH_TARGET, return_value=_mock_response(sample)):
            res = self.url_open(
                '/partner_random_import/api/import',
                json={'total': 2},
                headers=mgr_headers,
            )
        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(res.json(), {'fetched': 2, 'created': 0, 'updated': 0, 'skipped': 2})
