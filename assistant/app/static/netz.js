/* Nova-Netz – redet nur mit /api/netz. Alles per textContent (Namen anderer Geräte können nie Code ausführen). */
(function () {
  'use strict';
  var TOKEN = new URLSearchParams(location.search).get('t') || '';
  var $ = function (id) { return document.getElementById(id); };
  function el(tag, cls, text) { var e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; }
  function kopf(x) { var h = { 'X-KI-Token': TOKEN }; if (x) for (var k in x) h[k] = x[k]; return h; }
  async function hole() { return (await fetch('/api/netz', { headers: kopf() })).json(); }
  async function tu(body) {
    var r;
    try { r = await (await fetch('/api/netz', { method: 'POST', headers: kopf({ 'Content-Type': 'application/json' }), body: JSON.stringify(body) })).json(); }
    catch (e) { r = { ok: false, error: String(e) }; }
    meldung(r.ok ? (r.hinweis || r.antwort || '') : (r.error || 'Das ging nicht.'), r.ok);
    if (r.zustand) zeigen(r.zustand); else laden();
    return r;
  }
  function meldung(t, gut) { var m = $('meldung'); m.textContent = t || ''; m.className = 'meldung' + (gut ? ' gut' : ''); }
  var SYMBOL = { pc: '🖥️', usb: '💾', handy: '📱', server: '🗄️' };
  var offen = {};
  var entwurf = {};        // Getipptes überlebt das Neuzeichnen (alle 2,5 s)
  var fokusNach = null;    // nach "Koppeln" einmal ins Code-Feld springen
  function feld(schluessel, platzhalter) {
    var i = el('input'); i.type = 'text'; i.placeholder = platzhalter; i.dataset.k = schluessel;
    i.value = entwurf[schluessel] || '';
    i.addEventListener('input', function () { entwurf[schluessel] = i.value; });
    return i;
  }

  function zeigen(z) {
    if (!z || !z.ok) return;
    $('sichtbar').checked = !!z.sichtbar;
    $('annehmen').checked = z.auftraege_annehmen !== false;
    if (document.activeElement !== $('name')) $('name').value = z.ich.name || '';
    $('ich').textContent = (z.laeuft ? '● sichtbar' : '○ nicht sichtbar') + ' · Kennung ' + z.ich.id.slice(0, 6);
    // Code anzeigen, wenn eine andere Nova koppeln will (diese Nova ist "B")
    var codes = (z.kopplungen || []).filter(function (k) { return k.rolle === 'b' && k.code; });
    $('code-karte').hidden = !codes.length;
    var ct = $('code-text'); ct.replaceChildren();
    codes.forEach(function (k) {
      ct.append(el('div', null, '„' + k.name + '“ möchte sich koppeln. Tippe diesen Code auf DEM ANDEREN Gerät ein:'),
        el('div', 'code-gross', k.code.slice(0, 3) + ' ' + k.code.slice(3)),
        el('div', 'dezent', 'Warst du das nicht? Dann einfach ignorieren – ohne Code passiert nichts.'));
    });
    var akt = document.activeElement;
    var fokus = akt && akt.dataset && akt.dataset.k ? akt.dataset.k : null;
    var pos = fokus ? akt.selectionStart : null;
    var liste = $('geraete'); liste.replaceChildren();
    if (!z.geraete.length) {
      liste.append(el('div', 'dezent', z.laeuft ? 'Noch keine andere Nova gefunden. Auf dem anderen Gerät „Im WLAN sichtbar“ einschalten.' : 'Schalte oben „Im WLAN sichtbar“ ein, dann sucht Nova.'));
    }
    var partner = {};
    (z.partner || []).forEach(function (p) { partner[p.id] = p; });
    z.geraete.forEach(function (g) {
      var zeile = el('div', 'geraet');
      zeile.append(el('div', 'symbol', SYMBOL[g.art] || '🌐'));
      var mitte = el('div');
      var n = el('div', 'name', g.name);
      n.append(el('span', 'chip' + (g.gekoppelt ? ' gut' : ''), g.gekoppelt ? 'gekoppelt' : 'neu'));
      if (g.offline) n.append(el('span', 'chip aus', 'gerade nicht im Netz'));
      mitte.append(n, el('div', 'dezent', (g.adresse || '') + (g.version ? ' · Version ' + g.version : '') + ' · ' + (g.art || 'pc')));
      var knoepfe = el('div', 'zeile');
      if (!g.gekoppelt) {
        var k = el('button', 'haupt', 'Koppeln');
        k.addEventListener('click', async function () {
          var r = await tu({ aktion: 'koppeln', id: g.id });
          if (r.ok) { offen[g.id] = true; delete entwurf[g.id + ':code']; fokusNach = g.id + ':code'; laden(); }
        });
        knoepfe.append(k);
        if (offen[g.id]) {
          var box = el('div', 'code-box');
          var inp = feld(g.id + ':code', '123 456'); inp.className = 'code'; inp.maxLength = 7; inp.inputMode = 'numeric';
          var ok = el('button', 'haupt', 'Code bestätigen');
          ok.addEventListener('click', async function () {
            var r = await tu({ aktion: 'code', id: g.id, code: inp.value });
            if (r.ok) { delete offen[g.id]; delete entwurf[g.id + ':code']; }
          });
          inp.addEventListener('keydown', function (e) { if (e.key === 'Enter') ok.click(); });
          box.append(inp, ok);
          mitte.append(box);
        }
      } else {
        var p = partner[g.id] || {};
        var teilen = el('label', 'schalter dezent');
        var cb = el('input'); cb.type = 'checkbox'; cb.checked = p.gedaechtnis_teilen !== false;
        cb.addEventListener('change', function () { tu({ aktion: 'teilen', id: g.id, an: cb.checked }); });
        teilen.append(cb, document.createTextNode('Gedächtnis teilen'));
        var ab = el('button', null, 'Jetzt abgleichen');
        ab.addEventListener('click', function () { tu({ aktion: 'abgleichen', id: g.id }); });
        var weg = el('button', null, 'Trennen');
        weg.addEventListener('click', function () { if (confirm('Kopplung mit „' + g.name + '“ aufheben?')) tu({ aktion: 'trennen', id: g.id }); });
        knoepfe.append(teilen, ab, weg);
        var auftrag = el('div', 'code-box');
        var ainp = feld(g.id + ':auftrag', 'Auftrag an ' + g.name + ' …'); ainp.className = 'auftrag';
        var senden = el('button', null, 'Schicken');
        senden.addEventListener('click', async function () {
          if (!ainp.value.trim()) return;
          senden.disabled = true;
          var r = await tu({ aktion: 'auftrag', id: g.id, text: ainp.value.trim() });
          senden.disabled = false;
          if (r.ok) { ainp.value = ''; delete entwurf[g.id + ':auftrag']; meldung(g.name + ': ' + (r.antwort || 'angenommen'), true); }
        });
        ainp.addEventListener('keydown', function (e) { if (e.key === 'Enter') senden.click(); });
        auftrag.append(ainp, senden);
        mitte.append(auftrag);
      }
      zeile.append(mitte, knoepfe);
      liste.append(zeile);
    });
    var ziel = fokusNach || fokus;
    if (ziel) {
      var f = liste.querySelector('[data-k="' + CSS.escape(ziel) + '"]');
      if (f) { f.focus(); if (!fokusNach && pos != null) { try { f.setSelectionRange(pos, pos); } catch (e) { /* egal */ } } }
      fokusNach = null;
    }
    // USB
    var u = z.usb || {};
    var sel = $('usb-lw'); var alt = sel.value; sel.replaceChildren();
    (u.laufwerke || []).forEach(function (lw) {
      var o = el('option', null, lw.laufwerk + ' ' + lw.name + ' · ' + Math.round(lw.frei / 1048576) + ' MB frei' + (lw.hat_nova ? ' · Nova schon drauf' : ''));
      o.value = lw.laufwerk; sel.append(o);
    });
    if (alt) sel.value = alt;
    var st = u.stand || {};
    $('usb-los').disabled = !u.moeglich || !(u.laufwerke || []).length || st.laeuft;
    $('usb-balken').hidden = !st.laeuft && !st.fertig;
    $('usb-fuell').style.width = (st.prozent || 0) + '%';
    $('usb-text').textContent = !u.moeglich ? u.grund : !(u.laufwerke || []).length ? 'Kein USB-Stick angeschlossen.' : (st.fehler || st.text || '');
  }
  async function laden() { try { zeigen(await hole()); } catch (e) { meldung('Keine Verbindung zu Nova.', false); } }

  $('sichtbar').addEventListener('change', function (e) { tu({ aktion: 'sichtbar', an: e.target.checked }); });
  $('annehmen').addEventListener('change', function (e) { tu({ aktion: 'annehmen', an: e.target.checked }); });
  $('name-ok').addEventListener('click', function () { tu({ aktion: 'name', name: $('name').value }); });
  $('usb-los').addEventListener('click', function () {
    var lw = $('usb-lw').value;
    if (!lw) return;
    if (!confirm('Nova auf ' + lw + ' kopieren (rund 500 MB, dauert je nach Stick einige Minuten)? Vorhandene Daten im Ordner „Nova“ auf dem Stick bleiben erhalten.')) return;
    tu({ aktion: 'usb', laufwerk: lw, schluessel: $('usb-schluessel').checked });
  });
  laden();
  setInterval(laden, 2500);
})();
