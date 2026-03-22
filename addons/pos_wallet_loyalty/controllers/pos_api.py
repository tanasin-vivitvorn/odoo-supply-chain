from odoo import http
from odoo.http import request

class PosWalletLoyaltyApi(http.Controller):

    @http.route(['/pos_wallet_loyalty/member_by_phone'], type='json', auth='user', methods=['POST'])
    def member_by_phone(self, phone):
        partner = request.env['res.partner'].sudo().search([('phone', '=ilike', phone)], limit=1)
        if not partner:
            return {'found': False}
        wallet = request.env['ml.wallet'].sudo().search([('partner_id','=',partner.id)], limit=1)
        points = request.env['ml.loyalty.ledger'].sudo().get_points_balance(partner.id)
        return {
            'found': True,
            'partner': {'id': partner.id, 'name': partner.name, 'phone': partner.phone, 'email': partner.email},
            'wallet': {'balance_token': wallet.balance_token if wallet else 0.0},
            'points': points,
        }

    # Placeholders for line redeem preview/confirm endpoints
    @http.route(['/pos_wallet_loyalty/line_redeem_preview'], type='json', auth='user', methods=['POST'])
    def line_redeem_preview(self, partner_id, product_id, qty=1):
        RewardMap = request.env['ml.reward.item.map'].sudo()
        m = RewardMap.search([('product_id','=',int(product_id)), ('active','=',True)], limit=1)
        if not m:
            return {'eligible': False, 'reason': 'No reward mapping for product.'}
        points_needed = (m.points_cost_override or m.reward_id.points_cost) * int(qty)
        points_bal = request.env['ml.loyalty.ledger'].sudo().get_points_balance(int(partner_id))
        return {
            'eligible': points_bal >= points_needed,
            'points_needed': points_needed,
            'points_balance': points_bal,
        }
