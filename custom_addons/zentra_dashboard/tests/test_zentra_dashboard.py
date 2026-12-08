from datetime import timedelta

from odoo import Command
from odoo.addons.account.tests.common import AccountTestInvoicingCommon
from odoo.exceptions import AccessError, ValidationError
from odoo.tests import tagged
from odoo.tests.common import new_test_user


@tagged('post_install', '-at_install')
class TestZentraDashboard(AccountTestInvoicingCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.agent = new_test_user(cls.env, login='zentra_agent', groups='real_estate.group_real_estate_agent', tz='UTC')
        cls.accounting_agent = new_test_user(
            cls.env, login='zentra_accounting_agent',
            groups='real_estate.group_real_estate_manager,account.group_account_readonly', tz='UTC',
        )
        cls.outsider = new_test_user(cls.env, login='zentra_outsider')
        cls.today = cls.env.cr.now().date()
        cls.today_iso = cls.today.isoformat()
        cls.property_model = cls.env['real.estate.property']
        cls.own, cls.other = cls.property_model.create([
            {'name': 'Zentra own', 'expected_price': 100, 'agent_id': cls.agent.id},
            {'name': 'Zentra other', 'expected_price': 200, 'agent_id': cls.accounting_agent.id},
        ])
        cls.offer, _, cls.other_offer = cls.env['real.estate.offer'].create([
            {'property_id': prop.id, 'partner_id': buyer.id, 'price': 100}
            for prop, buyer in ((cls.own, cls.partner_a), (cls.own, cls.partner_b), (cls.other, cls.partner_b))
        ])

    def dashboard(self, user, **kwargs):
        return self.env['zentra.dashboard'].with_user(user).get_dashboard(
            [self.today_iso, self.today_iso], ['2000-01-01', '2000-01-01'], **kwargs,
        )

    def test_agent_only_counts_visible_properties_not_duplicate_offers(self):
        self.offer.action_accept()
        result = self.dashboard(self.agent)['periods'][0]
        self.assertEqual(result['funnel'], [1, 1, 0, None, None])
        self.assertIsNone(result['volume'])
        self.assertEqual(
            self.property_model.with_user(self.agent).search(result['domains']['funnel'][0]),
            self.own.with_user(self.agent),
        )

    def test_posted_invoice_metrics_ignore_other_company(self):
        self.offer.action_accept()
        self.own.action_sold()
        invoice = self.own.invoice_ids.filtered(lambda move: move.move_type == 'out_invoice')
        invoice.invoice_date = self.today
        invoice.action_post()
        company = self.setup_other_company()['company']
        self.accounting_agent.company_ids = [Command.link(company.id)]
        self._create_invoice(
            partner_id=self.partner_a, company_id=company, property_id=self.own.id,
            invoice_date=self.today_iso, post=True,
            invoice_line_ids=[self._prepare_invoice_line(name='Other company', price_unit=999, tax_ids=[])],
        )
        result = self.env['zentra.dashboard'].with_user(self.accounting_agent).with_context(
            allowed_company_ids=[self.env.company.id, company.id],
        ).get_dashboard([self.today_iso, self.today_iso])['periods'][0]
        self.assertEqual(result['funnel'], [2, 1, 1, 1, 0])
        self.assertEqual(result['volume'], [0, 0, invoice.amount_total_signed])

    def test_returning_viewer_requires_completed_viewing_before_bucket(self):
        viewing = self.env['real.estate.viewing']
        previous = self.today - timedelta(days=1)
        for day, hour, buyer in ((previous, '09', self.partner_a), (self.today, '09', self.partner_a),
                                 (self.today, '11', self.partner_a), (self.today, '13', self.partner_b)):
            record = viewing.create({
                'property_id': self.own.id, 'agent_id': self.agent.id, 'partner_id': buyer.id,
                'date_start': f'{day.isoformat()} {hour}:00:00',
            })
            record.action_done()
        result = self.dashboard(self.agent)['periods'][0]
        self.assertEqual((result['viewings'], result['prospects']), (3, 2))
        self.assertEqual((result['series'][0]['returning'], result['series'][0]['completed']), (1, 2))

    def test_rpc_rejects_outsider_and_invalid_granularity(self):
        with self.assertRaises(AccessError):
            self.dashboard(self.outsider, demo=True)
        with self.assertRaises(ValidationError):
            self.dashboard(self.agent, granularity='year')
        result = self.dashboard(self.agent, demo=True)['periods'][0]
        self.assertGreater(result['funnel'][4], 0)
        self.assertEqual(result['domains'], {})
