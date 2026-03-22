# -*- coding: utf-8 -*-
{
    'name':     'Supply Chain Marketplace',
    'version':  '19.0.2.1.0',
    'summary':  'Full marketplace with vendor storefronts, reviews, chat, flash sales and blockchain traceability',
    'author':   'Palmyra',
    'category': 'eCommerce',
    'depends':  [
        'website_sale',
        'supply_chain_blockchain',
        'sale_management',
        'stock',
    ],
    'data': [
        'security/ir.model.access.csv',
        'security/marketplace_security.xml',
        'data/marketplace_data.xml',
        'views/vendor_views.xml',
        'views/marketplace_product_views.xml',
        'views/sale_order_views.xml',
        'views/website_templates.xml',
        'views/marketplace_menu.xml',
    ],
    'assets': {
        'web.assets_frontend': [
            'https://fonts.googleapis.com/css2?family=Cormorant+Garamond:ital,wght@0,400;0,600;1,400&family=DM+Sans:wght@300;400;500;600&display=swap',
            'supply_chain_marketplace/static/src/css/marketplace.css',
            'supply_chain_marketplace/static/src/css/product_detail.css',
            'supply_chain_marketplace/static/src/js/traceability.js',
            'supply_chain_marketplace/static/src/js/product_detail.js',
        ],
    },
    'installable': True,
    'application':  False,
    'auto_install': False,
    'license': 'LGPL-3',
}
