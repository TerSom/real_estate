import json
from datetime import datetime, timedelta
from unittest.mock import patch

from odoo.tests import HttpCase, tagged


@tagged('post_install', '-at_install')
class TestRealEstateApi(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.agent_group = cls.env.ref('real_estate.group_real_estate_agent')
        cls.manager_group = cls.env.ref('real_estate.group_real_estate_manager')
        cls.agent_user = cls.env['res.users'].create({
            'name': 'API Agent',
            'login': 'api_agent_test',
            'group_ids': [(6, 0, [cls.env.ref('base.group_user').id, cls.agent_group.id])],
        })
        cls.other_agent_user = cls.env['res.users'].create({
            'name': 'API Other Agent',
            'login': 'api_other_agent_test',
            'group_ids': [(6, 0, [cls.env.ref('base.group_user').id, cls.agent_group.id])],
        })
        cls.manager_user = cls.env['res.users'].create({
            'name': 'API Manager',
            'login': 'api_manager_test',
            'group_ids': [(6, 0, [cls.env.ref('base.group_user').id, cls.manager_group.id])],
        })
        cls.plain_user = cls.env['res.users'].create({
            'name': 'API Plain User',
            'login': 'api_plain_test',
            'group_ids': [(6, 0, [cls.env.ref('base.group_user').id])],
        })
        cls.partner = cls.env['res.partner'].create({'name': 'API Buyer'})
        cls.prop_type = cls.env['real.estate.type'].create({'name': 'API Villa'})
        cls.prop = cls.env['real.estate.property'].with_user(cls.agent_user).create({
            'name': 'API Open House',
            'expected_price': 100000.0,
        })
        cls.other_prop = cls.env['real.estate.property'].with_user(cls.other_agent_user).create({
            'name': 'API Other Agent House',
            'expected_price': 120000.0,
        })
        cls.cancelled_prop = cls.env['real.estate.property'].with_user(cls.agent_user).create({
            'name': 'API Cancelled House',
            'expected_price': 100000.0,
        })
        cls.cancelled_prop.action_cancel()
        cls.sold_prop = cls.env['real.estate.property'].with_user(cls.manager_user).create({
            'name': 'API Sold House',
            'expected_price': 200000.0,
        })
        sold_offer = cls.env['real.estate.offer'].with_user(cls.manager_user).create({
            'property_id': cls.sold_prop.id,
            'partner_id': cls.partner.id,
            'price': 200000.0,
        })
        sold_offer.action_accept()
        cls.sold_prop.action_sold()

    def _use_api_key(self, user):
        key = self.env['res.users.apikeys'].with_user(user)._generate(
            'rpc', 'Real Estate HTTP test', datetime.now() + timedelta(hours=1),
        )
        self.opener.headers['Authorization'] = f'Bearer {key}'

    def _post_json(self, path, payload, raw=None):
        data = raw if raw is not None else json.dumps(payload)
        return self.url_open(
            path,
            data=data,
            headers={'Content-Type': 'application/json'},
        )

    def _patch_json(self, path, payload):
        return self.opener.patch(
            self.base_url() + path,
            data=json.dumps(payload),
            headers={'Content-Type': 'application/json'},
        )

    def _delete(self, path):
        return self.opener.delete(self.base_url() + path)

    def _post_empty(self, path):
        return self.opener.post(self.base_url() + path)

    def test_invalid_bearer_key_is_rejected(self):
        res = self.url_open('/real_estate/api/properties', headers={'Authorization': 'Bearer invalid'})
        self.assertEqual(res.status_code, 401, res.text)

    def test_whoami_returns_key_owner_without_session_cookie(self):
        self._use_api_key(self.agent_user)
        res = self.url_open('/real_estate/api/whoami')
        self.assertEqual(res.status_code, 200, res.text)
        self.assertEqual(res.json()['id'], self.agent_user.id)
        self.assertNotIn('session_id', res.cookies)

    def test_list_properties_auth_and_filters(self):
        res = self.url_open('/real_estate/api/properties')
        self.assertEqual(res.status_code, 401)

        self._use_api_key(self.plain_user)
        res = self.url_open('/real_estate/api/properties')
        self.assertEqual(res.status_code, 403)

        self._use_api_key(self.agent_user)
        res = self.url_open('/real_estate/api/properties?state=bogus')
        self.assertEqual(res.status_code, 400)

        res = self.url_open('/real_estate/api/properties?limit=abc')
        self.assertEqual(res.status_code, 400)

        res = self.url_open('/real_estate/api/properties')
        self.assertEqual(res.status_code, 200)
        ids = [r['id'] for r in res.json()['records']]
        self.assertIn(self.prop.id, ids)
        self.assertNotIn(self.other_prop.id, ids)

    def test_create_property_rejects_state(self):
        self._use_api_key(self.agent_user)

        res = self._post_json('/real_estate/api/properties', {
            'name': 'API Property With Explicit State',
            'expected_price': 100000,
            'state': 'sold',
        })

        self.assertEqual(res.status_code, 400, res.text)
        self.assertEqual(res.json()['details']['state'], 'field not allowed')

    def test_create_property_validation_and_success(self):
        self._use_api_key(self.agent_user)

        res = self.url_open('/real_estate/api/properties', data='{}')
        self.assertEqual(res.status_code, 415)

        res = self._post_json('/real_estate/api/properties', None, raw='{"name": "X", "expected_price": NaN}')
        self.assertEqual(res.status_code, 400)
        self.assertIn('expected_price', res.json()['details'])

        res = self._post_json('/real_estate/api/properties', {
            'name': '   ',
            'expected_price': 50000,
            'type_id': True,
            'bedrooms': None,
            'garden': 'yes',
            'postcode': 12345,
        })
        self.assertEqual(res.status_code, 400)
        details = res.json()['details']
        for field in ('name', 'type_id', 'bedrooms', 'garden', 'postcode'):
            self.assertIn(field, details)

        res = self._post_json('/real_estate/api/properties', {
            'name': 'No Garden House',
            'expected_price': 250000,
            'garden': False,
            'garden_area': 50,
        })
        self.assertEqual(res.status_code, 400)
        self.assertIn('garden_area', res.json()['details'])

        res = self._post_json('/real_estate/api/properties', {
            'name': '  Clean House  ',
            'expected_price': 250000,
            'postcode': ' 12345 ',
            'garden': True,
            'garden_area': 100,
            'type_id': self.prop_type.id,
        })
        self.assertEqual(res.status_code, 201)
        body = res.json()
        self.assertEqual(body['name'], 'Clean House')
        self.assertEqual(body['postcode'], '12345')
        self.assertTrue(body['garden'])
        self.assertEqual(body['garden_area'], 100)
        self.assertEqual(body['type'], 'API Villa')

        res = self._patch_json(
            f"/real_estate/api/properties/{body['id']}",
            {'garden': False},
        )
        self.assertEqual(res.status_code, 200)
        self.assertFalse(res.json()['garden'])
        self.assertIsNone(res.json()['garden_area'])

    def test_create_and_update_property_tags(self):
        tag_a, tag_b = self.env['real.estate.tag'].create([
            {'name': 'API Beachfront'}, {'name': 'API Renovated'},
        ])
        self._use_api_key(self.agent_user)
        res = self._post_json('/real_estate/api/properties', {
            'name': 'Tagged Villa', 'expected_price': 250000, 'tag_ids': [tag_a.id, tag_b.id],
        })
        self.assertEqual(res.status_code, 201, res.text)
        self.assertCountEqual(res.json()['tags'], [tag_a.name, tag_b.name])
        path = f"/real_estate/api/properties/{res.json()['id']}"

        for payload, expected in (
            ({'name': 'Renamed Villa'}, [tag_a.name, tag_b.name]),
            ({'tag_ids': [tag_b.id]}, [tag_b.name]),
            ({'tag_ids': []}, []),
        ):
            with self.subTest(payload=payload):
                res = self._patch_json(path, payload)
                self.assertEqual(res.status_code, 200, res.text)
                self.assertCountEqual(res.json()['tags'], expected)
        self.assertEqual((tag_a | tag_b).exists(), tag_a | tag_b)

    def test_property_rejects_invalid_tag_ids(self):
        self._use_api_key(self.agent_user)
        path = f'/real_estate/api/properties/{self.prop.id}'
        for tag_ids in (None, 1, [True], ['1'], [0], [[6, 0, []]]):
            with self.subTest(tag_ids=tag_ids):
                res = self._patch_json(path, {'tag_ids': tag_ids})
                self.assertEqual(res.status_code, 400, res.text)
                self.assertEqual(res.json()['details']['tag_ids'], 'must be a list of positive integer IDs')
        res = self._patch_json(path, {'tag_ids': [2147483648]})
        self.assertEqual(res.status_code, 400, res.text)
        self.assertEqual(res.json()['details']['tag_ids'], 'contains an unknown property tag')

    def test_create_offer_prevention_and_success(self):
        self._use_api_key(self.agent_user)

        res = self._post_json('/real_estate/api/properties/9999999/offers', {
            'partner_id': self.partner.id,
            'price': 90000,
        })
        self.assertEqual(res.status_code, 404)

        res = self._post_json(f'/real_estate/api/properties/{self.cancelled_prop.id}/offers', {
            'partner_id': self.partner.id,
            'price': 90000,
        })
        self.assertEqual(res.status_code, 422)

        res = self._post_json(
            f'/real_estate/api/properties/{self.prop.id}/offers',
            None,
            raw=f'{{"partner_id": true, "price": Infinity, "validity_days": null}}',
        )
        self.assertEqual(res.status_code, 400)
        details = res.json()['details']
        for field in ('partner_id', 'price', 'validity_days'):
            self.assertIn(field, details)

        res = self._post_json(f'/real_estate/api/properties/{self.prop.id}/offers', {
            'partner_id': self.partner.id,
            'price': 95000,
            'validity_days': 14,
        })
        self.assertEqual(res.status_code, 201)
        body = res.json()
        self.assertEqual(body['property_id'], self.prop.id)
        self.assertEqual(body['property_state'], 'listed')
        self.assertEqual(body['validity_days'], 14)

    def test_integrity_error_returns_json_422(self):
        from odoo.addons.real_estate.controllers.main import RealEstateApi

        self._use_api_key(self.agent_user)
        with patch.object(
            RealEstateApi,
            '_validate_offer_vals',
            return_value=({'partner_id': self.partner.id, 'price': 0}, {}),
        ):
            res = self._post_json(f'/real_estate/api/properties/{self.prop.id}/offers', {
                'partner_id': self.partner.id,
                'price': 0,
            })
        self.assertEqual(res.status_code, 422)
        self.assertEqual(res.json()['error'], 'validation_error')
        self.assertEqual(res.json()['message'], 'The data violates a database rule')

    def test_update_property_patch_and_agent_isolation(self):
        self._use_api_key(self.agent_user)

        res = self._patch_json(f'/real_estate/api/properties/{self.prop.id}', {})
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()['message'], 'Nothing to update')

        res = self._patch_json(f'/real_estate/api/properties/{self.prop.id}', {'state': 'sold'})
        self.assertEqual(res.status_code, 400)
        self.assertIn('state', res.json()['details'])

        res = self._patch_json(f'/real_estate/api/properties/{self.prop.id}', {'name': ''})
        self.assertEqual(res.status_code, 400)
        self.assertIn('name', res.json()['details'])

        res = self._patch_json(f'/real_estate/api/properties/{self.prop.id}', {'expected_price': -1})
        self.assertEqual(res.status_code, 400)
        self.assertIn('expected_price', res.json()['details'])

        res = self._patch_json('/real_estate/api/properties/9999999', {'expected_price': 10})
        self.assertEqual(res.status_code, 404)

        res = self._patch_json(f'/real_estate/api/properties/{self.other_prop.id}', {'expected_price': 10})
        self.assertEqual(res.status_code, 404)

        res = self.opener.put(
            f'{self.base_url()}/real_estate/api/properties/{self.prop.id}',
            data=json.dumps({'expected_price': 800000}),
            headers={'Content-Type': 'application/json'},
        )
        self.assertEqual(res.status_code, 405)

        res = self._patch_json(
            f'/real_estate/api/properties/{self.prop.id}',
            {'expected_price': 800000, 'postcode': ' 54321 '},
        )
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()['expected_price'], 800000)
        self.assertEqual(res.json()['postcode'], '54321')

        self._use_api_key(self.manager_user)
        res = self._patch_json(
            f'/real_estate/api/properties/{self.sold_prop.id}',
            {'expected_price': 999999},
        )
        self.assertEqual(res.status_code, 422)
        self.assertIn('sold property cannot be modified', res.json()['message'].lower())

    def test_delete_property_rules_and_permissions(self):
        self._use_api_key(self.agent_user)
        res = self._delete(f'/real_estate/api/properties/{self.prop.id}')
        self.assertEqual(res.status_code, 403)

        self._use_api_key(self.manager_user)
        res = self._delete('/real_estate/api/properties/9999999')
        self.assertEqual(res.status_code, 404)

        res = self._delete(f'/real_estate/api/properties/{self.sold_prop.id}')
        self.assertEqual(res.status_code, 422)
        self.assertIn('sold property cannot be deleted', res.json()['message'].lower())

        created = self._post_json('/real_estate/api/properties', {
            'name': 'Disposable House',
            'expected_price': 150000,
        })
        self.assertEqual(created.status_code, 201)
        prop_id = created.json()['id']

        offer = self._post_json(f'/real_estate/api/properties/{prop_id}/offers', {
            'partner_id': self.partner.id,
            'price': 140000,
        })
        self.assertEqual(offer.status_code, 201)
        offer_id = offer.json()['id']

        deleted = self._delete(f'/real_estate/api/properties/{prop_id}')
        self.assertEqual(deleted.status_code, 204)
        self.assertEqual(deleted.text, '')

        res = self._patch_json(f'/real_estate/api/properties/{prop_id}', {'expected_price': 160000})
        self.assertEqual(res.status_code, 404)
        self.assertFalse(self.env['real.estate.offer'].browse(offer_id).exists())

    def test_action_endpoints_lifecycle_and_idempotency(self):
        # Unauthenticated -> 401
        res = self._post_empty(f'/real_estate/api/properties/{self.prop.id}/sold')
        self.assertEqual(res.status_code, 401)

        # Plain user without real_estate group -> 403
        self._use_api_key(self.plain_user)
        res = self._post_empty(f'/real_estate/api/properties/{self.prop.id}/sold')
        self.assertEqual(res.status_code, 403)

        # Agent workflow on own property
        self._use_api_key(self.agent_user)
        created = self._post_json('/real_estate/api/properties', {
            'name': 'Lifecycle Villa',
            'expected_price': 300000,
        })
        self.assertEqual(created.status_code, 201)
        prop_id = created.json()['id']

        # Selling without accepted offer -> 409
        res = self._post_empty(f'/real_estate/api/properties/{prop_id}/sold')
        self.assertEqual(res.status_code, 409)
        self.assertEqual(res.json()['error'], 'conflict')
        self.assertIn('no accepted offer', res.json()['message'].lower())

        offer_a = self._post_json(f'/real_estate/api/properties/{prop_id}/offers', {
            'partner_id': self.partner.id,
            'price': 290000,
        }).json()['id']
        offer_b = self._post_json(f'/real_estate/api/properties/{prop_id}/offers', {
            'partner_id': self.partner.id,
            'price': 280000,
        }).json()['id']

        # Wrong HTTP method -> 405
        res = self.url_open(f'/real_estate/api/offers/{offer_a}/accept')
        self.assertEqual(res.status_code, 405)

        # Accept offer A -> 200
        res = self._post_empty(f'/real_estate/api/offers/{offer_a}/accept')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()['state'], 'accepted')
        prop_rec = self.env['real.estate.property'].browse(prop_id)
        self.assertEqual(prop_rec.buyer_id, self.partner)
        self.assertEqual(prop_rec.selling_price, 290000)

        # Accept offer B when A is already accepted -> 409
        res = self._post_empty(f'/real_estate/api/offers/{offer_b}/accept')
        self.assertEqual(res.status_code, 409)

        # Accept offer A again (double call) -> 409
        res = self._post_empty(f'/real_estate/api/offers/{offer_a}/accept')
        self.assertEqual(res.status_code, 409)

        # Refuse accepted offer A -> 409
        res = self._post_empty(f'/real_estate/api/offers/{offer_a}/refuse')
        self.assertEqual(res.status_code, 409)

        # Refuse offer B -> 200, then refuse again -> 409
        res = self._post_empty(f'/real_estate/api/offers/{offer_b}/refuse')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()['state'], 'refused')

        res = self._post_empty(f'/real_estate/api/offers/{offer_b}/refuse')
        self.assertEqual(res.status_code, 409)

        # Sold property -> 200 (also verifies invoice_count if real_estate_account installed)
        res = self._post_empty(f'/real_estate/api/properties/{prop_id}/sold')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()['state'], 'sold')
        if 'invoice_count' in res.json():
            self.assertEqual(res.json()['invoice_count'], 2)

        # Sold again (double call) -> 409
        res = self._post_empty(f'/real_estate/api/properties/{prop_id}/sold')
        self.assertEqual(res.status_code, 409)

        # Cancel sold property -> 409
        res = self._post_empty(f'/real_estate/api/properties/{prop_id}/cancel')
        self.assertEqual(res.status_code, 409)

        # Cancel draft/listed property and double-cancel -> 200 then 409
        cancel_target = self._post_json('/real_estate/api/properties', {
            'name': 'Cancelable House',
            'expected_price': 150000,
        }).json()['id']
        res = self._post_empty(f'/real_estate/api/properties/{cancel_target}/cancel')
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()['state'], 'cancelled')
        res = self._post_empty(f'/real_estate/api/properties/{cancel_target}/cancel')
        self.assertEqual(res.status_code, 409)

        # Non-existent IDs -> 404
        res = self._post_empty('/real_estate/api/offers/9999999/accept')
        self.assertEqual(res.status_code, 404)
        res = self._post_empty('/real_estate/api/properties/9999999/sold')
        self.assertEqual(res.status_code, 404)

    def test_action_endpoints_agent_isolation(self):
        other_offer = self.env['real.estate.offer'].with_user(self.other_agent_user).create({
            'property_id': self.other_prop.id,
            'partner_id': self.partner.id,
            'price': 115000.0,
        })

        self._use_api_key(self.agent_user)
        for path in (
            f'/real_estate/api/offers/{other_offer.id}/accept',
            f'/real_estate/api/offers/{other_offer.id}/refuse',
            f'/real_estate/api/properties/{self.other_prop.id}/sold',
            f'/real_estate/api/properties/{self.other_prop.id}/cancel',
        ):
            res = self._post_empty(path)
            self.assertEqual(res.status_code, 404, msg=f'Expected 404 for {path}')
