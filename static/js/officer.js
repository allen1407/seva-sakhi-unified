/* Officer dashboard: summary, filters, search, CSV. The key is checked by the server on every request and kept only in this page's memory. */
(function () {
  const $ = s => document.querySelector(s);
  const t = (en, mr) => window.SS.t(en, mr);
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const bi = (en, mr) => `<span class="en">${esc(en)}</span><span class="mr">${esc(mr)}</span>`;
  const RANK = { critical: 0, high: 1, medium: 2, low: 3 };
  const PRI = [['all', 'All', 'सर्व'], ['critical', 'Critical', 'अत्यंत तातडीची'], ['high', 'High', 'तातडीची'], ['medium', 'Medium', 'मध्यम'], ['low', 'Low', 'कमी']];
  let key = '', rows = [], player, names = {}, f = { pri: 'all', q: '', scheme: '', cat: '' };

  const err = code => {
    const el = $('#oErr'); el.hidden = !code;
    if (code) el.textContent = code === 'unauthorized' ? t('Incorrect officer key.', 'चुकीची अधिकारी किल्ली.') : code === 'officer_disabled' ? t('Officer access is not configured.', 'अधिकारी प्रवेश सुरू केलेला नाही.') : t('Something went wrong.', 'काहीतरी चुकले.');
  };
  const scheme = id => { const n = names[id]; return n ? t(n.en, n.mr) : (id || ''); };
  const ago = iso => {
    const m = Math.max(0, Math.round((Date.now() - new Date(iso)) / 60000));
    if (m < 1) return t('just now', 'आत्ताच');
    if (m < 60) return t(`${m} min ago`, `${m} मिनिटांपूर्वी`);
    if (m < 1440) return t(`${Math.round(m / 60)} h ago`, `${Math.round(m / 60)} तासांपूर्वी`);
    return t(`${Math.round(m / 1440)} d ago`, `${Math.round(m / 1440)} दिवसांपूर्वी`);
  };
  const when = iso => new Date(iso).toLocaleString('en-IN', { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });
  const catKey = g => g.category.en;

  /* ---------- parts ---------- */
  function stats() {
    const hot = rows.filter(g => RANK[g.priority.key] <= 1).length;
    const today = rows.filter(g => new Date(g.submitted_at).toDateString() === new Date().toDateString()).length;
    const rec = rows.filter(g => g.has_audio).length;
    const tile = (cls, en, mr, n, sub) => `<div class="ostat ${cls}"><small>${bi(en, mr)}</small><b>${n}</b>${sub ? `<div class="sub">${sub}</div>` : ''}</div>`;
    $('#stats').innerHTML = tile('', 'Total grievances', 'एकूण तक्रारी', rows.length)
      + tile('hot', 'Urgent', 'तातडीच्या', hot, bi('critical + high', 'अत्यंत तातडीच्या + तातडीच्या'))
      + tile('', 'Today', 'आज', today)
      + tile('', 'With recording', 'रेकॉर्डिंगसह', rec);
  }
  function filters() {
    const count = k => k === 'all' ? rows.length : rows.filter(g => g.priority.key === k).length;
    $('#pri').innerHTML = PRI.map(([k, en, mr]) => `<button type="button" role="radio" aria-checked="${f.pri === k}" data-pri="${k}">${bi(en, mr)} <span class="n">${count(k)}</span></button>`).join('');
    const sch = [...new Set(rows.map(g => g.scheme).filter(Boolean))];
    $('#fScheme').innerHTML = `<option value="">${esc(t('All schemes', 'सर्व योजना'))}</option>` + sch.map(id => `<option value="${esc(id)}"${f.scheme === id ? ' selected' : ''}>${esc(scheme(id))}</option>`).join('');
    const cats = new Map(rows.map(g => [catKey(g), g.category]));
    $('#fCat').innerHTML = `<option value="">${esc(t('All categories', 'सर्व प्रकार'))}</option>` + [...cats].map(([k, c]) => `<option value="${esc(k)}"${f.cat === k ? ' selected' : ''}>${esc(t(c.en, c.mr))}</option>`).join('');
  }
  const visible = () => {
    const q = f.q.trim().toLowerCase();
    return rows.filter(g => (f.pri === 'all' || g.priority.key === f.pri) && (!f.scheme || g.scheme === f.scheme) && (!f.cat || catKey(g) === f.cat)
      && (!q || [g.grievance_id, g.name, g.phone, g.village, g.summary_mr, g.summary_en, g.transcript, scheme(g.scheme)].join(' ').toLowerCase().includes(q)))
      .sort((a, b) => (RANK[a.priority.key] ?? 9) - (RANK[b.priority.key] ?? 9) || new Date(b.submitted_at) - new Date(a.submitted_at));
  };
  function card(g) {
    const pri = g.priority.key;
    return `<li class="gcard ${esc(pri)}">
      <div class="top"><span class="gid2">${esc(g.grievance_id)}</span><span class="gchip ${esc(pri)}">${esc(t(g.priority.en, g.priority.mr))}</span><span class="ago" title="${esc(when(g.submitted_at))}">${esc(ago(g.submitted_at))}</span></div>
      <div class="who"><b>${esc(g.name)}</b><a href="tel:${esc(g.phone)}">${esc(g.phone)}</a>${g.village ? `<span>${esc(g.village)}</span>` : ''}${g.scheme ? `<span>${esc(scheme(g.scheme))}</span>` : ''}</div>
      <p class="sum" lang="mr">${esc(g.summary_mr)}</p>
      ${g.summary_en ? `<p class="sum-en">${esc(g.summary_en)}</p>` : ''}
      ${g.requested_action ? `<p class="ask"><b>${esc(t('Wants', 'अपेक्षा'))}</b>${esc(g.requested_action)}</p>` : ''}
      <details><summary>${esc(t('Full text', 'पूर्ण मजकूर'))}</summary><p lang="mr">${esc(g.transcript)}</p>${g.transcript_english ? `<p class="mute">${esc(g.transcript_english)}</p>` : ''}</details>
      <div class="foot"><span class="gchip">${esc(t(g.category.en, g.category.mr))}</span><span class="gchip">${esc(t(g.department.en, g.department.mr))}</span>
        ${g.has_audio ? `<button class="say" type="button" data-play="${esc(g.grievance_id)}" aria-label="${esc(t('Play recording', 'रेकॉर्डिंग ऐका'))}" title="${esc(t('Play recording', 'रेकॉर्डिंग ऐका'))}"><svg class="i"><use href="#i-speaker"/></svg></button>` : ''}</div></li>`;
  }
  function list() {
    const v = visible();
    $('#count').textContent = t(`Showing ${v.length} of ${rows.length}`, `${rows.length} पैकी ${v.length} दाखवत आहे`);
    $('#list').innerHTML = v.length ? v.map(card).join('')
      : `<li class="oempty">${rows.length ? esc(t('No grievance matches these filters.', 'या निवडीशी जुळणारी तक्रार नाही.')) : esc(t('No grievances yet.', 'अजून कोणतीही तक्रार नाही.'))}</li>`;
  }
  const render = () => { stats(); filters(); list(); };

  /* ---------- data ---------- */
  async function load() {
    const r = await fetch('/api/grievance/officer/list', { headers: { 'X-Officer-Key': key } });
    const body = await r.json().catch(() => ({}));
    if (!r.ok) { lock(); err((body.detail && body.detail.code) || 'other'); return false; }
    rows = body; render(); return true;
  }
  function lock() { key = ''; rows = []; $('#key').value = ''; $('#board').hidden = true; $('#lock').hidden = false; if (player) player.pause(); }
  fetch('/api/schemes').then(r => r.json()).then(l => { l.forEach(s => { names[s.id] = { en: s.name_en, mr: s.name_mr }; }); if (rows.length) render(); }).catch(() => {});

  $('#keyForm').addEventListener('submit', async ev => {
    ev.preventDefault(); key = $('#key').value; err(null);
    if (await load()) { $('#lock').hidden = true; $('#board').hidden = false; }
  });
  $('#lockBtn').addEventListener('click', lock);
  $('#refresh').addEventListener('click', load);
  $('#q').addEventListener('input', e => { f.q = e.target.value; list(); });
  $('#fScheme').addEventListener('change', e => { f.scheme = e.target.value; list(); });
  $('#fCat').addEventListener('change', e => { f.cat = e.target.value; list(); });
  $('#pri').addEventListener('click', e => { const b = e.target.closest('[data-pri]'); if (!b) return; f.pri = b.dataset.pri; filters(); list(); });
  $('#list').addEventListener('click', async e => {
    const b = e.target.closest('[data-play]'); if (!b) return;
    const r = await fetch('/api/grievance/officer/' + b.dataset.play + '/audio', { headers: { 'X-Officer-Key': key } });
    if (!r.ok) return window.toast(t('The recording could not be played.', 'रेकॉर्डिंग ऐकवता आली नाही.'));
    if (player) player.pause();
    player = new Audio(URL.createObjectURL(await r.blob())); player.play().catch(() => {});
  });
  $('#csv').addEventListener('click', () => {
    const cell = v => `"${String(v ?? '').replace(/^([=+\-@])/, "'$1").replace(/"/g, '""')}"`;  // a leading = + - @ would run as a formula in Excel
    const head = ['ID', 'Submitted', 'Priority', 'Category', 'Department', 'Name', 'Phone', 'Village', 'Scheme', 'Summary (Marathi)', 'Summary (English)', 'Wants', 'Full text'];
    const body = visible().map(g => [g.grievance_id, g.submitted_at, g.priority.en, g.category.en, g.department.en, g.name, g.phone, g.village, g.scheme, g.summary_mr, g.summary_en, g.requested_action, g.transcript].map(cell).join(','));
    const url = URL.createObjectURL(new Blob(['﻿' + [head.map(cell).join(','), ...body].join('\r\n')], { type: 'text/csv;charset=utf-8' }));
    const a = Object.assign(document.createElement('a'), { href: url, download: 'grievances.csv' }); a.click(); URL.revokeObjectURL(url);
  });
  document.addEventListener('langchange', () => { if (rows.length) render(); });
})();
