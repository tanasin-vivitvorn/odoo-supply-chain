{
    "name": "POS Wallet & Loyalty",
    "summary": "Token wallet payments and point-based loyalty for POS with member lookup by phone and per-line redeem",
    "version": "0.0.1",
    "category": "Point of Sale",
    "author": "Mongkol Laundry",
    "website": "https://example.com",
    "license": "LGPL-3",
    "depends": ["point_of_sale", "contacts", "base"],
    "data": [
        "security/ir.model.access.csv",
        "views/wallet_views.xml",
        "views/loyalty_views.xml",
        "views/reward_views.xml",
        "views/menu.xml"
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
