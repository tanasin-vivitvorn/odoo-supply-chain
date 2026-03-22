from odoo import api, fields, models

class PosOrderLine(models.Model):
    _inherit = 'pos.order.line'

    ml_redeem_points = fields.Integer(default=0)
    ml_redeemed = fields.Boolean(default=False)
