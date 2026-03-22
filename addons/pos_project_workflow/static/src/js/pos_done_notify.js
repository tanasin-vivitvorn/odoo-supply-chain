/** @odoo-module **/
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";

const { Component, onWillStart, onMounted, onWillUnmount } = owl;

class PosWorkflowListener extends Component {
    setup() {
        this.busService = useService("bus_service");
        this.notification = useService("notification");
        this._onNotification = this._onNotification.bind(this);

        // ---- Audio: preload & unlock policy ----
        this._audio = {
            created: new Audio("/pos_project_workflow/static/src/sound/created.mp3"),
            stage:   new Audio("/pos_project_workflow/static/src/sound/stage.mp3"),
            updated: new Audio("/pos_project_workflow/static/src/sound/updated.mp3"),
            done:    new Audio("/pos_project_workflow/static/src/sound/done.mp3"),
        };
        // ตั้งระดับเสียงได้ (0.0 - 1.0)
        Object.values(this._audio).forEach(a => { a.volume = 0.4; });

        this._audioUnlocked = false;
        this._unlockAudio = () => {
            if (this._audioUnlocked) return;
            // บังคับเล่นสั้นๆ เงียบ ๆ เพื่อปลดล็อก autoplay
            const a = this._audio.created;
            a.muted = true;
            a.play().finally(() => {
                a.pause();
                a.currentTime = 0;
                a.muted = false;
                this._audioUnlocked = true;
                window.removeEventListener("pointerdown", this._unlockAudio, true);
                window.removeEventListener("keydown", this._unlockAudio, true);
            });
        };

        onWillStart(() => {
            this.busService.addChannel("pos_workflow");
        });
        onMounted(() => {
            this.busService.addEventListener("notification", this._onNotification);
            // ปลดล็อกเสียงหลังมี interaction ครั้งแรก
            window.addEventListener("pointerdown", this._unlockAudio, true);
            window.addEventListener("keydown", this._unlockAudio, true);
        });
        onWillUnmount(() => {
            this.busService.removeEventListener("notification", this._onNotification);
            window.removeEventListener("pointerdown", this._unlockAudio, true);
            window.removeEventListener("keydown", this._unlockAudio, true);
        });
    }

    _safePlay(kind) {
        const a = this._audio[kind];
        if (!a) return;
        // เผื่อเล่นซ้อน: clone ตัว player
        try {
            const clone = a.cloneNode(true);
            clone.volume = a.volume;
            clone.play().catch(() => {
                // ถ้าเล่นไม่ได้ (policy) จะเงียบไว้ ไม่ throw
            });
        } catch {
            // fallback แบบเงียบ
        }
    }

    _onNotification(ev) {
        for (const { channel, message } of ev.detail) {
            if (channel !== "pos_workflow" || !message?.type) continue;

            const task = message.task_name || `#${message.task_id}`;
            const project = message.project ? ` / โครงการ ${message.project}` : "";

            switch (message.type) {
                case "task_created":
                    this.notification.add(`สร้างงานใหม่: ${task}${project}`, { type: "success" });
                    this._safePlay("created");
                    break;
                case "task_stage_changed": {
                    const fromS = message.from_stage || "-";
                    const toS = message.to_stage || message.stage || "-";
                    const isDone = (toS === "เสร็จ");
                    this.notification.add(
                        `${isDone ? "งานเสร็จ" : "ย้ายสถานะ"}: ${task}${project} (${fromS} → ${toS})`,
                        { type: isDone ? "success" : "warning" }
                    );
                    this._safePlay(isDone ? "done" : "stage");
                    break;
                }
                case "task_updated": {
                    const changed = message.changed ? Object.keys(message.changed).join(", ") : "";
                    this.notification.add(
                        `อัปเดตงาน: ${task}${project}${changed ? " (" + changed + ")" : ""}`,
                        { type: "info" }
                    );
                    this._safePlay("updated");
                    break;
                }
                case "task_done": // backward-compat
                    this.notification.add(`งานเสร็จ: ${task}${project}`, { type: "success" });
                    this._safePlay("done");
                    break;
                default:
                    // ignore
            }
        }
    }
}

PosWorkflowListener.template = owl.xml`<div class="o_pos_workflow_listener"/>`;
registry.category("pos_screens").add("PosWorkflowListener", { component: PosWorkflowListener });
