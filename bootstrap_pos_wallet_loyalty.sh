#!/usr/bin/env bash
set -euo pipefail

# Base dir (you can override with FIRST ARG) — create inside current working dir by default
BASE_DIR=${1:-$(pwd)}
ADDONS_DIR="$BASE_DIR/addons"
MODULE_NAME="pos_wallet_loyalty"
MOD_DIR="$ADDONS_DIR/$MODULE_NAME"

mkdir -p "$MOD_DIR" \
  "$MOD_DIR/models" \
  "$MOD_DIR/controllers" \
  "$MOD_DIR/security" \
  "$MOD_DIR/views" \
  "$MOD_DIR/data" \
  "$MOD_DIR/static/src/js" \
  "$MOD_DIR/static/src/xml" \
  "$MOD_DIR/static/description"

###############################
# __init__.py
###############################
cat > "$MOD_DIR/__init__.py" <<'PY'
from . import models
from . import controllers
PY

###############################
# __manifest__.py (Odoo 16+)
###############################
cat > "$MOD_DIR/__manifest__.py" <<'PY'
{
    "name": "POS Wallet & Loyalty",
    "summary": "Token wallet payments and point-based loyalty for POS with member lookup by phone and per-line redeem",
    "version": "16.0.1.0.0",
    "category": "Point of Sale",
    "author": "Mongkol Laundry",
    "website": "https://example.com",
    "license": "LGPL-3",
    "depends": ["point_of_sale", "contacts", "base"],
    "data": [
        "security/ir.model.access.csv",
        "views/menu.xml",
        "views/wallet_views.xml",
        "views/loyalty_views.xml",
        "views/reward_views.xml",
        "views/pos_views.xml"
    ],
    "assets": {
        "point_of_sale.assets": [
            "pos_wallet_loyalty/static/src/js/pos_wallet_loyalty.js",
            "pos_wallet_loyalty/static/src/xml/pos_wallet_loyalty.xml"
        ]
    },
    "installable": True,
    "application": False,
}
PY

###############################
# models/__init__.py
###############################
cat > "$MOD_DIR/models/__init__.py" <<'PY'
from . import wallet
from . import loyalty
from . import reward
from . import pos_patch
PY

###############################
# models/wallet.py
###############################
cat > "$MOD_DIR/models/wallet.py" <<'PY'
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
PY

###############################
# models/loyalty.py
###############################
cat > "$MOD_DIR/models/loyalty.py" <<'PY'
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
PY

###############################
# models/reward.py
###############################
cat > "$MOD_DIR/models/reward.py" <<'PY'
from odoo import api, fields, models

class MlReward(models.Model):
    _name = 'ml.reward'
    _description = 'Reward Catalog'

    name = fields.Char(required=True)
    code = fields.Char(required=True, index=True)
    points_cost = fields.Integer(required=True, default=10)
    active = fields.Boolean(default=True)
    product_id = fields.Many2one('product.product', help='Optional product linked to the reward (e.g. Wash&Dry L)')

class MlRewardItemMap(models.Model):
    _name = 'ml.reward.item.map'
    _description = 'Map SKU/Product to Reward Rules'

    product_id = fields.Many2one('product.product', required=True)
    reward_id = fields.Many2one('ml.reward')
    points_cost_override = fields.Integer()
    active = fields.Boolean(default=True)
PY

###############################
# models/pos_patch.py (placeholders for future per-line redeem)
###############################
cat > "$MOD_DIR/models/pos_patch.py" <<'PY'
from odoo import api, fields, models

class PosOrderLine(models.Model):
    _inherit = 'pos.order.line'

    ml_redeem_points = fields.Integer(default=0)
    ml_redeemed = fields.Boolean(default=False)
PY

###############################
# controllers/__init__.py
###############################
cat > "$MOD_DIR/controllers/__init__.py" <<'PY'
from . import pos_api
PY

###############################
# controllers/pos_api.py
###############################
cat > "$MOD_DIR/controllers/pos_api.py" <<'PY'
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
PY

