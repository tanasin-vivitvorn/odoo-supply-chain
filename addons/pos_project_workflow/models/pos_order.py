# models/pos_order.py
from odoo import api, fields, models, _
from datetime import date
import html

PROJECT_NAME_FMT = "%Y-%m-%d"
KANBAN_STAGE_NAMES = ["งาน", "ซัก", "อบ", "รีด", "พับ", "เสร็จ"]

class PosOrder(models.Model):
    _inherit = "pos.order"

    task_id = fields.Many2one("project.task", string="Workflow Task", readonly=True, copy=False)

    def action_pos_order_paid(self):
        res = super().action_pos_order_paid()
        for order in self:
            order._ensure_task_for_order()
        return res

    def _ensure_task_for_order(self):
        self.ensure_one()
        Project = self.env["project.project"]
        Task = self.env["project.task"]
        Stage = self.env["project.task.type"]

        today_str = date.today().strftime(PROJECT_NAME_FMT)
        project = Project.search([("name", "=", today_str)], limit=1)
        if not project:
            stages = Stage.search([("name", "in", KANBAN_STAGE_NAMES)])
            missing = set(KANBAN_STAGE_NAMES) - set(stages.mapped("name"))
            for name in KANBAN_STAGE_NAMES:
                if name in missing:
                    stages |= Stage.create({
                        "name": name,
                        "sequence": KANBAN_STAGE_NAMES.index(name) + 1,
                        "fold": True if name == "เสร็จ" else False,
                    })
            project = Project.create({
                "name": today_str,
                "type_ids": [(6, 0, stages.ids)],
            })
        else:
            stages = project.type_ids
            need = Stage.search([("name", "in", KANBAN_STAGE_NAMES)])
            if set(need.ids) - set(stages.ids):
                project.write({"type_ids": [(6, 0, need.ids)]})

        start_stage = self.env["project.task.type"].search([("name", "=", "งาน")], limit=1)
        task_vals = {
            "name": self._get_task_default_name(),
            "project_id": project.id,
            "stage_id": start_stage.id if start_stage else False,
            "pos_order_id": self.id,
            "partner_id": self.partner_id.id,
            "company_id": self.company_id.id,
            # ⬇️ ใส่รายละเอียดออเดอร์ลงใน description
            "description": self._build_task_description(),
        }
        task = Task.create(task_vals)
        self.task_id = task.id
        return task

    def _get_task_default_name(self):
        return _("POS %s") % (self.name or self.pos_reference or self.id)

    # ---------- NEW: Build order details for task.description ----------
    def _build_task_description(self):
        """
        Return HTML description for project.task including:
        - Order number, date/time, cashier/session
        - Customer info (if any)
        - Order lines (qty x product = subtotal incl)
        - Total incl tax
        - Notes
        """
        self.ensure_one()
        # Basic header info
        order_no = html.escape(self.name or self.pos_reference or str(self.id))
        order_dt = fields.Datetime.to_string(self.date_order) if self.date_order else ""
        session = html.escape(self.session_id.name) if self.session_id else ""
        cashier = html.escape(self.user_id.name) if self.user_id else ""
        customer = html.escape(self.partner_id.display_name) if self.partner_id else "-"

        # Lines table
        lines_html = []
        total_incl = 0.0
        for l in self.lines:
            pname = html.escape(l.product_id.display_name or "")
            qty = l.qty or 0.0
            # ใช้ price_subtotal_incl ถ้ามี, ไม่งั้นก็ตกกลับเป็น subtotal
            subtotal = (getattr(l, "price_subtotal_incl", None)
                        if getattr(l, "price_subtotal_incl", None) is not None
                        else l.price_subtotal or 0.0)
            total_incl += float(subtotal or 0.0)
            unit = l.price_unit or 0.0
            lines_html.append(
                f"<tr>"
                f"<td>{qty:g}</td>"
                f"<td>{pname}</td>"
                f"<td style='text-align:right'>{unit:,.2f}</td>"
                f"<td style='text-align:right'>{float(subtotal):,.2f}</td>"
                f"</tr>"
            )

        lines_table = (
            "<table style='width:100%; border-collapse:collapse'>"
            "<thead>"
            "<tr>"
            "<th style='text-align:left'>Qty</th>"
            "<th style='text-align:left'>Product</th>"
            "<th style='text-align:right'>Unit</th>"
            "<th style='text-align:right'>Subtotal</th>"
            "</tr>"
            "</thead>"
            "<tbody>"
            + "".join(lines_html) +
            "</tbody>"
            "<tfoot>"
            f"<tr><td colspan='3' style='text-align:right'><b>Total</b></td>"
            f"<td style='text-align:right'><b>{total_incl:,.2f}</b></td></tr>"
            "</tfoot>"
            "</table>"
        )

        note = ""
        # POS order ไม่มี note มาตรฐานเสมอไป; ถ้ามีก็ใส่
        if hasattr(self, "note") and self.note:
            note = f"<p><b>Note:</b> {html.escape(self.note)}</p>"

        # Compose description
        desc = (
            f"<p><b>POS Order:</b> {order_no}</p>"
            f"<p><b>Date/Time:</b> {order_dt}</p>"
            f"<p><b>Customer:</b> {customer}</p>"
            f"<p><b>Session:</b> {session} &nbsp;&nbsp; <b>Cashier:</b> {cashier}</p>"
            f"{lines_table}"
            f"{note}"
        )
        return desc
