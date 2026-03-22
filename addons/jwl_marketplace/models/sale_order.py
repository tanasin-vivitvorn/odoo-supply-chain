# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError, UserError


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    vendor_id = fields.Many2one(
        'jwl.marketplace.vendor',
        string='Vendor',
        index=True,
        help='Vendor for this order. Enforced single-vendor in Phase 1.',
        readonly=True,
        states={'draft': [('readonly', False)]}
    )


    def _cart_add(self, product_id: int, quantity: float = 1.0, *, uom_id: int | None = None, **kwargs) -> dict:
        """Override to enforce single-vendor cart"""
        product = self.env['product.product'].browse(product_id)
        product_template = product.product_tmpl_id
        
        # Check if product has vendor
        if not product_template.vendor_id:
            ICP = self.env['ir.config_parameter'].sudo()
            allow_platform = ICP.get_param('jwl_marketplace.allow_platform_products', default='False') == 'True'
            if not allow_platform:
                raise UserError(_(
                    'This product is not available for purchase. '
                    'Only vendor products are available on this marketplace.'
                ))
            # Platform product - no vendor restriction
            return super()._cart_add(product_id, quantity, uom_id=uom_id, **kwargs)
        
        # Check vendor state
        if product_template.vendor_id.state != 'approved':
            raise UserError(_(
                'This product is not available because vendor "%s" is not approved.'
            ) % product_template.vendor_id.name)
        
        if not product_template.vendor_id.website_published:
            raise UserError(_(
                'This product is not available because vendor "%s" is not published on website.'
            ) % product_template.vendor_id.name)

        # Enforce single-vendor cart
        self.ensure_one()
        if self.vendor_id:
            if self.vendor_id != product_template.vendor_id:
                raise UserError(_(
                    'Your cart can only contain items from one vendor. '
                    'Please checkout or empty cart before adding products from another vendor. '
                    'Current cart vendor: %s. Product vendor: %s.'
                ) % (self.vendor_id.name, product_template.vendor_id.name))
        else:
            # Set vendor from first product
            self.vendor_id = product_template.vendor_id

        return super()._cart_add(product_id, quantity, uom_id=uom_id, **kwargs)

    def _cart_update_line_quantity(self, line_id: int, quantity: float, **kwargs) -> dict:
        """Override to enforce single-vendor when updating quantities"""
        # The line already exists, so vendor should be set
        # But we'll verify consistency in constraints
        return super()._cart_update_line_quantity(line_id, quantity, **kwargs)

    def action_confirm(self):
        """Override to create commission lines when order is confirmed"""
        res = super().action_confirm()
        for order in self:
            if order.vendor_id and order.vendor_id.state == 'approved':
                order._create_commission_lines()
        return res

    def _create_commission_lines(self):
        """Create commission lines for vendor orders"""
        self.ensure_one()
        if not self.vendor_id:
            return
        
        # Calculate commission
        commission_rate = self.vendor_id.commission_rate or 10.0
        amount_subtotal = self.amount_untaxed
        
        commission_amount = amount_subtotal * (commission_rate / 100.0)
        
        # Create commission line
        self.env['jwl.marketplace.commission.line'].create({
            'order_id': self.id,
            'vendor_id': self.vendor_id.id,
            'amount_subtotal': amount_subtotal,
            'commission_rate': commission_rate,
            'commission_amount': commission_amount,
            'currency_id': self.currency_id.id,
            'state': 'pending',
        })

    @api.constrains('order_line', 'vendor_id')
    def _check_single_vendor_order(self):
        """Ensure all order lines belong to the same vendor as the order"""
        for order in self:
            if order.vendor_id:
                vendor_lines = order.order_line.filtered(lambda l: l.vendor_id != order.vendor_id)
                if vendor_lines:
                    vendor_names = vendor_lines.mapped('vendor_id.name')
                    raise ValidationError(_(
                        'All order lines must belong to the same vendor as the order. '
                        'Order vendor: %s. Line vendors: %s'
                    ) % (order.vendor_id.name, ', '.join(set(vendor_names))))


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    vendor_id = fields.Many2one(
        'jwl.marketplace.vendor',
        string='Vendor',
        related='product_id.product_tmpl_id.vendor_id',
        store=True,
        index=True,
        readonly=True
    )

