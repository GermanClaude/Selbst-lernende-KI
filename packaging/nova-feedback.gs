/**
 * Nova Feedback - kleines Google-Apps-Skript, das Feedback aus der App per E-Mail an dich schickt
 * und die Sterne-Bewertungen sammelt (Durchschnitt + oeffentliche Rezensionen).
 *
 * Einrichtung: siehe docs/FEEDBACK_EINRICHTEN.md
 * Wichtig: Im oeffentlichen Repo steht KEINE E-Mail-Adresse. Ohne EMPFAENGER schickt das Skript
 * die Mail an das Google-Konto, dem es gehoert ("Ausfuehren als: Ich"). Soll sie an eine andere
 * Adresse gehen, trag sie NUR in deiner Kopie bei Google unten bei EMPFAENGER ein.
 *
 * Bewertungen: Jede Rueckmeldung mit Sternen landet in der Google-Tabelle "Nova Bewertungen"
 * (legt das Skript selbst in deinem Google Drive an). Pro Installation zaehlt nur die letzte
 * Bewertung. Text und Name werden nur gezeigt, wenn die Person "oeffentlich" angekreuzt hat.
 * Eine Rezension ausblenden: in der Tabelle in der Spalte "Sichtbar" FALSE eintragen - oder bequemer:
 *   * in der Mail zu jeder oeffentlichen Rezension steht ein Loeschen-Link (nur du hast die Mail), oder
 *   * im Codegenerator, Reiter "Rezensionen" (unterschreibt mit dem privaten Schluessel - KEIN Schluessel noetig).
 * Geloescht heisst ausgeblendet (Sichtbar = FALSE) - mit "Wiederherstellen" kommt sie zurueck.
 * Oeffentlich posten darf jede Installation nur EINMAL PRO WOCHE (auch wenn die App veraendert wurde):
 * eine weitere oeffentliche Rezension innerhalb von 7 Tagen wird nur privat gespeichert.
 * Abruf (fuer App und Repo): <Web-App-URL>?aktion=bewertungen
 *
 * Nach einer Aenderung an diesem Skript: Bereitstellen -> Bereitstellungen verwalten -> Bearbeiten ->
 * Version "Neue Version" -> Bereitstellen (die Adresse bleibt gleich).
 */

var EMPFAENGER = '';   // leer = an dich selbst (das Konto, dem das Skript gehoert)

var MAX_BILDER = 5;
var MAX_BILDER_BYTES = 15 * 1024 * 1024;   // MailApp erlaubt 25 MB je Mail
var MAX_PRO_STUNDE = 30;                    // Schutz vor Spam ueber die oeffentliche Adresse
var MAX_OEFFENTLICH = 30;                   // so viele oeffentliche Rezensionen liefert der Abruf
var ARTEN = {bewertung: 'Bewertung', feedback: 'Feedback', bug: 'Fehler', idee: 'Idee'};
var TABELLE_NAME = 'Nova Bewertungen';
var SPALTEN = ['Datum', 'Sterne', 'Oeffentlich', 'Name', 'Text', 'Version', 'Kennung', 'Sichtbar', 'ID',
               'Kind', 'HW', 'Brain', 'Kontakt', 'Freigegeben'];   // ab 'Kind' neu; 'Freigegeben' = oeffentlich erst nach Pruefung sichtbar
var REZENSION_TAGE = 7;                     // eine oeffentliche Rezension pro Installation und Woche
var SIG_FENSTER_MS = 10 * 60 * 1000;        // signierte Verwaltungs-Anfragen gelten 10 Minuten

/** Geheimer Admin-Schluessel (legt das Skript selbst an, steht nur in den Skript-Eigenschaften). */
function adminSchluessel() {
  var props = PropertiesService.getScriptProperties();
  var k = props.getProperty('admin');
  if (!k) {
    k = Utilities.getUuid().replace(/-/g, '') + Utilities.getUuid().replace(/-/g, '');
    props.setProperty('admin', k);
  }
  return k;
}

function hmacHex(text) {
  return Utilities.computeHmacSha256Signature(String(text), adminSchluessel()).map(function (b) {
    return ('0' + ((b + 256) % 256).toString(16)).slice(-2);
  }).join('');
}

/** Vergleich ohne Zeitverraet (gleich lange Hex-Texte). */
function gleich(a, b) {
  a = String(a || ''); b = String(b || '');
  if (a.length !== b.length || !a.length) return false;
  var x = 0;
  for (var i = 0; i < a.length; i++) x |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return x === 0;
}

function empfaenger() {
  return /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(EMPFAENGER) ? EMPFAENGER : Session.getEffectiveUser().getEmail();
}

/** Einmal im Editor ausfuehren (oben "Ausfuehren"): erteilt die Berechtigungen, legt die
 *  Bewertungs-Tabelle an und schickt dir eine Test-Mail. Kommt sie an, funktioniert alles. */
