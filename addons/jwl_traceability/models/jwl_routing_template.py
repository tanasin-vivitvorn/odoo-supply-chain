# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class JwlRoutingTemplate(models.Model):
    _name = 'jwl.routing.template'
    _description = 'Jewelry Routing Template with Compliance Backbone'
    _rec_name = 'name'

    name = fields.Char(string='Template Name', required=True)
    active = fields.Boolean(default=True)
    compliance_version = fields.Char(
        string='Compliance Version',
        help='Version identifier for compliance backbone',
    )
    
    operation_ids = fields.One2many(
        'jwl.routing.operation',
        'template_id',
        string='Operations',
        copy=True,
    )
    
    production_ids = fields.One2many(
        'mrp.production',
        'routing_template_id',
        string='Manufacturing Orders',
    )
    
    @api.constrains('operation_ids')
    def _check_backbone_operations(self):
        """Ensure required backbone operations exist and are locked"""
        for record in self:
            backbone_ops = record.operation_ids.filtered(lambda o: o.locked)
            backbone_names = backbone_ops.mapped('name')
            required = ['Material Declaration', 'Melting / Alloying', 'Serialization', 
                       'Assay / Hallmark', 'Custody Transfer', 'Sale']
            missing = [r for r in required if r not in backbone_names]
            if missing:
                raise ValidationError(
                    _('Missing required backbone operations: %s') % ', '.join(missing)
                )


class JwlRoutingOperation(models.Model):
    _name = 'jwl.routing.operation'
    _description = 'Routing Operation (Backbone or Flexible)'
    _order = 'sequence, id'

    template_id = fields.Many2one(
        'jwl.routing.template',
        string='Template',
        required=True,
        ondelete='cascade',
    )
    name = fields.Char(string='Operation Name', required=True)
    sequence = fields.Integer(string='Sequence', default=10)
    locked = fields.Boolean(
        string='Locked (Backbone)',
        default=False,
        help='If checked, this is a compliance backbone step that cannot be removed or reordered',
    )
    workcenter_id = fields.Many2one(
        'mrp.workcenter',
        string='Work Center',
    )
    time_cycle = fields.Float(string='Duration (minutes)')
    flexible_zone = fields.Selection(
        [
            ('before_serialization', 'Before Serialization'),
            ('after_serialization', 'After Serialization'),
            ('after_assay', 'After Assay'),
        ],
        string='Flexible Zone',
        help='Zone where flexible operations can be placed',
    )
    notes = fields.Text(string='Notes')
    
    @api.constrains('locked', 'flexible_zone')
    def _check_flexible_zone(self):
        for record in self:
            if record.locked and record.flexible_zone:
                raise ValidationError(
                    _('Locked backbone operations cannot have a flexible zone.')
                )
    
    @api.constrains('template_id', 'locked', 'sequence')
    def _check_backbone_order(self):
        """Ensure backbone operations maintain correct order"""
        for record in self:
            if record.locked:
                template = record.template_id
                backbone_ops = template.operation_ids.filtered(lambda o: o.locked).sorted('sequence')
                expected_order = ['Material Declaration', 'Melting / Alloying', 'Serialization',
                                 'Assay / Hallmark', 'Custody Transfer', 'Sale']
                # Check that order matches expected
                for i, op in enumerate(backbone_ops):
                    if op.name in expected_order:
                        expected_idx = expected_order.index(op.name)
                        actual_idx = i
                        if actual_idx != expected_idx:
                            raise ValidationError(
                                _('Backbone operation %s must be in position %d, not %d') %
                                (op.name, expected_idx, actual_idx)
                            )

