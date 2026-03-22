# -*- coding: utf-8 -*-
from odoo import models, fields, api
from odoo.exceptions import ValidationError


class MarketplaceReview(models.Model):
    _name        = 'marketplace.review'
    _description = 'Vendor Review'
    _order       = 'create_date desc'

    vendor_id   = fields.Many2one('marketplace.vendor', required=True, ondelete='cascade', index=True)
    partner_id  = fields.Many2one('res.partner', string='Reviewer', required=True)
    rating      = fields.Integer(string='Rating', required=True)  # 1-5
    title       = fields.Char(string='Review Title')
    body        = fields.Text(string='Review')
    verified    = fields.Boolean(string='Verified Purchase', default=False)
    active      = fields.Boolean(default=True)

    @api.constrains('rating')
    def _check_rating(self):
        for rec in self:
            if not (1 <= rec.rating <= 5):
                raise ValidationError('Rating must be between 1 and 5.')

    _sql_constraints = [
        ('one_review_per_partner', 'UNIQUE(vendor_id, partner_id)',
         'You have already reviewed this vendor.'),
    ]


class MarketplaceVendorRating(models.Model):
    _inherit = 'marketplace.vendor'

    review_ids    = fields.One2many('marketplace.review', 'vendor_id', string='Reviews')
    review_count  = fields.Integer(compute='_compute_rating', compute_sudo=True, store=False)
    rating_avg    = fields.Float(compute='_compute_rating',   compute_sudo=True, store=False, digits=(3, 1))
    rating_stars  = fields.Char(compute='_compute_rating',    compute_sudo=True, store=False)

    @api.depends('review_ids.rating', 'review_ids.active')
    def _compute_rating(self):
        for rec in self:
            reviews = rec.review_ids.filtered('active')
            rec.review_count = len(reviews)
            rec.rating_avg   = sum(r.rating for r in reviews) / len(reviews) if reviews else 0.0
            avg = rec.rating_avg
            full  = int(avg)
            half  = 1 if (avg - full) >= 0.5 else 0
            empty = 5 - full - half
            rec.rating_stars = '★' * full + '½' * half + '☆' * empty
