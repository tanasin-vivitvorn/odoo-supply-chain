from odoo import api, fields, models

class MlLoyaltyLedger(models.Model):
    _name = 'ml.loyalty.ledger'
    _description = 'Loyalty Points Ledger'
    _order = 'create_date desc'

    partner_id = fields.Many2one('res.partner', required=True, index=True)
    direction = fields.Selection([
        ('earn', 'Earn'),
        ('redeem', 'Redeem'),
        ('adjust', 'Adjust'),
        ('expire', 'Expire')
    ], required=True)
    points = fields.Integer(required=True)
    related_ref = fields.Reference(selection=[('pos.order','POS Order')], string='Related Document')
    expiry_at = fields.Datetime()

    @api.model
    def get_points_balance(self, partner_id):
        domain = [('partner_id', '=', partner_id)]
        rows = self.sudo().read_group(domain, ['points', 'direction'], ['direction'])
        bal = 0
        for r in rows:
            if r['direction'] in ('earn', 'adjust'):
                bal += r['points']
            elif r['direction'] in ('redeem', 'expire'):
                bal -= r['points']
        return max(bal, 0)

class PosPaymentMethod(models.Model):
    _inherit = 'pos.payment.method'

    is_token_method = fields.Boolean(string='Token Wallet Method', default=False,
                                     help='If true, paying with this method will spend member token balance via backend rules.')

class PosOrder(models.Model):
    _inherit = 'pos.order'

    ml_points_earned = fields.Integer(default=0)
    ml_points_redeemed = fields.Integer(default=0)

    def _ml_get_earn_points_for_amount(self, amount_thb):
        # Simple rule: 100 THB = 1 point (can be replaced with settings model)
        base = 100.0
        if amount_thb <= 0:
            return 0
        return int(amount_thb // base)

    def _ml_spend_token_if_needed(self):
        for order in self:
            token_pmts = order.payment_ids.filtered(lambda p: p.payment_method_id.is_token_method)
            if not token_pmts:
                continue
            partner = order.partner_id
            if not partner:
                continue
            total_token_thb = sum(token_pmts.mapped('amount'))
            # exchange rate 1 THB = 1 token (placeholder) — replace with settings later
            token_need = total_token_thb
            wallet = self.env['ml.wallet'].sudo().search([('partner_id','=',partner.id)], limit=1)
            if not wallet:
                wallet = self.env['ml.wallet'].sudo().create({'partner_id': partner.id})
            if wallet.balance_token + 1e-9 < token_need:
                # raise to abort posting
                from odoo.exceptions import ValidationError
                raise ValidationError(f'Token balance not enough. Need {token_need}, has {wallet.balance_token}.')
            wallet.balance_token -= token_need
            wallet.sudo().write({'balance_token': wallet.balance_token})
            self.env['ml.wallet.txn'].sudo().create({
                'partner_id': partner.id,
                'type': 'spend',
                'amount_token': token_need,
                'amount_thb': total_token_thb,
                'ref_id': order.name,
                'meta': {'pos_order_id': order.id},
            })

    def _ml_apply_loyalty(self):
        for order in self:
            partner = order.partner_id
            if not partner:
                continue
            # Earn (simple rule) on total with tax, excluding redeem discount
            earn_points = order._ml_get_earn_points_for_amount(order.amount_total)
            if earn_points > 0:
                self.env['ml.loyalty.ledger'].sudo().create({
                    'partner_id': partner.id,
                    'direction': 'earn',
                    'points': earn_points,
                    'related_ref': f'pos.order,{order.id}',
                })
                order.sudo().write({'ml_points_earned': earn_points})

    def action_pos_order_paid(self):
        res = super().action_pos_order_paid()
        # Spend token (if used)
        self._ml_spend_token_if_needed()
        # Earn points
        self._ml_apply_loyalty()
        return res
