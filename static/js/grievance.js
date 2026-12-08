/* Grievance flow: details -> speak -> check text -> register. Talks to /api/grievance/* and /api/speak. No build step. */
(function () {
  const $ = (s, r) => (r || document).querySelector(s), $$ = (s) => [...document.querySelectorAll(s)];
  const t = (en, mr) => window.SS.t(en, mr);
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const MAX = 90, MIN = 3;
  const ERR = {
    invalid_name: ['Enter your full name.', 'तुमचे पूर्ण नाव टाका.'],
    invalid_phone: ['Enter a valid 10-digit mobile number.', '१० अंकी वैध मोबाईल क्रमांक टाका.'],
    consent_required: ['Please give consent to continue.', 'पुढे जाण्यासाठी संमती द्या.'],
    text_too_short: ['Please write a little more.', 'थोडे सविस्तर लिहा.'],
    not_marathi: ['Please speak in Marathi.', 'कृपया मराठीत बोला.'],
    not_marathi_text: ['The grievance must be in Marathi.', 'तक्रार मराठीतच हवी.'],
    audio_too_short: ['The recording is too short.', 'रेकॉर्डिंग खूप लहान आहे.'],
    audio_too_long: ['Keep the recording under 90 seconds.', 'रेकॉर्डिंग ९० सेकंदांपेक्षा कमी ठेवा.'],
    no_speech: ['Nothing could be heard. Record again.', 'काहीही ऐकू आले नाही. पुन्हा रेकॉर्ड करा.'],
    mic: ['The microphone could not be used. You can type instead.', 'माइक वापरता आला नाही. तुम्ही टाईप करू शकता.'],
    other: ['Something went wrong. Please try again.', 'काहीतरी चुकले. पुन्हा प्रयत्न करा.']
  };
  const state = { step: 1, name: '', phone: '', village: '', consent: false, wav: null, scheme: new URLSearchParams(location.search).get('scheme') || '' };

  function showError(n, code) {
    const el = $('#err' + n); el.hidden = !code;
    if (code) { const m = ERR[code] || ERR.other; el.textContent = t(m[0], m[1]); }
  }
  function go(n) {
    state.step = n;
    $$('.panel').forEach(p => p.classList.toggle('on', p.id === 'g' + n));
    $$('.stp[data-step]').forEach(s => s.classList.toggle('on', +s.dataset.step === n));
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }
  async function api(path, opts) {
    const r = await fetch(path, opts);
    const body = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error((body.detail && body.detail.code) || 'other');
    return body;
  }

  /* ---- spoken instructions ---- */
  let player;
  async function speak(text, b64) {
    if (player) player.pause();
    try {
      if (!b64) b64 = (await api('/api/speak', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text }) })).audio_b64;
    } catch (e) { b64 = null; }
    if (b64) { player = new Audio('data:audio/wav;base64,' + b64); player.play().catch(() => {}); return; }
    if ('speechSynthesis' in window) { const u = new SpeechSynthesisUtterance(text); u.lang = 'mr-IN'; speechSynthesis.cancel(); speechSynthesis.speak(u); }
  }
  $$('.say[data-say]').forEach(b => b.addEventListener('click', () => speak(b.dataset.say)));

  /* ---- step 1 ---- */
  $('#details').addEventListener('submit', ev => {
    ev.preventDefault();
    const f = ev.target.elements;
    state.name = f.namedItem('name').value.trim(); state.phone = f.namedItem('phone').value.trim();
    state.village = f.namedItem('village').value.trim(); state.consent = f.namedItem('consent').checked;
    const digits = state.phone.replace(/\D/g, '').replace(/^91(?=\d{10}$)/, '');
    const bad = state.name.length < 2 ? 'invalid_name' : !/^[6-9]\d{9}$/.test(digits) ? 'invalid_phone' : !state.consent ? 'consent_required' : null;
    showError(1, bad);
    if (!bad) go(2);
  });
  $$('[data-back]').forEach(b => b.addEventListener('click', () => go(+b.dataset.back)));

  /* ---- step 2: record, then convert to 16 kHz mono WAV ---- */
  async function toWav(blob) {
    const ctx = new (window.AudioContext || window.webkitAudioContext)();
    let decoded;
    try { decoded = await ctx.decodeAudioData(await blob.arrayBuffer()); } finally { ctx.close(); }
    const rate = 16000, off = new OfflineAudioContext(1, Math.max(1, Math.ceil(decoded.duration * rate)), rate);
    const src = off.createBufferSource(); src.buffer = decoded; src.connect(off.destination); src.start();
    const data = (await off.startRendering()).getChannelData(0);
    const view = new DataView(new ArrayBuffer(44 + data.length * 2));
    const str = (o, s) => [...s].forEach((c, i) => view.setUint8(o + i, c.charCodeAt(0)));
    str(0, 'RIFF'); view.setUint32(4, 36 + data.length * 2, true); str(8, 'WAVE'); str(12, 'fmt ');
    view.setUint32(16, 16, true); view.setUint16(20, 1, true); view.setUint16(22, 1, true); view.setUint32(24, rate, true);
    view.setUint32(28, rate * 2, true); view.setUint16(32, 2, true); view.setUint16(34, 16, true); str(36, 'data'); view.setUint32(40, data.length * 2, true);
    data.forEach((v, i) => { const s = Math.max(-1, Math.min(1, v)); view.setInt16(44 + i * 2, s < 0 ? s * 0x8000 : s * 0x7fff, true); });
    return new Blob([view], { type: 'audio/wav' });
  }

  const mic = $('#gMic'), stat = $('#gStat'), preview = $('#preview'), next = $('#toCheck');
  let rec = null, timer = null;
  const idle = () => { stat.textContent = t('Press to speak', 'बोलण्यासाठी दाबा'); };
  mic.addEventListener('click', async () => {
    if (rec) { rec.stop(); return; }
    showError(2, null);
    let stream;
    try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }); } catch (e) { showError(2, 'mic'); return; }
    const chunks = [], started = Date.now();
    rec = new MediaRecorder(stream);
    rec.ondataavailable = e => e.data.size && chunks.push(e.data);
    rec.onstop = async () => {
      clearInterval(timer); stream.getTracks().forEach(x => x.stop()); mic.classList.remove('rec');
      const type = rec.mimeType; rec = null; idle();
      if ((Date.now() - started) / 1000 < MIN) { showError(2, 'audio_too_short'); return; }
      try {
        state.wav = await toWav(new Blob(chunks, { type }));
        preview.src = URL.createObjectURL(state.wav); preview.hidden = false; next.disabled = false;
      } catch (e) { showError(2, 'mic'); }
    };
    rec.start(); mic.classList.add('rec');
    timer = setInterval(() => {
      const s = Math.floor((Date.now() - started) / 1000);
      stat.textContent = t('Recording', 'रेकॉर्ड होत आहे') + ' ' + s + ' / ' + MAX;
      if (s >= MAX) rec.stop();
    }, 250);
  });

  next.addEventListener('click', async () => {
    next.disabled = true; showError(2, null); stat.textContent = t('Turning it into text…', 'मजकुरात बदलत आहोत…');
    const fd = new FormData(); fd.append('audio', state.wav, 'grievance.wav');
    try {
      const r = await api('/api/grievance/transcribe', { method: 'POST', body: fd });
      $('#gText').value = r.transcript; $('#mockNote').hidden = !r.mock; go(3);
    } catch (e) { showError(2, e.message); } finally { next.disabled = false; idle(); }
  });
  $('#typeInstead').addEventListener('click', () => { $('#mockNote').hidden = true; go(3); $('#gText').focus(); });

  /* ---- step 3 -> 4 ---- */
  $('#register').addEventListener('click', async ev => {
    const btn = ev.currentTarget, fd = new FormData();
    ['name', 'phone', 'village', 'scheme'].forEach(k => fd.append(k, state[k]));
    fd.append('consent', state.consent); fd.append('transcript', $('#gText').value);
    if (state.wav) fd.append('audio', state.wav, 'grievance.wav');
    btn.disabled = true; showError(3, null);
    try { state.result = await api('/api/grievance/register', { method: 'POST', body: fd }); render(); go(4); }
    catch (e) { showError(3, e.message); } finally { btn.disabled = false; }
  });

  function render() {
    const g = state.result; if (!g) return;
    const pick = o => t(o.en, o.mr), na = v => (v === 'नमूद नाही' ? t('Not stated', v) : v);
    const rows = [[t('Department', 'विभाग'), pick(g.department)], [t('Location', 'ठिकाण'), na(g.location)], [t('Duration', 'कालावधी'), na(g.duration)], [t('Action requested', 'अपेक्षित कारवाई'), na(g.requested_action)]];
    $('#receipt').innerHTML = `<div class="gok"><b>${esc(t('Your grievance is registered', 'तुमची तक्रार नोंदवली गेली आहे'))}</b>
      <div class="row"><span class="gid">${esc(g.grievance_id)}</span><button class="say" type="button" id="readNo" aria-label="Listen"><svg class="i"><use href="#i-speaker"/></svg></button></div></div>
      ${g.analysis_mode === 'manual-review' ? `<p class="gnote">${esc(t('Automatic analysis was not available. An officer will review it.', 'स्वयंचलित विश्लेषण उपलब्ध नव्हते. अधिकारी तपासतील.'))}</p>` : ''}
      <div class="gchips"><span class="gchip">${esc(pick(g.category))}</span><span class="gchip ${esc(g.priority.key)}">${esc(pick(g.priority))}</span></div>
      <p lang="mr">${esc(g.summary_mr)}</p><dl class="gdl">${rows.map(r => `<div><dt>${esc(r[0])}</dt><dd>${esc(r[1])}</dd></div>`).join('')}</dl>`;
    $('#readNo').addEventListener('click', async () => {
      try { const r = await api('/api/grievance/' + g.grievance_id + '/speak'); speak(r.words, r.audio_b64); } catch (e) {}
    });
  }
  $('#again').addEventListener('click', () => location.reload());

  /* ---- scheme context, language ---- */
  async function schemeBadge() {
    if (!state.scheme) return;
    try {
      const x = (await api('/api/schemes')).find(s => s.id === state.scheme);
      if (x) { const el = $('#schemeBadge'); el.textContent = t('Scheme', 'योजना') + ': ' + t(x.name_en || x.id, x.name_mr || x.id); el.hidden = false; }
    } catch (e) {}
  }
  document.addEventListener('langchange', () => { if (!rec) idle(); render(); schemeBadge(); });
  idle(); schemeBadge();
})();
