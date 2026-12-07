from odoo import fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    external_source = fields.Char(copy=False, index=True, readonly=True)
    external_id = fields.Char(copy=False, index=True, readonly=True)

    _external_unique = models.Constraint(
        'UNIQUE(external_source, external_id)',
        'This external record has already been imported.',
    )