function testMail() {
  var tabelle = blatt();
  MailApp.sendEmail({
    to: empfaenger(),
    subject: '[Nova-Feedback] Test',
    body: 'Wenn du das liest, funktioniert das Feedback-Skript. Jetzt noch als Web-App bereitstellen ' +
          '(Schritt 5 der Anleitung).\n\nDie Bewertungen sammle ich hier: ' + tabelle.getParent().getUrl() +
          '\n\nAdmin-Schluessel fuer den Codegenerator (Reiter "Rezensionen" - NICHT weitergeben):\n' +
          adminSchluessel(),
    name: 'Nova Feedback'
  });
}

function doGet(e) {
  var aktion = e && e.parameter ? String(e.parameter.aktion || '') : '';
  if (aktion === 'bewertungen') {
    return antwort(bewertungen());
  }
  if (aktion === 'loeschen' || aktion === 'wiederherstellen') {   // Link aus deiner Mail
    var id = String(e.parameter.id || '').replace(/[^a-f0-9]/g, '').slice(0, 32);
    if (!id || !gleich(e.parameter.t, hmacHex('link|' + id))) {
      return HtmlService.createHtmlOutput('<p>Link ungueltig.</p>');
    }
    var an = aktion === 'wiederherstellen';
    var ok = sichtbarSetzen(id, an);
    var zurueck = ScriptApp.getService().getUrl() + '?aktion=' + (an ? 'loeschen' : 'wiederherstellen') +
                  '&id=' + id + '&t=' + hmacHex('link|' + id);
    return HtmlService.createHtmlOutput(
      '<p style="font-family:sans-serif">' + (ok ? (an ? 'Rezension ist wieder sichtbar.' : 'Rezension geloescht ' +
      '(ausgeblendet).') : 'Rezension nicht gefunden.') + '</p>' + (ok ? '<p style="font-family:sans-serif">' +
      '<a href="' + zurueck + '" target="_top">' + (an ? 'Doch loeschen' : 'Rueckgaengig') + '</a></p>' : ''));
  }
  if (aktion === 'nachrichten') {   // App holt Entwickler-Nachrichten fuer ihr Geraet (nur bei Zustimmung)
    var kenn = String(e.parameter.kennung || '').replace(/[^A-Za-z0-9_-]/g, '').slice(0, 40);
    return antwort({ok: true, nachrichten: nachrichtenFuer(kenn)});
  }
  if (aktion === 'geraete_sperre') {   // signierte Geraete-Sperrliste (die App prueft die Unterschrift selbst)
    return antwort(geraeteSperreHolen());
  }
  if (aktion === 'name_frei') {        // Erststart: ist dieser Benutzername (als Hash) noch frei?
    return antwort(nameFrei(e.parameter.nh));
  }
  return antwort({ok: true, dienst: 'nova-feedback'});
}


// --- Entwickler-Signatur (RSA) statt Admin-Schluessel: Rezensionen verwalten geht NUR mit dem privaten
//     Schluessel des Entwicklers (Codegenerator). Hier liegt nur der oeffentliche Schluessel - damit laesst
//     sich pruefen, aber nichts faelschen. Braucht die V8-Laufzeit (Standard; sonst in appsscript.json setzen).
var PUB_E = BigInt(65537);
var PUB_N = BigInt('0xc43005df09dd2dcdb5a70ad53c6b21cc1a58307beaf5828c0c41577e0ddf1178e6b9d137e54889865772074f24afd3eb2cd26edf18af9ae194f00ff00a2bbeeab7ec87317c579875bcb97a7e4a6bade350d677fe19d0b23890a243793ffcdcecc98f3c88f1d785e7ae8697462d00b83844481683f9af1e43bed16c0b132aa425ead55d625161ae70ecda9ea2d906827d92b2ddaee22465cf121dc45ca057905f9e80be8e98bafa8f87369195a1a1df649c27c983e0e05f5df5d306cfdb29cf9d1d2f85f184631a4af14041ff81573b8eda001c3a9128564105c39ab7181ba495d2836aa46a42d6f574e5bb1476420041aba1bbd871dd837e310a7b7686dd216489e5f162b6282d5676498700f09adc55fad9c36e2f88250c7c49f343311a3bbb7dc413fb37f07c43ce86b3fbeecc9ba1687098aed777ea0e09c197584ef8b53bf171bac4c7e97ada3518ed87bf5448959dfb92c9ba9cb5b4f275142ca035a1a3b98a12d0a8de22c231683e6c40469264b58c13f59f22da92cf5e672f46aa3e0d');
var SHA256_DER = [0x30,0x31,0x30,0x0d,0x06,0x09,0x60,0x86,0x48,0x01,0x65,0x03,0x04,0x02,0x01,0x05,0x00,0x04,0x20];

function _modpow(b, e, m) {
  b = b % m;
  var r = BigInt(1);
  while (e > BigInt(0)) { if (e & BigInt(1)) r = (r * b) % m; e >>= BigInt(1); b = (b * b) % m; }
  return r;
}

