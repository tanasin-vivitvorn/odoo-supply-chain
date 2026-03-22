# -*- coding: utf-8 -*-

from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    allow_platform_products = fields.Boolean(
        string='Allow Platform Products',
        config_parameter='jwl_marketplace.allow_platform_products',
        default=False,
        help='If enabled, products without a vendor can be sold on the marketplace. '
             'If disabled, only vendor products can be sold.'
    )
    commission_rate = fields.Float(
        string='Default Commission Rate (%)',
        config_parameter='jwl_marketplace.default_commission_rate',
        default=10.0,
        help='Default commission rate for new vendors',
    )

