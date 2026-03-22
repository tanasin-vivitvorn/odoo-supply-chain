/* Palmyra — Product Detail JS
   SAFE: Only adds zoom overlay and traceability. Never modifies layout DOM.
*/
(function () {
  'use strict';

  /* ── Thumbnail click → swap main image ────────────────────────────────── */
  function initGridThumbs() {
    const column = document.querySelector('.o_wsale_product_page_grid_column');
    if (!column) return;

    const wrappers = Array.from(column.querySelectorAll('.o_product_detail_img_wrapper'));
    if (wrappers.length < 2) return;

    const mainWrapper = wrappers[0];
    const mainImg     = mainWrapper.querySelector('img');
    if (!mainImg) return;

    const strip = document.createElement('div');
    strip.className = 'pmp-thumb-row';

    wrappers.forEach((w, i) => {
      const img = w.querySelector('img');
      if (!img) return;

      const thumb = document.createElement('div');
      thumb.className = 'pmp-thumb-item' + (i === 0 ? ' active' : '');
      thumb.innerHTML = `<img src="${img.src}" alt="${img.alt || ''}">`;
      thumb.addEventListener('click', () => {
        mainImg.src = img.src;
        if (img.dataset.zoomImage) mainImg.dataset.zoomImage = img.dataset.zoomImage;
        strip.querySelectorAll('.pmp-thumb-item').forEach(t => t.classList.remove('active'));
        thumb.classList.add('active');
      });
      strip.appendChild(thumb);
    });

    mainWrapper.after(strip);
    wrappers.slice(1).forEach(w => { w.style.display = 'none'; });
  }

  /* ── Zoom overlay ──────────────────────────────────────────────────────── */
  function initZoom() {
    if (document.getElementById('pmp_zoom_overlay')) return;

    const overlay = document.createElement('div');
    overlay.id = 'pmp_zoom_overlay';
    overlay.innerHTML = `
      <button id="pmp_zoom_close">✕</button>
      <img id="pmp_zoom_img" src="" alt="">
      <div id="pmp_zoom_hint">Click anywhere · ESC to close</div>`;
    document.body.appendChild(overlay);

    const close = () => { overlay.classList.remove('active'); document.body.style.overflow = ''; };
    const open  = src => {
      document.getElementById('pmp_zoom_img').src = src;
      overlay.classList.add('active');
      document.body.style.overflow = 'hidden';
    };

    overlay.addEventListener('click', close);
    document.getElementById('pmp_zoom_close').addEventListener('click', close);
    document.getElementById('pmp_zoom_img').addEventListener('click', e => e.stopPropagation());
    document.addEventListener('keydown', e => { if (e.key === 'Escape') close(); });

    document.querySelectorAll('.o_wsale_product_images img.product_detail_img').forEach(img => {
      img.style.cursor = 'zoom-in';
      img.addEventListener('click', () => open(img.dataset.zoomImage || img.src));
    });
  }

  /* ── Traceability ──────────────────────────────────────────────────────── */
  const EVENT_CFG = {
    minting:    { icon: '🌱', cls: 'minting' },
    recreation: { icon: '🔄', cls: 'recreation' },
    spending:   { icon: '✅', cls: 'spending' },
  };
  const TRIGGERS = {
    po_confirmed:        'PO Confirmed',
    goods_receipt:       'Goods Receipt',
    production_complete: 'Manufacturing Complete',
    workorder_complete:  'Work Order Step Complete',
    so_confirmed:        'SO Confirmed',
    delivery_dispatched: 'Delivery Dispatched',
    invoice_posted:      'Invoice Posted',
    invoice_paid:        'Invoice Paid',
    vendor_bill_paid:    'Vendor Bill Paid',
  };

  function fmt(iso) {
    if (!iso) return '';
    return new Date(iso).toLocaleDateString('en-US', {
      day: 'numeric', month: 'short', year: 'numeric',
      hour: '2-digit', minute: '2-digit',
    });
  }

  function buildTimeline(events) {
    return events.map((ev, i) => {
      const cfg  = EVENT_CFG[ev.event_type] || { icon: '📌', cls: 'minting' };
      const net  = ev.network === 'mainnet' ? 'https://cardanoscan.io' : 'https://preprod.cardanoscan.io';
      const hash = ev.tx_hash
        ? `<a href="${net}/transaction/${ev.tx_hash}" target="_blank" class="pmp-tl-hash">⬡ ${ev.tx_hash.slice(0,14)}…${ev.tx_hash.slice(-6)}</a>`
        : '';
      const ipfs = ev.ipfs_cid
        ? `<a href="https://gateway.pinata.cloud/ipfs/${ev.ipfs_cid}" target="_blank" class="pmp-tl-ipfs">IPFS ↗</a>`
        : '';
      const label = ev.res_name || TRIGGERS[ev.trigger] || ev.trigger_label || ev.trigger;
      return `<div class="pmp-tl-event" style="animation-delay:${i*70}ms">
        <div class="pmp-tl-dot pmp-tl-dot-${cfg.cls}">${cfg.icon}</div>
        <div class="pmp-tl-body">
          <div class="pmp-tl-title">${label}</div>
          <div class="pmp-tl-meta">${fmt(ev.confirmed_at || ev.created_at)}</div>
          <div class="pmp-tl-chips">
            <span class="pmp-chip pmp-chip-${cfg.cls}">${ev.event_type}</span>
            <span class="pmp-chip pmp-chip-${ev.state}">${ev.state}</span>
          </div>
          ${hash}${ipfs}
        </div>
      </div>`;
    }).join('');
  }

  async function loadTrace() {
    const sec = document.getElementById('pmp_trace_section');
    if (!sec) return;
    const loading  = document.getElementById('pmp_trace_loading');
    const timeline = document.getElementById('pmp_trace_timeline');
    const empty    = document.getElementById('pmp_trace_empty');
    try {
      const res  = await fetch(`/marketplace/api/traceability/${sec.dataset.productId}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ jsonrpc: '2.0', method: 'call', params: {} }),
      });
      const data = (await res.json()).result || {};
      if (loading) loading.style.display = 'none';
      if (!data.events?.length) {
        if (empty) empty.style.display = 'flex';
        return;
      }
      if (timeline) {
        timeline.innerHTML = buildTimeline(data.events);
        timeline.style.display = 'block';
      }
    } catch(e) {
      if (loading) loading.style.display = 'none';
      if (empty)   empty.style.display   = 'flex';
    }
  }

  /* ── Robust init — works even if Odoo renders late ────────────────────── */
  function tryInit() {
    initGridThumbs();
    initZoom();
    // Only load trace if section exists and timeline is still empty
    const sec      = document.getElementById('pmp_trace_section');
    const timeline = document.getElementById('pmp_trace_timeline');
    if (sec && timeline && !timeline.innerHTML.trim()) {
      loadTrace();
    }
  }

  // Try on DOMContentLoaded
  document.addEventListener('DOMContentLoaded', tryInit);

  // Also try after a short delay in case Odoo renders late
  setTimeout(tryInit, 500);
  setTimeout(tryInit, 1500);

  /* ── Chat ──────────────────────────────────────────────────────────────── */
  let _vid = null;
  window.pmpOpenChat = function(vendorId, vendorName) {
    _vid = vendorId;
    const w = document.getElementById('pmp_chat_widget');
    if (!w) return;
    const n = document.getElementById('pmp_chat_vendor_name');
    if (n) n.textContent = vendorName;
    w.style.cssText = 'display:flex;flex-direction:column;';
    pmpLoadMsgs();
  };
  window.pmpCloseChat = function() {
    const w = document.getElementById('pmp_chat_widget');
    if (w) w.style.display = 'none';
  };
  window.pmpSendMsg = async function() {
    const input = document.getElementById('pmp_chat_input');
    const msg   = input?.value.trim();
    if (!msg || !_vid) return;
    input.value = '';
    appendBubble(msg, false);
    try {
      await fetch('/marketplace/chat/send', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ jsonrpc: '2.0', method: 'call', params: { vendor_id: _vid, message: msg } }),
      });
    } catch(e) {}
  };
  function appendBubble(text, isVendor) {
    const body = document.getElementById('pmp_chat_body');
    if (!body) return;
    body.querySelector('.pmp-chat-welcome')?.remove();
    const d = document.createElement('div');
    d.className = `pmp-chat-bubble ${isVendor ? 'pmp-chat-bubble-in' : 'pmp-chat-bubble-out'}`;
    d.innerHTML = `${text}<div class="pmp-chat-time">${isVendor ? '🏪' : 'You'} · ${new Date().toLocaleTimeString()}</div>`;
    body.appendChild(d);
    body.scrollTop = body.scrollHeight;
  }
  async function pmpLoadMsgs() {
    if (!_vid) return;
    try {
      const res  = await fetch('/marketplace/chat/messages', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ jsonrpc: '2.0', method: 'call', params: { vendor_id: _vid } }),
      });
      const data = (await res.json()).result || {};
      const body = document.getElementById('pmp_chat_body');
      if (data.messages?.length && body) {
        body.innerHTML = '';
        data.messages.forEach(m => appendBubble(m.body, m.is_vendor));
      }
    } catch(e) {}
  }
  document.addEventListener('keydown', e => {
    if (e.key === 'Enter' && document.activeElement?.id === 'pmp_chat_input') window.pmpSendMsg();
  });

})();

/* ── Vendor storefront tabs ──────────────────────────────────────────────── */
document.addEventListener('DOMContentLoaded', function () {
  const tabs = document.querySelectorAll('.mvs-tab');
  if (!tabs.length) return;
  tabs.forEach(tab => {
    tab.addEventListener('click', () => {
      tabs.forEach(t => t.classList.remove('active'));
      document.querySelectorAll('.mvs-tab-panel').forEach(p => p.classList.remove('active'));
      tab.classList.add('active');
      const panel = document.getElementById('mvs-tab-' + tab.dataset.tab);
      if (panel) panel.classList.add('active');
    });
  });

  const stars = document.querySelectorAll('.mvs-star');
  let selectedRating = 0;
  stars.forEach(star => {
    star.addEventListener('click', () => {
      selectedRating = +star.dataset.val;
      stars.forEach(s => s.classList.toggle('active', +s.dataset.val <= selectedRating));
    });
    star.addEventListener('mouseenter', () => {
      stars.forEach(s => s.classList.toggle('active', +s.dataset.val <= +star.dataset.val));
    });
    star.addEventListener('mouseleave', () => {
      stars.forEach(s => s.classList.toggle('active', +s.dataset.val <= selectedRating));
    });
  });

  window.mpSubmitReview = async function (vendorId) {
    const title = document.getElementById('mp_review_title')?.value.trim();
    const body  = document.getElementById('mp_review_body')?.value.trim();
    if (!selectedRating) { alert('Please select a rating.'); return; }
    try {
      await fetch('/marketplace/review/submit', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ jsonrpc: '2.0', method: 'call',
          params: { vendor_id: vendorId, rating: selectedRating, title, body } }),
      });
      location.reload();
    } catch(e) { alert('Could not submit review. Please try again.'); }
  };
});
