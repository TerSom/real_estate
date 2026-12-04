from odoo.addons.real_estate.controllers.main import RealEstateApi


class RealEstateAccountApi(RealEstateApi):

    def _serialize_property(self, prop):
        data = super()._serialize_property(prop)
        data['invoice_count'] = prop.invoice_count
        return data
