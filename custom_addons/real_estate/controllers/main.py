from odoo import http
from odoo.http import request
from odoo.exceptions import AccessError,UserError,ValidationError


PROPERTY_CREATE_FIELDS = {
    'name', 'description', 'postcode', 'expected_price',
    'bedrooms', 'living_area', 'garden', 'type_id',
    }

class RealEstateApi(http.Controller):

    def _error(self, code, message, status, details=None):
        payload = {'error': code, 'message': message}
        if details:
            payload['details'] = details
        return request.make_json_response(payload,status=status)

    def _require_login(self):
        if request.env.user._is_public():
            return self._error('unauthorized','login required',401)
        return None

    def _serialize_property(self, prop):
        return {
            'id': prop.id,
            'code': prop.code,
            'name': prop.name,
            'state': prop.state,
            'expected_price': prop.expected_price,
            'bedrooms': prop.bedrooms,
            'postcode': prop.postcode or None,
            'type': prop.type_id.name or None,
            'tags': prop.tag_ids.mapped('name'),
            'date_availability': (
                prop.date_availability.isoformat() if prop.date_availability else None
            ),
    }

    def _read_json_body(self):
        try:
            body = request.get_json_data()
        except Exception:
            return None
        return body if isinstance(body, dict) else None

    def _validate_property_vals(self, body):
        problems = {}
        for key in sorted(set(body) - PROPERTY_CREATE_FIELDS):
            problems[key] = 'field not allowed'

        name = body.get('name')
        if not isinstance(name, str) or not name.strip():
            problems['name'] = 'required, non-empty text'

        price = body.get('expected_price')
        if isinstance(price, bool) or not isinstance(price, (int, float)) or price < 0:
            problems['expected_price'] = 'required, number >= 0'

        bedrooms = body.get('bedrooms')
        if bedrooms is not None and (
            isinstance(bedrooms, bool) or not isinstance(bedrooms, int) or bedrooms < 0
        ):
            problems['bedrooms'] = 'bedrooms must be an integer >= 0'

        living_area = body.get('living_area')
        if living_area is not None and (
            isinstance(living_area, bool) or not isinstance(living_area, int) or living_area < 0
        ):
            problems['living_area'] = 'living_area must be an integer >= 0'

        type_id = body.get('type_id')
        if type_id is not None:
            found = isinstance(type_id, int) and request.env['real.estate.type'].search(
                [('id', '=', type_id)], limit=1,
            )
            if not found:
                problems['type_id'] = 'unknown property type'

        return {k: v for k, v in body.items() if k in PROPERTY_CREATE_FIELDS}, problems

    @http.route('/real_estate/api/properties', type='http',auth='public',methods=['GET'])
    def list_properties(self, **params):
        denied = self._require_login()
        if denied:
            return denied

        try:
            limit = max(1, min(int(params.get('limit', 20)), 100))
            offset = max(0, int(params.get('offset', 0)))
        except ValueError:
            return self._error('bad_request', 'limit and offset must be integers', 400)
        
        domain = []
        if params.get('state'):
            domain.append(('state', '=', params['state']))
        if params.get('postcode'):
            domain.append(('postcode', '=', params['postcode']))

        Property = request.env['real.estate.property']
        total = Property.search_count(domain)
        records = Property.search(domain, limit=limit, offset=offset, order='id')

        return request.make_json_response({
            'total': total,
            'limit': limit,
            'offset': offset,
            'records': [self._serialize_property(p) for p in records],
        })

    @http.route('/real_estate/api/properties',type='http', auth='public', methods=['POST'], csrf=False,)
    def create_property(self, **params):
        denied = self._require_login()
        if denied:
            return denied

        if request.httprequest.mimetype != 'application/json':
            return self._error(
                'unsupported_media_type', 'Content-Type must be application/json', 415,
            )

        body = self._read_json_body()
        if body is None:
            return self._error('bad_request', 'Body must be a valid JSON object', 400)

        vals, problems = self._validate_property_vals(body)
        if problems:
            return self._error('bad_request', 'Invalid input', 400, details=problems)

        try:
            with request.env.cr.savepoint():
                prop = request.env['real.estate.property'].create(vals)
        except AccessError:
            return self._error('forbidden', 'You are not allowed to create properties', 403)
        except (ValidationError, UserError) as exc:
            return self._error('validation_error', str(exc), 422)

        return request.make_json_response(
            self._serialize_property(prop), status=201,
        )