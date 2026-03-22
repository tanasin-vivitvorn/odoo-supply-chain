# -*- coding: utf-8 -*-
from odoo import models, fields, api


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    marketplace_vendor_id = fields.Many2one(
        'marketplace.vendor',
        string='Marketplace Vendor',
        index=True,
        help='The vendor who sells this product on the marketplace',
    )
    marketplace_listed = fields.Boolean(
        string='Listed on Marketplace',
        default=True,
        help='Show this product on the public marketplace storefront',
    )
    marketplace_sku   = fields.Char(string='Vendor SKU')
    marketplace_notes = fields.Text(string='Vendor Notes (internal)')

    blockchain_confirmed_count = fields.Integer(
        string='On-chain Events',
        compute='_compute_blockchain_summary',
        compute_sudo=True,
        store=False,
    )
    latest_tx_hash = fields.Char(
        string='Latest Tx Hash',
        compute='_compute_blockchain_summary',
        compute_sudo=True,
        store=False,
    )

    @api.depends('marketplace_vendor_id')
    def _compute_blockchain_summary(self):
        BlockchainEvent = self.env['blockchain.event'].sudo()
        for rec in self:
            events = BlockchainEvent.search(
                [('state', '=', 'confirmed')],
                order='create_date desc',
                limit=100,
            )
            rec.blockchain_confirmed_count = len(events)
            rec.latest_tx_hash = events[0].cardano_tx_hash if events else False


class ProductProduct(models.Model):
    _inherit = 'product.product'

    @property
    def marketplace_vendor_id(self):
        return self.product_tmpl_id.marketplace_vendor_id
