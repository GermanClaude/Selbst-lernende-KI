/* Familie & Freunde (Familien-Verbindung) – redet nur mit /api/familie. Alles per textContent: Namen und Texte
   anderer Menschen können nie Code ausführen. */
(function () {
  'use strict';
  var TOKEN = new URLSearchParams(location.search).get('t') || '';
  var $ = function (id) { return document.getElementById(id); };
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function kopf(x) { var h = { 'X-KI-Token': TOKEN }; if (x) for (var k in x) h[k] = x[k]; return h; }
  async function hole() { return (await fetch('/api/familie', { headers: kopf() })).json(); }
  async function tu(body) {
    var r;
    try { r = await (await fetch('/api/familie', { method: 'POST', headers: kopf({ 'Content-Type': 'application/json' }), body: JSON.stringify(body) })).json(); }
    catch (e) { r = { ok: false, error: String(e) }; }
    meldung(r.ok ? (r.hinweis || '') : (r.error || 'Das ging nicht.'), r.ok);
    if (r.zustand) zeigen(r.zustand); else laden();
    return r;
  }
  function meldung(t, gut) { var m = $('f-meldung'); m.textContent = t || ''; m.className = 'meldung' + (gut ? ' gut' : ''); }

  var entwurf = {};          // Getipptes überlebt das Neuzeichnen
  var artWahl = {};          // je Kontakt: nachricht | erinnerung | auftrag
  function feld(schluessel, platzhalter, cls) {
    var i = el('input', cls || ''); i.type = 'text'; i.placeholder = platzhalter; i.dataset.k = schluessel;
    i.value = entwurf[schluessel] || '';
    i.addEventListener('input', function () { entwurf[schluessel] = i.value; });
    return i;
  }
  function uhr(t) {
    var d = new Date(t * 1000);
    return d.toLocaleDateString('de-DE', { day: '2-digit', month: '2-digit' }) + ' ' + d.toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' });
  }
  function vorWann(t) {
    if (!t) return 'noch nie';
    var s = Math.max(0, Date.now() / 1000 - t);
    if (s < 90) return 'gerade eben';
    if (s < 3600) return 'vor ' + Math.round(s / 60) + ' Min.';
    if (s < 86400) return 'vor ' + Math.round(s / 3600) + ' Std.';
    return 'am ' + uhr(t);
  }
  var STUFE = { erlaubt: 'erlaubt', nachfragen: 'erst fragen', aus: 'nicht erlaubt' };
  var STATUS = { unterwegs: ['unterwegs', 'aus'], zugestellt: ['angekommen', 'gut'], erledigt: ['erledigt', 'gut'],
    wartet: ['wartet auf Freigabe', 'warn'], abgelehnt: ['abgelehnt', 'warn'], fehler: ['ging nicht', 'warn'],
    unbekannt: ['kennt das noch nicht', 'warn'], 'nicht zugestellt': ['nicht angekommen', 'warn'],
    erlaubt: ['', ''], nachfragen: ['du solltest entscheiden', 'warn'], aus: ['abgelehnt', 'warn'] };
  var ART = { nachricht: '💬', erinnerung: '⏰', auftrag: '🛠️', antwort: '↩️' };

  function rechtWahl(k, art, text) {
    var l = el('label', 'dezent'); l.append(document.createTextNode(text));
    var s = el('select');
    ['erlaubt', 'nachfragen', 'aus'].forEach(function (w) { var o = el('option', null, STUFE[w]); o.value = w; s.append(o); });
    s.value = (k.rechte || {})[art] || 'nachfragen';
    s.addEventListener('change', function () { tu({ aktion: 'rechte', id: k.id, art: art, stufe: s.value }); });
    l.append(s);
    return l;
  }

  function kontaktKarte(k, verlauf) {
    var box = el('div', 'kontakt');
    var kopfZ = el('div', 'kopf');
    kopfZ.append(el('span', 'symbol', '👤'));
    var n = el('div');
    var name = el('span', 'name', k.name);
    n.append(name);
    if (k.ihr_name && k.ihr_name !== k.name) n.append(el('span', 'dezent', ' (nennt sich „' + k.ihr_name + '“)'));
    n.append(el('span', 'chip', 'Nova ' + (k.version || '?')));
    if (k.unterwegs) n.append(el('span', 'chip warn', k.unterwegs + ' unterwegs'));
    n.append(el('div', 'dezent', 'zuletzt gehört: ' + vorWann(k.zuletzt) + ' · verbunden seit ' + uhr(k.seit)));
    var knoepfe = el('div', 'zeile'); knoepfe.style.marginLeft = 'auto';
    var pr = el('button', null, 'Verbindung prüfen');
    pr.addEventListener('click', function () { tu({ aktion: 'pruefen', id: k.id }); });
    var um = el('button', null, 'Umbenennen');
    um.addEventListener('click', function () {
      var neu = prompt('Wie heißt diese Person für dich?', k.name);
      if (neu != null) tu({ aktion: 'umbenennen', id: k.id, name: neu });
    });
    var weg = el('button', null, 'Trennen');
    weg.addEventListener('click', function () {
      if (confirm('Verbindung mit „' + k.name + '“ beenden? Die andere Nova bekommt Bescheid. Neu verbinden geht nur mit einem neuen Code.')) tu({ aktion: 'trennen', id: k.id });
    });
    knoepfe.append(pr, um, weg);
    kopfZ.append(n, knoepfe);
    box.append(kopfZ);

    var r = el('div', 'rechte');
    r.append(el('span', 'dezent', 'Bei mir darf ' + k.name + ':'),
      rechtWahl(k, 'erinnerung', 'Erinnerungen & Termine eintragen'),
      rechtWahl(k, 'auftrag', 'meiner Nova Aufträge geben (z. B. Einstellungen am PC)'));
    box.append(r);

    var art = artWahl[k.id] || 'nachricht';
    var sch = el('div', 'schreiben');
    var wahl = el('select');
    [['nachricht', '💬 Nachricht'], ['erinnerung', '⏰ Erinnerung / Termin'], ['auftrag', '🛠️ Auftrag an die Nova']].forEach(function (x) {
      var o = el('option', null, x[1]); o.value = x[0]; wahl.append(o);
    });
    wahl.value = art;
    wahl.addEventListener('change', function () { artWahl[k.id] = wahl.value; laden(); });
    var platz = { nachricht: 'Nachricht an ' + k.name + ' …', erinnerung: 'Woran erinnern? (z. B. Zahnarzt)', auftrag: 'Was soll die Nova von ' + k.name + ' tun? (z. B. Ton auf 40 %)' }[art];
    var text = feld(k.id + ':text:' + art, platz, 'text');
    sch.append(wahl, text);
    var wann = null, wdh = null;
    if (art === 'erinnerung') {
      wann = feld(k.id + ':wann', 'wann? morgen 9:00', 'wann');
      wdh = el('select');
      [['', 'einmal'], ['taeglich', 'täglich'], ['werktags', 'werktags'], ['woechentlich', 'wöchentlich']].forEach(function (x) {
        var o = el('option', null, x[1]); o.value = x[0]; wdh.append(o);
      });
      sch.append(wann, wdh);
    }
    var los = el('button', 'haupt', 'Schicken');
    los.addEventListener('click', async function () {
      if (!text.value.trim()) return;
      var body = { aktion: art, id: k.id, text: text.value.trim() };
      if (art === 'erinnerung') { body.wann = wann.value.trim(); body.wiederholen = wdh.value; }
      los.disabled = true;
      var res = await tu(body);
      los.disabled = false;
      if (res.ok) { delete entwurf[k.id + ':text:' + art]; delete entwurf[k.id + ':wann']; laden(); }
    });
    text.addEventListener('keydown', function (e) { if (e.key === 'Enter') los.click(); });
    if (wann) wann.addEventListener('keydown', function (e) { if (e.key === 'Enter') los.click(); });
    sch.append(los);
    box.append(sch);
    if (art === 'auftrag') box.append(el('div', 'dezent', 'Ob die andere Nova das darf, entscheidet ' + k.name + ' selbst (Standard: erst fragen). Die Antwort erscheint hier und im Chat.'));

    if (verlauf && verlauf.length) {
      var v = el('div', 'verlauf');
      verlauf.slice(-8).forEach(function (e) {
        var z = el('div', 'vz ' + (e.rein ? 'rein' : 'raus'));
        var st = STATUS[e.status] || ['', ''];
        var zeile = el('div');
        zeile.append(el('span', 'dezent', uhr(e.zeit) + ' · ' + (e.rein ? k.name : 'du') + ' ' + (ART[e.art] || '') + ' '));
        zeile.append(document.createTextNode(e.text));
        if (st[0]) zeile.append(el('span', 'chip ' + st[1], st[0]));
        z.append(zeile);
        if (e.antwort) z.append(el('div', 'antwort', '↩️ ' + e.antwort));
        v.append(z);
      });
      box.append(v);
      requestAnimationFrame(function () { v.scrollTop = v.scrollHeight; });
    }
    return box;
  }

  function zeigen(z) {
    if (!z || !z.ok) return;
    $('f-an').checked = !!z.an;
    $('f-inhalt').hidden = !z.an;
    $('f-name-ok').disabled = !z.an;
    if (!z.an) return;
    if (document.activeElement !== $('f-name')) $('f-name').value = z.name || '';
    var kasten = z.briefkasten || '';
    $('f-kasten').textContent = !kasten ? '⚠️ noch keiner' : kasten + (z.ntfy ? ' (öffentlicher Dienst)' : kasten.indexOf('.') < 0 ? ' (deine Cloud-Nova)' : '');
    $('f-kasten').className = kasten ? 'chip gut' : 'chip warn';
    if (document.activeElement !== $('f-kasten-eingabe') && !$('f-kasten-eingabe').dataset.angefasst) $('f-kasten-eingabe').value = '';
    $('f-kasten-hilfe').textContent = kasten ? '' :
      'Für Einladungen braucht deine Nova einen Briefkasten: trag den Namen deiner Cloud-Nova ein (z. B. nova-ab12 bei Render) – oder nimm einfach die Einladung von jemandem an, der schon einen hat. „ntfy.sh“ ginge auch (öffentlicher Dienst).';
    $('f-einladen').disabled = !kasten;
    $('f-server').textContent = !kasten ? 'deinen eigenen Nova-Briefkasten' : z.ntfy ? 'den öffentlichen Dienst ntfy.sh' : 'deinen eigenen Nova-Briefkasten (' + kasten + ')';
    var akt = document.activeElement;
    var fokus = akt && akt.dataset && akt.dataset.k ? akt.dataset.k : null;
    var pos = fokus ? akt.selectionStart : null;

    var ein = $('f-einladungen'); ein.replaceChildren();
    (z.einladungen || []).forEach(function (e) {
      var zeile = el('div', 'zeile');
      var zusatz = (e.einladung || '').split('@')[1] || '';
      var text = el('span');
      text.append(el('span', 'einladung', e.code), el('span', 'einladung-zusatz', zusatz ? ' @ ' + zusatz.trim() : ''));
      zeile.append(text, el('span', 'dezent', 'gültig bis ' + uhr(e.bis) + (e.versuche ? ' · ' + e.versuche + ' Versuch(e)' : '')));
      var kopie = el('button', null, 'Kopieren');
      kopie.addEventListener('click', async function () {
        try { await navigator.clipboard.writeText('Meine Nova-Einladung: ' + e.einladung); meldung('Kopiert – füg sie in eine Nachricht ein.', true); }
        catch (x) { meldung('Kopieren ging nicht – lies sie einfach vor: ' + e.einladung, false); }
      });
      var ab = el('button', null, 'Abbrechen');
      ab.addEventListener('click', function () { tu({ aktion: 'einladung_weg', code: e.code }); });
      zeile.append(kopie, ab);
      ein.append(zeile);
    });

    var b = z.beitritt, bt = $('f-beitritt');
    bt.textContent = !b ? '' : b.phase === 'fertig' ? '✅ Verbunden mit „' + b.name + '“.' :
      b.phase === 'fehler' ? '⚠️ ' + b.fehler : b.phase === 'k3' ? '🔐 Code stimmt – „' + b.name + '“ bestätigt gleich …' :
      '⏳ Warte auf die andere Nova … (sie muss eingeschaltet sein – du kannst das Fenster ruhig schließen)';

    var anf = $('f-anfragen'); anf.replaceChildren();
    (z.anfragen || []).forEach(function (a) {
      var box = el('div', 'anfrage');
      var was = a.art === 'erinnerung' ? '⏰ möchte bei dir eine Erinnerung eintragen' : '🛠️ möchte, dass deine Nova etwas tut';
      var t = el('div');
      t.append(el('b', null, a.name), document.createTextNode(' ' + was + ':'));
      box.append(t, el('div', null, a.art === 'erinnerung' ? (a.wann + (a.wiederholen ? ' (' + a.wiederholen + ')' : '') + ' – ' + a.text) : '„' + a.text + '“'));
      var zz = el('div', 'zeile');
      var ja = el('button', 'haupt', 'Erlauben');
      ja.addEventListener('click', function () { tu({ aktion: 'entscheiden', anfrage: a.id, ja: true }); });
      var immer = el('button', null, 'Immer erlauben (' + a.name + ')');
      immer.addEventListener('click', function () {
        if (confirm(a.name + ' darf dann ' + (a.art === 'erinnerung' ? 'Erinnerungen ohne Rückfrage eintragen.' : 'deiner Nova Aufträge ohne Rückfrage geben (Nova arbeitet dann wie im AFK-Modus – nichts Riskantes).') + ' Ändern kannst du das jederzeit unten.')) tu({ aktion: 'entscheiden', anfrage: a.id, ja: true, immer: true });
      });
      var nein = el('button', null, 'Ablehnen');
      nein.addEventListener('click', function () { tu({ aktion: 'entscheiden', anfrage: a.id, ja: false }); });
      zz.append(ja, immer, nein, el('span', 'dezent', uhr(a.zeit)));
      box.append(zz);
      anf.append(box);
    });

    var liste = $('f-kontakte'); liste.replaceChildren();
    if (!(z.kontakte || []).length) liste.append(el('div', 'dezent', 'Noch niemand verbunden. Erzeuge oben einen Code und gib ihn weiter – oder tippe den Code ein, den du bekommen hast.'));
    (z.kontakte || []).forEach(function (k) { liste.append(kontaktKarte(k, (z.verlauf || {})[k.id])); });
    if (z.fehler) meldung('⚠️ ' + z.fehler + ' – ich versuche es weiter.', false);

    if (fokus) {
      var f = $('familie').querySelector('[data-k="' + CSS.escape(fokus) + '"]');
      if (f) { f.focus(); if (pos != null) { try { f.setSelectionRange(pos, pos); } catch (e) { /* egal */ } } }
    }
  }
  async function laden(vonSelbst) {
    var akt = document.activeElement;     // beim Auffrischen eine offene Auswahl nicht unter dem Finger schließen
    if (vonSelbst && akt && akt.tagName === 'SELECT' && $('familie').contains(akt)) return;
    try { zeigen(await hole()); } catch (e) { meldung('Keine Verbindung zu Nova.', false); }
  }

  $('f-an').addEventListener('change', function (e) { tu({ aktion: 'an', an: e.target.checked }); });
  $('f-name-ok').addEventListener('click', function () { tu({ aktion: 'name', name: $('f-name').value }); });
  $('f-kasten-eingabe').addEventListener('input', function () { $('f-kasten-eingabe').dataset.angefasst = '1'; });
  $('f-kasten-ok').addEventListener('click', async function () {
    var r = await tu({ aktion: 'briefkasten', adresse: $('f-kasten-eingabe').value });
    if (r.ok) { delete $('f-kasten-eingabe').dataset.angefasst; $('f-kasten-eingabe').value = ''; }
  });
  $('f-einladen').addEventListener('click', function () { tu({ aktion: 'einladen' }); });
  $('f-beitreten').addEventListener('click', async function () {
    var c = $('f-code').value;
    if (!c.trim()) return;
    var r = await tu({ aktion: 'beitreten', code: c });
    if (r.ok) $('f-code').value = '';
  });
  $('f-code').addEventListener('keydown', function (e) { if (e.key === 'Enter') $('f-beitreten').click(); });
  laden();
  setInterval(function () { laden(true); }, 2500);
})();
