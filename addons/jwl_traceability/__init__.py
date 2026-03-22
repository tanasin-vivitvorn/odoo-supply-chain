# -*- coding: utf-8 -*-

from odoo import api, SUPERUSER_ID
from odoo.tools import sql


def pre_init_hook(env):
    """Create qty_producing column if it doesn't exist.
    
    This is needed because we override the computed field qty_producing
    from mrp.workorder to make it a stored field.
    """
    cr = env.cr
    if not sql.column_exists(cr, 'mrp_workorder', 'qty_producing'):
        # Use numeric type with precision, Odoo will adjust precision during upgrade if needed
        # For now use double precision as a safe default
        cr.execute("""
            ALTER TABLE mrp_workorder 
            ADD COLUMN qty_producing double precision DEFAULT 0.0;
        """)
        cr.execute("COMMENT ON COLUMN mrp_workorder.qty_producing IS 'Currently Produced Quantity'")


from . import models
from . import services
from . import wizards
from . import controllers

