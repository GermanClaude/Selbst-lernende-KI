/* Gehirne-Call (Wunschliste 6, Owner 16./17.12.2026): die Gehirne reden miteinander wie in einem Video-Call.
 * Redet mit /api/call (Zustand, starten, sagen, redet, hoeren, gehoert, festhalten, umbenennen, fazit, auflegen),
 * /api/call/ton (ein Satz als WAV in Novas Stimme), /api/call/probe (Probe hoeren) und /api/voice (Server-Mikrofon).
 *
 * Kurze Reaktionszeit:
 *  - gesprochen wird Satz fuer Satz, sobald der erste Satz fertig ist (nicht erst nach der ganzen Antwort);
 *  - der naechste Satz in Novas Stimme wird schon geladen, waehrend der vorige laeuft;
 *  - Freisprechen: das Fenster hoert mit (Pegel). Faengst du an zu reden, verstummt der Sprecher SOFORT, der Server
 *    bricht den laufenden Beitrag ab; nach ~0,7 s Stille geht deine Aufnahme zur Spracherkennung.
 * Einstellungen je Gehirn (Name, Stimme, Tempo, Stimmlage) liegen in localStorage "nova-call-personen". */
(function () {
  'use strict';
  var TOKEN = new URLSearchParams(location.search).get('t') || '';
  var $ = function (id) { return document.getElementById(id); };
  var SPEICHER = 'nova-call-personen';

  function headers(extra) {
    var h = { 'X-KI-Token': TOKEN };
    if (extra) { for (var k in extra) h[k] = extra[k]; }
    return h;
  }
  async function getJson(path) {
    try { var r = await fetch(path, { headers: headers() }); return await r.json(); }
    catch (e) { return { ok: false, error: 'Keine Verbindung zu Nova.' }; }
  }
  async function post(path, body) {
    try {
      var r = await fetch(path, { method: 'POST', headers: headers({ 'Content-Type': 'application/json' }),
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
  function kuerzel(name) {
    var n = String(name || '?').replace(/[^A-Za-zÄÖÜäöüß0-9 ]/g, '').trim();
    return (n.slice(0, 2) || '?');
  }
  function zeit(s) { s = Math.max(0, s | 0); return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0'); }
  function laden(schluessel, standard) {
    try { var v = JSON.parse(localStorage.getItem(schluessel) || 'null'); return v == null ? standard : v; }
    catch (e) { return standard; }
  }
  function sichern(schluessel, wert) { try { localStorage.setItem(schluessel, JSON.stringify(wert)); } catch (e) { /* egal */ } }

  // -- Zustand ----------------------------------------------------------------------------------
  var C = {
    id: '', modus: 'offen', ton: true, stimmen: 'auto', laeuft: false, beendet: false,
    teilnehmer: {}, beitraege: {}, fertigBis: 0, gezeigt: {}, fazitGezeigt: false,
    queue: [], gehoertBis: 0, timer: null, beigetreten: false, novaStimmen: [], hoeren: false,
    protokoll: [], reiter: 'mitschrift', novaStimmeFehlt: false,
  };
  var P = { nr: 0, satz: 0, spielt: false };    // was gerade vorgelesen wird (Beitrag, Satz)
  var personen = laden(SPEICHER, {});            // gehirn -> {name, stimme, tempo, ton}
  var gewaehlt = {};
  var startModus = 'offen';

  function person(gehirn) { return personen[gehirn] || {}; }
  function anzeigeName(gehirn, standard) { return (person(gehirn).name || '').trim() || standard; }

  // -- Satzweise --------------------------------------------------------------------------------
  /** Saetze eines Beitrags; der letzte zaehlt erst als fertig, wenn er mit .!?… endet oder der Beitrag fertig ist. */
  function saetze(b) {
    var text = String(b.text || '').replace(/\s+/g, ' ').trim();
    if (!text) return { liste: [], fertig: 0 };
    var teile = text.match(/[^.!?…]+(?:[.!?…]+["“”»)]*|$)/g) || [text];
    var liste = [];
    teile.forEach(function (t) {
      t = t.trim();
      if (!t) return;
      if (liste.length && t.length < 3) liste[liste.length - 1] += ' ' + t; else liste.push(t);
    });
    var fertig = liste.length;
    if (!b.fertig && fertig && !/[.!?…]["“”»)]*$/.test(liste[fertig - 1])) fertig -= 1;
    return { liste: liste, fertig: fertig };
  }

  // -- Start-Ansicht ----------------------------------------------------------------------------
  function startZeigen(daten) {
    $('start').hidden = false;
    $('raum').hidden = true;
    ['live', 'dauer', 'moduspille', 'punktpille'].forEach(function (i) { $(i).hidden = true; });
    $('status').textContent = '';
    var liste = (daten && daten.gehirne) || [];
    C.novaStimmen = (daten && daten.nova_stimmen) || [];
    C.hoeren = !!(daten && daten.hoeren);
    var box = $('gehirne');
    box.textContent = '';
    if (!liste.length) {
      box.appendChild(el('span', 'fehler', 'Kein Gehirn eingerichtet – hinterlege in Nova mindestens zwei Schlüssel.'));
    }
    liste.forEach(function (g) {
      if (!(g.gehirn in gewaehlt)) gewaehlt[g.gehirn] = true;
      var chip = el('label', 'chip' + (gewaehlt[g.gehirn] ? ' an' : ''));
      var cb = document.createElement('input');
      cb.type = 'checkbox';
      cb.checked = !!gewaehlt[g.gehirn];
      cb.addEventListener('change', function () { gewaehlt[g.gehirn] = cb.checked; chip.classList.toggle('an', cb.checked); });
      chip.appendChild(cb);
      var eigener = anzeigeName(g.gehirn, '');
      chip.appendChild(document.createTextNode(eigener || g.name));
      if (eigener && eigener !== g.name) chip.appendChild(el('span', 'alias', '(' + g.name + ')'));
      var stift = el('button', 'stift', '✎');
      stift.type = 'button';
      stift.title = 'Name, Stimme und Tempo für ' + g.name;
      stift.addEventListener('click', function (e) {
        e.preventDefault(); e.stopPropagation();
        personOeffnen(g.gehirn, g.name, 1.0, function () { startZeigen(daten); });
      });
      chip.appendChild(stift);
      box.appendChild(chip);
    });
    $('startfehler').textContent = liste.length < 2
      ? 'Für einen Call braucht es mindestens zwei Gehirne (z. B. Gemini oder Groq kosten nichts).' : '';
  }

  document.querySelectorAll('.modus').forEach(function (m) {
    function waehlen() {
      startModus = m.dataset.modus;
      document.querySelectorAll('.modus').forEach(function (x) { x.classList.toggle('an', x === m); });
    }
    m.addEventListener('click', waehlen);
    m.addEventListener('keydown', function (e) { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); waehlen(); } });
  });

  $('los').addEventListener('click', async function () {
    var thema = $('thema').value.trim();
    var gehirne = Object.keys(gewaehlt).filter(function (k) { return gewaehlt[k]; });
    $('startfehler').textContent = '';
    if (!thema) { $('startfehler').textContent = 'Worüber sollen sie reden?'; $('thema').focus(); return; }
    if (gehirne.length < 2) { $('startfehler').textContent = 'Wähle mindestens zwei Gehirne.'; return; }
    C.stimmen = $('stimmen').value;
    var namen = {};
    gehirne.forEach(function (g) { var n = (person(g).name || '').trim(); if (n) namen[g] = n; });
    var punkte = $('punkte').value.split('\n').map(function (z) { return z.replace(/^\s*(\d+[.)]|[-*•])\s*/, '').trim(); })
      .filter(Boolean);
    var tonWunsch = C.stimmen !== 'aus' && startModus === 'offen';
    $('los').disabled = true;
    tonEntsperren();                      // Klick = Ton darf spielen (Autoplay-Regel)
    var freiVorher = laden('nova-call-frei', false);
    if (freiVorher && startModus === 'offen') mikroOeffnen();   // das Mikro braucht den Klick ebenfalls
    var r = await post('/api/call', { aktion: 'starten', thema: thema, gehirne: gehirne, modus: startModus,
                                      runden: parseInt($('runden').value, 10) || 3, ton: tonWunsch,
                                      namen: namen, punkte: punkte });
    $('los').disabled = false;
    if (!r.ok) { $('startfehler').textContent = r.error || 'Der Call ging nicht los.'; return; }
    neuerCall(r.id);
    C.beigetreten = true;
    if (freiVorher && startModus === 'offen') freiAn();
    abfragen();
  });
  $('thema').addEventListener('keydown', function (e) {
    if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); $('los').click(); }
  });

  // -- Raum -------------------------------------------------------------------------------------
  function neuerCall(id) {
    stopAudio();
    C.id = id; C.teilnehmer = {}; C.beitraege = {}; C.fertigBis = 0; C.queue = []; C.gehoertBis = 0; C.gezeigt = {};
    C.fazitGezeigt = false; C.beendet = false; C.laeuft = true; C.protokoll = [];
    P.nr = 0; P.satz = 0; P.spielt = false;
    $('kacheln').textContent = '';
    $('verlauf').textContent = '';
    $('protokoll').textContent = '';
    $('fazit').hidden = true;
    $('fazit').textContent = '';
    duKachel = null;
    untertitel(null, 'Gleich geht\'s los …');
    $('start').hidden = true;
    $('raum').hidden = false;
    protokollZeigen();
  }

  function kachelFuer(t) {
    var k = C.teilnehmer[t.gehirn];
    if (k) return k;
    var box = el('div', 'kachel');
    box.style.setProperty('--farbe', t.farbe);
    box.title = 'Klick: Name, Stimme und Tempo';
    box.appendChild(el('span', 'zahnrad', '⚙'));
    var av = el('div', 'avatar', kuerzel(t.name));
    var name = el('div', 'kname', t.name);
    var anb = el('div', 'kanb', '');
    var zust = el('div', 'kzust', 'hört zu');
    var balken = el('div', 'balken');
    for (var i = 0; i < 4; i++) balken.appendChild(document.createElement('i'));
    box.appendChild(av); box.appendChild(name); box.appendChild(anb); box.appendChild(balken); box.appendChild(zust);
    $('kacheln').appendChild(box);
    k = { box: box, zust: zust, nameEl: name, anbEl: anb, av: av, daten: t, denkt: false };
    box.addEventListener('click', function () {
      personOeffnen(t.gehirn, k.daten.anbieter || k.daten.name, k.daten.ton, null);
    });
    C.teilnehmer[t.gehirn] = k;
    return k;
  }
  function kachelAuffrischen(k) {
    var t = k.daten;
    k.nameEl.textContent = t.name;
    k.av.textContent = kuerzel(t.name);
    k.anbEl.textContent = t.anbieter && t.anbieter !== t.name ? t.anbieter : '';
    if (t.erstes_wort) {
      k.box.title = 'Klick: Name, Stimme und Tempo · antwortet nach ~' + t.erstes_wort.toFixed(1).replace('.', ',') + ' s';
    }
  }
  var duKachel = null;
  function duKachelBauen() {
    if (duKachel && duKachel.box.isConnected) return;
    var box = el('div', 'kachel du');
    box.appendChild(el('div', 'avatar', 'Du'));
    box.appendChild(el('div', 'kname', 'Du'));
    box.appendChild(el('div', 'kanb', ''));
    var balken = el('div', 'balken');
    for (var i = 0; i < 4; i++) balken.appendChild(document.createElement('i'));
    box.appendChild(balken);
    var zust = el('div', 'kzust', C.modus === 'still' ? 'schaust zu' : 'im Call');
    box.appendChild(zust);
    $('kacheln').appendChild(box);
    duKachel = { box: box, zust: zust };
  }

  function sprecherSetzen(gehirn, text) {
    var dran = {};
    C.queue.forEach(function (nr) { var b = C.beitraege[nr]; if (b && nr !== P.nr && b.fertig) dran[b.von] = true; });
    Object.keys(C.teilnehmer).forEach(function (g) {
      var k = C.teilnehmer[g];
      var t = k.daten;
      k.box.classList.toggle('spricht', g === gehirn);
      k.box.classList.toggle('weg', !!t.fehler);
      if (t.fehler) k.zust.textContent = 'ausgefallen';
      else if (g === gehirn) k.zust.textContent = text || 'spricht';
      else if (dran[g]) k.zust.textContent = 'ist gleich dran';
      else if (k.denkt) { k.zust.textContent = ''; k.zust.appendChild(el('span', 'punkte', 'denkt nach')); }
      else k.zust.textContent = 'hört zu';
    });
  }

  function untertitel(b, leise) {
    var u = $('untertitel');
    u.textContent = '';
    if (!b) { u.appendChild(el('span', 'leise', leise || '')); u.style.removeProperty('--farbe'); return; }
    var t = C.teilnehmer[b.von];
    if (t) u.style.setProperty('--farbe', t.daten.farbe);
    u.appendChild(el('b', null, b.name));
    u.appendChild(document.createTextNode(b.text || ''));
    u.scrollTop = u.scrollHeight;
  }

  function verlaufZeile(b) {
    var v = $('verlauf');
    var unten = v.scrollHeight - v.scrollTop - v.clientHeight < 40;
    var cls = 'msg' + (b.art === 'system' ? ' system' : '') + (b.art === 'fehler' ? ' system fehler' : '')
      + (b.art === 'unterbrochen' ? ' unterbrochen' : '');
    var z = C.gezeigt[b.nr];
    if (!z) {
      z = el('div', cls);
      z.dataset.nr = b.nr;
      // der Reihe nach einsortieren (auf Vorrat geschriebene Beitraege erscheinen erst, wenn sie dran sind)
      var danach = null;
      Array.prototype.some.call(v.children, function (c) { if (+c.dataset.nr > b.nr) { danach = c; return true; } return false; });
      v.insertBefore(z, danach);
      C.gezeigt[b.nr] = z;
    }
    z.className = cls;
    z.textContent = '';
    var t = C.teilnehmer[b.von];
    if (t) z.style.setProperty('--farbe', t.daten.farbe);
    else if (b.von === 'mensch') z.style.setProperty('--farbe', '#8a93a3');
    if (b.art !== 'system' && b.art !== 'fehler') z.appendChild(el('span', 'von', b.art === 'fazit' ? b.name + ' – Fazit' : b.name));
    var text = b.text;
    if (b.art === 'fazit') text = String(text || '').replace(/^#+\s*/gm, '').replace(/\*\*/g, '');
    if (C.modus === 'still' && (b.art === 'rede' || b.art === 'unterbrochen')) text = '(spricht – im stillen Modus nicht sichtbar)';
    z.appendChild(document.createTextNode(text || ''));
    if (unten) v.scrollTop = v.scrollHeight;
  }

  // -- Protokoll --------------------------------------------------------------------------------
  var ART_TITEL = { abmachung: 'Abmachung', ergebnis: 'Ergebnis', aufgabe: 'Aufgabe', offen: 'Offen' };
  function protokollZeigen() {
    var box = $('protokoll');
    box.textContent = '';
    $('p-anzahl').textContent = String(C.protokoll.length);
    if (!C.protokoll.length) {
      box.appendChild(el('div', 'p-leer', 'Noch nichts festgehalten. Schreib unten eine Abmachung, sag im Call „halte fest: …“ – '
        + 'oder die Gehirne halten Einigungen selbst fest. Mit Tagesordnung schreibt die Moderatorin nach jedem Punkt das Ergebnis hinein.'));
      return;
    }
    C.protokoll.forEach(function (p) {
      var z = el('div', 'p-eintrag');
      z.appendChild(el('span', 'p-art ' + p.art, ART_TITEL[p.art] || p.art));
      var t = el('div', 'p-text', p.text);
      if (p.von) t.appendChild(el('span', 'p-von', p.von));
      z.appendChild(t);
      var weg = el('button', 'p-weg', '✕');
      weg.type = 'button';
      weg.title = 'Aus dem Protokoll nehmen';
      weg.addEventListener('click', async function () {
        if (!C.id) return;
        await post('/api/call', { aktion: 'protokoll_weg', id: C.id, pid: p.id });
        abfragen();
      });
      z.appendChild(weg);
      box.appendChild(z);
    });
  }
  function protokollText() {
    return 'Protokoll – Gehirne-Call\n' + C.protokoll.map(function (p) {
      return '- ' + (ART_TITEL[p.art] || p.art) + ': ' + p.text + (p.von ? ' (' + p.von + ')' : '');
    }).join('\n');
  }
  function reiterWaehlen(r) {
    C.reiter = r;
    $('r-mitschrift').classList.toggle('an', r === 'mitschrift');
    $('r-protokoll').classList.toggle('an', r === 'protokoll');
    $('verlauf').hidden = r !== 'mitschrift';
    $('protokoll').hidden = r !== 'protokoll';
    $('p-neu').hidden = r !== 'protokoll';
  }
  $('r-mitschrift').addEventListener('click', function () { reiterWaehlen('mitschrift'); });
  $('r-protokoll').addEventListener('click', function () { reiterWaehlen('protokoll'); });
  $('p-los').addEventListener('click', async function () {
    var text = $('p-text').value.trim();
    if (!text || !C.id) return;
    var r = await post('/api/call', { aktion: 'festhalten', id: C.id, text: text, art: $('p-art').value });
    if (r.ok) { $('p-text').value = ''; abfragen(); }
  });
  $('p-text').addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); $('p-los').click(); } });
  $('p-kopieren').addEventListener('click', async function () {
    try { await navigator.clipboard.writeText(protokollText()); $('p-kopieren').textContent = 'Kopiert ✓'; }
    catch (e) { $('p-kopieren').textContent = 'Kopieren ging nicht'; }
    setTimeout(function () { $('p-kopieren').textContent = 'Protokoll kopieren'; }, 1800);
  });

  // -- Fazit (kleines Markdown: Ueberschriften, Listen, **fett**) -------------------------------
  function zeileMitFett(ziel, text) {
    String(text).split(/(\*\*[^*]+\*\*)/).forEach(function (teil) {
      if (/^\*\*[^*]+\*\*$/.test(teil)) ziel.appendChild(el('strong', null, teil.slice(2, -2)));
      else if (teil) ziel.appendChild(document.createTextNode(teil.replace(/[*_`]/g, '')));
    });
  }
  function fazitZeigen(b) {
    var f = $('fazit');
    f.textContent = '';
    f.appendChild(el('h3', null, 'Ergebnis des Calls'));
    var liste = null;
    String(b.text || '').split('\n').forEach(function (zeile) {
      var z = zeile.trim();
      if (!z) { liste = null; return; }
      var m = z.match(/^([-*•]|\d+[.)])\s+(.*)$/);
      if (m) {
        if (!liste) { liste = el('ul'); f.appendChild(liste); }
        var li = el('li'); zeileMitFett(li, m[2]); liste.appendChild(li);
        return;
      }
      liste = null;
      var p = el('p');
      if (/^#{1,6}\s/.test(z)) { p.appendChild(el('strong', null, z.replace(/^#+\s*/, '').replace(/[*_`]/g, ''))); }
      else zeileMitFett(p, z);
      f.appendChild(p);
    });
    var kn = el('div', 'knoepfe');
    var vor = el('button', 'btn sek', 'Fazit vorlesen');
    vor.type = 'button';
    vor.addEventListener('click', function () {
      stopAudio();
      tonEntsperren();
      var t = C.teilnehmer[b.von] ? C.teilnehmer[b.von].daten : null;
      var s = saetze({ text: String(b.text || '').replace(/[#*_`>|]/g, ' '), fertig: true }).liste;
      var i = 0;
      (function weiter() { if (i < s.length) satzSprechen(b, s[i++], t, weiter, function () {}); })();
    });
    var prot = el('button', 'btn sek', 'Protokoll ansehen');
    prot.type = 'button';
    prot.addEventListener('click', function () { $('seite').hidden = false; reiterWaehlen('protokoll'); });
    var neu = el('button', 'btn', 'Neuer Call');
    neu.type = 'button';
    neu.addEventListener('click', function () { stopAudio(); ladenStart(); });
    kn.appendChild(vor); kn.appendChild(prot); kn.appendChild(neu);
    f.appendChild(kn);
    f.hidden = false;
  }

  // -- Ton ----------------------------------------------------------------------------------------
  var audioCtx = null, audioEl = null, vorrat = {};
  function tonEntsperren() {
    try {
      if (!audioCtx) audioCtx = new (window.AudioContext || window.webkitAudioContext)();
      if (audioCtx.state === 'suspended') audioCtx.resume();
    } catch (e) { audioCtx = null; }
  }
  function stopAudio() {
    try { if (audioEl) { audioEl.onended = null; audioEl.onerror = null; audioEl.pause(); } } catch (e) { /* egal */ }
    audioEl = null;
    try { if (window.speechSynthesis) window.speechSynthesis.cancel(); } catch (e) { /* egal */ }
    P.spielt = false;
  }
  var winStimmen = [];
  function stimmenLaden() {
    try {
      var alle = window.speechSynthesis ? window.speechSynthesis.getVoices() : [];
      // Deutsch zuerst, dann Englisch - die vielen anderen Sprachen (oft >300 Stimmen) wuerden die Auswahl sprengen
      var de = alle.filter(function (v) { return /^de/i.test(v.lang); });
      winStimmen = de.concat(alle.filter(function (v) { return /^en/i.test(v.lang); }));
    } catch (e) { winStimmen = []; }
  }
  if (window.speechSynthesis) {
    stimmenLaden();
    window.speechSynthesis.onvoiceschanged = stimmenLaden;
  }
  function deStimmen() { return winStimmen.filter(function (v) { return /^de/i.test(v.lang); }); }

  /** Welche Stimme spricht fuer dieses Gehirn? -> {art: 'nova'|'win', id, tempo, ton} */
  function stimmeFuer(t) {
    var pe = t ? person(t.gehirn) : {};
    var tempo = +pe.tempo || 1.0;
    var ton = pe.ton != null ? +pe.ton : (t ? +t.ton || 1.0 : 1.0);
    var wahl = pe.stimme || 'auto';
    if (wahl.indexOf('nova:') === 0) return { art: 'nova', id: wahl.slice(5), tempo: tempo, ton: ton };
    if (wahl.indexOf('win:') === 0) return { art: 'win', id: wahl.slice(4), tempo: tempo, ton: ton };
    var novaDa = C.novaStimmen.some(function (s) { return s.da; });
    if (C.stimmen === 'windows' || (C.stimmen !== 'nova' && !novaDa) || C.novaStimmeFehlt) {
      var de = deStimmen();
      var v = de.length ? de[(t ? t.stimme_nr : 0) % de.length] : null;
      return { art: 'win', id: v ? v.name : '', tempo: tempo, ton: ton };
    }
    return { art: 'nova', id: '', tempo: tempo, ton: ton };
  }

  function novaUrl(b, satz, st) {
    return '/api/call/ton?id=' + encodeURIComponent(C.id) + '&nr=' + b.nr + '&text=' + encodeURIComponent(satz)
      + '&stimme=' + encodeURIComponent(st.id) + '&ton=' + st.ton.toFixed(2) + '&t=' + encodeURIComponent(TOKEN);
  }
  function vorladen(b, satz, t) {
    var st = stimmeFuer(t);
    if (st.art !== 'nova' || !satz) return;
    var url = novaUrl(b, satz, st);
    if (vorrat[url]) return;
    var a = new Audio();
    a.preload = 'auto';
    a.src = url;
    vorrat[url] = a;
    var schluessel = Object.keys(vorrat);
    if (schluessel.length > 12) delete vorrat[schluessel[0]];
  }

  function windowsSprechen(satz, st, fertig) {
    if (!window.speechSynthesis) { fertig(); return; }
    var u = new SpeechSynthesisUtterance(String(satz || '').replace(/[#*_`>|]/g, ' '));
    u.lang = 'de-DE';
    var v = winStimmen.filter(function (x) { return x.name === st.id; })[0] || deStimmen()[0];
    if (v) u.voice = v;
    u.pitch = Math.max(0.2, Math.min(2, 1 + (st.ton - 1) * 2.2));
    u.rate = Math.max(0.5, Math.min(2.5, st.tempo * 1.05));
    var ende = false;
    function fertigEinmal() { if (!ende) { ende = true; fertig(); } }
    u.onend = fertigEinmal;
    u.onerror = fertigEinmal;
    window.speechSynthesis.speak(u);
    setTimeout(fertigEinmal, 2500 + String(satz || '').length * 95 / Math.max(0.5, st.tempo));   // Sicherheitsnetz
  }

  /** Einen Satz sprechen. fertig() danach; gesperrt() wenn das Fenster noch keinen Ton darf (kein Klick). */
  function satzSprechen(b, satz, t, fertig, gesperrt) {
    var st = stimmeFuer(t);
    if (st.art === 'win') { windowsSprechen(satz, st, fertig); return; }
    var url = novaUrl(b, satz, st);
    var a = vorrat[url] || new Audio(url);
    delete vorrat[url];
    // Die Lage kommt vom Server ueber die Abspielrate (macht auch schneller) - hier aufs gewuenschte Tempo
    // ausgleichen, ohne die Lage zu veraendern (preservesPitch).
    a.preservesPitch = true;
    a.playbackRate = Math.max(0.5, Math.min(3, st.tempo / Math.max(0.6, st.ton)));
    var ende = false;
    function fertigEinmal() { if (!ende) { ende = true; if (audioEl === a) audioEl = null; fertig(); } }
    a.onended = fertigEinmal;
    a.onerror = function () {
      if (ende) return;
      ende = true;
      if (C.stimmen === 'auto' && !person(t ? t.gehirn : '').stimme) C.novaStimmeFehlt = true;
      windowsSprechen(satz, { art: 'win', id: '', tempo: st.tempo, ton: st.ton }, fertig);
    };
    audioEl = a;
    var p = a.play();
    if (p && p.catch) {
      p.catch(function (e) {
        if (ende) return;
        if (e && e.name === 'NotAllowedError') { ende = true; audioEl = null; gesperrt(); }
      });
    }
  }

  function gehoertMelden(nr) {
    if (nr <= C.gehoertBis) return;
    C.gehoertBis = nr;
    post('/api/call', { aktion: 'gehoert', id: C.id, nr: nr });
  }

  function beitretenZeigen() {
    var u = $('untertitel');
    if (u.querySelector('.beitreten')) return;
    u.textContent = '';
    u.appendChild(el('span', 'leise', 'Ein Call läuft. '));
    var b = el('button', 'btn beitreten', 'Beitreten (mit Ton)');
    b.type = 'button';
    b.addEventListener('click', function () {
      C.beigetreten = true;
      tonEntsperren();
      if (laden('nova-call-frei', false)) freiAn();
      untertitel(null, 'Du bist im Call.');
      naechsterTon();
    });
    u.appendChild(b);
  }

  /** Spielt die Warteschlange Satz fuer Satz ab - der erste Satz laeuft schon, waehrend das Gehirn weiterschreibt. */
  function naechsterTon() {
    if (P.spielt) return;
    while (C.queue.length) {
      var nr = C.queue[0];
      var b = C.beitraege[nr];
      if (!b || (b.art !== 'rede' && b.art !== 'unterbrochen')) { C.queue.shift(); continue; }
      if (!C.beigetreten) { beitretenZeigen(); return; }
      var t = C.teilnehmer[b.von] ? C.teilnehmer[b.von].daten : null;
      var s = saetze(b);
      if (P.nr !== nr) {
        P.nr = nr; P.satz = 0;
        verlaufZeile(b);
        sprecherSetzen(b.von);
      }
      if (b.art === 'unterbrochen' && P.satz >= s.fertig) {   // abgebrochen: nichts mehr nachsprechen
        C.queue.shift(); P.nr = 0; continue;
      }
      if (P.satz < s.fertig) {
        var satz = s.liste[P.satz];
        var meinNr = nr, meinSatz = P.satz;
        P.spielt = true;
        untertitel(b);
        verlaufZeile(b);
        if (P.satz + 1 < s.fertig) vorladen(b, s.liste[P.satz + 1], t);
        else if (C.queue[1] && C.beitraege[C.queue[1]]) {       // naechster Sprecher: ersten Satz schon holen
          var nb = C.beitraege[C.queue[1]];
          var ns = saetze(nb);
          if (ns.fertig) vorladen(nb, ns.liste[0], C.teilnehmer[nb.von] ? C.teilnehmer[nb.von].daten : null);
        }
        satzSprechen(b, satz, t, function () {
          if (P.nr !== meinNr || P.satz !== meinSatz) return;
          P.spielt = false;
          P.satz += 1;
          naechsterTon();
        }, function () {
          P.spielt = false;
          C.beigetreten = false;
          sprecherSetzen('');
          beitretenZeigen();
        });
        return;
      }
      if (b.fertig) {          // alle Saetze gesprochen
        C.queue.shift();
        gehoertMelden(nr);
        P.nr = 0;
        sprecherSetzen('');
        continue;
      }
      return;                  // auf weitere Saetze warten
    }
  }

  function ueberspringen() {
    // Der Mensch redet: aktueller Sprecher verstummt, alles Wartende gilt als gehoert (steht in der Mitschrift)
    var bis = 0;
    C.queue.forEach(function (nr) {
      var b = C.beitraege[nr];
      if (!b) return;
      b._still = true;
      if (b.fertig && nr > bis) bis = nr;
      verlaufZeile(b);
    });
    C.queue = [];
    stopAudio();
    P.nr = 0;
    sprecherSetzen('');
    if (bis) gehoertMelden(bis);
  }

  // -- Abfrage ----------------------------------------------------------------------------------
  function tonAn() { return C.ton && C.stimmen !== 'aus' && C.modus === 'offen'; }

  function einarbeiten(z) {
    C.modus = z.modus || C.modus;
    C.ton = !!z.ton;
    if (z.nova_stimmen) C.novaStimmen = z.nova_stimmen;
    C.hoeren = !!z.hoeren;
    $('moduspille').hidden = false;
    $('moduspille').textContent = C.modus === 'still' ? 'still – nur das Ergebnis' : 'offen – du kannst mitreden';
    $('live').hidden = !z.laeuft;
    $('live').classList.toggle('live', !!z.laeuft);
    $('dauer').hidden = false;
    $('dauer').textContent = zeit(z.dauer);
    var punkte = z.punkte || [];
    $('punktpille').hidden = !(punkte.length && z.punkt_nr);
    if (punkte.length && z.punkt_nr) $('punktpille').textContent = 'Punkt ' + z.punkt_nr + '/' + punkte.length + ': ' + punkte[z.punkt_nr - 1];
    $('status').textContent = z.beendet ? 'Call beendet' :
      (z.zustand || '') + (z.runden ? ' · Runde ' + Math.min(z.runde, z.runden) + '/' + z.runden : '');
    $('ton').textContent = tonAn() ? '🔊' : '🔈';
    $('ton').classList.toggle('aus', !tonAn());
    (z.teilnehmer || []).forEach(function (t) { var k = kachelFuer(t); k.daten = t; kachelAuffrischen(k); });
    duKachelBauen();
    var anzahl = $('kacheln').children.length;
    var spalten = anzahl <= 3 ? anzahl : (anzahl === 4 ? 2 : (anzahl <= 6 ? 3 : 4));
    $('kacheln').style.gridTemplateColumns = 'repeat(' + Math.max(1, spalten) + ', minmax(0, 1fr))';
    Object.keys(C.teilnehmer).forEach(function (g) { C.teilnehmer[g].denkt = false; });
    (z.beitraege || []).forEach(function (b) {
      var alt = C.beitraege[b.nr];
      if (alt && alt._still) b._still = true;
      C.beitraege[b.nr] = b;
      if (b.fertig && b.nr === C.fertigBis + 1) {
        while (C.beitraege[C.fertigBis + 1] && C.beitraege[C.fertigBis + 1].fertig) C.fertigBis++;
      }
      var istRede = b.art === 'rede' || b.art === 'unterbrochen';
      if (istRede && tonAn() && !b._still) {
        if (!alt && b.nr > C.gehoertBis && C.queue.indexOf(b.nr) < 0) {
          C.queue.push(b.nr);
          C.queue.sort(function (a, c) { return a - c; });
        }
        if (!b.fertig && C.teilnehmer[b.von] && P.nr !== b.nr) C.teilnehmer[b.von].denkt = true;
        if (P.nr === b.nr) { untertitel(b); verlaufZeile(b); }
        return;
      }
      verlaufZeile(b);
      if (istRede && C.modus !== 'still') untertitel(b);
      if (b.art === 'fazit' && !C.fazitGezeigt) { C.fazitGezeigt = true; fazitZeigen(b); }
    });
    var neuProt = JSON.stringify(z.protokoll || []);
    if (neuProt !== JSON.stringify(C.protokoll)) { C.protokoll = z.protokoll || []; protokollZeigen(); }
    if (tonAn()) naechsterTon();
    if (!P.nr) {
      if (!tonAn() && z.sprecher) sprecherSetzen(z.sprecher, C.modus === 'still' ? 'spricht (still)' : 'spricht');
      else sprecherSetzen('');
    }
    if (z.zustand === 'wartet auf dich' && C.beigetreten && !P.spielt && !C.queue.length && !aufnahme.laeuft) {
      untertitel(null, 'Die Gehirne warten auf dich – sag etwas, oder „Fazit“.');
    }
    C.laeuft = !!z.laeuft;
    C.beendet = !!z.beendet;
    ['mikro', 'eingabe', 'senden', 'fazitbtn', 'auflegen'].forEach(function (i) { $(i).disabled = C.beendet; });
    if (C.beendet && !P.spielt && !C.queue.length) {
      untertitel(null, C.fazitGezeigt ? 'Der Call ist beendet – das Ergebnis steht oben, das Protokoll rechts.' : 'Der Call ist beendet.');
      freiAus(true);
    }
  }

  async function abfragen() {
    clearTimeout(C.timer);
    var z = await getJson('/api/call?seit=' + C.fertigBis);
    if (z && z.ok && z.id) {
      if (z.id !== C.id) neuerCall(z.id);
      einarbeiten(z);
    }
    var warte = C.beendet ? 0 : (C.laeuft ? 300 : 1500);
    if (warte) C.timer = setTimeout(abfragen, warte);
  }

  async function ladenStart() {
    clearTimeout(C.timer);
    var z = await getJson('/api/call');
    if (z && z.ok && z.id && z.laeuft) { neuerCall(z.id); einarbeiten(z); abfragen(); return; }
    C.id = '';
    startZeigen(z);
  }

  // -- Mitreden -----------------------------------------------------------------------------------
  async function sagen(text) {
    text = String(text || '').trim();
    if (!text || !C.id) return;
    if (!C.beigetreten) { C.beigetreten = true; tonEntsperren(); }   // wer redet, ist im Call
    ueberspringen();
    var r = await post('/api/call', { aktion: 'sagen', id: C.id, text: text });
    if (!r.ok) { untertitel(null, r.error || 'Das kam nicht an.'); return; }
    if (duKachel) duKachel.zust.textContent = '„' + (text.length > 40 ? text.slice(0, 40) + '…' : text) + '“';
    abfragen();
  }
  $('senden').addEventListener('click', function () { var t = $('eingabe').value; $('eingabe').value = ''; sagen(t); });
  $('eingabe').addEventListener('keydown', function (e) {
    if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); $('senden').click(); }
  });

  // -- Mikrofon im Fenster: Freisprechen (Dazwischenreden) + Knopf ---------------------------------
  var aufnahme = { strom: null, quelle: null, prozessor: null, laeuft: false, frei: false, stuecke: [], vorlauf: [],
                   rate: 48000, laut: 0, still: 0, start: 0, boden: 0.01, manuell: false };

  async function mikroOeffnen() {
    if (aufnahme.strom) return true;
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) return false;
    tonEntsperren();
    if (!audioCtx) return false;
    try {
      aufnahme.strom = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true,
                                                                            autoGainControl: true, channelCount: 1 } });
    } catch (e) {
      aufnahme.strom = null;
      return false;
    }
    aufnahme.rate = audioCtx.sampleRate;
    aufnahme.quelle = audioCtx.createMediaStreamSource(aufnahme.strom);
    aufnahme.prozessor = audioCtx.createScriptProcessor(2048, 1, 1);
    aufnahme.quelle.connect(aufnahme.prozessor);
    var stumm = audioCtx.createGain();
    stumm.gain.value = 0;
    aufnahme.prozessor.connect(stumm);
    stumm.connect(audioCtx.destination);
    aufnahme.prozessor.onaudioprocess = horchen;
    return true;
  }
  function mikroZu() {
    try { if (aufnahme.prozessor) { aufnahme.prozessor.onaudioprocess = null; aufnahme.prozessor.disconnect(); } } catch (e) { /* egal */ }
    try { if (aufnahme.quelle) aufnahme.quelle.disconnect(); } catch (e) { /* egal */ }
    try { if (aufnahme.strom) aufnahme.strom.getTracks().forEach(function (t) { t.stop(); }); } catch (e) { /* egal */ }
    aufnahme.strom = aufnahme.quelle = aufnahme.prozessor = null;
    aufnahme.laeuft = false;
    $('pegel').style.width = '0';
  }

  /** Pegel-Erkennung: ueber dem Grundrauschen = du redest. Waehrend die Gehirne sprechen, braucht es mehr (Echo). */
  function horchen(ev) {
    var d = ev.inputBuffer.getChannelData(0);
    var summe = 0;
    for (var i = 0; i < d.length; i++) summe += d[i] * d[i];
    var rms = Math.sqrt(summe / d.length);
    var ms = 1000 * d.length / aufnahme.rate;
    $('pegel').style.width = Math.min(100, Math.round(rms * 900)) + '%';
    if (aufnahme.laeuft) {
      aufnahme.stuecke.push(new Float32Array(d));
      var schwelle = Math.max(aufnahme.boden * 2.2, 0.012);
      if (rms > schwelle) aufnahme.still = 0; else aufnahme.still += ms;
      var dauer = Date.now() - aufnahme.start;
      if (!aufnahme.manuell && ((aufnahme.still > 700 && dauer > 600) || dauer > 15000)) aufnahmeFertig();
      return;
    }
    aufnahme.vorlauf.push(new Float32Array(d));
    if (aufnahme.vorlauf.length > 6) aufnahme.vorlauf.shift();
    if (!aufnahme.frei || C.beendet || !C.id) return;
    var spricht = P.spielt || (window.speechSynthesis && window.speechSynthesis.speaking);
    var start = Math.max(aufnahme.boden * (spricht ? 5 : 3), spricht ? 0.05 : 0.02);
    if (rms > start) {
      aufnahme.laut += ms;
      if (aufnahme.laut >= 180) aufnahmeStarten(false);
    } else {
      aufnahme.laut = 0;
      aufnahme.boden = aufnahme.boden * 0.97 + rms * 0.03;     // Grundrauschen langsam mitlernen
    }
  }

  function aufnahmeStarten(manuell) {
    aufnahme.laeuft = true;
    aufnahme.manuell = manuell;
    aufnahme.stuecke = aufnahme.vorlauf.slice();      // die ersten Silben nicht verlieren
    aufnahme.vorlauf = [];
    aufnahme.still = 0;
    aufnahme.laut = 0;
    aufnahme.start = Date.now();
    if (!C.beigetreten) { C.beigetreten = true; tonEntsperren(); }
    ueberspringen();                                    // Sprecher verstummt sofort
    if (C.id) post('/api/call', { aktion: 'redet', id: C.id });   // Server bricht den laufenden Beitrag ab
    $('mikro').classList.add('an');
    if (duKachel) { duKachel.box.classList.add('aufnahme', 'spricht'); duKachel.zust.textContent = 'du sprichst …'; }
    untertitel(null, manuell ? 'Ich höre dir zu … (nochmal 🎤 klicken zum Senden)' : 'Ich höre dir zu …');
  }

  function wavBauen(stuecke, von) {
    var nach = 16000;
    var laenge = 0;
    stuecke.forEach(function (s) { laenge += s.length; });
    var alle = new Float32Array(laenge);
    var o = 0;
    stuecke.forEach(function (s) { alle.set(s, o); o += s.length; });
    var n = Math.floor(laenge * nach / von);
    var puffer = new ArrayBuffer(44 + n * 2);
    var v = new DataView(puffer);
    function txt(p, s) { for (var i = 0; i < s.length; i++) v.setUint8(p + i, s.charCodeAt(i)); }
    txt(0, 'RIFF'); v.setUint32(4, 36 + n * 2, true); txt(8, 'WAVE'); txt(12, 'fmt ');
    v.setUint32(16, 16, true); v.setUint16(20, 1, true); v.setUint16(22, 1, true); v.setUint32(24, nach, true);
    v.setUint32(28, nach * 2, true); v.setUint16(32, 2, true); v.setUint16(34, 16, true); txt(36, 'data'); v.setUint32(40, n * 2, true);
    for (var i = 0; i < n; i++) {
      var x = alle[Math.min(laenge - 1, Math.floor(i * von / nach))];
      x = Math.max(-1, Math.min(1, x));
      v.setInt16(44 + i * 2, x < 0 ? x * 0x8000 : x * 0x7fff, true);
    }
    var bytes = new Uint8Array(puffer);
    var bin = '';
    for (var j = 0; j < bytes.length; j += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(j, j + 0x8000));
    return btoa(bin);
  }

  async function aufnahmeFertig() {
    if (!aufnahme.laeuft) return;
    aufnahme.laeuft = false;
    $('mikro').classList.remove('an');
    if (duKachel) { duKachel.box.classList.remove('aufnahme', 'spricht'); duKachel.zust.textContent = 'verstehe …'; }
    var stuecke = aufnahme.stuecke;
    aufnahme.stuecke = [];
    if (!aufnahme.frei) mikroZu();
    if (!C.id) return;
    untertitel(null, 'Verstehe …');
    var r = await post('/api/call', { aktion: 'hoeren', id: C.id, wav: wavBauen(stuecke, aufnahme.rate) });
    if (r.ok && r.text) {
      if (duKachel) duKachel.zust.textContent = '„' + (r.text.length > 40 ? r.text.slice(0, 40) + '…' : r.text) + '“';
      untertitel(null, 'Du: ' + r.text);
    } else {
      if (duKachel) duKachel.zust.textContent = 'im Call';
      untertitel(null, r.error || 'Nichts verstanden – sprich einfach nochmal.');
    }
    abfragen();
  }

  function freiAus(ohneSpeichern) {
    if (!aufnahme.frei) return;
    aufnahme.frei = false;
    $('frei').classList.remove('an');
    if (!aufnahme.laeuft) mikroZu();
    if (!ohneSpeichern) sichern('nova-call-frei', false);
  }
  async function freiAn() {
    if (aufnahme.frei) return true;
    if (!C.hoeren) { untertitel(null, 'Die Spracherkennung ist hier nicht verfügbar – richte die Spracheingabe in Nova ein.'); return false; }
    if (!(await mikroOeffnen())) { untertitel(null, 'Das Mikrofon ließ sich im Fenster nicht öffnen – nutze den 🎤-Knopf.'); return false; }
    aufnahme.frei = true;
    $('frei').classList.add('an');
    sichern('nova-call-frei', true);
    post('/api/call', { aktion: 'vorbereiten' });   // Spracherkennung schon laden
    return true;
  }
  $('frei').addEventListener('click', function () {
    if (aufnahme.frei) freiAus(false); else freiAn();
  });

  // Knopf: im Fenster aufnehmen (klicken, reden, nochmal klicken); geht das Mikro im Fenster nicht, ueber den Server.
  var serverAufnahme = false;
  $('mikro').addEventListener('click', async function () {
    if (aufnahme.laeuft) { aufnahmeFertig(); return; }
    if (serverAufnahme) {
      serverAufnahme = false;
      $('mikro').classList.remove('an');
      var s = await post('/api/voice', { action: 'stop' });
      if (s.ok && String(s.text || '').trim()) sagen(s.text);
      else untertitel(null, (s && s.error) || 'Ich habe nichts verstanden – versuch es noch einmal.');
      return;
    }
    if (C.hoeren && await mikroOeffnen()) { aufnahmeStarten(true); return; }
    ueberspringen();
    if (C.id) post('/api/call', { aktion: 'redet', id: C.id });
    var r = await post('/api/voice', { action: 'start' });
    if (!r.ok) { untertitel(null, r.error || 'Das Mikrofon ging nicht – richte die Spracheingabe in Nova ein.'); return; }
    serverAufnahme = true;
    $('mikro').classList.add('an');
    untertitel(null, 'Ich höre dir zu … (nochmal klicken zum Senden)');
  });

  $('ton').addEventListener('click', function () {
    if (C.modus === 'still') return;
    var an = !tonAn();
    if (an && C.stimmen === 'aus') C.stimmen = 'auto';
    C.ton = an;
    if (!an) ueberspringen(); else { tonEntsperren(); C.beigetreten = true; }
    post('/api/call', { aktion: 'ton', id: C.id, an: an });
    $('ton').textContent = an ? '🔊' : '🔈';
    $('ton').classList.toggle('aus', !an);
  });
  $('seitebtn').addEventListener('click', function () { $('seite').hidden = !$('seite').hidden; });
  $('fazitbtn').addEventListener('click', function () {
    if (!C.id) return;
    post('/api/call', { aktion: 'fazit', id: C.id });
    untertitel(null, 'Die Gehirne fassen zusammen …');
  });
  $('auflegen').addEventListener('click', function () {
    if (!C.id) return;
    ueberspringen();
    freiAus(true);
    post('/api/call', { aktion: 'auflegen', id: C.id });
  });
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && $('person').hidden && P.spielt) ueberspringen();
  });

  // -- Einstellungen je Gehirn (Name, Stimme, Tempo, Stimmlage) -----------------------------------
  var pe = { gehirn: '', standardTon: 1.0, nachher: null };
  function personOeffnen(gehirn, anbieter, standardTon, nachher) {
    pe.gehirn = gehirn; pe.standardTon = +standardTon || 1.0; pe.nachher = nachher;
    var p = person(gehirn);
    var laufend = C.teilnehmer[gehirn] ? C.teilnehmer[gehirn].daten : null;
    $('pe-titel').textContent = 'Einstellungen: ' + ((laufend && laufend.name) || p.name || anbieter);
    $('pe-anbieter').textContent = 'Gehirn: ' + anbieter;
    $('pe-name').value = p.name || (laufend && laufend.name !== anbieter ? laufend.name : '');
    $('pe-name').placeholder = anbieter;
    var sel = $('pe-stimme');
    sel.textContent = '';
    function opt(wert, text) { var o = el('option', null, text); o.value = wert; sel.appendChild(o); }
    opt('auto', 'Automatisch');
    C.novaStimmen.forEach(function (s) { if (s.da) opt('nova:' + s.id, 'Nova: ' + s.titel); });
    stimmenLaden();
    winStimmen.forEach(function (v) { opt('win:' + v.name, 'Windows: ' + v.name.replace(/^Microsoft\s+/, '')); });
    sel.value = p.stimme || 'auto';
    if (!sel.value) sel.value = 'auto';
    $('pe-tempo').value = String(+p.tempo || 1.0);
    $('pe-ton').value = String(p.ton != null ? +p.ton : pe.standardTon);
    reglerText();
    $('person').hidden = false;
    $('pe-name').focus();
  }
  function reglerText() {
    $('pe-tempo-w').textContent = (+$('pe-tempo').value).toFixed(2).replace('.', ',') + '×';
    $('pe-ton-w').textContent = (+$('pe-ton').value).toFixed(2).replace('.', ',');
  }
  $('pe-tempo').addEventListener('input', reglerText);
  $('pe-ton').addEventListener('input', reglerText);
  function personWerte() {
    return { name: $('pe-name').value.trim().slice(0, 24), stimme: $('pe-stimme').value === 'auto' ? '' : $('pe-stimme').value,
             tempo: +$('pe-tempo').value, ton: +$('pe-ton').value };
  }
  $('pe-probe').addEventListener('click', function () {
    tonEntsperren();
    stopAudio();
    var w = personWerte();
    var name = w.name || $('pe-name').placeholder;
    var st = w.stimme.indexOf('nova:') === 0 ? { art: 'nova', id: w.stimme.slice(5) }
      : (w.stimme.indexOf('win:') === 0 ? { art: 'win', id: w.stimme.slice(4) } : null);
    if (!st) {   // Automatisch: so, wie es im Call klingen wird
      var alt = personen[pe.gehirn];
      personen[pe.gehirn] = w;
      st = stimmeFuer({ gehirn: pe.gehirn, stimme_nr: 0, ton: w.ton });
      if (alt) personen[pe.gehirn] = alt; else delete personen[pe.gehirn];
    }
    st.tempo = w.tempo; st.ton = w.ton;
    if (st.art === 'win') { windowsSprechen('Hallo, ich bin ' + name + '. So klinge ich im Call.', st, function () {}); return; }
    var a = new Audio('/api/call/probe?stimme=' + encodeURIComponent(st.id) + '&ton=' + w.ton.toFixed(2) + '&t=' + encodeURIComponent(TOKEN));
    a.preservesPitch = true;
    a.playbackRate = Math.max(0.5, Math.min(3, w.tempo / Math.max(0.6, w.ton)));
    a.onerror = function () { windowsSprechen('Hallo, ich bin ' + name + '.', { id: '', tempo: w.tempo, ton: w.ton }, function () {}); };
    audioEl = a;
    var p = a.play();
    if (p && p.catch) p.catch(function () {});
  });
  $('pe-zurueck').addEventListener('click', function () {
    $('pe-name').value = '';
    $('pe-stimme').value = 'auto';
    $('pe-tempo').value = '1';
    $('pe-ton').value = String(pe.standardTon);
    reglerText();
  });
  function personZu() { $('person').hidden = true; stopAudio(); naechsterTon(); }
  $('pe-ok').addEventListener('click', async function () {
    var w = personWerte();
    var vorher = person(pe.gehirn);
    personen[pe.gehirn] = w;
    if (!w.name && !w.stimme && w.tempo === 1 && Math.abs(w.ton - pe.standardTon) < 0.005) delete personen[pe.gehirn];
    sichern(SPEICHER, personen);
    if (C.id && !C.beendet && C.teilnehmer[pe.gehirn] && (w.name || '') !== (vorher.name || '')) {
      var r = await post('/api/call', { aktion: 'umbenennen', id: C.id, gehirn: pe.gehirn, name: w.name });
      if (!r.ok) { $('pe-titel').textContent = r.error || 'Umbenennen ging nicht.'; return; }
      abfragen();
    }
    var nachher = pe.nachher;
    personZu();
    if (nachher) nachher();
  });
  $('person').addEventListener('click', function (e) { if (e.target === $('person')) personZu(); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !$('person').hidden) personZu(); });

  reiterWaehlen('mitschrift');
  ladenStart();
})();
