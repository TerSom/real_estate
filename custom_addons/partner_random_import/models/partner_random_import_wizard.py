from odoo import api, fields, models
from odoo.exceptions import ValidationError

from .partner_random_import import MAX_IMPORT_TOTAL


class PartnerRandomImportWizard(models.TransientModel):
    _name = 'partner.random.import.wizard'
    _description = 'Import Random Users Wizard'

    total = fields.Integer(default=20, required=True)

    @api.constrains('total')
    def _check_total(self):
        for wizard in self:
            if not 1 <= wizard.total <= MAX_IMPORT_TOTAL:
                raise ValidationError(self.env._(
                    'Choose a number between 1 and %s.', MAX_IMPORT_TOTAL,
                ))

    def action_import(self):
        self.ensure_one()
        result = self.env['partner.random.import'].import_users(self.total)
        message = self.env._(
            'Created: %(created)s, updated: %(updated)s, '
            'unchanged: %(unchanged)s, invalid: %(invalid)s.',
            **result,
        )
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': self.env._('Import finished'),
                'message': message,
                'type': 'success',
                'next': {'type': 'ir.actions.client', 'tag': 'soft_reload'},
            },
        }
