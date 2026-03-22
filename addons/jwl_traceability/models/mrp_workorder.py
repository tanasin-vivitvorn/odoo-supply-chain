# -*- coding: utf-8 -*-
import json
from datetime import timezone

from odoo import models, fields, api, _
from odoo.exceptions import UserError, ValidationError


class MrpWorkorder(models.Model):
    _inherit = 'mrp.workorder'

    routing_operation_id = fields.Many2one(
        'jwl.routing.operation',
        string='Routing Operation',
        help='Linked routing operation from template',
        ondelete='set null',
    )

    is_backbone_step = fields.Boolean(
        string='Is Backbone Step',
        compute='_compute_is_backbone_step',
        store=True,
    )

    scrap_lot_ids = fields.Many2many(
        'stock.lot',
        'jwl_wo_scrap_rel',
        'wo_id',
        'lot_id',
        string='Scrap Lots Used',
        help='Scrap lots consumed in this work order',
    )

    piece_asset_id = fields.Many2one(
        'jwl.trace.asset',
        string='Piece Asset',
        help='Finished piece asset created in this work order',
        ondelete='set null',
    )
    
    x_attr_line_ids = fields.One2many(
        'jwl.workorder.attribute',
        'workorder_id',
        string='Attributes',
        help='Custom attributes for this work order',
    )
    
    exposed_attributes_json = fields.Text(
        string='Exposed Attributes (JSON)',
        compute='_compute_exposed_attributes_json',
        store=False,
        help='JSON representation of exposed attributes (read-only)',
    )

    # Override qty_producing to be independent from MO quantity
    # Note: This overrides the computed field from base mrp.workorder
    # We make it stored (not computed) so it can be set independently
    # By not specifying compute/inverse, we override the parent's computed field
    qty_producing = fields.Float(
        string='Currently Produced Quantity',
        digits='Product Unit',
        default=0.0,
        store=True,
        help='Quantity being produced in this work order (independent from MO quantity)',
    )

    # Loss tracking fields
    qty_loss = fields.Float(
        string='Quantity Loss',
        compute='_compute_qty_loss',
        digits='Product Unit',
        help='Difference between expected quantity and actual quantity produced',
    )

    qty_loss_percent = fields.Float(
        string='Loss Percentage',
        compute='_compute_qty_loss',
        digits=(16, 2),
        help='Percentage loss compared to expected quantity',
    )

    def _get_previous_workorder_qty(self):
        """Get the quantity from the previous work order in sequence.
        
        Returns:
            float: Quantity produced from previous work order, or MO quantity if no previous WO
        """
        self.ensure_one()
        if not self.production_id:
            return 0.0
        
        # Get previous work orders (lower sequence, same production, done state)
        previous_wos = self.production_id.workorder_ids.filtered(
            lambda wo: wo.sequence < self.sequence and wo.state == 'done'
        ).sorted('sequence', reverse=True)
        
        if previous_wos:
            # Return the quantity produced from the most recent previous work order
            return previous_wos[0].qty_produced
        
        # If no previous work order, return MO quantity as reference
        return self.production_id.product_qty

    @api.depends('qty_producing', 'qty_produced', 'production_id.product_qty', 'sequence', 'production_id.workorder_ids.qty_produced', 'production_id.workorder_ids.sequence', 'production_id.workorder_ids.state')
    def _compute_qty_loss(self):
        """Compute quantity loss and loss percentage."""
        for wo in self:
            if not wo.production_id or not wo.product_uom_id:
                wo.qty_loss = 0.0
                wo.qty_loss_percent = 0.0
                continue
            
            # Get expected quantity (minimum of MO quantity and previous step quantity)
            expected_qty = min(wo.production_id.product_qty, wo._get_previous_workorder_qty())
            
            # Actual quantity is qty_produced if done, otherwise qty_producing
            actual_qty = wo.qty_produced if wo.state == 'done' else wo.qty_producing
            
            # Calculate loss
            loss = expected_qty - actual_qty
            wo.qty_loss = max(0.0, loss)  # Only show positive loss
            
            # Calculate percentage
            if expected_qty > 0:
                wo.qty_loss_percent = (wo.qty_loss / expected_qty) * 100.0
            else:
                wo.qty_loss_percent = 0.0

    @api.model_create_multi
    def create(self, vals_list):
        """Override create to initialize qty_producing from MO if not set."""
        # Initialize qty_producing from production if not provided
        for vals in vals_list:
            if 'qty_producing' not in vals and 'production_id' in vals:
                production = self.env['mrp.production'].browse(vals['production_id'])
                if production.exists() and production.qty_producing > 0:
                    vals['qty_producing'] = production.qty_producing
        
        return super().create(vals_list)

    @api.depends('production_id.qty_producing')
    def _compute_qty_producing(self):
        """Override to make qty_producing independent from MO quantity.
        
        Only initialize from MO if qty_producing is 0 and MO has qty_producing set.
        This allows the field to be set independently after initial creation.
        """
        # Since we made qty_producing a stored field, this compute method
        # should not be called, but we keep it for compatibility
        # If it is called, only sync if value is 0
        for workorder in self:
            if workorder.qty_producing == 0.0 and workorder.production_id.qty_producing > 0:
                workorder.qty_producing = workorder.production_id.qty_producing

    def _set_qty_producing(self):
        """Override to prevent syncing work order qty_producing back to MO.
        
        Work order quantity is now independent from MO quantity.
        """
        # Do nothing - don't sync back to production
        pass

    @api.constrains('qty_producing', 'qty_produced')
    def _check_qty_not_exceed_limits(self):
        """Validate that work order quantity does not exceed MO quantity or previous step quantity."""
        for wo in self:
            if not wo.production_id or not wo.product_uom_id:
                continue
            
            # Check against MO quantity
            mo_qty = wo.production_id.product_qty
            if wo.product_uom_id.compare(wo.qty_producing, mo_qty) > 0:
                raise ValidationError(
                    _('Work order quantity (%.2f) cannot exceed manufacturing order quantity (%.2f).') %
                    (wo.qty_producing, mo_qty)
                )
            
            if wo.state == 'done' and wo.product_uom_id.compare(wo.qty_produced, mo_qty) > 0:
                raise ValidationError(
                    _('Work order produced quantity (%.2f) cannot exceed manufacturing order quantity (%.2f).') %
                    (wo.qty_produced, mo_qty)
                )
            
            # Check against previous step quantity
            prev_qty = wo._get_previous_workorder_qty()
            if wo.product_uom_id.compare(wo.qty_producing, prev_qty) > 0:
                raise ValidationError(
                    _('Work order quantity (%.2f) cannot exceed previous step quantity (%.2f).') %
                    (wo.qty_producing, prev_qty)
                )
            
            if wo.state == 'done' and wo.product_uom_id.compare(wo.qty_produced, prev_qty) > 0:
                raise ValidationError(
                    _('Work order produced quantity (%.2f) cannot exceed previous step quantity (%.2f).') %
                    (wo.qty_produced, prev_qty)
                )

    @api.depends('routing_operation_id', 'routing_operation_id.locked')
    def _compute_is_backbone_step(self):
        for wo in self:
            # Fallback to False if 'locked' field doesn't exist on the related model
            op = wo.routing_operation_id
            wo.is_backbone_step = bool(op and getattr(op, 'locked', False))

    def button_finish(self):
        """Override to validate compliance requirements and create Winter trace events."""
        # 1. Pre-validation
        for wo in self:
            op = wo.routing_operation_id
            op_name = op.name if op else ''

            # Melting Validation
            if op and 'Melting' in op_name:
                incomplete_lots = wo.scrap_lot_ids.filtered(lambda l: not l.origin_complete)
                if incomplete_lots:
                    raise UserError(
                        _('Cannot complete Melting work order: the following scrap lots have incomplete origins:\n%s\n\nPlease fix origins before proceeding.') %
                        '\n'.join([f'- {lot.name}' for lot in incomplete_lots])
                    )

            # Serialization Validation
            if op and 'Serialization' in op_name:
                asset = wo.piece_asset_id
                if asset and asset.token_name:
                    max_bytes = int(self.env['ir.config_parameter'].sudo().get_param(
                        'jwl_traceability.token_name_max_bytes', 32
                    ))
                    if len(asset.token_name.encode('utf-8')) > max_bytes:
                        raise ValidationError(
                            _('Token name exceeds maximum length of %d bytes.') % max_bytes
                        )

        # 2. Finish workorders (Super)
        result = super().button_finish()

        # 3. Post-action: Create events
        for wo in self.filtered('is_backbone_step'):
            wo._create_backbone_event()

        return result

    def _create_backbone_event(self):
        """Create Winter event for backbone step completion."""
        self.ensure_one()
        op_name = self.routing_operation_id.name if self.routing_operation_id else ''
        
        if 'Melting' in op_name:
            self._create_melting_transformation_event()
        elif 'Serialization' in op_name:
            self._create_serialization_object_event()

    def _create_melting_transformation_event(self):
        if not self.production_id:
            return

        ultimate_origins = []
        for scrap_lot in self.scrap_lot_ids:
            for origin in scrap_lot.origin_line_ids:
                origin_info = {
                    'type': origin.origin_type,
                    'weight_grams': origin.contributed_weight_grams,
                }
                if origin.reference_lot_id:
                    origin_info['lot_id'] = origin.reference_lot_id.id
                    origin_info['lot_name'] = origin.reference_lot_id.name
                if origin.reference_text:
                    origin_info['reference'] = origin.reference_text
                ultimate_origins.append(origin_info)

        payload = self._build_melting_payload(ultimate_origins)

        event_vals = {
            'event_type': 'TRANSFORMATION',
            'production_id': self.production_id.id,
            'workorder_id': self.id,
            'payload_json': payload,
        }
        if self.piece_asset_id:
            event_vals['asset_id'] = self.piece_asset_id.id

        self.env['jwl.trace.event'].create(event_vals)

    def _create_serialization_object_event(self):
        asset = self.piece_asset_id
        if not asset or not asset.token_name:
            return

        payload = self._build_serialization_payload(asset)

        event_vals = {
            'event_type': 'OBJECT',
            'asset_id': asset.id,
            'production_id': self.production_id.id if self.production_id else False,
            'workorder_id': self.id,
            'payload_json': payload,
        }
        self.env['jwl.trace.event'].create(event_vals)

    def _build_melting_payload(self, ultimate_origins):
        input_items = []
        for origin in ultimate_origins:
            input_items.append({
                'commodityRef': origin.get('lot_name', ''),
                'quantity': origin['weight_grams'],
                'unit': 'gram',
                'metadata': [
                    {'key': 'origin_type', 'value': origin['type'], 'unit': ''},
                ],
            })

        now_utc = fields.Datetime.now().replace(tzinfo=timezone.utc)
        payload = {
            'name': f'Melting-{self.production_id.name}',
            'version': '1.0',
            'creationDate': now_utc.isoformat().replace('+00:00', 'Z'),
            'eventType': 'TRANSFORMATION',
            'eventId': f'MELT-{self.id}',
            'inputItems': input_items,
            'outputItems': [],
            'metadata': [
                {'key': 'mrp_production_id', 'value': str(self.production_id.id), 'unit': ''},
                {'key': 'mrp_workorder_id', 'value': str(self.id), 'unit': ''},
            ],
        }
        return json.dumps(payload, sort_keys=True)

    def _build_serialization_payload(self, asset):
        now_utc = fields.Datetime.now().replace(tzinfo=timezone.utc)
        payload = {
            'name': f'Serialization-{asset.piece_serial}',
            'version': '1.0',
            'creationDate': now_utc.isoformat().replace('+00:00', 'Z'),
            'eventType': 'OBJECT',
            'eventId': f'SERIAL-{asset.id}',
            'inputItems': [],
            'outputItems': [{
                'commodityRef': asset.token_name,
                'quantity': 1,
                'unit': 'piece',
            }],
            'metadata': [
                {'key': 'piece_serial', 'value': asset.piece_serial, 'unit': ''},
                {'key': 'token_name', 'value': asset.token_name, 'unit': ''},
                {'key': 'mrp_production_id', 'value': str(asset.production_id.id) if asset.production_id else '', 'unit': ''},
                {'key': 'jwl_trace_asset_id', 'value': str(asset.id), 'unit': ''},
            ],
        }
        return json.dumps(payload, sort_keys=True)

    def get_exposed_attributes_dict(self):
        """Get exposed attributes as a dictionary.
        
        Returns:
            dict: Dictionary with exposed attribute keys and values.
        """
        self.ensure_one()
        return {line.key: line.value for line in self.x_attr_line_ids if line.expose}

    @api.depends('x_attr_line_ids', 'x_attr_line_ids.expose', 'x_attr_line_ids.key', 'x_attr_line_ids.value')
    def _compute_exposed_attributes_json(self):
        """Compute JSON representation of exposed attributes."""
        for record in self:
            exposed_dict = record.get_exposed_attributes_dict()
            record.exposed_attributes_json = json.dumps(exposed_dict, ensure_ascii=False, indent=2) if exposed_dict else '{}'

    def prepare_blockchain_payload(self):
        """Prepare blockchain payload structure (stub method for future integration).
        
        Returns:
            dict: Payload structure ready for blockchain anchoring.
        """
        self.ensure_one()
        # Get final_lot_id if available (from related field or finished_lot_ids)
        lot_id = None
        if hasattr(self, 'finished_lot_ids') and self.finished_lot_ids:
            lot_id = self.finished_lot_ids[0].id
        
        return {
            'workorder_id': self.id,
            'name': self.name,
            'production_id': self.production_id.id if self.production_id else None,
            'product_id': self.product_id.id if self.product_id else None,
            'lot_id': lot_id,
            'attributes': self.get_exposed_attributes_dict(),
        }