function _bytesToBig(bytes) {
  var x = BigInt(0);
  for (var i = 0; i < bytes.length; i++) x = (x << BigInt(8)) | BigInt(bytes[i] & 0xff);
  return x;
}

function _bigToBytes(x, k) {
  var out = new Array(k);
  for (var i = k - 1; i >= 0; i--) { out[i] = Number(x & BigInt(0xff)); x >>= BigInt(8); }
  return out;
}

/** Prueft die RSA-PKCS#1-v1.5/SHA-256-Unterschrift des Entwicklers ueber 'message'. sigB64 = Base64. */
function rezSigOk(message, sigB64) {
  try {
    if (!sigB64) return false;
    var sig = Utilities.base64Decode(sigB64);
    var k = Math.ceil(PUB_N.toString(2).length / 8);
    if (sig.length !== k) return false;
    var em = _bigToBytes(_modpow(_bytesToBig(sig), PUB_E, PUB_N), k);
    var hash = Utilities.computeDigest(Utilities.DigestAlgorithm.SHA_256, message, Utilities.Charset.UTF_8);
    var t = SHA256_DER.slice();
    for (var h = 0; h < hash.length; h++) t.push(hash[h] & 0xff);
    var ps = k - t.length - 3;
    if (ps < 8) return false;
    var exp = [0x00, 0x01];
    for (var f = 0; f < ps; f++) exp.push(0xff);
    exp.push(0x00);
    for (var c = 0; c < t.length; c++) exp.push(t[c]);
    var diff = 0;
    for (var j = 0; j < k; j++) diff |= (em[j] & 0xff) ^ (exp[j] & 0xff);
    return diff === 0;
  } catch (err) {
    return false;
  }
}

/** Verwaltung aus dem Codegenerator: {aktion, id?, zeit, sig}. sig = RSA-Unterschrift des Entwicklers
 *  ueber 'aktion|id|zeit' (mit seinem privaten Schluessel) - kein Admin-Schluessel noetig. */
function verwaltung(d) {
  var zeit = Number(d.zeit) || 0;
  var id = String(d.id || '').replace(/[^a-f0-9]/g, '').slice(0, 32);
  if (Math.abs(Date.now() - zeit) > SIG_FENSTER_MS ||
      !rezSigOk(String(d.aktion) + '|' + id + '|' + zeit, String(d.sig || ''))) {
    return {ok: false, fehler: 'nicht_erlaubt'};
  }
  if (d.aktion === 'liste') {
    var werte = blatt().getDataRange().getValues().slice(1);
    var liste = [];
    werte.forEach(function (z) {
      if (!(z[2] === true || String(z[2]).toUpperCase() === 'TRUE') || !z[4]) return;
      liste.push({id: String(z[8] || ''), datum: Utilities.formatDate(new Date(z[0]), 'Europe/Berlin', 'yyyy-MM-dd'),
                  sterne: Number(z[1]), name: String(z[3] || '') || 'Anonym', text: String(z[4] || ''),
                  sichtbar: !(z[7] === false || String(z[7]).toUpperCase() === 'FALSE'),
                  freigegeben: z[13] === true || String(z[13]).toUpperCase() === 'TRUE'});
    });
    liste.reverse();
    return {ok: true, rezensionen: liste.slice(0, 200)};
  }
  if (d.aktion === 'alle') {                         // ALLE Rueckmeldungen (auch private + Crash) -> Reiter "Benachrichtigungen"
    var wAlle = blatt().getDataRange().getValues().slice(1);
    var fb = [];
    wAlle.forEach(function (z) {
      fb.push({id: String(z[8] || ''),
               datum: z[0] ? Utilities.formatDate(new Date(z[0]), 'Europe/Berlin', 'yyyy-MM-dd HH:mm') : '',
               sterne: Number(z[1]) || 0, oeffentlich: z[2] === true || String(z[2]).toUpperCase() === 'TRUE',
               name: String(z[3] || ''), text: String(z[4] || ''), version: String(z[5] || ''),
               kennung: String(z[6] || ''), sichtbar: !(z[7] === false || String(z[7]).toUpperCase() === 'FALSE'),
               kind: String(z[9] || ''), hw: String(z[10] || ''), brain: String(z[11] || ''),
               kontakt: String(z[12] || '')});
    });
    fb.reverse();
    return {ok: true, feedbacks: fb.slice(0, 500)};
  }
  if (d.aktion === 'nutzer') {                       // Nutzer-Uebersicht (opt-in Telemetrie)
    // Nur die verschluesselten Bloecke herausgeben - das Skript kann sie selbst nicht lesen.
    // Entschluesselt werden sie erst im Codegenerator mit dem privaten Schluessel.
    return {ok: true, roh: telemetrieRoh()};
  }
  if (d.aktion === 'nachricht') {                    // Nachricht an ein Geraet (id = Kennung) oder alle (leer)
    return {ok: nachrichtSpeichern(id, String(d.text || ''))};
  }
  if (d.aktion === 'geraete_sperre_setzen') {        // signierte Geraete-Sperrliste hinterlegen
    return geraeteSperreSetzen(d.blob);
  }
  if (!id) return {ok: false, fehler: 'ungueltig'};
  if (d.aktion === 'freigeben') {                    // oeffentliche Rezension durchlassen -> jetzt sichtbar
    return {ok: freigabeSetzen(id, true)};
  }
  return {ok: sichtbarSetzen(id, d.aktion === 'wiederherstellen')};
}

