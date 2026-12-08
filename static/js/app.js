/* Seva Sakhi guided demo. Talks to /api/ask, /api/validate, /api/readback, /api/speak, /api/health. No build step. */
(function () {
  const $ = (s, r = document) => r.querySelector(s), $$ = (s, r = document) => [...r.querySelectorAll(s)];
  const t = (en, mr) => SS.t(en, mr);
  const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const DIG = ['शून्य', 'एक', 'दोन', 'तीन', 'चार', 'पाच', 'सहा', 'सात', 'आठ', 'नऊ'];
  const MDIG = '०१२३४५६७८९';
  const toMr = s => String(s).replace(/\d/g, d => MDIG[d]);
  const state = { schemes: [], scheme: 'ladki_bahin', health: null, checklist: [], done: new Set(), step: 1, kind: 'aadhaar', busy: false, lastVerdict: null };
  let currentAudio = null, sayBtn = null;

  async function api(path, opts) {
    const r = await fetch(path, opts);
    if (!r.ok) { let m = r.statusText; try { m = (await r.json()).detail || m; } catch (e) {} throw new Error(m); }
    return r.json();
  }
  const postJSON = (p, b) => api(p, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(b) });

  /* ---------- health badge ---------- */
  async function loadHealth() {
    const txt = $('#healthText'), dot = $('.dotlive');
    try {
      const h = state.health = await api('/api/health');
      const live = !h.mock_mode;
      const prov = h.providers && h.providers.stt && h.providers.stt !== 'mock' ? h.providers.stt : '';
      dot.className = 'dotlive ' + (live ? 'live' : 'demo');
      txt.textContent = live ? t('Live Marathi voice' + (prov ? ' · ' + prov : ''), 'थेट मराठी आवाज' + (prov ? ' · ' + prov : ''))
                             : t('Demo mode: typed questions, browser voice', 'डेमो मोड: टाईप केलेले प्रश्न, ब्राउझर आवाज');
    } catch (e) { txt.textContent = t('Server not reachable', 'सर्व्हर मिळत नाही'); }
  }
  document.addEventListener('langchange', loadHealth);

  /* ---------- speaking (server audio first, browser voice as fallback) ---------- */
  function stopAudio() {
    if (currentAudio) { currentAudio.pause(); currentAudio = null; }
    if ('speechSynthesis' in window) speechSynthesis.cancel();
    if (sayBtn) { sayBtn.classList.remove('playing'); sayBtn = null; }
  }
  function playB64(b64) {
    return new Promise((res, rej) => {
      const a = currentAudio = new Audio('data:audio/wav;base64,' + b64);
      a.onended = res; a.onerror = rej; a.play().catch(rej);
    });
  }
  function browserSpeak(text) {
    return new Promise((res, rej) => {
      if (!('speechSynthesis' in window)) return rej(new Error('no tts'));
      const voices = speechSynthesis.getVoices();
      const v = voices.find(x => /^mr/i.test(x.lang)) || voices.find(x => /^hi/i.test(x.lang));
      if (!v) return rej(new Error('no marathi voice'));
      const u = new SpeechSynthesisUtterance(text); u.voice = v; u.lang = v.lang; u.rate = .9;
      u.onend = res; u.onerror = rej; speechSynthesis.speak(u);
    });
  }
  async function speak(text, b64, btn) {
    stopAudio();
    if (btn) { sayBtn = btn; btn.classList.add('playing'); }
    try {
      if (!b64) { const r = await postJSON('/api/speak', { text }); b64 = r.audio_b64; }
      if (b64) await playB64(b64); else await browserSpeak(text);
    } catch (e) {
      try { await browserSpeak(text); }
      catch (e2) { toast(t('No Marathi voice available here. Use Chrome or Edge with a Marathi voice, or add a Bhashini / Sarvam key.', 'येथे मराठी आवाज उपलब्ध नाही. मराठी आवाज असलेले Chrome/Edge वापरा, किंवा Bhashini / Sarvam की जोडा.')); }
    } finally { if (btn) btn.classList.remove('playing'); }
  }
  document.addEventListener('click', e => {
    const b = e.target.closest('[data-say]'); if (b) speak(b.dataset.say, null, b);
  });

  /* ---------- stepper ---------- */
  function go(n) {
    state.step = n;
    $$('.panel').forEach(p => p.classList.toggle('on', p.id === 'p' + n));
    $$('.stp').forEach(s => s.classList.toggle('on', +s.dataset.go === n));
    window.scrollTo({ top: 0, behavior: 'smooth' });
    stopAudio();
  }
  document.addEventListener('click', e => { const b = e.target.closest('[data-go]'); if (b) go(+b.dataset.go); });
  const markDone = n => $(`.stp[data-go="${n}"]`).classList.add('done');

  /* ---------- step 1: ask ---------- */
  const EXAMPLES = [
    ['उत्पन्नाची मर्यादा किती आहे?', 'What is the income limit?'],
    ['मला कोणती कागदपत्रे लागतील?', 'Which documents do I need?'],
    ['वयाची अट काय आहे?', 'What is the age limit?'],
    ['ई-केवायसी का करावी?', 'Why do eKYC?']
  ];
  const curScheme = () => state.schemes.find(x => x.id === state.scheme) || null;
  function currentExamples() {
    const sc = curScheme(), ex = sc && Array.isArray(sc.examples) ? sc.examples.map(e => Array.isArray(e) ? e : [e.mr || e.q_mr, e.en || e.q_en || '']).filter(e => e[0]) : [];
    return ex.length ? ex : EXAMPLES;
  }
  function renderExamples() {
    $('#examples').innerHTML = currentExamples().map((e, i) => `<button class="chipbtn" data-ex="${i}"><span>${esc(e[0])}</span><small>${esc(e[1])}</small></button>`).join('');
  }
  renderExamples();
  document.addEventListener('click', e => { const b = e.target.closest('[data-ex]'); if (b) ask(currentExamples()[+b.dataset.ex][0]); });
  $('#typed').addEventListener('submit', e => { e.preventDefault(); const v = $('#q').value.trim(); if (v) { $('#q').value = ''; ask(v); } });
  function setPlaceholders() {
    $('#q').placeholder = t('Or type your question here', 'किंवा येथे प्रश्न टाईप करा');
    $('#rbv').placeholder = t('Type the number here', 'येथे आकडा टाईप करा');
  }
  document.addEventListener('langchange', () => { setPlaceholders(); setHint(); if (state.lastVerdict) renderVerdict(state.lastVerdict); });
  setPlaceholders();

  const convo = $('#convo');
  function bubble(cls, html) { const d = document.createElement('div'); d.className = 'msg ' + cls; d.innerHTML = html; convo.prepend(d); return d; }

  async function ask(text, blob) {
    if (state.busy) return; state.busy = true; setStatus(t('Finding your answer…', 'तुमचे उत्तर शोधत आहे…'));
    const me = text ? bubble('me', esc(text)) : null;
    const wait = bubble('bot thinking', esc(t('Thinking…', 'विचार करत आहे…')));
    try {
      const fd = new FormData(); if (blob) fd.append('audio', blob, 'speech.webm'); else fd.append('text', text);
      addScheme(fd);
      const r = await api('/api/ask', { method: 'POST', body: fd });
      wait.remove();
      if (blob && r.transcript) { if (me) me.remove(); bubble('me', esc(r.transcript)); }
      if (blob && !r.transcript) { bubble('bot', esc(r.answer)); return; }
      renderAnswer(r);
      if (r.checklist && r.checklist.length) { state.checklist = r.checklist; renderDocs(); }
      markDone(1);
      speak(r.answer, r.audio_b64);
    } catch (e) {
      wait.remove(); bubble('bot', esc(t('Something went wrong: ', 'काहीतरी चुकले: ') + e.message));
    } finally { state.busy = false; setStatus(''); }
  }
  function renderAnswer(r) {
    const src = r.found
      ? `<span class="src"><svg class="i" style="width:14px;height:14px"><use href="#i-book"/></svg>${esc(r.source || '')}</span>`
      : `<span class="src none"><svg class="i" style="width:14px;height:14px"><use href="#i-alert"/></svg>${esc(t('No source found', 'स्रोत सापडला नाही'))}</span>`;
    const low = r.found && r.confidence === 'low' ? `<span class="src none">${esc(t('Low match: please confirm with your sevika', 'कमी जुळणी: कृपया सेविकेकडून खात्री करा'))}</span>` : '';
    const el = bubble('bot', `<div>${esc(r.answer).replace(/\n/g, '<br>')}</div><div class="meta">${src}${low}<button class="say mini-say" aria-label="Listen"><svg class="i"><use href="#i-speaker"/></svg></button></div>`);
    $('.say', el).addEventListener('click', ev => speak(r.answer, r.audio_b64, ev.currentTarget));
    if (!r.found) el.insertAdjacentHTML('beforeend', `<a class="btn sm saffron" style="margin-top:10px" href="/grievance?scheme=${encodeURIComponent(state.scheme || '')}">${esc(t('Register a grievance', 'तक्रार नोंदवा'))}<span class="ic"><svg class="i"><use href="#i-arrow"/></svg></span></a>`);
  }
  const setStatus = s => { $('#micStatus').textContent = s; };

  /* ---------- microphone ---------- */
  const consent = $('#consent');
  try { if (sessionStorage.getItem('ss-consent')) consent.classList.add('ok'); } catch (e) {}
  $('#agree').addEventListener('click', () => { consent.classList.add('ok'); try { sessionStorage.setItem('ss-consent', '1'); } catch (e) {} });
  function useBrowserRecognition() { return state.health && state.health.mock_mode; }
  /* Shared recorder: used by the step-1 orb and the dialogue orb. o = { status(msg), guard()->bool, onAudio(blob), onText(str) } */
  function makeMic(orb, o) {
    let rec = null, stream = null, chunks = [], ctx = null, raf = 0, timer = 0, sr = null;
    const live = () => !!(rec || sr);
    function stop() {
      if (rec && rec.state !== 'inactive') rec.stop();
      if (sr) sr.stop();
      clearTimeout(timer); orb.classList.remove('rec');
    }
    function cleanup() {
      cancelAnimationFrame(raf); if (ctx) ctx.close().catch(() => {}); ctx = null;
      if (stream) stream.getTracks().forEach(x => x.stop()); stream = null; rec = null; orb.style.removeProperty('--lvl');
    }
    function meter(s) {
      try {
        ctx = new (window.AudioContext || window.webkitAudioContext)(); const an = ctx.createAnalyser(); an.fftSize = 256;
        ctx.createMediaStreamSource(s).connect(an); const buf = new Uint8Array(an.frequencyBinCount);
        (function tick() { an.getByteFrequencyData(buf); const v = buf.reduce((a, b) => a + b, 0) / buf.length / 255; orb.style.setProperty('--lvl', (v * 1.4).toFixed(2)); raf = requestAnimationFrame(tick); })();
      } catch (e) {}
    }
    function startBrowser() {
      const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
      if (!SR) return toast(t('Voice input needs a Bhashini or Sarvam key here. For now, tap an example or type.', 'आवाज-इनपुटसाठी येथे Bhashini किंवा Sarvam की लागते. सध्या उदाहरण निवडा किंवा टाईप करा.'));
      stopAudio();
      sr = new SR(); sr.lang = 'mr-IN'; sr.interimResults = false;
      let heard = '';
      sr.onresult = e => { heard = [...e.results].map(r => r[0].transcript).join(' '); };
      sr.onend = () => { sr = null; orb.classList.remove('rec'); if (heard) o.onText(heard); else o.status(''); };
      sr.onerror = () => { sr = null; orb.classList.remove('rec'); o.status(''); toast(t('Could not hear you. Try again or type.', 'ऐकू आले नाही. पुन्हा प्रयत्न करा किंवा टाईप करा.')); };
      sr.start(); orb.classList.add('rec'); o.status(t('Listening (browser voice, demo)…', 'ऐकत आहे (ब्राउझर आवाज, डेमो)…'));
    }
    orb.addEventListener('click', async () => {
      if (live()) return stop();
      if (o.guard && !o.guard()) return;
      if (useBrowserRecognition()) return startBrowser();
      try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }); }
      catch (e) { return toast(t('Microphone blocked. Allow it in the browser, or type your question.', 'माइक बंद आहे. ब्राउझरमध्ये परवानगी द्या, किंवा प्रश्न टाईप करा.')); }
      stopAudio();
      chunks = []; rec = new MediaRecorder(stream);
      rec.ondataavailable = e => e.data.size && chunks.push(e.data);
      rec.onstop = () => { const b = new Blob(chunks, { type: rec.mimeType || 'audio/webm' }); cleanup(); o.onAudio(b); };
      rec.start(); orb.classList.add('rec'); o.status(t('Listening… press again when done', 'ऐकत आहे… बोलून झाल्यावर पुन्हा दाबा'));
      meter(stream); timer = setTimeout(stop, 25000);
    });
    return { stop, live };
  }
  makeMic($('#mic'), {
    status: setStatus,
    guard: () => {
      if (!consent.classList.contains('ok')) { consent.scrollIntoView({ behavior: 'smooth', block: 'center' }); toast(t('Please read and agree first.', 'कृपया आधी वाचा आणि मान्य करा.')); return false; }
      return !state.busy;
    },
    onAudio: b => ask(null, b), onText: txt => ask(txt)
  });

  /* ---------- step 2: documents ---------- */
  const DEFAULT_DOCS = ['आधार कार्ड', 'बँक पासबुक (आधारशी जोडलेले)', 'उत्पन्नाचा दाखला', 'रहिवासी दाखला'];
  function renderDocs() {
    const list = state.checklist.length ? state.checklist : [];
    const ul = $('#docs');
    if (!list.length) { ul.innerHTML = `<li class="empty">${esc(t('No list yet. Press “Load document list”.', 'अजून यादी नाही. “कागदपत्रांची यादी आणा” दाबा.'))}</li>`; updateDocBar(); return; }
    ul.innerHTML = list.map((d, i) => `<li><label><input type="checkbox" data-d="${i}" ${state.done.has(i) ? 'checked' : ''}><span class="bx"><svg class="i" style="width:16px;height:16px"><use href="#i-check"/></svg></span><span>${esc(d)}</span></label></li>`).join('');
    updateDocBar();
  }
  function updateDocBar() {
    const n = state.checklist.length, k = [...state.done].filter(i => i < n).length;
    $('#docBar').style.width = n ? (100 * k / n) + '%' : '0';
    $('#docCount').textContent = n ? t(`${k} of ${n} ready`, `${toMr(k)} पैकी ${toMr(n)} तयार`) : '';
    if (n && k === n) markDone(2);
  }
  document.addEventListener('change', e => {
    const c = e.target.closest('[data-d]'); if (!c) return;
    c.checked ? state.done.add(+c.dataset.d) : state.done.delete(+c.dataset.d); updateDocBar();
  });
  $('#loadDocs').addEventListener('click', async () => {
    try {
      const fd = new FormData(); fd.append('text', 'मला कोणती कागदपत्रे लागतील?'); addScheme(fd);
      const r = await api('/api/ask', { method: 'POST', body: fd });
      state.checklist = (r.checklist && r.checklist.length) ? r.checklist : DEFAULT_DOCS; state.done.clear(); renderDocs();
      speak(state.checklist.join('. '), null);
    } catch (e) { toast(e.message); }
  });
  document.addEventListener('langchange', () => { renderDocs(); });
  renderDocs();

  /* ---------- step 3: Rejection Shield ---------- */
  const SAMPLE = { name_aadhaar: 'सुनीता पाटील', name_bank: 'Sunita Patil', age: 47, income: 300000, has_income_cert: false, ekyc_done: false, bank_dbt_linked: true };
  $('#sample').addEventListener('click', () => {
    const f = $('#shield'); Object.entries(SAMPLE).forEach(([k, v]) => { const el = f.elements[k]; if (!el) return; el.type === 'checkbox' ? el.checked = v : el.value = v; });
    toast(t('Example loaded. Press “Check my form”.', 'उदाहरण भरले. “माझा अर्ज तपासा” दाबा.'));
  });
  $('#shield').addEventListener('submit', async e => {
    e.preventDefault(); const f = e.target.elements;
    const num = v => v === '' ? null : Number(v);
    const body = { name_aadhaar: f.name_aadhaar.value.trim(), name_bank: f.name_bank.value.trim(), age: num(f.age.value), income: num(f.income.value),
      has_income_cert: f.has_income_cert.checked, ekyc_done: f.ekyc_done.checked, bank_dbt_linked: f.bank_dbt_linked.checked };
    try { state.lastVerdict = await postJSON('/api/validate' + schemeQS(), body); renderVerdict(state.lastVerdict); markDone(3); $('#verdict').scrollIntoView({ behavior: 'smooth', block: 'start' }); }
    catch (err) { toast(err.message); }
  });
  function renderVerdict(v) {
    const flags = v.flags || [], high = flags.filter(f => f.severity === 'high').length;
    const mrAll = flags.map(f => f.mr).join(' ');
    const head = v.ok
      ? { c: 'good', i: '#i-check', h: t('Looks ready to submit', 'अर्ज सादर करण्यास तयार दिसतो'), p: flags.length ? t('A few things to double-check below.', 'खाली काही गोष्टी पुन्हा तपासा.') : t('We found nothing that could get it rejected.', 'नाकारला जाण्यासारखे काही आढळले नाही.'), say: flags.length ? mrAll : 'अर्ज सादर करण्यास तयार दिसतो.' }
      : { c: 'bad', i: '#i-alert', h: t(`Fix ${high} thing${high > 1 ? 's' : ''} first`, `आधी ${toMr(high)} गोष्ट${high > 1 ? 'ी' : ''} दुरुस्त करा`), p: t('Your form could be rejected. Here is what to change.', 'तुमचा अर्ज नाकारला जाऊ शकतो. काय बदलायचे ते खाली आहे.'), say: mrAll };
    $('#verdict').innerHTML = `<div class="vhead ${head.c}"><span class="big"><svg class="i" style="width:26px;height:26px"><use href="${head.i}"/></svg></span><div style="flex:1"><h3>${esc(head.h)}</h3><p>${esc(head.p)}</p></div><button class="say" data-say="${esc(head.say)}" aria-label="Listen"><svg class="i"><use href="#i-speaker"/></svg></button></div>` +
      flags.map(f => {
        const first = t(f.en, f.mr), second = t(f.mr, f.en);
        return `<div class="flagc ${esc(f.severity)}"><span class="sev"><svg class="i"><use href="${f.severity === 'high' ? '#i-alert' : '#i-hash'}"/></svg></span><div style="flex:1"><b>${esc(first)}</b><p>${esc(second)}</p><div class="rid">${esc(f.rule_id)}${f.verified ? '' : ' · ' + esc(t('rule not yet verified', 'नियम अजून पडताळलेला नाही'))}</div></div><button class="say" data-say="${esc(f.mr)}" aria-label="Listen"><svg class="i"><use href="#i-speaker"/></svg></button></div>`;
      }).join('') +
      `<div class="rowbtn vact"><button class="btn saffron" data-act="print"><span class="en">Save / print my card</span><span class="mr">माझे कार्ड जतन / प्रिंट करा</span><span class="ic"><svg class="i"><use href="#i-doc"/></svg></span></button>` +
      `<button class="btn ghost" data-act="wa"><span class="en">Share on WhatsApp</span><span class="mr">WhatsApp वर शेअर करा</span><span class="ic"><svg class="i"><use href="#i-arrow"/></svg></span></button></div>`;
  }

  /* ---------- step 4: hear numbers ---------- */
  const HINTS = {
    aadhaar: ['Your 12-digit Aadhaar number, for example 1234 5678 9012.', 'तुमचा १२ अंकी आधार क्रमांक, उदा. १२३४ ५६७८ ९०१२.', '123456789012'],
    amount: ['An amount in rupees, for example 250000.', 'रुपयांतील रक्कम, उदा. २५००००.', '250000'],
    date: ['A date as day/month/year, for example 15/06/2025.', 'दिवस/महिना/वर्ष अशी तारीख, उदा. १५/०६/२०२५.', '15/06/2025']
  };
  function setHint() { const h = HINTS[state.kind]; $('#rbHint').textContent = t(h[0], h[1]); }
  setHint();
  document.addEventListener('click', e => {
    const b = e.target.closest('.tab'); if (!b) return;
    state.kind = b.dataset.kind; $$('.tab').forEach(x => x.classList.toggle('on', x === b));
    $('#rbv').value = ''; $('#readout').innerHTML = ''; setHint(); $('#rbv').focus();
  });
  $('#rb').addEventListener('submit', async e => {
    e.preventDefault(); const raw = $('#rbv').value.trim(); if (!raw) { $('#rbv').value = HINTS[state.kind][2]; return $('#rb').requestSubmit(); }
    try {
      const r = await postJSON('/api/readback', { kind: state.kind, value: raw });
      renderReadout(r, raw); markDone(4);
    } catch (err) { toast(t('That does not look like a valid ' + state.kind + '. Check and try again.', 'हे योग्य दिसत नाही. तपासून पुन्हा प्रयत्न करा.')); }
  });
  function renderReadout(r, raw) {
    const out = $('#readout'); let html = '';
    if (state.kind === 'aadhaar') {
      const d = raw.replace(/\D/g, '');
      html = '<div class="tiles">' + (d.match(/.{1,4}/g) || []).map(g => `<div class="grp">${[...g].map(x => `<div class="tile"><b>${MDIG[x]}</b><span>${DIG[x]}</span></div>`).join('')}</div>`).join('') + '</div>';
    } else if (state.kind === 'amount') {
      const n = Number(raw.replace(/[^\d.]/g, ''));
      html = `<div class="bigamt">₹ ${toMr(n.toLocaleString('en-IN'))}</div>`;
    } else {
      const m = raw.match(/\d+/g) || [];
      html = `<div class="chips">${m.slice(0, 3).map((x, i) => `<span>${toMr(x)} ${[t('day', 'दिवस'), t('month', 'महिना'), t('year', 'वर्ष')][i]}</span>`).join('')}</div>`;
    }
    html += `<div class="words"><button class="say" aria-label="Listen" id="rbSay"><svg class="i"><use href="#i-speaker"/></svg></button><p>${esc(r.words)}</p></div>`;
    out.innerHTML = html;
    const tiles = $$('.tile', out); tiles.forEach((tl, i) => setTimeout(() => tl.classList.add('in'), 40 * i));
    $('#rbSay').addEventListener('click', ev => playReadout(r, tiles, ev.currentTarget));
    playReadout(r, tiles, $('#rbSay'));
  }
  async function playReadout(r, tiles, btn) {
    let i = 0; tiles.forEach(x => x.classList.remove('hl'));
    const step = setInterval(() => { tiles.forEach(x => x.classList.remove('hl')); if (i < tiles.length) tiles[i++].classList.add('hl'); else clearInterval(step); }, 650);
    await speak(r.words, r.audio_b64, btn); clearInterval(step); tiles.forEach(x => x.classList.remove('hl'));
  }

  /* ---------- scheme picker ---------- */
  const SCHEME_KEY = 'ss-scheme';
  function addScheme(fd) { if (state.schemes.length) fd.append('scheme', state.scheme); }
  function schemeQS() { return state.schemes.length ? '?scheme=' + encodeURIComponent(state.scheme) : ''; }
  const clearHooks = [];
  function clearAll(full) {
    stopAudio();
    state.checklist = []; state.done.clear(); state.lastVerdict = null; state.busy = false;
    convo.innerHTML = ''; $('#verdict').innerHTML = ''; $$('.stp').forEach(x => x.classList.remove('done'));
    renderDocs(); renderExamples(); setStatus('');
    if (full) {
      $('#shield').reset(); $('#q').value = ''; $('#rbv').value = ''; $('#readout').innerHTML = '';
      try { sessionStorage.removeItem('ss-consent'); } catch (e) {}
      consent.classList.remove('ok');
    }
    clearHooks.forEach(h => h(!!full));
  }
  function renderSchemes() {
    const bar = $('#schemeBar'), seg = $('#schemeSeg');
    bar.hidden = state.schemes.length < 1;
    seg.innerHTML = state.schemes.map(sc => `<button role="radio" aria-checked="${sc.id === state.scheme}" data-scheme="${esc(sc.id)}"><span class="en">${esc(sc.name_en || sc.name_mr)}</span><span class="mr">${esc(sc.name_mr || sc.name_en)}</span>${sc.status === 'SAMPLE' ? '<em class="chip-s">SAMPLE</em>' : ''}</button>`).join('');
  }
  function setScheme(id) {
    const gl = document.getElementById('grievanceLink'); if (gl) gl.href = '/grievance?scheme=' + encodeURIComponent(id);
    if (id === state.scheme) return;
    state.scheme = id; try { sessionStorage.setItem(SCHEME_KEY, id); } catch (e) {}
    renderSchemes(); clearAll(false);
  }
  document.addEventListener('click', e => { const b = e.target.closest('[data-scheme]'); if (b) setScheme(b.dataset.scheme); });
  async function loadSchemes() {
    try {
      const list = await api('/api/schemes');
      if (!Array.isArray(list) || !list.length) throw new Error('none');
      state.schemes = list;
      let saved = null; try { saved = sessionStorage.getItem(SCHEME_KEY); } catch (e) {}
      state.scheme = list.some(x => x.id === saved) ? saved : (list.find(x => x.id === 'ladki_bahin') || list[0]).id;
      const gl = document.getElementById('grievanceLink'); if (gl) gl.href = '/grievance?scheme=' + encodeURIComponent(state.scheme);
      renderSchemes(); renderExamples();
    } catch (e) { state.schemes = []; $('#schemeBar').hidden = true; }
    document.dispatchEvent(new CustomEvent('schemesready'));
  }

  window.SSApp = { $, $$, esc, toMr, state, api, postJSON, speak, stopAudio, makeMic, renderVerdict, markDone, go, clearAll, clearHooks, curScheme, schemeQS };
  loadSchemes();
  loadHealth();
  if ('speechSynthesis' in window) speechSynthesis.getVoices();
})();
