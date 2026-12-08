import logging

import requests

from odoo import api, models
from odoo.exceptions import AccessError, UserError

_logger = logging.getLogger(__name__)

DEFAULT_BASE_URL = 'https://randomuser.me/api/1.4/'
EXTERNAL_SOURCE = 'randomuser'
REQUEST_TIMEOUT = 10
MAX_PAGES = 5
MAX_PAGE_SIZE = 100
MAX_IMPORT_TOTAL = 500


class PartnerRandomImport(models.AbstractModel):
    _name = 'partner.random.import'
    _description = 'Random User Import Service'

    @api.model
    def _get_config(self):
        params = self.env['ir.config_parameter'].sudo()
        page_size = params.get_int('partner_random_import.page_size', 20)
        return {
            'base_url': params.get_str(
                'partner_random_import.base_url', DEFAULT_BASE_URL,
            ),
            'seed': params.get_str('partner_random_import.seed', 'odoo'),
            'page_size': max(1, min(page_size, MAX_PAGE_SIZE)),
        }

    @api.model
    def _request_page(self, base_url, params):
        try:
            response = requests.get(base_url, params=params, timeout=REQUEST_TIMEOUT)
            response.raise_for_status()
        except requests.exceptions.RequestException as exc:
            _logger.warning('Random user request failed: %s', exc)
            raise UserError(
                self.env._('Could not reach the user service (%s).', type(exc).__name__)
            ) from exc

        try:
            payload = response.json()
        except ValueError as exc:
            raise UserError(self.env._('The user service returned an invalid response.')) from exc

        if not isinstance(payload, dict) or 'error' in payload:
            raise UserError(self.env._('The user service reported an error.'))
        return payload

    @api.model
    def _fetch_users(self, total):
        """Return up to ``total`` raw user dicts, walking the pages."""
        config = self._get_config()
        users = []
        page = 1
        while len(users) < total and page <= MAX_PAGES:
            payload = self._request_page(config['base_url'], {
                'results': config['page_size'],
                'page': page,
                'seed': config['seed'],
                'nat': 'us,gb,fr',
                'inc': 'name,email,phone,location,login,nat',
            })
            batch = payload.get('results') or []
            if not batch:
                break
            users.extend(batch)
            page += 1
        return users[:total]

    @api.model
    def _map_user(self, raw, country_map):
        if not isinstance(raw, dict):
            return None
        login = raw.get('login') or {}
        uuid = (login.get('uuid') or '').strip() if isinstance(login, dict) else ''
        if not uuid:
            return None

        name_data = raw.get('name') or {}
        if isinstance(name_data, dict):
            full_name = f"{name_data.get('first') or ''} {name_data.get('last') or ''}".strip()
        else:
            full_name = ''
        email = (raw.get('email') or '').strip().lower() or False
        phone = (raw.get('phone') or '').strip() or False

        location = raw.get('location') or {}
        street = False
        city = False
        zip_code = False
        if isinstance(location, dict):
            street_data = location.get('street')
            if isinstance(street_data, dict):
                num = street_data.get('number')
                num_str = '' if num is None else str(num).strip()
                street_name = (street_data.get('name') or '').strip()
                street = f"{num_str} {street_name}".strip() or False
            elif isinstance(street_data, str):
                street = street_data.strip() or False
            city = (location.get('city') or '').strip() or False
            postcode = location.get('postcode')
            if postcode not in (None, ''):
                zip_code = str(postcode).strip() or False

        nat = (raw.get('nat') or '').strip().upper()
        return {
            'external_source': EXTERNAL_SOURCE,
            'external_id': uuid,
            'name': full_name or email or uuid,
            'email': email,
            'phone': phone,
            'street': street,
            'city': city,
            'zip': zip_code,
            'country_id': country_map.get(nat, False),
        }

    @api.model
    def import_users(self, total=20):
        """Entry point for users (wizard, RPC): checks rights, then imports."""
        if not self.env.user.has_group('base.group_partner_manager'):
            raise AccessError(self.env._('You are not allowed to import contacts.'))
        self.env['res.partner'].check_access('create')
        self.env['res.partner'].check_access('write')
        return self._import_batch(total)

    @api.model
    def _import_batch(self, total):
        """Core import. The caller is responsible for authorization."""
        total = max(1, min(int(total), MAX_IMPORT_TOTAL))
        Partner = self.env['res.partner'].with_context(
            active_test=False,
            tracking_disable=True,
            mail_create_nolog=True,
        )

        raw_users = self._fetch_users(total)
        nat_codes = {
            (u.get('nat') or '').strip().upper()
            for u in raw_users
            if isinstance(u, dict) and u.get('nat')
        }
        country_map = {}
        if nat_codes:
            countries = self.env['res.country'].search([('code', 'in', list(nat_codes))])
            country_map = {c.code.upper(): c.id for c in countries}

        mapped_rows = []
        seen_ids = set()
        for raw in raw_users:
            vals = self._map_user(raw, country_map)
            if not vals or vals['external_id'] in seen_ids:
                continue
            seen_ids.add(vals['external_id'])
            mapped_rows.append(vals)

        invalid = len(raw_users) - len(mapped_rows)
        if not mapped_rows:
            return {
                'fetched': len(raw_users),
                'created': 0,
                'updated': 0,
                'unchanged': 0,
                'invalid': invalid,
            }

        existing = {
            p.external_id: p
            for p in Partner.search([
                ('external_source', '=', EXTERNAL_SOURCE),
                ('external_id', 'in', list(seen_ids)),
            ])
        }

        to_create = []
        updated = 0
        unchanged = 0
        compare_fields = ('name', 'email', 'phone', 'street', 'city', 'zip')

        for vals in mapped_rows:
            partner = existing.get(vals['external_id'])
            if not partner:
                to_create.append(vals)
                continue
            changes = {
                field: vals[field]
                for field in compare_fields
                if (getattr(partner, field) or False) != vals[field]
            }
            if (partner.country_id.id or False) != vals['country_id']:
                changes['country_id'] = vals['country_id']
            if changes:
                partner.write(changes)
                updated += 1
            else:
                unchanged += 1

        if to_create:
            Partner.create(to_create)

        return {
            'fetched': len(raw_users),
            'created': len(to_create),
            'updated': updated,
            'unchanged': unchanged,
            'invalid': invalid,
        }

    @api.model
    def _cron_import_users(self):
        params = self.env['ir.config_parameter'].sudo()
        total = max(1, min(params.get_int('partner_random_import.cron_total', 20), MAX_IMPORT_TOTAL))
        try:
            result = self._import_batch(total)
        except UserError as exc:
            _logger.warning('Scheduled random user import failed: %s', exc)
            return
        _logger.info('Scheduled random user import finished: %s', result)
