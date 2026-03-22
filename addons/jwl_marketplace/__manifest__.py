# -*- coding: utf-8 -*-
{
    'name': 'JWL Marketplace',
    'version': '19.0.1.0.0',
    'category': 'Website/eCommerce',
    'summary': 'Marketplace MVP - Single Vendor Checkout',
    'description': """
JWL Marketplace - Phase 1
==========================
This module transforms standard eCommerce (website_sale) into a marketplace MVP with:

Phase 1 Features:
- Single-vendor checkout enforcement (cart can only contain products from one vendor)
- Vendor management with approval workflow
- Vendor product management (vendors can only manage their own products)
- Vendor order visibility (vendors see only their orders)
- Commission tracking
- Vendor store pages on website
- Admin approval system

Key Rules:
- NO multi-vendor checkout in Phase 1
- Vendors can manage only their own products/offers
- Vendors can see only their own orders
- Admin approves vendors and can see all data

The design is extensible for Phase 2 where orders may be split into vendor sub-orders.
    """,
    'author': 'Your Company',
    'website': 'https://www.yourcompany.com',
    'depends': [
        'base',
        'sale',
        'website_sale',
        'product',
        'website',
    ],
    'data': [
        'security/jwl_marketplace_security.xml',
        'security/ir.model.access.csv',
        'data/res_config_settings_data.xml',
        'views/res_config_settings_views.xml',
        'views/vendor_views.xml',
        'views/product_views.xml',
        'views/sale_order_views.xml',
        'views/commission_views.xml',
        'views/menus.xml',
        'views/templates.xml',
    ],
    'demo': [],
    'installable': True,
    'application': True,
    'auto_install': False,
    'license': 'LGPL-3',
}

