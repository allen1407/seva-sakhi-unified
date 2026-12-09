/* Seva Sakhi guided demo, part 2: "Talk it through" dialogue, application card (print / WhatsApp), operator mode.
   Needs common.js + app.js (window.SSApp). Nothing typed or heard here is ever written to localStorage / sessionStorage. */
(function () {
  const A = window.SSApp; if (!A) return;
  const { $, $$, esc, toMr, state, speak, stopAudio, makeMic, renderVerdict, markDone, go } = A;
  const t = (en, mr) => SS.t(en, mr);
  const bi = (en, mr) => `<span class="en">${esc(en)}</span><span class="mr">${esc(mr)}</span>`;

  async function call(path, opts) {
    const r = await fetch(path, opts); let j = null;
    try { j = await r.json(); } catch (e) {}
    if (!r.ok) { const e = new Error((j && j.detail) || r.statusText); e.status = r.status; throw e; }
    return j;
  }
  const postJ = (p, b) => call(p, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(b) });

  /* =====================================================================
     1. Mode tabs (Talk it through / Fill it myself)
     ===================================================================== */
  let mode = 'talk', talkOk = true;
  function setMode(m) {
    if (m === 'talk' && !talkOk) m = 'form';
    mode = m;
    $('#talk').hidden = m !== 'talk'; $('#manual').hidden = m !== 'form';
    $$('#modeSeg [data-mode]').forEach(b => b.setAttribute('aria-selected', b.dataset.mode === m));
    document.dispatchEvent(new CustomEvent('ss-leave'));
    if (m !== 'talk') stopAudio();
  }
  $('#modeSeg').addEventListener('click', e => {
    const b = e.target.closest('[data-mode]'); if (!b) return;
    setMode(b.dataset.mode);
    const say = $$('#p3 .instr [data-say]').find(x => x.offsetParent !== null); if (say) speak(say.dataset.say);
  });
  $('#modeSeg').addEventListener('keydown', e => {
    if (e.key !== 'ArrowRight' && e.key !== 'ArrowLeft') return;
    const next = mode === 'talk' ? 'form' : 'talk'; if (next === 'talk' && !talkOk) return;
    setMode(next); $(next === 'talk' ? '#tabTalk' : '#tabForm').focus();
  });
  function disableTalk() {
    talkOk = false; $('#tabTalk').hidden = true; $('#modeSeg').hidden = true; setMode('form');
  }
  /* If the backend has no dialogue route, hide the new UI and keep the old flow. */
  (async function probe() {
    try {
      const r = await fetch('/openapi.json'); if (!r.ok) return;
      const j = await r.json(); if (j && j.paths && !j.paths['/api/dialog/start']) disableTalk();
    } catch (e) {}
  })();

  /* =====================================================================
     2. Dialogue
     ===================================================================== */
  const D = { sess: null, last: null, busy: false, needTyped: false, pending: '', seq: 0 };
  const chat = $('#dChat'), stat = $('#dStat'), inp = $('#dIn');
  const setStat = s => { stat.textContent = s; };
  const readyMsg = () => t('Press the microphone and answer, or type below.', 'माइक दाबून उत्तर द्या, किंवा खाली टाईप करा.');

  function bubble(cls, html) { const d = document.createElement('div'); d.className = 'msg ' + cls; d.innerHTML = html; chat.prepend(d); return d; }

  function setBusy(b) {
    D.busy = b;
    $$('#dMain button, #dMain input').forEach(x => { x.disabled = b; });
    $('#dMic').classList.toggle('busy', b);
    if (b) setStat(t('Understanding…', 'समजून घेत आहे…'));
  }

  function renderProgress(p) {
    const n = (p && +p.n) || 0, done = D.last && D.last.done;
    /* backend: progress.i = 1-based current question; equals n once finished. The card photo before them is one more question. */
    const cur = n ? (done ? n : Math.min(Math.max((+p.i || 1) - 1, 0), n)) : 0;
    const total = n + 1, at = n ? (done ? total : cur + 1) : 0;
    const dots = $('#dDots');
    if (n && total <= 14) dots.innerHTML = Array.from({ length: total }, (_, k) => `<i class="${k < at ? 'ok' : k === at && !done ? 'now' : ''}"></i>`).join('');
    else dots.innerHTML = n ? `<div class="bar"><i style="width:${100 * at / total}%"></i></div>` : '';
    $('#dCount').textContent = n ? (done ? t('All done', 'सर्व पूर्ण') : t(`Question ${at + 1} of ${total}`, `प्रश्न ${toMr(at + 1)} / ${toMr(total)}`)) : '';
  }
  function fmtValue(v) {
    if (typeof v === 'boolean') return t(v ? 'Yes' : 'No', v ? 'हो' : 'नाही');
    let s = String(v ?? '');
    if (/^\d{12}$/.test(s)) s = s.replace(/(\d{4})(?=\d)/g, '$1 ');
    return SS.lang() === 'mr' ? toMr(s) : s;
  }
  function renderQuestion(r) {
    const confirm = r.awaiting === 'confirm' && !r.done;
    const mr = confirm ? (r.confirm_prompt_mr || r.prompt_mr) : r.prompt_mr, en = confirm ? (r.confirm_prompt_en || r.prompt_en) : r.prompt_en;
    $('#dQmr').textContent = mr || ''; $('#dQen').textContent = en || '';
    const hm = r.help_mr || '', he = r.help_en || '';
    $('#dHelp').innerHTML = (hm || he) ? bi(he || hm, hm || he) : '';
    const cb = $('#dConfirm'); cb.hidden = !confirm;
    if (confirm) { $('#dVal').textContent = fmtValue(r.parsed && r.parsed.value); }
    D.needTyped = !!r.need_typed && !r.done;
    const form = $('#dTyped'); form.classList.toggle('attn', D.needTyped);
    inp.placeholder = D.needTyped ? t('Please type it here', 'कृपया येथे टाईप करा') : t('Or type your answer here', 'किंवा येथे उत्तर टाईप करा');
    inp.inputMode = D.needTyped ? 'numeric' : 'text';
    inp.setAttribute('aria-label', D.needTyped ? t('Type your answer (needed for this question)', 'उत्तर टाईप करा (या प्रश्नासाठी आवश्यक)') : t('Your answer', 'तुमचे उत्तर'));
    renderProgress(r.progress);
  }

  async function sayPrompt(mr, b64) {
    const my = ++D.seq; if (!mr && !b64) return;
    setStat(t('Speaking…', 'बोलत आहे…'));
    await speak(mr || '', b64);
    if (my === D.seq && !D.busy) setStat(readyMsg());
  }

  function show(r, typedText) {
    D.last = r; D.pending = '';
    const heard = r.heard || typedText || '';
    if (heard) bubble('me', esc(heard));
    if (r.done) return finish(r);
    const confirm = r.awaiting === 'confirm';
    const q = confirm ? (r.confirm_prompt_mr || r.prompt_mr) : r.prompt_mr, qe = confirm ? (r.confirm_prompt_en || r.prompt_en) : r.prompt_en;
    const miss = heard && r.understood === false ? `<div class="dnote">${bi("I did not catch that. Please try again.", 'मला समजले नाही. कृपया पुन्हा सांगा.')}</div>` : '';
    bubble('bot', `<div class="marathi-serif">${esc(q)}</div><div class="mut">${esc(qe)}</div>${miss}`);
    renderQuestion(r); setBusy(false);
    inp.value = '';
    if (D.needTyped) inp.focus();
    sayPrompt(q, r.audio_b64);
  }

  function finish(r) {
    const flags = r.flags || [];
    const v = { ok: !flags.some(f => f.severity === 'high'), flags };
    state.application = r.collected || null; state.lastVerdict = v; renderVerdict(v); markDone(3);
    bubble('bot', `<div class="marathi-serif">${esc(r.summary_mr || '')}</div><div class="mut">${esc(r.summary_en || '')}</div>`);
    $('#dMain').hidden = true; $('#dDone').hidden = false; setBusy(false); renderProgress(r.progress);
    $('#dAgain').focus({ preventScroll: true });
    $('#verdict').scrollIntoView({ behavior: 'smooth', block: 'start' });
    const spoken = r.summary_mr || (v.ok ? 'अर्ज सादर करण्यास तयार दिसतो.' : flags.map(f => f.mr).join(' '));
    sayPrompt(spoken, r.audio_b64);
  }

  /* Question 1 is the Aadhaar card photo (kept on the device); the spoken questions follow. */
  const needConsent = () => {
    if ($('#consent').classList.contains('ok')) return false;
    $('#consent').scrollIntoView({ behavior: 'smooth', block: 'center' });
    toast(t('Please read and agree first.', 'कृपया आधी वाचा आणि मान्य करा.'));
    speak('कृपया आधी वाचा आणि मला मान्य आहे हे बटण दाबा.'); return true;
  };
  const talkScan = SSReview.makeScanner($('#dScan'), () => startDialog());
  function askForCard() {
    if (needConsent()) return;
    state.aadhaar = null; $('#dStart').hidden = true; $('#dDone').hidden = true; talkScan.start();
  }
  const manualScan = SSReview.makeScanner($('#mScan'), taken => { $('#mScanOk').hidden = !state.aadhaar; });
  $('#mScanBtn').addEventListener('click', () => { if (!needConsent()) manualScan.start(); });

  async function startDialog() {
    if (needConsent()) return;
    const btn = $('#dBegin'); btn.disabled = true;
    try {
      const r = await postJ('/api/dialog/start', { scheme: state.scheme });
      D.sess = r.session_id; D.last = r;
      $('#dStart').hidden = true; $('#dDone').hidden = true; $('#dMain').hidden = false;
      renderQuestion(r); setBusy(false);
      bubble('bot', `<div class="marathi-serif">${esc(r.prompt_mr)}</div><div class="mut">${esc(r.prompt_en)}</div>`);
      sayPrompt(r.prompt_mr, r.audio_b64);
    } catch (e) {
      if (e.status === 404 || e.status === 501) { disableTalk(); toast(t('Talk mode is not available yet. Use the form.', 'बोलून तपासणे अजून उपलब्ध नाही. फॉर्म वापरा.')); }
      else toast(t('Could not start: ', 'सुरू करता आले नाही: ') + e.message);
    } finally { btn.disabled = false; if (!D.sess) $('#dStart').hidden = false; }
  }
  $('#dBegin').addEventListener('click', askForCard);

  async function turn(text, blob, alt) {
    if (D.busy || !D.sess) return;
    setBusy(true); D.pending = text || '';
    try {
      const fd = new FormData(); fd.append('session_id', D.sess);
      if (blob) { fd.append('audio', blob, 'speech.webm'); if (alt) fd.append('alt', alt); } else fd.append('text', text);
      const r = await call('/api/dialog/turn', { method: 'POST', body: fd });
      if (blob) SSVoice.live($('#dMic').closest('.micwrap')).set(r.heard || '');
      show(r, text);
    } catch (e) { setBusy(false); setStat(readyMsg()); toast(t('Something went wrong: ', 'काहीतरी चुकले: ') + e.message); }
  }
  async function typed(value) {
    if (D.busy || !D.sess) return;
    setBusy(true);
    try { show(await postJ('/api/dialog/typed', { session_id: D.sess, value }), value); }
    catch (e) { setBusy(false); setStat(readyMsg()); toast(t('Something went wrong: ', 'काहीतरी चुकले: ') + e.message); }
  }

  $('#dTyped').addEventListener('submit', e => {
    e.preventDefault(); const v = inp.value.trim(); if (!v) return;
    D.needTyped ? typed(v) : turn(v);
  });
  $('#dYes').addEventListener('click', () => turn('हो'));
  $('#dNo').addEventListener('click', () => turn('नाही'));
  $('#dSkip').addEventListener('click', () => turn('वगळा'));   /* assumption: backend treats "वगळा" as skip */
  $('#dBack').addEventListener('click', () => turn('मागे'));   /* assumption: backend treats "मागे" as go back */
  $('#dRepeat').addEventListener('click', () => {
    const r = D.last; if (!r) return;
    const c = r.awaiting === 'confirm';
    sayPrompt(c ? (r.confirm_prompt_mr || r.prompt_mr) : r.prompt_mr, null);
  });
  makeMic($('#dMic'), { status: setStat, guard: () => !D.busy && !!D.sess, onAudio: (b, alt) => turn(null, b, alt), onText: x => turn(x) });

  function resetDialog() {
    stopAudio(); D.sess = null; D.last = null; D.busy = false; D.needTyped = false; D.pending = ''; D.seq++;
    chat.innerHTML = ''; inp.value = ''; setStat(''); SSVoice.live($('#dMic').closest('.micwrap')).clear();
    $('#dStart').hidden = false; $('#dMain').hidden = true; $('#dDone').hidden = true; $('#dConfirm').hidden = true;
    talkScan.close(); manualScan.close(); $('#mScanOk').hidden = true;
    $('#dTyped').classList.remove('attn'); $('#dBegin').disabled = false;
    $$('#dMain button, #dMain input').forEach(x => { x.disabled = false; });
  }
  $('#dAgain').addEventListener('click', () => {
    resetDialog(); $('#verdict').innerHTML = ''; state.lastVerdict = null; state.application = null; state.aadhaar = null; $('#printCard').innerHTML = '';
    $$('.stp')[2].classList.remove('done'); $('#dBegin').focus();
  });
  A.clearHooks.push(() => { resetDialog(); $('#printCard').innerHTML = ''; });
  document.addEventListener('langchange', () => {
    if (D.last && D.sess && !D.last.done) { renderQuestion(D.last); }
    if (D.sess && !D.busy && !$('#dMain').hidden) setStat(readyMsg());
  });

  /* =====================================================================
     3. My application card: print + WhatsApp (never includes typed or spoken values)
     ===================================================================== */
  function schemeInfo() {
    const s = A.curScheme();
    return s ? { mr: s.name_mr || s.name_en, en: s.name_en || s.name_mr, sample: s.status === 'SAMPLE' }
             : { mr: 'लाडकी बहीण योजना', en: 'Ladki Bahin Yojana', sample: true };
  }
  /* Printed card and WhatsApp text must carry no personal values (names, ages, incomes): use generic wording. */
  const SAFE = {
    'R-NAME-MISMATCH': ['आधारवरील आणि बँक खात्यावरील नाव जुळत नाही. अर्ज नाकारला जाऊ शकतो; बँकेत किंवा आधारमध्ये नाव दुरुस्त करा.', 'Aadhaar and bank account names do not match; likely rejection. Correct one of them.'],
    'R-NAME-SPELLING': ['आधार आणि बँकेवरील नावाचे स्पेलिंग वेगळे आहे. अर्जात बँकेप्रमाणेच नाव लिहा.', 'Aadhaar and bank names are spelled differently or in different scripts. Make both match exactly on the form.'],
    'R-INCOME-CAP': ['कुटुंबाचे उत्पन्न योजनेच्या मर्यादेपेक्षा जास्त आहे. पात्रता तपासा.', "Family income is above the scheme's limit. Check eligibility."],
    'R-AGE-RANGE': ['वय योजनेच्या वयोमर्यादेबाहेर आहे. पात्रता तपासा.', "Age is outside the scheme's range. Check eligibility."]
  };
  function safeFlag(f) {
    if (SAFE[f.rule_id]) return { mr: SAFE[f.rule_id][0], en: SAFE[f.rule_id][1] };
    const scrub = x => String(x || '').replace(/\([^)]*['‘’][^)]*\)/g, '').replace(/\s{2,}/g, ' ').trim();
    const mr = scrub(f.mr), en = scrub(f.en);
    return /\d{3,}/.test(mr + en) ? { mr: 'तपशील स्क्रीनवर पाहा.', en: 'See the screen for details.' } : { mr, en };
  }
  const sevMr = s => s === 'high' ? 'आधी दुरुस्त करा' : 'तपासा', sevEn = s => s === 'high' ? 'Fix first' : 'Check';
  function buildCard() {
    const sc = schemeInfo(), v = state.lastVerdict || { flags: [] }, flags = v.flags || [], docs = state.checklist;
    const d = new Date(), date = `${String(d.getDate()).padStart(2, '0')}/${String(d.getMonth() + 1).padStart(2, '0')}/${d.getFullYear()}`;
    $('#printCard').innerHTML = `
      <div class="pc-head"><div class="pc-brand">सेवा सखी · Seva Sakhi</div><div class="pc-date">${esc(toMr(date))} · ${esc(date)}</div></div>
      <h1 class="pc-title">माझे अर्ज कार्ड<small>My application card</small></h1>
      <div class="pc-scheme"><b>${esc(sc.mr)}</b><span>${esc(sc.en)}</span></div>
      <h2>कागदपत्रे<small>Documents to carry</small></h2>
      ${docs.length ? '<ul class="pc-docs">' + docs.map((x, i) => `<li><span class="pc-box${state.done.has(i) ? ' on' : ''}">${state.done.has(i) ? '✓' : ''}</span><span>${esc(x)}</span></li>`).join('') + '</ul>'
                    : '<p class="pc-none">यादी आणली नाही. Document list not loaded.</p>'}
      <h2>आढळलेल्या अडचणी<small>Problems found</small></h2>
      ${flags.length ? flags.map(f => `<div class="pc-flag ${esc(f.severity)}"><div class="pc-sev">${esc(sevMr(f.severity))} · ${esc(sevEn(f.severity))}</div><div class="pc-mr">${esc(safeFlag(f).mr)}</div><div class="pc-en">${esc(safeFlag(f).en)}</div></div>`).join('')
                     : '<p class="pc-none">काहीही अडचण आढळली नाही. No problems found.</p>'}
      <p class="pc-foot">या कार्डवर कोणतीही वैयक्तिक माहिती (नाव, आधार क्रमांक) छापलेली नाही. No personal details are printed on this card.<br>अंतिम माहितीसाठी तुमच्या सेविकेला विचारा. Please confirm with your sevika.</p>`;
  }
  function waText() {
    const sc = schemeInfo(), flags = (state.lastVerdict && state.lastVerdict.flags) || [], docs = state.checklist;
    const L = [`सेवा सखी: ${sc.mr} / ${sc.en}`, ''];
    L.push(flags.length ? 'अडचणी / Problems:' : 'काही अडचण आढळली नाही / No problems found');
    flags.slice(0, 5).forEach(f => { const g = safeFlag(f); L.push(`• ${g.mr}`, `  ${g.en}`); });
    if (docs.length) { L.push('', 'कागदपत्रे / Documents:'); docs.slice(0, 8).forEach((x, i) => L.push(`${state.done.has(i) ? '✔' : '☐'} ${x}`)); }
    return L.join('\n');
  }
  document.addEventListener('click', e => {
    const b = e.target.closest('[data-act]'); if (!b) return;
    if (b.dataset.act === 'print') { buildCard(); setTimeout(() => window.print(), 60); }
    if (b.dataset.act === 'wa') window.open('https://wa.me/?text=' + encodeURIComponent(waText()), '_blank', 'noopener');
  });

  /* =====================================================================
     4. Operator / Anganwadi mode
     ===================================================================== */
  const OP_KEY = 'ss-op', IDLE_MS = 120000, WARN_MS = 20000;
  let opOn = false, last = Date.now();
  const opToast = $('#opToast');
  function isDirty() {
    return state.step !== 1 || state.checklist.length || state.done.size || $('#verdict').innerHTML || $('#convo').children.length ||
      D.sess || $('#q').value || $$('#shield input').some(x => x.type === 'checkbox' ? x.checked : x.value) || state.aadhaar || state.application;
  }
  function nextCitizen(auto) {
    A.clearAll(true); go(1); window.scrollTo({ top: 0 }); hideCountdown(); last = Date.now();
    toast(auto ? t('Cleared for the next person.', 'पुढच्या व्यक्तीसाठी साफ केले.') : t('Ready for the next citizen.', 'पुढचा नागरिक: सुरू करा.'));
  }
  function hideCountdown() { opToast.hidden = true; }
  function tick() {
    if (!opOn) return;
    if (D.busy) last = Date.now();
    const idle = Date.now() - last;
    if (!isDirty()) return hideCountdown();
    if (idle >= IDLE_MS) return nextCitizen(true);
    if (idle >= IDLE_MS - WARN_MS) {
      const n = Math.ceil((IDLE_MS - idle) / 1000);
      $('#opToastTxt').textContent = t(`Clearing for the next person… ${n}`, `पुढच्या व्यक्तीसाठी साफ करत आहे… ${toMr(n)}`);
      opToast.hidden = false;
    } else hideCountdown();
  }
  ['pointerdown', 'keydown', 'input', 'change', 'touchstart'].forEach(ev => document.addEventListener(ev, () => { last = Date.now(); if (opOn) hideCountdown(); }, { passive: true }));
  setInterval(tick, 1000);
  function setOp(on, save) {
    opOn = on; document.body.classList.toggle('op', on); $('#opToggle').checked = on; $('#nextCit').hidden = !on; last = Date.now();
    if (!on) hideCountdown();
    if (save) { try { localStorage.setItem(OP_KEY, on ? '1' : '0'); } catch (e) {} }
  }
  $('#opToggle').addEventListener('change', e => setOp(e.target.checked, true));
  $('#nextCit').addEventListener('click', () => nextCitizen(false));
  let saved = false; try { saved = localStorage.getItem(OP_KEY) === '1'; } catch (e) {}
  setOp(saved, false);
  document.addEventListener('langchange', () => { if (!opToast.hidden) tick(); });

  setMode('talk');
})();
