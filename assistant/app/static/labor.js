/* Nova – Dechiffrier-Labor (nur Owner). Redet nur mit /api/labor (Zustand/Ereignisse, Aktionen) und
 * /api/labor/bild (Vorschaubilder). Alles wird per textContent gesetzt – entschlüsselte Inhalte können hier nie
 * Code ausführen. */
(function () {
  'use strict';
  var TOKEN = new URLSearchParams(location.search).get('t') || '';
  var $ = function (id) { return document.getElementById(id); };
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function kopf(extra) {
    var h = { 'X-KI-Token': TOKEN };
    if (extra) for (var k in extra) h[k] = extra[k];
    return h;
  }
  async function hole(pfad) {
    var r = await fetch(pfad, { headers: kopf() });
    return r.json();
  }
  async function schicke(body) {
    var r = await fetch('/api/labor', { method: 'POST', headers: kopf({ 'Content-Type': 'application/json' }), body: JSON.stringify(body) });
    return r.json();
  }
  var REDUZIERT = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var S = { art: 'text', job: null, seit: 0, laeuft: false, datei: null, name: '', timer: 0, versuche: 0, besteKette: [] };

  // ---------------------------------------------------------------- Hintergrund: Zeichenregen + Uhr
  (function regen() {
    var c = $('regen'), ctx = c.getContext('2d');
    var spalten = [], zeichen = '0123456789ABCDEF<>/=+#%&$';
    function groesse() {
      c.width = innerWidth; c.height = innerHeight;
      spalten = Array.from({ length: Math.ceil(c.width / 16) }, function () { return Math.random() * c.height / 16; });
    }
    groesse();
    addEventListener('resize', groesse);
    if (REDUZIERT) return;
    setInterval(function () {
      ctx.fillStyle = 'rgba(3,7,10,0.12)';
      ctx.fillRect(0, 0, c.width, c.height);
      ctx.fillStyle = S.laeuft ? '#2de2ff' : '#39ff88';
      ctx.font = '13px Consolas, monospace';
      for (var i = 0; i < spalten.length; i++) {
        ctx.fillText(zeichen[(Math.random() * zeichen.length) | 0], i * 16, spalten[i] * 16);
        spalten[i] = spalten[i] * 16 > c.height && Math.random() > 0.975 ? 0 : spalten[i] + (S.laeuft ? 1.6 : 0.6);
      }
    }, 60);
  })();
  setInterval(function () { $('uhr').textContent = new Date().toLocaleTimeString('de-DE'); }, 1000);

  // ---------------------------------------------------------------- Eingabe
  document.querySelectorAll('.reiter-k').forEach(function (b) {
    b.addEventListener('click', function () {
      S.art = b.dataset.art;
      document.querySelectorAll('.reiter-k').forEach(function (x) {
        x.classList.toggle('an', x === b);
        x.setAttribute('aria-selected', x === b ? 'true' : 'false');
      });
      document.querySelectorAll('.art').forEach(function (a) { a.hidden = !a.classList.contains('art-' + S.art); });
      document.querySelector('.art-video-extra').hidden = S.art !== 'video';
      $('ein-datei').accept = S.art === 'bild' ? 'image/*' : S.art === 'video' ? 'video/*' : '';
      $('los').textContent = S.art === 'mathe' ? 'BERECHNEN ▶' : S.art === 'bild' || S.art === 'video' ? 'SCHÄRFEN & LESEN ▶' : 'ENTSCHLÜSSELN ▶';
    });
  });
  var ablage = $('ablage');
  ablage.addEventListener('click', function () { $('ein-datei').click(); });
  ablage.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); $('ein-datei').click(); } });
  ablage.addEventListener('dragover', function (e) { e.preventDefault(); ablage.classList.add('drueber'); });
  ablage.addEventListener('dragleave', function () { ablage.classList.remove('drueber'); });
  ablage.addEventListener('drop', function (e) {
    e.preventDefault(); ablage.classList.remove('drueber');
    if (e.dataTransfer.files[0]) dateiLesen(e.dataTransfer.files[0]);
  });
  $('ein-datei').addEventListener('change', function (e) { if (e.target.files[0]) dateiLesen(e.target.files[0]); });
  function dateiLesen(f) {
    if (f.size > 40 * 1024 * 1024) { log('Datei zu groß zum Hochladen (über 40 MB) – bitte den Pfad angeben.', 'warn'); return; }
    var r = new FileReader();
    r.onload = function () { S.datei = r.result; S.name = f.name; $('ablage-text').textContent = '▣ ' + f.name + ' · ' + Math.round(f.size / 1024) + ' KB'; };
    r.readAsDataURL(f);
  }

  // ---------------------------------------------------------------- Log
  function log(text, art) {
    var box = $('log');
    var z = el('div', art || '');
    var t = S.job ? ((performance.now() - S.start) / 1000).toFixed(3) : '';
    if (t) { z.append(el('span', 't', '[' + t + '] ')); }
    z.append(document.createTextNode(text));
    box.append(z);
    while (box.children.length > 600) box.firstChild.remove();
    box.scrollTop = box.scrollHeight;
  }
  function status(text, arbeit) {
    $('status').textContent = text;
    $('lampe').classList.toggle('arbeit', !!arbeit);
  }

  // ---------------------------------------------------------------- Start / Stopp
  $('los').addEventListener('click', starten);
  $('ein-text').addEventListener('keydown', function (e) { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) starten(); });
  $('stopp').addEventListener('click', function () { if (S.job) schicke({ aktion: 'stopp', id: S.job }); });
  async function starten() {
    if (S.laeuft) return;
    var body = { aktion: 'start', art: S.art, budget: Number($('budget').value) || 6, ki_lesen: $('ki-lesen').checked };
    if (S.art === 'text') body.text = $('ein-text').value;
    else if (S.art === 'mathe') body.text = $('ein-mathe').value;
    else {
      if (S.datei) { body.daten = S.datei; body.name = S.name; }
      body.pfad = $('ein-pfad').value.trim();
      if (S.art === 'video') {
        body.start_s = Number($('vid-start').value) || 0;
        if ($('vid-ende').value) body.ende_s = Number($('vid-ende').value);
        var b = $('vid-bereich').value.split(/[,; ]+/).map(Number).filter(function (x) { return isFinite(x); });
        if (b.length === 4) body.bereich = b;
      }
    }
    leeren();
    S.start = performance.now();
    var r;
    try { r = await schicke(body); } catch (e) { r = { ok: false, error: String(e) }; }
    if (!r.ok) { log('FEHLER: ' + (r.error || 'unbekannt'), 'fehler'); status('FEHLER', false); return; }
    S.job = r.id; S.seit = 0; S.laeuft = true; S.versuche = 0;
    $('los').disabled = true; $('stopp').hidden = false;
    status('ANALYSIERE …', true);
    log('>> Auftrag ' + r.id + ' gestartet (' + S.art.toUpperCase() + ')', 'phase');
    abfragen();
  }
  function leeren() {
    $('log').replaceChildren(); $('kette').replaceChildren(); $('kandidaten').replaceChildren(); $('bilder').replaceChildren();
    $('klartext').textContent = ''; $('klartext').classList.add('leer'); $('einschaetzung').textContent = '';
    $('ki-box').hidden = true; $('code-box').hidden = true; $('bilder').hidden = true; $('kand-kopf').hidden = true;
    $('kopieren').hidden = true; $('ki').hidden = true; $('dauer').textContent = ''; $('zaehler').textContent = '';
    S.besteKette = [];
  }
  async function abfragen() {
    if (!S.job) return;
    var d;
    try { d = await hole('/api/labor?id=' + encodeURIComponent(S.job) + '&seit=' + S.seit); } catch (e) { d = null; }
    if (d && d.ok && d.job) {
      d.job.ereignisse.forEach(ereignis);
      S.seit = d.job.naechste;
      if (d.job.fertig && S.laeuft) { fertig(d.job); }
      if (d.job.ki) kiZeigen(d.job.ki);
      if (d.job.ki && d.job.ki.status === 'laeuft') { setTimeout(abfragen, 400); return; }
    }
    if (S.laeuft) setTimeout(abfragen, 150);
  }

  // ---------------------------------------------------------------- Ereignisse
  function ereignis(e) {
    if (e.art === 'analyse') return analyseZeigen(e.analyse);
    if (e.art === 'versuch') {
      S.versuche++;
      $('zaehler').textContent = S.versuche + ' Versuche';
      if (e.ok) log('✓ ' + (e.kette ? e.kette.join(' › ') : e.verfahren) + '  [' + Math.round((e.wert || 0) * 100) + '%]  ' + (e.vorschau || ''), (e.wert || 0) >= 0.6 ? 'ok' : 'nein');
      else log('✗ ' + e.verfahren + (e.fehler ? ' – ' + e.fehler : ''), 'nein');
      return;
    }
    if (e.art === 'treffer') { log('■ TREFFER: ' + e.kette.join(' › ') + ' → ' + e.vorschau, 'treffer'); ketteZeigen(e.kette, true); return; }
    if (e.art === 'code') { log('⌘ Code: ' + (e.sprachen.join(', ') || 'unbekannt') + (e.entpackt && e.entpackt.length ? ' · entpackt: ' + e.entpackt.join(', ') : ''), 'phase'); return; }
    if (e.art === 'phase' || e.art === 'bild' || e.art === 'video' || e.art === 'mathe' || e.art === 'ki') { log('» ' + e.text, e.art === 'ki' ? 'warn' : 'phase'); return; }
    if (e.art === 'info') { log('i ' + e.text, 'warn'); return; }
    if (e.art === 'fehler') { log('FEHLER: ' + e.text, 'fehler'); return; }
    if (e.art === 'fertig') { log('■ Suche beendet: ' + e.versuche + ' Versuche in ' + e.dauer + ' s', 'phase'); }
  }
  function analyseZeigen(a) {
    if (!a) return;
    $('m-entropie').textContent = a.entropie.toFixed(2) + ' bit';
    $('m-entropie-b').style.width = Math.min(100, a.entropie / 8 * 100) + '%';
    $('m-groesse').textContent = a.groesse.toLocaleString('de-DE') + ' B';
    $('m-ic').textContent = a.koinzidenz != null ? a.koinzidenz.toFixed(3) : '–';
    $('einschaetzung').textContent = '◆ ' + (a.einschaetzung || '') + (a.dateityp ? '  [' + a.dateityp + ']' : '');
    var c = $('verteilung'), ctx = c.getContext('2d');
    var v = a.verteilung || [], max = Math.max.apply(null, v.concat([1]));
    ctx.clearRect(0, 0, c.width, c.height);
    var b = c.width / 16;
    v.forEach(function (n, i) {
      var h = (n / max) * (c.height - 4);
      ctx.fillStyle = i >= 2 && i <= 7 ? '#39ff88' : '#2de2ff';
      ctx.fillRect(i * b + 2, c.height - h, b - 4, h);
    });
  }
  function ketteZeigen(kette, ziel) {
    var k = $('kette');
    k.replaceChildren(el('span', 'knoten', 'EINGABE'));
    (kette || []).forEach(function (name, i) {
      k.append(el('span', 'pfeil', '→'));
      k.append(el('span', 'knoten' + (ziel && i === kette.length - 1 ? ' ziel' : ''), String(name).toUpperCase()));
    });
  }
  function enthuellen(ziel, text) {
    ziel.classList.remove('leer');
    if (REDUZIERT || !text || text.length > 1500) { ziel.textContent = text; return; }
    var zeichen = '01ABCDEF#%&$@<>/\\*+=';
    var start = performance.now(), dauer = 650;
    (function bild() {
      var p = Math.min(1, (performance.now() - start) / dauer);
      var n = Math.floor(text.length * p);
      var rest = '';
      for (var i = n; i < Math.min(text.length, n + 60); i++) rest += text[i] === '\n' || text[i] === ' ' ? text[i] : zeichen[(Math.random() * zeichen.length) | 0];
      ziel.textContent = text.slice(0, n) + rest;
      if (p < 1) requestAnimationFrame(bild); else ziel.textContent = text;
    })();
  }

  // ---------------------------------------------------------------- Ergebnis
  function fertig(job) {
    S.laeuft = false;
    $('los').disabled = false; $('stopp').hidden = true;
    $('dauer').textContent = job.dauer + ' s';
    if (job.fehler) { status('FEHLER', false); $('klartext').textContent = job.fehler; return; }
    status('FERTIG · ' + job.dauer + ' s', false);
    var e = job.ergebnis || {};
    if (job.art === 'mathe') return matheZeigen(e);
    if (job.art === 'bild' || job.art === 'video') return bilderZeigen(job, e);
    var k = (e.kandidaten || [])[0];
    if (k && (k.wert >= 0.35 || !e.analyse || !e.analyse.hash)) {
      ketteZeigen(k.kette.map(function (s) { return s.name + (s.notiz ? ' (' + s.notiz + ')' : ''); }), true);
      enthuellen($('klartext'), k.text || (k.dateityp ? '[' + k.dateityp + ']\n' : '') + k.hex);
      $('kopieren').hidden = false;
    } else {
      $('klartext').textContent = 'Kein lesbares Ergebnis. ' + ((e.analyse && e.analyse.einschaetzung) || '');
    }
    $('ki').hidden = false;
    var rest = (e.kandidaten || []).slice(1, 10);
    $('kand-kopf').hidden = !rest.length;
    rest.forEach(function (c) { $('kandidaten').append(kandidat(c)); });
    if (e.code) codeZeigen(e.code, e.spuren);
    else if (e.spuren && Object.keys(e.spuren).length) codeZeigen(null, e.spuren);
    if (e.zeichenketten && e.zeichenketten.length) {
      var box = $('code-box'); box.hidden = false;
      box.append(el('div', 'feld-kopf', 'LESBARE ZEICHENKETTEN (' + e.zeichenketten.length + ')'), el('pre', null, e.zeichenketten.slice(0, 120).join('\n')));
    }
  }
  function kandidat(c) {
    var d = el('div', 'kand');
    var kk = el('div', 'kand-kopf');
    kk.append(el('span', null, c.kette.map(function (s) { return s.name; }).join(' › ')), el('span', null, Math.round(c.wert * 100) + '%'));
    d.append(kk, el('div', 'kand-text', c.text || c.dateityp || c.hex));
    var b = el('div', 'wert-balken'), s = el('span');
    s.style.width = Math.round(c.wert * 100) + '%';
    b.append(s); d.append(b);
    d.addEventListener('click', function () {
      ketteZeigen(c.kette.map(function (x) { return x.name; }), true);
      enthuellen($('klartext'), c.text || c.hex);
    });
    return d;
  }
  function codeZeigen(code, spuren) {
    var box = $('code-box'); box.hidden = false; box.replaceChildren();
    if (code) {
      box.append(el('div', 'feld-kopf', 'CODE-ANALYSE · ' + ((code.sprachen || []).join(', ') || 'Sprache unklar')));
      (code.entpackt || []).forEach(function (f) { box.append(el('div', 'dezent', '▸ ' + f.art), el('pre', null, f.aus)); });
      (code.bloecke || []).forEach(function (b) { box.append(el('div', 'dezent', '▸ Eingebetteter Block ' + b.block.slice(0, 24) + '…'), el('pre', null, b.bestes.text || b.bestes.hex)); });
    }
    if (spuren && Object.keys(spuren).length) {
      box.append(el('div', 'feld-kopf', 'SPUREN'));
      Object.keys(spuren).forEach(function (art) {
        var z = el('div', null); z.append(el('span', 'dezent', art + ': '));
        spuren[art].forEach(function (w) { z.append(el('span', 'chip', w)); });
        box.append(z);
      });
    }
  }
  function matheZeigen(e) {
    if (!e.ok) { $('klartext').classList.remove('leer'); $('klartext').textContent = 'Nicht lösbar: ' + (e.error || ''); return; }
    var k = $('klartext'); k.classList.remove('leer'); k.replaceChildren();
    k.append(el('div', 'mathe-gross', e.ergebnis));
    if (e.numerisch) k.append(el('div', null, '≈ ' + e.numerisch));
    if (e.formel_vom_gehirn) k.append(el('div', 'dezent', 'Formel vom Gehirn: ' + e.formel_vom_gehirn));
    ketteZeigen([e.art.toUpperCase(), 'SYMPY', e.dauer + ' s'], true);
    $('kopieren').hidden = false;
  }
  function bilderZeigen(job, e) {
    var box = $('bilder'); box.hidden = false; box.replaceChildren();
    if (job.bilder.indexOf('original') >= 0) box.append(bildKachel(job, 'original', 'ORIGINAL', '', false));
    (e.fassungen || []).forEach(function (f) {
      if (job.bilder.indexOf(f.id) >= 0) box.append(bildKachel(job, f.id, f.name + ' · Schärfe ' + f.schaerfe, f.text, f.id === e.beste));
    });
    var text = e.ki_lesung ? e.ki_lesung : e.text;
    ketteZeigen([job.art === 'video' ? (e.einzelbilder + ' BILDER GESTAPELT') : 'GESCHÄRFT', 'TEXTERKENNUNG'].concat(e.ki_lesung ? ['KI-LESUNG'] : []), true);
    enthuellen($('klartext'), text || e.hinweis || 'Kein Text gefunden.');
    if (e.ki_lesung && e.text) $('kandidaten').append(kandidat({ kette: [{ name: 'Texterkennung' }], wert: 0.6, text: e.text, hex: '' }));
    $('kopieren').hidden = !text; $('ki').hidden = false;
  }
  function bildKachel(job, name, titel, text, beste) {
    var d = el('div', 'bild' + (beste ? ' beste' : ''));
    var img = el('img');
    img.alt = titel;
    img.src = '/api/labor/bild?id=' + encodeURIComponent(job.id) + '&name=' + encodeURIComponent(name) + '&t=' + encodeURIComponent(TOKEN);
    d.append(img, el('div', 'bild-name', (beste ? '★ ' : '') + titel));
    if (text) d.append(el('div', 'bild-text', text));
    return d;
  }

  // ---------------------------------------------------------------- KI / Kopieren / Schlüssel
  $('ki').addEventListener('click', async function () {
    if (!S.job) return;
    var r = await schicke({ aktion: 'ki', id: S.job });
    if (!r.ok) { log('KI: ' + (r.error || 'ging nicht'), 'fehler'); return; }
    $('ki-box').hidden = false; $('ki-text').textContent = 'Nova denkt nach …';
    status('KI-AUSWERTUNG …', true);
    S.laeuft = false; abfragenKi();
  });
  async function abfragenKi() {
    var d = await hole('/api/labor?id=' + encodeURIComponent(S.job) + '&seit=' + S.seit);
    if (d && d.ok && d.job) {
      d.job.ereignisse.forEach(ereignis); S.seit = d.job.naechste;
      if (d.job.ki) kiZeigen(d.job.ki);
      if (d.job.ki && d.job.ki.status === 'laeuft') { setTimeout(abfragenKi, 400); return; }
    }
    status('FERTIG', false);
  }
  function kiZeigen(ki) {
    $('ki-box').hidden = false;
    if (ki.status === 'laeuft') return;
    $('ki-text').textContent = ki.text || '';
    var v = $('ki-versuche'); v.replaceChildren();
    (ki.versuche || []).forEach(function (x) {
      if (x.kandidat) v.append(kandidat(Object.assign({}, x.kandidat, { kette: [{ name: 'KI: ' + x.vorschlag.verfahren + ' ' + (x.vorschlag.schluessel || '') }] })));
    });
  }
  $('kopieren').addEventListener('click', async function () {
    try { await navigator.clipboard.writeText($('klartext').textContent); log('In die Zwischenablage kopiert.', 'ok'); }
    catch (e) { log('Kopieren ging nicht.', 'fehler'); }
  });
  $('hs-los').addEventListener('click', async function () {
    if (!S.job) { log('Erst etwas analysieren.', 'warn'); return; }
    var r = await schicke({ aktion: 'schluessel', id: S.job, verfahren: $('hs-verfahren').value, schluessel: $('hs-schluessel').value });
    if (!r.ok) { log('Schlüssel: ' + (r.error || 'ging nicht'), 'fehler'); return; }
    $('kandidaten').prepend(kandidat(r.kandidat));
    ketteZeigen(r.kandidat.kette.map(function (s) { return s.name; }), true);
    enthuellen($('klartext'), r.kandidat.text || r.kandidat.hex);
  });

  // ---------------------------------------------------------------- Start: darf ich?
  hole('/api/labor').then(function (d) {
    if (!d || d.erlaubt === false || !d.ok) {
      $('raster').hidden = true; $('gesperrt').hidden = false; status('GESPERRT', false);
      return;
    }
    status('BEREIT', false);
    log('Nova Dechiffrier-Labor bereit. Eingabe einfügen und ENTSCHLÜSSELN (Strg+Enter).', 'phase');
  }).catch(function () { status('KEINE VERBINDUNG', false); });
})();
