# -*- coding: utf-8 -*-
import json
from odoo import models, fields, api


class PurchaseOrder(models.Model):
    _inherit = 'purchase.order'

    blockchain_event_ids = fields.One2many(
        'blockchain.event', 'purchase_id', string='Blockchain Events')
    blockchain_event_count = fields.Integer(
        compute='_compute_blockchain_event_count')
    latest_tx_hash = fields.Char(compute='_compute_latest_tx_hash')

    @api.depends('blockchain_event_ids')
    def _compute_blockchain_event_count(self):
        for rec in self:
            rec.blockchain_event_count = len(rec.blockchain_event_ids)

    @api.depends('blockchain_event_ids.cardano_tx_hash')
    def _compute_latest_tx_hash(self):
        for rec in self:
            confirmed = rec.blockchain_event_ids.filtered(
                lambda e: e.state == 'confirmed').sorted('confirmed_at', reverse=True)
            rec.latest_tx_hash = confirmed[0].cardano_tx_hash if confirmed else False

    # ── Trigger: PO Confirmed ─────────────────────────────────────────────
    def button_confirm(self):
        result = super().button_confirm()
        for po in self:
            if po.state == 'purchase':
                po._create_blockchain_event()
        return result

    def _create_blockchain_event(self):
        lines = []
        for line in self.order_line:
            lines.append({
                'product':      line.product_id.display_name,
                'product_ref':  line.product_id.default_code or '',
                'qty':          line.product_qty,
                'uom':          line.product_uom.name,
                'price_unit':   line.price_unit,
                'subtotal':     line.price_subtotal,
            })

        payload = {
            'eventType':   'ObjectEvent',
            'eventTime':   fields.Datetime.now().isoformat(),
            'source':      'Odoo19-SupplyChain',
            'trigger':     'po_confirmed',
            'purchase_order': {
                'name':           self.name,
                'vendor':         self.partner_id.name,
                'vendor_ref':     self.partner_ref or '',
                'date_order':     self.date_order.isoformat() if self.date_order else '',
                'date_planned':   self.date_planned.isoformat() if self.date_planned else '',
                'currency':       self.currency_id.name,
                'amount_untaxed': self.amount_untaxed,
                'amount_tax':     self.amount_tax,
                'amount_total':   self.amount_total,
                'lines':          lines,
            }
        }

        self.env['blockchain.event'].create_and_send({
            'event_type':   'minting',
            'trigger':      'po_confirmed',
            'res_model':    'purchase.order',
            'res_id':       self.id,
            'res_name':     self.name,
            'purchase_id':  self.id,
            'payload_json': json.dumps(payload, indent=2, default=str),
        })

    def action_view_blockchain_events(self):
        return {
            'type': 'ir.actions.act_window',
            'name': f'Blockchain Events — {self.name}',
            'res_model': 'blockchain.event',
            'view_mode': 'list,form',
            'domain': [('purchase_id', '=', self.id)],
        }
