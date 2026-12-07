from odoo.addons.real_estate.controllers.main import RealEstateApi


class RealEstateAccountApi(RealEstateApi):

    def _serialize_property(self, prop, offer_counts=None):
        data = super()._serialize_property(prop, offer_counts=offer_counts)
        data['invoice_count'] = prop.invoice_count
        return data
