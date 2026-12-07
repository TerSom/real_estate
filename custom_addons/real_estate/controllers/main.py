import logging
import math
from psycopg2 import IntegrityError

from odoo import Command, http
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.http import request

_logger = logging.getLogger(__name__)

ROUTE_OPTS = {
    'type': 'http',
    'auth': 'bearer',
    'bearer_scope': 'rpc',
    'csrf': False,
}

PROPERTY_CREATE_FIELDS = {
    'name', 'description', 'postcode', 'expected_price',
    'bedrooms', 'living_area', 'garden', 'garden_area', 'type_id', 'tag_ids',
}

PROPERTY_STATES = {'draft', 'listed', 'sold', 'cancelled'}

OFFER_CREATE_FIELDS = {'partner_id', 'price', 'validity_days'}


class RealEstateApi(http.Controller):

    @http.route(
        '/real_estate/api/whoami',
        methods=['GET'], **ROUTE_OPTS,
    )
    def whoami(self):
        user = request.env.user
        return request.make_json_response({
            'id': user.id, 'name': user.name, 'login': user.login,
        })

    def _error(self, code, message, status, details=None):
        payload = {'error': code, 'message': message}
        if details:
            payload['details'] = details
        return request.make_json_response(payload, status=status)

    def _run_safely(self, action, forbidden_message, rule_status=422):
        """Run a write operation in a savepoint and turn failures into JSON errors.
        Returns (result, None) on success or (None, error_response) on failure."""
        try:
            with request.env.cr.savepoint():
                return action(), None
        except AccessError:
            return None, self._error('forbidden', forbidden_message, 403)
        except (ValidationError, UserError) as exc:
            code = 'conflict' if rule_status == 409 else 'validation_error'
            return None, self._error(code, str(exc), rule_status)
        except IntegrityError:
            _logger.warning('Database rule violated in API call', exc_info=True)
            return None, self._error(
                'validation_error', 'The data violates a database rule', 422,
            )

    def _is_valid_int(self, value):
        return not isinstance(value, bool) and isinstance(value, int)

    def _is_valid_number(self, value):
        return (
            not isinstance(value, bool)
            and isinstance(value, (int, float))
            and math.isfinite(value)
        )

    def _read_json_body(self):
        try:
            body = request.get_json_data()
        except Exception:
            return None
        return body if isinstance(body, dict) else None

    def _parse_json_request(self):
        if request.httprequest.mimetype != 'application/json':
            return None, self._error(
                'unsupported_media_type', 'Content-Type must be application/json', 415,
            )
        body = self._read_json_body()
        if body is None:
            return None, self._error(
                'bad_request', 'Body must be a valid JSON object', 400,
            )
        return body, None

    def _get_offer_counts(self, properties):
        if not properties:
            return {}
        return {
            prop.id: count
            for prop, count in properties.env['real.estate.offer']._read_group(
                [('property_id', 'in', properties.ids)],
                ['property_id'],
                ['__count'],
            )
        }

    def _serialize_properties(self, properties):
        offer_counts = self._get_offer_counts(properties)
        return [
            self._serialize_property(p, offer_counts=offer_counts)
            for p in properties
        ]

    def _serialize_property(self, prop, offer_counts=None):
        if offer_counts is None:
            offer_counts = self._get_offer_counts(prop)
        return {
            'id': prop.id,
            'code': prop.code,
            'name': prop.name,
            'state': prop.state,
            'expected_price': prop.expected_price,
            'bedrooms': prop.bedrooms,
            'garden': prop.garden,
            'garden_area': prop.garden_area if prop.garden else None,
            'postcode': prop.postcode or None,
            'type': prop.type_id.name or None,
            'tags': prop.tag_ids.mapped('name'),
            'offer_count': offer_counts.get(prop.id, 0),
            'date_availability': (
                prop.date_availability.isoformat() if prop.date_availability else None
            ),
        }

    def _serialize_offer(self, offer):
        return {
            'id': offer.id,
            'property_id': offer.property_id.id,
            'partner': offer.partner_id.name,
            'price': offer.price,
            'state': offer.state,
            'validity_days': offer.validity_days,
            'date_deadline': (
                offer.date_deadline.isoformat() if offer.date_deadline else None
            ),
            'property_state': offer.property_id.state,
        }

    def _validate_property_vals(self, body, partial=False, current_garden=False):
        problems = {}
        for key in sorted(set(body) - PROPERTY_CREATE_FIELDS):
            problems[key] = 'field not allowed'

        if not partial or 'name' in body:
            name = body.get('name')
            if not isinstance(name, str) or not name.strip():
                problems['name'] = 'required, non-empty text' if not partial else 'must be non-empty text'

        for str_field in ('description', 'postcode'):
            if str_field in body and body[str_field] is not None and not isinstance(body[str_field], str):
                problems[str_field] = f'{str_field} must be text or null'

        if not partial or 'expected_price' in body:
            price = body.get('expected_price')
            if not self._is_valid_number(price) or price < 0:
                problems['expected_price'] = (
                    'required, finite number >= 0' if not partial else 'must be a finite number >= 0'
                )

        if 'bedrooms' in body:
            bedrooms = body['bedrooms']
            if not self._is_valid_int(bedrooms) or bedrooms < 0:
                problems['bedrooms'] = 'bedrooms must be an integer >= 0'

        if 'living_area' in body:
            living_area = body['living_area']
            if not self._is_valid_int(living_area) or living_area < 0:
                problems['living_area'] = 'living_area must be an integer >= 0'

        if 'garden' in body and not isinstance(body['garden'], bool):
            problems['garden'] = 'garden must be a boolean'

        effective_garden = body['garden'] if isinstance(body.get('garden'), bool) else current_garden
        if 'garden_area' in body:
            garden_area = body['garden_area']
            if not self._is_valid_int(garden_area) or garden_area < 0:
                problems['garden_area'] = 'garden_area must be an integer >= 0'
            elif garden_area > 0 and not effective_garden:
                problems['garden_area'] = 'garden_area requires garden to be true'

        type_id = body.get('type_id')
        if type_id is not None:
            found = (
                self._is_valid_int(type_id)
                and type_id > 0
                and request.env['real.estate.type'].search([('id', '=', type_id)], limit=1)
            )
            if not found:
                problems['type_id'] = 'unknown property type'

        vals = {k: v for k, v in body.items() if k in PROPERTY_CREATE_FIELDS}
        if 'tag_ids' in vals:
            tag_ids = vals.pop('tag_ids')
            if not isinstance(tag_ids, list) or not all(
                self._is_valid_int(tag_id) and tag_id > 0 for tag_id in tag_ids
            ):
                problems['tag_ids'] = 'must be a list of positive integer IDs'
            elif tag_ids and (
                any(tag_id > 2**31 - 1 for tag_id in tag_ids)
                or set(request.env['real.estate.tag'].search([('id', 'in', tag_ids)]).ids) != set(tag_ids)
            ):
                problems['tag_ids'] = 'contains an unknown property tag'
            else:
                vals['tag_ids'] = [Command.set(tag_ids)]

        if vals.get('garden') is False and 'garden_area' not in vals:
            vals['garden_area'] = 0
        if isinstance(vals.get('name'), str):
            vals['name'] = vals['name'].strip()
        if isinstance(vals.get('postcode'), str):
            vals['postcode'] = vals['postcode'].strip()
        return vals, problems

    def _validate_offer_vals(self, body):
        problems = {}
        for key in sorted(set(body) - OFFER_CREATE_FIELDS):
            problems[key] = 'field not allowed'

        partner_id = body.get('partner_id')
        if (
            not self._is_valid_int(partner_id)
            or partner_id <= 0
            or not request.env['res.partner'].search([('id', '=', partner_id)], limit=1)
        ):
            problems['partner_id'] = 'required, id of an existing partner'

        price = body.get('price')
        if not self._is_valid_number(price) or price <= 0:
            problems['price'] = 'required, finite number > 0'

        if 'validity_days' in body:
            days = body['validity_days']
            if not self._is_valid_int(days) or days < 1:
                problems['validity_days'] = 'must be an integer >= 1'

        return {k: v for k, v in body.items() if k in OFFER_CREATE_FIELDS}, problems

    @http.route('/real_estate/api/properties', methods=['GET'], **ROUTE_OPTS)
    def list_properties(self, **params):
        try:
            limit = max(1, min(int(params.get('limit', 20)), 100))
            offset = max(0, int(params.get('offset', 0)))
        except ValueError:
            return self._error('bad_request', 'limit and offset must be integers', 400)

        domain = []
        state = params.get('state')
        if state:
            if state not in PROPERTY_STATES:
                return self._error('bad_request', 'Invalid state filter', 400)
            domain.append(('state', '=', state))
        if params.get('postcode'):
            domain.append(('postcode', '=', params['postcode'].strip()))

        try:
            Property = request.env['real.estate.property']
            total = Property.search_count(domain)
            records = Property.search(domain, limit=limit, offset=offset, order='id')
        except AccessError:
            return self._error('forbidden', 'You are not allowed to read properties', 403)

        return request.make_json_response({
            'total': total,
            'limit': limit,
            'offset': offset,
            'records': self._serialize_properties(records),
        })

    @http.route('/real_estate/api/properties', methods=['POST'], **ROUTE_OPTS)
    def create_property(self, **params):
        body, err = self._parse_json_request()
        if err:
            return err

        try:
            vals, problems = self._validate_property_vals(body)
        except AccessError:
            return self._error('forbidden', 'You are not allowed to access property references', 403)
        if problems:
            return self._error('bad_request', 'Invalid input', 400, details=problems)

        prop, error = self._run_safely(
            lambda: request.env['real.estate.property'].create(vals),
            'You are not allowed to create properties',
        )
        if error:
            return error

        return request.make_json_response(
            self._serialize_property(prop), status=201,
        )

    @http.route(
        '/real_estate/api/properties/<int:property_id>',
        methods=['PATCH'], **ROUTE_OPTS,
    )
    def update_property(self, property_id, **params):
        try:
            prop = request.env['real.estate.property'].search(
                [('id', '=', property_id)], limit=1,
            )
        except AccessError:
            return self._error('forbidden', 'You are not allowed to access properties', 403)
        if not prop:
            return self._error('not_found', 'Property not found', 404)

        body, err = self._parse_json_request()
        if err:
            return err
        if not body:
            return self._error('bad_request', 'Nothing to update', 400)

        try:
            vals, problems = self._validate_property_vals(
                body, partial=True, current_garden=prop.garden,
            )
        except AccessError:
            return self._error('forbidden', 'You are not allowed to access property references', 403)
        if problems:
            return self._error('bad_request', 'Invalid input', 400, details=problems)

        _, error = self._run_safely(
            lambda: prop.write(vals),
            'You are not allowed to update this property',
        )
        if error:
            return error

        return request.make_json_response(self._serialize_property(prop))

    @http.route(
        '/real_estate/api/properties/<int:property_id>',
        methods=['DELETE'], **ROUTE_OPTS,
    )
    def delete_property(self, property_id, **params):
        try:
            prop = request.env['real.estate.property'].search(
                [('id', '=', property_id)], limit=1,
            )
        except AccessError:
            return self._error('forbidden', 'You are not allowed to access properties', 403)
        if not prop:
            return self._error('not_found', 'Property not found', 404)

        _, error = self._run_safely(
            prop.unlink,
            'You are not allowed to delete this property',
        )
        if error:
            return error

        return request.make_response('', status=204)

    @http.route('/real_estate/api/properties/<int:property_id>/offers', methods=['POST'], **ROUTE_OPTS)
    def create_offer(self, property_id, **params):
        try:
            prop = request.env['real.estate.property'].search(
                [('id', '=', property_id)], limit=1,
            )
        except AccessError:
            return self._error('forbidden', 'You are not allowed to access properties', 403)
        if not prop:
            return self._error('not_found', 'Property not found', 404)
        if prop.state in ('sold', 'cancelled'):
            return self._error(
                'validation_error',
                f'Cannot create an offer on a {prop.state} property',
                422,
            )

        body, err = self._parse_json_request()
        if err:
            return err

        try:
            vals, problems = self._validate_offer_vals(body)
        except AccessError:
            return self._error('forbidden', 'You are not allowed to access offer references', 403)
        if problems:
            return self._error('bad_request', 'Invalid input', 400, details=problems)

        vals['property_id'] = prop.id
        offer, error = self._run_safely(
            lambda: request.env['real.estate.offer'].create(vals),
            'You are not allowed to create offers',
        )
        if error:
            return error

        return request.make_json_response(self._serialize_offer(offer), status=201)

    def _offer_action(self, offer_id, method_name, forbidden_message):
        try:
            offer = request.env['real.estate.offer'].search(
                [('id', '=', offer_id)], limit=1,
            )
        except AccessError:
            return self._error('forbidden', 'You are not allowed to access offers', 403)
        if not offer:
            return self._error('not_found', 'Offer not found', 404)

        _, error = self._run_safely(
            getattr(offer, method_name), forbidden_message, rule_status=409,
        )
        if error:
            return error
        return request.make_json_response(self._serialize_offer(offer))

    def _property_action(self, property_id, method_name, forbidden_message):
        try:
            prop = request.env['real.estate.property'].search(
                [('id', '=', property_id)], limit=1,
            )
        except AccessError:
            return self._error('forbidden', 'You are not allowed to access properties', 403)
        if not prop:
            return self._error('not_found', 'Property not found', 404)

        _, error = self._run_safely(
            getattr(prop, method_name), forbidden_message, rule_status=409,
        )
        if error:
            return error
        return request.make_json_response(self._serialize_property(prop))

    @http.route(
        '/real_estate/api/offers/<int:offer_id>/accept',
        methods=['POST'], **ROUTE_OPTS,
    )
    def accept_offer(self, offer_id, **params):
        return self._offer_action(
            offer_id, 'action_accept', 'You are not allowed to accept this offer',
        )

    @http.route(
        '/real_estate/api/offers/<int:offer_id>/refuse',
        methods=['POST'], **ROUTE_OPTS,
    )
    def refuse_offer(self, offer_id, **params):
        return self._offer_action(
            offer_id, 'action_refuse', 'You are not allowed to refuse this offer',
        )

    @http.route(
        '/real_estate/api/properties/<int:property_id>/sold',
        methods=['POST'], **ROUTE_OPTS,
    )
    def sell_property(self, property_id, **params):
        return self._property_action(
            property_id, 'action_sold', 'You are not allowed to sell this property',
        )

    @http.route(
        '/real_estate/api/properties/<int:property_id>/cancel',
        methods=['POST'], **ROUTE_OPTS,
    )
    def cancel_property(self, property_id, **params):
        return self._property_action(
            property_id, 'action_cancel', 'You are not allowed to cancel this property',
        )
