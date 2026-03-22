# -*- coding: utf-8 -*-

from odoo import models, fields, api, _


class StockLot(models.Model):
    _inherit = 'stock.lot'

    is_jewelry_scrap = fields.Boolean(
        string='Is Jewelry Scrap',
        default=False,
        help='Mark this lot as jewelry scrap that requires origin tracking',
    )
    origin_line_ids = fields.One2many(
        'jwl.trace.scrap_origin',
        'scrap_lot_id',
        string='Origin Lines',
    )
    origin_complete = fields.Boolean(
        string='Origin Complete',
        compute='_compute_origin_complete',
        store=True,
        help='True if origin lines match lot weight within tolerance',
    )
    total_origin_weight_grams = fields.Float(
        string='Total Origin Weight (grams)',
        compute='_compute_origin_weight',
        store=True,
    )
    lot_weight_grams = fields.Float(
        string='Lot Weight (grams)',
        digits=(16, 3),
        help='Total weight of this lot in grams',
    )
    
    @api.depends('origin_line_ids.contributed_weight_grams', 'lot_weight_grams')
    def _compute_origin_complete(self):
        tolerance = float(self.env['ir.config_parameter'].sudo().get_param(
            'jwl_traceability.origin_weight_tolerance_grams', 0.5
        ))
        for lot in self:
            if not lot.is_jewelry_scrap:
                lot.origin_complete = True
                continue
            
            total_origin = sum(lot.origin_line_ids.mapped('contributed_weight_grams'))
            lot.total_origin_weight_grams = total_origin
            
            if not lot.origin_line_ids:
                lot.origin_complete = False
            elif lot.lot_weight_grams:
                diff = abs(lot.lot_weight_grams - total_origin)
                lot.origin_complete = diff <= tolerance
            else:
                lot.origin_complete = False
    
    @api.depends('origin_line_ids.contributed_weight_grams')
    def _compute_origin_weight(self):
        for lot in self:
            lot.total_origin_weight_grams = sum(lot.origin_line_ids.mapped('contributed_weight_grams'))
    
    def action_open_link_origins_wizard(self):
        """Open wizard to link scrap origins"""
        self.ensure_one()
        return {
            'name': _('Link Scrap Origins'),
            'type': 'ir.actions.act_window',
            'res_model': 'jwl.link.scrap.origins.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_scrap_lot_id': self.id,
            },
        }

