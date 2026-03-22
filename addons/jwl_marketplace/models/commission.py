# -*- coding: utf-8 -*-

from odoo import api, fields, models, _


class MarketplaceCommissionLine(models.Model):
    _name = 'jwl.marketplace.commission.line'
    _description = 'Marketplace Commission Line'
    _order = 'create_date desc, id desc'

    order_id = fields.Many2one(
        'sale.order',
        string='Sale Order',
        required=True,
        ondelete='cascade',
        index=True
    )
    vendor_id = fields.Many2one(
        'jwl.marketplace.vendor',
        string='Vendor',
        required=True,
        index=True
    )
    amount_subtotal = fields.Monetary(
        string='Subtotal',
        required=True,
        currency_field='currency_id'
    )
    commission_rate = fields.Float(
        string='Commission Rate (%)',
        required=True
    )
    commission_amount = fields.Monetary(
        string='Commission Amount',
        required=True,
        currency_field='currency_id'
    )
    currency_id = fields.Many2one(
        'res.currency',
        string='Currency',
        required=True
    )
    state = fields.Selection([
        ('pending', 'Pending'),
        ('invoiced', 'Invoiced'),
        ('paid', 'Paid')
    ], string='Status', default='pending', index=True, required=True)
    
    # Related fields for easy access
    order_name = fields.Char(
        string='Order Reference',
        related='order_id.name',
        store=True,
        readonly=True
    )
    partner_id = fields.Many2one(
        'res.partner',
        string='Customer',
        related='order_id.partner_id',
        store=True,
        readonly=True
    )
    order_date = fields.Datetime(
        string='Order Date',
        related='order_id.date_order',
        store=True,
        readonly=True
    )

    def action_mark_invoiced(self):
        """Transition: pending -> invoiced"""
        self.write({'state': 'invoiced'})

    def action_mark_paid(self):
        """Transition: invoiced -> paid"""
        self.write({'state': 'paid'})

