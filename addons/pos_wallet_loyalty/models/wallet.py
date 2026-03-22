from odoo import api, fields, models, _
from odoo.exceptions import ValidationError

class MlWallet(models.Model):
    _name = 'ml.wallet'
    _description = 'Member Token Wallet'
    _rec_name = 'partner_id'

    partner_id = fields.Many2one('res.partner', required=True, ondelete='cascade', index=True)
    balance_token = fields.Float(default=0.0, digits=(18, 4))
    token_expiry_policy = fields.Json()

    _sql_constraints = [
        ('uniq_partner_wallet', 'unique(partner_id)', 'A wallet already exists for this member.')
    ]

class MlWalletTxn(models.Model):
    _name = 'ml.wallet.txn'
    _description = 'Wallet Transactions'
    _order = 'create_date desc'

    partner_id = fields.Many2one('res.partner', required=True, index=True)
    type = fields.Selection([
        ('topup', 'Top-up'),
        ('spend', 'Spend'),
        ('refund', 'Refund'),
        ('adjust', 'Adjust'),
    ], required=True)
    amount_token = fields.Float(required=True, digits=(18,4))
    amount_thb = fields.Float(digits=(18,2))
    ref_id = fields.Char()
    meta = fields.Json()

    @api.model
    def wallet_adjust(self, partner_id, delta_token, reason=''):
        wallet = self.env['ml.wallet'].sudo().search([('partner_id','=',partner_id)], limit=1)
        if not wallet:
            wallet = self.env['ml.wallet'].sudo().create({'partner_id': partner_id})
        new_bal = wallet.balance_token + float(delta_token)
        if new_bal < -1e-9:
            raise ValidationError(_('Insufficient token balance after adjustment.'))
        wallet.sudo().write({'balance_token': new_bal})
        self.sudo().create({
            'partner_id': partner_id,
            'type': 'adjust',
            'amount_token': delta_token,
            'meta': {'reason': reason},
        })
        return new_bal
