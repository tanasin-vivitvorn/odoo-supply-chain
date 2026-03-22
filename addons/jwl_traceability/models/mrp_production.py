# -*- coding: utf-8 -*-
import json

from odoo import models, fields, api


class MrpProduction(models.Model):
    _inherit = 'mrp.production'

    routing_template_id = fields.Many2one(
        'jwl.routing.template',
        string='Routing Template',
        ondelete='set null',
    )
    compliance_version = fields.Char(
        string='Compliance Version',
        related='routing_template_id.compliance_version',
        store=True,
    )
    trace_asset_ids = fields.One2many(
        'jwl.trace.asset',
        'production_id',
        string='Trace Assets',
    )
    
    x_attr_line_ids = fields.One2many(
        'jwl.mo.attribute',
        'production_id',
        string='Attributes',
        help='Custom attributes for this manufacturing order',
    )
    
    exposed_attributes_json = fields.Text(
        string='Exposed Attributes (JSON)',
        compute='_compute_exposed_attributes_json',
        store=False,
        help='JSON representation of exposed attributes (read-only)',
    )
    
    def action_view_trace_assets(self):
        """Smart button action"""
        self.ensure_one()
        return {
            'name': 'Trace Assets',
            'type': 'ir.actions.act_window',
            'res_model': 'jwl.trace.asset',
            'view_mode': 'list,form',
            'domain': [('production_id', '=', self.id)],
        }

    def get_exposed_attributes_dict(self):
        """Get exposed attributes as a dictionary.
        
        Returns:
            dict: Dictionary with exposed attribute keys and values.
        """
        self.ensure_one()
        return {line.key: line.value for line in self.x_attr_line_ids if line.expose}

    @api.depends('x_attr_line_ids', 'x_attr_line_ids.expose', 'x_attr_line_ids.key', 'x_attr_line_ids.value')
    def _compute_exposed_attributes_json(self):
        """Compute JSON representation of exposed attributes."""
        for record in self:
            exposed_dict = record.get_exposed_attributes_dict()
            record.exposed_attributes_json = json.dumps(exposed_dict, ensure_ascii=False, indent=2) if exposed_dict else '{}'

    def prepare_blockchain_payload(self):
        """Prepare blockchain payload structure (stub method for future integration).
        
        Returns:
            dict: Payload structure ready for blockchain anchoring.
        """
        self.ensure_one()
        # Get lot_producing_id if available (Many2many field, take first one)
        lot_producing_id = None
        if hasattr(self, 'lot_producing_ids') and self.lot_producing_ids:
            lot_producing_id = self.lot_producing_ids[0].id
        
        return {
            'production_id': self.id,
            'name': self.name,
            'origin': self.origin or None,
            'product_id': self.product_id.id if self.product_id else None,
            'product_qty': self.product_qty,
            'uom_id': self.product_uom_id.id if self.product_uom_id else None,
            'lot_producing_id': lot_producing_id,
            'attributes': self.get_exposed_attributes_dict(),
        }

