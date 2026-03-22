# -*- coding: utf-8 -*-
import json
from odoo import models, fields, api


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    # ── Blockchain Fields ─────────────────────────────────────────────────
    blockchain_event_ids = fields.One2many(
        'blockchain.event', 'picking_id', string='Blockchain Events')
    blockchain_event_count = fields.Integer(
        compute='_compute_blockchain_event_count', string='# Blockchain Events')
    latest_tx_hash = fields.Char(
        compute='_compute_latest_tx_hash', string='Latest Tx Hash')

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

    # ── Trigger: Validate (Done) ──────────────────────────────────────────
    def button_validate(self):
        result = super().button_validate()
        for picking in self:
            if picking.state == 'done':
                picking._create_blockchain_event()
        return result

    def _create_blockchain_event(self):
        """Build payload and fire blockchain event for this picking."""
        is_inbound = self.picking_type_code == 'incoming'
        trigger    = 'goods_receipt' if is_inbound else 'delivery_dispatched'
        event_type = 'minting'      if is_inbound else 'recreation'

        # Build move lines summary
        moves = []
        for move in self.move_ids_without_package:
            lot_names = move.lot_ids.mapped('name') if hasattr(move, 'lot_ids') else []
            moves.append({
                'product':    move.product_id.display_name,
                'product_ref': move.product_id.default_code or '',
                'qty_done':   move.quantity,
                'uom':        move.product_uom.name,
                'lots':       lot_names,
            })

        payload = {
            'eventType':      'ObjectEvent',
            'eventTime':      fields.Datetime.now().isoformat(),
            'source':         'Odoo19-SupplyChain',
            'trigger':        trigger,
            'picking': {
                'name':           self.name,
                'picking_type':   self.picking_type_code,
                'origin':         self.origin or '',
                'partner':        self.partner_id.name if self.partner_id else '',
                'partner_ref':    self.partner_id.ref if self.partner_id else '',
                'scheduled_date': self.scheduled_date.isoformat() if self.scheduled_date else '',
                'date_done':      self.date_done.isoformat() if self.date_done else '',
                'location_src':   self.location_id.complete_name,
                'location_dest':  self.location_dest_id.complete_name,
                'moves':          moves,
            }
        }

        self.env['blockchain.event'].create_and_send({
            'event_type':  event_type,
            'trigger':     trigger,
            'res_model':   'stock.picking',
            'res_id':      self.id,
            'res_name':    self.name,
            'picking_id':  self.id,
            'payload_json': json.dumps(payload, indent=2, default=str),
        })

    # ── Smart Button ──────────────────────────────────────────────────────
    def action_view_blockchain_events(self):
        return {
            'type': 'ir.actions.act_window',
            'name': f'Blockchain Events — {self.name}',
            'res_model': 'blockchain.event',
            'view_mode': 'list,form',
            'domain': [('picking_id', '=', self.id)],
            'context': {'default_picking_id': self.id},
        }
