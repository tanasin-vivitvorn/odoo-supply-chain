# -*- coding: utf-8 -*-
{
    'name': 'Supply Chain Blockchain Traceability',
    'version': '19.0.1.1.0',
    'category': 'Inventory/Supply Chain',
    'summary': 'Anchor supply chain events on Cardano via Winter Protocol + IPFS',
    'description': """
        Extends Odoo 19 supply chain modules to write tamper-proof traceability
        events to the Cardano blockchain using Winter Protocol and Pinata IPFS.

        Triggers:
        - Purchase Order confirmed    → Minting event
        - Goods Receipt validated     → Minting event
        - Sales Order confirmed       → Recreation event
        - Delivery dispatched         → Recreation event
        - Invoice posted              → Recreation event
        - Invoice paid                → Spending event
        - Manufacturing complete      → Recreation event

        Each event: Odoo record → JSON payload → Pinata IPFS → Cardano metadata tx
    """,
    'author': 'Your Company',
    'depends': [
        'stock',
        'purchase',
        'mrp',
        'sale_management',
        'account',
    ],
    'data': [
        'security/ir.model.access.csv',
        'data/automated_actions.xml',
        'views/blockchain_event_views.xml',
        'views/mrp_workorder_views.xml',
        'views/purchase_order_views.xml',
        'views/sale_order_views.xml',
        'views/stock_picking_views.xml',
        'views/account_move_views.xml',
        'views/menu_views.xml',
    ],
    'installable': True,
    'application': False,
    'auto_install': False,
    'license': 'LGPL-3',
}
