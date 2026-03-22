# -*- coding: utf-8 -*-

from . import jwl_trace_asset
from . import jwl_trace_scrap_origin
from . import jwl_trace_event
from . import jwl_routing_template
from . import jwl_assay_report
from . import jwl_winter_config
from . import jwl_workorder_attribute
from . import jwl_mo_attribute
from . import stock_lot
from . import mrp_workorder
from . import mrp_production
from . import stock_picking
from . import product

# Conditional import for account.move extension
try:
    from . import account_move
except ImportError:
    pass

