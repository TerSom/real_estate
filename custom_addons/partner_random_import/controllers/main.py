from odoo import http
from odoo.exceptions import AccessError, UserError
from odoo.http import request

from odoo.addons.partner_random_import.models.partner_random_import import MAX_IMPORT_TOTAL


class PartnerRandomImportController(http.Controller):

    def _error(self, code, message, status):
        return request.make_json_response({'error': code, 'message': message}, status=status)

    @http.route(
        '/partner_random_import/api/import',
        type='http', auth='bearer', bearer_scope='rpc', methods=['POST'], csrf=False,
    )
    def import_contacts(self, **params):
        total = 20
        raw_body = request.httprequest.get_data()
        if raw_body:
            if request.httprequest.mimetype != 'application/json':
                return self._error('unsupported_media_type', 'Content-Type must be application/json', 415)
            try:
                body = request.get_json_data()
            except Exception:
                return self._error('bad_request', 'Body must be a valid JSON object', 400)
            if not isinstance(body, dict):
                return self._error('bad_request', 'Body must be a valid JSON object', 400)
            if 'total' in body:
                val = body['total']
                if isinstance(val, bool) or not isinstance(val, int) or val < 1 or val > MAX_IMPORT_TOTAL:
                    return self._error(
                        'bad_request',
                        f'total must be an integer between 1 and {MAX_IMPORT_TOTAL}',
                        400,
                    )
                total = val

        try:
            summary = request.env['partner.random.import'].import_users(total=total)
        except AccessError:
            return self._error('forbidden', 'You are not allowed to import contacts', 403)
        except UserError as exc:
            return self._error('upstream_error', str(exc), 502)

        return request.make_json_response(summary)