###############################
# security/ir.model.access.csv
###############################
cat > "$MOD_DIR/security/ir.model.access.csv" <<'CSV'
id,name,model_id:id,group_id:id,perm_read,perm_write,perm_create,perm_unlink
access_ml_wallet,access_ml_wallet,model_ml_wallet,base.group_user,1,1,1,1
access_ml_wallet_txn,access_ml_wallet_txn,model_ml_wallet_txn,base.group_user,1,0,0,0
access_ml_loyalty_ledger,access_ml_loyalty_ledger,model_ml_loyalty_ledger,base.group_user,1,1,1,0
access_ml_reward,access_ml_reward,model_ml_reward,base.group_user,1,1,1,1
access_ml_reward_item_map,access_ml_reward_item_map,model_ml_reward_item_map,base.group_user,1,1,1,1
CSV

###############################
# views/menu.xml
###############################
cat > "$MOD_DIR/views/menu.xml" <<'XML'
<odoo>
  <menuitem id="menu_ml_root" name="Wallet &amp; Loyalty" sequence="10"/>
  <menuitem id="menu_ml_wallet" name="Wallets" parent="menu_ml_root" action="action_ml_wallets"/>
  <menuitem id="menu_ml_loyalty" name="Loyalty Ledger" parent="menu_ml_root" action="action_ml_loyalty"/>
  <menuitem id="menu_ml_reward" name="Rewards" parent="menu_ml_root" action="action_ml_reward"/>
</odoo>
XML

###############################
# views/wallet_views.xml
###############################
cat > "$MOD_DIR/views/wallet_views.xml" <<'XML'
<odoo>
  <record id="view_ml_wallet_tree" model="ir.ui.view">
    <field name="name">ml.wallet.tree</field>
    <field name="model">ml.wallet</field>
    <field name="arch" type="xml">
      <tree>
        <field name="partner_id"/>
        <field name="balance_token"/>
        <field name="write_date"/>
      </tree>
    </field>
  </record>

  <record id="view_ml_wallet_form" model="ir.ui.view">
    <field name="name">ml.wallet.form</field>
    <field name="model">ml.wallet</field>
    <field name="arch" type="xml">
      <form string="Wallet">
        <sheet>
          <group>
            <field name="partner_id"/>
            <field name="balance_token"/>
            <field name="token_expiry_policy" widget="json"/>
          </group>
        </sheet>
      </form>
    </field>
  </record>

  <record id="action_ml_wallets" model="ir.actions.act_window">
    <field name="name">Wallets</field>
    <field name="res_model">ml.wallet</field>
    <field name="view_mode">tree,form</field>
  </record>
</odoo>
XML

###############################
# views/loyalty_views.xml
###############################
cat > "$MOD_DIR/views/loyalty_views.xml" <<'XML'
<odoo>
  <record id="view_ml_loyalty_tree" model="ir.ui.view">
    <field name="name">ml.loyalty.ledger.tree</field>
    <field name="model">ml.loyalty.ledger</field>
    <field name="arch" type="xml">
      <tree>
        <field name="partner_id"/>
        <field name="direction"/>
        <field name="points"/>
        <field name="related_ref"/>
        <field name="expiry_at"/>
        <field name="create_date"/>
      </tree>
    </field>
  </record>

  <record id="view_ml_loyalty_form" model="ir.ui.view">
    <field name="name">ml.loyalty.ledger.form</field>
    <field name="model">ml.loyalty.ledger</field>
    <field name="arch" type="xml">
      <form string="Loyalty Ledger">
        <sheet>
          <group>
            <field name="partner_id"/>
            <field name="direction"/>
            <field name="points"/>
            <field name="related_ref"/>
            <field name="expiry_at"/>
          </group>
        </sheet>
      </form>
    </field>
  </record>

  <record id="action_ml_loyalty" model="ir.actions.act_window">
    <field name="name">Loyalty Ledger</field>
    <field name="res_model">ml.loyalty.ledger</field>
    <field name="view_mode">tree,form</field>
  </record>
</odoo>
XML