function sichtbarSetzen(id, sichtbar) {
  var sheet = blatt();
  var werte = sheet.getDataRange().getValues();
  for (var i = 1; i < werte.length; i++) {
    if (String(werte[i][8] || '') === id) {
      sheet.getRange(i + 1, 8).setValue(sichtbar);
      CacheService.getScriptCache().remove('bewertungen');
      return true;
    }
  }
  return false;
}

/** Eine oeffentliche Rezension freigeben (sichtbar machen) - Spalte 14 'Freigegeben'. */
function freigabeSetzen(id, frei) {
  var sheet = blatt();
  var werte = sheet.getDataRange().getValues();
  for (var i = 1; i < werte.length; i++) {
    if (String(werte[i][8] || '') === id) {
      sheet.getRange(i + 1, 14).setValue(frei);
      CacheService.getScriptCache().remove('bewertungen');
      return true;
    }
  }
  return false;
}

/** Hat diese Installation in den letzten 7 Tagen schon oeffentlich rezensiert? */
function kuerzlichOeffentlich(kennung) {
  if (!kennung) return false;
  var grenze = Date.now() - REZENSION_TAGE * 86400000;
  var werte = blatt().getDataRange().getValues().slice(1);
  for (var i = werte.length - 1; i >= 0; i--) {
    var z = werte[i];
    if (String(z[6] || '') === kennung && (z[2] === true || String(z[2]).toUpperCase() === 'TRUE') &&
        new Date(z[0]).getTime() >= grenze) return true;
  }
  return false;
}

function kennungAus(d) {
  return String(d.install || '').replace(/[^A-Za-z0-9_-]/g, '').slice(0, 40);
}

/**
 * Erkennt AUTOMATISCHE Fehler-/Absturz-Berichte, die die App selbst schickt
 * (assistant/telemetrie.py: fehler_bericht / melde_absturz). Die kommen als kind 'bug',
 * aber OHNE Sterne, OHNE Kontakt und mit einem festen Kopf im Text:
 *     "Nova <Version> | <System> | <Hardware>\nQuelle: <Quelle>\n<Fehlertext>"
 * Genau diese Struktur kann ein Mensch, der von Hand einen Fehler meldet, nicht tippen -
 * daran erkennt das Skript sie zuverlaessig, auch bei schon ausgelieferten App-Versionen
 * (die man nicht mehr aendern kann). Solche Berichte werden nur GESPEICHERT (Reiter
 * "Benachrichtigungen"), aber NICHT gemailt - sonst flutet jeder Programmfehler aus jeder
 * laufenden Installation das Postfach. Echtes, vom Nutzer ausgeloestes Feedback (Bewertung,
 * Lob, getippte Fehlermeldung, Idee) wird weiterhin ganz normal gemailt.
 */
function istAutoBericht(d) {
  if (!d || d.kind !== 'bug') return false;
  var s = Number(d.stars);
  if (s >= 1 && s <= 5) return false;                 // echte Bewertung -> kein Auto-Bericht
  if (String(d.contact || '').trim()) return false;   // Kontakt angegeben -> echtes Feedback
  var t = String(d.text || '');
  return /(^|\n)Quelle:\s/.test(t) && /^Nova\s+\d/.test(t.replace(/^\s+/, ''));
}

