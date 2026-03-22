# -*- coding: utf-8 -*-

from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class RefiningMetricLine(models.Model):
    """Store metrics for each refining process step per batch."""
    _name = 'jwl.refining.metric.line'
    _description = 'Refining Process Metric Line'
    _order = 'date desc, batch_id, sequence'

    # Process steps configuration
    STEP_CODES = [
        ('scrap', 'Scrap'),
        ('refining', 'Refining'),
        ('granulation', 'Granulation'),
        ('melting', 'Melting'),
        ('casting', 'Casting'),
        ('shipping', 'Shipping'),
    ]

    DEFECT_CAUSES = [
        ('impurities', 'Impurities'),
        ('temp', 'Temperature Variations'),
        ('human', 'Human Error'),
        ('equip', 'Equipment Failure'),
    ]

    batch_id = fields.Many2one(
        'mrp.production',
        string='Production Batch',
        required=True,
        ondelete='cascade',
        index=True,
        help='Manufacturing order representing the batch',
    )
    sequence = fields.Integer(
        string='Sequence',
        default=10,
        help='Order of this step in the process',
    )
    step_code = fields.Selection(
        STEP_CODES,
        string='Process Step',
        required=True,
        index=True,
    )
    step_name = fields.Char(
        string='Step Name',
        compute='_compute_step_name',
        store=True,
    )
    input_qty_kg = fields.Float(
        string='Input Quantity (kg)',
        default=0.0,
        digits=(16, 3),
        help='Input quantity in kilograms',
    )
    output_qty_kg = fields.Float(
        string='Output Quantity (kg)',
        default=0.0,
        digits=(16, 3),
        help='Output quantity in kilograms',
    )
    purity_pct = fields.Float(
        string='Purity (%)',
        default=0.0,
        digits=(16, 2),
        help='Purity percentage',
    )
    efficiency_pct = fields.Float(
        string='Efficiency (%)',
        compute='_compute_efficiency',
        store=True,
        digits=(16, 2),
        help='Efficiency percentage (output/input * 100)',
    )
    defect_cause = fields.Selection(
        DEFECT_CAUSES,
        string='Defect Cause',
        help='Primary cause of defects in this step',
    )
    defect_qty_kg = fields.Float(
        string='Defect Quantity (kg)',
        default=0.0,
        digits=(16, 3),
        help='Quantity lost due to defects',
    )
    date = fields.Date(
        string='Date',
        required=True,
        index=True,
        default=fields.Date.today,
    )
    material_type_id = fields.Many2one(
        'product.category',
        string='Material Type',
        domain=[('parent_id', '=', False)],
        help='Material category (e.g., Silver, Gold)',
    )
    supplier_id = fields.Many2one(
        'res.partner',
        string='Supplier',
        domain=[('supplier_rank', '>', 0)],
        help='Material supplier',
    )

    @api.depends('step_code')
    def _compute_step_name(self):
        """Get human-readable step name from selection."""
        for record in self:
            record.step_name = dict(self.STEP_CODES).get(record.step_code, '')

    @api.depends('input_qty_kg', 'output_qty_kg')
    def _compute_efficiency(self):
        """Calculate efficiency as output/input * 100."""
        for record in self:
            if record.input_qty_kg > 0:
                record.efficiency_pct = (record.output_qty_kg / record.input_qty_kg) * 100.0
            else:
                record.efficiency_pct = 0.0

    @api.constrains('input_qty_kg', 'output_qty_kg')
    def _check_quantities(self):
        """Validate that output doesn't exceed input."""
        for record in self:
            if record.output_qty_kg > record.input_qty_kg:
                raise ValidationError(
                    _('Output quantity (%.3f kg) cannot exceed input quantity (%.3f kg) for step %s.') %
                    (record.output_qty_kg, record.input_qty_kg, record.step_name)
                )

