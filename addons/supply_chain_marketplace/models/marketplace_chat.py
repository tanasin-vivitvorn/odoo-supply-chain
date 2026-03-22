# -*- coding: utf-8 -*-
from odoo import models, fields, api


class MarketplaceChat(models.Model):
    _name        = 'marketplace.chat'
    _description = 'Marketplace Chat Thread'
    _order       = 'write_date desc'

    vendor_id   = fields.Many2one('marketplace.vendor', required=True, ondelete='cascade', index=True)
    partner_id  = fields.Many2one('res.partner', string='Customer', required=True)
    subject     = fields.Char(string='Subject', default='Product Inquiry')
    state       = fields.Selection([
        ('open',   'Open'),
        ('closed', 'Closed'),
    ], default='open')
    message_ids = fields.One2many('marketplace.chat.message', 'chat_id', string='Messages')
    message_count = fields.Integer(compute='_compute_message_count')
    last_message  = fields.Char(compute='_compute_last_message')

    def _compute_message_count(self):
        for rec in self:
            rec.message_count = len(rec.message_ids)

    def _compute_last_message(self):
        for rec in self:
            last = rec.message_ids.sorted('create_date', reverse=True)[:1]
            rec.last_message = last.body[:80] if last else ''

    _sql_constraints = [
        ('unique_thread', 'UNIQUE(vendor_id, partner_id)',
         'A chat thread already exists between this customer and vendor.'),
    ]


class MarketplaceChatMessage(models.Model):
    _name        = 'marketplace.chat.message'
    _description = 'Chat Message'
    _order       = 'create_date asc'

    chat_id    = fields.Many2one('marketplace.chat', required=True, ondelete='cascade', index=True)
    sender_id  = fields.Many2one('res.partner', string='Sender', required=True)
    body       = fields.Text(string='Message', required=True)
    is_vendor  = fields.Boolean(string='Sent by Vendor', default=False)
    read       = fields.Boolean(string='Read', default=False)