function doPost(e) {
  var lock = LockService.getScriptLock();
  try {
    var d = JSON.parse((e && e.postData && e.postData.contents) || '{}');
    if (d.app !== 'Nova' || d.website) {
      return antwort({ok: false, fehler: 'ungueltig'});
    }
    if (!lock.tryLock(10000)) {
      return antwort({ok: false, fehler: 'limit'});
    }
    if (d.aktion === 'liste' || d.aktion === 'loeschen' || d.aktion === 'wiederherstellen' ||
        d.aktion === 'nutzer' || d.aktion === 'nachricht' || d.aktion === 'geraete_sperre_setzen') {
      return antwort(verwaltung(d));   // signierte Entwickler-Aktionen
    }
    if (d.aktion === 'telemetrie') {   // Nutzer-Ping (unsigniert, wie Feedback) - kein Mailversand; deckt Pflicht-Kern UND Opt-in ab (gleiche Form)
      return antwort(telemetrieSpeichern(d));
    }
    if (d.aktion === 'name_reservieren') {   // Erststart: Benutzername (als Hash) verbindlich sichern (unter Lock)
      return antwort(nameReservieren(d.nh, d.geraet));
    }
    if (istAutoBericht(d)) {
      // Automatischer Fehler-/Absturz-Bericht: NUR in die Tabelle (Reiter "Benachrichtigungen"),
      // NIEMALS per Mail und NICHT aufs Stunden-/Mail-Limit anrechnen. So siehst du die Fehler
      // weiterhin gebuendelt im Codegenerator, ohne dass dein Postfach volllaeuft.
      var autoText = String(d.text || '').slice(0, 20000);
      try {
        var autoId = Utilities.getUuid().replace(/-/g, '').slice(0, 16);
        bewertungSpeichern(0, false, '', autoText, d, autoId);
      } catch (ignored) {}
      return antwort({ok: true, hinweis: 'gespeichert'});
    }
    var cache = CacheService.getScriptCache();
    var zaehler = Number(cache.get('anzahl') || 0);
    if (zaehler >= MAX_PRO_STUNDE || MailApp.getRemainingDailyQuota() < 1) {
      return antwort({ok: false, fehler: 'limit'});
    }

    var gesamt = 0;
    var anhaenge = [];
    (d.images || []).slice(0, MAX_BILDER).forEach(function (bild) {
      var bytes = Utilities.base64Decode(String(bild.data || ''));
      gesamt += bytes.length;
      var typ = bildTyp(bytes);  // Typ nur an den Bytes erkennen, Name selbst vergeben
      if (typ) {
        anhaenge.push(Utilities.newBlob(bytes, typ.mime, 'bild' + (anhaenge.length + 1) + '.' + typ.endung));
      }
    });
    if (gesamt > MAX_BILDER_BYTES) {
      return antwort({ok: false, fehler: 'zu_gross'});
    }

    var art = ARTEN[d.kind] || 'Feedback';
    var sterne = Number(d.stars) >= 1 && Number(d.stars) <= 5 ? Math.round(Number(d.stars)) : 0;
    var kontakt = String(d.contact || '').trim().slice(0, 200);
    var text = String(d.text || '').slice(0, 20000);
    // Ab hier nur noch ECHTES, vom Nutzer ausgeloestes Feedback (automatische Fehler-/Absturz-Berichte
    // sind oben schon abgefangen und werden nur gespeichert). Leere Rueckmeldung (keine Sterne, kein
    // Text, kein Bild) NICHT mailen/speichern - schuetzt vor einer Postfach-Flut durch veraltete/
    // fehlerhafte Clients, die versehentlich leere Feedbacks senden.
    if (!sterne && !text.trim() && anhaenge.length === 0) {
      return antwort({ok: true, hinweis: 'leer'});
    }
    var oeffentlich = d.public === true && sterne > 0;
    var wochenlimit = false;
    if (oeffentlich && kuerzlichOeffentlich(kennungAus(d))) {   // nur einmal pro Woche oeffentlich
      oeffentlich = false;
      wochenlimit = true;
    }
    var id = Utilities.getUuid().replace(/-/g, '').slice(0, 16);
    var name = String(d.name || '').replace(/\s+/g, ' ').trim().slice(0, 40);
    var zeilen = [
      'Art: ' + art,
      'Sterne: ' + (sterne ? new Array(sterne + 1).join('*') + ' (' + sterne + '/5)' : '-'),
      'Oeffentlich zeigen: ' + (oeffentlich ? 'ja' + (name ? ' (als "' + name + '")' : ' (ohne Namen)') :
        (wochenlimit ? 'nein (Wochenlimit - diese Woche schon eine oeffentliche Rezension)' : 'nein')),
      'Version: ' + String(d.version || '?').slice(0, 30),
      'System: ' + String(d.os || '?').slice(0, 120),
      'Gehirn: ' + String(d.brain || '?').slice(0, 80),
      'Anlass: ' + (d.trigger === 'popup' ? 'Nachfrage nach Nutzung' : 'selbst geoeffnet'),
      'Kontakt: ' + (kontakt || '-'),
      'Bilder: ' + anhaenge.length,
      '',
      text || '(kein Text)'
    ];
    if (oeffentlich) {
      zeilen.push('', '>>> Diese oeffentliche Rezension ist noch NICHT sichtbar. Im Codegenerator (Reiter',
                  '    "Rezensionen") kannst du sie FREIGEBEN (durchlassen) oder ABLEHNEN (loeschen). <<<',
                  '', 'Direkt ablehnen (ausblenden): ' + ScriptApp.getService().getUrl() +
                  '?aktion=loeschen&id=' + id + '&t=' + hmacHex('link|' + id));
    }
    var mail = {
      to: empfaenger(),
      subject: '[Nova-Feedback] ' + art + (sterne ? ' ' + sterne + '*' : '') + ' - v' + String(d.version || '?').slice(0, 30),
      body: zeilen.join('\n'),
      name: 'Nova Feedback',
      attachments: anhaenge
    };
    if (/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(kontakt)) {
      mail.replyTo = kontakt;
    }
    MailApp.sendEmail(mail);
    try {
      // IMMER speichern (auch private Rueckmeldungen und Crash-Berichte) - fuer den Reiter "Benachrichtigungen".
      bewertungSpeichern(sterne, oeffentlich, name, text, d, id);
    } catch (ignored) {}  // die Mail ist raus - eine volle Tabelle soll das Feedback nicht verhindern
    cache.put('anzahl', String(zaehler + 1), 3600);
    return antwort({ok: true});
  } catch (err) {
    return antwort({ok: false, fehler: 'server'});
  } finally {
    try { lock.releaseLock(); } catch (ignored) {}
  }
}

