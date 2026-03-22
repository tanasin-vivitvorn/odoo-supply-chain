/** @odoo-module **/

import { registry } from "@web/core/registry";
import { Component, useState, onWillStart } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";

export class RefiningDashboard extends Component {
  static template = "jwl_mrp_refining_dashboard.RefiningDashboard";

  setup() {
    this.orm = useService("orm");

    this.state = useState({
      filters: {
        material_type_id: null,
        supplier_id: null,
        date_from: null,
        date_to: null,
      },
      data: null,
      loading: true,
    });

    onWillStart(async () => {
      await this.load();
    });
  }

  async load() {
    this.state.loading = true;
    this.state.data = await this.orm.call(
      "jwl.refining.dashboard",
      "get_dashboard",
      [this.state.filters]
    );
    this.state.loading = false;
  }

  async onSearch() {
    await this.load();
  }

  openWorkorder(workorderId) {
    if (!workorderId) return;
    // Open Work Order form
    this.env.services.action.doAction({
      type: "ir.actions.act_window",
      res_model: "mrp.workorder",
      res_id: workorderId,
      views: [[false, "form"]],
      target: "current",
    });
  }

  openMO(moId) {
    if (!moId) return;
    this.env.services.action.doAction({
      type: "ir.actions.act_window",
      res_model: "mrp.production",
      res_id: moId,
      views: [[false, "form"]],
      target: "current",
    });
  }
}

registry.category("actions").add("jwl_refining_dashboard", RefiningDashboard);