###############################
# views/reward_views.xml
###############################
cat > "$MOD_DIR/views/reward_views.xml" <<'XML'
<odoo>
  <record id="view_ml_reward_tree" model="ir.ui.view">
    <field name="name">ml.reward.tree</field>
    <field name="model">ml.reward</field>
    <field name="arch" type="xml">
      <tree>
        <field name="name"/>
        <field name="code"/>
        <field name="points_cost"/>
        <field name="product_id"/>
        <field name="active"/>
      </tree>
    </field>
  </record>

  <record id="view_ml_reward_form" model="ir.ui.view">
    <field name="name">ml.reward.form</field>
    <field name="model">ml.reward</field>
    <field name="arch" type="xml">
      <form string="Reward">
        <sheet>
          <group>
            <field name="name"/>
            <field name="code"/>
            <field name="points_cost"/>
            <field name="product_id"/>
            <field name="active"/>
          </group>
        </sheet>
      </form>
    </field>
  </record>

  <record id="view_ml_reward_map_tree" model="ir.ui.view">
    <field name="name">ml.reward.item.map.tree</field>
    <field name="model">ml.reward.item.map</field>
    <field name="arch" type="xml">
      <tree>
        <field name="product_id"/>
        <field name="reward_id"/>
        <field name="points_cost_override"/>
        <field name="active"/>
      </tree>
    </field>
  </record>

  <record id="view_ml_reward_map_form" model="ir.ui.view">
    <field name="name">ml.reward.item.map.form</field>
    <field name="model">ml.reward.item.map</field>
    <field name="arch" type="xml">
      <form string="Reward Mapping">
        <sheet>
          <group>
            <field name="product_id"/>
            <field name="reward_id"/>
            <field name="points_cost_override"/>
            <field name="active"/>
          </group>
        </sheet>
      </form>
    </field>
  </record>

  <record id="action_ml_reward" model="ir.actions.act_window">
    <field name="name">Rewards</field>
    <field name="res_model">ml.reward</field>
    <field name="view_mode">tree,form</field>
  </record>
</odoo>
XML

###############################
# views/pos_views.xml (add flag on payment method)
###############################
cat > "$MOD_DIR/views/pos_views.xml" <<'XML'
<odoo>
  <record id="view_pos_payment_method_form_ml" model="ir.ui.view">
    <field name="name">pos.payment.method.form.ml.token</field>
    <field name="model">pos.payment.method</field>
    <field name="inherit_id" ref="point_of_sale.pos_payment_method_form"/>
    <field name="arch" type="xml">
      <xpath expr="//group" position="inside">
        <field name="is_token_method"/>
      </xpath>
    </field>
  </record>
</odoo>
XML

###############################
# static/src/js/pos_wallet_loyalty.js (very first MVP hooks)
###############################
cat > "$MOD_DIR/static/src/js/pos_wallet_loyalty.js" <<'JS'
/**
 * MVP: Add a tiny phone lookup flow & show balances in console.
 * TODO: Replace with proper UI components and buttons.
 */
odoo.define('POS_WALLET_LOYALTY.PhoneLookup', function (require) {
    'use strict';
    const { PosGlobalState, Order } = require('point_of_sale.models');
    const Registries = require('point_of_sale.Registries');
    const { Gui } = require('point_of_sale.Gui');

    const MlPosGlobalState = (PosGlobalState) => class MlPosGlobalState extends PosGlobalState {
        async _loadMlMemberByPhone(phone) {
            const result = await this.rpc({
                route: '/pos_wallet_loyalty/member_by_phone',
                params: { phone },
            });
            return result;
        }
    };
    Registries.Model.extend(PosGlobalState, MlPosGlobalState);

    const MlOrder = (Order) => class MlOrder extends Order {
        async mlAskPhoneAndLookup() {
            const { confirmed, payload } = await Gui.showPrompt('Enter member phone');
            if (!confirmed || !payload) return;
            const res = await this.pos._loadMlMemberByPhone(payload);
            if (!res || !res.found) {
                Gui.showPopup('ErrorPopup', { title: 'Member not found', body: 'No member with this phone.' });
                return;
            }
            this.set_partner(this.pos.db.get_partner_by_id(res.partner.id));
            console.log('Member balances:', res);
            Gui.showPopup('ConfirmPopup', { title: 'Balances', body: `Token: ${res.wallet.balance_token}\nPoints: ${res.points}` });
        }
    };
    Registries.Model.extend(Order, MlOrder);
});
JS

###############################
# static/src/xml/pos_wallet_loyalty.xml (placeholder)
###############################
cat > "$MOD_DIR/static/src/xml/pos_wallet_loyalty.xml" <<'XML'
<templates id="template" xml:space="preserve">
  <!-- TODO: Inject Phone input field and per-line Redeem button UI here. -->
</templates>
XML


chmod -R u+rwX,go+rX "$MOD_DIR"
echo "Module skeleton created at: $MOD_DIR"
