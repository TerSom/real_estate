import logging

from odoo import Command
from odoo.tests import TransactionCase, tagged
from odoo.tests.common import new_test_user

from odoo.addons.real_estate.controllers.main import RealEstateApi

_logger = logging.getLogger(__name__)


@tagged('post_install', '-at_install')
class TestApiQueryCount(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.api = RealEstateApi()
        cls.agent = new_test_user(
            cls.env,
            login='query_agent',
            groups='base.group_user,real_estate.group_real_estate_agent',
        )
        cls.prop_type = cls.env['real.estate.type'].create({'name': 'Query Type'})
        cls.tags = cls.env['real.estate.tag'].create(
            [{'name': f'Query Tag {i}'} for i in range(3)],
        )
        cls.env['real.estate.property'].create([{
            'name': f'Query Prop {i}',
            'expected_price': 1000,
            'agent_id': cls.agent.id,
            'type_id': cls.prop_type.id,
            'tag_ids': [Command.set(cls.tags.ids)],
        } for i in range(50)])

    def _count_queries(self, limit):
        env = self.env(user=self.agent)
        env.flush_all()
        env.invalidate_all()
        before = self.cr.sql_log_count
        records = env['real.estate.property'].search(
            [('agent_id', '=', self.agent.id)], limit=limit, order='id',
        )
        rows = self.api._serialize_properties(records)
        self.assertEqual(len(rows), limit)
        return self.cr.sql_log_count - before

    def test_list_serializer_query_count_is_constant(self):
        self._count_queries(5)
        few = self._count_queries(5)
        many = self._count_queries(50)
        _logger.info('Serializer queries: 5 rows=%s, 50 rows=%s', few, many)
        self.assertLessEqual(many, few + 1, f'5 rows: {few}, 50 rows: {many}')
