/* Kagad Vachak: show a letter or SMS (photo or pasted text), hear in Marathi what it means, what to do and by when.
   The photo is shrunk in this page, sent once for reading, and never stored. Needs common.js and voice.js. */
(function () {
  const $ = (s, r) => (r || document).querySelector(s), $$ = (s, r) => [...(r || document).querySelectorAll(s)];
  const t = (en, mr) => window.SS.t(en, mr);
  const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const bi = (en, mr) => `<span class="en">${esc(en)}</span><span class="mr">${esc(mr)}</span>`;
  const say = (text, btn) => SSVoice.say(text, { btn });
  const ERR = {
    consent: ['Please read and agree first.', 'कृपया आधी वाचा आणि मान्य करा.'],
    empty: ['Add a photo or some text first.', 'आधी फोटो किंवा मजकूर द्या.'],
    not_image: ['That file is not a photo. Choose a picture.', 'ही फाईल फोटो नाही. चित्र निवडा.'],
    image_too_large: ['The photo is too large. Take it again from a little farther.', 'फोटो खूप मोठा आहे. थोडे दूरून पुन्हा काढा.'],
    text_too_long: ['The text is too long. Paste only the message.', 'मजकूर खूप मोठा आहे. फक्त संदेश पेस्ट करा.'],
    unreadable: ['I could not read the writing. Take the photo again in better light, or paste the text.', 'अक्षरे वाचता आली नाहीत. चांगल्या उजेडात पुन्हा फोटो काढा किंवा मजकूर पेस्ट करा.'],
    read_failed: ['The reading service is busy right now. Please try again in a minute.', 'वाचन सेवा आत्ता व्यग्र आहे. एका मिनिटाने पुन्हा प्रयत्न करा.'],
    camera: ['The camera could not be opened. Choose a photo instead.', 'कॅमेरा सुरू करता आला नाही. फोटो निवडा.'],
    other: ['Something went wrong. Please try again.', 'काहीतरी चुकले. पुन्हा प्रयत्न करा.']
  };
  const KIND = {
    rejection: ['Application rejected', 'अर्ज नाकारला'], payment_stopped: ['Payment stopped', 'पैसे थांबले'], payment_received: ['Money received', 'पैसे जमा'],
    deadline_notice: ['Deadline', 'अंतिम तारीख'], document_request: ['Documents asked', 'कागदपत्रे हवीत'], approval: ['Application approved', 'अर्ज मंजूर'],
    info: ['Information', 'माहिती'], suspicious: ['Looks like a scam', 'फसवणुकीसारखे'], other: ['Message', 'संदेश']
  };
  let shot = null, stream = null, busy = false;

  /* ---------- consent ---------- */
  const consent = $('#consent');
  const agreed = () => consent.classList.contains('ok');
  try { if (sessionStorage.getItem('ss-vconsent')) consent.classList.add('ok'); } catch (e) {}
  $('#agree').addEventListener('click', () => {
    consent.classList.add('ok'); try { sessionStorage.setItem('ss-vconsent', '1'); } catch (e) {}
    say('धन्यवाद. फोटो काढण्यासाठी कॅमेरा सुरू करा हे बटण दाबा. किंवा संदेश पेस्ट करण्यासाठी दुसरे बटण दाबा.');
  });
  function needConsent() {
    if (agreed()) return false;
    consent.scrollIntoView({ behavior: 'smooth', block: 'center' });
    window.toast(t(...ERR.consent));
    say('कृपया आधी वाचा आणि मला मान्य आहे हे बटण दाबा.');
    return true;
  }
  document.addEventListener('click', e => { const b = e.target.closest('.say[data-say]'); if (b) say(b.dataset.say, b); });

  /* ---------- tabs ---------- */
  $$('#modeSeg [data-mode]').forEach(b => b.addEventListener('click', () => {
    const m = b.dataset.mode;
    $$('#modeSeg [data-mode]').forEach(x => x.setAttribute('aria-selected', x === b));
    $('#photo').hidden = m !== 'photo'; $('#paste').hidden = m !== 'paste';
    if (m !== 'photo') stopCamera();
    const i = $(`#${m} .instr [data-say]`); if (i) say(i.dataset.say);
  }));

  const showErr = (el, code) => { const m = ERR[code] || ERR.other; el.textContent = t(m[0], m[1]); el.hidden = false; };
  const clearErr = () => $$('.gerr').forEach(e => { e.hidden = true; });

  /* ---------- camera ---------- */
  const view = $('#vView'), video = $('video', view), img = $('img', view), pErr = $('#pErr'), btns = $('#pBtns');
  const mode = m => {
    const on = { idle: ['open', 'file'], live: ['shoot', 'file'], preview: ['read', 'retake'] }[m];
    $$('[data-p]', btns).forEach(b => { b.hidden = !on.includes(b.dataset.p); });
    img.hidden = m !== 'preview'; video.hidden = m === 'preview';
  };
  function stopCamera() {
    if (stream) stream.getTracks().forEach(x => x.stop());
    stream = null; video.srcObject = null;
    if (!shot) mode('idle');
  }
  async function openCamera() {
    stopCamera(); shot = null; pErr.hidden = true; mode('idle');
    try {
      const got = await navigator.mediaDevices.getUserMedia({ video: { facingMode: { ideal: 'environment' }, width: { ideal: 1920 }, height: { ideal: 1080 } } });
      if (!view.offsetParent) { got.getTracks().forEach(x => x.stop()); return; }
      stream = got; video.srcObject = got; await video.play().catch(() => {}); mode('live');
    } catch (e) { showErr(pErr, 'camera'); }
  }
  /* Shrinks to at most 1600 px so the upload is small, and re-encodes as JPEG. */
  function shrink(source, w, h) {
    const k = Math.min(1, 1600 / Math.max(w, h)), c = document.createElement('canvas');
    c.width = Math.round(w * k); c.height = Math.round(h * k);
    c.getContext('2d').drawImage(source, 0, 0, c.width, c.height);
    return new Promise(res => c.toBlob(res, 'image/jpeg', .85));
  }
  function preview(blob) {
    shot = blob; img.src = URL.createObjectURL(blob); stopCamera(); mode('preview'); pErr.hidden = true;
    say('फोटो स्पष्ट आहे का? स्पष्ट असल्यास, मला वाचून सांगा हे बटण दाबा. नाहीतर पुन्हा काढा.');
  }
  btns.addEventListener('click', async e => {
    const b = e.target.closest('[data-p]'); if (!b) return;
    const a = b.dataset.p;
    if (a !== 'retake' && needConsent()) return;
    if (a === 'open' || a === 'retake') { shot = null; img.removeAttribute('src'); openCamera(); }
    if (a === 'file') $('#pFile').click();
    if (a === 'shoot' && video.videoWidth) preview(await shrink(video, video.videoWidth, video.videoHeight));
    if (a === 'read' && shot) explain({ image: shot });
  });
  $('#pFile').addEventListener('change', async () => {
    const f = $('#pFile').files[0]; $('#pFile').value = ''; if (!f) return;
    if (needConsent()) return;
    try {
      const bmp = await createImageBitmap(f);
      preview(await shrink(bmp, bmp.width, bmp.height));
    } catch (e) { showErr(pErr, 'not_image'); }
  });
  document.addEventListener('visibilitychange', () => { if (document.hidden) stopCamera(); });
  window.addEventListener('pagehide', stopCamera);
  mode('idle');

  /* ---------- examples: tap one to see how it works ---------- */
  const EXAMPLES = [
    { en: 'Rejected: name mismatch', mr: 'नाकारला: नाव जुळत नाही', text: 'प्रिय लाभार्थी, तुमचा लाडकी बहीण योजनेचा अर्ज नाकारण्यात आला आहे. कारण: आधार कार्डवरील नाव व बँक खात्यावरील नाव जुळत नाही. कृपया १५ जानेवारी २०२७ पूर्वी तुमच्या अंगणवाडी सेविकेकडे संपर्क साधा.' },
    { en: 'Money stopped: eKYC', mr: 'पैसे थांबले: ई-केवायसी', text: 'तुमच्या लाडकी बहीण योजनेचा हप्ता थांबवण्यात आला आहे कारण ई-केवायसी पूर्ण झालेली नाही. कृपया ३१ मार्च २०२७ पर्यंत ई-केवायसी पूर्ण करा.' },
    { en: 'Scam: OTP and fee', mr: 'फसवणूक: ओटीपी आणि शुल्क', text: 'प्रिय लाभार्थी, तुमची लाडकी बहीण योजना बंद होणार आहे. आजच ओटीपी सांगा आणि ९९ रुपये प्रक्रिया शुल्क http://bit.ly/ladki99 वर भरा, अन्यथा खाते ब्लॉक होईल.' },
    { en: 'Documents asked', mr: 'कागदपत्रे हवीत', text: 'संजय गांधी निराधार योजना: तुमचा अर्ज प्रलंबित आहे. कृपया वयाचा पुरावा आणि उत्पन्नाचा दाखला १० फेब्रुवारी २०२७ पूर्वी तहसील कार्यालयात जमा करा.' },
    { en: 'Application approved', mr: 'अर्ज मंजूर', text: 'अभिनंदन! तुमचा लाडकी बहीण योजनेचा अर्ज मंजूर झाला आहे. पहिला हप्ता तुमच्या बँक खात्यात लवकरच जमा होईल.' }
  ];
  $('#exList').innerHTML = EXAMPLES.map((x, i) => `<button type="button" class="chip" data-ex="${i}">${bi(x.en, x.mr)}</button>`).join('');
  $('#exList').addEventListener('click', e => {
    const b = e.target.closest('[data-ex]'); if (!b) return;
    if (needConsent()) return;
    const x = EXAMPLES[+b.dataset.ex];
    stopCamera();
    $$('#modeSeg [data-mode]').forEach(m => m.setAttribute('aria-selected', m.dataset.mode === 'paste'));
    $('#photo').hidden = true; $('#paste').hidden = false;
    $('#vText').value = x.text; explain({ text: x.text });
  });

  /* ---------- reading the message ---------- */
  $('#explain').addEventListener('click', () => {
    if (needConsent()) return;
    const text = $('#vText').value.trim();
    if (!text) return showErr($('#tErr'), 'empty');
    explain({ text });
  });
  async function explain({ image, text }) {
    if (busy) return;
    busy = true; clearErr(); SSVoice.stop();
    $('#entry').hidden = true; $('#result').hidden = true; $('#busy').hidden = false;
    const fd = new FormData();
    if (image) fd.append('image', image, 'message.jpg'); else fd.append('text', text);
    let r, data = null;
    try { r = await fetch('/api/vachak/explain', { method: 'POST', body: fd }); data = await r.json().catch(() => null); } catch (e) { r = null; }
    busy = false; $('#busy').hidden = true;
    if (!r || !r.ok || !data) {
      $('#entry').hidden = false;
      const code = data && data.detail && data.detail.code || 'other';
      const el = image ? pErr : $('#tErr'); showErr(el, code);
      const m = ERR[code] || ERR.other; say(m[1]);
      return;
    }
    render(data);
  }

  function render(d) {
    const warn = d.warnings.map(w => `<div class="vwarn ${esc(w.severity)}"><span class="cico"><svg class="i"><use href="#i-${w.severity === 'info' ? 'shield' : 'alert'}"/></svg></span>
      <div><b>${w.severity === 'high' ? bi('Possible scam', 'फसवणुकीचा संशय') : w.severity === 'info' ? bi('Remember', 'लक्षात ठेवा') : bi('Be careful', 'काळजी घ्या')}</b><p>${bi(w.en, w.mr)}</p></div></div>`).join('');
    const sayBtn = txt => `<button class="say" type="button" data-say="${esc(txt)}" aria-label="Listen"><svg class="i"><use href="#i-speaker"/></svg></button>`;
    const k = KIND[d.kind] || KIND.other;
    const steps = d.do_mr.length ? `<ol>${d.do_mr.map((s, i) => `<li>${bi(d.do_en[i] || s, s)}</li>`).join('')}</ol>` : `<p class="big dim">${bi('Nothing to do is stated.', 'काही करायचे आहे असे संदेशात सांगितलेले नाही.')}</p>`;
    const stated = d.by_when_mr && d.by_when_mr !== 'नमूद नाही';
    const links = [];
    if (d.next.includes('form_check')) links.push(`<a class="btn saffron" href="/app?${d.scheme ? 'scheme=' + encodeURIComponent(d.scheme) + '&' : ''}step=3">${bi('Check my form', 'माझा अर्ज तपासा')}<span class="ic"><svg class="i"><use href="#i-check"/></svg></span></a>`);
    if (d.next.includes('grievance')) links.push(`<a class="btn ghost" href="/grievance${d.scheme ? '?scheme=' + encodeURIComponent(d.scheme) : ''}">${bi('Register a grievance', 'तक्रार नोंदवा')}<span class="ic"><svg class="i"><use href="#i-mic"/></svg></span></a>`);
    $('#result').innerHTML = `
      <div class="gchips"><span class="gchip ${d.scam ? 'high' : ''}">${bi(k[0], k[1])}</span>${d.mode === 'rules-only' ? `<span class="gchip">${bi('Basic reading', 'साधे वाचन')}</span>` : ''}</div>
      ${warn}
      <div class="vcards">
        <div class="vcard"><h3>${bi('What is this?', 'हे काय आहे?')}${sayBtn(d.what_mr)}</h3><p class="big">${d.what_mr ? bi(d.what_en || d.what_mr, d.what_mr) : bi('The full explanation is not available right now.', 'पूर्ण स्पष्टीकरण आत्ता उपलब्ध नाही.')}</p></div>
        <div class="vcard"><h3>${bi('What must I do?', 'मी काय करायचे?')}${sayBtn(d.do_mr.join(' '))}</h3>${steps}</div>
        <div class="vcard"><h3>${bi('By when?', 'कधीपर्यंत?')}${sayBtn(stated ? d.by_when_mr : 'अंतिम तारीख संदेशात दिलेली नाही.')}</h3><p class="big ${stated ? '' : 'dim'}">${stated ? bi(d.by_when_en, d.by_when_mr) : bi('No deadline is stated in the message.', 'संदेशात अंतिम तारीख दिलेली नाही.')}</p></div>
      </div>
      <div class="rowbtn"><button type="button" class="btn saffron" id="vReplay">${bi('Read it again', 'पुन्हा वाचून दाखवा')}<span class="ic"><svg class="i"><use href="#i-speaker"/></svg></span></button>
        <button type="button" class="btn ghost sm" id="vAgain">${bi('Another message', 'दुसरा संदेश')}<span class="ic"><svg class="i"><use href="#i-doc"/></svg></span></button></div>
      ${links.length ? `<div class="vnext"><h3>${bi('What next?', 'पुढे काय?')}</h3><div class="rowbtn">${links.join('')}</div></div>` : ''}
      ${d.text_read ? `<details class="vread"><summary>${bi('The text we read', 'आम्ही वाचलेला मजकूर')}</summary><p>${esc(d.text_read)}</p></details>` : ''}
      <p class="vnote">${bi('This is a plain-language explanation, not an official ruling. For a final answer, ask your Anganwadi worker or the scheme office.', 'हे सोप्या भाषेतील स्पष्टीकरण आहे, अधिकृत निर्णय नाही. अंतिम उत्तरासाठी अंगणवाडी सेविका किंवा योजना कार्यालयाला विचारा.')}</p>`;
    $('#result').hidden = false; window.scrollTo({ top: 0, behavior: 'smooth' });
    $('#vReplay').addEventListener('click', e => say(d.speak_mr, e.currentTarget));
    $('#vAgain').addEventListener('click', () => {
      SSVoice.stop(); $('#result').hidden = true; $('#entry').hidden = false; $('#vText').value = ''; shot = null; img.removeAttribute('src'); mode('idle');
    });
    say(d.speak_mr);
  }
})();
