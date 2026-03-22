# -*- coding: utf-8 -*-
"""
Demo data creation hook for jewelry traceability module
Creates mock traceability data for UI testing without blockchain connection
"""

from odoo import api, SUPERUSER_ID


def post_init_hook(cr, registry):
    """Create demo traceability data after module installation"""
    env = api.Environment(cr, SUPERUSER_ID, {})

    # Create finished jewelry products
    gold_ring_tmpl = env['product.template'].create({
        'name': '18K Gold Ring - Classic Design',
        'type': 'product',
        'list_price': 15000.0,
        'sale_ok': True,
        'purchase_ok': False,
        'website_published': True,
    })
    gold_ring = gold_ring_tmpl.product_variant_ids[0]

    silver_bracelet_tmpl = env['product.template'].create({
        'name': '925 Silver Bracelet - Elegant',
        'type': 'product',
        'list_price': 8500.0,
        'sale_ok': True,
        'purchase_ok': False,
        'website_published': True,
    })
    silver_bracelet = silver_bracelet_tmpl.product_variant_ids[0]

    platinum_necklace_tmpl = env['product.template'].create({
        'name': 'Platinum Necklace - Premium Collection',
        'type': 'product',
        'list_price': 45000.0,
        'sale_ok': True,
        'purchase_ok': False,
        'website_published': True,
    })
    platinum_necklace = platinum_necklace_tmpl.product_variant_ids[0]

    # Create scrap material products
    gold_scrap_tmpl = env['product.template'].create({
        'name': 'Gold Scrap Material',
        'type': 'product',
        'sale_ok': False,
        'purchase_ok': True,
        'website_published': False,
    })
    gold_scrap = gold_scrap_tmpl.product_variant_ids[0]

    silver_scrap_tmpl = env['product.template'].create({
        'name': 'Silver Scrap Material',
        'type': 'product',
        'sale_ok': False,
        'purchase_ok': True,
        'website_published': False,
    })
    silver_scrap = silver_scrap_tmpl.product_variant_ids[0]

    platinum_scrap_tmpl = env['product.template'].create({
        'name': 'Platinum Scrap Material',
        'type': 'product',
        'sale_ok': False,
        'purchase_ok': True,
        'website_published': False,
    })
    platinum_scrap = platinum_scrap_tmpl.product_variant_ids[0]

    # Create scrap lots
    scrap_gold_lot = env['stock.lot'].create({
        'name': 'SCRAP-GOLD-001',
        'product_id': gold_scrap.id,
        'is_jewelry_scrap': True,
        'lot_weight_grams': 25.5,
        'origin_complete': True,
    })

    scrap_silver_lot = env['stock.lot'].create({
        'name': 'SCRAP-SILVER-001',
        'product_id': silver_scrap.id,
        'is_jewelry_scrap': True,
        'lot_weight_grams': 18.2,
        'origin_complete': True,
    })

    scrap_platinum_lot = env['stock.lot'].create({
        'name': 'SCRAP-PLATINUM-001',
        'product_id': platinum_scrap.id,
        'is_jewelry_scrap': True,
        'lot_weight_grams': 12.8,
        'origin_complete': True,
    })

    # Create scrap origins
    env['jwl.trace.scrap_origin'].create({
        'lot_id': scrap_gold_lot.id,
        'origin_type': 'supplier',
        'reference_text': 'Supplier: Gold Refinery Co. Ltd.',
        'contributed_weight_grams': 25.5,
    })

    env['jwl.trace.scrap_origin'].create({
        'lot_id': scrap_silver_lot.id,
        'origin_type': 'recycled',
        'reference_text': 'Recycled from customer returns',
        'contributed_weight_grams': 18.2,
    })

    env['jwl.trace.scrap_origin'].create({
        'lot_id': scrap_platinum_lot.id,
        'origin_type': 'supplier',
        'reference_text': 'Supplier: Platinum Metals Inc.',
        'contributed_weight_grams': 12.8,
    })

    # Create finished lots
    ring_lot = env['stock.lot'].create({
        'name': 'RING-2024-001',
        'product_id': gold_ring.id,
        'is_jewelry_scrap': False,
    })

    bracelet_lot = env['stock.lot'].create({
        'name': 'BRACELET-2024-001',
        'product_id': silver_bracelet.id,
        'is_jewelry_scrap': False,
    })

    necklace_lot = env['stock.lot'].create({
        'name': 'NECKLACE-2024-001',
        'product_id': platinum_necklace.id,
        'is_jewelry_scrap': False,
    })

    # Create trace assets
    ring_asset = env['jwl.trace.asset'].create({
        'piece_serial': 'RING-2024-001',
        'product_id': gold_ring.id,
        'lot_id': ring_lot.id,
        'token_name': 'RING2024001',
        'token_ref': 'winter_token_ref_ring_001',
        'input_scrap_lot_ids': [(6, 0, [scrap_gold_lot.id])],
    })

    bracelet_asset = env['jwl.trace.asset'].create({
        'piece_serial': 'BRACELET-2024-001',
        'product_id': silver_bracelet.id,
        'lot_id': bracelet_lot.id,
        'token_name': 'BRACELET2024001',
        'token_ref': 'winter_token_ref_bracelet_001',
        'input_scrap_lot_ids': [(6, 0, [scrap_silver_lot.id])],
    })

    necklace_asset = env['jwl.trace.asset'].create({
        'piece_serial': 'NECKLACE-2024-001',
        'product_id': platinum_necklace.id,
        'lot_id': necklace_lot.id,
        'token_name': 'NECKLACE2024001',
        'token_ref': 'winter_token_ref_necklace_001',
        'input_scrap_lot_ids': [(6, 0, [scrap_platinum_lot.id])],
    })

    # Create assay reports
    env['jwl.assay.report'].create({
        'report_number': 'ASR/2024/0001',
        'piece_asset_id': ring_asset.id,
        'status': 'passed',
        'assay_date': '2024-01-15',
        'hallmark_code': '18K',
        'purity_result': 'Gold content: 75% (18K), Remaining: 25% alloy',
    })

    env['jwl.assay.report'].create({
        'report_number': 'ASR/2024/0002',
        'piece_asset_id': bracelet_asset.id,
        'status': 'passed',
        'assay_date': '2024-01-20',
        'hallmark_code': '925',
        'purity_result': 'Silver content: 92.5%, Remaining: 7.5% alloy',
    })

    env['jwl.assay.report'].create({
        'report_number': 'ASR/2024/0003',
        'piece_asset_id': necklace_asset.id,
        'status': 'passed',
        'assay_date': '2024-01-25',
        'hallmark_code': 'PT950',
        'purity_result': 'Platinum content: 95%, Remaining: 5% alloy',
    })

    # Create trace events (mock blockchain events)
    env['jwl.trace.event'].create({
        'event_type': 'OBJECT',
        'asset_id': ring_asset.id,
        'state': 'committed',
        'payload_json': (
            '{"name":"RING-2024-001","version":"1.0",'
            '"creationDate":"2024-01-15T10:30:00Z","eventType":"OBJECT",'
            '"eventId":"OBJ-RING-001","outputItems":'
            '[{"commodityRef":"winter_token_ref_ring_001","quantity":1,"unit":"piece"}]}'
        ),
    })

    env['jwl.trace.event'].create({
        'event_type': 'OBJECT',
        'asset_id': bracelet_asset.id,
        'state': 'committed',
        'payload_json': (
            '{"name":"BRACELET-2024-001","version":"1.0",'
            '"creationDate":"2024-01-20T14:15:00Z","eventType":"OBJECT",'
            '"eventId":"OBJ-BRACELET-001","outputItems":'
            '[{"commodityRef":"winter_token_ref_bracelet_001","quantity":1,"unit":"piece"}]}'
        ),
    })

    env['jwl.trace.event'].create({
        'event_type': 'OBJECT',
        'asset_id': necklace_asset.id,
        'state': 'committed',
        'payload_json': (
            '{"name":"NECKLACE-2024-001","version":"1.0",'
            '"creationDate":"2024-01-25T09:45:00Z","eventType":"OBJECT",'
            '"eventId":"OBJ-NECKLACE-001","outputItems":'
            '[{"commodityRef":"winter_token_ref_necklace_001","quantity":1,"unit":"piece"}]}'
        ),
    })

    # Trigger recompute by writing to related fields
    # This will automatically compute provenance_status, chain_status, compliance_status
    ring_asset.write({'input_scrap_lot_ids': [(6, 0, [scrap_gold_lot.id])]})
    bracelet_asset.write({'input_scrap_lot_ids': [(6, 0, [scrap_silver_lot.id])]})
    necklace_asset.write({'input_scrap_lot_ids': [(6, 0, [scrap_platinum_lot.id])]})
