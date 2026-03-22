# -*- coding: utf-8 -*-

import json
import logging
import time
from datetime import datetime
from odoo import models, fields, api, _
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)


class JwlTraceEvent(models.Model):
    _name = 'jwl.trace.event'
    _description = 'Blockchain Event Outbox'
    _order = 'create_date desc'
    _rec_name = 'event_id'

    event_id = fields.Char(
        string='Event ID',
        required=True,
        index=True,
        default=lambda self: self._generate_event_id(),
        copy=False,
    )
    event_type = fields.Selection(
        [
            ('TRANSFORMATION', 'Transformation'),
            ('OBJECT', 'Object/Mint'),
            ('TRANSACTION', 'Transaction'),
        ],
        string='Event Type',
        required=True,
    )
    asset_id = fields.Many2one(
        'jwl.trace.asset',
        string='Piece Asset',
        ondelete='cascade',
        index=True,
    )
    
    # Related Odoo records
    production_id = fields.Many2one(
        'mrp.production',
        string='Manufacturing Order',
        ondelete='set null',
    )
    workorder_id = fields.Many2one(
        'mrp.workorder',
        string='Work Order',
        ondelete='set null',
    )
    picking_id = fields.Many2one(
        'stock.picking',
        string='Stock Picking',
        ondelete='set null',
    )
    invoice_id = fields.Many2one(
        'account.move',
        string='Invoice',
        ondelete='set null',
    )
    assay_report_id = fields.Many2one(
        'jwl.assay.report',
        string='Assay Report',
        ondelete='set null',
    )
    
    # Payload and state
    payload_json = fields.Text(
        string='Payload JSON',
        required=True,
        help='JSON payload for Winter backend',
    )
    anchored_hash = fields.Char(
        string='Anchored Hash',
        compute='_compute_anchored_hash',
        store=True,
        help='SHA256 hash of canonical JSON payload',
    )
    state = fields.Selection(
        [
            ('pending', 'Pending'),
            ('submitted', 'Submitted'),
            ('committed', 'Committed'),
            ('failed', 'Failed'),
        ],
        string='State',
        default='pending',
        required=True,
        index=True,
    )
    
    # Winter backend tracking
    winter_job_id = fields.Char(
        string='Winter Job ID',
        index=True,
        help='Job ID returned by Winter backend',
    )
    ipfs_cid = fields.Char(
        string='IPFS CID',
        help='IPFS content identifier',
    )
    tx_hash = fields.Char(
        string='Transaction Hash',
        help='Blockchain transaction hash',
    )
    error_message = fields.Text(string='Error Message')
    retry_count = fields.Integer(
        string='Retry Count',
        default=0,
    )
    last_retry_date = fields.Datetime(string='Last Retry Date')
    
    @api.model
    def _generate_event_id(self):
        """Generate unique event ID"""
        from odoo import fields
        timestamp = fields.Datetime.now().strftime('%Y%m%d%H%M%S')
        return f'JWL-{timestamp}-{self.env.cr.dbname[:4].upper()}'
    
    @api.depends('payload_json')
    def _compute_anchored_hash(self):
        from ..services.hash_utils import compute_canonical_hash
        for record in self:
            if record.payload_json:
                try:
                    record.anchored_hash = compute_canonical_hash(record.payload_json)
                except Exception as e:
                    _logger.error('Failed to compute hash for event %s: %s', record.event_id, e)
                    record.anchored_hash = False
            else:
                record.anchored_hash = False
    
    def action_retry(self):
        """Manual retry action"""
        self.ensure_one()
        if self.state == 'failed':
            self.write({
                'state': 'pending',
                'error_message': False,
            })
            return {
                'type': 'ir.actions.client',
                'tag': 'display_notification',
                'params': {
                    'title': _('Retry Queued'),
                    'message': _('Event will be retried by the next cron job.'),
                    'type': 'success',
                }
            }
        else:
            raise UserError(_('Only failed events can be retried.'))
    
    def _get_max_retries(self):
        return int(self.env['ir.config_parameter'].sudo().get_param(
            'jwl_traceability.winter_max_retries', 3
        ))
    
    @api.model
    def process_outbox_queue(self):
        """Cron worker: Process pending outbox events"""
        pending_events = self.search([
            ('state', 'in', ('pending', 'submitted')),
        ], limit=100)
        
        winter_client = self.env['jwl.winter.client']
        max_retries = self._get_max_retries()
        
        for event in pending_events:
            try:
                if event.retry_count >= max_retries:
                    event.write({
                        'state': 'failed',
                        'error_message': f'Max retries ({max_retries}) exceeded',
                    })
                    continue
                
                # Upload to IPFS if not done
                if not event.ipfs_cid:
                    if event.state == 'pending':
                        event.write({'state': 'submitted'})
                    cid = winter_client.upload_ipfs(event.payload_json)
                    event.write({'ipfs_cid': cid})
                
                # Handle OBJECT events (minting)
                if event.event_type == 'OBJECT' and not event.winter_job_id:
                    asset = event.asset_id
                    if not asset or not asset.token_name:
                        event.write({
                            'state': 'failed',
                            'error_message': 'Asset or token_name missing',
                        })
                        continue
                    
                    job_id = winter_client.tokenize_commodity(asset.token_name, event.ipfs_cid)
                    event.write({'winter_job_id': job_id})
                
                # Handle TRANSFORMATION/TRANSACTION events (recreate)
                elif event.event_type in ('TRANSFORMATION', 'TRANSACTION') and not event.winter_job_id:
                    asset = event.asset_id
                    if not asset or not asset.token_ref:
                        # Skip if asset not minted yet
                        continue
                    
                    job_id = winter_client.recreate_commodity(asset.token_ref, event.ipfs_cid)
                    event.write({'winter_job_id': job_id})
                
                # Poll job status
                if event.winter_job_id:
                    job_status = winter_client.check_job(event.winter_job_id)
                    
                    if job_status['status'] == 'completed':
                        event.write({
                            'state': 'committed',
                            'tx_hash': job_status.get('tx_hash'),
                        })
                        # Update asset token_ref if OBJECT event
                        if event.event_type == 'OBJECT' and event.asset_id:
                            # Try to get token_ref from job_status, or use a default pattern
                            token_ref = job_status.get('token_ref') or job_status.get('tokenRef') or f'TOKEN-{event.asset_id.token_name}'
                            event.asset_id.write({'token_ref': token_ref})
                    elif job_status['status'] == 'failed':
                        event.write({
                            'state': 'failed',
                            'error_message': job_status.get('error', 'Unknown error'),
                            'retry_count': event.retry_count + 1,
                            'last_retry_date': fields.Datetime.now(),
                        })
                        # Reset for retry
                        if event.retry_count < max_retries:
                            event.write({'state': 'pending', 'winter_job_id': False})
                
            except Exception as e:
                _logger.error('Error processing event %s: %s', event.event_id, e)
                event.write({
                    'error_message': str(e),
                    'retry_count': event.retry_count + 1,
                    'last_retry_date': fields.Datetime.now(),
                })
                if event.retry_count >= max_retries:
                    event.write({'state': 'failed'})
                else:
                    # Exponential backoff: wait before retry
                    wait_seconds = 2 ** event.retry_count
                    time.sleep(min(wait_seconds, 60))  # Max 60 seconds

