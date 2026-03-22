# models/refining_dashboard_service.py
from odoo import api, models
from collections import Counter

STEP_KEYS = ["scrap", "refining", "granulation", "melting", "casting", "shipping"]

class RefiningDashboardService(models.AbstractModel):
    _name = "jwl.refining.dashboard"
    _description = "Refining Dashboard Service"

    @api.model
    def get_dashboard(self, filters):
        domain = []
        if filters.get("material_type_id"):
            domain.append(("x_material_type_id", "=", int(filters["material_type_id"])))
        if filters.get("supplier_id"):
            domain.append(("x_supplier_id", "=", int(filters["supplier_id"])))
        if filters.get("date_from"):
            domain.append(("date_start", ">=", filters["date_from"]))
        if filters.get("date_to"):
            domain.append(("date_start", "<=", filters["date_to"]))

        mos = self.env["mrp.production"].search(domain, limit=200, order="date_start desc")

        # KPI aggregation (simple; tune to your real business logic)
        total_input = 0.0
        total_output = 0.0
        final_purity_sum = 0.0
        final_purity_cnt = 0

        # Per-step series
        step_eff = {k: [] for k in STEP_KEYS}
        step_purity = {k: [] for k in STEP_KEYS}
        defect_counter = Counter()

        flow_example = None  # show latest MO as example route

        for mo in mos:
            # Output: use qty_produced if available; fallback product_qty
            total_output += (mo.qty_produced or mo.product_qty or 0.0)

            # Input: use consumed raw moves (done qty). This depends on your stock setup.
            # If not stable in your instance, rely on x_input_qty at workorders instead.
            for wo in mo.workorder_ids.sorted("sequence"):
                if wo.x_input_qty:
                    total_input += wo.x_input_qty
                if wo.x_purity_pct:
                    final_purity_sum += wo.x_purity_pct
                    final_purity_cnt += 1
                if wo.x_defect_cause:
                    defect_counter[wo.x_defect_cause] += 1

                key = self._normalize_step(wo)
                if key:
                    # efficiency for step = output/input (if both present)
                    if wo.x_input_qty and wo.x_output_qty:
                        step_eff[key].append((wo.x_output_qty / wo.x_input_qty) * 100.0)
                    if wo.x_purity_pct:
                        step_purity[key].append(wo.x_purity_pct)

            if flow_example is None:
                flow_example = self._build_flow(mo)

        avg_final_purity = (final_purity_sum / final_purity_cnt) if final_purity_cnt else 0.0
        overall_eff = (total_output / total_input * 100.0) if total_input else 0.0

        def avg(lst):
            return sum(lst) / len(lst) if lst else 0.0

        efficiency_by_step = [{"step": k, "value": round(avg(step_eff[k]), 2)} for k in STEP_KEYS]
        purity_by_step = [{"step": k, "value": round(avg(step_purity[k]), 2)} for k in STEP_KEYS]

        defects = [
            {"key": "impurities", "label": "Impurities", "value": defect_counter["impurities"]},
            {"key": "temp", "label": "Temperature Variations", "value": defect_counter["temp"]},
            {"key": "human", "label": "Human Error", "value": defect_counter["human"]},
            {"key": "equip", "label": "Equipment Failure", "value": defect_counter["equip"]},
        ]

        return {
            "kpis": {
                "total_input": round(total_input, 2),
                "total_output": round(total_output, 2),
                "final_purity": round(avg_final_purity, 2),
                "overall_efficiency": round(overall_eff, 2),
            },
            "flow": flow_example or {"mo_id": None, "mo_name": "-", "nodes": []},
            "charts": {
                "efficiency_by_step": efficiency_by_step,
                "purity_by_step": purity_by_step,
                "defects": defects,
                # For trend: you can return monthly points based on mo.date_start
                "eff_trend": [],
            },
        }

    def _normalize_step(self, wo):
        # Map operation/workcenter names to the canonical step keys.
        name = (wo.operation_id.name or wo.name or "").strip().lower()
        if "scrap" in name: return "scrap"
        if "refin" in name: return "refining"
        if "granul" in name: return "granulation"
        if "melt" in name: return "melting"
        if "cast" in name: return "casting"
        if "ship" in name: return "shipping"
        return None

    def _build_flow(self, mo):
        nodes = []
        for wo in mo.workorder_ids.sorted("sequence"):
            k = self._normalize_step(wo) or (wo.name or "step")
            nodes.append({
                "step_key": k,
                "workorder_id": wo.id,
                "workorder_name": wo.display_name,
                "input_qty": wo.x_input_qty,
                "output_qty": wo.x_output_qty,
                "purity_pct": wo.x_purity_pct,
                "state": wo.state,
            })
        return {"mo_id": mo.id, "mo_name": mo.display_name, "nodes": nodes}
