# -*- coding: utf-8 -*-

from odoo import http
from odoo.http import request


class TraceabilityController(http.Controller):

    @http.route('/traceability/<int:asset_id>', type='http', auth='public', website=True)
    def traceability_detail(self, asset_id, **kwargs):
        """Public traceability detail page for a specific asset"""
        asset = request.env['jwl.trace.asset'].sudo().browse(asset_id)
        
        if not asset.exists() or not asset.blockchainTokenId:
            return request.not_found()
        
        values = {
            'asset': asset,
            'product': asset.product_tmpl_id,
        }
        
        return request.render('jwl_traceability.traceability_public_page', values)

