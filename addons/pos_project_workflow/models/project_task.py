import logging
from odoo import api, fields, models

_logger = logging.getLogger(__name__)

WATCH_FIELDS = {"name", "stage_id", "user_ids", "date_deadline", "priority", "partner_id"}

class ProjectTask(models.Model):
    _inherit = "project.task"

    pos_order_id = fields.Many2one("pos.order", string="POS Order", index=True)
    done_at = fields.Datetime(string="Finished At", readonly=True, copy=False)

    @api.model_create_multi
    def create(self, vals_list):
        _logger.info("[POSWF] create() called for %s tasks", len(vals_list))
        tasks = super().create(vals_list)
        for task, vals in zip(tasks, vals_list):
            _logger.info("[POSWF] created task id=%s name=%s pos_order_id=%s stage=%s",
                         task.id, task.name, task.pos_order_id.id, task.stage_id.name if task.stage_id else None)
            if task.stage_id and task.stage_id.name == "เสร็จ" and not task.done_at:
                task.done_at = fields.Datetime.now()
            if task.pos_order_id:
                task._notify_pos("task_created", extra={
                    "changed": {k: vals.get(k) for k in WATCH_FIELDS & set(vals.keys())},
                })
                if task.stage_id and task.stage_id.name == "เสร็จ":
                    task._notify_pos("task_stage_changed", extra={"to_stage": "เสร็จ"})
        return tasks

    def write(self, vals):
        _logger.info("[POSWF] write() called on %s -> vals=%s", self.ids, vals)
        before = {t.id: (t.stage_id.name if t.stage_id else None) for t in self}
        res = super().write(vals)
        if "stage_id" in vals or (WATCH_FIELDS & set(vals.keys())):
            for task in self:
                _logger.info("[POSWF] after write task id=%s new_stage=%s pos_order_id=%s",
                             task.id, (task.stage_id.name if task.stage_id else None), task.pos_order_id.id)
                if not task.pos_order_id:
                    continue
                prev_stage = before.get(task.id)
                new_stage = task.stage_id.name if task.stage_id else None
                changed = {}
                for f in WATCH_FIELDS & set(vals.keys()):
                    try:
                        changed[f] = task.user_ids.ids if f == "user_ids" else getattr(task, f)
                    except Exception:
                        pass
                if "stage_id" in vals and prev_stage != new_stage:
                    if new_stage == "เสร็จ" and not task.done_at:
                        task.done_at = fields.Datetime.now()
                    task._notify_pos("task_stage_changed", extra={
                        "from_stage": prev_stage, "to_stage": new_stage, "changed": changed
                    })
                task._notify_pos("task_updated", extra={"changed": changed})
        return res

    def _notify_pos_done(self):
        for task in self:
            message = {
                "type": "task_done",
                "task_id": task.id,
                "task_name": task.name,
                "project": task.project_id.name,
                "pos_order": task.pos_order_id.name if task.pos_order_id else None,
                "done_at": task.done_at,
            }
            self._bus_send_compat("pos_workflow_done", message)

    # ── POS notifications over bus (compat across versions) ──────────────────
    def _bus_send_compat(self, channel, payload):
        """
        Try multiple bus APIs and channel shapes (string / tuple) to maximize delivery.
        """
        Bus = self.env["bus.bus"]
        db = self.env.cr.dbname

        # helpers to try safely
        def _try(callable_):
            try:
                return callable_()
            except (TypeError, AttributeError):
                return False
            except Exception:
                return False

        # send on plain string channel
        _try(lambda: Bus._sendone(channel, payload)) or _try(lambda: Bus.sendone(channel, payload))
        # send on (db, channel)
        _try(lambda: Bus._sendone(db, channel, payload)) or _try(lambda: Bus.sendone(db, channel, payload))
        # send on tuple channels
        _try(lambda: Bus._sendone((db, channel), payload)) or _try(lambda: Bus.sendone((db, channel), payload))
        # if task/order scoped, also send with 3-part tuple
        for task in self:
            scope = task.pos_order_id.id or task.id
            _try(lambda: Bus._sendone((db, channel, scope), payload)) or _try(lambda: Bus.sendone((db, channel, scope), payload))

    def _notify_pos(self, event_type, extra=None):
        BusChannel = "pos_workflow"
        for task in self:
            payload = {
                "type": event_type,
                "task_id": task.id,
                "task_name": task.name,
                "project": task.project_id.name,
                "stage": task.stage_id.name if task.stage_id else None,
                "pos_order": task.pos_order_id.name if task.pos_order_id else None,
                "done_at": task.done_at,
            }
            if extra:
                payload.update(extra)
            self._bus_send_compat(BusChannel, payload)