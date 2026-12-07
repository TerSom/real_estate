from unittest.mock import MagicMock, patch

import requests

from odoo.exceptions import UserError
from odoo.tests import TransactionCase, tagged

from odoo.addons.partner_random_import.models.partner_random_import import MAX_PAGES

PATCH_TARGET = (
    'odoo.addons.partner_random_import.models.partner_random_import.requests.get'
)


def _response(results=None, payload=None):
    resp = MagicMock()
    resp.raise_for_status.return_value = None
    resp.json.return_value = (
        payload if payload is not None else {'results': results, 'info': {}}
    )
    return resp


@tagged('post_install', '-at_install')
class TestFetchUsers(TransactionCase):

    def test_walks_pages_until_total_reached(self):
        pages = [_response([{'n': 1}, {'n': 2}]), _response([{'n': 3}, {'n': 4}])]
        with patch(PATCH_TARGET, side_effect=pages) as mocked:
            users = self.env['partner.random.import']._fetch_users(3)
        self.assertEqual(len(users), 3)
        self.assertEqual(mocked.call_count, 2)

    def test_timeout_becomes_user_error(self):
        with patch(PATCH_TARGET, side_effect=requests.exceptions.Timeout()):
            with self.assertRaises(UserError):
                self.env['partner.random.import']._fetch_users(5)

    def test_empty_page_stops_loop(self):
        with patch(PATCH_TARGET, return_value=_response([])) as mocked:
            users = self.env['partner.random.import']._fetch_users(10)
        self.assertEqual(users, [])
        self.assertEqual(mocked.call_count, 1)

    def test_max_pages_caps_pagination(self):
        with patch(PATCH_TARGET, return_value=_response([{'n': 1}])) as mocked:
            users = self.env['partner.random.import']._fetch_users(10_000)
        self.assertEqual(mocked.call_count, MAX_PAGES)
        self.assertEqual(len(users), MAX_PAGES)

    def test_error_payload_becomes_user_error(self):
        with patch(PATCH_TARGET, return_value=_response(payload={'error': 'Service down'})):
            with self.assertRaises(UserError):
                self.env['partner.random.import']._fetch_users(5)
