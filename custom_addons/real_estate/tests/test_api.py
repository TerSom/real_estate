import json

from odoo.tests import HttpCase, tagged


@tagged('post_install', '-at_install')
class TestRealEstateApi(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.agent_group = cls.env.ref('real_estate.group_real_estate_agent')
        cls.agent_user = cls.env['res.users'].create({
            'name': 'API Agent',
            'login': 'api_agent_test',
            'password': 'api_agent_test_pw',
            'group_ids': [(6, 0, [cls.env.ref('base.group_user').id, cls.agent_group.id])],
        })
        cls.plain_user = cls.env['res.users'].create({
            'name': 'API Plain User',
            'login': 'api_plain_test',
            'password': 'api_plain_test_pw',
            'group_ids': [(6, 0, [cls.env.ref('base.group_user').id])],
        })
        cls.partner = cls.env['res.partner'].create({'name': 'API Buyer'})
        cls.prop_type = cls.env['real.estate.type'].create({'name': 'API Villa'})
        cls.prop = cls.env['real.estate.property'].with_user(cls.agent_user).create({
            'name': 'API Open House',
            'expected_price': 100000.0,
        })
        cls.cancelled_prop = cls.env['real.estate.property'].with_user(cls.agent_user).create({
            'name': 'API Cancelled House',
            'expected_price': 100000.0,
        })
        cls.cancelled_prop.action_cancel()

    def _post_json(self, path, payload, raw=None):
        data = raw if raw is not None else json.dumps(payload)
        return self.url_open(
            path,
            data=data,
            headers={'Content-Type': 'application/json'},
        )

    def test_list_properties_auth_and_filters(self):
        res = self.url_open('/real_estate/api/properties')
        self.assertEqual(res.status_code, 401)

        self.authenticate('api_plain_test', 'api_plain_test_pw')
        res = self.url_open('/real_estate/api/properties')
        self.assertEqual(res.status_code, 403)

        self.authenticate('api_agent_test', 'api_agent_test_pw')
        res = self.url_open('/real_estate/api/properties?state=bogus')
        self.assertEqual(res.status_code, 400)

        res = self.url_open('/real_estate/api/properties?limit=abc')
        self.assertEqual(res.status_code, 400)

        res = self.url_open('/real_estate/api/properties')
        self.assertEqual(res.status_code, 200)
        ids = [r['id'] for r in res.json()['records']]
        self.assertIn(self.prop.id, ids)

    def test_create_property_validation_and_success(self):
        self.authenticate('api_agent_test', 'api_agent_test_pw')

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
            'name': '  Clean House  ',
            'expected_price': 250000,
            'postcode': ' 12345 ',
            'garden': True,
            'type_id': self.prop_type.id,
        })
        self.assertEqual(res.status_code, 201)
        body = res.json()
        self.assertEqual(body['name'], 'Clean House')
        self.assertEqual(body['postcode'], '12345')
        self.assertEqual(body['type'], 'API Villa')

    def test_create_offer_prevention_and_success(self):
        self.authenticate('api_agent_test', 'api_agent_test_pw')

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
