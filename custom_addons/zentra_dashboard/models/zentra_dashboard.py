from datetime import datetime
from zoneinfo import ZoneInfo

from odoo import api, fields, models
from odoo.exceptions import AccessError, ValidationError
from odoo.tools import get_lang

from .periods import DAY, buckets, parse_period, utc_boundary


class ZentraDashboard(models.AbstractModel):
    _name = 'zentra.dashboard'
    _description = 'Real Estate Executive Dashboard'

    @api.model
    def get_dashboard(self, current=None, comparison=None, granularity='day', demo=False):
        if not self.env.user.has_group('real_estate.group_real_estate_agent'):
            raise AccessError(self.env._('Only Real Estate users can access the dashboard.'))
        if granularity not in ('day', 'week', 'month') or type(demo) is not bool:
            raise ValidationError(self.env._('Invalid dashboard options.'))
        tz = ZoneInfo(self.env.user.tz or 'UTC')
        today = datetime.now(tz).date()
        try:
            start, stop = parse_period(current) if current is not None else (today - 29 * DAY, today + DAY)
            prev_start, prev_stop = parse_period(comparison) if comparison is not None else (start - (stop - start), start)
            if min(start, prev_start).year < 2 or max(stop, prev_stop).year > 9998:
                raise ValueError('Period outside calendar bounds')
        except (ValueError, OverflowError) as error:
            raise ValidationError(self.env._('Select a valid start and end date, at most 366 days apart inclusive.')) from error

        dashboard = self.with_context(tz=tz.key, active_test=False)
        week_start = int(get_lang(self.env).week_start) - 1
        currency = self.env.company.currency_id
        invoice_access = self.env['account.move'].has_access('read')
        period_args = [(start, stop), (prev_start, prev_stop)]
        if demo:
            periods = [dashboard._demo_period(a, b, granularity, week_start) for a, b in period_args]
        else:
            periods = [
                dashboard._live_period(a, b, granularity, week_start, tz, invoice_access)
                for a, b in period_args
            ]
        return {
            'current': [start.isoformat(), (stop - DAY).isoformat()],
            'comparison': [prev_start.isoformat(), (prev_stop - DAY).isoformat()],
            'currency': currency.name,
            'currency_digits': currency.decimal_places,
            'invoice_access': invoice_access,
            'invoice_domain': self._move_domain() + [('property_id', 'any', [('id', '>', 0)])] if invoice_access else None,
            'periods': periods,
        }

    @api.model
    def _move_domain(self):
        return [
            ('company_id', '=', self.env.company.id), ('move_type', '=', 'out_invoice'),
            ('state', '=', 'posted'), ('payment_state', '!=', 'reversed'),
        ]

    @api.model
    def _live_period(self, start, stop, granularity, week_start, tz, invoice_access):
        properties = self.env['real.estate.property']
        viewing = self.env['real.estate.viewing']
        invoices = self.env['account.move']
        start_dt = fields.Datetime.to_string(utc_boundary(start, tz))
        stop_dt = fields.Datetime.to_string(utc_boundary(stop, tz))
        cohort = [('offer_ids', 'any', [('create_date', '>=', start_dt), ('create_date', '<', stop_dt)])]
        accepted = cohort + [('offer_ids', 'any', [('state', '=', 'accepted')])]
        sold = accepted + [('state', '=', 'sold')]
        move_domain = self._move_domain()
        funnel_domains = [cohort, accepted, sold]
        if invoice_access:
            funnel_domains.extend([
                sold + [('invoice_ids', 'any', move_domain)],
                sold + [('invoice_ids', 'any', move_domain + [('payment_state', '=', 'paid')])],
            ])
        funnel = [properties.search_count(domain) for domain in funnel_domains]
        funnel += [None] * (5 - len(funnel))

        volume = None
        volume_domains = []
        property_domain = [('property_id', 'any', [('id', '>', 0)])]
        if invoice_access:
            volume_domain = move_domain + property_domain + [
                ('invoice_date', '>=', start.isoformat()), ('invoice_date', '<', stop.isoformat()),
            ]
            grouped = dict(invoices._read_group(volume_domain, ['payment_state'], ['amount_total_signed:sum']))
            volume = [grouped.get('paid', 0), grouped.get('partial', 0), sum(
                amount for state, amount in grouped.items() if state not in ('paid', 'partial')
            )]
            volume_domains = [
                volume_domain,
                volume_domain + [('payment_state', '=', 'paid')],
                volume_domain + [('payment_state', '=', 'partial')],
                volume_domain + [('payment_state', 'not in', ['paid', 'partial'])],
            ]

        viewing_domain = property_domain + [
            ('state', '!=', 'cancelled'), ('date_start', '>=', start_dt), ('date_start', '<', stop_dt),
        ]
        [(viewings, prospects)] = viewing._read_group(viewing_domain, (), ['__count', 'partner_id:count_distinct'])
        grouping = [f'date_start:{granularity}']
        activity = {
            key.date(): (count, people)
            for key, count, people in viewing._read_group(viewing_domain, grouping, ['__count', 'partner_id:count_distinct'])
        }
        completed = {
            key.date(): set(people.ids)
            for key, people in viewing._read_group(viewing_domain + [('state', '=', 'done')], grouping, ['partner_id:recordset'])
        }
        partners = set().union(*completed.values())
        first_viewings = (
            {person.id: when for person, when in viewing._read_group(
                property_domain + [('state', '=', 'done'), ('partner_id', 'in', sorted(partners)), ('date_start', '<', stop_dt)],
                ['partner_id'], ['date_start:min'],
            )} if partners else {}
        )
        series = []
        for key, lower, upper in buckets(start, stop, granularity, week_start):
            count, people = activity.get(key, (0, 0))
            done = completed.get(key, set())
            boundary = utc_boundary(lower, tz)
            returning = sum(first_viewings[person] < boundary for person in done)
            series.append(self._point(lower, upper, count, people, returning, len(done)))
        return {
            'funnel': funnel, 'volume': volume, 'viewings': viewings, 'prospects': prospects, 'series': series,
            'domains': {'funnel': funnel_domains, 'volume': volume_domains, 'viewings': viewing_domain},
        }

    @api.model
    def _demo_period(self, start, stop, granularity, week_start):
        # ponytail: repeatable synthetic calendar; replace only if a curated dataset is needed.
        length = (stop - start).days
        seed = start.toordinal() % 7
        cohort = length + 14 + seed
        funnel = [cohort, cohort * (75 + seed) // 100, cohort * 62 // 100, cohort * 54 // 100, cohort * 42 // 100]
        days = start.toordinal()
        volume = [length * (1050 + 90 * seed), length * 510, length * (270 + 30 * seed)]
        series = []
        for _, lower, upper in buckets(start, stop, granularity, week_start):
            counts = [6 + (i * 13 % 11) for i in range(lower.toordinal(), upper.toordinal())]
            viewings = sum(counts)
            prospects = viewings - len(counts) * 2
            completed = max(1, prospects * 3 // 4)
            returning = completed * (23 + (lower.toordinal() * 7 % 28)) // 100
            series.append(self._point(lower, upper, viewings, prospects, returning, completed))
        viewings = sum(6 + (i * 13 % 11) for i in range(days, days + length))
        return {'funnel': funnel, 'volume': volume, 'viewings': viewings, 'prospects': viewings - 2 * length, 'series': series, 'domains': {}}

    @api.model
    def _point(self, lower, upper, viewings, prospects, returning, completed):
        return {
            'start': lower.isoformat(), 'end': (upper - DAY).isoformat(),
            'viewings': viewings, 'prospects': prospects, 'returning': returning, 'completed': completed,
        }
