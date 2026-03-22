# -*- coding: utf-8 -*-

from odoo import http
from odoo.http import request
import json
from datetime import datetime, timedelta
from collections import defaultdict


class RefiningDashboardController(http.Controller):
    """Controller for refining dashboard JSON API."""

    # Process steps in order
    PROCESS_STEPS = [
        {'code': 'scrap', 'label': 'Scrap'},
        {'code': 'refining', 'label': 'Refining'},
        {'code': 'granulation', 'label': 'Granulation'},
        {'code': 'melting', 'label': 'Melting'},
        {'code': 'casting', 'label': 'Casting'},
        {'code': 'shipping', 'label': 'Shipping'},
    ]

    @http.route('/jwl_refining_dashboard/data', type='json', auth='user')
    def get_dashboard_data(self, material_type_id=None, supplier_id=None, date_from=None, date_to=None):
        """Return dashboard data based on filters."""
        domain = []
        
        # Build domain from filters
        if material_type_id:
            domain.append(('material_type_id', '=', material_type_id))
        if supplier_id:
            domain.append(('supplier_id', '=', supplier_id))
        if date_from:
            domain.append(('date', '>=', date_from))
        if date_to:
            domain.append(('date', '<=', date_to))

        # Get all metric lines matching filters
        metric_lines = request.env['jwl.refining.metric.line'].search(domain, order='date, sequence')

        # Compute KPIs
        kpis = self._compute_kpis(metric_lines)

        # Compute process flow
        process_flow = self._compute_process_flow(metric_lines)

        # Compute charts data
        charts = self._compute_charts(metric_lines)

        return {
            'kpis': kpis,
            'process_flow': process_flow,
            'charts': charts,
        }

    def _compute_kpis(self, metric_lines):
        """Compute KPI values."""
        if not metric_lines:
            return {
                'total_input_kg': 0.0,
                'total_output_kg': 0.0,
                'final_purity_pct': 0.0,
                'overall_efficiency_pct': 0.0,
            }

        # Get first step (scrap) input as total input
        first_step_lines = metric_lines.filtered(lambda l: l.step_code == 'scrap')
        total_input_kg = sum(first_step_lines.mapped('input_qty_kg'))

        # Get last step (shipping) output as total output
        last_step_lines = metric_lines.filtered(lambda l: l.step_code == 'shipping')
        total_output_kg = sum(last_step_lines.mapped('output_qty_kg'))

        # Calculate final purity (weighted average of last step)
        final_purity_pct = 0.0
        if last_step_lines:
            total_output = sum(last_step_lines.mapped('output_qty_kg'))
            if total_output > 0:
                weighted_purity = sum(
                    line.purity_pct * line.output_qty_kg
                    for line in last_step_lines
                )
                final_purity_pct = weighted_purity / total_output

        # Overall efficiency
        overall_efficiency_pct = 0.0
        if total_input_kg > 0:
            overall_efficiency_pct = (total_output_kg / total_input_kg) * 100.0

        return {
            'total_input_kg': round(total_input_kg, 3),
            'total_output_kg': round(total_output_kg, 3),
            'final_purity_pct': round(final_purity_pct, 2),
            'overall_efficiency_pct': round(overall_efficiency_pct, 2),
        }

    def _compute_process_flow(self, metric_lines):
        """Compute process flow data.
        
        For process flow, we need to chain the steps:
        - First step input = sum of all first step inputs
        - Each subsequent step input = previous step output
        - Output and purity are aggregated from all batches
        """
        process_flow = []
        
        # Group by step code and batch
        batch_steps = defaultdict(lambda: {})
        for line in metric_lines:
            batch_id = line.batch_id.id
            if batch_id not in batch_steps:
                batch_steps[batch_id] = {}
            batch_steps[batch_id][line.step_code] = line

        # Group by step code for aggregation
        step_data = defaultdict(lambda: {'input': 0.0, 'output': 0.0, 'purity_sum': 0.0, 'purity_count': 0})
        
        for line in metric_lines:
            step_data[line.step_code]['input'] += line.input_qty_kg
            step_data[line.step_code]['output'] += line.output_qty_kg
            if line.purity_pct > 0:
                step_data[line.step_code]['purity_sum'] += line.purity_pct
                step_data[line.step_code]['purity_count'] += 1

        # Build process flow in order, chaining outputs to inputs
        prev_output = 0.0
        for step in self.PROCESS_STEPS:
            code = step['code']
            data = step_data[code]
            
            # For first step, use aggregated input
            # For subsequent steps, use previous step output as input
            if code == 'scrap':
                input_kg = data['input']
            else:
                input_kg = prev_output if prev_output > 0 else data['input']
            
            output_kg = data['output']
            
            # Calculate average purity
            purity_pct = 0.0
            if data['purity_count'] > 0:
                purity_pct = data['purity_sum'] / data['purity_count']
            
            # Calculate efficiency
            efficiency_pct = 0.0
            if input_kg > 0:
                efficiency_pct = (output_kg / input_kg) * 100.0

            process_flow.append({
                'step_code': code,
                'label': step['label'],
                'input_kg': round(input_kg, 3),
                'output_kg': round(output_kg, 3),
                'purity_pct': round(purity_pct, 2),
                'efficiency_pct': round(efficiency_pct, 2),
            })
            
            # Update previous output for next step
            prev_output = output_kg

        return process_flow

    def _compute_charts(self, metric_lines):
        """Compute charts data."""
        # Efficiency and Purity by Step
        eff_purity_by_step = self._compute_eff_purity_by_step(metric_lines)
        
        # Efficiency Trend
        efficiency_trend = self._compute_efficiency_trend(metric_lines)
        
        # Defect Causes
        defect_causes = self._compute_defect_causes(metric_lines)

        return {
            'eff_purity_by_step': eff_purity_by_step,
            'efficiency_trend': efficiency_trend,
            'defect_causes': defect_causes,
        }

    def _compute_eff_purity_by_step(self, metric_lines):
        """Compute efficiency and purity by step for bar chart."""
        labels = []
        efficiency = []
        purity = []

        step_data = defaultdict(lambda: {'input': 0.0, 'output': 0.0, 'purity_sum': 0.0, 'purity_count': 0})

        for line in metric_lines:
            step_data[line.step_code]['input'] += line.input_qty_kg
            step_data[line.step_code]['output'] += line.output_qty_kg
            if line.purity_pct > 0:
                step_data[line.step_code]['purity_sum'] += line.purity_pct
                step_data[line.step_code]['purity_count'] += 1

        for step in self.PROCESS_STEPS:
            code = step['code']
            data = step_data[code]
            
            labels.append(code)
            
            # Efficiency
            eff = 0.0
            if data['input'] > 0:
                eff = (data['output'] / data['input']) * 100.0
            efficiency.append(round(eff, 2))
            
            # Purity
            pur = 0.0
            if data['purity_count'] > 0:
                pur = data['purity_sum'] / data['purity_count']
            purity.append(round(pur, 2))

        return {
            'labels': labels,
            'efficiency': efficiency,
            'purity': purity,
        }

    def _compute_efficiency_trend(self, metric_lines):
        """Compute efficiency trend over time."""
        # Group by month
        monthly_data = defaultdict(lambda: {'input': 0.0, 'output': 0.0})
        
        for line in metric_lines:
            # Use first day of month as key
            month_key = line.date.strftime('%Y-%m-01') if line.date else None
            if month_key:
                monthly_data[month_key]['input'] += line.input_qty_kg
                monthly_data[month_key]['output'] += line.output_qty_kg

        # Sort by date
        sorted_months = sorted(monthly_data.keys())
        
        labels = []
        efficiency = []
        
        for month in sorted_months:
            data = monthly_data[month]
            labels.append(month)
            
            eff = 0.0
            if data['input'] > 0:
                eff = (data['output'] / data['input']) * 100.0
            efficiency.append(round(eff, 2))

        return {
            'labels': labels,
            'efficiency': efficiency,
        }

    def _compute_defect_causes(self, metric_lines):
        """Compute defect causes breakdown for pie chart."""
        defect_data = defaultdict(float)
        
        for line in metric_lines:
            if line.defect_cause and line.defect_qty_kg > 0:
                defect_data[line.defect_cause] += line.defect_qty_kg

        # Map to labels
        cause_labels = {
            'impurities': 'Impurities',
            'temp': 'Temperature Variations',
            'human': 'Human Error',
            'equip': 'Equipment Failure',
        }

        labels = []
        values = []
        
        for cause_code, label in cause_labels.items():
            if defect_data[cause_code] > 0:
                labels.append(label)
                values.append(round(defect_data[cause_code], 3))

        return {
            'labels': labels,
            'values': values,
        }

