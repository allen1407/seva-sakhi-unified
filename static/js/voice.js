/* Shared voice layer for every page: read-aloud with a mute button, a spoken welcome and live captions.
   Needs common.js (window.SS, toast). Browsers block sound before the first tap, so blocked speech plays on that tap.
   A blocked welcome uses up that tap: it only starts the voice, so the button under the finger is not pressed unheard. */
(function () {
  const t = (en, mr) => window.SS.t(en, mr);
  const MUTE = 'ss-muted';
  let muted = false; try { muted = localStorage.getItem(MUTE) === '1'; } catch (e) {}
  let seq = 0, current = null, pending = null;
  const cache = new Map();

  function stop() {
    seq++; pending = null;
    if (current) { current.audio.pause(); current.done(); current = null; }
    if ('speechSynthesis' in window) speechSynthesis.cancel();
  }
  async function fetchAudio(text) {
    if (cache.has(text)) return cache.get(text);
    const r = await fetch('/api/speak', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ text }) });
    const b64 = r.ok ? (await r.json()).audio_b64 : null;
    if (b64) cache.set(text, b64);
    return b64;
  }
  function play(text, b64, onStart) {
    return new Promise(done => {
      const audio = new Audio('data:audio/wav;base64,' + b64);
      current = { audio, done };
      audio.onended = audio.onerror = () => { current = null; done(); };
      audio.play().then(() => onStart && onStart()).catch(e => { current = null; if (e.name === 'NotAllowedError') pending = { text, b64, onStart }; done(); });
    });
  }
  function browserSpeak(text) {
    return new Promise(done => {
      if (!('speechSynthesis' in window)) return done();
      const v = speechSynthesis.getVoices().find(x => /^(mr|hi)/i.test(x.lang));
      if (!v) return done();
      const u = new SpeechSynthesisUtterance(text); u.voice = v; u.lang = v.lang; u.rate = .9; u.onend = u.onerror = done; speechSynthesis.speak(u);
    });
  }
  /* Resolves when the speech has finished (or was stopped or muted). */
  async function say(text, o) {
    o = o || {};
    stop();
    if (muted) { if (o.btn) window.toast(t('Sound is muted. Press the speaker button at the bottom right.', 'आवाज बंद आहे. खाली उजवीकडील स्पीकर बटण दाबा.')); return; }
    if (!text) return;
    const mine = ++seq;
    if (o.btn) o.btn.classList.add('playing');
    try {
      const b64 = o.b64 || await fetchAudio(text).catch(() => null);
      if (mine !== seq || muted) return;
      if (b64) await play(text, b64, o.onStart); else await browserSpeak(text);
    } finally { if (o.btn) o.btn.classList.remove('playing'); }
  }
  /* `click` and `keydown`, not `pointerdown`: on phones a touch only unlocks sound once the tap completes. */
  ['click', 'keydown'].forEach(ev => document.addEventListener(ev, e => {
    if (!pending || e.target.closest('.mutebtn')) return;
    const p = pending; pending = null;
    if (p.onStart && ev === 'click') { e.preventDefault(); e.stopPropagation(); }
    say(p.text, { b64: p.b64, onStart: p.onStart });
  }, true));

  /* ---- mute button, bottom right on every page ---- */
  const ICON = on => `<svg class="i" viewBox="0 0 24 24"><path d="M4 10v4h4l5 4V6L8 10H4z"/>${on ? '<path d="M16.5 9a4 4 0 0 1 0 6M19 6.5a8 8 0 0 1 0 11"/>' : '<path d="m16 9 6 6M22 9l-6 6"/>'}</svg>`;
  const btn = document.createElement('button');
  btn.className = 'mutebtn'; btn.type = 'button';
  function paint() {
    btn.innerHTML = ICON(!muted); btn.setAttribute('aria-pressed', muted);
    btn.setAttribute('aria-label', muted ? t('Turn sound on', 'आवाज सुरू करा') : t('Mute sound', 'आवाज बंद करा')); btn.title = btn.getAttribute('aria-label');
  }
  btn.addEventListener('click', () => { muted = !muted; try { localStorage.setItem(MUTE, muted ? '1' : '0'); } catch (e) {} if (muted) stop(); paint(); });
  document.body.appendChild(btn); paint();
  document.addEventListener('langchange', paint);

  /* ---- spoken welcome, voice only. Plays every time the site is opened or refreshed; moving between its pages
     does not repeat a welcome that has already been heard. ---- */
  function welcome(o) {
    const key = 'ss-welcome-' + o.id;
    const nav = performance.getEntriesByType('navigation')[0];
    const insideSite = document.referrer.startsWith(location.origin + '/') && !(nav && nav.type === 'reload');
    try { if (insideSite && sessionStorage.getItem(key)) return; } catch (e) {}
    say(o.text, { onStart: () => { try { sessionStorage.setItem(key, '1'); } catch (e) {} } });
  }

  /* ---- live captions: the browser's Marathi recognition shows words while the person speaks ---- */
  const boxes = new Map();
  function live(anchor) {
    if (boxes.has(anchor)) return boxes.get(anchor);
    const box = document.createElement('div');
    box.className = 'livecap'; box.hidden = true; box.setAttribute('aria-live', 'polite');
    box.innerHTML = '<small></small><p lang="mr"></p>';
    anchor.insertAdjacentElement('afterend', box);
    const label = box.querySelector('small'), text = box.querySelector('p');
    let sr = null, on = false, base = '', latest = '';
    const api = {
      start() {
        const SR = window.SpeechRecognition || window.webkitSpeechRecognition;
        box.hidden = false; box.classList.add('on'); base = ''; latest = ''; text.textContent = ''; label.textContent = t('Live text', 'थेट मजकूर');
        if (!SR) { text.textContent = t('Your words will appear after you stop.', 'थांबल्यावर तुमचे शब्द दिसतील.'); return; }
        on = true;
        const begin = () => {
          sr = new SR(); sr.lang = 'mr-IN'; sr.continuous = true; sr.interimResults = true;
          let heard = '';
          sr.onresult = e => { heard = [...e.results].map(r => r[0].transcript).join(' '); latest = (base + ' ' + heard).trim(); text.textContent = latest; };
          sr.onerror = e => { if (e.error === 'not-allowed' || e.error === 'audio-capture' || e.error === 'network') on = false; };
          sr.onend = () => { base = (base + ' ' + heard).trim(); if (on) { try { begin(); } catch (e) {} } };
          sr.start();
        };
        try { begin(); } catch (e) { on = false; }
      },
      /* What the browser heard, for use as a backup transcript (empty when it cannot recognise speech). */
      heard() { return latest; },
      stop() { on = false; box.classList.remove('on'); if (sr) { try { sr.stop(); } catch (e) {} } },
      set(value) { api.stop(); if (value) { box.hidden = false; label.textContent = t('What we heard', 'आम्ही ऐकले'); text.textContent = value; } },
      clear() { api.stop(); box.hidden = true; text.textContent = ''; }
    };
    boxes.set(anchor, api);
    return api;
  }

  window.SSVoice = { say, stop, welcome, live, muted: () => muted };
})();
