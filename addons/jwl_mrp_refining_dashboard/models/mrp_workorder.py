from odoo import fields, models

class MrpWorkorder(models.Model):
    _inherit = "mrp.workorder"

    x_input_qty = fields.Float(string="Input Qty")
    x_output_qty = fields.Float(string="Output Qty")
    x_purity_pct = fields.Float(string="Purity (%)")
    x_defect_cause = fields.Selection([
        ("impurities", "Impurities"),
        ("temp", "Temperature Variations"),
        ("human", "Human Error"),
        ("equip", "Equipment Failure"),
    ], string="Defect Cause")

    def action_anchor_to_winter(self):
        """Button handler. Implement actual Winter call later (or call your anchor model)."""
        # For now: placeholder so the button does not crash.
        # You can later create jwl.winter.anchor records and call the backend here.
        return True
