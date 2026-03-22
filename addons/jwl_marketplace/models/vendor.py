# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class MarketplaceVendor(models.Model):
    _name = 'jwl.marketplace.vendor'
    _description = 'Marketplace Vendor'
    _order = 'name'

    name = fields.Char(string='Vendor Name', required=True, index=True)
    partner_id = fields.Many2one(
        'res.partner',
        string='Partner',
        required=True,
        ondelete='restrict',
        index=True,
        help='Partner record for this vendor'
    )
    state = fields.Selection([
        ('draft', 'Draft'),
        ('pending', 'Pending Approval'),
        ('approved', 'Approved'),
        ('suspended', 'Suspended')
    ], string='Status', default='draft', index=True, required=True)
    commission_type = fields.Selection([
        ('percent', 'Percent')
    ], string='Commission Type', default='percent', required=True)
    commission_rate = fields.Float(
        string='Commission Rate (%)',
        default=10.0,
        help='Commission rate in percentage'
    )
    currency_id = fields.Many2one(
        'res.currency',
        string='Currency',
        default=lambda self: self.env.company.currency_id,
        required=True
    )
    user_ids = fields.Many2many(
        'res.users',
        string='Vendor Users',
        help='Users who can manage this vendor and its products/orders'
    )
    website_published = fields.Boolean(
        string='Published on Website',
        default=True,
        help='If checked, vendor will be visible on the marketplace website'
    )
    active = fields.Boolean(string='Active', default=True)
    
    # Computed fields
    product_count = fields.Integer(
        string='Products Count',
        compute='_compute_product_count'
    )
    product_ids = fields.One2many(
        'product.template',
        'vendor_id',
        string='Products'
    )
    order_count = fields.Integer(
        string='Orders Count',
        compute='_compute_order_count'
    )
    order_ids = fields.One2many(
        'sale.order',
        'vendor_id',
        string='Orders'
    )
    commission_amount = fields.Monetary(
        string='Total Commission',
        compute='_compute_commission_amount',
        currency_field='currency_id'
    )

    _sql_constraints = [
        ('unique_partner_id', 'UNIQUE(partner_id)', 'Each partner can only be associated with one vendor.')
    ]

    @api.depends('partner_id')
    def _compute_product_count(self):
        for vendor in self:
            vendor.product_count = self.env['product.template'].search_count([
                ('vendor_id', '=', vendor.id)
            ])

    @api.depends('partner_id')
    def _compute_order_count(self):
        for vendor in self:
            vendor.order_count = self.env['sale.order'].search_count([
                ('vendor_id', '=', vendor.id)
            ])

    def _compute_commission_amount(self):
        for vendor in self:
            commission_lines = self.env['jwl.marketplace.commission.line'].search([
                ('vendor_id', '=', vendor.id)
            ])
            vendor.commission_amount = sum(commission_lines.mapped('commission_amount'))

    def action_submit_for_approval(self):
        """Transition: draft -> pending"""
        self.write({'state': 'pending'})

    def action_approve(self):
        """Transition: pending -> approved"""
        self.write({'state': 'approved'})

    def action_suspend(self):
        """Transition: approved -> suspended"""
        self.write({'state': 'suspended'})

    def action_reactivate(self):
        """Transition: suspended -> approved"""
        self.write({'state': 'approved'})

    @api.constrains('commission_rate')
    def _check_commission_rate(self):
        for vendor in self:
            if vendor.commission_rate < 0 or vendor.commission_rate > 100:
                raise ValidationError(_('Commission rate must be between 0 and 100.'))

    def name_get(self):
        result = []
        for vendor in self:
            name = vendor.name
            if vendor.partner_id:
                name = f"{name} ({vendor.partner_id.name})"
            result.append((vendor.id, name))
        return result

    def action_view_orders(self):
        """Action to view vendor orders"""
        self.ensure_one()
        action = {
            'name': _('Orders'),
            'type': 'ir.actions.act_window',
            'res_model': 'sale.order',
            'view_mode': 'list,form',
            'domain': [('vendor_id', '=', self.id)],
            'context': {'default_vendor_id': self.id},
        }
        return action

