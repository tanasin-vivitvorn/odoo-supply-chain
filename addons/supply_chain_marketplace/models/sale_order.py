# -*- coding: utf-8 -*-
import logging
from odoo import models, fields, api

_logger = logging.getLogger(__name__)


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    marketplace_vendor_id = fields.Many2one(
        'marketplace.vendor',
        string='Marketplace Vendor',
        index=True,
        help='Set when this SO was routed from a marketplace order',
    )
    marketplace_parent_id = fields.Many2one(
        'sale.order',
        string='Parent Marketplace Order',
        readonly=True,
        help='The original customer order this was split from',
    )
    marketplace_child_ids = fields.One2many(
        'sale.order',
        'marketplace_parent_id',
        string='Vendor Sub-Orders',
    )
    is_marketplace_order = fields.Boolean(
        string='Marketplace Order',
        default=False,
    )
    commission_amount = fields.Monetary(
        string='Commission Amount',
        compute='_compute_commission',
        store=True,
        currency_field='currency_id',
    )

    @api.depends('amount_total', 'marketplace_vendor_id.commission_rate')
    def _compute_commission(self):
        for rec in self:
            rate = rec.marketplace_vendor_id.commission_rate if rec.marketplace_vendor_id else 0.0
            rec.commission_amount = rec.amount_total * rate / 100.0

    def action_route_to_vendors(self):
        """
        Split a marketplace order into per-vendor sub-orders.
        Called automatically on confirmation if is_marketplace_order=True.
        Groups order lines by marketplace_vendor_id and creates one SO per vendor.
        """
        self.ensure_one()
        if not self.is_marketplace_order:
            return

        # Group lines by vendor
        vendor_lines = {}
        unassigned = []
        for line in self.order_line:
            vendor = line.product_id.product_tmpl_id.marketplace_vendor_id
            if vendor:
                vendor_lines.setdefault(vendor.id, {'vendor': vendor, 'lines': []})
                vendor_lines[vendor.id]['lines'].append(line)
            else:
                unassigned.append(line)

        if not vendor_lines:
            _logger.warning('Marketplace order %s has no vendor-assigned products', self.name)
            return

        created_orders = []
        for vendor_id, data in vendor_lines.items():
            vendor   = data['vendor']
            lines    = data['lines']

            # Build order line vals
            line_vals = []
            for line in lines:
                line_vals.append((0, 0, {
                    'product_id':       line.product_id.id,
                    'product_uom_qty':  line.product_uom_qty,
                    'price_unit':       line.price_unit,
                    'name':             line.name,
                    'product_uom':      line.product_uom.id,
                    'tax_id':           [(6, 0, line.tax_id.ids)],
                }))

            sub_order = self.env['sale.order'].create({
                'partner_id':            self.partner_id.id,
                'partner_invoice_id':    self.partner_invoice_id.id,
                'partner_shipping_id':   self.partner_shipping_id.id,
                'date_order':            self.date_order,
                'marketplace_vendor_id': vendor.id,
                'marketplace_parent_id': self.id,
                'is_marketplace_order':  False,
                'order_line':            line_vals,
                'note':                  f'Sub-order from {self.name} — Vendor: {vendor.name}',
            })
            created_orders.append(sub_order)
            _logger.info(
                'Marketplace: created sub-order %s for vendor %s from %s',
                sub_order.name, vendor.name, self.name
            )

        return created_orders

    def action_confirm(self):
        res = super().action_confirm()
        for order in self:
            if order.is_marketplace_order:
                order.action_route_to_vendors()
        return res

    def action_view_sub_orders(self):
        return {
            'type':      'ir.actions.act_window',
            'name':      'Vendor Sub-Orders',
            'res_model': 'sale.order',
            'view_mode': 'list,form',
            'domain':    [('marketplace_parent_id', '=', self.id)],
        }


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    marketplace_vendor_id = fields.Many2one(
        'marketplace.vendor',
        string='Vendor',
        compute='_compute_marketplace_vendor',
        store=True,
    )

    @api.depends('product_id')
    def _compute_marketplace_vendor(self):
        for line in self:
            line.marketplace_vendor_id = (
                line.product_id.product_tmpl_id.marketplace_vendor_id
                if line.product_id else False
            )
