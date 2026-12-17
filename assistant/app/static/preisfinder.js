/* Preisfinder (Wunschliste 17) – eigener Chat für Preisvergleiche, bewusst NICHT der normale Chat.
 * Redet nur mit /api/preisfinder (GET Zustand, POST Aktionen), /api/preisfinder/bild (Produktbilder über Novas
 * eigenen Server – die Seite darf nur Bilder von 'self' laden) und /api/answer (Rückfragen der Spur).
 * Live-Schritte kommen über den Ereignis-Kanal (/api/events, Spur "preisfinder"). Alles wird per textContent
 * gesetzt – Texte aus Shops/Webseiten können hier nie Code ausführen. */
(function () {
  'use strict';
  var TOKEN = new URLSearchParams(location.search).get('t') || '';
  var SPUR = 'preisfinder';
  var BEISPIELE = ['Samsung 990 Pro 2 TB', 'Akku-Rasenmäher bis 300 €', 'LEGO Technic Porsche', 'Kaffeebohnen 1 kg Bio'];
  var WERKZEUG = { web_suche: 'Sucht im Netz', web_abrufen: 'Liest eine Seite', browser: 'Schaut im Browser nach',
                   preisvergleich: 'Prüft Shops und Preise' };

  var $ = function (id) { return document.getElementById(id); };
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function headers(extra) {
    var h = { 'X-KI-Token': TOKEN };
    if (extra) { for (var k in extra) h[k] = extra[k]; }
    return h;
  }
  async function getJson(path) {
    try { var r = await fetch(path, { headers: headers() }); return await r.json(); }
    catch (e) { return { ok: false, error: 'Keine Verbindung zu Nova.' }; }
  }
  async function post(body) {
    try {
      var r = await fetch('/api/preisfinder', { method: 'POST', headers: headers({ 'Content-Type': 'application/json' }),
                                                body: JSON.stringify(body || {}) });
      return await r.json();
    } catch (e) { return { ok: false, error: 'Keine Verbindung zu Nova.' }; }
  }

  var S = {
    stand: 0, aktiv: true, laeuft: false, auftrag: null, auftragSeit: 0,
    kategorien: [], katById: {}, kategorieWahl: 'auto',
    suche: null, sucheId: '', filterWerte: {}, verlauf: [],
    bildNr: 0, sort: 'gesamt', schritte: [], vorschritte: [], fragen: {}, schreibt: false,
    filterTimer: null, filterOffen: 0, wuenscheBeruehrt: false, katGebaut: false,
  };

  // -- Format ---------------------------------------------------------------------------------------------
  function geld(wert, waehrung) {
    if (wert == null || isNaN(wert)) return '–';
    try { return new Intl.NumberFormat('de-DE', { style: 'currency', currency: waehrung || 'EUR' }).format(wert); }
    catch (e) { return Number(wert).toFixed(2).replace('.', ',') + ' ' + (waehrung || ''); }
  }
  function zahl(x) { return String(x).replace('.', ','); }
  function wann(t) {
    if (!t) return '';
    var d = new Date(t * 1000), jetzt = new Date();
    var s = (jetzt - d) / 1000;
    if (s < 60) return 'gerade eben';
    if (s < 3600) return 'vor ' + Math.round(s / 60) + ' Min.';
    if (d.toDateString() === jetzt.toDateString()) return 'heute ' + d.toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' });
    return d.toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit' });
  }
  function fehler(t) { $('pf-fehler').textContent = t || ''; }

  // -- Kategorie-Chips ------------------------------------------------------------------------------------
  function katBauen() {
    var box = $('pf-kats');
    box.replaceChildren();
    var alle = [{ id: 'auto', titel: 'Automatisch', symbol: '✨' }].concat(S.kategorien);
    alle.forEach(function (k) {
      var b = el('button', 'pf-kat');
      b.type = 'button';
      b.dataset.kat = k.id;
      b.setAttribute('role', 'radio');
      b.setAttribute('aria-label', k.titel);
      b.appendChild(el('span', null, k.symbol || ''));
      b.appendChild(el('span', null, k.titel));
      var erkannt = el('span', 'erkannt');
      b.appendChild(erkannt);
      b.addEventListener('click', function () { katWaehlen(k.id); });
      box.appendChild(b);
    });
    S.katGebaut = true;
    katZeigen();
  }
  function katZeigen() {
    var erkannt = S.suche && S.suche.kategorie_auto ? S.suche.kategorie : '';
    document.querySelectorAll('.pf-kat').forEach(function (b) {
      var an = b.dataset.kat === S.kategorieWahl;
      b.classList.toggle('an', an);
      b.setAttribute('aria-checked', an ? 'true' : 'false');
      b.querySelector('.erkannt').textContent = (S.kategorieWahl === 'auto' && b.dataset.kat === erkannt) ? '· erkannt' : '';
    });
  }
  async function katWaehlen(id) {
    S.kategorieWahl = id;
    katZeigen();
    if (S.suche && S.suche.status !== 'laeuft' && id !== 'auto') {
      var r = await post({ aktion: 'filtern', id: S.suche.id, filter: S.filterWerte, kategorie: id });
      if (r && r.ok && r.suche) { S.stand = r.stand || S.stand; sucheUebernehmen(r.suche, true); }
      return;
    }
    filterRendern(true);
  }

  // -- Filter ---------------------------------------------------------------------------------------------
  function aktuelleDefs() {
    if (S.suche && S.suche.filter) return S.suche.filter;
    var k = S.katById[S.kategorieWahl] || S.katById.allgemein;
    return k ? k.filter : [];
  }
  function gesetzt(d, v) {
    if (v == null || v === '' || v === false) return false;
    if (Array.isArray(v)) return v.length > 0;
    if (typeof v === 'object') return v.min != null || v.max != null;
    return true;
  }
  function filterZahl() {
    var n = 0;
    aktuelleDefs().forEach(function (d) { if (gesetzt(d, S.filterWerte[d.id])) n++; });
    $('pf-fzahl').textContent = n ? '(' + n + ')' : '';
  }
  function zahlFeld(platzhalter, wert, aenderung, titel) {
    var i = el('input');
    i.setAttribute('aria-label', (titel ? titel + ' ' : '') + platzhalter);
    i.type = 'number'; i.step = 'any'; i.min = '0'; i.placeholder = platzhalter;
    if (wert != null) i.value = wert;
    i.addEventListener('input', function () { aenderung(i.value === '' ? null : Number(i.value)); });
    return i;
  }
  function filterGruppe(d) {
    var g = el('div', 'pf-fgruppe');
    var t = el('div', 'pf-ftitel', d.titel + (d.einheit && d.art !== 'spanne' ? ' (' + d.einheit + ')' : ''));
    if (S.suche && S.suche.anzahl && d.pruefbar === false && d.art !== 'schalter') {
      var f = el('span', 'frage', '· fragt Nova');
      f.title = 'An den Angeboten steht dazu noch nichts – Nova kann gezielt danach suchen.';
      t.appendChild(f);
    }
    g.appendChild(t);
    var v = S.filterWerte[d.id];
    if (d.art === 'spanne') {
      var z = el('div', 'pf-fzeile');
      var cur = (v && typeof v === 'object') ? v : {};
      var setze = function (teil, wert) {
        var neu = Object.assign({}, (S.filterWerte[d.id] && typeof S.filterWerte[d.id] === 'object') ? S.filterWerte[d.id] : {});
        if (wert == null) delete neu[teil]; else neu[teil] = wert;
        if (neu.min == null && neu.max == null) delete S.filterWerte[d.id]; else S.filterWerte[d.id] = neu;
        geaendert();
      };
      z.appendChild(zahlFeld('von', cur.min, function (w) { setze('min', w); }, d.titel));
      z.appendChild(el('span', null, '–'));
      z.appendChild(zahlFeld('bis', cur.max, function (w) { setze('max', w); }, d.titel));
      if (d.einheit) z.appendChild(el('span', null, d.einheit));
      g.appendChild(z);
    } else if (d.art === 'min' || d.art === 'max') {
      var z2 = el('div', 'pf-fzeile');
      z2.appendChild(zahlFeld(d.art === 'min' ? 'mindestens' : 'höchstens', typeof v === 'number' ? v : null, function (w) {
        if (w == null) delete S.filterWerte[d.id]; else S.filterWerte[d.id] = w;
        geaendert();
      }, d.titel));
      g.appendChild(z2);
    } else if (d.art === 'auswahl') {
      var box = el('div', 'pf-optionen');
      var gewaehlt = Array.isArray(v) ? v.slice() : (v ? [v] : []);
      (d.optionen || d.werte || []).forEach(function (o) {
        var b = el('button', 'pf-opt' + (gewaehlt.indexOf(o) >= 0 ? ' an' : ''), o);
        b.type = 'button';
        b.setAttribute('aria-pressed', gewaehlt.indexOf(o) >= 0 ? 'true' : 'false');
        b.addEventListener('click', function () {
          var liste = Array.isArray(S.filterWerte[d.id]) ? S.filterWerte[d.id].slice() : [];
          var i = liste.indexOf(o);
          if (i >= 0) liste.splice(i, 1); else liste.push(o);
          if (liste.length) S.filterWerte[d.id] = liste; else delete S.filterWerte[d.id];
          b.classList.toggle('an', i < 0);
          b.setAttribute('aria-pressed', i < 0 ? 'true' : 'false');
          geaendert();
        });
        box.appendChild(b);
      });
      if (!(d.optionen || d.werte || []).length) {
        var frei = el('input');
        frei.type = 'text'; frei.placeholder = 'z. B. ' + d.titel; frei.maxLength = 60;
        frei.setAttribute('aria-label', d.titel);
        frei.value = gewaehlt.join(', ');
        frei.addEventListener('input', function () {
          var liste = frei.value.split(',').map(function (x) { return x.trim(); }).filter(Boolean);
          if (liste.length) S.filterWerte[d.id] = liste; else delete S.filterWerte[d.id];
          geaendert();
        });
        var zf = el('div', 'pf-fzeile'); zf.appendChild(frei); g.appendChild(zf);
      } else {
        g.appendChild(box);
      }
    } else if (d.art === 'schalter') {
      var lab = el('label', 'pf-schalter');
      var c = el('input'); c.type = 'checkbox'; c.checked = v === true;
      c.setAttribute('aria-label', d.titel);
      c.addEventListener('change', function () {
        if (c.checked) S.filterWerte[d.id] = true; else delete S.filterWerte[d.id];
        geaendert();
      });
      lab.appendChild(c); lab.appendChild(el('span', null, 'ja'));
      g.appendChild(lab);
    } else {
      var zt = el('div', 'pf-fzeile');
      var ti = el('input'); ti.type = 'text'; ti.maxLength = 100; ti.placeholder = 'enthält …';
      ti.setAttribute('aria-label', d.titel);
      ti.value = typeof v === 'string' ? v : '';
      ti.addEventListener('input', function () {
        if (ti.value.trim()) S.filterWerte[d.id] = ti.value.trim(); else delete S.filterWerte[d.id];
        geaendert();
      });
      zt.appendChild(ti); g.appendChild(zt);
    }
    return g;
  }
  var filterSchluessel = '';
  function filterRendern(erzwingen) {
    var liste = $('pf-fliste');
    var defs = aktuelleDefs();
    var schl = (S.suche ? S.suche.id : 'ohne') + '|' + S.kategorieWahl + '|' + defs.map(function (d) {
      return d.id + ':' + (d.optionen || []).length + ':' + (d.pruefbar ? 1 : 0); }).join(',');
    if (!erzwingen && schl === filterSchluessel && liste.contains(document.activeElement)) { filterZahl(); return; }
    if (!erzwingen && schl === filterSchluessel && S.filterOffen) { filterZahl(); return; }
    filterSchluessel = schl;
    liste.replaceChildren();
    defs.forEach(function (d) { liste.appendChild(filterGruppe(d)); });
    filterZahl();
  }
  function geaendert() {
    filterZahl();
    if (!S.suche || S.suche.status === 'laeuft') return;   // vor der Suche: gehen beim Suchen als Wünsche mit
    S.filterOffen++;
    clearTimeout(S.filterTimer);
    S.filterTimer = setTimeout(async function () {
      var id = S.suche.id;
      var r = await post({ aktion: 'filtern', id: id, filter: S.filterWerte });
      S.filterOffen = Math.max(0, S.filterOffen - 1);
      if (r && r.ok && r.suche && S.suche && S.suche.id === id) {
        S.stand = r.stand || S.stand;
        S.suche = r.suche;
        ergebnisRendern();
      } else if (r && r.error) { fehler(r.error); }
    }, 300);
  }

  // -- Ergebnis -------------------------------------------------------------------------------------------
  function bildUrl(nr) {
    return '/api/preisfinder/bild?id=' + encodeURIComponent(S.suche.id) + '&nr=' + nr + '&t=' + encodeURIComponent(TOKEN);
  }
  var bilderSchluessel = '';
  function bilderRendern(p) {
    var box = $('pf-bildbox'), thumbs = $('pf-thumbs');
    var n = Number(p.bilder || 0);
    if (S.bildNr >= n) S.bildNr = 0;
    var schl = S.suche.id + '|' + (S.suche.runden || 0) + '|' + n + '|' + S.bildNr;
    if (schl === bilderSchluessel) return;          // gleiche Bilder: nicht neu laden (kein Flackern)
    bilderSchluessel = schl;
    box.replaceChildren(); thumbs.replaceChildren();
    if (!n) { box.className = 'pf-bildbox leer'; box.appendChild(el('span', null, '📦')); return; }
    if (S.bildNr >= n) S.bildNr = 0;
    box.className = 'pf-bildbox';
    var gross = el('img'); gross.alt = p.name || 'Produktbild';
    gross.addEventListener('error', function () {
      box.className = 'pf-bildbox leer'; box.replaceChildren(el('span', null, '📦'));
    });
    gross.src = bildUrl(S.bildNr);
    box.appendChild(gross);
    if (n < 2) return;
    for (var i = 0; i < n; i++) {
      (function (nr) {
        var b = el('button', nr === S.bildNr ? 'an' : '');
        b.type = 'button'; b.title = 'Bild ' + (nr + 1);
        var im = el('img'); im.alt = ''; im.loading = 'lazy';
        im.addEventListener('error', function () { b.remove(); });
        im.src = bildUrl(nr);
        b.appendChild(im);
        b.addEventListener('click', function () { S.bildNr = nr; bilderRendern(p); });
        thumbs.appendChild(b);
      })(i);
    }
  }
  function produktRendern(s) {
    var p = s.produkt || {};
    $('pf-p-kat').textContent = (s.kategorie_titel || '') + (s.kategorie_auto ? ' · automatisch erkannt' : '');
    $('pf-p-name').textContent = p.name || s.anfrage;
    var meta = [];
    if (p.hersteller) meta.push(p.hersteller);
    if (p.modell) meta.push('Modell ' + p.modell);
    if (p.artikelnummer) meta.push('Art.-Nr. ' + p.artikelnummer);
    if (p.ean) meta.push('EAN ' + p.ean);
    $('pf-p-meta').textContent = meta.join(' · ');
    $('pf-p-text').textContent = p.kurzbeschreibung || (s.status === 'laeuft' ? 'Nova sammelt gerade die Produktinfos …' : '');
    var chips = $('pf-p-chips');
    chips.replaceChildren();
    if (p.masse) chips.appendChild(el('span', 'pf-chip', '📐 ' + p.masse));
    if (p.gewicht) chips.appendChild(el('span', 'pf-chip', '⚖️ ' + p.gewicht));
    var tab = $('pf-p-daten');
    tab.replaceChildren();
    Object.keys(p.wichtigste_daten || {}).forEach(function (k) {
      var tr = el('tr');
      tr.appendChild(el('td', null, k));
      tr.appendChild(el('td', null, p.wichtigste_daten[k]));
      tab.appendChild(tr);
    });
    var band = $('pf-preisband');
    band.replaceChildren();
    var alle = (s.angebote || []);
    if (alle.length) {
      var best = alle.reduce(function (a, b) { return (b.gesamt < a.gesamt) ? b : a; });
      band.appendChild(el('span', 'ab', 'ab ' + geld(best.gesamt, best.waehrung)));
      band.appendChild(el('small', null, 'bei ' + best.shop + ' · ' + s.anzahl + (s.anzahl === 1 ? ' Angebot' : ' Angebote')));
    }
    var notiz = $('pf-notiz');
    notiz.textContent = s.notiz || '';
    notiz.hidden = !s.notiz;
    bilderRendern(p);
  }
  function sortiert(liste) {
    var a = liste.slice();
    var nachGesamt = function (x, y) { return (x.gesamt - y.gesamt) || (x.nr - y.nr); };
    if (S.sort === 'preis') a.sort(function (x, y) { return (x.preis - y.preis) || nachGesamt(x, y); });
    else if (S.sort === 'lieferzeit') a.sort(function (x, y) {
      var lx = x.lieferzeit_tage == null ? 999 : x.lieferzeit_tage, ly = y.lieferzeit_tage == null ? 999 : y.lieferzeit_tage;
      return (lx - ly) || nachGesamt(x, y); });
    else if (S.sort === 'bewertung') a.sort(function (x, y) {
      var bx = x.shop_bewertung == null ? -1 : x.shop_bewertung, by = y.shop_bewertung == null ? -1 : y.shop_bewertung;
      return (by - bx) || nachGesamt(x, y); });
    else a.sort(function (x, y) { return x.nr - y.nr; });
    return a;
  }
  var VERTRAUEN = { gut: ['gut', 'Shop unauffällig'], unklar: ['unklar', 'Shop unklar'], vorsicht: ['vorsicht', 'Vorsicht'] };
  async function zumShop(nr, knopf) {
    if (knopf) knopf.disabled = true;
    var r = await post({ aktion: 'oeffnen', id: S.suche.id, nr: nr });
    if (knopf) setTimeout(function () { knopf.disabled = false; }, 1200);
    if (!r || !r.ok) fehler((r && r.error) || 'Der Shop ließ sich nicht öffnen.'); else fehler('');
  }
  function angebotZeile(a, i) {
    var li = el('li', 'pf-angebot' + (i === 0 && S.sort === 'gesamt' && a.guenstigster ? ' erstes' : '') +
                (a.vertrauen === 'vorsicht' ? ' vorsicht' : ''));
    li.appendChild(el('div', 'pf-rang', String(i + 1)));
    var shop = el('div', 'pf-shop');
    var z1 = el('div', 'pf-shopzeile');
    z1.appendChild(el('span', 'pf-shopname', a.shop));
    if (a.guenstigster) z1.appendChild(el('span', 'pf-badge billig', 'Günstigster'));
    if (a.tipp) {
      var tb = el('span', 'pf-badge tipp', 'Tipp');
      tb.title = 'Günstigstes Angebot ohne Warnsignale';
      z1.appendChild(tb);
    }
    var vt = VERTRAUEN[a.vertrauen] || VERTRAUEN.unklar;
    var vb = el('span', 'pf-badge ' + vt[0], vt[1]);
    vb.title = (a.gruende || []).join('\n') || 'Grobe Einschätzung der Adresse – keine Garantie.';
    z1.appendChild(vb);
    if (a.zustand && a.zustand !== 'unbekannt') z1.appendChild(el('span', 'pf-badge zustand', a.zustand));
    shop.appendChild(z1);
    var z2 = el('div', 'pf-unterzeile');
    if (a.domain) z2.appendChild(el('span', null, a.domain));
    if (a.verfuegbarkeit) z2.appendChild(el('span', a.lieferbar === true ? 'lieferbar' : (a.lieferbar === false ? 'nicht' : ''), a.verfuegbarkeit));
    if (a.lieferzeit_tage != null) z2.appendChild(el('span', null, a.lieferzeit_tage <= 1 ? 'Lieferung ~1 Tag' : 'Lieferung bis ~' + a.lieferzeit_tage + ' Tage'));
    if (a.shop_bewertung != null) z2.appendChild(el('span', null, '★ ' + zahl(a.shop_bewertung)));
    shop.appendChild(z2);
    (a.warnungen || []).forEach(function (w) { shop.appendChild(el('div', 'pf-warnung', '⚠ ' + w)); });
    if ((a.ungeprueft || []).length) shop.appendChild(el('div', 'pf-ungeprueft', 'Nicht geprüft: ' + a.ungeprueft.join(', ')));
    li.appendChild(shop);
    var pr = el('div', 'pf-preis');
    pr.appendChild(el('span', 'pf-gesamt', geld(a.gesamt, a.waehrung)));
    var detail = a.versand === 0 ? 'inkl. kostenlosem Versand'
      : (a.versand == null ? 'zzgl. Versand (unbekannt)' : geld(a.preis, a.waehrung) + ' + ' + geld(a.versand, a.waehrung) + ' Versand');
    pr.appendChild(el('span', 'pf-preisdetail', detail));
    var k = el('button', 'pf-btn klein', 'Zum Shop ↗');
    k.type = 'button';
    if (!a.link) { k.disabled = true; k.title = 'Kein gültiger Link gefunden'; }
    else k.title = a.link;
    k.addEventListener('click', function () { zumShop(a.nr, k); });
    pr.appendChild(k);
    li.appendChild(pr);
    return li;
  }
  function angeboteRendern(s) {
    var box = $('pf-angebote-box'), liste = $('pf-angebote');
    var zeigen = s.anzahl > 0 || (s.status !== 'laeuft' && s.status !== 'fehler' && s.status !== 'abgebrochen');
    box.hidden = !zeigen;
    liste.replaceChildren();
    var info = s.anzahl + (s.anzahl === 1 ? ' Angebot' : ' Angebote');
    if (s.ausgeblendet) info += ' · ' + s.ausgeblendet + ' durch Filter ausgeblendet';
    $('pf-a-info').textContent = info;
    var a = sortiert(s.angebote || []);
    a.forEach(function (x, i) { liste.appendChild(angebotZeile(x, i)); });
    if (!a.length) {
      liste.appendChild(el('li', 'pf-leer-angebote', s.anzahl ? 'Keine Angebote passen zu deinen Filtern.' :
        'Keine Angebote gefunden.'));
    }
    var h = $('pf-hinweise');
    h.replaceChildren();
    (s.hinweise || []).forEach(function (t) { h.appendChild(el('li', null, t)); });
    h.hidden = !(s.hinweise || []).length;
  }
  function nachfrageRendern(s) {
    var box = $('pf-nachfrage');
    var nf = s.nachfrage || [];
    box.hidden = !nf.length || s.status === 'laeuft' || S.laeuft;
    if (box.hidden) return;
    var teile = nf.map(function (n) { return n.titel + ': ' + n.wert; }).join(' · ');
    $('pf-nf-text').textContent = (s.anzahl ? 'Dazu steht an den Angeboten noch nichts Passendes – ' : 'Noch keine Angebote – ') +
      teile + '. Soll Nova gezielt danach suchen?';
  }
  function empfehlungKnopf(s) {   // nur Knopf + Status (ohne die Karte neu zu bauen – Klicks gehen nie verloren)
    var e = s.empfehlung;
    var laeuft = !!(e && e.status === 'laeuft');
    $('pf-empf-los').disabled = laeuft || S.laeuft;
    $('pf-empf-status').textContent = laeuft ? 'Nova wägt für dich ab …' : '';
  }
  function empfehlungRendern(s) {
    var sek = $('pf-empf'), karte = $('pf-empf-ergebnis');
    sek.hidden = !(s.anzahl > 0);
    var e = s.empfehlung;
    empfehlungKnopf(s);
    karte.replaceChildren();
    karte.hidden = !(e && (e.status === 'fertig' || e.status === 'fehler'));
    if (karte.hidden) return;
    if (e.status === 'fehler') {
      karte.appendChild(el('p', null, 'Die Empfehlung ging gerade nicht: ' + (e.begruendung || '')));
      return;
    }
    karte.appendChild(el('h3', null, '⭐ ' + (e.titel || 'Novas Empfehlung')));
    karte.appendChild(el('p', null, e.begruendung || ''));
    if ((e.alternativen || []).length) {
      karte.appendChild(el('div', 'pf-pkat', 'Alternativen'));
      var ul = el('ul');
      e.alternativen.forEach(function (x) { ul.appendChild(el('li', null, x)); });
      karte.appendChild(ul);
    }
    if (e.nr != null) {
      var a = (S.suche.angebote || []).concat([]).find(function (x) { return x.nr === e.nr; });
      var b = el('button', 'pf-btn klein', 'Zum empfohlenen Shop ↗');
      b.type = 'button';
      if (a) b.title = a.shop + ' – ' + geld(a.gesamt, a.waehrung);
      b.addEventListener('click', function () { zumShop(e.nr, b); });
      karte.appendChild(b);
    }
    if (e.wuensche) karte.appendChild(el('div', 'pf-preisdetail', 'Deine Wünsche: ' + e.wuensche));
  }
  function ergebnisRendern() {
    var s = S.suche;
    var hat = !!s;
    $('pf-willkommen').hidden = hat || !S.aktiv;
    $('pf-produkt').hidden = !hat || (s.status !== 'fertig' && !(s.angebote || []).length && s.status !== 'laeuft');
    if (!hat) {
      $('pf-angebote-box').hidden = true; $('pf-nachfrage').hidden = true; $('pf-empf').hidden = true;
      return;
    }
    if (s.status === 'fehler' || s.status === 'abgebrochen') {
      fehler((s.status === 'abgebrochen' ? 'Abgebrochen: ' : 'Die Suche ging nicht: ') + (s.fehler || '') +
             ' – du kannst es einfach nochmal versuchen.');
    } else if (!S.filterOffen) { fehler(''); }
    produktRendern(s);
    angeboteRendern(s);
    nachfrageRendern(s);
    empfehlungRendern(s);
    filterZahl();
  }
  function sucheUebernehmen(s, filterNeu) {
    var neueSuche = !S.suche || S.suche.id !== s.id;
    S.suche = s;
    S.sucheId = s.id;
    if (neueSuche) { S.bildNr = 0; }
    if (neueSuche || filterNeu || !S.filterOffen) S.filterWerte = JSON.parse(JSON.stringify(s.filter_werte || {}));
    if (!s.kategorie_auto && S.kategorien.length) S.kategorieWahl = s.kategorie;
    else if (neueSuche) S.kategorieWahl = 'auto';
    var feld = $('pf-anfrage');
    if (neueSuche && (document.activeElement !== feld || !feld.value)) feld.value = s.anfrage || '';
    katZeigen();
    filterRendern(neueSuche || filterNeu);
    ergebnisRendern();
    verlaufRendern();
  }

  // -- Fortschritt ----------------------------------------------------------------------------------------
  var TITEL = { suche: 'Nova sucht die besten Preise …', nachfrage: 'Nova sucht gezielt nach deinen Filtern …',
                empfehlung: 'Nova wägt für dich ab …' };
  function fortschrittRendern() {
    var box = $('pf-fortschritt');
    box.hidden = !S.laeuft;
    $('pf-los').hidden = S.laeuft;
    $('pf-stopp').hidden = !S.laeuft;
    $('pf-anfrage').disabled = !S.aktiv;
    var st = $('pf-status');
    st.className = 'pf-pille' + (S.laeuft ? ' laeuft' : (S.aktiv ? '' : ' aus'));
    st.textContent = !S.aktiv ? 'ausgeschaltet' : (S.laeuft ? 'sucht …' : 'bereit');
    if (!S.laeuft) { S.schreibt = false; return; }
    var art = (S.auftrag && S.auftrag.art) || 'suche';
    $('pf-ftitel').textContent = S.schreibt && art !== 'empfehlung' ? 'Nova stellt das Ergebnis zusammen …' : TITEL[art];
    var ul = $('pf-schritte');
    var alle = (S.vorschritte || []).concat(S.schritte);
    if (ul.children.length !== alle.length || (alle.length && ul.lastChild &&
        ul.lastChild.textContent !== alle[alle.length - 1])) {
      ul.replaceChildren();
      alle.forEach(function (t) { ul.appendChild(el('li', null, t)); });
      ul.scrollTop = ul.scrollHeight;
    }
  }
  setInterval(function () {
    if (!S.laeuft || !S.auftrag) { $('pf-fzeit').textContent = ''; return; }
    var sek = Math.round((S.auftrag.sekunden || 0) + (Date.now() - S.auftragSeit) / 1000);
    $('pf-fzeit').textContent = sek < 60 ? sek + ' s' : Math.floor(sek / 60) + ' min ' + (sek % 60) + ' s';
  }, 1000);
  function schritt(t) {
    S.schritte.push(t);
    if (S.schritte.length > 30) S.schritte.shift();
    fortschrittRendern();
  }
  function werkzeugText(name, detail) {
    var t = WERKZEUG[name] || ('Werkzeug: ' + name);
    var d = String(detail || '');
    try { if (/^https?:\/\//.test(d)) d = new URL(d).hostname; } catch (e) { /* bleibt */ }
    return t + (d ? ' – ' + d.slice(0, 120) : '');
  }
  function frageKarte(ev) {
    var karte = el('div', 'pf-frage');
    karte.appendChild(el('div', null, 'Nova fragt: ' + (ev.text || '')));
    var kn = el('div', 'knoepfe');
    (ev.options || []).forEach(function (o) {
      var b = el('button', 'pf-btn sek klein', o.label || o.value);
      b.type = 'button';
      b.addEventListener('click', async function () {
        kn.querySelectorAll('button').forEach(function (x) { x.disabled = true; });
        try {
          await fetch('/api/answer', { method: 'POST', headers: headers({ 'Content-Type': 'application/json' }),
                                       body: JSON.stringify({ id: ev.id, value: o.value, spur: SPUR }) });
        } catch (e) { /* die Karte verschwindet mit ask_done */ }
      });
      kn.appendChild(b);
    });
    karte.appendChild(kn);
    S.fragen[ev.id] = karte;
    $('pf-fragen').appendChild(karte);
  }

  // -- Verlauf --------------------------------------------------------------------------------------------
  function verlaufRendern() {
    var ul = $('pf-vliste');
    ul.replaceChildren();
    if (!S.verlauf.length) { ul.appendChild(el('li', 'pf-vleer', 'Noch keine Suchen. Deine letzten Suchen erscheinen hier.')); return; }
    S.verlauf.forEach(function (v) {
      var li = el('li', 'pf-ventry' + (S.suche && S.suche.id === v.id ? ' an' : ''));
      li.tabIndex = 0;
      li.appendChild(el('div', 'a', v.anfrage));
      var b = el('div', 'b');
      if (v.status === 'laeuft') b.appendChild(el('span', null, 'läuft … · '));
      else if (v.status === 'fehler') b.appendChild(el('span', null, 'nicht geklappt · '));
      else if (v.status === 'abgebrochen') b.appendChild(el('span', null, 'abgebrochen · '));
      else if (v.ab != null) { b.appendChild(el('span', 'ab', 'ab ' + geld(v.ab, v.waehrung))); b.appendChild(el('span', null, ' · ')); }
      b.appendChild(el('span', null, wann(v.zeit)));
      li.appendChild(b);
      var x = el('button', 'x', '×');
      x.type = 'button'; x.title = 'Aus dem Verlauf entfernen'; x.setAttribute('aria-label', 'Suche entfernen');
      x.addEventListener('click', async function (e) {
        e.stopPropagation();
        var r = await post({ aktion: 'loeschen', id: v.id });
        if (r && r.ok === false) { fehler(r.error); return; }
        if (S.suche && S.suche.id === v.id) { S.suche = null; S.sucheId = ''; }
        laden(S.sucheId);
      });
      li.appendChild(x);
      var oeffnen = function () {
        S.sucheId = v.id;
        $('pf-verlauf').classList.remove('offen');
        laden(v.id);
      };
      li.addEventListener('click', oeffnen);
      li.addEventListener('keydown', function (e) { if (e.key === 'Enter') oeffnen(); });
      ul.appendChild(li);
    });
  }

  // -- Zustand laden --------------------------------------------------------------------------------------
  function uebernehmen(z) {
    if (!z || z.ok === false) { if (z && z.error) fehler(z.error); return; }
    var warLaeuft = S.laeuft;
    S.aktiv = z.aktiv !== false;
    S.laeuft = !!z.laeuft;
    if (z.auftrag) {
      if (!S.auftrag || S.auftrag.suche_id !== z.auftrag.suche_id || S.auftrag.art !== z.auftrag.art) {
        S.schritte = []; S.vorschritte = []; S.schreibt = false; S.zSchreibt = false;
      }
      S.auftrag = z.auftrag; S.auftragSeit = Date.now();
      // Schnellweg: seine Schritte kommen mit dem Zustand (er hat keine Werkzeug-Ereignisse)
      if (Array.isArray(z.auftrag.schritte)) S.vorschritte = z.auftrag.schritte.slice(-20);
      if (z.auftrag.schreibt) S.schreibt = true;
      else if (S.zSchreibt) S.schreibt = false;   // Schnellweg fertig geschrieben, danach sucht die Spur gründlich
      S.zSchreibt = !!z.auftrag.schreibt;
    } else { S.auftrag = null; S.vorschritte = []; }
    if (S.laeuft && !warLaeuft) { $('pf-schritte').replaceChildren(); }
    if (!S.laeuft) { $('pf-fragen').replaceChildren(); S.fragen = {}; }
    $('pf-aus').hidden = S.aktiv;
    document.body.classList.toggle('pf-ist-aus', !S.aktiv);   // aus: nur die freundliche Karte zeigen
    $('pf-los').disabled = !S.aktiv;
    if (z.unveraendert) { fortschrittRendern(); if (S.suche) { nachfrageRendern(S.suche); empfehlungKnopf(S.suche); } return; }
    S.stand = z.stand || S.stand;
    if (Array.isArray(z.kategorien) && !S.katGebaut) {
      S.kategorien = z.kategorien;
      S.katById = {};
      z.kategorien.forEach(function (k) { S.katById[k.id] = k; });
      katBauen();
    }
    if (Array.isArray(z.verlauf)) S.verlauf = z.verlauf;
    if (typeof z.wuensche === 'string' && !S.wuenscheBeruehrt) $('pf-wuensche').value = z.wuensche;
    if (z.suche) sucheUebernehmen(z.suche, false);
    else { S.suche = null; S.sucheId = ''; filterRendern(false); ergebnisRendern(); verlaufRendern(); }
    fortschrittRendern();
  }
  async function laden(id) {
    var z = await getJson('/api/preisfinder' + (id ? '?id=' + encodeURIComponent(id) : ''));
    uebernehmen(z);
  }
  var pollLaeuft = false;
  async function pollen() {
    if (pollLaeuft) return;
    pollLaeuft = true;
    try {
      var z = await getJson('/api/preisfinder?seit=' + S.stand + (S.sucheId ? '&id=' + encodeURIComponent(S.sucheId) : ''));
      uebernehmen(z);
    } finally { pollLaeuft = false; }
  }

  // -- Bedienung ------------------------------------------------------------------------------------------
  $('pf-form').addEventListener('submit', async function (e) {
    e.preventDefault();
    var anfrage = $('pf-anfrage').value.trim();
    if (!anfrage) { $('pf-anfrage').focus(); return; }
    fehler('');
    $('pf-los').disabled = true;
    var wahl = S.kategorieWahl === 'auto' ? '' : S.kategorieWahl;
    var r = await post({ aktion: 'suchen', anfrage: anfrage, kategorie: wahl, filter: S.filterWerte });
    $('pf-los').disabled = false;
    if (!r || !r.ok) { fehler((r && r.error) || 'Die Suche ließ sich nicht starten.'); return; }
    S.schritte = []; S.vorschritte = []; S.schreibt = false; S.sucheId = r.id; S.bildNr = 0;
    await laden(r.id);
  });
  $('pf-stopp').addEventListener('click', async function () {
    $('pf-stopp').disabled = true;
    await post({ aktion: 'stopp' });
    $('pf-stopp').disabled = false;
    setTimeout(pollen, 400);
  });
  $('pf-freset').addEventListener('click', function () {
    S.filterWerte = {};
    filterRendern(true);
    geaendert();
  });
  $('pf-ftoggle').addEventListener('click', function () {
    var f = $('pf-filter');
    f.classList.toggle('offen');
    $('pf-ftoggle').textContent = f.classList.contains('offen') ? 'ausblenden' : 'anzeigen';
  });
  $('pf-verlauf-knopf').addEventListener('click', function () {
    var v = $('pf-verlauf');
    v.classList.toggle('offen');
    $('pf-verlauf-knopf').setAttribute('aria-expanded', v.classList.contains('offen') ? 'true' : 'false');
  });
  $('pf-vleeren').addEventListener('click', async function () {
    if (!S.verlauf.length || !confirm('Alle gespeicherten Suchen aus dem Verlauf löschen?')) return;
    await post({ aktion: 'verlauf_leeren' });
    S.suche = null; S.sucheId = '';
    laden('');
  });
  $('pf-sort').addEventListener('change', function () {
    S.sort = $('pf-sort').value;
    if (S.suche) angeboteRendern(S.suche);
  });
  $('pf-nf-los').addEventListener('click', async function () {
    if (!S.suche) return;
    var r = await post({ aktion: 'nachfragen', id: S.suche.id, filter: S.filterWerte });
    if (!r || !r.ok) { fehler((r && r.error) || 'Ging gerade nicht.'); return; }
    S.schritte = []; S.vorschritte = [];
    pollen();
  });
  $('pf-wuensche').addEventListener('input', function () { S.wuenscheBeruehrt = true; });
  $('pf-empf-los').addEventListener('click', async function () {
    if (!S.suche) return;
    var r = await post({ aktion: 'empfehlung', id: S.suche.id, wuensche: $('pf-wuensche').value.trim() });
    if (!r || !r.ok) { fehler((r && r.error) || 'Ging gerade nicht.'); return; }
    S.schritte = []; S.vorschritte = [];
    pollen();
  });
  BEISPIELE.forEach(function (b) {
    var k = el('button', 'pf-btn sek klein', b);
    k.type = 'button';
    k.addEventListener('click', function () { $('pf-anfrage').value = b; $('pf-anfrage').focus(); });
    $('pf-beispiele').appendChild(k);
  });

  // -- Live ------------------------------------------------------------------------------------------------
  try {
    var es = new EventSource('/api/events?t=' + encodeURIComponent(TOKEN));
    es.onmessage = function (m) {
      var ev; try { ev = JSON.parse(m.data); } catch (e) { return; }
      if (ev.type === 'preisfinder') { if (ev.stand !== S.stand) pollen(); return; }
      if (String(ev.spur || '') !== SPUR) return;
      switch (ev.type) {
        case 'tool': schritt(werkzeugText(ev.name, ev.detail)); break;
        case 'chunk': if (!S.schreibt) { S.schreibt = true; fortschrittRendern(); } break;
        case 'ask': frageKarte(ev); break;
        case 'ask_done':
          if (S.fragen[ev.id]) { S.fragen[ev.id].remove(); delete S.fragen[ev.id]; }
          break;
        case 'done': case 'stopped': case 'error': setTimeout(pollen, 250); break;
        default: break;
      }
    };
  } catch (e) { /* ohne Live-Strom hält das Abfragen unten alles aktuell */ }
  var takt = 0;   // laufende Suche: alle 1,5 s abgleichen, sonst gemütlich (alle 6 s, nur sichtbar)
  setInterval(function () {
    takt++;
    if (S.laeuft || (document.visibilityState === 'visible' && takt % 4 === 0)) pollen();
  }, 1500);
  laden('');
  $('pf-anfrage').focus();
})();
