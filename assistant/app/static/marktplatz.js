/* Marktplatz (Wunschliste 20): Skills und Abläufe anderer Nova-Nutzer entdecken, installieren, eigene einreichen.
 * Redet mit /api/marktplatz (GET = Zustand, POST = auffrischen | installieren | entfernen | pruefen | einreichen |
 * einreichung_vergessen).
 *
 * Sicherheit in der Oberfläche:
 *  - Paket-Texte stammen von anderen Menschen: alles wird nur per textContent angezeigt (nie innerHTML).
 *  - Abläufe und Pakete mit „braucht Prüfung“ installiert der Server erst mit ja=true – die Rückfrage-Texte kommen vom
 *    Server (marktplatz.py) und werden hier nur gezeigt. Einreichen genauso. */
(function () {
  'use strict';
  var TOKEN = new URLSearchParams(location.search).get('t') || '';
  var $ = function (id) { return document.getElementById(id); };

  function headers(extra) {
    var h = { 'X-KI-Token': TOKEN };
    if (extra) { for (var k in extra) h[k] = extra[k]; }
    return h;
  }
  async function getJson(path) {
    try { var r = await fetch(path, { headers: headers() }); return await r.json(); }
    catch (e) { return { ok: false, fehler: 'Keine Verbindung zu Nova.' }; }
  }
  async function post(body) {
    try {
      var r = await fetch('/api/marktplatz', { method: 'POST', headers: headers({ 'Content-Type': 'application/json' }),
                                               body: JSON.stringify(body || {}) });
      return await r.json();
    } catch (e) { return { ok: false, fehler: 'Keine Verbindung zu Nova.' }; }
  }
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = String(text);
    return e;
  }
  function leeren(knoten) { while (knoten.firstChild) knoten.removeChild(knoten.firstChild); }
  function datum(iso) {
    if (!iso) return '';
    var m = String(iso).match(/^(\d{4})-(\d{2})-(\d{2})(?:T(\d{2}):(\d{2}))?/);
    if (!m) return String(iso);
    return m[3] + '.' + m[2] + '.' + m[1] + (m[4] ? ' ' + m[4] + ':' + m[5] : '');
  }
  function sterne(w) {
    var v = Math.max(0, Math.min(5, Number(w) || 0));
    var voll = Math.round(v);
    return '★★★★★'.slice(0, voll) + '☆☆☆☆☆'.slice(0, 5 - voll) + ' ' + v.toFixed(1);
  }

  // -- Zustand -----------------------------------------------------------------------------------
  var Z = { pakete: [], installiert: [], einreichungen: [], eigene: { skills: [], ablaeufe: [] }, katalog: {} };
  var reiter = 'entdecken';
  var offen = null;          // Paket im Detail-Dialog
  var eingereichtGeprueft = null;   // {art,name,autor,version,beschreibung} der letzten erfolgreichen Prüfung

  async function laden(body) {
    var z = body ? await post(body) : await getJson('/api/marktplatz');
    if (!z || z.ok === false && !z.katalog) {
      zeigeKatalogFehler((z && (z.fehler || z.error)) || 'Nova antwortet nicht.');
      return;
    }
    Z.pakete = z.pakete || [];
    Z.installiert = z.installiert || [];
    Z.einreichungen = z.einreichungen || [];
    Z.eigene = z.eigene || { skills: [], ablaeufe: [] };
    Z.katalog = z.katalog || {};
    alles();
  }

  function zeigeKatalogFehler(text) {
    $('katalog-hinweis').hidden = false;
    $('katalog-hinweis-text').textContent = text;
    $('katalog-pille').textContent = 'kein gültiger Katalog';
    $('katalog-pille').className = 'pille schlecht';
  }

  function alles() {
    var k = Z.katalog;
    var pille = $('katalog-pille');
    if (k.gueltig) {
      pille.textContent = '✓ geprüft & unterschrieben' + (k.erstellt ? ' · Stand ' + datum(k.erstellt) : '');
      pille.className = 'pille gut';
      $('katalog-hinweis').hidden = true;
    } else {
      zeigeKatalogFehler(k.fehler || 'Der Katalog konnte noch nicht geladen werden.');
    }
    var warnung = k.gueltig && k.fehler ? k.fehler : '';
    if (k.gueltig && k.verworfen) {
      warnung = (warnung ? warnung + ' ' : '') + k.verworfen + ' Paket(e) im Katalog hat Nova selbst aussortiert (Prüfung nicht bestanden).';
    }
    $('katalog-warnung').hidden = !warnung;
    $('katalog-warnung-text').textContent = warnung;
    $('n-entdecken').textContent = String(Z.pakete.length);
    $('n-installiert').textContent = String(Z.installiert.length);
    $('n-einreichungen').textContent = String(Z.einreichungen.length);
    zeigeEntdecken();
    zeigeInstalliert();
    zeigeEinreichungen();
    eigeneAuswahl();
  }

  // -- Entdecken ---------------------------------------------------------------------------------
  function normal(t) {
    return String(t || '').toLowerCase().replace(/ä/g, 'ae').replace(/ö/g, 'oe').replace(/ü/g, 'ue').replace(/ß/g, 'ss');
  }
  function zeigeEntdecken() {
    var gitter = $('gitter');
    leeren(gitter);
    var woerter = normal($('suche').value).split(/\s+/).filter(Boolean);
    var art = $('art').value;
    var treffer = Z.pakete.filter(function (p) {
      if (art && p.art !== art) return false;
      var heu = normal([p.name, p.beschreibung, p.autor].join(' '));
      return woerter.every(function (w) { return heu.indexOf(w) >= 0; });
    });
    treffer.forEach(function (p) { gitter.appendChild(karte(p)); });
    var leer = $('leer-entdecken');
    leer.hidden = treffer.length > 0;
    if (!Z.katalog.gueltig) leer.textContent = 'Ohne gültigen Katalog zeigt Nova hier nichts an.';
    else if (!Z.pakete.length) leer.textContent = 'Im Marktplatz gibt es noch keine Pakete. Sei die oder der Erste – unter „Einreichen“.';
    else leer.textContent = 'Nichts gefunden. Andere Suchwörter probieren?';
  }

  function marken(p, wohin) {
    wohin.appendChild(el('span', 'marke ' + p.art, p.art === 'skill' ? 'Skill' : 'Ablauf'));
    var erg = (p.pruefung || {}).ergebnis;
    wohin.appendChild(el('span', 'marke ' + (erg === 'ok' ? 'ok' : 'pruefen'), erg === 'ok' ? '✓ geprüft' : '⚠ braucht Prüfung'));
    if (p.installiert) wohin.appendChild(el('span', 'marke ' + (p.update ? 'update' : 'drin'), p.update ? 'Update da' : 'installiert'));
  }

  function karte(p) {
    var k = el('div', 'karte');
    k.tabIndex = 0;
    k.setAttribute('role', 'button');
    var m = el('div', 'marken');
    marken(p, m);
    k.appendChild(m);
    k.appendChild(el('div', 'name', p.name));
    k.appendChild(el('div', 'wer', 'von ' + p.autor + ' · Version ' + p.version + (p.art === 'ablauf' ? ' · ' + (p.schritte || 0) + ' Schritte' : '')));
    k.appendChild(el('div', 'text', p.beschreibung || (p.art === 'skill' ? (p.inhalt || {}).anweisung : '') || ''));
    var unten = el('div', 'marken');
    if (p.bewertung != null) unten.appendChild(el('span', 'sterne', sterne(p.bewertung) + (p.bewertungen ? ' (' + p.bewertungen + ')' : '')));
    if (p.downloads != null) unten.appendChild(el('span', 'zahl', p.downloads + ' Downloads'));
    if (unten.childNodes.length) k.appendChild(unten);
    k.addEventListener('click', function () { details(p); });
    k.addEventListener('keydown', function (ev) { if (ev.key === 'Enter' || ev.key === ' ') { ev.preventDefault(); details(p); } });
    return k;
  }

  function schrittText(s) {
    if (!s || typeof s !== 'object') return '?';
    var tun = String(s.tun || s.aktion || '?');
    var teile = [];
    Object.keys(s).forEach(function (key) {
      if (key === 'tun' || key === 'aktion') return;
      var v = s[key];
      if (v == null || v === '' || v === false) return;
      teile.push(key + ': ' + (typeof v === 'object' ? JSON.stringify(v) : String(v)));
    });
    return tun + (teile.length ? ' – ' + teile.join(', ') : '');
  }

  function bericht(pruefung, wohin) {
    leeren(wohin);
    var erg = (pruefung || {}).ergebnis || 'ok';
    var box = el('div', 'bericht ' + erg);
    box.appendChild(el('div', 'kopf2', erg === 'ok' ? '✓ Keine Auffälligkeiten' : erg === 'abgelehnt' ? '✕ Abgelehnt' : '⚠ Braucht Prüfung'));
    var funde = (pruefung || {}).funde || [];
    if (!funde.length) {
      box.appendChild(el('div', 'hinweis', 'Geprüft wurden: versteckte Anweisungen, unsichtbare Zeichen, Kodierungen, Links, Geheimnisse und gefährliche Schritte.'));
    } else {
      var ul = el('ul');
      funde.forEach(function (f) {
        var li = el('li', f.stufe);
        if (f.stelle) li.appendChild(el('span', 'stelle', f.stelle + ': '));
        li.appendChild(document.createTextNode(f.grund || ''));
        if (f.auszug) li.appendChild(el('span', 'auszug', '„' + f.auszug + '“'));
        ul.appendChild(li);
      });
      box.appendChild(ul);
    }
    wohin.appendChild(box);
  }

  function details(p) {
    offen = p;
    var m = $('d-marken');
    leeren(m);
    marken(p, m);
    $('d-name').textContent = p.name;
    $('d-wer').textContent = 'von ' + p.autor + ' · Version ' + p.version + (p.veroeffentlicht ? ' · veröffentlicht ' + datum(p.veroeffentlicht) : '')
      + (p.bewertung != null ? ' · ' + sterne(p.bewertung) : '') + (p.downloads != null ? ' · ' + p.downloads + ' Downloads' : '');
    $('d-beschreibung').textContent = p.beschreibung || '';
    var inhalt = $('d-inhalt');
    leeren(inhalt);
    if (p.art === 'skill') {
      $('d-inhalt-titel').textContent = 'Anweisung (gilt dann für alle Gehirne)';
      inhalt.appendChild(el('div', 'vorschau', (p.inhalt || {}).anweisung || ''));
    } else {
      var schritte = (p.inhalt || {}).schritte || [];
      $('d-inhalt-titel').textContent = schritte.length + ' Schritte (jeder mit den normalen Rückfragen)';
      var ol = el('ol', 'schritte');
      schritte.forEach(function (s) { ol.appendChild(el('li', '', schrittText(s))); });
      inhalt.appendChild(ol);
    }
    bericht(p.pruefung, $('d-bericht'));
    $('d-installieren').textContent = p.installiert ? (p.update ? 'Aktualisieren' : 'Neu installieren') : 'Installieren';
    $('d-installieren').hidden = p.installiert && !p.update;
    $('d-entfernen').hidden = !p.installiert;
    $('d-meldung').textContent = '';
    $('d-meldung').className = 'meldung';
    $('details').hidden = false;
    $('d-installieren').focus();
  }

  function schliessen() { $('details').hidden = true; offen = null; }

  // Rückfrage (Text vom Server) -> Promise<bool>
  function fragen(text, jaText) {
    return new Promise(function (fertig) {
      $('f-text').textContent = text;
      $('f-ja').textContent = jaText || 'Ja';
      $('frage').hidden = false;
      $('f-nein').focus();
      function ende(antwort) {
        $('frage').hidden = true;
        $('f-ja').removeEventListener('click', ja);
        $('f-nein').removeEventListener('click', nein);
        fertig(antwort);
      }
      function ja() { ende(true); }
      function nein() { ende(false); }
      $('f-ja').addEventListener('click', ja);
      $('f-nein').addEventListener('click', nein);
    });
  }

  async function installieren() {
    if (!offen) return;
    var p = offen;
    var knopf = $('d-installieren');
    knopf.disabled = true;
    var r = await post({ aktion: 'installieren', id: p.id });
    if (r && r.braucht_ja) {
      var ok = await fragen(r.frage, 'Ja, installieren');
      r = ok ? await post({ aktion: 'installieren', id: p.id, ja: true }) : { ok: false, fehler: 'Nicht installiert.' };
    }
    knopf.disabled = false;
    melden($('d-meldung'), r);
    if (r && r.ok) { await laden(); var neu = Z.pakete.find(function (x) { return x.id === p.id; }); if (neu) { details(neu); melden($('d-meldung'), r); } }
  }

  async function entfernen(id, wohin) {
    var ok = await fragen('Dieses Marktplatz-Paket entfernen? Ein Skill gilt dann ab dem nächsten Gespräch nicht mehr, ein Ablauf ist weg.', 'Entfernen');
    if (!ok) return;
    var r = await post({ aktion: 'entfernen', id: id });
    if (wohin) melden(wohin, r);
    await laden();
    if (offen && offen.id === id) schliessen();
  }

  function melden(wohin, r) {
    wohin.textContent = (r && (r.meldung || r.fehler || r.error)) || (r && r.ok ? 'Erledigt.' : 'Ging nicht.');
    wohin.className = 'meldung ' + (r && r.ok ? 'gut' : 'schlecht');
  }

  // -- Installiert / Einreichungen ----------------------------------------------------------------
  function zeigeInstalliert() {
    var liste = $('liste-installiert');
    leeren(liste);
    Z.installiert.forEach(function (e) {
      var z = el('div', 'zeile');
      var was = el('div', 'was');
      was.appendChild(el('b', '', e.lokaler_name));
      was.appendChild(el('div', 'klein', (e.art_name || e.art) + ' · Version ' + e.version + ' · von ' + e.autor + ' · installiert ' + datum(e.installiert)));
      if (e.zurueckgezogen) was.appendChild(el('div', 'status-zeile warte', '⚠ Vom Herausgeber zurückgezogen' + (e.art === 'skill' ? ' – automatisch ausgeschaltet.' : ' – besser entfernen.')));
      if (!e.noch_da) was.appendChild(el('div', 'klein', '(lokal schon gelöscht)'));
      z.appendChild(was);
      var b = el('button', 'btn sek klein', 'Entfernen');
      b.type = 'button';
      b.addEventListener('click', function () { entfernen(e.id); });
      z.appendChild(b);
      liste.appendChild(z);
    });
    $('leer-installiert').hidden = Z.installiert.length > 0;
  }

  function zeigeEinreichungen() {
    var liste = $('liste-einreichungen');
    leeren(liste);
    Z.einreichungen.forEach(function (e) {
      var z = el('div', 'zeile');
      var was = el('div', 'was');
      was.appendChild(el('b', '', e.name));
      was.appendChild(el('div', 'klein', (e.art === 'skill' ? 'Skill' : 'Ablauf') + ' · Version ' + e.version + ' · als „' + e.autor + '“ · ' + datum(e.zeit)));
      var veroeff = String(e.status || '').indexOf('veröffentlicht') === 0;
      was.appendChild(el('div', 'status-zeile ' + (veroeff ? 'gut' : 'warte'), (veroeff ? '✓ ' : '⏳ ') + e.status));
      z.appendChild(was);
      var b = el('button', 'btn sek klein', 'Aus der Liste nehmen');
      b.type = 'button';
      b.title = 'Nur aus dieser Liste – eine schon gesendete Einreichung bleibt beim Herausgeber.';
      b.addEventListener('click', async function () { await post({ aktion: 'einreichung_vergessen', hash: e.hash }); laden(); });
      z.appendChild(b);
      liste.appendChild(z);
    });
    $('leer-einreichungen').hidden = Z.einreichungen.length > 0;
  }

  // -- Einreichen --------------------------------------------------------------------------------
  function eigeneAuswahl() {
    var art = $('e-art').value;
    var sel = $('e-name');
    var vorher = sel.value;
    leeren(sel);
    var liste = art === 'skill' ? Z.eigene.skills : Z.eigene.ablaeufe;
    if (!liste.length) {
      var o = el('option', '', art === 'skill' ? '(keine eigenen Skills)' : '(keine gemerkten Abläufe)');
      o.value = '';
      sel.appendChild(o);
    }
    liste.forEach(function (x) {
      var o = el('option', '', x.name + (art === 'ablauf' ? ' (' + x.schritte + ' Schritte)' : ''));
      o.value = x.name;
      sel.appendChild(o);
    });
    if (vorher && liste.some(function (x) { return x.name === vorher; })) sel.value = vorher;
    vorschau();
  }

  function vorschau() {
    var art = $('e-art').value, name = $('e-name').value;
    var box = $('e-vorschau');
    var x = (art === 'skill' ? Z.eigene.skills : Z.eigene.ablaeufe).find(function (y) { return y.name === name; });
    box.hidden = !x;
    box.textContent = !x ? '' : art === 'skill' ? x.anweisung : (x.beschreibung || 'Gemerkter PC-Ablauf') + ' – ' + x.schritte + ' Schritte (Auslöser-Sätze werden nicht geteilt).';
    eingereichtGeprueft = null;
    $('e-senden').disabled = true;
    leeren($('e-bericht'));
    $('e-meldung').textContent = '';
  }

  function formular() {
    return { art: $('e-art').value, name: $('e-name').value, autor: $('e-autor').value.trim(),
             version: $('e-version').value.trim() || '1.0', beschreibung: $('e-beschreibung').value.trim() };
  }

  async function pruefen() {
    var f = formular();
    if (!f.name) { melden($('e-meldung'), { ok: false, fehler: 'Bitte erst etwas auswählen.' }); return; }
    if (!f.autor) { melden($('e-meldung'), { ok: false, fehler: 'Bitte ein Pseudonym eingeben (kein echter Name nötig).' }); return; }
    var r = await post(Object.assign({ aktion: 'pruefen' }, f));
    if (!r || r.ok === false) { melden($('e-meldung'), r); return; }
    bericht(r.pruefung, $('e-bericht'));
    eingereichtGeprueft = r.einreichbar ? JSON.stringify(f) : null;
    $('e-senden').disabled = !r.einreichbar;
    melden($('e-meldung'), { ok: r.einreichbar, meldung: r.einreichbar ? 'Kann eingereicht werden.' : 'So nicht einreichbar – siehe Prüfbericht.' });
  }

  async function einreichen() {
    var f = formular();
    if (eingereichtGeprueft !== JSON.stringify(f)) { await pruefen(); if ($('e-senden').disabled) return; }
    $('e-senden').disabled = true;
    var r = await post(Object.assign({ aktion: 'einreichen' }, f));
    if (r && r.braucht_ja) {
      var ok = await fragen(r.frage, 'Ja, einreichen');
      r = ok ? await post(Object.assign({ aktion: 'einreichen', ja: true }, f)) : { ok: false, fehler: 'Nicht eingereicht.' };
    }
    if (r && r.pruefung) bericht(r.pruefung, $('e-bericht'));
    melden($('e-meldung'), r);
    $('e-senden').disabled = !(r && !r.ok && eingereichtGeprueft);
    if (r && r.ok) await laden();
  }

  // -- Verdrahten --------------------------------------------------------------------------------
  function reiterWechseln(name) {
    reiter = name;
    document.querySelectorAll('.reiter button').forEach(function (b) {
      var an = b.getAttribute('data-reiter') === name;
      b.classList.toggle('an', an);
      b.setAttribute('aria-selected', an ? 'true' : 'false');
    });
    ['entdecken', 'installiert', 'einreichungen', 'einreichen'].forEach(function (n) { $('s-' + n).hidden = n !== name; });
  }

  document.querySelectorAll('.reiter button').forEach(function (b) {
    b.addEventListener('click', function () { reiterWechseln(b.getAttribute('data-reiter')); });
  });
  $('suche').addEventListener('input', zeigeEntdecken);
  $('art').addEventListener('change', zeigeEntdecken);
  $('auffrischen').addEventListener('click', async function () {
    var b = $('auffrischen');
    b.disabled = true;
    b.textContent = '↻ lädt …';
    await laden({ aktion: 'auffrischen' });
    b.disabled = false;
    b.textContent = '↻ Neu laden';
  });
  $('d-zu').addEventListener('click', schliessen);
  $('details').addEventListener('click', function (ev) { if (ev.target === $('details')) schliessen(); });
  $('d-installieren').addEventListener('click', installieren);
  $('d-entfernen').addEventListener('click', function () { if (offen) entfernen(offen.id, $('d-meldung')); });
  $('e-art').addEventListener('change', eigeneAuswahl);
  $('e-name').addEventListener('change', vorschau);
  ['e-autor', 'e-version', 'e-beschreibung'].forEach(function (id) {
    $(id).addEventListener('input', function () { $('e-senden').disabled = true; eingereichtGeprueft = null; });
  });
  $('e-pruefen').addEventListener('click', pruefen);
  $('e-senden').addEventListener('click', einreichen);
  document.addEventListener('keydown', function (ev) {
    if (ev.key !== 'Escape') return;
    if (!$('frage').hidden) $('f-nein').click();
    else if (!$('details').hidden) schliessen();
  });

  laden();
})();
