# -*- coding: utf-8 -*-
from odoo import models, fields


class ResPartner(models.Model):
    _inherit = 'res.partner'

    is_marketplace_vendor = fields.Boolean(
        string='Marketplace Vendor',
        compute='_compute_is_marketplace_vendor',
        store=True,
    )
    marketplace_vendor_id = fields.Many2one(
        'marketplace.vendor',
        string='Vendor Profile',
        compute='_compute_is_marketplace_vendor',
        store=True,
    )

    def _compute_is_marketplace_vendor(self):
        for rec in self:
            vendor = self.env['marketplace.vendor'].search(
                [('partner_id', '=', rec.id)], limit=1)
            rec.marketplace_vendor_id  = vendor
            rec.is_marketplace_vendor  = bool(vendor)
