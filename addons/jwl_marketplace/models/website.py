# -*- coding: utf-8 -*-

from odoo import api, fields, models
from odoo.fields import Domain


class Website(models.Model):
    _inherit = 'website'

    def sale_product_domain(self):
        """Override to filter by marketplace vendor requirements"""
        domain = super().sale_product_domain()
        
        # Add marketplace filtering
        ICP = self.env['ir.config_parameter'].sudo()
        allow_platform = ICP.get_param('jwl_marketplace.allow_platform_products', default='False') == 'True'
        
        # Get approved and published vendors
        approved_vendors = self.env['jwl.marketplace.vendor'].search([
            ('state', '=', 'approved'),
            ('website_published', '=', True),
            ('active', '=', True),
        ])
        approved_vendor_ids = approved_vendors.ids if approved_vendors else []
        
        # Build marketplace domain using Domain objects
        if allow_platform:
            # Allow products with no vendor OR approved published vendors
            if approved_vendor_ids:
                marketplace_domain = Domain.OR([
                    Domain('vendor_id', 'in', approved_vendor_ids),
                    Domain('vendor_id', '=', False),
                ])
            else:
                # No approved vendors, only allow products without vendor
                marketplace_domain = Domain('vendor_id', '=', False)
        else:
            # Only allow approved published vendors
            if approved_vendor_ids:
                marketplace_domain = Domain('vendor_id', 'in', approved_vendor_ids)
            else:
                # No approved vendors, return domain that matches nothing
                marketplace_domain = Domain('id', '=', False)
        
        return domain & marketplace_domain

