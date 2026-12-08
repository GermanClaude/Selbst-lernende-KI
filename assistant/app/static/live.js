/* Live-Fenster (Premium) – eigenes, schlankes Fenster mit zwei Modi (siehe live.html).
 * Liest denselben Ereignis-Kanal wie Nova (/api/events) und zeigt LIVE, was sie gerade tut:
 *   - "ruhe": ruhiger, IMMER aktueller Stand (nie eingefroren). Jede neue Aktion ersetzt sofort.
 *   - "kino": Ghostwriting (geänderte Stelle erscheint wie von Hand getippt) + CIA-artige Markierung,
 *     dazu der echte Gedanken-/Werkzeug-Strom (chunk/tool/agent/notice) als Analyse-Log.
 * Nur Anzeige – verändert nichts an Novas Arbeit. */
(function () {
  'use strict';
  var params = new URLSearchParams(location.search);
  var TOKEN = params.get('t') || '';

  var $ = function (id) { return document.getElementById(id); };
  var codeEl = $('code'), codeText = $('code-text'), caret = $('caret'), codeKarte = $('code-karte'),
      markup = $('markup'), dateiEl = $('datei'), aktionEl = $('aktion'), metaEl = $('meta'),
      statusEl = $('status'), punkt = $('punkt'), gedankeEl = $('gedanke'), feedEl = $('feed'),
      mRuhe = $('m-ruhe'), mKino = $('m-kino');
  var phasenEls = Array.prototype.slice.call(document.querySelectorAll('#phasen .phase'));

  // ------------------------------------------------------------------ Zustand
  var anfangsModus = (params.get('modus') === 'kino' || params.get('modus') === 'ruhe')
    ? params.get('modus') : (localStorage.getItem('ki-live-modus') || 'ruhe');
  var modus = 'ruhe';
  var state = { pfad: '', inhalt: '', reg: [0, 0], gedanke: '' };
  var animId = 0, markupT = 0;

  // ------------------------------------------------------------------ Helfer
  function basis(p) { var t = String(p || '').split(/[\\/]/); return t[t.length - 1] || String(p || ''); }
  function einzeiler(t) { t = String(t || '').replace(/\s+/g, ' ').trim(); return t.length > 200 ? '…' + t.slice(-200) : t; }
  function uhr() { var d = new Date(); return ('0' + d.getHours()).slice(-2) + ':' + ('0' + d.getMinutes()).slice(-2); }
  function span(cls, tx) { var s = document.createElement('span'); s.className = cls; s.textContent = tx; return s; }

  // Geänderter Bereich [start, ende] in "neu" gegenüber "alt" (null = alles neu).
  function region(alt, neu) {
    if (alt == null) return [0, neu.length];
    var n = Math.min(alt.length, neu.length), p = 0;
    while (p < n && alt.charCodeAt(p) === neu.charCodeAt(p)) p++;
    var s = 0, maxS = Math.min(alt.length - p, neu.length - p);
    while (s < maxS && alt.charCodeAt(alt.length - 1 - s) === neu.charCodeAt(neu.length - 1 - s)) s++;
    return [p, neu.length - s];
  }

  function cancelAnim() { if (animId) { cancelAnimationFrame(animId); animId = 0; } caret.style.display = 'none'; }

  // Endstand setzen: Präfix + <mark>geändert</mark> + Suffix (reiner Text, keine HTML-Injektion).
  function renderMitMark(neu, reg) {
    codeText.textContent = '';
    codeText.appendChild(document.createTextNode(neu.slice(0, reg[0])));
    var m = null, mid = neu.slice(reg[0], reg[1]);
    if (mid.length) { m = document.createElement('mark'); m.className = 'neu'; m.textContent = mid; codeText.appendChild(m); }
    codeText.appendChild(document.createTextNode(neu.slice(reg[1])));
    return m;
  }

  // Ghostwriting (nur Kino): unveränderter Teil sofort, geänderte Stelle wird "getippt".
  function tippe(neu, reg) {
    cancelAnim();
    var mid = neu.slice(reg[0], reg[1]), suf = neu.slice(reg[1]);
    codeText.textContent = '';
    codeText.appendChild(document.createTextNode(neu.slice(0, reg[0])));
    var m = document.createElement('mark'); m.className = 'neu'; codeText.appendChild(m);
    caret.style.display = 'inline-block';
    var MAX = 4000;                               // mehr wird nicht Zeichen für Zeichen getippt
    var tipp = mid.length > MAX ? mid.slice(0, MAX) : mid;
    var i = 0, step = Math.max(1, Math.ceil(tipp.length / 100));   // ~100 Bilder ≈ 1,6 s, egal wie lang
    function frame() {
      i += step;
      m.textContent = tipp.slice(0, i);
      codeEl.scrollTop = codeEl.scrollHeight;
      if (i < tipp.length) { animId = requestAnimationFrame(frame); return; }
      m.textContent = mid;                        // Rest (falls über MAX) sofort
      codeText.appendChild(document.createTextNode(suf));
      caret.style.display = 'none'; animId = 0;
      if (m.textContent.length) m.scrollIntoView({ block: 'nearest' });
      zeigeMarkup(m);
    }
    animId = requestAnimationFrame(frame);
  }

  // CIA-artiger Kasten + Zoom-Puls um die geänderte Stelle (nur Kino).
  function zeigeMarkup(m) {
    markup.classList.remove('zeig'); markup.style.display = 'none';
    if (!m || modus !== 'kino') return;
    var mr = m.getBoundingClientRect(), kr = codeKarte.getBoundingClientRect();
    if (mr.width < 1 && mr.height < 1) return;
    markup.style.left = (mr.left - kr.left - 4) + 'px';
    markup.style.top = (mr.top - kr.top - 4) + 'px';
    markup.style.width = (mr.width + 8) + 'px';
    markup.style.height = (mr.height + 8) + 'px';
    markup.style.display = 'block';
    void markup.offsetWidth;                      // Reflow -> Animation neu starten
    markup.classList.add('zeig');
    clearTimeout(markupT);
    markupT = setTimeout(function () { markup.classList.remove('zeig'); markup.style.display = 'none'; }, 2600);
  }

  function codeAnzeigen(pfad, inhalt, aktion, gekappt) {
    var leer = $('leer'); if (leer) leer.remove();
    dateiEl.textContent = basis(pfad); dateiEl.title = pfad;
    aktionEl.hidden = false; aktionEl.textContent = aktion || 'schreibt';
    metaEl.textContent = (inhalt.length) + ' Z.' + (gekappt ? ' (gekürzt)' : '');
    var alt = (state.pfad === pfad) ? state.inhalt : null;     // Diff nur gegen DIESELBE Datei
    var reg = region(alt, inhalt);
    state.pfad = pfad; state.inhalt = inhalt; state.reg = reg;
    if (modus === 'kino') { tippe(inhalt, reg); }
    else { cancelAnim(); var m = renderMitMark(inhalt, reg); if (m) m.scrollIntoView({ block: 'nearest' }); }
  }

  function renderGedanke() {
    if (modus === 'ruhe') { gedankeEl.textContent = einzeiler(state.gedanke); }
    else { gedankeEl.textContent = state.gedanke; gedankeEl.scrollTop = gedankeEl.scrollHeight; }
  }
  function gedankeStrom(text) { state.gedanke = (state.gedanke + String(text || '')).slice(-1600); renderGedanke(); }

  function feedPush(ic, tx, cls) {
    if (!tx) return;
    var li = document.createElement('li'); li.className = cls || '';
    li.appendChild(span('ic', ic)); li.appendChild(span('tx', tx)); li.appendChild(span('zeit', uhr()));
    feedEl.insertBefore(li, feedEl.firstChild);
    while (feedEl.children.length > 40) feedEl.removeChild(feedEl.lastChild);
  }

  // ------------------------------------------------------------------ Status + Phasen
  var PHASEN = {
    denkt: { t: 'Überlegt…', b: true, f: 'var(--denkt)' },
    werkzeug: { t: 'Arbeitet…', b: true, f: 'var(--werkzeug)' },
    datei: { t: 'Schreibt Datei…', b: true, f: 'var(--datei)' },
    schreibt: { t: 'Denkt laut…', b: true, f: 'var(--schreibt)' },
    bereit: { t: 'Bereit', b: false, f: 'var(--text-3)' },
    gestoppt: { t: 'Gestoppt', b: false, f: 'var(--text-3)' },
    fehler: { t: 'Fehler', b: false, f: 'var(--fehler)' }
  };
  function setPhase(ph) {
    var p = PHASEN[ph] || PHASEN.bereit;
    statusEl.textContent = p.t;
    document.body.classList.toggle('busy', !!p.b);
    punkt.style.background = p.f;
    phasenEls.forEach(function (el) { el.classList.toggle('an', el.getAttribute('data-ph') === ph); });
  }

  // ------------------------------------------------------------------ Modus
  function setModus(m) {
    modus = (m === 'kino') ? 'kino' : 'ruhe';
    document.body.classList.remove('modus-ruhe', 'modus-kino');
    document.body.classList.add('modus-' + modus);
    localStorage.setItem('ki-live-modus', modus);
    mRuhe.classList.toggle('an', modus === 'ruhe');
    mKino.classList.toggle('an', modus === 'kino');
    markup.classList.remove('zeig'); markup.style.display = 'none';
    cancelAnim();
    if (state.pfad) renderMitMark(state.inhalt, state.reg);   // aktuellen Stand sofort im neuen Modus zeigen
    renderGedanke();
  }
  mRuhe.addEventListener('click', function () { setModus('ruhe'); });
  mKino.addEventListener('click', function () { setModus('kino'); });

  // ------------------------------------------------------------------ Ereignisse
  function dispatch(ev) {
    switch (ev.type) {
      case 'hello': case 'state':
        if (ev.state && ev.state.busy) setPhase('denkt'); else if (ev.type === 'hello') setPhase('bereit');
        break;
      case 'user':
        if (ev.text) feedPush('🧑', String(ev.text), 'agent'); state.gedanke = ''; renderGedanke();
        break;
      case 'start':
        state.gedanke = ''; renderGedanke(); setPhase('denkt'); feedPush('🧠', 'überlegt …', 'notice');
        break;
      case 'thinking':
        if (ev.on) setPhase('denkt');
        break;
      case 'chunk':
        setPhase('schreibt'); gedankeStrom(ev.text);
        break;
      case 'tool':
        setPhase('werkzeug');
        feedPush('⚙', String(ev.name || 'Werkzeug') + (ev.detail ? ' — ' + String(ev.detail) : ''), 'tool');
        break;
      case 'agent':
        setPhase('werkzeug');
        feedPush('🤝', String(ev.role || 'Agent') + (ev.task ? ': ' + String(ev.task) : '') + (ev.phase ? ' (' + ev.phase + ')' : ''), 'agent');
        break;
      case 'livecode':
        setPhase('datei');
        codeAnzeigen(String(ev.pfad || ''), String(ev.inhalt == null ? '' : ev.inhalt), String(ev.aktion || ''), !!ev.gekappt);
        feedPush('✎', String(ev.aktion || 'schreibt') + ' ' + basis(ev.pfad), 'file');
        break;
      case 'notice':
        feedPush(ev.level === 'error' ? '⚠' : '•', String(ev.text || ''), ev.level === 'error' ? 'error' : 'notice');
        break;
      case 'done':
        setPhase('bereit'); caret.style.display = 'none';
        break;
      case 'stopped':
        setPhase('gestoppt'); caret.style.display = 'none';
        break;
      case 'error':
        setPhase('fehler'); caret.style.display = 'none';
        if (ev.text) feedPush('⚠', String(ev.text), 'error');
        break;
      default: break;    // alle anderen Nova-Ereignisse interessieren das Live-Fenster nicht
    }
  }

  // ------------------------------------------------------------------ Start
  setModus(anfangsModus);
  setPhase('bereit');
  try {
    var es = new EventSource('/api/events?t=' + encodeURIComponent(TOKEN));
    es.onmessage = function (m) { var ev; try { ev = JSON.parse(m.data); } catch (e) { return; } if (ev && ev.type) dispatch(ev); };
  } catch (e) { /* ohne Live-Strom bleibt das Fenster eben leer */ }
})();
