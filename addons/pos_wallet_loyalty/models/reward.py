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
