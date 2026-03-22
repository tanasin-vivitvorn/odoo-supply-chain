# -*- coding: utf-8 -*-

from odoo import models, fields, api


class AccountMove(models.Model):
    _inherit = 'account.move'

    def action_post(self):
        """Override to create sale transaction event"""
        result = super().action_post()
        
        # Only for customer invoices
        if self.move_type in ('out_invoice', 'out_refund'):
            for move in self:
                move._create_sale_transaction_event()
        
        return result
    
    def _create_sale_transaction_event(self):
        """Create TRANSACTION event for sale"""
        import json
        from datetime import timezone
        from odoo import fields
        
        # Find jewelry assets in invoice lines
        assets = self.env['jwl.trace.asset']
        for line in self.invoice_line_ids:
            # Try to find assets by product
            if line.product_id:
                lot_ids = self.env['stock.lot'].search([
                    ('product_id', '=', line.product_id.id),
                ])
                line_assets = self.env['jwl.trace.asset'].search([
                    ('lot_id', 'in', lot_ids.ids),
                ])
                assets |= line_assets
        
        now_utc = fields.Datetime.now().replace(tzinfo=timezone.utc)
        for asset in assets:
            payload = {
                'name': f'Sale-{self.name}',
                'version': '1.0',
                'creationDate': now_utc.isoformat().replace('+00:00', 'Z'),
                'eventType': 'TRANSACTION',
                'eventId': f'SALE-{self.id}-{asset.id}',
                'inputItems': [],
                'outputItems': [{
                    'commodityRef': asset.token_ref or asset.token_name or '',
                    'quantity': 1,
                    'unit': 'piece',
                }],
                'metadata': [
                    {'key': 'piece_serial', 'value': asset.piece_serial, 'unit': ''},
                    {'key': 'invoice_number', 'value': self.name, 'unit': ''},
                    {'key': 'account_move_id', 'value': str(self.id), 'unit': ''},
                    {'key': 'jwl_trace_asset_id', 'value': str(asset.id), 'unit': ''},
                ],
            }
            
            event_vals = {
                'event_type': 'TRANSACTION',
                'asset_id': asset.id,
                'invoice_id': self.id,
                'payload_json': json.dumps(payload, sort_keys=True),
            }
            
            self.env['jwl.trace.event'].create(event_vals)

