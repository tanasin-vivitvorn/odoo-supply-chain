# -*- coding: utf-8 -*-

import hashlib
import logging
from odoo import models, fields, api, _
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)


class JwlAssayReport(models.Model):
    _name = 'jwl.assay.report'
    _description = 'Assay / Hallmark Report'
    _rec_name = 'report_number'
    _order = 'assay_date desc, create_date desc'

    report_number = fields.Char(
        string='Report Number',
        required=True,
        default=lambda self: _('New'),
        copy=False,
    )
    piece_asset_id = fields.Many2one(
        'jwl.trace.asset',
        string='Piece Asset',
        required=True,
        ondelete='cascade',
        index=True,
    )
    piece_serial = fields.Char(
        related='piece_asset_id.piece_serial',
        store=True,
        readonly=True,
    )
    status = fields.Selection(
        [
            ('draft', 'Draft'),
            ('passed', 'Passed'),
            ('failed', 'Failed'),
        ],
        string='Status',
        default='draft',
        required=True,
        index=True,
    )
    assay_date = fields.Date(
        string='Assay Date',
        default=fields.Date.today,
        required=True,
    )
    hallmark_code = fields.Char(string='Hallmark Code')
    purity_result = fields.Text(string='Purity Result')
    attachment_id = fields.Many2one(
        'ir.attachment',
        string='Assay Report Document',
        ondelete='set null',
    )
    document_hash_sha256 = fields.Char(
        string='Document Hash (SHA256)',
        compute='_compute_document_hash',
        store=True,
        help='SHA256 hash of the assay report document',
    )
    notes = fields.Text(string='Notes')
    
    @api.depends('attachment_id')
    def _compute_document_hash(self):
        for record in self:
            if record.attachment_id and record.attachment_id.datas:
                try:
                    import base64
                    data = base64.b64decode(record.attachment_id.datas)
                    hash_obj = hashlib.sha256(data)
                    record.document_hash_sha256 = hash_obj.hexdigest()
                except Exception as e:
                    _logger.error('Failed to compute hash for assay report %s: %s', record.id, e)
                    record.document_hash_sha256 = False
            else:
                record.document_hash_sha256 = False
    
    @api.model
    def create(self, vals):
        if vals.get('report_number', _('New')) == _('New'):
            vals['report_number'] = self.env['ir.sequence'].next_by_code('jwl.assay.report') or _('New')
        return super().create(vals)
    
    def write(self, vals):
        result = super().write(vals)
        if 'status' in vals and vals['status'] == 'passed':
            for record in self:
                record._create_assay_transformation_event()
        return result
    
    def _create_assay_transformation_event(self):
        """Create Winter TRANSFORMATION event when assay is marked as passed"""
        self.ensure_one()
        
        # Check if document is required
        assay_doc_required = self.env['ir.config_parameter'].sudo().get_param(
            'jwl_traceability.assay_doc_required', 'True'
        ) == 'True'
        
        if assay_doc_required and not self.attachment_id:
            raise ValidationError(
                _('Assay report document is required before marking as PASSED.')
            )
        
        # Create outbox event
        event_vals = {
            'event_type': 'TRANSFORMATION',
            'asset_id': self.piece_asset_id.id,
            'assay_report_id': self.id,
            'production_id': self.piece_asset_id.production_id.id if self.piece_asset_id.production_id else False,
            'payload_json': self._build_assay_payload(),
        }
        self.env['jwl.trace.event'].create(event_vals)
    
    def _build_assay_payload(self):
        """Build Winter payload for assay transformation event"""
        import json
        from datetime import timezone
        from odoo import fields
        
        now_utc = fields.Datetime.now().replace(tzinfo=timezone.utc)
        payload = {
            'name': f'Assay-{self.report_number}',
            'version': '1.0',
            'creationDate': now_utc.isoformat().replace('+00:00', 'Z'),
            'eventType': 'TRANSFORMATION',
            'eventId': f'ASSAY-{self.id}',
            'inputItems': [],
            'outputItems': [{
                'commodityRef': self.piece_asset_id.token_ref or '',
                'quantity': 1,
                'unit': 'piece',
            }],
            'metadata': [
                {'key': 'assay_report_id', 'value': str(self.id), 'unit': ''},
                {'key': 'report_number', 'value': self.report_number, 'unit': ''},
                {'key': 'hallmark_code', 'value': self.hallmark_code or '', 'unit': ''},
                {'key': 'purity_result', 'value': self.purity_result or '', 'unit': ''},
                {'key': 'document_hash', 'value': self.document_hash_sha256 or '', 'unit': ''},
            ],
        }
        
        if self.piece_asset_id.production_id:
            payload['metadata'].append({
                'key': 'mrp_production_id',
                'value': str(self.piece_asset_id.production_id.id),
                'unit': '',
            })
        
        return json.dumps(payload, sort_keys=True)

