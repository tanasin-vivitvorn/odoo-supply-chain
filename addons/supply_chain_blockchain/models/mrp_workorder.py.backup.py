# -*- coding: utf-8 -*-
import json
from odoo import models, fields, api


class MrpWorkorder(models.Model):
    _inherit = 'mrp.workorder'

    blockchain_event_ids = fields.One2many(
        'blockchain.event', 'workorder_id', string='Blockchain Events')
    blockchain_event_count = fields.Integer(
        compute='_compute_blockchain_event_count')
    latest_tx_hash = fields.Char(compute='_compute_latest_tx_hash')

    @api.depends('blockchain_event_ids')
    def _compute_blockchain_event_count(self):
        for rec in self:
            rec.blockchain_event_count = len(rec.blockchain_event_ids)

    @api.depends('blockchain_event_ids.cardano_tx_hash', 'blockchain_event_ids.state')
    def _compute_latest_tx_hash(self):
        for rec in self:
            confirmed = rec.blockchain_event_ids.filtered(
                lambda e: e.state == 'confirmed' and e.cardano_tx_hash
            ).sorted('confirmed_at', reverse=True)
            if confirmed:
                rec.latest_tx_hash = confirmed[0].cardano_tx_hash
                continue
            submitted = rec.blockchain_event_ids.filtered(
                lambda e: e.state == 'submitted' and e.cardano_tx_hash
            ).sorted('create_date', reverse=True)
            rec.latest_tx_hash = submitted[0].cardano_tx_hash if submitted else False

    def write(self, vals):
        result = super().write(vals)
        if vals.get('state') == 'done':
            for wo in self:
                if not wo.blockchain_event_ids.filtered(
                    lambda e: e.trigger == 'workorder_complete'
                ):
                    wo._create_blockchain_event()
        return result

    def action_add_component(self, product_id, product_qty=1.0, product_uom_id=None):
        """Add a component (stock.move) to this work order."""
        self.ensure_one()
        production = self.production_id

        product = self.env['product.product'].browse(product_id)
        if not product.exists():
            raise ValueError(f"Product {product_id} not found")

        uom = self.env['uom.uom'].browse(product_uom_id) if product_uom_id else product.uom_id

        # Find destination: virtual production location
        # Try existing raw moves first — most reliable
        dest_loc = None
        if production.move_raw_ids:
            dest_loc = production.move_raw_ids[0].location_dest_id
        if not dest_loc:
            # Find any location with usage=production
            dest_loc = self.env['stock.location'].search(
                [('usage', '=', 'production'), ('active', '=', True)], limit=1
            )
        if not dest_loc:
            raise ValueError("Could not find production virtual location")

        production.write({
            'move_raw_ids': [(0, 0, {
                'product_id':        product.id,
                'product_uom_qty':   product_qty,
                'product_uom':       uom.id,
                'workorder_id':      self.id,
                'location_id':       production.location_src_id.id,
                'location_dest_id':  dest_loc.id,
            })]
        })

        production.action_assign()
        return True

    def action_remove_component(self, move_id):
        """Remove a component from this work order."""
        self.ensure_one()
        move = self.env['stock.move'].browse(move_id)
        if not move.exists():
            raise ValueError(f"Move {move_id} not found")
        if move.workorder_id.id != self.id:
            raise ValueError("Move does not belong to this work order")
        if move.state == 'done':
            raise ValueError("Cannot remove a completed move")
        self.production_id.write({'move_raw_ids': [(2, move_id)]})
        return True

    def action_get_components(self):
        """Return components assigned to this work order."""
        self.ensure_one()
        moves = self.env['stock.move'].search([
            ('workorder_id', '=', self.id),
            ('raw_material_production_id', '=', self.production_id.id),
        ])
        return [{
            'id':              m.id,
            'product_id':      [m.product_id.id, m.product_id.display_name],
            'product_uom_qty': m.product_uom_qty,
            'quantity':        m.quantity,
            'product_uom':     [m.product_uom.id, m.product_uom.name],
            'state':           m.state,
        } for m in moves]

    def _create_blockchain_event(self):
        prod = self.production_id
        lots = self.production_id.lot_producing_ids.mapped('name') if self.production_id.lot_producing_ids else []

        payload = {
            'eventType': 'ProcessStepEvent',
            'eventTime': fields.Datetime.now().isoformat(),
            'source':    'Odoo19-SupplyChain',
            'trigger':   'workorder_complete',
            'workorder': {
                'name':              self.name,
                'sequence':          self.sequence,
                'workcenter':        self.workcenter_id.name,
                'workcenter_code':   self.workcenter_id.code or '',
                'state':             self.state,
                'qty_production':    self.qty_production,
                'qty_produced':      self.qty_produced,
                'duration':          self.duration,
                'duration_expected': self.duration_expected,
                'date_start':        self.date_start.isoformat() if self.date_start else '',
                'date_finished':     self.date_finished.isoformat() if self.date_finished else '',
                'lots':              lots,
                'production': {
                    'name':        prod.name,
                    'product':     prod.product_id.display_name,
                    'product_ref': prod.product_id.default_code or '',
                    'bom_ref':     prod.bom_id.code if prod.bom_id else '',
                },
            }
        }

        self.env['blockchain.event'].create_and_send({
            'event_type':    'recreation',
            'trigger':       'workorder_complete',
            'res_model':     'mrp.workorder',
            'res_id':        self.id,
            'res_name':      f"{prod.name} / {self.name}",
            'production_id': prod.id,
            'workorder_id':  self.id,
            'payload_json':  json.dumps(payload, indent=2, default=str),
        })
