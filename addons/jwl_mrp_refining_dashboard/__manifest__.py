{
    "name": "MRP Silver Refining Dashboard",
    "version": "1.0.0",
    "depends": ["mrp", "web"],
    
    "data": [
        "security/ir.model.access.csv",
        "views/winter_anchor_views.xml",
        "views/mrp_production_views.xml",
        "views/dashboard_menu.xml",
    ],
    "demo": [
        "demo/mrp_demo.xml",
        "demo/winter_anchor_demo.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "jwl_mrp_refining_dashboard/static/src/dashboard/refining_dashboard.js",
            "jwl_mrp_refining_dashboard/static/src/dashboard/refining_dashboard.xml",
            "jwl_mrp_refining_dashboard/static/src/dashboard/refining_dashboard.scss",
        ],
    },
    "application": False,
}