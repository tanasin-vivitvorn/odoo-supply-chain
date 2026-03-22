/* Palmyra Marketplace — Frontend JS: Traceability + Chat + Reviews */
(function () {
  'use strict';

  /* ── Traceability Widget ──────────────────────────────────────────────── */
  const EVENT_CFG = {
    minting:    { icon: '🌱', cls: 'minting' },
    recreation: { icon: '🔄', cls: 'recreation' },
    spending:   { icon: '✅', cls: 'spending' },
  };
  const TRIGGERS = {
    po_confirmed: 'Purchase Order Confirmed',
    goods_receipt: 'Goods Receipt Validated',
    production_complete: 'Manufacturing Complete',
    so_confirmed: 'Sales Order Confirmed',
    delivery_dispatched: 'Delivery Dispatched',
    invoice_posted: 'Invoice Posted',
    invoice_paid: 'Invoice Paid',
    vendor_bill_paid: 'Vendor Bill Paid',
    workorder_complete: 'Work Order Step Complete',
  };

  function fmtDate(iso) {
    if (!iso) return '';
    return new Date(iso).toLocaleDateString('en-US', {
      year: 'numeric', month: 'short', day: 'numeric', hour: '2-digit', minute: '2-digit',
    });
  }

  function explorerUrl(hash, network) {
    const base = network === 'mainnet' ? 'https://cardanoscan.io' : 'https://preprod.cardanoscan.io';
    return `${base}/transaction/${hash}`;
  }

  function renderTimeline(events, el) {
    el.innerHTML = events.map(ev => {
      const cfg     = EVENT_CFG[ev.event_type] || { icon: '📌', cls: 'minting' };
      const trigger = TRIGGERS[ev.trigger] || ev.trigger_label || ev.trigger;
      const txLink  = ev.tx_hash
        ? `<a href="${explorerUrl(ev.tx_hash, ev.network)}" target="_blank" class="mp-trace-hash">🔗 ${ev.tx_hash.slice(0, 20)}…</a>`
        : '';
      const ipfsLink = ev.ipfs_cid
        ? `<a href="https://gateway.pinata.cloud/ipfs/${ev.ipfs_cid}" target="_blank" class="mp-trace-ipfs">IPFS</a>`
        : '';
      return `
        <div class="mp-trace-event">
          <div class="mp-trace-dot mp-trace-dot-${cfg.cls}">${cfg.icon}</div>
          <div class="mp-trace-content">
            <div class="mp-trace-label">
              ${trigger}
              <span class="mp-trace-badge mp-badge-${cfg.cls}">${ev.event_type}</span>
              <span class="mp-trace-badge mp-badge-${ev.state}">${ev.state}</span>
            </div>
            <div class="mp-trace-meta">${fmtDate(ev.confirmed_at || ev.created_at)}</div>
            <div>${txLink}${ipfsLink}</div>
          </div>
        </div>`;
    }).join('');
  }

  async function loadTraceability() {
    const widget   = document.getElementById('mp_traceability_widget');
    if (!widget) return;
    const loading  = document.getElementById('mp_trace_loading');
    const timeline = document.getElementById('mp_trace_timeline');
    const empty    = document.getElementById('mp_trace_empty');
    try {
      const res  = await fetch(`/marketplace/api/traceability/${widget.dataset.productId}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ jsonrpc: '2.0', method: 'call', params: {} }),
      });
      const data = (await res.json()).result || {};
      if (loading) loading.style.display = 'none';
      if (!data.events || !data.events.length) { if (empty) empty.style.display = 'block'; return; }
      if (timeline) { timeline.style.display = 'block'; renderTimeline(data.events, timeline); }
    } catch (e) {
      if (loading) loading.style.display = 'none';
      if (empty)   empty.style.display   = 'block';
    }
  }

  /* ── Chat Widget ──────────────────────────────────────────────────────── */
  const chatWidget = () => document.getElementById('mp_chat_widget');
  const vendorId   = () => chatWidget() ? parseInt(chatWidget().dataset.vendorId) : null;

  window.mpOpenChat = async function () {
    const w = chatWidget();
    if (!w) return;
    w.style.display = 'flex';
    w.style.flexDirection = 'column';
    await mpLoadMessages();
  };
  window.mpCloseChat = function () {
    const w = chatWidget();
    if (w) w.style.display = 'none';
  };

  window.mpSendMessage = async function () {
    const input = document.getElementById('mp_chat_input');
    const msg   = input ? input.value.trim() : '';
    if (!msg) return;
    input.value = '';
    try {
      await fetch('/marketplace/chat/send', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ jsonrpc: '2.0', method: 'call', params: { vendor_id: vendorId(), message: msg } }),
      });
      await mpLoadMessages();
    } catch (e) { console.warn('Chat send failed', e); }
  };

  async function mpLoadMessages() {
    const box = document.getElementById('mp_chat_messages');
    if (!box || !vendorId()) return;
    try {
      const res  = await fetch('/marketplace/chat/messages', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ jsonrpc: '2.0', method: 'call', params: { vendor_id: vendorId() } }),
      });
      const data = (await res.json()).result || {};
      box.innerHTML = (data.messages || []).map(m => `
        <div class="mp-chat-msg ${m.is_vendor ? 'mp-chat-msg-vendor' : 'mp-chat-msg-customer'}">
          ${m.body}
          <div class="mp-chat-msg-time">${m.is_vendor ? '🏪 Vendor' : 'You'} · ${new Date(m.date).toLocaleTimeString()}</div>
        </div>`).join('');
      box.scrollTop = box.scrollHeight;
    } catch (e) { console.warn('Chat load failed', e); }
  }

  // Enter key sends message
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Enter' && document.activeElement && document.activeElement.id === 'mp_chat_input') {
      window.mpSendMessage();
    }
  });

  /* ── Star Rating Selector ─────────────────────────────────────────────── */
  let selectedRating = 0;
  document.addEventListener('click', function (e) {
    if (e.target.classList.contains('mp-star')) {
      selectedRating = parseInt(e.target.dataset.val);
      document.querySelectorAll('.mp-star').forEach((s, i) => {
        s.classList.toggle('active', i < selectedRating);
      });
    }
  });

  window.mpSubmitReview = async function (vendorId) {
    if (!selectedRating) { alert('Please select a star rating.'); return; }
    const title = document.getElementById('mp_review_title').value.trim();
    const body  = document.getElementById('mp_review_body').value.trim();
    try {
      const res  = await fetch('/marketplace/review/submit', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ jsonrpc: '2.0', method: 'call',
          params: { vendor_id: vendorId, rating: selectedRating, title, body } }),
      });
      const data = (await res.json()).result || {};
      if (data.error) { alert(data.error); return; }
      alert('Thank you for your review!');
      location.reload();
    } catch (e) { alert('Failed to submit review. Please try again.'); }
  };

  /* ── Store Tabs ──────────────────────────────────────────────────────── */
  document.addEventListener('click', function (e) {
    const tab = e.target.closest('.mp-tab');
    if (!tab) return;
    e.preventDefault();
    document.querySelectorAll('.mp-tab').forEach(t => t.classList.remove('active'));
    tab.classList.add('active');
    const target = document.querySelector(tab.getAttribute('href'));
    if (target) target.scrollIntoView({ behavior: 'smooth', block: 'start' });
  });

  /* ── Init ────────────────────────────────────────────────────────────── */
  document.addEventListener('DOMContentLoaded', function () {
    loadTraceability();
  });
})();
