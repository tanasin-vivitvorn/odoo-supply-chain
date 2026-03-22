# -*- coding: utf-8 -*-
"""
Manufacturing Order Custom Attributes Model
Allows attaching key-value attributes to manufacturing orders
"""

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class JwlMoAttribute(models.Model):
    _name = 'jwl.mo.attribute'
    _description = 'Manufacturing Order Custom Attribute'
    _order = 'sequence, key'
    _rec_name = 'display_name'

    production_id = fields.Many2one(
        'mrp.production',
        string='Manufacturing Order',
        required=True,
        ondelete='cascade',
        index=True,
    )
    key = fields.Char(
        string='Key',
        required=True,
        help='Attribute key (e.g., "purity", "temperature", "batch_id")',
    )
    value = fields.Text(
        string='Value',
        help='Attribute value (e.g., "99.99", "1050C", "MELT-2026-0001")',
    )
    expose = fields.Boolean(
        string='Expose',
        default=False,
        help='Allow this attribute to be shared externally (e.g., blockchain anchoring). Default is false.',
    )
    sequence = fields.Integer(
        string='Sequence',
        default=10,
        help='Ordering sequence',
    )
    display_name = fields.Char(
        string='Display Name',
        compute='_compute_display_name',
        store=True,
    )

    @api.depends('key', 'value')
    def _compute_display_name(self):
        """Compute display name as key=value for readability."""
        for record in self:
            if record.key and record.value:
                record.display_name = f"{record.key}={record.value}"
            elif record.key:
                record.display_name = record.key
            else:
                record.display_name = _('Untitled Attribute')

    @api.model
    def create(self, vals):
        """Strip key whitespace before creating."""
        if 'key' in vals and vals['key']:
            vals['key'] = vals['key'].strip()
        return super().create(vals)
    
    def write(self, vals):
        """Strip key whitespace before updating."""
        if 'key' in vals and vals['key']:
            vals['key'] = vals['key'].strip()
        return super().write(vals)

    @api.constrains('key', 'production_id')
    def _check_key_validity(self):
        """Validate that key is not empty and is unique per manufacturing order."""
        for record in self:
            # Strip key for validation
            key = record.key.strip() if record.key else ''
            if not key:
                raise ValidationError(_('Attribute key cannot be empty or whitespace-only.'))
            
            # Check for duplicate key per manufacturing order (case-insensitive comparison)
            duplicate = self.search([
                ('production_id', '=', record.production_id.id),
                ('key', '=ilike', key),  # Case-insensitive comparison
                ('id', '!=', record.id),
            ])
            if duplicate:
                raise ValidationError(
                    _('Duplicate attribute key "%s" for manufacturing order %s. Keys must be unique per MO.') %
                    (key, record.production_id.name)
                )

    _sql_constraints = [
        ('unique_key_per_production', 'UNIQUE(production_id, key)',
         'Attribute key must be unique per manufacturing order.'),
    ]

