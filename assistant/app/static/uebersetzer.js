/* Live-Übersetzer (Wunschliste 14, Owner 17.12.2026: "wirklich live, 0,5–1 s, nicht 10 s").
 * Redet nur mit /api/uebersetzer: GET ?seit=<version>&warten=<s> (wartet auf Neues = keine Abfrage-Verzögerung),
 * POST {aktion: starten | stoppen | einstellen | spricht | mitschrift | leeren | vorbereiten | modell_laden | fenster}.
 * Original und Übersetzung kommen live: Teilsatz sofort (kursiv = vorläufig), beim fertigen Satz ersetzt.
 * ?klein=1 = kleines Untertitel-Fenster (nur die letzten zwei Zeilen, große Schrift).
 * Einstellungen liegen in localStorage "nova-uebersetzer". */
(function () {
  'use strict';
  var Q = new URLSearchParams(location.search);
  var TOKEN = Q.get('t') || '';
  var KLEIN = Q.get('klein') === '1';
  var SPEICHER = 'nova-uebersetzer';
  var $ = function (id) { return document.getElementById(id); };

  function headers(extra) {
    var h = { 'X-KI-Token': TOKEN };
    if (extra) { for (var k in extra) h[k] = extra[k]; }
    return h;
  }
  async function getJson(path) {
    try { var r = await fetch(path, { headers: headers(), cache: 'no-store' }); return await r.json(); }
    catch (e) { return { ok: false, error: 'Keine Verbindung zu Nova.' }; }
  }
  async function post(body) {
    try {
      var r = await fetch('/api/uebersetzer', { method: 'POST', headers: headers({ 'Content-Type': 'application/json' }),
                                                 body: JSON.stringify(body || {}) });
      return await r.json();
    } catch (e) { return { ok: false, error: 'Keine Verbindung zu Nova.' }; }
  }
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function laden() {
    try { return JSON.parse(localStorage.getItem(SPEICHER) || '{}') || {}; } catch (e) { return {}; }
  }
  function sichern() { try { localStorage.setItem(SPEICHER, JSON.stringify(E)); } catch (e) { /* egal */ } }
  function sek(x) { return (Math.round(x * 10) / 10).toFixed(1).replace('.', ',') + ' s'; }

  // -- Zustand ---------------------------------------------------------------------------------------
  var E = laden();                     // Einstellungen: quelle, von, nach, gehirn, vorab, vorlesen, tempo, mitschrift, gross
  var S = { id: '', seit: 0, laeuft: false, zeilen: {}, reihe: [], optionen: null, sprachen: {}, tts: {},
            gesprochen: {}, vorlesenAb: 0, timer: 0, abfrage: 0, startet: false };
  if (KLEIN) document.body.classList.add('klein');

  function grossSetzen(px) {
    px = Math.max(16, Math.min(80, px | 0));
    E.gross = px;
    document.documentElement.style.setProperty('--gross', px + 'px');
  }
  grossSetzen(E.gross || (KLEIN ? 30 : 34));

  // -- Auswahl-Listen ----------------------------------------------------------------------------------
  function optionenFuellen(o) {
    S.optionen = o;
    var von = $('von'), nach = $('nach');
    von.textContent = ''; nach.textContent = '';
    (o.sprachen || []).forEach(function (s) {
      S.sprachen[s.code] = s;
      S.tts[s.code] = s.tts;
      var a = el('option', null, s.name + (s.vosk ? '' : (s.vosk_moeglich ? ' (Whisper, Live-Modell ladbar)' : ' (Whisper)')));
      a.value = s.code;
      von.appendChild(a);
      var b = el('option', null, s.name);
      b.value = s.code;
      nach.appendChild(b);
    });
    var g = $('gehirn');
    while (g.options.length > 1) g.remove(1);
    (o.gehirne || []).forEach(function (x) { var op = el('option', null, x.name); op.value = x.gehirn; g.appendChild(op); });
    (o.quellen || []).forEach(function (q) {
      var op = $('quelle').querySelector('option[value="' + q.wert + '"]');
      if (op) op.disabled = !q.geht;
    });
  }

  function standardFuer(quelle) {
    var st = (S.optionen && S.optionen.standard && S.optionen.standard[quelle]) || {};
    return { von: st.von || (quelle === 'system' ? 'en' : 'de'), nach: st.nach || (quelle === 'system' ? 'de' : 'en') };
  }

  function steuerungSetzen() {
    $('quelle').value = E.quelle || 'system';
    var st = standardFuer($('quelle').value);
    $('von').value = E.von || st.von;
    if (!$('von').value) $('von').value = st.von;
    $('nach').value = E.nach || st.nach;
    if (!$('nach').value) $('nach').value = st.nach;
    $('gehirn').value = E.gehirn || 'auto';
    if ($('gehirn').value !== (E.gehirn || 'auto')) $('gehirn').value = 'auto';
    $('vorab').checked = E.vorab !== false;
    $('genau').checked = E.genau !== false;
    $('vorlesen').checked = !!E.vorlesen;
    $('sprechtempo').value = String(E.tempo || 1.1);
    $('mitschrift').checked = !!E.mitschrift;
    vorlesenErlaubt();
  }

  function werte() {
    return { quelle: $('quelle').value, von: $('von').value, nach: $('nach').value, gehirn: $('gehirn').value,
             vorab: $('vorab').checked, vorlesen: $('vorlesen').checked && $('quelle').value !== 'system',
             mitschrift: $('mitschrift').checked, genau: $('genau').checked };
  }

  function vorlesenErlaubt() {
    var system = $('quelle').value === 'system';
    var box = $('vorlesen-box');
    $('vorlesen').disabled = system;
    box.classList.toggle('aus', system);
    box.title = system ? 'Bei System-Ton aus – sonst hört der Übersetzer seine eigene Stimme und übersetzt sie nochmal.'
                       : 'Liest die Übersetzung vor (Tipp: Kopfhörer – sonst hört das Mikrofon mit; Nova hört beim Vorlesen kurz weg).';
  }

  // -- Anzeige -----------------------------------------------------------------------------------------
  function zeilenEinarbeiten(liste, weg) {
    // weggefallen (Geräusch/Kauderwelsch): angefangene Zeile wieder entfernen
    (weg || []).forEach(function (nr) {
      if (!S.zeilen[nr]) return;
      delete S.zeilen[nr];
      S.reihe = S.reihe.filter(function (x) { return x !== nr; });
      var d = document.querySelector('.zeile[data-nr="' + nr + '"]');
      if (d) d.remove();
    });
    (liste || []).forEach(function (z) {
      if (!S.zeilen[z.nr]) S.reihe.push(z.nr);
      S.zeilen[z.nr] = z;
    });
    S.reihe.sort(function (a, b) { return a - b; });
    if (S.reihe.length > 300) {
      S.reihe.splice(0, S.reihe.length - 300).forEach(function (nr) {
        delete S.zeilen[nr];
        var d = document.querySelector('.zeile[data-nr="' + nr + '"]');
        if (d) d.remove();
      });
    }
  }

  function messText(z) {
    if (z.fehler) return '';
    if (z.verzoegerung == null) return '';
    return (z.vorab_genutzt ? '⚡ ' : '') + sek(z.verzoegerung);
  }

  function zeileZeichnen(z, box) {
    var d = box.querySelector('.zeile[data-nr="' + z.nr + '"]');
    if (!d) {
      d = el('div', 'zeile');
      d.dataset.nr = String(z.nr);
      d.appendChild(el('div', 'ue'));
      var or = el('div', 'or');
      or.appendChild(el('span', 't'));
      or.appendChild(el('span', 'mass'));
      d.appendChild(or);
      box.appendChild(d);
    }
    d.classList.toggle('fehler', !!z.fehler);
    d.classList.toggle('pruefung', !!z.pruefung);
    d.querySelector('.ue').textContent = z.fehler ? (z.uebersetzung || '(' + z.fehler + ')') : (z.uebersetzung || '…');
    d.querySelector('.or .t').textContent = z.original || '';
    var m = d.querySelector('.mass');
    m.textContent = messText(z);
    m.title = z.verzoegerung == null ? '' : 'Ende des Sprechens → erstes Wort: ' + sek(z.verzoegerung)
      + (z.dauer != null ? ' · komplett: ' + sek(z.dauer) : '') + (z.gehirn ? ' · ' + z.gehirn : '')
      + (z.vorab_genutzt ? ' · stand schon vorab da' : '') + (z.nachgehoert ? ' · von Whisper genau nachgehört' : '');
  }

  function zeichnen() {
    var box = $('verlauf');
    var leer = $('leer');
    var letzte = S.reihe.length ? S.zeilen[S.reihe[S.reihe.length - 1]] : null;
    if (leer) leer.hidden = S.reihe.length > 0;
    var unten = box.scrollHeight - box.scrollTop - box.clientHeight < 60;
    S.reihe.forEach(function (nr) {
      if (letzte && nr === letzte.nr) {
        var alt = box.querySelector('.zeile[data-nr="' + nr + '"]');
        if (alt) alt.remove();
        return;
      }
      zeileZeichnen(S.zeilen[nr], box);
    });
    if (unten) box.scrollTop = box.scrollHeight;
    var ue = $('jetzt-ue'), or = $('jetzt-or');
    if (letzte) {
      var vorl = !letzte.fertig && (letzte.vorlaeufig || !letzte.uebersetzung);
      ue.textContent = letzte.uebersetzung || (letzte.original ? '…' : '');
      ue.classList.toggle('vorl', vorl);
      or.textContent = letzte.original || '';
      or.classList.toggle('pruefung', !!letzte.pruefung);
    } else {
      ue.textContent = '';
      or.textContent = '';
    }
    var vorige = S.reihe.length > 1 ? S.zeilen[S.reihe[S.reihe.length - 2]] : null;
    $('vorige').textContent = vorige ? (vorige.uebersetzung || vorige.original || '') : '';
  }

  function pillen(z) {
    var p = $('zustand');
    p.textContent = z.laeuft ? (z.zustand || 'läuft') : 'aus';
    p.classList.toggle('an', !!z.laeuft);
    var erk = [];
    if (z.laeuft) {
      erk.push(z.erkennung === 'vosk' ? 'Erkennung: live mitschreiben (Vosk)' : 'Erkennung: Whisper in kurzen Stücken');
      if (z.nachhoeren) erk.push('Whisper hört jeden Satz genau nach' + (z.nachhoeren_ms != null ? ' (Ø ' + sek(z.nachhoeren_ms / 1000) + ')' : ''));
      erk.push(z.geraeuschfilter ? 'Geräusch-Filter an' : 'Geräusch-Filter nicht verfügbar');
      if (z.verworfen) erk.push(z.verworfen + ' × Geräusch/Kauderwelsch weggelassen');
    }
    p.title = erk.join(' · ');
    var t = z.tempo || {};
    var tp = $('tempo');
    tp.classList.remove('gut', 'mittel', 'lahm');
    if (t.anzahl) {
      tp.textContent = '⏱ ' + sek(t.letzte) + (t.anzahl > 1 ? ' (Ø ' + sek(t.mittel) + ')' : '');
      tp.classList.add(t.mittel <= 1.0 ? 'gut' : (t.mittel <= 2.0 ? 'mittel' : 'lahm'));
      tp.title = 'Gemessen je Satz: Ende des Sprechens → erstes Wort der Übersetzung. Letzter Satz ' + sek(t.letzte)
        + ', Mittel ' + sek(t.mittel) + ', bester ' + sek(t.beste) + ' (' + t.anzahl + ' Sätze)'
        + (t.erkennung != null ? '. Davon Erkennen/Pause im Mittel ' + sek(t.erkennung) : '') + '.';
    } else {
      tp.textContent = '⏱ –';
    }
    var gp = $('gehirn-pille');
    if (z.laeuft && z.gehirn_name) {
      gp.hidden = false;
      gp.textContent = z.gehirn_name;
      var r = z.rennen || {};
      var teile = Object.keys(r).map(function (k) { return k + ': ' + (r[k] == null ? 'keine Antwort' : sek(r[k])); });
      gp.title = 'Übersetzt mit ' + z.gehirn_name + (teile.length ? '. Gemessen beim Start (erstes Wort): ' + teile.join(', ') : '');
    } else {
      gp.hidden = true;
    }
    var b = $('start');
    b.textContent = z.laeuft ? 'Stopp' : 'Start';
    b.classList.toggle('stopp', !!z.laeuft);
  }

  function hinweise(z) {
    var h = $('hinweis');
    h.textContent = '';
    function zeile(text, cls) { var s = el('span', cls || null, text); h.appendChild(s); return s; }
    if (z.fehler) zeile(z.fehler, 'fehler');
    if (z.laeuft && z.hinweis) zeile(z.hinweis, 'warn');
    if (z.laeuft && z.hinweis_gehirn) zeile(z.hinweis_gehirn, 'warn');
    var von = $('von').value;
    var l = (z.laden || {})[von];
    if (l && l.stand === 'laedt') {
      zeile('Lade das Mitschreib-Modell … ' + (l.mb || 0).toString().replace('.', ',') + (l.gesamt_mb ? ' / ' + String(l.gesamt_mb).replace('.', ',') : '') + ' MB');
    } else if (l && l.stand === 'fehler') {
      zeile('Das Modell ließ sich nicht laden: ' + (l.fehler || ''), 'fehler');
    } else if (l && l.stand === 'fertig' && !(z.laeuft && z.erkennung === 'vosk')) {
      zeile('Mitschreib-Modell ist da – ab jetzt live.');
    }
    var sp = S.sprachen[von];
    var ladbar = sp && !sp.vosk && sp.vosk_moeglich && !(l && (l.stand === 'laedt' || l.stand === 'fertig'));
    if (ladbar && (!z.laeuft || z.erkennung === 'whisper')) {
      if (!z.laeuft) zeile('Für ' + sp.name + ' fehlt das schnelle Mitschreib-Modell (einmalig ~50 MB) – sonst Whisper in kurzen Stücken (etwas langsamer).');
      var knopf = el('button', 'btn sek', 'Modell laden');
      knopf.type = 'button';
      knopf.addEventListener('click', async function () {
        knopf.disabled = true;
        var r = await post({ aktion: 'modell_laden', sprache: von });
        if (!r.ok) zeile(r.error || 'Ging nicht.', 'fehler');
        abfragen(true);
      });
      h.appendChild(knopf);
    }
    if (z.laeuft && z.rueckstand > 1.5) zeile('Der PC kommt beim Erkennen nicht hinterher (' + sek(z.rueckstand) + ' Rückstand).', 'warn');
    if (z.mitschrift) zeile('Mitschrift: ' + z.mitschrift);
  }

  function steuerungVomServer(z) {
    if (!z.laeuft) return;
    // läuft (z. B. vom Werkzeug gestartet): Auswahl zeigt, was wirklich läuft
    $('quelle').value = z.quelle;
    $('von').value = z.von;
    $('nach').value = z.nach;
    if (z.gehirn_wunsch) $('gehirn').value = z.gehirn_wunsch;
    if ($('gehirn').value !== (z.gehirn_wunsch || 'auto')) $('gehirn').value = 'auto';
    $('vorab').checked = !!z.vorab;
    if (z.vorlesen_erlaubt) $('vorlesen').checked = !!z.vorlesen;
    vorlesenErlaubt();
  }

  function einarbeiten(z) {
    if (!z || !z.ok) return;
    if (z.optionen) {
      optionenFuellen(z.optionen);
      steuerungSetzen();
    }
    if (z.id && z.id !== S.id) {          // neuer Lauf: alte Zeilen weg
      S.id = z.id;
      S.zeilen = {}; S.reihe = []; S.gesprochen = {};
      $('verlauf').querySelectorAll('.zeile').forEach(function (d) { d.remove(); });
      if (!z.optionen) steuerungVomServer(z);
    }
    var warLaeuft = S.laeuft;
    S.laeuft = !!z.laeuft;
    if (S.laeuft && !warLaeuft) steuerungVomServer(z);
    if (typeof z.version === 'number') S.seit = Math.max(S.seit, z.version);
    zeilenEinarbeiten(z.zeilen, z.weg);
    zeichnen();
    pillen(z);
    hinweise(z);
    vorlesenPruefen();
  }

  // -- Abfragen (langes Warten: neue Zeilen kommen sofort) ---------------------------------------------------
  async function abfragen(sofort) {
    clearTimeout(S.timer);
    var nr = ++S.abfrage;
    var warten = S.laeuft && !sofort ? 1.5 : 0;
    var z = await getJson('/api/uebersetzer?seit=' + S.seit + '&warten=' + warten);
    if (nr !== S.abfrage) return;            // inzwischen läuft eine neuere Abfrage
    if (z && z.ok) einarbeiten(z);
    S.timer = setTimeout(abfragen, z && z.ok ? (S.laeuft ? 0 : 1500) : 1000);
  }

  // -- Vorlesen (nur Mikrofon-Quelle) -----------------------------------------------------------------------
  var sprechSchlange = [];
  var sprichtGerade = false;
  function stimmeFuer(lang) {
    try {
      var alle = window.speechSynthesis ? window.speechSynthesis.getVoices() : [];
      var kurz = String(lang || '').slice(0, 2).toLowerCase();
      return alle.filter(function (v) { return v.lang === lang; })[0]
        || alle.filter(function (v) { return String(v.lang || '').slice(0, 2).toLowerCase() === kurz; })[0] || null;
    } catch (e) { return null; }
  }
  if (window.speechSynthesis) window.speechSynthesis.onvoiceschanged = function () { /* Liste geladen */ };

  function vorlesenPruefen() {
    var an = $('vorlesen').checked && $('quelle').value !== 'system' && S.laeuft;
    if (!an || !window.speechSynthesis) return;
    S.reihe.forEach(function (nr) {
      var z = S.zeilen[nr];
      if (nr <= S.vorlesenAb || S.gesprochen[nr] || !z.fertig || !z.uebersetzung || z.fehler) return;
      S.gesprochen[nr] = true;
      sprechSchlange.push(z.uebersetzung);
    });
    if (sprechSchlange.length > 2) sprechSchlange = sprechSchlange.slice(-2);   // lieber live als vollständig
    naechsterSatz();
  }

  function naechsterSatz() {
    if (sprichtGerade || !sprechSchlange.length) return;
    var text = sprechSchlange.shift();
    sprichtGerade = true;
    post({ aktion: 'spricht', an: true });
    var u = new SpeechSynthesisUtterance(text);
    var lang = S.tts[$('nach').value] || 'en-US';
    u.lang = lang;
    var v = stimmeFuer(lang);
    if (v) u.voice = v;
    u.rate = Math.max(0.5, Math.min(2.5, +$('sprechtempo').value || 1.1));
    var fertig = false;
    function ende() {
      if (fertig) return;
      fertig = true;
      sprichtGerade = false;
      post({ aktion: 'spricht', an: false });
      naechsterSatz();
    }
    u.onend = ende;
    u.onerror = ende;
    window.speechSynthesis.speak(u);
    setTimeout(ende, 3000 + text.length * 120);   // Sicherheitsnetz
  }

  function vorlesenStopp() {
    sprechSchlange = [];
    try { if (window.speechSynthesis) window.speechSynthesis.cancel(); } catch (e) { /* egal */ }
  }

  // -- Bedienung ---------------------------------------------------------------------------------------
  async function starten() {
    if (S.startet) return;
    S.startet = true;
    $('start').disabled = true;
    var w = werte();
    Object.assign(E, w);
    sichern();
    S.vorlesenAb = 1e12;   // Zeilen des neuen Laufs: ab hier vorlesen (wird nach dem Start auf 0 gesetzt)
    var r = await post(Object.assign({ aktion: 'starten' }, w));
    $('start').disabled = false;
    S.startet = false;
    if (!r.ok) {
      var h = $('hinweis');
      h.textContent = '';
      h.appendChild(el('span', 'fehler', r.error || 'Der Übersetzer ging nicht los.'));
      if (r.modell_moeglich) abfragen(true);
      return;
    }
    S.vorlesenAb = 0;
    abfragen(true);
  }

  $('start').addEventListener('click', async function () {
    if (S.laeuft) {
      vorlesenStopp();
      await post({ aktion: 'stoppen' });
      abfragen(true);
    } else {
      starten();
    }
  });

  async function einstellen(teil) {
    Object.assign(E, werte());
    sichern();
    if (!S.laeuft) { abfragen(true); return; }
    var r = await post(Object.assign({ aktion: 'einstellen' }, teil));
    if (r && !r.ok && r.error) {
      var h = $('hinweis');
      h.textContent = '';
      h.appendChild(el('span', 'fehler', r.error));
    }
    abfragen(true);
  }

  $('quelle').addEventListener('change', function () {
    var st = standardFuer($('quelle').value);
    $('von').value = st.von;
    $('nach').value = st.nach;
    vorlesenErlaubt();
    post({ aktion: 'vorbereiten', von: $('von').value });
    einstellen({ quelle: $('quelle').value, von: $('von').value, nach: $('nach').value });
  });
  $('von').addEventListener('change', function () {
    if ($('von').value === $('nach').value) $('nach').value = $('von').value === 'de' ? 'en' : 'de';
    post({ aktion: 'vorbereiten', von: $('von').value });
    einstellen({ von: $('von').value, nach: $('nach').value });
  });
  $('nach').addEventListener('change', function () {
    if ($('von').value === $('nach').value) $('von').value = $('nach').value === 'de' ? 'en' : 'de';
    einstellen({ von: $('von').value, nach: $('nach').value });
  });
  $('tauschen').addEventListener('click', function () {
    var v = $('von').value;
    $('von').value = $('nach').value;
    $('nach').value = v;
    post({ aktion: 'vorbereiten', von: $('von').value });
    einstellen({ von: $('von').value, nach: $('nach').value });
  });
  $('gehirn').addEventListener('change', function () { einstellen({ gehirn: $('gehirn').value }); });
  $('vorab').addEventListener('change', function () { einstellen({ vorab: $('vorab').checked }); });
  $('genau').addEventListener('change', function () { einstellen({ genau: $('genau').checked }); });
  $('vorlesen').addEventListener('change', function () {
    S.vorlesenAb = S.reihe.length ? S.reihe[S.reihe.length - 1] : 0;   // nur Neues vorlesen, nicht den Verlauf
    if (!$('vorlesen').checked) vorlesenStopp();
    einstellen({ vorlesen: $('vorlesen').checked });
  });
  $('sprechtempo').addEventListener('change', function () { E.tempo = +$('sprechtempo').value || 1.1; sichern(); });
  $('mitschrift').addEventListener('change', async function () {
    E.mitschrift = $('mitschrift').checked;
    sichern();
    if (S.laeuft) { await post({ aktion: 'mitschrift', an: E.mitschrift }); abfragen(true); }
  });
  $('kleiner').addEventListener('click', function () { grossSetzen((E.gross || 34) - 4); sichern(); });
  $('groesser').addEventListener('click', function () { grossSetzen((E.gross || 34) + 4); sichern(); });
  $('klein-btn').addEventListener('click', async function () {
    var r = await post({ aktion: 'fenster', klein: true });
    if (!r || r.fenster !== 'nativ') {
      window.open('/uebersetzer?klein=1&t=' + encodeURIComponent(TOKEN), 'nova-untertitel', 'width=900,height=240');
    }
  });

  // -- Los -----------------------------------------------------------------------------------------------
  (async function () {
    var z = await getJson('/api/uebersetzer?seit=0');
    if (z && z.ok) {
      if (!E.quelle && z.letzte && z.letzte.quelle) Object.assign(E, z.letzte);
      einarbeiten(z);
    }
    post({ aktion: 'vorbereiten', von: $('von').value });   // Mitschreib-Modell schon laden: Start ohne Wartezeit
    abfragen();
  })();
})();
