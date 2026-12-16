/* Nova-Team – alle Neben-Novas in EINEM eigenen Fenster (Owner-Wunsch 16.12.2026). Jede Neben-Nova ist eine
 * parallele Chat-Spur (Kennung "neben-…"). Redet nur mit /api/team und /api/answer; live kommt alles ueber
 * denselben Ereignis-Kanal wie Nova (/api/events), jedes Ereignis traegt seine Spur. */
(function () {
  'use strict';
  var TOKEN = new URLSearchParams(location.search).get('t') || '';
  var MAX_TEXT = 100000;
  var TEXT_EXT = /\.(txt|md|markdown|csv|tsv|json|log|py|js|ts|jsx|tsx|html?|css|xml|ya?ml|ini|cfg|conf|srt|sql|sh|bat|rs|go|java|c|cpp|h)$/i;
  var KOPF = /^\[Du bist ([^,\]]+), eine Neben-Nova[\s\S]*?\]\n\n/;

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
      var r = await fetch(path, { method: 'POST', headers: headers({ 'Content-Type': 'application/json' }),
                                  body: JSON.stringify(body || {}) });
      return await r.json();
    } catch (e) { return { ok: false, error: 'Keine Verbindung.' }; }
  }
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  var $ = function (id) { return document.getElementById(id); };
  var raster = $('tm-raster'), anzahl = $('tm-anzahl'), fehlerEl = $('tm-fehler');
  var novas = {};   // spur -> {box, log, ki, punkt, zustand, eingabe, tray, anhaenge, fragen}

  function fehler(t) { fehlerEl.textContent = t || ''; }

  function amEnde(log) { return log.scrollHeight - log.scrollTop - log.clientHeight < 40; }
  function nachUnten(n, warUnten) { if (warUnten) n.log.scrollTop = n.log.scrollHeight; }

  function blase(n, rolle, text) {
    var unten = amEnde(n.log);
    var z = el('div', 'tm-msg ' + (rolle === 'du' ? 'du' : 'ki'));
    var t = String(text || '');
    var auftrag = rolle === 'du' && KOPF.test(t);
    z.appendChild(el('span', 'tm-von', rolle === 'du' ? (auftrag ? 'Auftrag der Haupt-Nova' : 'Du') : n.name));
    var d = el('div', null, auftrag ? t.replace(KOPF, '') : t);
    z.appendChild(d);
    n.log.appendChild(z);
    nachUnten(n, unten);
    return d;
  }
  function zeile(n, cls, text) {
    var unten = amEnde(n.log);
    n.log.appendChild(el('div', cls, text));
    nachUnten(n, unten);
  }
  function zustandSetzen(n, busy) {
    n.box.classList.toggle('arbeitet', !!busy);
    n.zustand.textContent = busy ? 'arbeitet …' : 'bereit';
  }

  // -- Anhaenge -------------------------------------------------------------------------------------
  function lesen(f, alsText) {
    return new Promise(function (res, rej) {
      var fr = new FileReader();
      fr.onload = function () { res(fr.result); };
      fr.onerror = function () { rej(fr.error); };
      if (alsText) fr.readAsText(f); else fr.readAsDataURL(f);
    });
  }
  async function dateien(n, files) {
    for (var i = 0; i < files.length; i++) {
      var f = files[i];
      try {
        if (f.type && f.type.indexOf('image/') === 0) {
          n.anhaenge.push({ kind: 'bild', name: f.name || 'bild', data: await lesen(f, false) });
        } else if ((f.type && f.type.indexOf('text/') === 0) || TEXT_EXT.test(f.name || '')) {
          var t = String(await lesen(f, true) || '');
          if (t.length > MAX_TEXT) t = t.slice(0, MAX_TEXT) + '\n… (gekürzt)';
          n.anhaenge.push({ kind: 'text', name: f.name || 'datei.txt', text: t });
        } else {
          fehler('„' + (f.name || 'Datei') + '“ ist kein Bild und keine Textdatei – übersprungen.');
        }
      } catch (e) { fehler('„' + (f.name || 'Datei') + '“ ließ sich nicht lesen.'); }
    }
    trayZeigen(n);
  }
  function trayZeigen(n) {
    n.tray.replaceChildren();
    n.tray.hidden = n.anhaenge.length === 0;
    n.anhaenge.forEach(function (a, idx) {
      var c = el('div', 'tm-chip');
      if (a.kind === 'bild') { var im = el('img'); im.src = a.data; im.alt = ''; c.appendChild(im); }
      c.appendChild(el('span', null, (a.kind === 'bild' ? '' : '📄 ') + a.name));
      var x = el('b', null, '×'); x.title = 'Entfernen';
      x.addEventListener('click', function () { n.anhaenge.splice(idx, 1); trayZeigen(n); });
      c.appendChild(x);
      n.tray.appendChild(c);
    });
  }
  async function senden(n) {
    var text = n.eingabe.value.trim();
    var texte = n.anhaenge.filter(function (a) { return a.kind === 'text'; });
    var bilder = n.anhaenge.filter(function (a) { return a.kind === 'bild'; });
    if (!text && !texte.length && !bilder.length) return;
    var voll = texte.map(function (a) { return '[Datei: ' + a.name + ']\n' + a.text; }).join('\n\n');
    voll = text + (voll ? (text ? '\n\n' : '') + voll : '');
    var r = await post('/api/team', { aktion: 'senden', spur: n.spur, text: voll,
      images: bilder.map(function (a) { return { name: a.name, data: a.data }; }) });
    if (!r || r.ok === false) { fehler((r && r.error) || 'Senden ging nicht.'); return; }
    fehler('');
    n.eingabe.value = '';
    n.anhaenge = [];
    trayZeigen(n);
  }

  // -- Eine Neben-Nova als Kachel -------------------------------------------------------------------
  function kachel(info) {
    var box = el('section', 'tm-nova');
    var kopf = el('div', 'tm-nkopf');
    var punkt = el('span', 'tm-punkt');
    var name = el('span', 'tm-name', info.name);
    var zustand = el('span', 'tm-zustand');
    var x = el('button', 'tm-x', '×');
    x.type = 'button'; x.title = info.name + ' schließen'; x.setAttribute('aria-label', info.name + ' schließen');
    kopf.append(punkt, name, zustand, x);
    var log = el('div', 'tm-log');
    var unten = el('div', 'tm-eingabe');
    var tray = el('div', 'tm-tray'); tray.hidden = true;
    var reihe = el('div', 'tm-zeile');
    var clip = el('button', 'tm-btn sek', '📎');
    clip.type = 'button'; clip.title = 'Dateien oder Bilder anhängen';
    var datei = el('input'); datei.type = 'file'; datei.multiple = true; datei.hidden = true;
    var eingabe = el('textarea');
    eingabe.rows = 1; eingabe.placeholder = 'An ' + info.name + ' schreiben …';
    eingabe.setAttribute('aria-label', 'Nachricht an ' + info.name);
    var los = el('button', 'tm-btn', 'Senden'); los.type = 'button';
    reihe.append(clip, datei, eingabe, los);
    unten.append(tray, reihe);
    box.append(kopf, log, unten);
    var n = { spur: info.spur, name: info.name, box: box, log: log, ki: null, punkt: punkt, zustand: zustand,
              eingabe: eingabe, tray: tray, anhaenge: [], fragen: {} };
    clip.addEventListener('click', function () { datei.click(); });
    datei.addEventListener('change', function () { dateien(n, datei.files); datei.value = ''; });
    eingabe.addEventListener('paste', function (e) {
      var f = e.clipboardData && e.clipboardData.files;
      if (f && f.length) { e.preventDefault(); dateien(n, f); }
    });
    eingabe.addEventListener('keydown', function (e) {
      if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); senden(n); }
    });
    los.addEventListener('click', function () { senden(n); });
    x.addEventListener('click', async function () {
      if (!confirm(info.name + ' schließen? Ihr Verlauf in diesem Fenster ist dann weg.')) return;
      await post('/api/team', { aktion: 'schliessen', spur: n.spur });
      laden();
    });
    (info.verlauf || []).forEach(function (m) { blase(n, m.rolle, m.text); });
    zustandSetzen(n, info.busy);
    log.scrollTop = log.scrollHeight;
    return n;
  }

  function anzahlZeigen() {
    var k = Object.keys(novas).length;
    anzahl.textContent = k === 1 ? '1 Neben-Nova' : k + ' Neben-Novas';
    var leer = raster.querySelector('.tm-leer');
    if (!k && !leer) {
      raster.appendChild(el('div', 'tm-leer', 'Noch keine Neben-Nova. Sag Nova z. B. „Mach das parallel“ – oder lege oben selbst eine an.'));
    } else if (k && leer) { leer.remove(); }
  }

  async function laden() {
    var r = await getJson('/api/team');
    if (!r || !r.ok) { fehler((r && r.error) || 'Keine Verbindung zu Nova.'); return; }
    var da = {};
    (r.novas || []).forEach(function (info) {
      da[info.spur] = true;
      if (!novas[info.spur]) {
        novas[info.spur] = kachel(info);
        raster.appendChild(novas[info.spur].box);
      } else {
        zustandSetzen(novas[info.spur], info.busy);
      }
    });
    Object.keys(novas).forEach(function (s) {
      if (!da[s]) { novas[s].box.remove(); delete novas[s]; }
    });
    anzahlZeigen();
  }

  // -- Live-Ereignisse ------------------------------------------------------------------------------
  function ereignis(ev) {
    var spur = String(ev.spur || '');
    if (spur.indexOf('neben-') !== 0) return;
    var n = novas[spur];
    if (!n) { laden(); return; }
    switch (ev.type) {
      case 'user':
        n.ki = null;
        blase(n, 'du', (ev.text || '') + ((ev.images || []).length ? '\n📎 ' + ev.images.length + ' Bild(er)' : ''));
        break;
      case 'chunk': {
        if (!n.ki) n.ki = blase(n, 'ki', '');
        var unten = amEnde(n.log);
        n.ki.textContent += ev.text || '';
        nachUnten(n, unten);
        break;
      }
      case 'tool':
        n.ki = null;
        zeile(n, 'tm-schritt', '🔧 ' + (ev.name || '') + (ev.detail ? ' – ' + ev.detail : ''));
        break;
      case 'error':
        n.ki = null;
        zeile(n, 'tm-fehlertext', ev.text || 'Fehler.');
        break;
      case 'done': case 'stopped':
        n.ki = null;
        break;
      case 'state':
        if (ev.state) zustandSetzen(n, ev.state.busy);
        break;
      case 'ask': {
        var karte = el('div', 'tm-frage');
        karte.appendChild(el('div', null, n.name + ' fragt: ' + (ev.text || '')));
        var kn = el('div', 'tm-knoepfe');
        (ev.options || []).forEach(function (o) {
          var b = el('button', 'tm-btn sek', o.label || o.value);
          b.type = 'button';
          b.addEventListener('click', async function () {
            kn.querySelectorAll('button').forEach(function (x) { x.disabled = true; });
            await post('/api/answer', { id: ev.id, value: o.value, spur: n.spur });
          });
          kn.appendChild(b);
        });
        karte.appendChild(kn);
        n.fragen[ev.id] = karte;
        var u = amEnde(n.log);
        n.log.appendChild(karte);
        nachUnten(n, u);
        break;
      }
      case 'ask_done':
        if (n.fragen[ev.id]) { n.fragen[ev.id].remove(); delete n.fragen[ev.id]; }
        break;
      default:
        break;
    }
  }

  $('tm-neu').addEventListener('click', async function () {
    var name = $('tm-neu-name').value.trim();
    var r = await post('/api/team', { aktion: 'neu', name: name });
    if (!r || !r.ok) { fehler((r && r.error) || 'Ging nicht.'); return; }
    $('tm-neu-name').value = '';
    fehler('');
    await laden();
    var n = novas[r.spur];
    if (n) n.eingabe.focus();
  });

  try {
    var es = new EventSource('/api/events?t=' + encodeURIComponent(TOKEN));
    es.onmessage = function (m) {
      var ev; try { ev = JSON.parse(m.data); } catch (e) { return; }
      ereignis(ev);
    };
  } catch (e) { /* ohne Live-Strom: der Abgleich unten haelt die Liste trotzdem aktuell */ }
  setInterval(laden, 5000);   // neue/geschlossene Neben-Novas und Zustand abgleichen
  laden();
})();
