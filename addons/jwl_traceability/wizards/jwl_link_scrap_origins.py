# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class JwlLinkScrapOriginsWizard(models.TransientModel):
    _name = 'jwl.link.scrap.origins.wizard'
    _description = 'Wizard: Link Scrap Origins'

    scrap_lot_id = fields.Many2one(
        'stock.lot',
        string='Scrap Lot',
        required=True,
    )
    scrap_lot_weight = fields.Float(
        string='Scrap Lot Weight (grams)',
        related='scrap_lot_id.lot_weight_grams',
        readonly=True,
    )
    origin_line_ids = fields.One2many(
        'jwl.trace.scrap_origin',
        'scrap_lot_id',
        string='Origin Lines',
    )
    total_allocated_weight = fields.Float(
        string='Total Allocated Weight',
        compute='_compute_total_allocated',
    )
    weight_difference = fields.Float(
        string='Weight Difference',
        compute='_compute_weight_difference',
    )
    
    @api.depends('origin_line_ids.contributed_weight_grams')
    def _compute_total_allocated(self):
        for wizard in self:
            wizard.total_allocated_weight = sum(
                wizard.origin_line_ids.mapped('contributed_weight_grams')
            )
    
    @api.depends('scrap_lot_weight', 'total_allocated_weight')
    def _compute_weight_difference(self):
        for wizard in self:
            wizard.weight_difference = wizard.scrap_lot_weight - wizard.total_allocated_weight
    
    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        if 'scrap_lot_id' in self._context:
            scrap_lot = self.env['stock.lot'].browse(self._context['scrap_lot_id'])
            res['scrap_lot_id'] = scrap_lot.id
            res['origin_line_ids'] = [(6, 0, scrap_lot.origin_line_ids.ids)]
        return res
    
    def action_add_origin_line(self):
        """Add a new origin line"""
        self.ensure_one()
        return {
            'name': _('Add Origin Line'),
            'type': 'ir.actions.act_window',
            'res_model': 'jwl.trace.scrap_origin',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_scrap_lot_id': self.scrap_lot_id.id,
            },
        }
    
    def action_validate_and_save(self):
        """Validate weights and save"""
        self.ensure_one()
        
        if not self.origin_line_ids:
            raise ValidationError(_('At least one origin line is required.'))
        
        tolerance = float(self.env['ir.config_parameter'].sudo().get_param(
            'jwl_traceability.origin_weight_tolerance_grams', 0.5
        ))
        
        if abs(self.weight_difference) > tolerance:
            raise ValidationError(
                _('Weight difference (%.3f g) exceeds tolerance (±%.3f g). Please adjust origin weights.') %
                (self.weight_difference, tolerance)
            )
        
        # Update scrap lot weight if not set
        if not self.scrap_lot_id.lot_weight_grams:
            self.scrap_lot_id.lot_weight_grams = self.total_allocated_weight
        
        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Success'),
                'message': _('Scrap origins have been saved.'),
                'type': 'success',
                'sticky': False,
            }
        }

