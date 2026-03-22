# -*- coding: utf-8 -*-

from odoo import http, _
from odoo.http import request
from odoo.exceptions import UserError
from odoo.addons.website_sale.controllers.main import WebsiteSale
from odoo.fields import Domain


class WebsiteSaleMarketplace(WebsiteSale):

    def _get_shop_domain(self, search, category, attribute_value_dict, search_in_description=True):
        """Override to add marketplace vendor filtering"""
        # The domain is already filtered by website.sale_product_domain() which we override
        # So we just need to call super() and it will include our marketplace filter
        domain = super()._get_shop_domain(search, category, attribute_value_dict, search_in_description)
        
        # Add vendor filter if vendor_id is in session (set by vendor_page route)
        vendor_id = request.session.get('vendor_id')
        if vendor_id:
            domain = domain & Domain('vendor_id', '=', vendor_id)
        
        return domain

    @http.route(['/vendors', '/vendors/page/<int:page>'], type='http', auth='public', website=True, sitemap=True)
    def vendors_list(self, page=0, **kw):
        """Display list of approved vendors"""
        Vendor = request.env['jwl.marketplace.vendor']
        
        # Get approved and published vendors
        vendors = Vendor.search([
            ('state', '=', 'approved'),
            ('website_published', '=', True),
            ('active', '=', True)
        ])
        
        values = {
            'vendors': vendors,
        }
        
        return request.render('jwl_marketplace.vendors_list', values)

    @http.route(['/vendor/<int:vendor_id>', '/vendor/<int:vendor_id>/page/<int:page>'], type='http', auth='public', website=True, sitemap=True)
    def vendor_page(self, vendor_id, page=0, search='', min_price=0.0, max_price=0.0, tags='', **post):
        """Display vendor page with products using shop template"""
        vendor = request.env['jwl.marketplace.vendor'].browse(vendor_id)
        
        if not vendor.exists() or vendor.state != 'approved' or not vendor.website_published:
            return request.not_found()
        
        # Store vendor_id in session for domain filtering
        request.session['vendor_id'] = vendor_id
        
        # Call shop method with vendor filter (will use _get_shop_domain override)
        response = self.shop(page=page, search=search, min_price=min_price, max_price=max_price, tags=tags, **post)
        
        # Add vendor to qcontext if response has qcontext
        if hasattr(response, 'qcontext'):
            response.qcontext['vendor'] = vendor
            # Use vendor products template if vendor exists
            if vendor:
                response.template = 'jwl_marketplace.vendor_products_page'
        
        # Clean up session after use
        request.session.pop('vendor_id', None)
        
        return response

