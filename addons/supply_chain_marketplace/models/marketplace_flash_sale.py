# -*- coding: utf-8 -*-
from odoo import models, fields, api
from odoo.exceptions import ValidationError
from datetime import datetime


class MarketplaceFlashSale(models.Model):
    _name        = 'marketplace.flash.sale'
    _description = 'Flash Sale / Promotion'
    _order       = 'date_start desc'

    name        = fields.Char(string='Promotion Name', required=True)
    vendor_id   = fields.Many2one('marketplace.vendor', string='Vendor',
                                   required=True, ondelete='cascade', index=True)
    product_ids = fields.Many2many('product.template', string='Products on Sale')
    discount    = fields.Float(string='Discount %', required=True)
    date_start  = fields.Datetime(string='Start', required=True)
    date_end    = fields.Datetime(string='End',   required=True)
    active      = fields.Boolean(default=True)
    banner_text = fields.Char(string='Banner Text', default='Flash Sale!')

    state = fields.Selection([
        ('upcoming', 'Upcoming'),
        ('active',   'Active'),
        ('ended',    'Ended'),
    ], compute='_compute_state', store=False)

    @api.depends('date_start', 'date_end')
    def _compute_state(self):
        now = datetime.now()
        for rec in self:
            if rec.date_end and now > rec.date_end:
                rec.state = 'ended'
            elif rec.date_start and now < rec.date_start:
                rec.state = 'upcoming'
            else:
                rec.state = 'active'

    @api.constrains('discount')
    def _check_discount(self):
        for rec in self:
            if not (0 < rec.discount <= 100):
                raise ValidationError('Discount must be between 1 and 100%.')

    @api.constrains('date_start', 'date_end')
    def _check_dates(self):
        for rec in self:
            if rec.date_start and rec.date_end and rec.date_start >= rec.date_end:
                raise ValidationError('End date must be after start date.')

    def is_active_now(self):
        self.ensure_one()
        now = datetime.now()
        return (self.active and
                self.date_start <= now <= self.date_end)
