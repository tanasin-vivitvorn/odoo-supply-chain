# controllers/tracking.py
from odoo import http
from odoo.http import request
import io

try:
    import qrcode
except Exception:
    qrcode = None

class POSWorkflowTracking(http.Controller):

    @http.route(['/poswf/track/<string:order_name>'], type='http', auth='public', website=False, csrf=False)
    def poswf_track(self, order_name, **kwargs):
        order = request.env['pos.order'].sudo().search([('name', '=', order_name)], limit=1)
        task = order.task_id.sudo() if order else request.env['project.task']
        stage = task.stage_id.name if task and task.exists() else None
        values = {'order': order, 'task': task if task and task.exists() else None, 'stage': stage}
        return request.render('pos_project_workflow.tracking_page', values)

    @http.route(['/poswf/qr/<string:order_name>'], type='http', auth='public', csrf=False)
    def poswf_qr(self, order_name, **kwargs):
        """Return a PNG QR for the tracking URL of given order, without reportlab."""
        if not qrcode:
            return request.make_response(b'Missing qrcode library', [('Content-Type', 'text/plain')], 500)

        base = request.httprequest.host_url.rstrip('/')
        tracking_url = f"{base}/poswf/track/{order_name}"

        img = qrcode.make(tracking_url)
        buf = io.BytesIO()
        img.save(buf, format='PNG')
        png = buf.getvalue()
        headers = [
            ('Content-Type', 'image/png'),
            ('Content-Length', str(len(png))),
            ('Cache-Control', 'no-cache, no-store, must-revalidate'),
        ]
        return request.make_response(png, headers=headers)
