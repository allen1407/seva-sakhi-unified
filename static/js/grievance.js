/* Grievance: consent, then either a spoken conversation (one question at a time) or a form. Talks to /api/grievance/*. No build step. */
(function () {
  const $ = (s, r) => (r || document).querySelector(s), $$ = s => [...document.querySelectorAll(s)];
  const t = (en, mr) => window.SS.t(en, mr);
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const DIGITS = ['शून्य', 'एक', 'दोन', 'तीन', 'चार', 'पाच', 'सहा', 'सात', 'आठ', 'नऊ'];
  const mrDigits = s => String(s).replace(/\d/g, d => '०१२३४५६७८९'[d]);
  const say = (text, btn) => SSVoice.say(text, { btn });
  const MAX = 90;
  const ERR = {
    invalid_name: ['Enter your full name.', 'तुमचे पूर्ण नाव टाका.'],
    invalid_phone: ['Enter a valid 10-digit mobile number.', '१० अंकी वैध मोबाईल क्रमांक टाका.'],
    consent_required: ['Please agree first.', 'कृपया आधी मान्य करा.'],
    text_too_short: ['Please say a little more about the grievance.', 'तक्रार थोडी सविस्तर सांगा.'],
    not_marathi: ['Please speak in Marathi.', 'कृपया मराठीत बोला.'],
    not_scheme: ['This page is only for problems with this scheme. For other complaints, open Grievance from the home page.', 'येथे फक्त या योजनेबद्दलची तक्रार नोंदवता येते. इतर तक्रारीसाठी मुख्य पानावरील तक्रार नोंदणी वापरा.'],
    not_marathi_text: ['The grievance must be in Marathi.', 'तक्रार मराठीतच हवी.'],
    audio_too_short: ['The recording is too short.', 'रेकॉर्डिंग खूप लहान आहे.'],
    audio_too_long: ['Keep the recording under 90 seconds.', 'रेकॉर्डिंग ९० सेकंदांपेक्षा कमी ठेवा.'],
    no_speech: ['Nothing could be heard. Try again.', 'काहीही ऐकू आले नाही. पुन्हा बोला.'],
    not_understood: ['I did not catch that. Please try again.', 'मला समजले नाही. कृपया पुन्हा सांगा.'],
    mic: ['The microphone could not be used. Please type instead.', 'माइक वापरता आला नाही. कृपया टाईप करा.'],
    other: ['Something went wrong. Please try again.', 'काहीतरी चुकले. पुन्हा प्रयत्न करा.']
  };
  const QUESTIONS = [
    { f: 'name', mr: 'तुमचे पूर्ण नाव सांगा.', en: 'Tell me your full name.' },
    { f: 'phone', mr: 'तुमचा दहा अंकी मोबाईल क्रमांक सांगा. एकेक अंक सावकाश बोला.', en: 'Tell me your 10-digit mobile number, one digit at a time.' },
    { f: 'village', mr: 'तुमचे गाव किंवा वाडी कोणती? सांगायचे नसल्यास वगळा म्हणा.', en: 'Which is your village or area? Say skip if you prefer not to.' },
    { f: 'problem', mr: 'आता तुमची तक्रार सांगा. बोलताना सांगा: समस्या काय आहे, कुठे आहे, कधीपासून आहे, आणि तुम्हाला काय हवे आहे. बोलून झाल्यावर माइक पुन्हा दाबा.', en: 'Now tell your grievance: what it is, where, since when, and what you want done. Press the mic again when you finish.' }
  ];
  const state = { scheme: new URLSearchParams(location.search).get('scheme') || '', result: null, busy: false };
  /* Opened from scheme help (?scheme=): the questions and tips are about that scheme only. */
  if (state.scheme) {
    const ask = 'या योजनेबद्दल तुमची काय तक्रार आहे? सांगा: अर्ज नाकारला का, पैसे आले नाहीत का, कागदपत्र किंवा ई-केवायसीची अडचण आहे का, आणि कधीपासून.';
    Object.assign(QUESTIONS[3], { mr: ask + ' बोलून झाल्यावर माइक पुन्हा दाबा.', en: 'What is your problem with this scheme: rejected application, money not received, a document or eKYC problem, and since when? Press the mic again when you finish.' });
    const bi = (en, mr) => `<span class="en">${en}</span><span class="mr">${mr}</span>`;
    const chips = [['Application rejected', 'अर्ज नाकारला'], ['Money not received', 'पैसे आले नाहीत'], ['Document or eKYC problem', 'कागदपत्र / ई-केवायसी अडचण'], ['Since when', 'कधीपासून']];
    $$('.tips').forEach(box => {
      box.querySelectorAll(':scope > span').forEach(x => x.remove());
      const sayBtn = box.querySelector('.say'); sayBtn.dataset.say = ask;
      chips.forEach(c => { const el = document.createElement('span'); el.innerHTML = bi(c[0], c[1]); box.insertBefore(el, sayBtn); });
    });
    $('.app-head h1').innerHTML = bi('A problem with your scheme?', 'योजनेबद्दल अडचण आहे?');
    $('.app-head .lede').innerHTML = bi('Only for complaints about this scheme: application, money, documents or eKYC.', 'फक्त या योजनेबद्दलच्या तक्रारी: अर्ज, पैसे, कागदपत्रे किंवा ई-केवायसी.');
  }
  const talk = { i: 0, confirming: false, answers: {}, pending: '', pendingAudio: null };

  async function api(path, opts) {
    const r = await fetch(path, opts), body = await r.json().catch(() => ({}));
    if (!r.ok) throw new Error((body.detail && body.detail.code) || 'other');
    return body;
  }
  function showError(id, code) {
    const el = $(id); el.hidden = !code;
    if (code) { const m = ERR[code] || ERR.other; el.textContent = t(m[0], m[1]); }
  }

  /* ---------- consent ---------- */
  const consent = $('#consent');
  const agreed = () => consent.classList.contains('ok');
  try { if (sessionStorage.getItem('ss-gconsent')) consent.classList.add('ok'); } catch (e) {}
  $('#agree').addEventListener('click', () => {
    consent.classList.add('ok'); try { sessionStorage.setItem('ss-gconsent', '1'); } catch (e) {}
    say('धन्यवाद. बोलून तक्रार नोंदवण्यासाठी पहिले बटण दाबा. स्वतः भरण्यासाठी दुसरे बटण दाबा.');
  });
  function needConsent() {
    if (agreed()) return false;
    consent.scrollIntoView({ behavior: 'smooth', block: 'center' });
    window.toast(t('Please read and agree first.', 'कृपया आधी वाचा आणि मान्य करा.'));
    say('कृपया आधी वाचा आणि मला मान्य आहे हे बटण दाबा.');
    return true;
  }
  $$('.say[data-say]').forEach(b => b.addEventListener('click', () => say(b.dataset.say, b)));

  /* ---------- tabs ---------- */
  $('#modeSeg').addEventListener('click', e => {
    const b = e.target.closest('[data-mode]'); if (!b) return;
    const form = b.dataset.mode === 'form';
    $('#talk').hidden = form; $('#manual').hidden = !form;
    $$('#modeSeg [data-mode]').forEach(x => x.setAttribute('aria-selected', x === b));
    if (form) say($('#manual .instr [data-say]').dataset.say);
    else if (!$('#dStart').hidden) $('#dBegin').click();  // the first button starts the questions straight away
    else ask(false);
  });

  /* ---------- recording: WAV for the server, live captions for the person ---------- */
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
  function makeMic(orb, stat, errId, onWav) {
    const cap = SSVoice.live(orb.closest('.micwrap'));
    let rec = null, timer = null, opening = false;
    const idle = () => { stat.textContent = t('Press the microphone and speak', 'माइक दाबून बोला'); };
    orb.addEventListener('click', async () => {
      if (rec) { rec.stop(); return; }
      if (opening || state.busy || needConsent()) return;
      showError(errId, null); SSVoice.stop();
      let stream; opening = true;
      try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }); } catch (e) { showError(errId, 'mic'); return; } finally { opening = false; }
      const chunks = [], started = Date.now();
      rec = new MediaRecorder(stream);
      rec.ondataavailable = e => e.data.size && chunks.push(e.data);
      rec.onstop = async () => {
        clearInterval(timer); cap.stop(); stream.getTracks().forEach(x => x.stop()); orb.classList.remove('rec');
        const type = rec.mimeType; rec = null; stat.textContent = t('Understanding…', 'समजून घेत आहे…');
        orb.classList.add('busy'); orb.disabled = true;
        const alt = cap.heard();
        try { await onWav(await toWav(new Blob(chunks, { type })), cap, alt); }
        catch (e) { const code = e.message in ERR ? e.message : 'other'; showError(errId, code); say(ERR[code][1]); }
        orb.classList.remove('busy'); orb.disabled = false; idle();
      };
      rec.start(); orb.classList.add('rec'); cap.start();
      timer = setInterval(() => {
        const s = Math.floor((Date.now() - started) / 1000);
        stat.textContent = t('Listening… press again when done', 'ऐकत आहे… झाल्यावर पुन्हा दाबा') + ' (' + s + ')';
        if (s >= MAX && rec && rec.state === 'recording') rec.stop();
      }, 250);
    });
    idle();
    document.addEventListener('langchange', () => { if (!rec) idle(); });
    return cap;
  }
  function understand(field, { wav, text, alt }) {
    const fd = new FormData(); fd.append('field', field);
    if (wav) { fd.append('audio', wav, 'answer.wav'); if (alt) fd.append('alt', alt); } else fd.append('text', text);
    return api('/api/grievance/answer', { method: 'POST', body: fd });
  }
  const noSpeechHere = () => window.toast(t('Speech is not available here. Please type.', 'येथे आवाज उपलब्ध नाही. कृपया टाईप करा.'));

  /* ---------- spoken conversation ---------- */
  const field = () => (talk.confirming ? 'confirm' : QUESTIONS[talk.i].f);
  const talkCap = makeMic($('#dMic'), $('#dStat'), '#dErr', async (wav, cap, alt) => {
    const r = await understand(field(), { wav, alt });
    cap.set(r.heard);
    if (r.mock) return noSpeechHere();
    handle(r, wav);
  });

  function confirmText() {
    const f = QUESTIONS[talk.i].f;
    const value = f === 'phone' ? [...talk.pending].map(d => DIGITS[d]).join(' ') : talk.pending;
    const lead = { name: 'तुमचे नाव', phone: 'तुमचा मोबाईल क्रमांक', village: 'तुमचे गाव', problem: 'तुम्ही अशी तक्रार सांगितली' }[f];
    return `${lead}: ${value}. बरोबर आहे का? हो किंवा नाही सांगा.` + (f === 'problem' ? ' हो म्हटल्यावर तक्रार नोंदवली जाईल.' : '');
  }
  /* Shows the current question (or its confirmation) and reads it aloud. */
  function ask(clearCaption = true) {
    const q = QUESTIONS[talk.i];
    if (clearCaption) talkCap.clear();
    showError('#dErr', null);
    $('#dQmr').textContent = talk.confirming ? 'हे बरोबर आहे का?' : q.mr;
    $('#dQen').textContent = talk.confirming ? 'Is this correct?' : q.en;
    $('#dConfirm').hidden = !talk.confirming;
    if (talk.confirming) $('#dVal').textContent = q.f === 'phone' ? mrDigits(talk.pending.replace(/(\d{5})(\d{5})/, '$1 $2')) : talk.pending;
    $('#dTips').hidden = !(q.f === 'problem' && !talk.confirming);
    $('#dSkip').hidden = !(q.f === 'village' && !talk.confirming);
    $('#dBack').disabled = talk.i === 0 && !talk.confirming;
    $('#dDots').innerHTML = QUESTIONS.map((_, k) => `<i class="${k < talk.i ? 'ok' : k === talk.i ? 'now' : ''}"></i>`).join('');
    $('#dCount').textContent = t(`Question ${talk.i + 1} of ${QUESTIONS.length}`, `प्रश्न ${mrDigits(talk.i + 1)} / ${mrDigits(QUESTIONS.length)}`);
    $('#dIn').value = '';
    $('#dIn').placeholder = talk.confirming ? t('Or type हो / नाही', 'किंवा हो / नाही टाईप करा') : t('Or type your answer here', 'किंवा येथे उत्तर टाईप करा');
    $('#dIn').inputMode = q.f === 'phone' && !talk.confirming ? 'numeric' : 'text';
    say(talk.confirming ? confirmText() : q.mr);
  }
  function handle(r, wav) {
    if (r.command === 'repeat') return ask(false);
    if (r.command === 'back') return back();
    if (r.command === 'skip' && QUESTIONS[talk.i].f === 'village' && !talk.confirming) return accept('');
    if (!r.ok) {
      const phone = field() === 'phone';
      showError('#dErr', phone ? 'invalid_phone' : 'not_understood');
      say(talk.confirming ? 'कृपया हो किंवा नाही सांगा.' : phone ? 'क्रमांक नीट समजला नाही. दहा अंक पुन्हा सावकाश सांगा.' : 'मला समजले नाही. कृपया पुन्हा सांगा.');
      return;
    }
    if (talk.confirming) {
      if (r.value) return accept(talk.pending);
      talk.confirming = false; return ask();
    }
    talk.pending = r.value; talk.pendingAudio = wav || null; talk.confirming = true; ask(false);
  }
  function accept(value) {
    const f = QUESTIONS[talk.i].f;
    talk.answers[f] = value;
    if (f === 'problem') return register({ ...talk.answers, audio: talk.pendingAudio }, '#dErr');
    talk.i++; talk.confirming = false; ask();
  }
  function back() {
    if (talk.confirming) talk.confirming = false; else if (talk.i > 0) talk.i--;
    ask();
  }
  $('#dBegin').addEventListener('click', () => {
    if (needConsent()) return;
    Object.assign(talk, { i: 0, confirming: false, answers: {}, pending: '', pendingAudio: null });
    $('#dStart').hidden = true; $('#dMain').hidden = false; ask();
  });
  $('#dTyped').addEventListener('submit', async e => {
    e.preventDefault();
    const text = $('#dIn').value.trim(); if (!text || state.busy) return;
    try { handle(await understand(field(), { text })); $('#dIn').value = ''; } catch (err) { showError('#dErr', err.message); }
  });
  $('#dYes').addEventListener('click', () => { if (!state.busy) handle({ ok: true, value: true }); });
  $('#dNo').addEventListener('click', () => { if (!state.busy) handle({ ok: true, value: false }); });
  $('#dRepeat').addEventListener('click', () => ask(false));
  $('#dBack').addEventListener('click', back);
  $('#dSkip').addEventListener('click', () => accept(''));

  /* ---------- fill it myself ---------- */
  let manualAudio = null;
  makeMic($('#mMic'), $('#mStat'), '#mErr', async (wav, cap, alt) => {
    const r = await understand('problem', { wav, alt });
    cap.set(r.heard);
    if (r.mock) return noSpeechHere();
    $('#gText').value = ($('#gText').value.trim() + ' ' + r.heard).trim(); manualAudio = wav;
  });
  $('#manualForm').addEventListener('submit', e => e.preventDefault());
  $('#register').addEventListener('click', () => {
    if (needConsent()) return;
    const f = $('#manualForm').elements, v = k => f.namedItem(k).value.trim();
    register({ name: v('name'), phone: v('phone'), village: v('village'), problem: $('#gText').value.trim(), audio: manualAudio }, '#mErr');
  });

  /* ---------- register and receipt ---------- */
  async function register(a, errId) {
    if (state.busy) return;
    state.busy = true; $('#register').disabled = true; showError(errId, null);
    const fd = new FormData();
    fd.append('name', a.name || ''); fd.append('phone', a.phone || ''); fd.append('village', a.village || ''); fd.append('scheme', state.scheme);
    fd.append('transcript', a.problem || ''); fd.append('consent', agreed());
    if (a.audio) fd.append('audio', a.audio, 'grievance.wav');
    say('थांबा, तुमची तक्रार नोंदवत आहोत.');
    try {
      state.result = await api('/api/grievance/register', { method: 'POST', body: fd });
      render(); $('#entry').hidden = true; $('#done').hidden = false; window.scrollTo({ top: 0, behavior: 'smooth' });
      announce();
    } catch (e) {
      const code = e.message in ERR ? e.message : 'other';
      showError(errId, code); say(ERR[code][1]);
    } finally { state.busy = false; $('#register').disabled = false; }
  }
  async function announce(btn) {
    try { const r = await api('/api/grievance/' + state.result.grievance_id + '/speak'); SSVoice.say(r.words, { b64: r.audio_b64, btn }); }
    catch (e) { say('तुमची तक्रार नोंदवली गेली आहे. धन्यवाद.', btn); }
  }
  function render() {
    const g = state.result; if (!g) return;
    const pick = o => t(o.en, o.mr), na = v => (v === 'नमूद नाही' ? t('Not stated', v) : v);
    const rows = [[t('Department', 'विभाग'), pick(g.department)], [t('Location', 'ठिकाण'), na(g.location)], [t('Duration', 'कालावधी'), na(g.duration)], [t('Action requested', 'अपेक्षित कारवाई'), na(g.requested_action)]];
    $('#receipt').innerHTML = `<div class="gok"><b>${esc(t('Your grievance is registered. Thank you.', 'तुमची तक्रार नोंदवली गेली आहे. धन्यवाद.'))}</b>
      <div class="row"><span class="gid">${esc(g.grievance_id)}</span><button class="say" type="button" id="readNo" aria-label="Listen"><svg class="i"><use href="#i-speaker"/></svg></button></div></div>
      ${g.analysis_mode === 'manual-review' ? `<p class="gnote">${esc(t('Automatic analysis was not available. An officer will review it.', 'स्वयंचलित विश्लेषण उपलब्ध नव्हते. अधिकारी तपासतील.'))}</p>` : ''}
      <div class="gchips"><span class="gchip">${esc(pick(g.category))}</span><span class="gchip ${esc(g.priority.key)}">${esc(pick(g.priority))}</span></div>
      <p lang="mr">${esc(g.summary_mr)}</p>
      <div class="livecap"><small>${esc(t('What you said', 'तुम्ही सांगितले'))}</small><p lang="mr">${esc(g.transcript)}</p></div>
      <dl class="gdl">${rows.map(r => `<div><dt>${esc(r[0])}</dt><dd>${esc(r[1])}</dd></div>`).join('')}</dl>`;
    $('#readNo').addEventListener('click', e => announce(e.currentTarget));
  }
  $('#again').addEventListener('click', () => location.reload());

  /* ---------- scheme context, language ---------- */
  async function schemeBadge() {
    if (!state.scheme) return;
    try {
      const x = (await api('/api/schemes')).find(s => s.id === state.scheme);
      if (x) { const el = $('#schemeBadge'); el.textContent = t('Scheme', 'योजना') + ': ' + t(x.name_en || x.id, x.name_mr || x.id); el.hidden = false; }
    } catch (e) {}
  }
  document.addEventListener('langchange', () => { render(); schemeBadge(); });
  schemeBadge();
})();