/** Die Bewertungs-Tabelle (beim ersten Mal anlegen; ihre ID merkt sich das Skript). */
function blatt() {
  var props = PropertiesService.getScriptProperties();
  var id = props.getProperty('tabelle');
  var datei = null;
  if (id) {
    try { datei = SpreadsheetApp.openById(id); } catch (ignored) { datei = null; }
  }
  if (!datei) {
    datei = SpreadsheetApp.create(TABELLE_NAME);
    props.setProperty('tabelle', datei.getId());
    var neu = datei.getSheets()[0];
    neu.setName('Bewertungen');
    neu.appendRow(SPALTEN);
    neu.setFrozenRows(1);
  }
  return datei.getSheets()[0];
}

function bewertungSpeichern(sterne, oeffentlich, name, text, d, id) {
  var kennung = kennungAus(d);
  // Text/Kontakt werden IMMER gespeichert (fuer den Entwickler-Reiter); nur OEFFENTLICH zeigt die App Name+Text.
  // Oeffentliche Rezensionen sind zunaechst NICHT freigegeben (der Entwickler prueft sie erst).
  // Private Rueckmeldungen sind "freigegeben" (nie oeffentlich sichtbar, zaehlen aber sofort zum Schnitt).
  blatt().appendRow([new Date(), sterne || '', oeffentlich, oeffentlich ? name : '',
                     saeubern(text), String(d.version || '').slice(0, 30), kennung, true, id,
                     String(d.kind || '').slice(0, 30), String(d.hw || '').slice(0, 300),
                     String(d.brain || '').slice(0, 80), String(d.contact || '').slice(0, 200),
                     oeffentlich ? false : true]);
  CacheService.getScriptCache().remove('bewertungen');
}

/** Oeffentlicher Text: ohne E-Mail-Adressen, Links und Telefonnummern, hoechstens 600 Zeichen. */
function saeubern(text) {
  return String(text || '')
    .replace(/[^\s@]+@[^\s@]+\.[^\s@]+/g, '[entfernt]')
    .replace(/(https?:\/\/|www\.)\S+/gi, '[Link entfernt]')
    .replace(/\+?\d[\d\s\/().-]{7,}\d/g, '[entfernt]')
    .replace(/\s+/g, ' ')
    .trim()
    .slice(0, 600);
}

/** Durchschnitt, Verteilung und die neuesten oeffentlichen Rezensionen (5 Minuten zwischengespeichert). */
function bewertungen() {
  var cache = CacheService.getScriptCache();
  var fertig = cache.get('bewertungen');
  if (fertig) {
    return JSON.parse(fertig);
  }
  var werte = blatt().getDataRange().getValues().slice(1);
  var letzte = {};   // Kennung -> neueste Zeile (pro Installation zaehlt nur die letzte Bewertung)
  var ohne = [];
  werte.forEach(function (z) {
    var sterne = Number(z[1]);
    if (!(sterne >= 1 && sterne <= 5)) return;
    var eintrag = {datum: z[0], sterne: Math.round(sterne), oeffentlich: z[2] === true || String(z[2]).toUpperCase() === 'TRUE',
                   name: String(z[3] || ''), text: String(z[4] || ''), version: String(z[5] || ''),
                   versteckt: z[7] === false || String(z[7]).toUpperCase() === 'FALSE', id: String(z[8] || ''),
                   freigegeben: z[13] === true || String(z[13]).toUpperCase() === 'TRUE'};
    // Oeffentliche Rezension, die der Entwickler noch nicht freigegeben hat: zaehlt NICHT und erscheint NICHT.
    if (eintrag.oeffentlich && !eintrag.freigegeben) return;
    var kennung = String(z[6] || '');
    if (!kennung) { if (!eintrag.versteckt) ohne.push(eintrag); return; }
    // die neueste zaehlt - auch wenn du sie geloescht hast (dann taucht keine aeltere wieder auf)
    if (!letzte[kennung] || new Date(eintrag.datum) >= new Date(letzte[kennung].datum)) letzte[kennung] = eintrag;
  });
  var alle = ohne.concat(Object.keys(letzte).map(function (k) { return letzte[k]; })
    .filter(function (b) { return !b.versteckt; }));
  var verteilung = {'1': 0, '2': 0, '3': 0, '4': 0, '5': 0};
  var summe = 0;
  alle.forEach(function (b) { verteilung[String(b.sterne)] += 1; summe += b.sterne; });
  alle.sort(function (a, b) { return new Date(b.datum) - new Date(a.datum); });
  var oeffentlich = alle.filter(function (b) { return b.oeffentlich && b.freigegeben && b.text; }).slice(0, MAX_OEFFENTLICH)
    .map(function (b) {
      return {sterne: b.sterne, name: b.name || 'Anonym', text: b.text, version: b.version,
              datum: Utilities.formatDate(new Date(b.datum), 'Europe/Berlin', 'yyyy-MM-dd')};
    });
  var ergebnis = {ok: true, anzahl: alle.length, schnitt: alle.length ? Math.round(summe / alle.length * 10) / 10 : 0,
                  verteilung: verteilung, oeffentlich: oeffentlich,
                  stand: Utilities.formatDate(new Date(), 'Europe/Berlin', "yyyy-MM-dd'T'HH:mm")};
  cache.put('bewertungen', JSON.stringify(ergebnis), 300);
  return ergebnis;
}

