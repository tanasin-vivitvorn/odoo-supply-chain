# -*- coding: utf-8 -*-

import logging
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)


class JwlTraceAsset(models.Model):
    _name = 'jwl.trace.asset'
    _description = 'Jewelry Piece Asset (Finished Piece Serial)'
    _rec_name = 'piece_serial'
    _order = 'create_date desc'

    piece_serial = fields.Char(
        string='Piece Serial',
        required=True,
        index=True,
        copy=False,
        help='Unique serial number for the finished jewelry piece',
    )
    product_id = fields.Many2one(
        'product.product',
        string='Product',
        required=True,
        ondelete='restrict',
    )
    product_tmpl_id = fields.Many2one(
        'product.template',
        related='product_id.product_tmpl_id',
        store=True,
        readonly=True,
    )
    lot_id = fields.Many2one(
        'stock.lot',
        string='Stock Lot',
        required=True,
        ondelete='restrict',
        index=True,
        help='Stock lot record for this piece',
    )
    production_id = fields.Many2one(
        'mrp.production',
        string='Manufacturing Order',
        ondelete='set null',
        index=True,
    )
    token_name = fields.Char(
        string='Blockchain Token Name',
        help='Token name used for Winter blockchain minting (max 32 bytes)',
    )
    token_ref = fields.Char(
        string='Token Reference',
        help='Winter token reference after minting',
    )
    
    # Status fields
    provenance_status = fields.Selection(
        [
            ('incomplete', 'Incomplete'),
            ('complete', 'Complete'),
        ],
        string='Provenance Status',
        default='incomplete',
        compute='_compute_provenance_status',
        store=True,
    )
    chain_status = fields.Selection(
        [
            ('pending', 'Pending'),
            ('minted', 'Minted'),
            ('anchored', 'Anchored'),
        ],
        string='Blockchain Status',
        default='pending',
        compute='_compute_chain_status',
        store=True,
    )
    compliance_status = fields.Selection(
        [
            ('draft', 'Draft'),
            ('in_progress', 'In Progress'),
            ('compliant', 'Compliant'),
            ('non_compliant', 'Non-Compliant'),
        ],
        string='Compliance Status',
        default='draft',
        compute='_compute_compliance_status',
        store=True,
    )
    
    # Provenance data
    input_scrap_lot_ids = fields.Many2many(
        'stock.lot',
        'jwl_asset_scrap_rel',
        'asset_id',
        'lot_id',
        string='Input Scrap Lots',
        help='Scrap lots used in manufacturing this piece',
    )
    input_metal_lot_ids = fields.Many2many(
        'stock.lot',
        'jwl_asset_metal_rel',
        'asset_id',
        'lot_id',
        string='Input Metal Lots',
        help='Metal lots used in manufacturing this piece',
    )
    input_stone_ids = fields.Many2many(
        'product.product',
        'jwl_asset_stone_rel',
        'asset_id',
        'product_id',
        string='Input Stones',
        help='Stones used in this piece',
    )
    recycled_percentage = fields.Float(
        string='Recycled %',
        compute='_compute_recycled_percentage',
        store=True,
        help='Percentage of material from recycled sources',
    )
    
    # Related records
    workorder_ids = fields.Many2many(
        'mrp.workorder',
        'jwl_asset_wo_rel',
        'asset_id',
        'wo_id',
        string='Work Orders',
        compute='_compute_workorder_ids',
        store=True,
    )
    stock_move_ids = fields.Many2many(
        'stock.move',
        'jwl_asset_move_rel',
        'asset_id',
        'move_id',
        string='Stock Moves',
        compute='_compute_stock_move_ids',
    )
    assay_report_ids = fields.One2many(
        'jwl.assay.report',
        'piece_asset_id',
        string='Assay Reports',
    )
    event_ids = fields.One2many(
        'jwl.trace.event',
        'asset_id',
        string='Blockchain Events',
    )
    attachment_ids = fields.Many2many(
        'ir.attachment',
        'jwl_asset_attachment_rel',
        'asset_id',
        'attachment_id',
        string='Documents',
    )
    
    # Computed fields
    @api.depends('input_scrap_lot_ids', 'input_metal_lot_ids')
    def _compute_provenance_status(self):
        for record in self:
            record.provenance_status = 'complete' if (
                record.input_scrap_lot_ids or record.input_metal_lot_ids
            ) else 'incomplete'
    
    @api.depends('event_ids.state', 'token_ref')
    def _compute_chain_status(self):
        for record in self:
            if record.token_ref:
                minted_events = record.event_ids.filtered(
                    lambda e: e.event_type == 'OBJECT' and e.state == 'committed'
                )
                record.chain_status = 'anchored' if minted_events else 'minted'
            else:
                record.chain_status = 'pending'
    
    @api.depends('provenance_status', 'chain_status', 'assay_report_ids.status')
    def _compute_compliance_status(self):
        for record in self:
            if record.provenance_status == 'complete' and record.chain_status == 'anchored':
                passed_assays = record.assay_report_ids.filtered(lambda a: a.status == 'passed')
                record.compliance_status = 'compliant' if passed_assays else 'in_progress'
            elif record.provenance_status == 'incomplete':
                record.compliance_status = 'draft'
            else:
                record.compliance_status = 'in_progress'
    
    @api.depends('input_scrap_lot_ids', 'input_metal_lot_ids')
    def _compute_recycled_percentage(self):
        for record in self:
            if not record.input_scrap_lot_ids:
                record.recycled_percentage = 0.0
            else:
                # Simplified: assume scrap = recycled
                # In real implementation, calculate based on actual weights
                total_inputs = len(record.input_scrap_lot_ids) + len(record.input_metal_lot_ids)
                if total_inputs > 0:
                    record.recycled_percentage = (len(record.input_scrap_lot_ids) / total_inputs) * 100.0
                else:
                    record.recycled_percentage = 0.0
    
    def _compute_workorder_ids(self):
        for record in self:
            if record.production_id:
                record.workorder_ids = record.production_id.workorder_ids
            else:
                record.workorder_ids = False
    
    def _compute_stock_move_ids(self):
        for record in self:
            if record.lot_id:
                # Use move_line_ids.lot_id instead of lot_ids (which is not stored)
                move_lines = self.env['stock.move.line'].search([
                    ('lot_id', 'in', record.lot_id.ids),
                ])
                moves = move_lines.mapped('move_id')
                record.stock_move_ids = moves
            else:
                record.stock_move_ids = False
    
    @api.constrains('piece_serial')
    def _check_serial_unique(self):
        for record in self:
            if self.search_count([('piece_serial', '=', record.piece_serial), ('id', '!=', record.id)]):
                raise ValidationError(_('Piece serial must be unique.'))
    
    @api.constrains('token_name')
    def _check_token_name_length(self):
        for record in self:
            if record.token_name:
                max_bytes = int(self.env['ir.config_parameter'].sudo().get_param(
                    'jwl_traceability.token_name_max_bytes', 32
                ))
                if len(record.token_name.encode('utf-8')) > max_bytes:
                    raise ValidationError(
                        _('Token name must not exceed %d bytes (current: %d bytes)') %
                        (max_bytes, len(record.token_name.encode('utf-8')))
                    )
    
    def name_get(self):
        result = []
        for record in self:
            name = record.piece_serial or f'Asset-{record.id}'
            result.append((record.id, name))
        return result
    
    def action_view_workorders(self):
        """Smart button action for work orders"""
        self.ensure_one()
        return {
            'name': 'Work Orders',
            'type': 'ir.actions.act_window',
            'res_model': 'mrp.workorder',
            'view_mode': 'list,form',
            'domain': [('id', 'in', self.workorder_ids.ids)],
        }
    
    def action_view_stock_moves(self):
        """Smart button action for stock moves"""
        self.ensure_one()
        return {
            'name': 'Stock Moves',
            'type': 'ir.actions.act_window',
            'res_model': 'stock.move',
            'view_mode': 'list,form',
            'domain': [('id', 'in', self.stock_move_ids.ids)],
        }
    
    def action_view_assay_reports(self):
        """Smart button action for assay reports"""
        self.ensure_one()
        return {
            'name': 'Assay Reports',
            'type': 'ir.actions.act_window',
            'res_model': 'jwl.assay.report',
            'view_mode': 'list,form',
            'domain': [('piece_asset_id', '=', self.id)],
        }
    
    def action_view_events(self):
        """Smart button action for blockchain events"""
        self.ensure_one()
        return {
            'name': 'Blockchain Events',
            'type': 'ir.actions.act_window',
            'res_model': 'jwl.trace.event',
            'view_mode': 'list,form',
            'domain': [('asset_id', '=', self.id)],
        }

