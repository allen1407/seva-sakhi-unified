/* Officer view: the key is checked by the server on every request. */
(function () {
  const $ = s => document.querySelector(s), t = (en, mr) => window.SS.t(en, mr);
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  let key = '', rows = [], player;
  const err = code => {
    const el = $('#oErr'); el.hidden = !code;
    if (code) el.textContent = code === 'unauthorized' ? t('Incorrect officer key.', 'चुकीची अधिकारी किल्ली.') : code === 'officer_disabled' ? t('Officer access is not configured.', 'अधिकारी प्रवेश सुरू केलेला नाही.') : t('Something went wrong.', 'काहीतरी चुकले.');
  };
  function render() {
    $('#list').innerHTML = rows.length ? rows.map(g => `<li><div class="top"><b>${esc(g.grievance_id)}</b><span class="gchip">${esc(t(g.category.en, g.category.mr))}</span><span class="gchip ${esc(g.priority.key)}">${esc(t(g.priority.en, g.priority.mr))}</span>
      ${g.has_audio ? `<button class="say" type="button" data-play="${esc(g.grievance_id)}" aria-label="Play recording"><svg class="i"><use href="#i-speaker"/></svg></button>` : ''}</div>
      <p class="mute">${esc(g.name)} · ${esc(g.phone)}${g.village ? ' · ' + esc(g.village) : ''}${g.scheme ? ' · ' + esc(g.scheme) : ''} · ${esc(new Date(g.submitted_at).toLocaleString('en-IN'))}</p>
      <p lang="mr">${esc(g.summary_mr)}</p><details><summary>${esc(t('Full text', 'पूर्ण मजकूर'))}</summary><p lang="mr">${esc(g.transcript)}</p><p class="mute">${esc(g.transcript_english)}</p></details></li>`).join('')
      : `<li>${esc(t('No grievances yet.', 'अजून कोणतीही तक्रार नाही.'))}</li>`;
    document.querySelectorAll('[data-play]').forEach(b => b.addEventListener('click', async () => {
      const r = await fetch('/api/grievance/officer/' + b.dataset.play + '/audio', { headers: { 'X-Officer-Key': key } });
      if (!r.ok) return err('other');
      if (player) player.pause();
      player = new Audio(URL.createObjectURL(await r.blob())); player.play().catch(() => {});
    }));
  }
  $('#keyForm').addEventListener('submit', async ev => {
    ev.preventDefault(); key = $('#key').value; err(null);
    const r = await fetch('/api/grievance/officer/list', { headers: { 'X-Officer-Key': key } });
    const body = await r.json().catch(() => ({}));
    if (!r.ok) { $('#list').innerHTML = ''; return err((body.detail && body.detail.code) || 'other'); }
    rows = body; render();
  });
  document.addEventListener('langchange', () => { if (rows.length) render(); });
})();
