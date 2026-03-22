# -*- coding: utf-8 -*-
import json
from odoo import models, fields, api


class AccountMove(models.Model):
    _inherit = 'account.move'

    blockchain_event_ids = fields.One2many(
        'blockchain.event', 'invoice_id', string='Blockchain Events')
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

    # ── Trigger: Invoice / Bill Posted ───────────────────────────────────
    def action_post(self):
        result = super().action_post()
        for move in self:
            if move.state == 'posted':
                move._create_posted_blockchain_event()
        return result

    def _create_posted_blockchain_event(self):
        move_type = self.move_type
        if move_type in ('out_invoice', 'out_refund'):
            trigger    = 'invoice_posted' if move_type == 'out_invoice' else 'credit_note_posted'
            event_type = 'recreation'
        elif move_type in ('in_invoice', 'in_refund'):
            trigger    = 'invoice_posted'
            event_type = 'recreation'
        else:
            return

        lines = []
        for line in self.invoice_line_ids.filtered(lambda l: l.display_type == 'product'):
            lines.append({
                'product':      line.product_id.display_name if line.product_id else line.name,
                'product_ref':  line.product_id.default_code if line.product_id else '',
                'qty':          line.quantity,
                'uom':          line.product_uom_id.name if line.product_uom_id else '',
                'price_unit':   line.price_unit,
                'subtotal':     line.price_subtotal,
                'tax_amount':   line.price_total - line.price_subtotal,
            })

        # Hash sensitive financial data — do NOT store raw on public IPFS
        payload = {
            'eventType':   'ObjectEvent',
            'eventTime':   fields.Datetime.now().isoformat(),
            'source':      'Odoo19-SupplyChain',
            'trigger':     trigger,
            'invoice': {
                'name':           self.name,
                'move_type':      move_type,
                'partner':        self.partner_id.name if self.partner_id else '',
                'invoice_date':   self.invoice_date.isoformat() if self.invoice_date else '',
                'invoice_date_due': self.invoice_date_due.isoformat() if self.invoice_date_due else '',
                'currency':       self.currency_id.name,
                'amount_untaxed': float(self.amount_untaxed),
                'amount_tax':     float(self.amount_tax),
                'amount_total':   float(self.amount_total),
                'payment_state':  self.payment_state,
                'ref':            self.ref or '',
                # Linked sale/purchase orders
                'sale_orders':  list(set(self.invoice_line_ids.mapped(
                    'sale_line_ids.order_id.name'))),
                'lines':          lines,
            }
        }

        self.env['blockchain.event'].create_and_send({
            'event_type':   event_type,
            'trigger':      trigger,
            'res_model':    'account.move',
            'res_id':       self.id,
            'res_name':     self.name,
            'invoice_id':   self.id,
            'payload_json': json.dumps(payload, indent=2, default=str),
        })

    # ── Trigger: Invoice Paid (Payment Registered) ────────────────────────
    def _create_payment_blockchain_event(self, payment_vals):
        """
        Called when a payment is registered against this invoice.
        Writes a 'spending' (finalization) event on-chain.
        """
        move_type = self.move_type
        trigger = 'invoice_paid' if move_type in ('out_invoice',) else 'vendor_bill_paid'

        payload = {
            'eventType':   'ObjectEvent',
            'eventTime':   fields.Datetime.now().isoformat(),
            'source':      'Odoo19-SupplyChain',
            'trigger':     trigger,
            'payment': {
                'invoice_name':     self.name,
                'move_type':        move_type,
                'partner':          self.partner_id.name if self.partner_id else '',
                'payment_date':     payment_vals.get('date', ''),
                'amount_paid':      payment_vals.get('amount', 0),
                'currency':         self.currency_id.name,
                'payment_method':   payment_vals.get('payment_method_line_id', ''),
                'amount_residual':  float(self.amount_residual),
                'fully_paid':       self.payment_state == 'paid',
            }
        }

        self.env['blockchain.event'].create_and_send({
            'event_type':   'spending' if self.payment_state == 'paid' else 'recreation',
            'trigger':      trigger,
            'res_model':    'account.move',
            'res_id':       self.id,
            'res_name':     self.name,
            'invoice_id':   self.id,
            'payload_json': json.dumps(payload, indent=2, default=str),
        })

    def action_view_blockchain_events(self):
        return {
            'type': 'ir.actions.act_window',
            'name': f'Blockchain Events — {self.name}',
            'res_model': 'blockchain.event',
            'view_mode': 'list,form',
            'domain': [('invoice_id', '=', self.id)],
        }
