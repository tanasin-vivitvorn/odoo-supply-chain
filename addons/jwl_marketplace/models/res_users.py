# -*- coding: utf-8 -*-

from odoo import api, fields, models


class ResUsers(models.Model):
    _inherit = 'res.users'

    vendor_ids = fields.Many2many(
        'jwl.marketplace.vendor',
        'jwl_marketplace_vendor_res_users_rel',
        'user_id',
        'vendor_id',
        string='Allowed Vendors',
        compute='_compute_vendor_ids',
        store=False,
        help='Vendors this user can manage (through vendor.user_ids)'
    )

    def _compute_vendor_ids(self):
        """Compute vendors accessible by this user"""
        for user in self:
            # Find all vendors where this user is in user_ids
            vendors = self.env['jwl.marketplace.vendor'].search([
                ('user_ids', 'in', user.ids)
            ])
            user.vendor_ids = vendors