/** Nur echte Bilder als Anhang (PNG, JPEG, GIF, WebP) - alles andere wird weggelassen. */
function bildTyp(b) {
  function ist(i, wert) { return b.length > i && ((b[i] + 256) % 256) === wert; }
  if (ist(0, 0x89) && ist(1, 0x50) && ist(2, 0x4E) && ist(3, 0x47)) return {mime: 'image/png', endung: 'png'};
  if (ist(0, 0xFF) && ist(1, 0xD8) && ist(2, 0xFF)) return {mime: 'image/jpeg', endung: 'jpg'};
  if (ist(0, 0x47) && ist(1, 0x49) && ist(2, 0x46) && ist(3, 0x38)) return {mime: 'image/gif', endung: 'gif'};
  if (ist(0, 0x52) && ist(1, 0x49) && ist(2, 0x46) && ist(3, 0x46) &&
      ist(8, 0x57) && ist(9, 0x45) && ist(10, 0x42) && ist(11, 0x50)) return {mime: 'image/webp', endung: 'webp'};
  return null;
}

function antwort(objekt) {
  return ContentService.createTextOutput(JSON.stringify(objekt)).setMimeType(ContentService.MimeType.JSON);
}


// =====================================================================================
// Opt-in Nutzer-Uebersicht, Entwickler-Nachrichten (Kundendienst) und Geraete-Sperre.
// Nutzer-Pings (aktion 'telemetrie') sind UNsigniert (wie Feedback) und landen im Blatt "Nutzer".
// Das gilt fuer BEIDE Pings in gleicher Form: den verpflichtenden Kern-Ping (jede Installation) und den
// zusaetzlichen Opt-in-Ping (/mitteilen). Beide stehen hier nur verschluesselt - lesbar erst im Codegenerator.
// Admin-Aktionen ('nutzer','nachricht','geraete_sperre_setzen') gehen ueber verwaltung() und sind mit
// dem privaten Entwickler-Schluessel signiert (aktion|id|zeit). Die Geraete-Sperrliste selbst ist ein
// zusaetzlich signierter Blob (vom Codegenerator) - hier nur gespeichert und ausgeliefert.
// =====================================================================================
// Das Nutzer-Blatt speichert NUR den verschluesselten Block + Zeitpunkt. Weder Google noch jemand mit dem
// Tabellen-Link kann Name/Kennung/Markierungen lesen - das geht erst im Codegenerator mit dem privaten Schluessel.
var NUTZER_SPALTEN = ['Geheim', 'Erstellt'];
var NACHRICHT_SPALTEN = ['Kennung','Text','Von','Erstellt','ID','Gelesen'];
// Namen-Blatt: speichert NUR den HASH des Benutzernamens (nie den lesbaren Namen) + Geraete-ID. Dient
// allein der globalen Eindeutigkeit. Den lesbaren Namen bekommt der Entwickler aus der verschluesselten
// Telemetrie (Codegenerator), nicht von hier.
var NAMEN_SPALTEN = ['Hash', 'Geraet', 'Erstellt'];

function mappe() { return blatt().getParent(); }

function _namensblatt(name, spalten) {
  var m = mappe();
  var s = m.getSheetByName(name);
  if (!s) { s = m.insertSheet(name); s.appendRow(spalten); }
  return s;
}
function nutzerSheet()    { return _namensblatt('Nutzer', NUTZER_SPALTEN); }
function nachrichtSheet() { return _namensblatt('Nachrichten', NACHRICHT_SPALTEN); }
function namenSheet()     { return _namensblatt('Namen', NAMEN_SPALTEN); }

