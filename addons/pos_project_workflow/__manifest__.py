{
    "name": "POS Project Workflow",
    "summary": "Create daily Project and Tasks from POS orders with Kanban stages",
    "version": "0.0.1",
    "author": "ChatGPT",
    "license": "LGPL-3",
    "category": "Point of Sale",
    "depends": ["point_of_sale", "project", "mail", "bus"],
    "data": [
        "security/ir.model.access.csv",
        "data/project_stages.xml",
        "views/project_task_views.xml",
        "views/menu.xml",
        "views/tracking_templates.xml"
    ],
    "assets": {
        "point_of_sale.assets": [
            "pos_project_workflow/static/src/js/pos_done_notify.js",
            "pos_project_workflow/static/src/xml/receipt_qr.xml"
        ],
    },
    "application": False,
}