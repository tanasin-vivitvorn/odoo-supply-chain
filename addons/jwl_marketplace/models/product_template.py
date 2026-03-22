# -*- coding: utf-8 -*-

from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class ProductTemplate(models.Model):
    _inherit = 'product.template'

    vendor_id = fields.Many2one(
        'jwl.marketplace.vendor',
        string='Vendor',
        index=True,
        help='Marketplace vendor for this product'
    )
    vendor_state = fields.Selection(
        related='vendor_id.state',
        string='Vendor Status',
        store=True,
        readonly=True
    )
    is_marketplace_product = fields.Boolean(
        string='Is Marketplace Product',
        compute='_compute_is_marketplace_product',
        store=True,
        help='True if this product is associated with a marketplace vendor'
    )

    @api.depends('vendor_id')
    def _compute_is_marketplace_product(self):
        for product in self:
            product.is_marketplace_product = bool(product.vendor_id)

    @api.constrains('vendor_id', 'sale_ok', 'website_published')
    def _check_marketplace_product_requirements(self):
        """Ensure marketplace products can only be sold if vendor is approved"""
        ICP = self.env['ir.config_parameter'].sudo()
        allow_platform = ICP.get_param('jwl_marketplace.allow_platform_products', default='False') == 'True'

        for product in self:
            # If product has a vendor, it must be approved to be sold on website
            if product.vendor_id:
                if product.website_published and product.sale_ok:
                    if product.vendor_id.state != 'approved':
                        raise ValidationError(
                            _('Product "%s" cannot be published because vendor "%s" is not approved.') %
                            (product.name, product.vendor_id.name)
                        )
                    if not product.vendor_id.website_published:
                        raise ValidationError(
                            _('Product "%s" cannot be published because vendor "%s" is not published on website.') %
                            (product.name, product.vendor_id.name)
                        )
            # If platform products are not allowed, products without vendor cannot be sold
            elif not allow_platform and product.sale_ok and product.website_published:
                raise ValidationError(
                    _('Product "%s" must have a vendor assigned to be sold on the marketplace.') %
                    product.name
                )

    # Note: We don't need to override _search_get_detail here because
    # the filtering is already handled by website.sale_product_domain()
    # which we override in models/website.py

