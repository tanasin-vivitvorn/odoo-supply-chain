# -*- coding: utf-8 -*-
import json
import logging
import requests
from datetime import datetime
from odoo import models, fields, api
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class BlockchainEvent(models.Model):
    """
    Central log of every supply chain event anchored on Cardano
    via the Winter Protocol. One record per blockchain transaction.
    """
    _name = 'blockchain.event'
    _description = 'Blockchain Traceability Event'
    _order = 'create_date desc'

    name = fields.Char(string='Event Reference', required=True, copy=False,
                       default=lambda self: self.env['ir.sequence'].next_by_code('blockchain.event'))

    # ── Event Classification ──────────────────────────────────────────────
    event_type = fields.Selection([
        ('minting',    'Minting — New Object Created'),
        ('recreation', 'Recreation — State Updated'),
        ('spending',   'Spending — Object Finalized'),
    ], string='Winter Protocol Event Type', required=True)

    trigger = fields.Selection([
        # Purchase
        ('po_confirmed',        'Purchase Order Confirmed'),
        ('goods_receipt',       'Goods Receipt Done'),
        # Manufacturing
        ('production_complete', 'Production Complete'),
        ('workorder_complete',  'Work Order Step Complete'),
        # Sales
        ('so_confirmed',        'Sales Order Confirmed'),
        ('delivery_dispatched', 'Delivery Dispatched'),
        # Invoicing
        ('invoice_posted',      'Invoice Posted'),
        ('invoice_paid',        'Invoice Paid / Payment Registered'),
        ('vendor_bill_paid',    'Vendor Bill Paid'),
        ('credit_note_posted',  'Credit Note Posted'),
    ], string='Trigger', required=True)

    # ── Linked Odoo Records ───────────────────────────────────────────────
    res_model = fields.Char(string='Source Model')
    res_id    = fields.Integer(string='Source Record ID')
    res_name  = fields.Char(string='Source Record Name')

    # Convenient Many2one links (optional, nice for UI)
    picking_id      = fields.Many2one('stock.picking',   string='Shipment')
    purchase_id     = fields.Many2one('purchase.order',  string='Purchase Order')
    sale_id         = fields.Many2one('sale.order',      string='Sales Order')
    invoice_id      = fields.Many2one('account.move',    string='Invoice / Bill')
    production_id   = fields.Many2one('mrp.production',  string='Production Order')
    workorder_id    = fields.Many2one('mrp.workorder',   string='Work Order Step')

    # ── IPFS ──────────────────────────────────────────────────────────────
    ipfs_cid        = fields.Char(string='IPFS CID', readonly=True, copy=False)
    ipfs_url        = fields.Char(string='IPFS Gateway URL', compute='_compute_ipfs_url')
    payload_json    = fields.Text(string='Event Payload (JSON)', readonly=True)

    # ── Cardano / Winter Protocol ─────────────────────────────────────────
    cardano_tx_hash = fields.Char(string='Cardano Tx Hash', readonly=True, copy=False)
    cardano_asset_id= fields.Char(string='Winter Asset ID (NFT)', readonly=True, copy=False)
    cardano_network = fields.Char(string='Network', readonly=True, default='preprod')

    # ── Status ────────────────────────────────────────────────────────────
    state = fields.Selection([
        ('pending',   'Pending'),
        ('submitted', 'Submitted to Middleware'),
        ('confirmed', 'Confirmed On-Chain'),
        ('failed',    'Failed'),
    ], string='Status', default='pending', required=True, readonly=True)

    error_message   = fields.Text(string='Error Details', readonly=True)
    retry_count     = fields.Integer(string='Retry Count', default=0)
    confirmed_at    = fields.Datetime(string='Confirmed At', readonly=True)

    # ── Compute ───────────────────────────────────────────────────────────
    @api.depends('ipfs_cid')
    def _compute_ipfs_url(self):
        gateway = 'https://gateway.pinata.cloud/ipfs/'
        for rec in self:
            rec.ipfs_url = f'{gateway}{rec.ipfs_cid}' if rec.ipfs_cid else False

    # ── Core: Send to Middleware ──────────────────────────────────────────
    def action_send_to_middleware(self):
        """
        POST the event payload to the Node.js middleware service.
        The middleware handles IPFS upload + Winter Protocol transaction.
        """
        ICP = self.env['ir.config_parameter'].sudo()
        middleware_url    = ICP.get_param('blockchain.middleware_url', 'http://localhost:3001')
        middleware_secret = ICP.get_param('blockchain.middleware_secret', '')

        for rec in self:
            if rec.state in ('confirmed',):
                continue
            try:
                payload = json.loads(rec.payload_json or '{}')
                response = requests.post(
                    f'{middleware_url}/api/events',
                    json={
                        'eventId':   rec.id,
                        'eventType': rec.event_type,
                        'trigger':   rec.trigger,
                        'resModel':  rec.res_model,
                        'resId':     rec.res_id,
                        'payload':   payload,
                    },
                    headers={
                        'Content-Type':       'application/json',
                        'X-Middleware-Secret': middleware_secret,
                    },
                    timeout=30,
                )

                # Accept 200 (sync result) or 202 (queued/async) as success
                if response.status_code in (200, 202):
                    data = response.json()
                    rec.write({
                        'state':            'submitted',
                        'ipfs_cid':         data.get('ipfsCid'),
                        'cardano_tx_hash':  data.get('txHash'),
                        'cardano_asset_id': data.get('assetId'),
                        'error_message':    False,
                    })
                    _logger.info(
                        'Blockchain event %s submitted (HTTP %s). TxHash: %s',
                        rec.name, response.status_code, data.get('txHash')
                    )
                else:
                    rec.write({
                        'state':         'failed',
                        'error_message': f'HTTP {response.status_code}: {response.text}',
                        'retry_count':   rec.retry_count + 1,
                    })
            except Exception as e:
                rec.write({
                    'state':         'failed',
                    'error_message': str(e),
                    'retry_count':   rec.retry_count + 1,
                })
                _logger.error('Blockchain event %s failed: %s', rec.name, str(e))

    def action_mark_confirmed(self):
        """Called by middleware webhook when Cardano confirms the transaction."""
        self.write({
            'state':        'confirmed',
            'confirmed_at': fields.Datetime.now(),
        })

    def action_retry(self):
        """Manual retry from UI."""
        self.write({'state': 'pending', 'error_message': False})
        self.action_send_to_middleware()

    # ── Helper: Create & Send ─────────────────────────────────────────────
    @api.model
    def create_and_send(self, vals):
        """
        Convenience method: create the event record and immediately
        post it to the middleware. Called from all model triggers.
        """
        event = self.create(vals)
        event.action_send_to_middleware()
        return event

    # ── Cron Methods ──────────────────────────────────────────────────────
    @api.model
    def cron_retry_failed(self):
        """Called by scheduler every 5 minutes to retry pending/failed events."""
        failed = self.search([
            ('state', 'in', ['pending', 'failed']),
            ('retry_count', '<', 5),
        ])
        if failed:
            _logger.info('Blockchain cron: retrying %d event(s)', len(failed))
            failed.action_send_to_middleware()

    @api.model
    def cron_poll_confirmations(self):
        """Called by scheduler every 2 minutes to check on-chain confirmations."""
        ICP = self.env['ir.config_parameter'].sudo()
        middleware_url    = ICP.get_param('blockchain.middleware_url', 'http://localhost:3001')
        middleware_secret = ICP.get_param('blockchain.middleware_secret', '')

        submitted = self.search([('state', '=', 'submitted')])
        for ev in submitted:
            if not ev.cardano_tx_hash:
                continue
            try:
                response = requests.post(
                    f'{middleware_url}/api/events/check-confirmation',
                    json={'txHash': ev.cardano_tx_hash, 'eventId': ev.id},
                    headers={'X-Middleware-Secret': middleware_secret},
                    timeout=10,
                )
                if response.status_code == 200 and response.json().get('confirmed'):
                    ev.action_mark_confirmed()
                    _logger.info('Event %s confirmed on-chain', ev.name)
            except Exception as e:
                _logger.warning('Confirmation poll failed for %s: %s', ev.name, str(e))
