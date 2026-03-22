# -*- coding: utf-8 -*-
import logging
import secrets
import string
from odoo import models, fields, api
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)


class MarketplaceVendor(models.Model):
    _name        = 'marketplace.vendor'
    _description = 'Marketplace Vendor'
    _order       = 'name'
    _rec_name    = 'name'

    # ── Identity ──────────────────────────────────────────────────────────
    name       = fields.Char(string='Store Name', required=True)
    slug       = fields.Char(string='URL Slug', required=True, copy=False)
    partner_id = fields.Many2one('res.partner', string='Contact', required=True, ondelete='restrict')
    user_id    = fields.Many2one('res.users', string='Vendor Account', ondelete='set null')
    user_ids   = fields.Many2many('res.users', string='Vendor Users')

    # ── Profile ───────────────────────────────────────────────────────────
    description  = fields.Html(string='Store Description')
    tagline      = fields.Char(string='Tagline', size=160)
    logo         = fields.Image(string='Store Logo', max_width=512, max_height=512)
    banner       = fields.Image(string='Store Banner', max_width=1920, max_height=480)
    website_url  = fields.Char(string='Website')
    email        = fields.Char(string='Public Email')
    phone        = fields.Char(string='Public Phone')
    country_id   = fields.Many2one('res.country', string='Country')

    # ── Status ────────────────────────────────────────────────────────────
    state = fields.Selection([
        ('pending',   'Pending Approval'),
        ('approved',  'Approved'),
        ('suspended', 'Suspended'),
    ], default='pending', required=True)
    active = fields.Boolean(default=True)

    # ── Commission / Blockchain ───────────────────────────────────────────
    commission_rate   = fields.Float(string='Commission Rate (%)', default=10.0)
    show_traceability = fields.Boolean(string='Show Blockchain Traceability', default=True)

    # ── Stats ─────────────────────────────────────────────────────────────
    product_count = fields.Integer(compute='_compute_stats')
    order_count   = fields.Integer(compute='_compute_stats')

    @api.depends('partner_id')
    def _compute_stats(self):
        for rec in self:
            rec.product_count = self.env['product.template'].search_count(
                [('marketplace_vendor_id', '=', rec.id)])
            rec.order_count = self.env['sale.order'].search_count(
                [('marketplace_vendor_id', '=', rec.id)])

    _sql_constraints = [
        ('slug_unique', 'UNIQUE(slug)', 'Vendor URL slug must be unique.'),
    ]

    @api.constrains('commission_rate')
    def _check_commission(self):
        for rec in self:
            if not (0 <= rec.commission_rate <= 100):
                raise ValidationError('Commission rate must be between 0 and 100%.')

    @api.onchange('name')
    def _onchange_name_slug(self):
        if self.name and not self.slug:
            import re
            slug = re.sub(r'[^a-z0-9]+', '-', self.name.lower().strip()).strip('-')
            self.slug = slug

    # ── Approval ──────────────────────────────────────────────────────────
    def action_approve(self):
        for vendor in self:
            vendor.write({'state': 'approved'})
            vendor._create_user_and_notify()
            _logger.info('Vendor %s approved', vendor.name)

    def _create_user_and_notify(self):
        self.ensure_one()
        if not self.email:
            _logger.warning('Vendor %s has no email — skipping user creation', self.name)
            return

        # Generate temp password
        chars = string.ascii_letters + string.digits + '!@#$%^'
        temp_pw = ''.join(secrets.choice(chars) for _ in range(14))

        User = self.env['res.users'].sudo()
        existing = User.search([('login', '=', self.email)], limit=1)

        if existing:
            self.user_id = existing
            _logger.info('Linked existing user %s to vendor', self.email)
        else:
            user = User.create({
                'name':       self.name,
                'login':      self.email,
                'email':      self.email,
                'password':   temp_pw,
                'partner_id': self.partner_id.id,
                'active':     True,
            })
            portal_group = self.env.ref('base.group_portal')
            user.write({'group_ids': [(6, 0, [portal_group.id])]})
            self.user_id = user

        # Force password change on next login
        self.user_id.sudo().write({'password': temp_pw})

        # Add vendor group so portal menu shows
        try:
            vendor_group = self.env.ref('supply_chain_marketplace.group_marketplace_vendor')
            self.user_id.sudo().write({'group_ids': [(4, vendor_group.id)]})
        except Exception:
            pass

        # Send approval email
        base_url = self.env['ir.config_parameter'].sudo().get_param('web.base.url', 'http://localhost:8069')
        dashboard_url = f'{base_url}/marketplace/dashboard'
        login_url     = f'{base_url}/web/login'

        mail_vals = {
            'subject':   f'🎉 Your vendor account "{self.name}" is now approved!',
            'email_to':  self.email,
            'email_from': self.env['ir.config_parameter'].sudo().get_param('mail.default.from') or self.env['ir.config_parameter'].sudo().get_param('mail.catchall.email', False),
            'body_html': f'''
<div style="font-family:sans-serif;max-width:560px;margin:0 auto;background:#fff;border-radius:10px;overflow:hidden;border:1px solid #e0e0e0">
  <div style="background:linear-gradient(135deg,#1a1a2e,#0f3460);padding:32px 32px 24px;text-align:center">
    <h1 style="color:#fff;margin:0 0 6px;font-size:1.5rem">🎉 You\'re approved!</h1>
    <p style="color:rgba(255,255,255,.6);margin:0;font-size:.9rem">Palmyra Marketplace</p>
  </div>
  <div style="padding:28px 32px">
    <p style="color:#333;font-size:.95rem">Hi <strong>{self.name}</strong>,</p>
    <p style="color:#555;line-height:1.6">Your vendor application has been approved.
    You can now log in to your dashboard and start listing products.</p>
    <div style="background:#f9f9f9;border:1px solid #e0e0e0;border-radius:8px;padding:16px 20px;margin:20px 0">
      <p style="margin:0 0 6px;color:#888;font-size:.78rem;text-transform:uppercase;letter-spacing:.08em">Your login credentials</p>
      <p style="margin:4px 0;font-size:.95rem"><strong>Email:</strong> {self.email}</p>
      <p style="margin:4px 0;font-size:.95rem"><strong>Temporary password:</strong>
        <code style="background:#fff5f3;color:#ee4d2d;padding:2px 8px;border-radius:4px;border:1px solid #fcd5cc">{temp_pw}</code>
      </p>
    </div>
    <p style="color:#ee4d2d;font-size:.85rem;font-weight:600">⚠ You will be asked to change your password on first login.</p>
    <div style="text-align:center;margin:28px 0 8px">
      <a href="{dashboard_url}"
         style="background:#ee4d2d;color:#fff;padding:13px 32px;border-radius:8px;font-weight:700;text-decoration:none;font-size:.95rem;display:inline-block">
        Go to Vendor Dashboard →
      </a>
    </div>
    <p style="text-align:center;margin-top:12px">
      <a href="{login_url}" style="color:#aaa;font-size:.8rem">or log in at {login_url}</a>
    </p>
  </div>
  <div style="background:#f5f5f5;padding:14px 32px;text-align:center;border-top:1px solid #e0e0e0">
    <p style="color:#aaa;font-size:.75rem;margin:0">Palmyra Marketplace · Blockchain Verified</p>
  </div>
</div>
''',
            'auto_delete': True,
        }
        self.env['mail.mail'].sudo().create(mail_vals).send()
        _logger.info('Approval email sent to %s', self.email)

    def action_suspend(self):
        self.write({'state': 'suspended'})

    def action_view_products(self):
        return {
            'type': 'ir.actions.act_window', 'name': f'{self.name} — Products',
            'res_model': 'product.template', 'view_mode': 'list,form',
            'domain': [('marketplace_vendor_id', '=', self.id)],
            'context': {'default_marketplace_vendor_id': self.id},
        }

    def action_view_orders(self):
        return {
            'type': 'ir.actions.act_window', 'name': f'{self.name} — Orders',
            'res_model': 'sale.order', 'view_mode': 'list,form',
            'domain': [('marketplace_vendor_id', '=', self.id)],
        }

    def get_website_url(self):
        return f'/marketplace/vendor/{self.slug}'
