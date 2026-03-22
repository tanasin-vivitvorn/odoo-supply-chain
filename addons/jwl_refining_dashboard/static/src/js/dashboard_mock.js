/** @odoo-module **/
import { registry } from "@web/core/registry";
import { Component, useState } from "@odoo/owl";

export class RefiningDashboardMock extends Component {
  static template = "jwl_refining_dashboard_mock.Template";

  setup() {
    // Static values (mock)
    this.state = useState({
      filters: {
        materialType: "",
        supplier: "",
        fromDate: "",
        toDate: "",
      },
      kpis: {
        totalInputKg: 1000,
        totalOutputKg: 930,
        finalPurityPct: 99,
        overallEfficiencyPct: 93.0,
      },
      flow: [
        { label: "Scrap",        input: 1000, output: 980, purity: 70 },
        { label: "Refining",     input: 980,  output: 950, purity: 85 },
        { label: "Granulation",  input: 950,  output: 945, purity: 92 },
        { label: "Melting",      input: 945,  output: 940, purity: 99 },
        { label: "Casting",      input: 940,  output: 935, purity: 99 },
        { label: "Shipping",     input: 935,  output: 930, purity: 99 },
      ],
      effPurityByStep: {
        labels: ["scrap", "refining", "granulation", "melting", "casting", "shipping"],
        efficiency: [98, 96.9, 99.0, 99.5, 99.5, 99.5],
        purity: [70, 85, 92, 99, 99, 99],
      },
      trend: {
        labels: ["2024-01-01", "2024-02-01", "2024-03-01", "2024-04-01", "2024-05-01"],
        values: [90.0, 91.2, 92.0, 92.6, 93.0],
      },
      defects: [
        { label: "Impurities", value: 40 },
        { label: "Temperature Variations", value: 30 },
        { label: "Human Error", value: 20 },
        { label: "Equipment Failure", value: 10 },
      ],
    });
  }

  onSearch() {
    // Mock: do nothing. Later you can fetch JSON and update this.state.
    // Keep button functional to show intent.
    this.state.kpis.overallEfficiencyPct = this.state.kpis.overallEfficiencyPct; 
  }

  // helpers for simple inline bars
  barHeight(v, max = 100) {
    const clamped = Math.max(0, Math.min(v, max));
    return (clamped / max) * 100; // percent
  }

  // pie slice path helper (static SVG pie)
  // For mock simplicity, we precompute in template with a basic approach using stroke-dasharray.
}

registry.category("actions").add("jwl_refining_dashboard_mock", RefiningDashboardMock);
