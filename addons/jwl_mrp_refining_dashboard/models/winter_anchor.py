from odoo import fields, models

class JwlWinterAnchor(models.Model):
    _name = "jwl.winter.anchor"
    _description = "Winter Cardano Anchor"
    _order = "create_date desc"

    production_id = fields.Many2one("mrp.production", string="Manufacturing Order", ondelete="cascade")
    workorder_id = fields.Many2one("mrp.workorder", string="Work Order", ondelete="cascade")

    event_type = fields.Selection([
        ("object", "Object"),
        ("aggregation", "Aggregation"),
        ("transformation", "Transformation"),
        ("association", "Association"),
        ("transaction", "Transaction"),
    ], string="Event Type", default="transformation", required=True)

    status = fields.Selection([
        ("draft", "Draft"),
        ("queued", "Queued"),
        ("submitted", "Submitted"),
        ("confirmed", "Confirmed"),
        ("failed", "Failed"),
    ], string="Status", default="draft", required=True)

    tx_hash = fields.Char(string="Tx Hash")
    event_token_id = fields.Char(string="Event Token ID")

    payload_json = fields.Text(string="Payload JSON")
    error_message = fields.Text(string="Error")
