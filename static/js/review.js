/* Guided demo, part 3: the Aadhaar card camera (step 3) and the application review (step 4).
   The card photo stays in this page's memory only: it is never uploaded, read by a server or saved. Needs common.js, voice.js, app.js. */
(function () {
  const A = window.SSApp; if (!A) return;
  const { $, $$, esc, toMr, state, speak } = A;
  const t = (en, mr) => SS.t(en, mr);
  const bi = (en, mr) => `<span class="en">${en}</span><span class="mr">${mr}</span>`;
  const btn = (act, cls, en, mr, icon) => `<button type="button" class="btn ${cls}" data-scan="${act}">${bi(en, mr)}<span class="ic"><svg class="i"><use href="#i-${icon}"/></svg></span></button>`;
  const CARD = 85.6 / 54;  // ID-1: the size of Aadhaar and bank cards
  const ASK_MR = 'तुमचे आधार कार्ड कॅमेऱ्याजवळ धरा आणि चौकटीत नीट बसवा. मग फोटो काढा हे बटण दाबा.';
  const ASK_EN = 'Hold your Aadhaar card near the camera so it fills the frame, then press Take photo.';
  const scanners = [];

  /* ---------- card scanner ---------- */
  function makeScanner(box, onDone) {
    let stream = null, shot = null;
    box.innerHTML = `
      <div class="scan-q"><div><div class="mrq marathi-serif">${ASK_MR}</div><div class="enq">${ASK_EN}</div></div>
        <button class="say" type="button" data-say="${ASK_MR}" aria-label="Listen"><svg class="i"><use href="#i-speaker"/></svg></button></div>
      <div class="scan-view"><video playsinline muted autoplay></video><img alt="Aadhaar card photo" hidden>
        <div class="scan-frame" aria-hidden="true"><i></i><i></i><i></i><i></i><span>${bi('Aadhaar card · 85.6 × 54 mm', 'आधार कार्ड · ८५.६ × ५४ मिमी')}</span></div></div>
      <p class="scan-note">${bi('The photo stays on this device. It is not sent or saved.', 'फोटो याच उपकरणावर राहतो. तो कुठेही पाठवला किंवा साठवला जात नाही.')}</p>
      <p class="scan-err" role="alert" hidden></p>
      <div class="rowbtn scan-btns">
        ${btn('shoot', 'saffron', 'Take photo', 'फोटो काढा', 'check')}
        ${btn('use', 'saffron', 'Yes, it is clear', 'हो, स्पष्ट आहे', 'check')}
        ${btn('retake', 'ghost', 'Take again', 'पुन्हा काढा', 'doc')}
        ${btn('open', 'saffron', 'Open camera', 'कॅमेरा सुरू करा', 'arrow')}
        ${btn('file', 'ghost sm', 'Choose a photo', 'फोटो निवडा', 'doc')}
        ${btn('skip', 'ghost sm', 'Skip', 'वगळा', 'arrow')}
      </div>
      <input type="file" accept="image/*" capture="environment" hidden>`;
    const video = box.querySelector('video'), img = box.querySelector('img'), frame = box.querySelector('.scan-frame');
    const file = box.querySelector('input[type=file]'), err = box.querySelector('.scan-err');
    const show = (mode) => {
      const on = { idle: ['open', 'file', 'skip'], live: ['shoot', 'file', 'skip'], preview: ['use', 'retake'] }[mode];
      box.querySelectorAll('[data-scan]').forEach(b => { b.hidden = !on.includes(b.dataset.scan); });
      img.hidden = mode !== 'preview'; video.hidden = mode === 'preview'; frame.hidden = mode === 'preview';
    };
    function stop() {
      if (stream) stream.getTracks().forEach(x => x.stop());
      stream = null; video.srcObject = null;
    }
    async function open() {
      stop(); shot = null; err.hidden = true; show('idle');
      try {
        const got = await navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: 'environment' }, width: { ideal: 1920 }, height: { ideal: 1080 } } });
        if (box.hidden || !box.offsetParent) { got.getTracks().forEach(x => x.stop()); return; }
        stream = got; video.srcObject = got; await video.play().catch(() => {}); show('live');
      } catch (e) {
        err.textContent = t('The camera could not be opened. Choose a photo, or skip.', 'कॅमेरा सुरू करता आला नाही. फोटो निवडा किंवा वगळा.'); err.hidden = false;
      }
    }
    /* Cuts out exactly what is inside the frame on screen (the video is shown with object-fit: cover). */
    function crop() {
      const view = video.getBoundingClientRect(), f = frame.getBoundingClientRect();
      const k = Math.max(view.width / video.videoWidth, view.height / video.videoHeight);
      const ox = (view.width - video.videoWidth * k) / 2, oy = (view.height - video.videoHeight * k) / 2;
      const c = document.createElement('canvas'); c.width = 856; c.height = 540;
      c.getContext('2d').drawImage(video, (f.left - view.left - ox) / k, (f.top - view.top - oy) / k, f.width / k, f.height / k, 0, 0, c.width, c.height);
      return c.toDataURL('image/jpeg', .9);
    }
    function preview(url) {
      shot = url; img.src = url; stop(); show('preview'); err.hidden = true;
      speak('फोटो स्पष्ट आहे का? स्पष्ट असल्यास हो हे बटण दाबा, नाहीतर पुन्हा काढा.');
    }
    box.addEventListener('click', e => {
      const b = e.target.closest('[data-scan]'); if (!b) return;
      const act = b.dataset.scan;
      if (act === 'shoot' && video.videoWidth) preview(crop());
      if (act === 'open' || act === 'retake') open();
      if (act === 'file') file.click();
      if (act === 'use') { state.aadhaar = shot; api.close(); onDone(true); }
      if (act === 'skip') { api.close(); onDone(false); }
    });
    file.addEventListener('change', () => {
      const f = file.files[0]; file.value = ''; if (!f) return;
      const reader = new FileReader(); reader.onload = () => preview(reader.result); reader.readAsDataURL(f);
    });
    const api = {
      start() { box.hidden = false; speak(ASK_MR); open(); },
      /* Turns the camera off but leaves the question on screen. */
      pause() { stop(); if (!box.hidden && !shot) show('idle'); },
      close() { stop(); shot = null; img.removeAttribute('src'); box.hidden = true; }
    };
    show('idle'); box.hidden = true; scanners.push(api);
    return api;
  }
  const pauseAll = () => scanners.forEach(s => s.pause());
  document.addEventListener('ss-leave', pauseAll);
  document.addEventListener('visibilitychange', () => { if (document.hidden) pauseAll(); });
  window.addEventListener('pagehide', pauseAll);

  /* ---------- review of the whole application ---------- */
  const LABELS = {
    name_aadhaar: ['Name on Aadhaar', 'आधारवरील नाव'], name_bank: ['Name in bank passbook', 'बँक पासबुकमधील नाव'],
    age: ['Age (years)', 'वय (वर्षे)'], income: ['Family income per year (₹)', 'कुटुंबाचे वार्षिक उत्पन्न (₹)'],
    has_income_cert: ['Income certificate', 'उत्पन्नाचा दाखला'], ekyc_done: ['eKYC completed', 'ई-केवायसी पूर्ण'],
    bank_dbt_linked: ['Bank linked to Aadhaar (DBT)', 'बँक खाते आधारशी जोडलेले'], bank_aadhaar_seeded: ['Bank linked to Aadhaar', 'बँक खाते आधारशी जोडलेले'],
    has_age_proof: ['Age proof', 'वयाचा पुरावा'], has_living_cert: ['Life certificate', 'हयातीचा दाखला']
  };
  const label = (k, mr) => { const l = LABELS[k] || [k, k]; return mr ? l[1] : t(l[0], l[1]); };
  const value = (v, mr) => {
    if (v === null || v === undefined || v === '') return mr ? 'दिलेले नाही' : t('Not given', 'दिलेले नाही');
    if (typeof v === 'boolean') return mr ? (v ? 'हो' : 'नाही') : t(v ? 'Yes' : 'No', v ? 'हो' : 'नाही');
    return mr || SS.lang() === 'mr' ? toMr(v) : String(v);
  };
  const schemeName = () => { const s = A.curScheme(); return s ? t(s.name_en, s.name_mr) : ''; };

  function spokenReview() {
    const s = A.curScheme(), a = state.application, docs = state.checklist, flags = (state.lastVerdict && state.lastVerdict.flags) || [];
    if (!a) return 'अजून अर्ज तपासलेला नाही. आधी तिसरे बटण दाबून अर्ज तपासा.';
    const parts = [`तुमचा अर्ज. योजना: ${s ? s.name_mr : ''}.`, state.aadhaar ? 'आधार कार्डचा फोटो घेतला आहे.' : 'आधार कार्डचा फोटो घेतलेला नाही.'];
    Object.entries(a).forEach(([k, v]) => parts.push(`${label(k, true)}: ${value(v, true)}.`));
    if (docs.length) parts.push(`कागदपत्रे: ${toMr(docs.length)} पैकी ${toMr(state.done.size)} तयार आहेत.`);
    parts.push(flags.length ? `अडचणी: ${flags.map(f => f.mr).join(' ')}` : 'काहीही अडचण आढळली नाही.');
    return parts.join(' ').slice(0, 1900);
  }
  function render() {
    const a = state.application, docs = state.checklist, flags = (state.lastVerdict && state.lastVerdict.flags) || [];
    const go3 = (en, mr) => `<button type="button" class="btn ghost sm" data-go="3">${bi(en, mr)}<span class="ic"><svg class="i"><use href="#i-arrow"/></svg></span></button>`;
    $('#review').innerHTML = `
      <h3 class="rv-h">${esc(schemeName())}</h3>
      <h4>${bi('Aadhaar card', 'आधार कार्ड')}</h4>
      ${state.aadhaar ? `<img class="rv-card" src="${state.aadhaar}" alt="Aadhaar card photo">` : `<p class="rv-none">${bi('No photo taken.', 'फोटो घेतलेला नाही.')}</p>`}
      <h4>${bi('Your details', 'तुमची माहिती')}</h4>
      ${a ? `<dl class="rv-list">${Object.entries(a).map(([k, v]) => `<div><dt>${esc(label(k))}</dt><dd>${esc(value(v))}</dd></div>`).join('')}</dl>`
          : `<p class="rv-none">${bi('You have not checked the form yet.', 'अजून अर्ज तपासलेला नाही.')}</p>`}
      <h4>${bi('Documents', 'कागदपत्रे')}</h4>
      ${docs.length ? `<ul class="rv-docs">${docs.map((d, i) => `<li class="${state.done.has(i) ? 'ok' : ''}"><b>${state.done.has(i) ? '✓' : '○'}</b>${esc(d)}</li>`).join('')}</ul>`
          : `<p class="rv-none">${bi('Open step 2 to see the list.', 'यादी पाहण्यासाठी दुसरे बटण दाबा.')}</p>`}
      ${a ? `<h4>${bi('Problems found', 'आढळलेल्या अडचणी')}</h4>
      ${flags.length ? flags.map(f => `<div class="flagc ${esc(f.severity)}"><div style="flex:1"><b>${esc(t(f.en, f.mr))}</b></div></div>`).join('')
          : `<p class="rv-none">${bi('No problems found.', 'काहीही अडचण आढळली नाही.')}</p>`}` : ''}
      <div class="rowbtn">
        <button type="button" class="btn saffron" id="rvSay">${bi('Read my application', 'माझा अर्ज वाचून दाखवा')}<span class="ic"><svg class="i"><use href="#i-speaker"/></svg></span></button>
        ${a ? go3('Change details', 'माहिती बदला') : go3('Check my form', 'अर्ज तपासा')}
        ${a ? `<button type="button" class="btn ghost sm" data-act="print">${bi('Save / print card', 'कार्ड प्रिंट करा')}<span class="ic"><svg class="i"><use href="#i-doc"/></svg></span></button>` : ''}
      </div>`;
    $('#rvSay').addEventListener('click', e => speak(spokenReview(), null, e.currentTarget));
  }
  document.addEventListener('langchange', () => { if (state.step === 4) render(); });
  A.clearHooks.push(() => { scanners.forEach(s => s.close()); state.aadhaar = null; state.application = null; $('#review').innerHTML = ''; });

  window.SSReview = { render, spoken: spokenReview, makeScanner };
})();
