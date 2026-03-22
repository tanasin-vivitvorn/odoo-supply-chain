# models/mrp_production.py
from odoo import api, fields, models

class MrpProduction(models.Model):
    _inherit = "mrp.production"

    x_material_type_id = fields.Many2one("product.category", string="Material Type")
    x_supplier_id = fields.Many2one("res.partner", string="Supplier")
    x_manufacturer_id = fields.Many2one("res.partner", string="Manufacturer")
    x_material_type_id = fields.Many2one("product.category", string="Material Type")

# models/mrp_workorder.py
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
