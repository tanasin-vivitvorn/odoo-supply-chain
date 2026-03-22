# -*- coding: utf-8 -*-
import json
from odoo import models, fields, api


class MrpProduction(models.Model):
    _inherit = 'mrp.production'

    blockchain_event_ids = fields.One2many(
        'blockchain.event', 'production_id', string='Blockchain Events')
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

    # ── Trigger: Production Done (Odoo 19) ───────────────────────────────
    # In Odoo 19, button_mark_done was replaced by action_mark_done
    # We override write() to catch state → 'done' transition reliably
    def write(self, vals):
        result = super().write(vals)
        if vals.get('state') == 'done':
            for prod in self:
                if not prod.blockchain_event_ids.filtered(
                    lambda e: e.trigger == 'production_complete'
                ):
                    prod._create_blockchain_event()
        return result

    def _create_blockchain_event(self):
        # Consumed components
        components = []
        for move in self.move_raw_ids.filtered(lambda m: m.state == 'done'):
            components.append({
                'product': move.product_id.display_name,
                'ref':     move.product_id.default_code or '',
                'qty':     move.quantity,
                'uom':     move.product_uom.name,
                'lot':     move.lot_ids.mapped('name') if hasattr(move, 'lot_ids') else [],
            })

        # Finished products
        finished = []
        for move in self.move_finished_ids.filtered(lambda m: m.state == 'done'):
            finished.append({
                'product': move.product_id.display_name,
                'ref':     move.product_id.default_code or '',
                'qty':     move.quantity,
                'uom':     move.product_uom_id.name,
                'lot':     move.lot_ids.mapped('name') if hasattr(move, 'lot_ids') else [],
            })

        # Odoo 19: lot_producing_ids is many2many, not many2one
        lot_names = self.lot_producing_ids.mapped('name') if self.lot_producing_ids else []

        payload = {
            'eventType': 'TransformationEvent',
            'eventTime': fields.Datetime.now().isoformat(),
            'source':    'Odoo19-SupplyChain',
            'trigger':   'production_complete',
            'production': {
                'name':                self.name,
                'product':             self.product_id.display_name,
                'product_ref':         self.product_id.default_code or '',
                'qty_produced':        self.qty_produced,
                'uom':                 self.product_uom_id.name,
                'lot_producing':       lot_names,
                'bom_ref':             self.bom_id.code if self.bom_id else '',
                'date_start':          self.date_start.isoformat() if self.date_start else '',
                'date_finished':       self.date_finished.isoformat() if self.date_finished else '',
                'components_consumed': components,
                'finished_products':   finished,
            }
        }

        self.env['blockchain.event'].create_and_send({
            'event_type':   'recreation',
            'trigger':      'production_complete',
            'res_model':    'mrp.production',
            'res_id':       self.id,
            'res_name':     self.name,
            'production_id': self.id,
            'payload_json': json.dumps(payload, indent=2, default=str),
        })

    def action_view_blockchain_events(self):
        return {
            'type':      'ir.actions.act_window',
            'name':      f'Blockchain Events — {self.name}',
            'res_model': 'blockchain.event',
            'view_mode': 'list,form',
            'domain':    [('production_id', '=', self.id)],
        }
