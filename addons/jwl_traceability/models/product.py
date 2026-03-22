# -*- coding: utf-8 -*-
"""
Product model extensions for traceability
"""

from odoo import models, fields, api


class ProductTemplate(models.Model):
    """Extend product.template with traceability"""
    _inherit = 'product.template'

    trace_asset_ids = fields.One2many(
        'jwl.trace.asset',
        'product_tmpl_id',
        string='Trace Assets',
    )
    trace_asset_count = fields.Integer(
        string='Trace Assets Count',
        compute='_compute_trace_asset_count',
    )

    @api.depends('trace_asset_ids')
    def _compute_trace_asset_count(self):
        for record in self:
            record.trace_asset_count = len(record.trace_asset_ids)

    def action_view_trace_assets(self):
        """Smart button action to view trace assets"""
        self.ensure_one()
        return {
            'name': 'Trace Assets',
            'type': 'ir.actions.act_window',
            'res_model': 'jwl.trace.asset',
            'view_mode': 'list,form,kanban',
            'domain': [('product_tmpl_id', '=', self.id)],
            'context': {'default_product_tmpl_id': self.id},
        }

    def get_public_trace_assets(self):
        """Get trace assets that can be shown on website (public)"""
        self.ensure_one()
        return self.trace_asset_ids.filtered(
            lambda a: a.token_ref and a.chain_status == 'anchored'
        )


class ProductProduct(models.Model):
    """Extend product.product with traceability"""
    _inherit = 'product.product'

    trace_asset_ids = fields.One2many(
        'jwl.trace.asset',
        'product_id',
        string='Trace Assets',
    )
    trace_asset_count = fields.Integer(
        string='Trace Assets Count',
        compute='_compute_trace_asset_count',
    )

    @api.depends('trace_asset_ids')
    def _compute_trace_asset_count(self):
        for record in self:
            record.trace_asset_count = len(record.trace_asset_ids)

    def action_view_trace_assets(self):
        """Smart button action to view trace assets"""
        self.ensure_one()
        return {
            'name': 'Trace Assets',
            'type': 'ir.actions.act_window',
            'res_model': 'jwl.trace.asset',
            'view_mode': 'list,form,kanban',
            'domain': [('product_id', '=', self.id)],
            'context': {'default_product_id': self.id},
        }

    def get_public_trace_assets(self):
        """Get trace assets that can be shown on website (public)"""
        self.ensure_one()
        return self.trace_asset_ids.filtered(
            lambda a: a.token_ref and a.chain_status == 'anchored'
        )
