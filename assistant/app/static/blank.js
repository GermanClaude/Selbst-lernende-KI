/* Blanke KI – eigenes, schlankes Fenster (Roadmap DA). Eigenes Modell/Schluessel, OHNE Novas
 * Gedaechtnis/Protokolle/Persoenlichkeit, aber mit PC-Werkzeugen unter demselben Sicherheits-System.
 * Redet nur mit /api/blank; Live-Antworten kommen ueber denselben Ereignis-Kanal wie Nova (/api/events). */
(function () {
  'use strict';
  var TOKEN = new URLSearchParams(location.search).get('t') || '';
  var MAX_TEXT = 100000;   // Textdateien: so viele Zeichen hoechstens in die Nachricht

  function headers(extra) {
    var h = { 'X-KI-Token': TOKEN };
    if (extra) { for (var k in extra) h[k] = extra[k]; }
    return h;
  }
  async function getJson(path) {
    try { var r = await fetch(path, { headers: headers() }); return await r.json(); }
    catch (e) { return { ok: false, error: 'Keine Verbindung.' }; }
  }
  async function post(path, body) {
    try {
      var r = await fetch(path, {
        method: 'POST', headers: headers({ 'Content-Type': 'application/json' }),
        body: JSON.stringify(body || {}),
      });
      return await r.json();
    } catch (e) { return { ok: false, error: 'Keine Verbindung.' }; }
  }

  var $ = function (id) { return document.getElementById(id); };
  var setupEl = $('bk-setup'), chatEl = $('bk-chat'), listeEl = $('bk-liste'),
      eingabe = $('bk-eingabe'), sendBtn = $('bk-senden'), pille = $('bk-pille'),
      schliessenBtn = $('bk-schliessen'), fehlerEl = $('bk-fehler'),
      attachBtn = $('bk-attach'), dateiInput = $('bk-datei'), trayEl = $('bk-tray');
  var kiEl = null;          // laufende KI-Blase waehrend des Streamings
  var anhaenge = [];        // {kind:'bild', name, data} | {kind:'text', name, text}

  function fehler(t) { fehlerEl.textContent = t || ''; }

  // Eine Chat-Blase; bildUrls sind data:-URLs fuer die eigene (du-)Blase.
  function blase(rolle, text, bildUrls) {
    var z = document.createElement('div'); z.className = 'bk-msg ' + (rolle === 'du' ? 'du' : 'ki');
    var v = document.createElement('span'); v.className = 'bk-von'; v.textContent = rolle === 'du' ? 'Du' : 'KI';
    z.appendChild(v);
    var d = document.createElement('div'); d.className = 'bk-text'; d.textContent = text || ''; z.appendChild(d);
    (bildUrls || []).forEach(function (u) {
      var im = document.createElement('img'); im.className = 'bk-bild'; im.src = u; im.alt = 'Anhang'; z.appendChild(im);
    });
    listeEl.appendChild(z); listeEl.scrollTop = listeEl.scrollHeight; return d;
  }

  // -- Anhaenge: Bueroklammer -> Dateien lesen (Bilder als data-URL, Textdateien als Text) ----------
  var TEXT_EXT = /\.(txt|md|markdown|csv|tsv|json|log|py|js|ts|jsx|tsx|html?|css|xml|ya?ml|ini|cfg|conf|srt|sql|sh|bat|rs|go|java|c|cpp|h)$/i;
  function istText(f) { return (f.type && f.type.indexOf('text/') === 0) || TEXT_EXT.test(f.name || ''); }
  function lesen(f, alsText) {
    return new Promise(function (res, rej) {
      var fr = new FileReader();
      fr.onload = function () { res(fr.result); };
      fr.onerror = function () { rej(fr.error); };
      if (alsText) fr.readAsText(f); else fr.readAsDataURL(f);
    });
  }
  async function dateienHinzufuegen(files) {
    fehler('');
    for (var i = 0; i < files.length; i++) {
      var f = files[i];
      try {
        if (f.type && f.type.indexOf('image/') === 0) {
          anhaenge.push({ kind: 'bild', name: f.name || 'bild', data: await lesen(f, false) });
        } else if (istText(f)) {
          var t = String(await lesen(f, true) || '');
          if (t.length > MAX_TEXT) t = t.slice(0, MAX_TEXT) + '\n… (gekürzt)';
          anhaenge.push({ kind: 'text', name: f.name || 'datei.txt', text: t });
        } else {
          fehler('„' + (f.name || 'Datei') + '" ist kein Bild und keine Textdatei – übersprungen.');
        }
      } catch (e) { fehler('„' + (f.name || 'Datei') + '" ließ sich nicht lesen.'); }
    }
    trayZeigen();
  }
  function trayZeigen() {
    trayEl.replaceChildren();
    trayEl.hidden = anhaenge.length === 0;
    anhaenge.forEach(function (a, idx) {
      var c = document.createElement('div'); c.className = 'bk-chip';
      if (a.kind === 'bild') { var im = document.createElement('img'); im.src = a.data; c.appendChild(im); }
      var nm = document.createElement('span'); nm.className = 'bk-nm';
      nm.textContent = (a.kind === 'bild' ? '' : '📄 ') + a.name; c.appendChild(nm);
      var x = document.createElement('span'); x.className = 'bk-x'; x.textContent = '×'; x.title = 'Entfernen';
      x.addEventListener('click', function () { anhaenge.splice(idx, 1); trayZeigen(); });
      c.appendChild(x); trayEl.appendChild(c);
    });
  }

  function setupZeigen(katalog) {
    setupEl.replaceChildren();
    var provSel = document.createElement('select');
    (katalog || []).forEach(function (p) {
      var o = document.createElement('option'); o.value = p.provider;
      o.textContent = p.name + (p.ohne_schluessel ? ' (lokal)' : ''); provSel.appendChild(o);
    });
    var modSel = document.createElement('select');
    var keyInp = document.createElement('input');
    keyInp.type = 'password'; keyInp.autocomplete = 'off';
    keyInp.placeholder = 'API-Schlüssel (wird nicht gespeichert)';
    function modelleFuellen() {
      var p = (katalog || []).find(function (x) { return x.provider === provSel.value; })
              || { modelle: [], ohne_schluessel: false };
      modSel.replaceChildren();
      (p.modelle || []).forEach(function (m) {
        var o = document.createElement('option'); o.value = m.id; o.textContent = m.name; modSel.appendChild(o);
      });
      keyInp.hidden = !!p.ohne_schluessel;
    }
    provSel.addEventListener('change', modelleFuellen); modelleFuellen();
    function feld(label, el) {
      var w = document.createElement('div'); w.className = 'bk-feld';
      var l = document.createElement('label'); l.textContent = label; w.appendChild(l); w.appendChild(el); return w;
    }
    setupEl.appendChild(feld('Gehirn', provSel));
    setupEl.appendChild(feld('Modell', modSel));
    setupEl.appendChild(feld('Schlüssel', keyInp));
    var start = document.createElement('button'); start.className = 'bk-btn'; start.type = 'button';
    start.textContent = '▶ Starten';
    start.addEventListener('click', async function () {
      fehler('');
      var r = await post('/api/blank', { aktion: 'start', provider: provSel.value, modell: modSel.value, key: keyInp.value });
      if (r && r.ok) { keyInp.value = ''; laden(r); } else { fehler((r && r.error) || 'Ging nicht.'); }
    });
    var reihe = document.createElement('div'); reihe.className = 'bk-feld';
    reihe.appendChild(document.createElement('span')); reihe.appendChild(start);
    setupEl.appendChild(reihe);
  }

  async function senden() {
    var t = (eingabe.value || '').trim();
    var bilder = anhaenge.filter(function (a) { return a.kind === 'bild'; });
    var texte = anhaenge.filter(function (a) { return a.kind === 'text'; });
    if (!t && !bilder.length && !texte.length) { eingabe.focus(); return; }
    // Textdateien als zitierte Bloecke vor die eigentliche Nachricht haengen.
    var voll = texte.map(function (a) { return '[Datei: ' + a.name + ']\n' + a.text; }).join('\n\n');
    voll = voll ? (voll + (t ? '\n\n' + t : '')) : t;
    var images = bilder.map(function (a) { return { name: a.name, data: a.data }; });
    var thumbs = bilder.map(function (a) { return a.data; });
    // eigene Blase sofort zeigen (Text + Datei-Hinweise + Bild-Vorschauen), dann Eingabe/Anhaenge leeren.
    var zeile = t || (texte.length ? texte.map(function (a) { return '📄 ' + a.name; }).join(', ') : '');
    blase('du', zeile, thumbs); kiEl = null;
    eingabe.value = ''; anhaenge = []; trayZeigen(); fehler('');
    var r = await post('/api/blank', { aktion: 'senden', text: voll, images: images });
    if (!(r && r.ok)) { fehler((r && r.error) || 'Ging gerade nicht.'); }
  }

  function chatZeigen(z) {
    setupEl.hidden = true; chatEl.hidden = false; schliessenBtn.hidden = false;
    pille.hidden = false; pille.textContent = 'Aktiv: ' + (z.provider || '') + ' · ' + (z.modell || '');
    listeEl.replaceChildren(); kiEl = null;
    (z.verlauf || []).forEach(function (m) { blase(m.rolle, m.text); });
  }

  function laden(z) {
    var run = function (r) {
      if (r && r.aktiv) {
        chatZeigen(r);
      } else {
        setupEl.hidden = false; chatEl.hidden = true; schliessenBtn.hidden = true; pille.hidden = true;
        anhaenge = []; trayZeigen(); setupZeigen((r && r.katalog) || []);
      }
    };
    if (z) { run(z); } else { getJson('/api/blank').then(function (r) { if (r && r.ok) run(r); }); }
  }

  sendBtn.addEventListener('click', senden);
  eingabe.addEventListener('keydown', function (e) {
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); senden(); }
  });
  attachBtn.addEventListener('click', function () { dateiInput.click(); });
  dateiInput.addEventListener('change', function () {
    if (dateiInput.files && dateiInput.files.length) dateienHinzufuegen(dateiInput.files);
    dateiInput.value = '';
  });
  // Bild aus der Zwischenablage (Strg+V) direkt anhaengen.
  eingabe.addEventListener('paste', function (e) {
    var items = (e.clipboardData && e.clipboardData.items) || [];
    var bilder = [];
    for (var i = 0; i < items.length; i++) { if (items[i].type && items[i].type.indexOf('image/') === 0) { var f = items[i].getAsFile(); if (f) bilder.push(f); } }
    if (bilder.length) { e.preventDefault(); dateienHinzufuegen(bilder); }
  });
  schliessenBtn.addEventListener('click', async function () {
    await post('/api/blank', { aktion: 'schliessen' }); kiEl = null; anhaenge = []; trayZeigen(); fehler(''); laden();
  });

  // Live-Antworten: derselbe Ereignis-Kanal wie Nova; wir hoeren nur die blank_*-Ereignisse der KI.
  // Die eigene (du-)Blase zeigen wir schon beim Senden selbst (wegen der Bild-Vorschauen).
  try {
    var es = new EventSource('/api/events?t=' + encodeURIComponent(TOKEN));
    es.onmessage = function (m) {
      var ev; try { ev = JSON.parse(m.data); } catch (e) { return; }
      if (ev.type === 'blank_chunk') {
        if (!kiEl) { kiEl = blase('ki', ''); }
        kiEl.textContent += (ev.text || ''); listeEl.scrollTop = listeEl.scrollHeight;
      } else if (ev.type === 'blank_done') { kiEl = null; }
    };
  } catch (e) { /* ohne Live-Strom muss man eben neu laden */ }

  laden();
})();
