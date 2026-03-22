# -*- coding: utf-8 -*-

from odoo import models, fields, api


class StockPicking(models.Model):
    _inherit = 'stock.picking'

    def button_validate(self):
        """Override to create custody transfer event"""
        result = super().button_validate()
        
        # Check if this picking involves jewelry pieces
        for picking in self:
            if picking.picking_type_id.code == 'outgoing':
                # Check if any lots are jewelry assets
                move_lines = picking.move_line_ids_without_package
                asset_lots = self.env['stock.lot'].search([
                    ('id', 'in', move_lines.mapped('lot_id').ids),
                ])
                assets = self.env['jwl.trace.asset'].search([
                    ('lot_id', 'in', asset_lots.ids),
                ])
                
                for asset in assets:
                    picking._create_custody_transfer_event(asset)
        
        return result
    
    def _create_custody_transfer_event(self, asset):
        """Create TRANSACTION event for custody transfer"""
        import json
        from datetime import timezone
        from odoo import fields
        
        now_utc = fields.Datetime.now().replace(tzinfo=timezone.utc)
        payload = {
            'name': f'CustodyTransfer-{self.name}',
            'version': '1.0',
            'creationDate': now_utc.isoformat().replace('+00:00', 'Z'),
            'eventType': 'TRANSACTION',
            'eventId': f'CUSTODY-{self.id}-{asset.id}',
            'inputItems': [],
            'outputItems': [{
                'commodityRef': asset.token_ref or asset.token_name or '',
                'quantity': 1,
                'unit': 'piece',
            }],
            'metadata': [
                {'key': 'piece_serial', 'value': asset.piece_serial, 'unit': ''},
                {'key': 'from_location', 'value': self.location_id.name if self.location_id else '', 'unit': ''},
                {'key': 'to_location', 'value': self.location_dest_id.name if self.location_dest_id else '', 'unit': ''},
                {'key': 'stock_picking_id', 'value': str(self.id), 'unit': ''},
                {'key': 'jwl_trace_asset_id', 'value': str(asset.id), 'unit': ''},
            ],
        }
        
        event_vals = {
            'event_type': 'TRANSACTION',
            'asset_id': asset.id,
            'picking_id': self.id,
            'payload_json': json.dumps(payload, sort_keys=True),
        }
        
        self.env['jwl.trace.event'].create(event_vals)

