/* Voice input (speech to text) and read aloud (text to speech) with the speech functions of the browser itself.
   No server audio, no keys, no libraries. Loaded by the instance (static/index.html) and by the operator pages (portal.py).
   Rules: the microphone starts ONLY after a click, never by itself. Texts of agents are read as plain text (textContent),
   no HTML is ever built from them. Settings (language, read aloud) are kept per device in localStorage. */
(function(){
  'use strict';
  var KEY = 'hs-voice', CONSENT = 'hs-voice-ok';
  var SR = window.SpeechRecognition || window.webkitSpeechRecognition;
  var HAS_TTS = ('speechSynthesis' in window) && typeof window.SpeechSynthesisUtterance !== 'undefined';
  var LANGS = [['', 'Automatic (language of the browser)'], ['de-DE', 'Deutsch'], ['en-US', 'English'], ['tr-TR', 'Türkçe'],
               ['sr-RS', 'Srpski'], ['bs-BA', 'Bosanski'], ['hr-HR', 'Hrvatski']];
  var MAX_SPEAK = 6000;

  var PRIVACY = 'Privacy: speech input uses the speech service of your browser. In Chrome and Edge the recording is sent to the browser ' +
    'vendor (for example Google) for recognition. Nothing is sent to our server except the text you confirm and send yourself. ' +
    'Read aloud uses the voices of your browser. Some of them are online voices (for example in Chrome, Edge and Safari): then the text being read ' +
    'is sent to the browser vendor to create the sound. Voices that are installed on your device stay on your device. Continue?';

  function load(){
    var s = {lang: '', tts: false};
    try { var j = JSON.parse(localStorage.getItem(KEY) || '{}'); if (j && typeof j === 'object') { s.lang = String(j.lang || ''); s.tts = j.tts === true; } } catch (e) {}
    if (!LANGS.some(function(l){ return l[0] === s.lang; })) s.lang = '';
    return s;
  }
  function save(s){ try { localStorage.setItem(KEY, JSON.stringify({lang: s.lang, tts: !!s.tts})); } catch (e) {} }
  function lang(){ var s = load(); return s.lang || navigator.language || document.documentElement.lang || 'en-US'; }

  function notify(msg){
    if (typeof window.toast === 'function') { window.toast(msg); return; }
    var n = document.getElementById('voice-note');
    if (!n) { n = document.createElement('div'); n.id = 'voice-note'; n.setAttribute('role', 'status'); n.setAttribute('aria-live', 'polite');
      n.style.cssText = 'position:fixed;left:50%;bottom:20px;transform:translateX(-50%);z-index:9999;max-width:90vw;padding:10px 16px;border-radius:8px;background:#27272b;color:#e8e8ea;font:14px system-ui,sans-serif';
      document.body.appendChild(n); }
    n.textContent = msg; n.style.display = 'block';
    clearTimeout(notify.t); notify.t = setTimeout(function(){ n.style.display = 'none'; }, 6000);
  }

  /* ---------- Speech to text ---------- */
  var rec = null, recBtn = null;
  function setBtn(b, on){ if (!b) return; b.classList.toggle('on', on); b.setAttribute('aria-pressed', on ? 'true' : 'false'); b.textContent = on ? '⏹' : '🎤';
    b.title = on ? 'Stop dictation' : 'Dictate (speech to text)'; b.setAttribute('aria-label', b.title); }
  function stopRec(){ if (rec) { try { rec.stop(); } catch (e) {} } }
  var ERR = {
    'not-allowed': 'The microphone is blocked. Allow the microphone for this site in the settings of your browser and try again.',
    'service-not-allowed': 'The microphone or the speech service is blocked. Allow the microphone for this site in the settings of your browser.',
    'audio-capture': 'No microphone found. Connect a microphone and try again.',
    'no-speech': 'No speech was heard. Click the microphone and speak again.',
    'network': 'Speech input needs an internet connection to the speech service of your browser.',
    'language-not-supported': 'This language is not supported for speech input. Choose another one in the voice settings.'
  };
  function startRec(field, btn){
    if (!SR) { notify('This browser does not support speech input. Use a current Chrome, Edge or Safari, or type.'); return; }
    if (!window.isSecureContext) { notify('Speech input only works on a secure (https) page.'); return; }
    if (rec) { var same = recBtn === btn; stopRec(); if (same) return; }
    var ok = false; try { ok = localStorage.getItem(CONSENT) === '1'; } catch (e) {}
    if (!ok) { if (!window.confirm(PRIVACY)) return; try { localStorage.setItem(CONSENT, '1'); } catch (e) {} }
    var r = new SR(); r.lang = lang(); r.continuous = true; r.interimResults = true;
    var base = field.value, fin = '', sep = base && !/\s$/.test(base) ? ' ' : '';
    r.onresult = function(ev){
      var interim = '';
      for (var i = ev.resultIndex; i < ev.results.length; i++) { var t = ev.results[i][0].transcript; if (ev.results[i].isFinal) fin += t; else interim += t; }
      field.value = base + sep + fin + interim;
      field.dispatchEvent(new Event('input', {bubbles: true}));
    };
    r.onerror = function(ev){ var m = ERR[ev.error]; if (ev.error !== 'aborted') notify(m || ('Speech input failed (' + String(ev.error || 'unknown') + ').')); };
    r.onend = function(){ if (rec === r) { rec = null; setBtn(recBtn, false); recBtn = null; } };
    rec = r; recBtn = btn; setBtn(btn, true);
    try { r.start(); } catch (e) { rec = null; recBtn = null; setBtn(btn, false); notify('Speech input could not be started. Try again.'); }
  }

  /* ---------- Text to speech ---------- */
  var speakBtn = null;
  function setSpeakBtn(b, on){ if (!b) return; b.classList.toggle('on', on); b.setAttribute('aria-pressed', on ? 'true' : 'false');
    b.textContent = on ? '⏹' : '🔊'; b.title = on ? 'Stop reading aloud' : 'Read aloud'; b.setAttribute('aria-label', b.title); }
  function stopSpeak(){ if (HAS_TTS) { try { window.speechSynthesis.cancel(); } catch (e) {} } if (speakBtn) { setSpeakBtn(speakBtn, false); speakBtn = null; } }
  function chunks(text){
    var out = [], parts = text.replace(/\s+/g, ' ').trim().match(/[^.!?…]+[.!?…]*\s*/g) || [], cur = '';
    parts.forEach(function(p){ if ((cur + p).length > 200 && cur) { out.push(cur); cur = p; } else cur += p; });
    if (cur.trim()) out.push(cur);
    return out;
  }
  function speak(text, btn){
    if (!HAS_TTS) { notify('This browser cannot read aloud.'); return; }
    var same = btn && speakBtn === btn; stopSpeak(); if (same) return;
    text = String(text || '').trim().slice(0, MAX_SPEAK); if (!text) return;
    var parts = chunks(text), L = lang(); speakBtn = btn || null; setSpeakBtn(btn, true);
    parts.forEach(function(p, i){
      var u = new SpeechSynthesisUtterance(p); u.lang = L;
      if (i === parts.length - 1) u.onend = function(){ if (speakBtn === btn) { setSpeakBtn(btn, false); speakBtn = null; } };
      u.onerror = function(ev){ if (ev.error === 'canceled' || ev.error === 'interrupted') return;
        notify(ev.error === 'not-allowed' ? 'The browser blocked reading aloud. Click the speaker button of a reply once.' : 'Reading aloud failed (' + String(ev.error || 'unknown') + ').');
        stopSpeak(); };
      window.speechSynthesis.speak(u);
    });
  }

  /* ---------- Settings window ---------- */
  function openSettings(){
    if (document.getElementById('voice-dlg')) return;
    var s = load(), d = document.createElement('div'); d.id = 'voice-dlg'; d.className = 'vdlg'; d.setAttribute('role', 'dialog'); d.setAttribute('aria-modal', 'true'); d.setAttribute('aria-label', 'Voice settings');
    function el(tag, txt, cls){ var x = document.createElement(tag); if (txt) x.textContent = txt; if (cls) x.className = cls; return x; }
    d.appendChild(el('h3', '🎙 Voice settings'));
    var l1 = el('label', 'Language for speech input and read aloud'); l1.setAttribute('for', 'voice-lang'); d.appendChild(l1);
    var sel = el('select'); sel.id = 'voice-lang';
    LANGS.forEach(function(l){ var o = el('option', l[1]); o.value = l[0]; if (l[0] === s.lang) o.selected = true; sel.appendChild(o); });
    sel.onchange = function(){ var c = load(); c.lang = sel.value; save(c); }; d.appendChild(sel);
    var row = el('label', '', 'vchk'); var cb = el('input'); cb.type = 'checkbox'; cb.id = 'voice-auto'; cb.checked = s.tts;
    cb.onchange = function(){ var c = load(); c.tts = cb.checked; save(c); if (!cb.checked) stopSpeak(); else if (!HAS_TTS) notify('This browser cannot read aloud.'); };
    row.appendChild(cb); row.appendChild(document.createTextNode(' Read new replies aloud automatically')); d.appendChild(row);
    d.appendChild(el('p', (SR ? '' : 'Speech input: not supported by this browser. ') + (HAS_TTS ? '' : 'Read aloud: not supported by this browser. ') + PRIVACY.replace(' Continue?', ''), 'vnote'));
    var b = el('div', '', 'vbtns');
    var t = el('button', 'Test voice'); t.type = 'button'; t.title = 'Read a short test sentence aloud'; t.onclick = function(){ speak('Voice output is working.', null); }; b.appendChild(t);
    var st = el('button', 'Stop'); st.type = 'button'; st.title = 'Stop dictation and reading aloud'; st.onclick = function(){ stopRec(); stopSpeak(); }; b.appendChild(st);
    var c = el('button', 'Close'); c.type = 'button'; c.title = 'Close the voice settings'; c.onclick = close; b.appendChild(c);
    d.appendChild(b);
    function close(){ document.removeEventListener('keydown', esc, true); d.remove(); }
    function esc(ev){ if (ev.key === 'Escape') { ev.stopPropagation(); close(); } }
    document.addEventListener('keydown', esc, true);
    document.body.appendChild(d); sel.focus();
  }

  /* ---------- Buttons ---------- */
  function mkBtn(cls, txt, title){ var b = document.createElement('button'); b.type = 'button'; b.className = cls; b.textContent = txt; b.title = title; b.setAttribute('aria-label', title); return b; }
  function addMic(field){
    if (field.dataset.voiceOn) return; field.dataset.voiceOn = '1';
    var g = document.createElement('div'); g.className = 'vgrp';
    var m = mkBtn('vmic icon-btn', '🎤', 'Dictate (speech to text)'); m.setAttribute('aria-pressed', 'false');
    m.onclick = function(ev){ ev.preventDefault(); startRec(field, m); };
    var s = mkBtn('vset icon-btn', '⚙', 'Voice settings (language, read aloud, privacy)'); s.onclick = function(ev){ ev.preventDefault(); openSettings(); };
    g.appendChild(m); g.appendChild(s); field.insertAdjacentElement('afterend', g);
  }
  function plain(node){ var c = node.cloneNode(true); var x = c.querySelectorAll('.vspeak,.cpy,.vgrp'); for (var i = 0; i < x.length; i++) x[i].remove(); return c.textContent || ''; }
  function addSpeak(node){
    if (node.querySelector(':scope > .vspeak')) return;
    var b = mkBtn('vspeak' + (node.classList.contains('res') ? ' cpy' : ' icon-btn'), '🔊', 'Read aloud'); b.setAttribute('aria-pressed', 'false');
    b.onclick = function(ev){ ev.preventDefault(); ev.stopPropagation(); speak(plain(node), b); };
    node.appendChild(b);
  }
  var waiting = new WeakSet();
  function scanBub(node){
    if (!node.classList || !node.classList.contains('bub') || !node.classList.contains('assistant')) return;
    if (node.classList.contains('wait')) { waiting.add(node); return; }
    addSpeak(node);
    if (waiting.has(node)) { waiting.delete(node); if (load().tts) speak(plain(node), node.querySelector(':scope > .vspeak')); }
  }
  function scan(root){
    if (!root || root.nodeType !== 1) return;
    var f = root.matches('[data-voice]') ? [root] : [];
    [].push.apply(f, root.querySelectorAll('[data-voice]')); f.forEach(function(x){ if (x.tagName === 'TEXTAREA' || x.tagName === 'INPUT') addMic(x); });
    var b = root.matches('.bub.assistant') ? [root] : []; [].push.apply(b, root.querySelectorAll('.bub.assistant')); b.forEach(scanBub);
    var r = root.matches('.res') ? [root] : []; [].push.apply(r, root.querySelectorAll('.res')); r.forEach(addSpeak);
  }
  function init(){
    var css = document.createElement('style');
    css.textContent = '.vgrp{display:flex;justify-content:flex-end;gap:2px;margin:2px 0}.vmic.on,.vspeak.on{color:#f97316}' +
      '.bub .vspeak{display:block;margin-top:4px}.res .vspeak{right:92px}' +
      '.vdlg{position:fixed;z-index:9999;left:50%;top:50%;transform:translate(-50%,-50%);width:min(440px,92vw);box-sizing:border-box;padding:18px;border-radius:12px;' +
      'background:var(--panel,#111113);color:var(--text,#e8e8ea);border:1px solid var(--line,#27272b);box-shadow:0 10px 40px rgba(0,0,0,.5);font:14px system-ui,sans-serif}' +
      '.vdlg h3{margin:0 0 10px}.vdlg label{display:block;margin:8px 0 4px}.vdlg select{width:100%;padding:8px;border-radius:8px;border:1px solid var(--line,#27272b);background:var(--bg,#0b0b0c);color:inherit;font:inherit}' +
      '.vdlg .vnote{font-size:12px;color:var(--mute,#9a9aa2)}.vdlg .vbtns{display:flex;gap:8px;justify-content:flex-end;margin-top:10px}.vdlg .vbtns button{padding:7px 12px;border-radius:8px;border:1px solid var(--line,#27272b);background:var(--panel2,#27272b);color:inherit;font:inherit;cursor:pointer;margin:0}';
    document.head.appendChild(css);
    scan(document.body);
    new MutationObserver(function(list){
      list.forEach(function(m){
        if (m.type === 'attributes') { scanBub(m.target); return; }
        m.addedNodes.forEach(function(n){ scan(n); });
        if (rec && recBtn && !document.body.contains(recBtn)) stopRec();
      });
    }).observe(document.body, {childList: true, subtree: true, attributes: true, attributeFilter: ['class'], attributeOldValue: false});
    document.addEventListener('visibilitychange', function(){ if (document.hidden) { stopRec(); stopSpeak(); } });
    window.addEventListener('pagehide', function(){ stopRec(); stopSpeak(); });
  }
  window.Voice = {supportedStt: !!SR, supportedTts: HAS_TTS, speak: speak, stop: function(){ stopRec(); stopSpeak(); }, settings: openSettings, lang: lang};
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', init); else init();
})();
