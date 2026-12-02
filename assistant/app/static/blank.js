/* Blanke KI – eigenes, schlankes Fenster (Roadmap DA). Eigenes Modell/Schluessel, OHNE Novas
 * Gedaechtnis/Protokolle/Persoenlichkeit, aber mit PC-Werkzeugen unter demselben Sicherheits-System.
 * Redet nur mit /api/blank; Live-Antworten kommen ueber denselben Ereignis-Kanal wie Nova (/api/events). */
(function () {
  'use strict';
  var TOKEN = new URLSearchParams(location.search).get('t') || '';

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
      schliessenBtn = $('bk-schliessen'), fehlerEl = $('bk-fehler');
  var kiEl = null;  // laufende KI-Blase waehrend des Streamings

  function fehler(t) { fehlerEl.textContent = t || ''; }

  function blase(rolle, text) {
    var z = document.createElement('div'); z.className = 'bk-msg ' + (rolle === 'du' ? 'du' : 'ki');
    var v = document.createElement('span'); v.className = 'bk-von'; v.textContent = rolle === 'du' ? 'Du' : 'KI';
    var d = document.createElement('div'); d.className = 'bk-text'; d.textContent = text || '';
    z.appendChild(v); z.appendChild(d); listeEl.appendChild(z);
    listeEl.scrollTop = listeEl.scrollHeight; return d;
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
    if (!t) { eingabe.focus(); return; }
    eingabe.value = ''; fehler('');
    var r = await post('/api/blank', { aktion: 'senden', text: t });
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
        setupZeigen((r && r.katalog) || []);
      }
    };
    if (z) { run(z); } else { getJson('/api/blank').then(function (r) { if (r && r.ok) run(r); }); }
  }

  sendBtn.addEventListener('click', senden);
  eingabe.addEventListener('keydown', function (e) {
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); senden(); }
  });
  schliessenBtn.addEventListener('click', async function () {
    await post('/api/blank', { aktion: 'schliessen' }); kiEl = null; fehler(''); laden();
  });

  // Live-Antworten: derselbe Ereignis-Kanal wie Nova; wir hoeren nur die blank_*-Ereignisse.
  try {
    var es = new EventSource('/api/events?t=' + encodeURIComponent(TOKEN));
    es.onmessage = function (m) {
      var ev; try { ev = JSON.parse(m.data); } catch (e) { return; }
      if (ev.type === 'blank_msg' && ev.rolle === 'du') { blase('du', ev.text || ''); kiEl = null; }
      else if (ev.type === 'blank_chunk') {
        if (!kiEl) { kiEl = blase('ki', ''); }
        kiEl.textContent += (ev.text || ''); listeEl.scrollTop = listeEl.scrollHeight;
      } else if (ev.type === 'blank_done') { kiEl = null; }
    };
  } catch (e) { /* ohne Live-Strom muss man eben neu laden */ }

  laden();
})();