function _namehash(p) { return String(p || '').toLowerCase().replace(/[^a-f0-9]/g, '').slice(0, 64); }

/** Ist dieser Benutzername (als Hash) noch frei? {ok, frei:true/false}. */
function nameFrei(nh) {
  nh = _namehash(nh);
  if (nh.length !== 64) return {ok: false, fehler: 'ungueltig'};
  var werte = namenSheet().getDataRange().getValues();
  for (var i = 1; i < werte.length; i++) {
    if (String(werte[i][0] || '') === nh) return {ok: true, frei: false};
  }
  return {ok: true, frei: true};
}

/** Verbindlich reservieren (im doPost-Lock, also kollisionssicher): {ok, frei}. frei=true = jetzt
 *  diesem Geraet gesichert (oder schon diesem Geraet); frei=false = gehoert einem ANDEREN Geraet. */
function nameReservieren(nh, geraet) {
  nh = _namehash(nh);
  if (nh.length !== 64) return {ok: false, fehler: 'ungueltig'};
  geraet = String(geraet || '').toLowerCase().replace(/[^a-f0-9]/g, '').slice(0, 32);
  var sheet = namenSheet();
  var werte = sheet.getDataRange().getValues();
  for (var i = 1; i < werte.length; i++) {
    if (String(werte[i][0] || '') === nh) {
      return {ok: true, frei: String(werte[i][1] || '') === geraet};   // schon vergeben: frei nur fuers eigene Geraet
    }
  }
  sheet.appendRow([nh, geraet, new Date()]);
  return {ok: true, frei: true};
}

function telemetrieSpeichern(d) {
  var g = String(d.geheim || '');
  if (!g || g.length > 20000) return {ok: false, fehler: 'ungueltig'};
  var sheet = nutzerSheet();
  sheet.appendRow([g, new Date()]);
  var n = sheet.getLastRow();                 // Blatt nicht unendlich wachsen lassen
  if (n > 5000) sheet.deleteRows(2, n - 5000);
  return {ok: true};
}

function telemetrieRoh() {
  var werte = nutzerSheet().getDataRange().getValues().slice(1);
  var roh = werte.map(function (z) {
    return {g: String(z[0] || ''),
            t: z[1] ? Utilities.formatDate(new Date(z[1]), 'Europe/Berlin', 'yyyy-MM-dd HH:mm') : ''};
  });
  roh.reverse();
  return roh.slice(0, 3000);
}

function nachrichtSpeichern(kennung, text) {
  text = String(text || '').slice(0, 2000).trim();
  if (!text) return false;
  var ziel = kennung || '*';   // '*' = an alle (Broadcast)
  nachrichtSheet().appendRow([ziel, text, 'Entwickler', new Date(),
                              Utilities.getUuid().replace(/-/g, '').slice(0, 16), '']);
  if (ziel === '*') {          // Rundruf: dem Entwickler eine Kopie per E-Mail - klar als BROADCAST, kein "Feedback"
    try {
      MailApp.sendEmail({to: empfaenger(), name: 'Nova Broadcast',
        subject: '[Nova-BROADCAST / Intercom] Dein Rundruf an alle Nutzer',
        body: 'Hinweis: Das ist KEIN Nutzer-Feedback, sondern eine Bestaetigung deines eigenen Rundrufs '
              + '(Intercom) an ALLE Nova-Nutzer:\n\n' + text});
    } catch (ignored) {}
  }
  return true;
}

function nachrichtenFuer(kennung) {
  if (!kennung) return [];
  var sheet = nachrichtSheet();
  var werte = sheet.getDataRange().getValues();
  var raus = [];
  for (var i = 1; i < werte.length; i++) {
    var z = werte[i];
    var ziel = String(z[0] || '');
    if (ziel !== kennung && ziel !== '*') continue;
    raus.push({text: String(z[1] || ''), zeit: z[3] ? Utilities.formatDate(new Date(z[3]), 'Europe/Berlin', 'yyyy-MM-dd') : '',
               id: String(z[4] || '')});
    if (ziel === kennung) { sheet.getRange(i + 1, 6).setValue('ja'); }  // direkte Nachricht: einmal zustellen
  }
  return raus.slice(0, 20);
}

function geraeteSperreSetzen(blob) {
  // blob = vom Codegenerator signiertes {daten, sig}. Wir speichern es als Text und liefern es unveraendert aus.
  try {
    var text = (typeof blob === 'string') ? blob : JSON.stringify(blob);
    if (text.length > 100000) return {ok: false, fehler: 'zu_gross'};
    PropertiesService.getScriptProperties().setProperty('geraete_sperre', text);
    return {ok: true};
  } catch (err) { return {ok: false, fehler: 'server'}; }
}

function geraeteSperreHolen() {
  var text = PropertiesService.getScriptProperties().getProperty('geraete_sperre') || '';
  try { return text ? JSON.parse(text) : {}; } catch (err) { return {}; }
}
