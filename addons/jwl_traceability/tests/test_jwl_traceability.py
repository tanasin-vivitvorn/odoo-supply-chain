# -*- coding: utf-8 -*-

from odoo.tests.common import TransactionCase
from odoo.exceptions import ValidationError


class TestJwlTraceability(TransactionCase):

    def setUp(self):
        super().setUp()
        self.Product = self.env['product.product']
        self.StockLot = self.env['stock.lot']
        self.JwlTraceAsset = self.env['jwl.trace.asset']
        self.JwlTraceScrapOrigin = self.env['jwl.trace.scrap_origin']
        self.JwlAssayReport = self.env['jwl.assay.report']
        
        # Create test product
        self.product = self.Product.create({
            'name': 'Test Jewelry Piece',
            'type': 'product',
            'tracking': 'lot',
        })
        
        # Create test scrap lot
        self.scrap_lot = self.StockLot.create({
            'name': 'SCRAP-001',
            'product_id': self.product.id,
            'is_jewelry_scrap': True,
            'lot_weight_grams': 10.0,
        })

    def test_scrap_origin_completeness(self):
        """Test scrap origin completeness validation"""
        # Create origin line
        origin = self.JwlTraceScrapOrigin.create({
            'scrap_lot_id': self.scrap_lot.id,
            'origin_type': 'external',
            'reference_text': 'EXT-001',
            'contributed_weight_grams': 10.0,
        })
        
        self.scrap_lot._compute_origin_complete()
        self.assertTrue(self.scrap_lot.origin_complete)

    def test_token_name_length_validation(self):
        """Test token name length validation"""
        asset = self.JwlTraceAsset.create({
            'piece_serial': 'TEST-001',
            'product_id': self.product.id,
            'lot_id': self.scrap_lot.id,
            'token_name': 'A' * 33,  # 33 bytes
        })
        
        with self.assertRaises(ValidationError):
            asset._check_token_name_length()

    def test_assay_doc_required(self):
        """Test assay report requires document if configured"""
        self.env['ir.config_parameter'].sudo().set_param(
            'jwl_traceability.assay_doc_required', 'True'
        )
        
        asset = self.JwlTraceAsset.create({
            'piece_serial': 'TEST-002',
            'product_id': self.product.id,
            'lot_id': self.scrap_lot.id,
        })
        
        assay = self.JwlAssayReport.create({
            'report_number': 'ASSAY-001',
            'piece_asset_id': asset.id,
            'status': 'draft',
        })
        
        with self.assertRaises(ValidationError):
            assay.write({'status': 'passed'})

