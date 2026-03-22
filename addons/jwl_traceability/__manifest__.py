# -*- coding: utf-8 -*-
{
    'name': 'Jewelry Manufacturing Traceability',
    'version': '19.0.1.0.0',
    'category': 'Manufacturing',
    'summary': 'Jewelry traceability with multi-source scrap provenance and Winter blockchain anchoring',
    'description': """
Jewelry Manufacturing Traceability
===================================
This module provides comprehensive traceability for jewelry manufacturing with:
- Multi-source scrap provenance tracking
- Winter (Cardano) blockchain anchoring via outbox pattern
- Compliance backbone enforcement (Material Declaration, Melting, Serialization, Assay, Custody Transfer, Sale)
- Custom Assay/Hallmark management (no Quality module dependency)
- Flexible routing with locked compliance steps
- Outbox-based async blockchain integration
    """,
    'author': 'Your Company',
    'website': 'https://www.yourcompany.com',
    'depends': [
        'base',
        'stock',
        'mrp',
        'mail',
        'website',  # For public traceability pages
    ],
    'external_dependencies': {
        'python': ['requests'],
    },
    'data': [
        'security/jwl_traceability_security.xml',
        'security/ir.model.access.csv',
        'data/jwl_sequence_data.xml',
        'data/jwl_routing_data.xml',
        'data/ir_cron_data.xml',
        'views/jwl_winter_config_views.xml',
        'views/jwl_routing_template_views.xml',
        'views/jwl_trace_scrap_origin_views.xml',
        'views/jwl_trace_asset_views.xml',
        'views/jwl_assay_report_views.xml',
        'views/jwl_trace_event_views.xml',
        'views/stock_lot_views.xml',
        'views/mrp_workorder_views.xml',
        'views/mrp_production_views.xml',
        'views/stock_picking_views.xml',
        'views/product_views.xml',
        'views/dashboard_views.xml',
        'views/jwl_traceability_menus.xml',
        'wizards/jwl_link_scrap_origins_views.xml',
        'views/website_traceability_templates.xml',
    ],
    'demo': [
        'demo/jwl_traceability_demo_data.xml',
    ],
    'installable': True,
    'application': True,
    'auto_install': False,
    'license': 'LGPL-3',
    'pre_init_hook': 'pre_init_hook',
    'post_init_hook': 'post_init_hook',
}

