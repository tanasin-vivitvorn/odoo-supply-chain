# -*- coding: utf-8 -*-
{
    "name": "Refining Dashboard Mock UI",
    "version": "1.0.0",
    "category": "Manufacturing",
    "summary": "Static mock dashboard UI for refining process",
    "depends": ["web", "mrp"],
    "data": [
        "views/dashboard_menu.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "jwl_refining_dashboard/static/src/js/dashboard_mock.js",
            "jwl_refining_dashboard/static/src/xml/dashboard_mock.xml",
            "jwl_refining_dashboard/static/src/scss/dashboard_mock.scss",
        ],
    },
    "installable": True,
    "application": False,
}
