# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class JwlTraceScrapOrigin(models.Model):
    _name = 'jwl.trace.scrap_origin'
    _description = 'Scrap Lot Origin Line'
    _order = 'create_date desc'

    scrap_lot_id = fields.Many2one(
        'stock.lot',
        string='Scrap Lot',
        required=True,
        ondelete='cascade',
        index=True,
    )
    origin_type = fields.Selection(
        [
            ('metal_lot', 'Metal Lot'),
            ('piece_serial', 'Piece Serial'),
            ('casting_lot', 'Casting Lot'),
            ('external', 'External Source'),
        ],
        string='Origin Type',
        required=True,
    )
    reference_lot_id = fields.Many2one(
        'stock.lot',
        string='Reference Lot/Serial',
        ondelete='set null',
        help='Reference to another lot or piece serial',
    )
    reference_text = fields.Char(
        string='External Reference',
        help='Text reference for external sources',
    )
    contributed_weight_grams = fields.Float(
        string='Contributed Weight (grams)',
        required=True,
        digits=(16, 3),
        help='Weight contributed from this origin',
    )
    evidence_attachment_id = fields.Many2one(
        'ir.attachment',
        string='Evidence Document',
        ondelete='set null',
    )
    notes = fields.Text(string='Notes')
    
    @api.constrains('origin_type', 'reference_lot_id', 'reference_text')
    def _check_reference(self):
        for record in self:
            if record.origin_type == 'external':
                if not record.reference_text:
                    raise ValidationError(_('External origin must have a reference text.'))
            else:
                if not record.reference_lot_id:
                    raise ValidationError(_('Origin type %s requires a reference lot.') % dict(
                        record._fields['origin_type'].selection
                    )[record.origin_type])

