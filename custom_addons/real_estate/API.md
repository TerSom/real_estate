# Real Estate API authentication

Send `Authorization: Bearer <api_key>` on requests under `/real_estate/api/`.
Use an Odoo key with scope `rpc`. Start with `GET /real_estate/api/whoami`
to check the key's owner. Requests run with that user's existing access
permissions; a valid key does not grant membership in Real Estate groups.
For Bruno or scripts, use the Bearer header instead of a login cookie.

A missing or invalid key on a request without a login session returns HTTP
`401` from Odoo. The response may be HTML, so check the status and
`Content-Type` before parsing JSON. Controller-generated errors, such as
`403`, `404`, `409`, and `422`, still use JSON. Some framework errors, such
as `405`, are not controller-generated.

Use HTTPS outside local development. Use a separate expiring key per
integration and an account with the minimum permissions needed. Store the
key as a secret, never in the URL or in version control.

## Property tags

`POST /real_estate/api/properties` and `PATCH /real_estate/api/properties/<id>`
accept `tag_ids`, a JSON array of existing tag IDs visible to the caller,
for example `{"tag_ids": [3, 7]}`. On `PATCH`, omit `tag_ids` to keep the
current tags, or send `[]` to detach all tags without deleting them.
Responses still return tag names in `tags`. Invalid or unknown IDs return
`400` with an error in `details.tag_ids`.
