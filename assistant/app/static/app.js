/* KI-App – Oberflaeche im Browserfenster.
   Reines JavaScript ohne Bibliotheken. Spricht ueber /api/... mit dem Python-Teil.
   Sicherheit: Texte vom Server werden NIE direkt als HTML eingesetzt – der
   Markdown-Renderer unten escaped zuerst alles und baut dann nur eigene Tags. */
(() => {
  'use strict';

  // =====================================================================
  // Grundlagen
  // =====================================================================
  const TOKEN = new URLSearchParams(location.search).get('t') || '';
  // Werkzeug als eigenes Fenster: dieselbe Seite mit ?werkzeug=<name>&solo=1 zeigt nur dieses Werkzeug.
  const SOLO_WZ = (() => {
    const p = new URLSearchParams(location.search);
    return p.get('solo') === '1' ? String(p.get('werkzeug') || '').replace(/[^a-z]/g, '') : '';
  })();
  if (SOLO_WZ) document.documentElement.classList.add('solo');
  let soloTitel = '';   // Fenstertitel im Solo-Fenster ("Nova – KI-Rat")
  const byId = (id) => document.getElementById(id);
  /** Nur eigene Eintraege einer Tabelle (Namen vom Server wie "constructor" sind harmlos). */
  const own = (obj, key) => Object.prototype.hasOwnProperty.call(obj, key);
  const pick = (obj, key) => (own(obj, key) ? obj[key] : undefined);

  /** Element bauen; Text immer per textContent (sicher). */
  function h(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = String(text);
    return e;
  }

  /** Versions-Anzeige: interne Nummer aufgeraeumt zeigen (je 100 Minor -> eine Hauptversion).
   *  1.130.0 -> 2.30.0, 0.100.0 -> 1.0.0. NUR Anzeige – intern bleibt die Nummer gleich.
   *  (Gleiche Rechnung wie assistant/version_anzeige.py.) Unlesbares kommt unveraendert zurueck. */
  function vshow(v) {
    const m = /^\s*v?(\d+)\.(\d+)(?:\.(\d+))?/.exec(String(v == null ? '' : v));
    if (!m) return String(v == null ? '' : v).trim();
    const gesamt = (+m[1]) * 100 + (+m[2]);
    return Math.floor(gesamt / 100) + '.' + (gesamt % 100) + '.' + (+(m[3] || 0));
  }

  // =====================================================================
  // Oberflaechen-Sprache (i18n). Der Server liefert in state.i18n einen fertig
  // aufgeloesten Katalog {deutscher Quelltext -> Zielsprache}; hier wird nur noch
  // nachgeschlagen (T) und ins DOM uebertragen (applyI18n). Standard ist Englisch;
  // fuer Deutsch ist der Katalog leer -> der deutsche Quelltext bleibt einfach stehen.
  // =====================================================================
  const I18N = { code: 'de', rtl: false, texte: {} };
  let i18nAngewandt = false;

  /** Deutschen Quelltext in die eingestellte Sprache uebersetzen; {platzhalter} werden aus vars ersetzt. */
  function T(key, vars) {
    let s = (key != null) ? String(key) : '';
    if (I18N.texte && own(I18N.texte, s) && typeof I18N.texte[s] === 'string' && I18N.texte[s]) s = I18N.texte[s];
    if (vars) for (const k in vars) if (own(vars, k)) s = s.split('{' + k + '}').join(String(vars[k]));
    return s;
  }

  /** state.i18n uebernehmen: Katalog merken, Sprache + Schreibrichtung am <html> setzen. */
  function setI18n(block) {
    if (!block || typeof block !== 'object') return;
    I18N.code = String(block.code || 'de');
    I18N.rtl = !!block.rtl;
    I18N.texte = (block.texte && typeof block.texte === 'object') ? block.texte : {};
    const root = document.documentElement;
    root.setAttribute('lang', I18N.code);
    root.setAttribute('dir', I18N.rtl ? 'rtl' : 'ltr');
  }

  /** Als uebersetzbar markierte Stellen ins DOM uebertragen. Der Attributwert ist der deutsche Quelltext
      (= der Schluessel). data-i18n setzt den Textinhalt (nur bei reinen Textknoten verwenden, sonst werden
      Kind-Elemente wie Icons geloescht!); die Attribut-Varianten sind immer gefahrlos. */
  function applyI18n(root) {
    const w = root || document;
    w.querySelectorAll('[data-i18n]').forEach((el) => { el.textContent = T(el.getAttribute('data-i18n')); });
    w.querySelectorAll('[data-i18n-ph]').forEach((el) => { el.setAttribute('placeholder', T(el.getAttribute('data-i18n-ph'))); });
    w.querySelectorAll('[data-i18n-title]').forEach((el) => { el.setAttribute('title', T(el.getAttribute('data-i18n-title'))); });
    w.querySelectorAll('[data-i18n-aria]').forEach((el) => { el.setAttribute('aria-label', T(el.getAttribute('data-i18n-aria'))); });
  }

  /** POST mit JSON und Schluessel; liefert immer ein Objekt mit ok. */
  // Ladebildschirm beim Wechseln: Anfragen, die eine eben geöffnete Seite gleich zu Beginn stellt, werden gesammelt –
  // so weiß der Ladebildschirm, worauf er wartet (und zeigt sich gar nicht erst, wenn alles schnell da ist).
  const WECHSEL = { sammeln: null };
  function anfrageMerken(p) { if (WECHSEL.sammeln) WECHSEL.sammeln.push(p); return p; }
  function post(path, body) { return anfrageMerken(postRoh(path, body)); }
  async function postRoh(path, body) {
    try {
      const r = await fetch(path, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-KI-Token': TOKEN },
        body: JSON.stringify(body || {}),
      });
      let data = null;
      try { data = await r.json(); } catch (_) { data = null; }
      if (!data || typeof data !== 'object') {
        return { ok: false, error: r.ok ? 'Unerwartete Antwort von der KI.' : `Fehler ${r.status}` };
      }
      if (!r.ok && data.ok === undefined) data.ok = false;
      return data;
    } catch (_) {
      return { ok: false, error: 'Keine Verbindung zur KI.' };
    }
  }

  function getJson(path) { return anfrageMerken(getJsonRoh(path)); }
  async function getJsonRoh(path) {
    try {
      const r = await fetch(path, { headers: { 'X-KI-Token': TOKEN } });
      if (!r.ok) return null;
      return await r.json();
    } catch (_) {
      return null;
    }
  }

  // Reine Hilfen ohne Seite (helfer.js): Bild-Typen und -Groessen, eigene Bild-Adressen, Feedback
  const HL = window.NovaHelfer;

  // =====================================================================
  // Symbole (feste, eigene SVG-Zeichnungen – kein Fremdtext)
  // =====================================================================
  // Fehler im Fenster melden: landen im Protokoll, und Nova bekommt einen Hinweis (gedrosselt, ohne Doppelte)
  const fehlerGemeldet = new Set();
  function fehlerMelden(text) {
    const t = String(text || '').slice(0, 500);
    if (!t || fehlerGemeldet.has(t) || fehlerGemeldet.size >= 20) return;
    fehlerGemeldet.add(t);
    try { post('/api/fehler', { quelle: 'fenster', text: t }); } catch (e) { /* nie selbst Fehler werfen */ }
  }
  window.addEventListener('error', (e) => {
    const wo = e && e.filename ? ' (' + String(e.filename).split('/').pop() + ':' + e.lineno + ')' : '';
    fehlerMelden(String((e && e.message) || 'Fehler im Fenster') + wo);
  });
  window.addEventListener('unhandledrejection', (e) => {
    const r = e && e.reason;
    fehlerMelden('Unbehandelt: ' + String((r && r.message) || r || 'unbekannt'));
  });

  const ICONS = {
    smartphone: '<rect x="7" y="2" width="10" height="20" rx="2.5"/><path d="M11 18h2"/>',
    send: '<path d="M12 19V5"/><path d="m5 12 7-7 7 7"/>',
    stop: '<rect x="6" y="6" width="12" height="12" rx="2.5" fill="currentColor" stroke="none"/>',
    queue: '<path d="M4 6h12M4 12h8M4 18h8"/><path d="M18 13v8M14 17h8"/>',
    pencil: '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4 12.5-12.5z"/>',
    gamepad: '<path d="M7.5 6.5h9a4.5 4.5 0 0 1 4.4 3.6l.9 4.6a2.6 2.6 0 0 1-4.6 2.1L15.6 15H8.4l-1.6 1.8a2.6 2.6 0 0 1-4.6-2.1l.9-4.6a4.5 4.5 0 0 1 4.4-3.6z"/><path d="M7 11h3M8.5 9.5v3"/><path d="M15.5 10.5h.01M17.5 12.5h.01"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.2 2"/>',
    mic: '<rect x="9" y="2" width="6" height="12" rx="3"/><path d="M19 10v1a7 7 0 0 1-14 0v-1"/><path d="M12 18v4"/>',
    menu: '<path d="M4 6h16M4 12h16M4 18h16"/>',
    x: '<path d="M18 6 6 18M6 6l12 12"/>',
    copy: '<rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>',
    mail: '<rect x="2" y="4" width="20" height="16" rx="2"/><path d="m22 7-10 6L2 7"/>',
    check: '<path d="M20 6 9 17l-5-5"/>',
    wrench: '<path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/>',
    file: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/>',
    pen: '<path d="M12 20h9"/><path d="M16.5 3.5a2.12 2.12 0 0 1 3 3L7 19l-4 1 1-4z"/>',
    folder: '<path d="M4 20h16a2 2 0 0 0 2-2V8a2 2 0 0 0-2-2h-7.93a2 2 0 0 1-1.66-.9l-.82-1.2A2 2 0 0 0 7.93 3H4a2 2 0 0 0-2 2v13c0 1.1.9 2 2 2Z"/>',
    trash: '<path d="M3 6h18"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6"/><path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>',
    terminal: '<path d="m4 17 6-6-6-6"/><path d="M12 19h8"/>',
    code: '<path d="m16 18 6-6-6-6"/><path d="m8 6-6 6 6 6"/>',
    globe: '<circle cx="12" cy="12" r="10"/><path d="M2 12h20"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/>',
    search: '<circle cx="11" cy="11" r="7.5"/><path d="m21 21-4.3-4.3"/>',
    bookmark: '<path d="m19 21-7-4-7 4V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2v16z"/>',
    monitor: '<rect x="2" y="3" width="20" height="14" rx="2"/><path d="M8 21h8M12 17v4"/>',
    mouse: '<rect x="6" y="3" width="12" height="18" rx="6"/><path d="M12 7v4"/>',
    keyboard: '<rect x="2" y="6" width="20" height="12" rx="2"/><path d="M6 10h.01M10 10h.01M14 10h.01M18 10h.01M7 14h10"/>',
    cpu: '<rect x="4" y="4" width="16" height="16" rx="2"/><rect x="9" y="9" width="6" height="6"/><path d="M15 2v2M15 20v2M2 15h2M2 9h2M20 15h2M20 9h2M9 2v2M9 20v2"/>',
    bot: '<rect x="3" y="8" width="18" height="12" rx="3"/><path d="M12 8V4"/><circle cx="12" cy="3" r="1"/><path d="M9 13v2M15 13v2"/>',
    info: '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4M12 8h.01"/>',
    alert: '<path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3"/><path d="M12 9v4M12 17h.01"/>',
    alertCircle: '<circle cx="12" cy="12" r="10"/><path d="M12 8v4M12 16h.01"/>',
    checkCircle: '<circle cx="12" cy="12" r="10"/><path d="m8.5 12 2.5 2.5 4.5-5"/>',
    shield: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/>',
    layers: '<path d="m12 2 10 5-10 5L2 7z"/><path d="m2 17 10 5 10-5"/><path d="m2 12 10 5 10-5"/>',
    shieldAlert: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="M12 8v4M12 16h.01"/>',
    activity: '<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
    book: '<path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"/><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"/>',
    coins: '<circle cx="8" cy="8" r="6"/><path d="M18.09 10.37A6 6 0 1 1 10.34 18"/><path d="M7 6h1v4"/><path d="m16.71 13.88.7.71-2.82 2.82"/>',
    refresh: '<path d="M21 12a9 9 0 0 0-9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M3 12a9 9 0 0 0 9 9 9.75 9.75 0 0 0 6.74-2.74L21 16"/><path d="M16 16h5v5"/>',
    history: '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/><path d="M12 7v5l4 2"/>',
    power: '<path d="M12 2v10"/><path d="M18.4 6.6a9 9 0 1 1-12.77.04"/>',
    help: '<circle cx="12" cy="12" r="10"/><path d="M9.09 9a3 3 0 0 1 5.83 1c0 2-3 3-3 3"/><path d="M12 17h.01"/>',
    sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M6.34 17.66l-1.41 1.41M19.07 4.93l-1.41 1.41"/>',
    moon: '<path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9Z"/>',
    contrast: '<circle cx="12" cy="12" r="9"/><path d="M12 3a9 9 0 0 1 0 18z" fill="currentColor"/>',
    chevron: '<path d="m6 9 6 6 6-6"/>',
    arrowDown: '<path d="M12 5v14M19 12l-7 7-7-7"/>',
    sparkles: '<path d="M12 3l1.9 5.8L20 11l-6.1 2.2L12 19l-1.9-5.8L4 11l6.1-2.2z"/><path d="M19 3v4M17 5h4"/>',
    download: '<path d="M21 15v4a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-4"/><path d="m7 10 5 5 5-5"/><path d="M12 15V3"/>',
    key: '<circle cx="7.5" cy="15.5" r="5.5"/><path d="m21 2-9.6 9.6M15.5 7.5l3 3L22 7l-3-3"/>',
    pause: '<rect x="6" y="5" width="4" height="14" rx="1"/><rect x="14" y="5" width="4" height="14" rx="1"/>',
    brain: '<path d="M9 18h6"/><path d="M10 22h4"/><path d="M15.09 14c.18-.98.65-1.74 1.41-2.5A4.65 4.65 0 0 0 18 8 6 6 0 0 0 6 8c0 1 .23 2.23 1.5 3.5A4.61 4.61 0 0 1 8.91 14"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    bell: '<path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9"/><path d="M13.73 21a2 2 0 0 1-3.46 0"/>',
    plusSquare: '<path d="M12 20h7a2 2 0 0 0 2-2v-7"/><path d="M18.4 2.6a2.12 2.12 0 0 1 3 3L12 15l-4 1 1-4z"/><path d="M11 4H5a2 2 0 0 0-2 2v13a2 2 0 0 0 2 2"/>',
    user: '<circle cx="12" cy="8" r="4"/><path d="M4 21v-1a6 6 0 0 1 6-6h4a6 6 0 0 1 6 6v1"/>',
    userCog: '<circle cx="10" cy="8" r="4"/><path d="M2 21v-1a6 6 0 0 1 6-6h3"/><circle cx="18" cy="17" r="2.5"/><path d="M18 12.5v2M18 19.5v2M13.5 17h2M20.5 17h2M14.8 13.8l1.4 1.4M19.8 18.8l1.4 1.4M14.8 20.2l1.4-1.4M19.8 15.2l1.4-1.4"/>',
    sliders: '<path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1 14h6M9 8h6M17 16h6"/>',
    idCard: '<rect x="2" y="4" width="20" height="16" rx="2"/><circle cx="8.5" cy="11" r="2.5"/><path d="M5 17a3.5 3.5 0 0 1 7 0"/><path d="M15 9h4M15 13h4"/>',
    scale: '<path d="M12 3v18M7 21h10"/><path d="M5 7h14"/><path d="m5 7-3 7a3 3 0 0 0 6 0z"/><path d="m19 7-3 7a3 3 0 0 0 6 0z"/>',
    chevronRight: '<path d="m9 6 6 6-6 6"/>',
    smile: '<circle cx="12" cy="12" r="10"/><path d="M8 14s1.5 2 4 2 4-2 4-2"/><path d="M9 9h.01M15 9h.01"/>',
    briefcase: '<rect x="2" y="7" width="20" height="14" rx="2"/><path d="M16 7V5a2 2 0 0 0-2-2h-4a2 2 0 0 0-2 2v2"/><path d="M2 13h20"/>',
    bowtie: '<path d="M3 7v10l7-3.2v-3.6z"/><path d="M21 7v10l-7-3.2v-3.6z"/><rect x="10" y="10" width="4" height="4" rx="1"/>',
    cap: '<path d="M22 10 12 5 2 10l10 5z"/><path d="M6 12v5c3 2.5 9 2.5 12 0v-5"/><path d="M22 10v6"/>',
    users: '<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/>',
    video: '<rect x="2" y="6" width="14" height="12" rx="2.5"/><path d="m22 8-6 4 6 4V8z"/>',
    palette: '<circle cx="13.5" cy="6.5" r="1.2"/><circle cx="17.5" cy="10.5" r="1.2"/><circle cx="8.5" cy="7.5" r="1.2"/><circle cx="6.5" cy="12.5" r="1.2"/><path d="M12 2a10 10 0 0 0 0 20c.9 0 1.6-.7 1.6-1.6 0-.4-.2-.8-.4-1.1-.3-.3-.4-.7-.4-1.1 0-.9.7-1.6 1.6-1.6h2A5.6 5.6 0 0 0 22 11c0-5-4.5-9-10-9z"/>',
    flame: '<path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.4-.5-2-1-3-1.1-2.1-.2-4 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.2.4-2.3 1-3a2.5 2.5 0 0 0 2.5 2.5z"/>',
    tag: '<path d="M12.6 2.6A2 2 0 0 0 11.2 2H4a2 2 0 0 0-2 2v7.2a2 2 0 0 0 .6 1.4l8.7 8.7a2.4 2.4 0 0 0 3.4 0l6.6-6.6a2.4 2.4 0 0 0 0-3.4z"/><circle cx="7.5" cy="7.5" r="1.2"/>',
    compass: '<circle cx="12" cy="12" r="10"/><path d="m16.24 7.76-2.12 6.36-6.36 2.12 2.12-6.36z"/>',
    chat: '<path d="M21 12a8.5 8.5 0 0 1-12.4 7.5L3 21l1.5-5.6A8.5 8.5 0 1 1 21 12z"/>',
    music: '<path d="M9 18V5l12-2v13"/><circle cx="6" cy="18" r="3"/><circle cx="18" cy="16" r="3"/>',
    search: '<circle cx="11" cy="11" r="7"/><path d="m21 21-4.3-4.3"/>',
    discord: '<path fill="currentColor" stroke="none" d="M20.3 4.9A17.6 17.6 0 0 0 15.9 3.5a12.4 12.4 0 0 0-.6 1.3 16.3 16.3 0 0 0-4.6 0 12 12 0 0 0-.6-1.3A17.6 17.6 0 0 0 5.1 4.9 18.5 18.5 0 0 0 2 17.3a17.8 17.8 0 0 0 5.4 2.7 13.3 13.3 0 0 0 1.1-1.9 11.5 11.5 0 0 1-1.8-.9l.4-.3a12.7 12.7 0 0 0 10.9 0l.4.3a11.5 11.5 0 0 1-1.8.9 13.1 13.1 0 0 0 1.1 1.9 17.8 17.8 0 0 0 5.4-2.7 18.5 18.5 0 0 0-3.1-12.4zM9 14.8c-1.1 0-2-1-2-2.3s.9-2.3 2-2.3 2 1 2 2.3-.9 2.3-2 2.3zm6 0c-1.1 0-2-1-2-2.3s.9-2.3 2-2.3 2 1 2 2.3-.9 2.3-2 2.3z"/>',
    play: '<path d="M7 4.5v15l12-7.5z" fill="currentColor" stroke="none"/>',
    film: '<path d="M20.2 6 3 11l-.9-2.4c-.3-1.1.3-2.2 1.3-2.5l13.5-4c1.1-.3 2.2.3 2.5 1.3Z"/><path d="m6.2 5.3 3.1 3.9"/><path d="m12.4 3.4 3.1 4"/><path d="M3 11h18v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2Z"/>',
    cube: '<path d="M21 7.5 12 2 3 7.5v9L12 22l9-5.5z"/><path d="M3 7.5 12 13l9-5.5"/><path d="M12 13v9"/>',
    shieldOff: '<path d="M19.7 14a6.9 6.9 0 0 0 .3-2V5l-8-3-3.2 1.2"/><path d="m2 2 20 20"/><path d="M4.7 4.7 4 5v7c0 6 8 10 8 10a20.3 20.3 0 0 0 5.6-4.4"/>',
    zap: '<path d="M13 2 3 14h9l-1 8 10-12h-9z"/>',
    eye: '<path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z"/><circle cx="12" cy="12" r="3"/>',
    eyeOff: '<path d="M9.9 4.24A9.12 9.12 0 0 1 12 4c6.5 0 10 7 10 7a18.5 18.5 0 0 1-2.16 3.19"/><path d="M6.61 6.61A13.53 13.53 0 0 0 2 12s3.5 7 10 7a9.74 9.74 0 0 0 5.39-1.61"/><path d="M14.12 14.12a3 3 0 1 1-4.24-4.24"/><path d="m2 2 20 20"/>',
    external: '<path d="M15 3h6v6"/><path d="M10 14 21 3"/><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6"/>',
    paperclip: '<path d="m21.4 11.1-9.2 9.2a6 6 0 0 1-8.5-8.5l9.2-9.2a4 4 0 0 1 5.7 5.7l-9.2 9.2a2 2 0 0 1-2.8-2.8l8.5-8.5"/>',
    image: '<rect x="3" y="3" width="18" height="18" rx="2"/><circle cx="9" cy="9" r="2"/><path d="m21 15-3.1-3.1a2 2 0 0 0-2.8 0L6 21"/>',
    star: '<path d="M12 2.8l2.85 5.78 6.38.93-4.62 4.5 1.09 6.35L12 17.36l-5.7 3 1.09-6.35-4.62-4.5 6.38-.93z"/>',
    bug: '<path d="M9 7.1V6a3 3 0 0 1 6 0v1.1"/><path d="M12 20c-3.3 0-6-2.7-6-6v-3a4 4 0 0 1 4-4h4a4 4 0 0 1 4 4v3c0 3.3-2.7 6-6 6z"/><path d="M12 20v-9M6 13H2M22 13h-4M6.5 9C4.6 8.8 3 7.1 3 5M17.5 9C19.4 8.8 21 7.1 21 5M3 21c0-2.1 1.7-3.9 3.8-4M21 21c0-2.1-1.7-3.9-3.8-4"/>',
    maximize: '<path d="M15 3h6v6M9 21H3v-6M21 3l-7 7M3 21l7-7"/>',
    panelUnten: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 13h18"/>',
    chevronLeft: '<path d="m15 6-6 6 6 6"/>',
  };

  function icon(name, cls) {
    const span = document.createElement('span');
    span.className = 'ic' + (cls ? ' ' + cls : '');
    span.innerHTML = '<svg viewBox="0 0 24 24" aria-hidden="true" focusable="false">' + (pick(ICONS, name) || ICONS.info) + '</svg>';
    return span;
  }

  // Platzhalter data-icon im HTML mit Symbolen fuellen. Ein leeres <span> ohne Klasse
  // wird durch das Symbol ersetzt (damit Regeln wie ".suggestion > .ic" greifen).
  for (const el of document.querySelectorAll('[data-icon]')) {
    const ic = icon(el.dataset.icon);
    if (el.tagName === 'SPAN' && !el.className && !el.childNodes.length) el.replaceWith(ic);
    else {
      el.prepend(ic);
      el.removeAttribute('data-icon');
    }
  }

  // =====================================================================
  // Markdown – sicher: zuerst escapen, dann nur eigene Tags erzeugen
  // =====================================================================
  const ESC_MAP = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ESC_MAP[c]);
  const COPY_SVG = '<span class="ic"><svg viewBox="0 0 24 24" aria-hidden="true">' + ICONS.copy + '</svg></span>';

  function link(url, htmlText) {
    // url ist bereits escaped und beginnt garantiert mit http:// oder https://
    return '<a href="' + url + '" target="_blank" rel="noopener noreferrer">' + htmlText + '</a>';
  }

  /** Fett, kursiv, durchgestrichen – auf bereits escaptem Text. */
  function emph(s) {
    return s
      .replace(/\*\*(?=\S)([\s\S]*?\S)\*\*/g, '<strong>$1</strong>')
      .replace(/(^|[^\p{L}\p{N}_])__(?=\S)([\s\S]*?\S)__(?![\p{L}\p{N}_])/gu, '$1<strong>$2</strong>')
      .replace(/(^|[^*\p{L}\p{N}_])\*(?=[^\s*])([^*\n]*?[^\s*])\*(?![*\p{L}\p{N}_])/gu, '$1<em>$2</em>')
      .replace(/(^|[^\p{L}\p{N}_])_(?=[^\s_])([^_\n]*?[^\s_])_(?![\p{L}\p{N}_])/gu, '$1<em>$2</em>')
      .replace(/~~(?=\S)([\s\S]*?\S)~~/g, '<del>$1</del>');
  }

  /** Inline-Formatierung einer Zeile/eines Absatzes. */
  function mdInline(raw) {
    const parts = [];
    const keep = (html) => '\u0001' + (parts.push(html) - 1) + '\u0002';
    let s = String(raw);
    // 1. Code-Spannen roh herausziehen (Inhalt wird nicht formatiert)
    s = s.replace(/(`+)(?!`)([\s\S]*?[^`])\1(?!`)/g, (m, ticks, code) => keep('<code>' + esc(code) + '</code>'));
    // 2. alles andere escapen
    s = esc(s);
    // 3. Links [Text](http...) – nur http/https
    s = s.replace(/\[([^\]\n]+)\]\((https?:\/\/(?:[^\s()\u0001\u0002]|\([^\s()\u0001\u0002]*\))+)\)/g,
      (m, text, url) => keep(link(url, emph(text))));
    // 4. nackte Adressen
    s = s.replace(/https?:\/\/[^\s\u0001\u0002]+/g, (m) => {
      let url = m;
      let tail = '';
      const cut = url.search(/&(?:lt|gt|quot|#39);/);
      if (cut >= 0) { tail = url.slice(cut); url = url.slice(0, cut); }
      const t = url.match(/[.,;:!?)\]*_~]+$/);
      if (t) { tail = t[0] + tail; url = url.slice(0, -t[0].length); }
      // ")" am Ende gehoert zur Adresse, wenn sie eine "(" enthaelt, z.B. Wikipedia
      while (tail.startsWith(')') && (url.split('(').length > url.split(')').length)) {
        url += ')';
        tail = tail.slice(1);
      }
      if (!/^https?:\/\/[^/]/.test(url)) return m;
      return keep(link(url, url)) + tail;
    });
    // 5. Hervorhebungen
    s = emph(s);
    // 6. Platzhalter zurueck (auch verschachtelte)
    for (let i = 0; i < 4 && s.indexOf('\u0001') >= 0; i++) {
      s = s.replace(/\u0001(\d+)\u0002/g, (m, n) => parts[Number(n)] || '');
    }
    return s;
  }

  // Sprache = erstes Wort nach dem Zaun (z.B. ```python title="main.py" oder ```py:main.py)
  const RE_FENCE = /^(\s*)(`{3,}|~{3,})\s*([^\s`]*)[^`]*$/;
  const RE_HEAD = /^\s{0,3}(#{1,6})\s+(.*?)(?:\s+#+)?\s*$/;
  const RE_HR = /^\s{0,3}([-*_])(?:\s*\1){2,}\s*$/;
  const RE_QUOTE = /^\s{0,3}>\s?/;
  const RE_LIST = /^(\s*)([-*+•]|\d{1,3}[.)])\s+(.*)$/;
  const RE_TSEP = /^\s*\|?\s*:?-+:?\s*(?:\|\s*:?-+:?\s*)*\|?\s*$/;

  const isTableStart = (lines, i) =>
    lines[i].includes('|') && i + 1 < lines.length && lines[i + 1].includes('|') && RE_TSEP.test(lines[i + 1]);

  function startsBlock(lines, i) {
    const l = lines[i];
    return RE_FENCE.test(l) || RE_HEAD.test(l) || RE_HR.test(l) || RE_QUOTE.test(l) ||
      RE_LIST.test(l) || isTableStart(lines, i);
  }

  function indentWidth(s) {
    let n = 0;
    for (const c of s) n += c === '\t' ? 4 : 1;
    return n;
  }

  function stripIndent(line, n) {
    let k = 0;
    while (k < n && line[k] === ' ') k++;
    return line.slice(k);
  }

  function codeBlock(code, lang) {
    return '<div class="code"><div class="code-head"><span class="code-lang">' + esc(lang || 'code') +
      '</span><button type="button" class="code-copy" data-copy>' + COPY_SVG +
      '<span>Kopieren</span></button></div><pre><code>' + esc(code) + '</code></pre></div>';
  }

  function splitRow(line) {
    let t = line.trim();
    if (t.startsWith('|')) t = t.slice(1);
    if (t.endsWith('|') && !t.endsWith('\\|')) t = t.slice(0, -1);
    return t.split(/(?<!\\)\|/).map((c) => c.trim().replace(/\\\|/g, '|'));
  }

  function mdTable(lines, i) {
    const head = splitRow(lines[i]);
    const align = splitRow(lines[i + 1]).map((c) => (/^:-+:$/.test(c) ? 'c' : /-:$/.test(c) ? 'r' : ''));
    i += 2;
    const rows = [];
    while (i < lines.length && lines[i].trim() && lines[i].includes('|')) {
      rows.push(splitRow(lines[i]));
      i++;
    }
    const cell = (tag, text, k) =>
      '<' + tag + (align[k] ? ' class="al-' + align[k] + '"' : '') + '>' + mdInline(text) + '</' + tag + '>';
    let html = '<div class="table-wrap"><table><thead><tr>' +
      head.map((c, k) => cell('th', c, k)).join('') + '</tr></thead><tbody>';
    for (const r of rows) html += '<tr>' + head.map((_, k) => cell('td', r[k] || '', k)).join('') + '</tr>';
    return { html: html + '</tbody></table></div>', next: i };
  }

  function mdList(lines, i) {
    const items = [];
    while (i < lines.length) {
      const line = lines[i];
      const m = line.match(RE_LIST);
      if (m && !RE_HR.test(line)) {
        items.push({ ind: indentWidth(m[1]), ord: /\d/.test(m[2]), num: parseInt(m[2], 10) || 1, text: m[3] });
        i++;
        continue;
      }
      if (!line.trim()) {
        // Leerzeile: Liste geht weiter, wenn ein Punkt oder eingerueckter Text folgt
        let j = i + 1;
        while (j < lines.length && !lines[j].trim()) j++;
        if (j < lines.length && !RE_FENCE.test(lines[j]) &&
            (RE_LIST.test(lines[j]) || /^\s{2,}\S/.test(lines[j]))) { i = j; continue; }
        break;
      }
      if (items.length && /^\s+\S/.test(line) && !RE_FENCE.test(line)) {
        items[items.length - 1].text += '\n' + line.trim();
        i++;
        continue;
      }
      break;
    }
    // verschachtelte Listen nach Einrueckung bauen
    let html = '';
    const stack = [];
    const open = (it) => (it.ord ? '<ol' + (it.num !== 1 ? ' start="' + it.num + '"' : '') + '>' : '<ul>');
    for (const it of items) {
      const tag = it.ord ? 'ol' : 'ul';
      const top = stack[stack.length - 1];
      if (!top || it.ind > top.ind) {
        html += open(it);
        stack.push({ ind: it.ind, tag });
      } else {
        while (stack.length > 1 && it.ind < stack[stack.length - 1].ind) html += '</li></' + stack.pop().tag + '>';
        html += '</li>';
        const cur = stack[stack.length - 1];
        if (cur.tag !== tag) {
          html += '</' + cur.tag + '>' + open(it);
          cur.tag = tag;
        }
      }
      const task = it.text.match(/^\[([ xX])\]\s+([\s\S]*)$/);
      if (task) {
        const done = task[1] !== ' ';
        html += '<li class="task' + (done ? ' done-item' : '') + '"><span class="task-box' + (done ? ' done' : '') +
          '" role="img" aria-label="' + (done ? 'erledigt' : 'offen') + '"></span>' + mdInline(task[2]);
      } else {
        html += '<li>' + mdInline(it.text);
      }
    }
    while (stack.length) html += '</li></' + stack.pop().tag + '>';
    return { html, next: i };
  }

  function mdBlocks(src, depth) {
    const lines = src.split('\n');
    let out = '';
    let i = 0;
    while (i < lines.length) {
      const line = lines[i];
      if (!line.trim()) { i++; continue; }
      let m;
      if ((m = line.match(RE_FENCE))) {
        // Codeblock (auch unvollstaendig waehrend des Streamens)
        const ind = m[1].length;
        const ch = m[2][0];
        const len = m[2].length;
        const buf = [];
        i++;
        while (i < lines.length) {
          const t = lines[i].trim();
          if (t.length >= len && t === ch.repeat(t.length)) { i++; break; }
          buf.push(stripIndent(lines[i], ind));
          i++;
        }
        out += codeBlock(buf.join('\n'), m[3]);
        continue;
      }
      if ((m = line.match(RE_HEAD))) {
        const n = m[1].length;
        out += '<h' + n + '>' + mdInline(m[2]) + '</h' + n + '>';
        i++;
        continue;
      }
      if (RE_HR.test(line)) { out += '<hr>'; i++; continue; }
      if (RE_QUOTE.test(line)) {
        const buf = [];
        while (i < lines.length && RE_QUOTE.test(lines[i])) { buf.push(lines[i].replace(RE_QUOTE, '')); i++; }
        const inner = depth < 3 ? mdBlocks(buf.join('\n'), depth + 1) : '<p>' + mdInline(buf.join('\n')) + '</p>';
        out += '<blockquote>' + inner + '</blockquote>';
        continue;
      }
      if (isTableStart(lines, i)) {
        const r = mdTable(lines, i);
        out += r.html;
        i = r.next;
        continue;
      }
      if (RE_LIST.test(line)) {
        const r = mdList(lines, i);
        out += r.html;
        i = r.next;
        continue;
      }
      // Absatz: bis Leerzeile oder neuer Block
      const buf = [line];
      i++;
      while (i < lines.length && lines[i].trim() && !startsBlock(lines, i)) { buf.push(lines[i]); i++; }
      out += '<p>' + mdInline(buf.join('\n')) + '</p>';
    }
    return out;
  }

  function renderMarkdown(text) {
    const src = String(text == null ? '' : text)
      .replace(/\r\n?/g, '\n')
      .replace(/[\u0001\u0002]/g, ''); // Platzhalter-Zeichen gehoeren uns
    return mdBlocks(src, 0);
  }

  // =====================================================================
  // Novas Sphaere – ihr lebendiges Gesicht (Leinwand, ohne Bibliotheken)
  //  * EINE gemeinsame requestAnimationFrame-Schleife fuer alle Sphaeren. Sie ruht,
  //    wenn das Fenster verborgen ist oder keine lebende Sphaere zu sehen ist.
  //  * Alle Sphaeren zeigen denselben Zustand ("Gemuet"): atmen, nachdenken,
  //    arbeiten (Ring), schreiben (Pulse), sprechen, zuhoeren (Pegel), Rueckfrage ...
  //  * Pro Bild nur Zeichnen auf den Leinwaenden – kein Layout, kein DOM. Die Leinwand-
  //    groesse wird nur nach einer Groessenaenderung neu gesetzt (ResizeObserver).
  //  * Ruhige Stellen (aeltere Antworten, weniger Bewegung) zeigen ein Standbild, das
  //    einmal gezeichnet und als CSS-Bild (--orb-still) benutzt wird.
  // =====================================================================
  const sphere = (() => {
    const TAU = Math.PI * 2;
    const clampN = (v, a, b) => Math.min(b, Math.max(a, v));
    const root = document.documentElement;
    const motionQ = window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : { matches: false };
    const darkQ = window.matchMedia ? window.matchMedia('(prefers-color-scheme: dark)') : null;
    const canvasOk = (() => {
      try { return !!document.createElement('canvas').getContext('2d'); } catch (_) { return false; }
    })();
    const F = 1.8;      // Leinwand = 1,8 x Platz der Sphaere: das Leuchten laeuft weich aus
    const FILL = 0.42;  // Radius der Kugel im Verhaeltnis zum Platz
    // amp/speed = Form, breathe/rate = Atmen, gain = Pegel, glow/bright = Leuchten,
    // spin = kreisende Boegen, ring = Arbeits-Ring, wander = wanderndes Licht, talk = Sprechen,
    // hue = Farbverschiebung, warn = Richtung Warnfarbe (Rueckfrage)
    const PRESET = {
      idle: { amp: 0.03, speed: 0.5, breathe: 0.075, rate: 1.45, gain: 0.3, glow: 0.52, bright: 0, spin: 0, ring: 0, wander: 0, talk: 0, hue: 0, warn: 0 },
      starting: { amp: 0.022, speed: 0.5, breathe: 0.03, rate: 1.7, gain: 0.25, glow: 0.45, bright: 0, spin: 0.6, ring: 0, wander: 0, talk: 0, hue: 0, warn: 0 },
      listening: { amp: 0.026, speed: 0.55, breathe: 0.04, rate: 1.7, gain: 0.6, glow: 0.55, bright: 0, spin: 0, ring: 0, wander: 0, talk: 0, hue: 0, warn: 0 },
      hearing: { amp: 0.045, speed: 1.15, breathe: 0.012, rate: 2, gain: 1.2, glow: 0.9, bright: 0.1, spin: 0, ring: 0, wander: 0, talk: 0, hue: -46, warn: 0 },
      recognizing: { amp: 0.03, speed: 0.9, breathe: 0.02, rate: 2, gain: 0.25, glow: 0.62, bright: 0.04, spin: 1, ring: 0, wander: 0, talk: 0, hue: -18, warn: 0 },
      thinking: { amp: 0.036, speed: 0.78, breathe: 0.035, rate: 2.1, gain: 0.2, glow: 0.74, bright: 0.12, spin: 0, ring: 0, wander: 1, talk: 0, hue: 30, warn: 0 },
      working: { amp: 0.036, speed: 0.88, breathe: 0.035, rate: 2.1, gain: 0.2, glow: 0.78, bright: 0.12, spin: 0, ring: 1, wander: 1, talk: 0, hue: 46, warn: 0 },
      writing: { amp: 0.032, speed: 0.72, breathe: 0.03, rate: 1.8, gain: 0.2, glow: 0.7, bright: 0.07, spin: 0, ring: 0, wander: 0.45, talk: 0, hue: 12, warn: 0 },
      speaking: { amp: 0.04, speed: 1, breathe: 0.02, rate: 1.8, gain: 0.1, glow: 0.88, bright: 0.08, spin: 0, ring: 0, wander: 0, talk: 1, hue: -62, warn: 0 },
      asking: { amp: 0.03, speed: 0.6, breathe: 0.11, rate: 3.1, gain: 0.2, glow: 0.74, bright: 0.04, spin: 0, ring: 0, wander: 0, talk: 0, hue: 0, warn: 1 },
    };
    const KEYS = Object.keys(PRESET.idle);
    const MOTION = {
      ruhig: { sp: 0.6, am: 0.55, ki: 0.6 },
      normal: { sp: 1, am: 1, ki: 1 },
      lebhaft: { sp: 1.45, am: 1.6, ki: 1.35 },
    };
    const look = { mode: 'sphaere', color: '', motion: 'normal', hue: 243, sat: 1, shift: 1, spread: 1, dl: 0, light: true, sp: 1, am: 1, ki: 1 };
    const S = {
      P: Object.assign({}, PRESET.idle), T: PRESET.idle, mood: 'idle',
      t: 0, tb: 0, tw: 0, ph: 0, lvl: 0, lvlT: 0, lvlAt: 0, prevLvl: 0,
      talkL: false, talkS: false, talkEnv: 0, kick: 0, pulseAt: 0, flinch: 0, flinchV: 0, flash: 0,
      err: 0, errV: 0, ripples: [], lastRipple: 0, e: 0, hue: 243, sat: 1, spread: 1,
    };
    const slots = new Map();   // Platz-Element -> Sphaere
    const byCanvas = new Map(); // Leinwand -> Sphaere
    let reduce = !!motionQ.matches;
    let raf = 0;
    let last = 0;
    let dirty = true;           // weniger Bewegung: nur bei Aenderung zeichnen
    let covered = false;        // Jarvis-Modus liegt ueber allem: andere Sphaeren nicht zeichnen
    let scopeEl = null;         // offenes Fenster (Einrichtung, Profil): nur Sphaeren darin zeichnen
    let latestEl = null;
    let stillKey = '';
    let lastDpr = window.devicePixelRatio || 1;

    const io = canvasOk && window.IntersectionObserver ? new IntersectionObserver((entries) => {
      for (const en of entries) {
        const s = byCanvas.get(en.target);
        if (!s) continue;
        s.vis = en.isIntersecting;
        if (s.vis) { s.need = true; wake(); }
      }
    }) : null;
    const ro = canvasOk && window.ResizeObserver ? new ResizeObserver((entries) => {
      for (const en of entries) {
        const s = byCanvas.get(en.target);
        if (!s) continue;
        s.cssW = en.contentRect.width;
        s.cssH = en.contentRect.height;
        s.need = true;
      }
      dirty = true;
      wake();
    }) : null;

    const hsla = (hh, s, l, a) => 'hsla(' + hh.toFixed(1) + ',' + clampN(s, 0, 100).toFixed(1) + '%,' +
      clampN(l, 0, 100).toFixed(1) + '%,' + clampN(a, 0, 1).toFixed(3) + ')';
    /** Farbton a -> b auf dem kuerzeren Weg (k = 0..1). */
    function mixHue(a, b, k) {
      if (k <= 0) return a;
      const d = ((((b - a) % 360) + 540) % 360) - 180;
      return a + d * clampN(k, 0, 1);
    }

    // ---------- Zeichnen ----------
    const XS = new Float32Array(96);
    const YS = new Float32Array(96);
    function outline(ctx, n, cx, cy, R, amp, tt) {
      ctx.beginPath();
      if (amp < 0.0004) { ctx.arc(cx, cy, R, 0, TAU); return; }
      for (let i = 0; i < n; i++) {
        const a = (i / n) * TAU;
        const d = 1 + amp * (0.5 * Math.sin(3 * a + tt * 1.3) + 0.32 * Math.sin(5 * a - tt * 1.75 + 1.7) +
          0.18 * Math.sin(2 * a + tt * 0.9 + 4.1));
        XS[i] = cx + Math.cos(a) * R * d;
        YS[i] = cy + Math.sin(a) * R * d;
      }
      // weich: Kurven durch die Mittelpunkte
      ctx.moveTo((XS[n - 1] + XS[0]) / 2, (YS[n - 1] + YS[0]) / 2);
      for (let i = 0; i < n; i++) {
        const j = (i + 1) % n;
        ctx.quadraticCurveTo(XS[i], YS[i], (XS[i] + XS[j]) / 2, (YS[i] + YS[j]) / 2);
      }
      ctx.closePath();
    }

    function lobe(ctx, x, y, r, color) {
      const g = ctx.createRadialGradient(x, y, 0, x, y, r);
      g.addColorStop(0, color);
      g.addColorStop(1, 'rgba(0,0,0,0)');
      ctx.fillStyle = g;
      ctx.fillRect(x - r, y - r, r * 2, r * 2);
    }

    /** Eine Sphaere zeichnen. s = Leinwand + Masse, M = Zustand (gemeinsam oder Standbild). */
    function paint(s, M) {
      const ctx = s.ctx;
      const W = s.W;
      const H = s.H;
      const dpr = s.dpr;
      const cx = W / 2;
      const cy = H / 2;
      const half = Math.min(W, H) / 2;
      const R0 = (Math.min(W, H) / s.f) * s.fill;
      const P = M.P;
      const b = s.boost;
      const e = M.e;
      const light = !s.dark && look.light;
      const sat = M.sat;
      const hue = M.hue;
      const hs = M.spread; // wie weit die Farben im Inneren auseinanderlaufen
      const dl = look.dl;   // helle Farbtoene (Gelb, Gruen) etwas dunkler – sonst wirken sie blass
      const R = R0 * (1 + Math.min(0.34, e * 0.42 * b) + M.flinch * Math.min(b, 1.4));
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.globalCompositeOperation = 'source-over';
      ctx.clearRect(0, 0, W, H);

      // 1. Leuchten (hell: zarter, dafuer ein weicher, farbiger Schatten)
      const ga = light ? 0.6 : 1;
      let g = ctx.createRadialGradient(cx, cy, R * 0.7, cx, cy, Math.min(half, R0 * (2.25 + e * 0.6 * b)));
      g.addColorStop(0, hsla(hue + 6 * hs, 92 * sat, (light ? 60 : 64) + dl * 0.5, (0.42 * P.glow + 0.32 * e) * ga));
      g.addColorStop(0.35, hsla(hue + 20 * hs, 90 * sat, 60 + dl * 0.5, (0.16 * P.glow + 0.14 * e) * ga));
      g.addColorStop(1, hsla(hue + 30 * hs, 85 * sat, 56, 0));
      ctx.fillStyle = g;
      ctx.fillRect(0, 0, W, H);
      if (M.flash > 0.02) {
        g = ctx.createRadialGradient(cx, cy, R * 0.8, cx, cy, Math.min(half, R * 1.7));
        g.addColorStop(0, 'hsla(24,95%,62%,' + (0.45 * M.flash).toFixed(3) + ')');
        g.addColorStop(1, 'hsla(24,95%,62%,0)');
        ctx.fillStyle = g;
        ctx.fillRect(0, 0, W, H);
      }
      if (light) {
        ctx.save();
        ctx.translate(cx, cy + R * 0.86);
        ctx.scale(1, 0.3);
        g = ctx.createRadialGradient(0, 0, 0, 0, 0, R * 1.0);
        g.addColorStop(0, hsla(hue + 24 * hs, 60 * sat, 30, 0.36));
        g.addColorStop(0.6, hsla(hue + 24 * hs, 60 * sat, 34, 0.12));
        g.addColorStop(1, hsla(hue + 24 * hs, 60 * sat, 34, 0));
        ctx.fillStyle = g;
        ctx.fillRect(-R * 1.1, -R * 1.1, R * 2.2, R * 2.2);
        ctx.restore();
      }

      // 2. Wellen (beim Sprechen, bei lauter Stimme, nach einer Antwort)
      for (const rp of M.ripples) {
        const k = rp.age / rp.life;
        if (k >= 1) continue;
        ctx.beginPath();
        ctx.arc(cx, cy, R0 * (1.04 + k * 0.75), 0, TAU);
        ctx.lineWidth = Math.max(0.6 * dpr, R0 * 0.0085 * (1 + 1.6 * (1 - k)));
        ctx.strokeStyle = hsla(hue + rp.shift * hs, 90 * sat, light ? 52 : 72, rp.s * (1 - k) * (1 - k) * 0.55);
        ctx.stroke();
      }

      // 3. Koerper: tiefer Verlauf, das Licht wandert beim Nachdenken
      const amp = P.amp * (0.7 + e * 1.6) * look.am * (1 + (b - 1) * 0.6);
      outline(ctx, s.n, cx, cy, R, amp, M.tb);
      const wx = cx + (Math.cos(M.tw * 0.8) * 0.34 * P.wander - 0.2 * (1 - P.wander)) * R;
      const wy = cy + (Math.sin(M.tw * 1.1) * 0.3 * P.wander - 0.26 * (1 - P.wander)) * R;
      const lift = P.bright * 7 + M.kick * 6;
      const dk = light ? 3 : 0;
      g = ctx.createRadialGradient(wx, wy, R * 0.02, cx + R * 0.06, cy + R * 0.08, R * 1.1);
      g.addColorStop(0, hsla(hue - 14 * hs, 95 * sat, 80 + lift * 0.6 + dl * 0.4, 1));
      g.addColorStop(0.28, hsla(hue - 4 * hs, 90 * sat, 64 + lift - dk + dl, 1));
      g.addColorStop(0.68, hsla(hue + 16 * hs, 84 * sat, 48 - dk + dl, 1));
      g.addColorStop(1, hsla(hue + 30 * hs, 82 * sat, 30 - dk + dl * 0.6, 1));
      ctx.fillStyle = g;
      ctx.fill();

      // 4. im Inneren: wirbelnde Lichter, Fehler-Schimmer, Volumen, Gegenlicht am Rand, Glanz
      ctx.save();
      ctx.clip();
      ctx.globalCompositeOperation = 'lighter';
      const tl = M.tb;
      lobe(ctx, cx + Math.cos(tl * 0.63 + 1) * R * 0.34, cy + Math.sin(tl * 0.81) * R * 0.3, R * 0.72,
        hsla(hue - 52 * hs, 96 * sat, 58 + dl * 0.5, 0.34 + 0.3 * e));
      lobe(ctx, cx + Math.cos(tl * 0.47 + 3.4) * R * 0.38, cy + Math.sin(tl * 0.59 + 2) * R * 0.34, R * 0.66,
        hsla(hue + 58 * hs, 92 * sat, 60 + dl * 0.5, 0.28 + 0.26 * e));
      lobe(ctx, cx + Math.cos(tl * 0.36 + 5.1) * R * 0.18, cy + Math.sin(tl * 0.44 + 4) * R * 0.2, R * 0.5,
        hsla(hue - 18 * hs, 100 * sat, 72, 0.16 + 0.22 * e + M.kick * 0.18));
      ctx.globalCompositeOperation = 'source-over';
      if (M.errV > 0.02) {
        ctx.fillStyle = 'hsla(354,86%,54%,' + (0.5 * M.errV).toFixed(3) + ')';
        ctx.fillRect(cx - R * 1.4, cy - R * 1.4, R * 2.8, R * 2.8);
      }
      // Volumen: unten rechts dunkler
      g = ctx.createRadialGradient(cx - R * 0.3, cy - R * 0.36, R * 0.2, cx, cy, R * 1.1);
      g.addColorStop(0, 'rgba(0,0,0,0)');
      g.addColorStop(0.7, light ? 'rgba(14,8,48,0.08)' : 'rgba(6,6,24,0.1)');
      g.addColorStop(1, light ? 'rgba(14,8,48,0.36)' : 'rgba(6,6,24,0.48)');
      ctx.fillStyle = g;
      ctx.fillRect(cx - R * 1.4, cy - R * 1.4, R * 2.8, R * 2.8);
      // Gegenlicht: feine, helle Sichel am Rand unten rechts (wie Glas)
      ctx.globalCompositeOperation = 'lighter';
      g = ctx.createRadialGradient(cx - R * 0.1, cy - R * 0.13, R * 0.97, cx - R * 0.1, cy - R * 0.13, R * 1.15);
      g.addColorStop(0, hsla(hue - 40 * hs, 100 * sat, 70, 0));
      g.addColorStop(0.5, hsla(hue - 40 * hs, 100 * sat, 72, 0.08));
      g.addColorStop(1, hsla(hue - 40 * hs, 100 * sat, 78, 0.34 + 0.2 * P.glow));
      ctx.fillStyle = g;
      ctx.fillRect(cx - R * 1.4, cy - R * 1.4, R * 2.8, R * 2.8);
      ctx.globalCompositeOperation = 'source-over';
      // Glanz: weich und breit, dazu ein klarer Lichtpunkt
      lobe(ctx, cx - R * 0.34, cy - R * 0.42, R * 0.56, 'rgba(255,255,255,0.32)');
      ctx.save();
      ctx.translate(cx - R * 0.38, cy - R * 0.46);
      ctx.rotate(-0.7);
      ctx.scale(1, 0.62);
      g = ctx.createRadialGradient(0, 0, 0, 0, 0, R * 0.2);
      g.addColorStop(0, 'rgba(255,255,255,0.85)');
      g.addColorStop(0.45, 'rgba(255,255,255,0.35)');
      g.addColorStop(1, 'rgba(255,255,255,0)');
      ctx.fillStyle = g;
      ctx.fillRect(-R * 0.2, -R * 0.2, R * 0.4, R * 0.4);
      ctx.restore();
      ctx.restore();
      ctx.lineWidth = Math.max(0.5 * dpr, R0 * 0.0052);
      ctx.strokeStyle = light ? hsla(hue + 24 * hs, 60 * sat, 30, 0.2) : hsla(hue - 30 * hs, 80 * sat, 82, 0.18);
      ctx.stroke();

      // 5. Nova-Glanz: ein feiner 4-strahliger Sternfunke statt kreisender Jarvis-Boegen.
      //    Immer leise da (gibt dem Orb den Stern-Charakter), heller beim Denken/Sprechen/Erkennen.
      {
        const shine = 0.26 + 0.42 * P.glow + 1.1 * e + 0.9 * M.kick + 0.5 * P.bright + 0.7 * P.spin;
        if (shine > 0.04) {
          const l = light ? 66 : 90;
          const lang = R0 * (1.46 + 0.5 * Math.min(1.3, e * b) + 0.2 * P.spin);
          const kurz = lang * 0.52;
          const dicke = Math.max(1 * dpr, R0 * 0.05);
          ctx.save();
          ctx.translate(cx, cy);
          ctx.globalCompositeOperation = 'lighter';
          // kurze Diagonalstrahlen (x), dann die langen Hauptstrahlen (+)
          const strahlen = [[Math.PI / 4, kurz, 0.5], [-Math.PI / 4, kurz, 0.5], [0, lang, 1], [Math.PI / 2, lang, 1]];
          for (const [ang, len, w] of strahlen) {
            ctx.rotate(ang);
            const g = ctx.createLinearGradient(-len, 0, len, 0);
            const a = Math.min(0.5, (w === 1 ? 0.2 : 0.12) * shine);
            g.addColorStop(0, hsla(hue, 92 * sat, l, 0));
            g.addColorStop(0.5, hsla(hue - 8 * hs, 96 * sat, l, a));
            g.addColorStop(1, hsla(hue, 92 * sat, l, 0));
            ctx.fillStyle = g;
            ctx.beginPath();
            ctx.moveTo(-len, 0);
            ctx.lineTo(0, -dicke * w);
            ctx.lineTo(len, 0);
            ctx.lineTo(0, dicke * w);
            ctx.closePath();
            ctx.fill();
            ctx.rotate(-ang);
          }
          // heiss leuchtender Kernpunkt
          const cg = ctx.createRadialGradient(0, 0, 0, 0, 0, R0 * 0.6);
          cg.addColorStop(0, 'rgba(255,255,255,' + Math.min(0.85, 0.38 + 0.5 * shine).toFixed(3) + ')');
          cg.addColorStop(0.45, hsla(hue, 96 * sat, 86, Math.min(0.5, 0.26 * shine)));
          cg.addColorStop(1, hsla(hue, 96 * sat, 80, 0));
          ctx.fillStyle = cg;
          ctx.beginPath();
          ctx.arc(0, 0, R0 * 0.6, 0, TAU);
          ctx.fill();
          ctx.restore();
        }
      }
      // 6. feiner, umlaufender Ring (arbeitet mit Werkzeugen)
      if (P.ring > 0.02) {
        const rr = R0 * (s.small ? 1.25 : 1.3);
        const l = light ? 48 : 82;
        const lw = Math.max(0.9 * dpr, R0 * 0.0064);
        ctx.save();
        ctx.translate(cx, cy);
        ctx.lineWidth = lw;
        if (!s.small) ctx.setLineDash([1.6 * dpr, 7 * dpr]);
        ctx.strokeStyle = hsla(hue + 20 * hs, 85 * sat, l, (s.small ? 0.22 : 0.5) * P.ring);
        ctx.beginPath();
        ctx.arc(0, 0, rr, 0, TAU);
        ctx.stroke();
        ctx.setLineDash([]);
        const ba = M.t * 1.5;
        if (ctx.createConicGradient) {
          // Schweif hinter dem Lichtpunkt
          const tail = 1.8;
          const cg = ctx.createConicGradient(ba - tail, 0, 0);
          cg.addColorStop(0, hsla(hue + 20 * hs, 95 * sat, l, 0));
          cg.addColorStop(tail / TAU, hsla(hue + 20 * hs, 95 * sat, l, 0.85 * P.ring));
          cg.addColorStop(tail / TAU + 0.002, hsla(hue + 20 * hs, 95 * sat, l, 0));
          ctx.strokeStyle = cg;
          ctx.lineWidth = lw * 1.5;
          ctx.lineCap = 'round';
          ctx.beginPath();
          ctx.arc(0, 0, rr, ba - tail, ba);
          ctx.stroke();
        }
        ctx.fillStyle = hsla(hue + 20 * hs, 95 * sat, light ? 52 : 86, 0.95 * P.ring);
        if (!s.small) {
          ctx.shadowColor = hsla(hue + 20 * hs, 95 * sat, 70, 0.9 * P.ring);
          ctx.shadowBlur = 10 * dpr;
        }
        ctx.beginPath();
        ctx.arc(Math.cos(ba) * rr, Math.sin(ba) * rr, clampN(R0 * 0.022, 1.1 * dpr, 2.6 * dpr), 0, TAU);
        ctx.fill();
        ctx.restore();
      }
    }

    // ---------- Zustand pro Bild (einmal fuer alle Sphaeren) ----------
    function step(dt, now) {
      const P = S.P;
      const T = S.T;
      if (reduce) {
        for (const key of KEYS) P[key] = T[key];
        S.lvl = S.lvlT = 0;
        S.talkEnv = S.kick = S.flinch = S.flinchV = S.flash = S.err = 0;
        S.ripples.length = 0;
      } else {
        const k = 1 - Math.exp(-dt * 4.5);
        for (const key of KEYS) P[key] += (T[key] - P[key]) * k;
        S.t += dt;
        S.tb += dt * P.speed * look.sp;   // Form und innere Lichter (eigene Uhr: kein Ruck bei Tempowechsel)
        S.tw += dt * look.sp;             // wanderndes Licht
        S.ph += dt * P.rate * look.sp;    // Atmen
        if (now - S.lvlAt > 320) S.lvlT *= Math.exp(-dt * 5);
        S.lvl += (S.lvlT - S.lvl) * (1 - Math.exp(-dt * (S.lvlT > S.lvl ? 22 : 5)));
        const talking = S.talkL || S.talkS;
        S.talkEnv += ((talking ? 1 : P.talk > 0.5 ? 0.35 : 0) - S.talkEnv) * (1 - Math.exp(-dt * 6));
        S.kick *= Math.exp(-dt * 5.5);
        const acc = -150 * S.flinch - 13 * S.flinchV;
        S.flinchV += acc * dt;
        S.flinch += S.flinchV * dt;
        S.flash *= Math.exp(-dt * 3.2);
        S.err *= Math.exp(-dt * 2.4);
        if (S.err < 0.01) S.err = 0;
        for (let i = S.ripples.length - 1; i >= 0; i--) {
          const rp = S.ripples[i];
          rp.age += dt;
          if (rp.age >= rp.life) S.ripples.splice(i, 1);
        }
        // Wellen: beim Sprechen im Rhythmus, beim Zuhoeren bei lauter Stimme
        if (talking && now - S.lastRipple > 560) { ripple(1.5, 0.8, -20); S.lastRipple = now; }
        if (P.gain > 0.9 && S.lvl > 0.42 && S.prevLvl <= 0.42 && now - S.lastRipple > 220) {
          ripple(1.2, Math.min(1, S.lvl + 0.2), 0);
          S.lastRipple = now;
        }
      }
      S.prevLvl = S.lvl;
      const syl = S.talkEnv * Math.max(0, 0.55 + 0.45 * Math.sin(S.t * 10.6) * Math.sin(S.t * 3.7 + 1.1));
      S.e = P.breathe * (0.5 + 0.5 * Math.sin(S.ph)) + S.lvl * P.gain * 0.5 + syl * 0.13 * P.talk + S.kick * 0.16 * look.ki;
      let hue = look.hue + P.hue * look.shift;
      if (!reduce) hue += 7 * Math.sin(S.t * 0.21); // sanftes Farbschimmern
      hue = mixHue(hue, 38, P.warn * 0.92);
      S.errV = S.err > 0 ? S.err * (0.62 + 0.38 * Math.sin(S.t * 38)) : 0;
      S.hue = mixHue(hue, 354, S.errV * 0.85);
      S.sat = look.sat + (1 - look.sat) * Math.max(P.warn, S.errV);
      S.spread = look.spread * (1 - 0.55 * Math.max(P.warn, S.errV));
    }

    function ripple(life, strength, shift) {
      if (reduce) return;
      S.ripples.push({ age: 0, life, s: strength, shift });
      if (S.ripples.length > 6) S.ripples.shift();
    }

    // ---------- Leinwaende ----------
    function size(s) {
      s.need = false;
      if (!ro) {
        const r = s.cv.getBoundingClientRect(); // ohne ResizeObserver (alt): selten
        s.cssW = r.width;
        s.cssH = r.height;
      }
      const slotCss = Math.min(s.cssW, s.cssH) / s.f;
      s.boost = s.small ? clampN(56 / Math.max(1, slotCss), 1, 2) : 1;
      s.dpr = Math.min(s.small ? 3 : 2, window.devicePixelRatio || 1);
      // Jarvis: bis 688 CSS-px Leinwand (430 px Platz x 1,6) -> bei 2-facher Pixeldichte 1376 Pixel
      const cap = s.small ? 900 : 1400;
      const w = Math.max(0, Math.min(cap, Math.round(s.cssW * s.dpr)));
      const hh = Math.max(0, Math.min(cap, Math.round(s.cssH * s.dpr)));
      if (w !== s.W || hh !== s.H) { s.W = s.cv.width = w; s.H = s.cv.height = hh; }
    }

    function frame(now) {
      raf = 0;
      if (document.hidden) return;
      const dt = last ? Math.min(0.05, (now - last) / 1000) : 1 / 60;
      last = now;
      const dpr = window.devicePixelRatio || 1;
      if (dpr !== lastDpr) { lastDpr = dpr; for (const s of slots.values()) s.need = true; }
      step(dt, now);
      let any = false;
      for (const s of slots.values()) {
        if (!s.live || !s.vis || (covered && !s.jarvis)) continue;
        if (scopeEl && !s.jarvis && !scopeEl.contains(s.el)) continue; // liegt hinter dem Fenster
        any = true;
        if (s.need) size(s);
        if (!s.W || !s.H) continue;
        paint(s, S);
        if (!s.drawn) {
          s.drawn = true;
          if (!s.jarvis) s.el.classList.add('drawn');
        }
      }
      dirty = false;
      if (any && !reduce) raf = requestAnimationFrame(frame);
    }

    function wake() {
      if (raf || document.hidden) return;
      last = 0;
      raf = requestAnimationFrame(frame);
    }

    /** Lebt die Sphaere an diesem Platz gerade (Leinwand) – oder zeigt sie ein Standbild? */
    function apply(s) {
      const eff = canvasOk && s.want && (s.jarvis || (look.mode === 'sphaere' && !reduce));
      if (eff === s.live) return;
      s.live = eff;
      if (eff) {
        if (!s.cv) {
          s.cv = document.createElement('canvas');
          s.cv.className = 'orb-cv';
          s.cv.setAttribute('aria-hidden', 'true');
          s.el.append(s.cv);
        }
        if (!s.ctx) s.ctx = s.cv.getContext('2d');
        if (!s.ctx) { s.live = false; return; }
        s.need = true;
        s.drawn = false;
        s.vis = !io;
        byCanvas.set(s.cv, s);
        if (io) io.observe(s.cv);
        if (ro) ro.observe(s.cv);
        if (!s.jarvis) s.el.classList.add('live');
        dirty = true;
        wake();
      } else if (s.cv) {
        if (io) io.unobserve(s.cv);
        if (ro) ro.unobserve(s.cv);
        byCanvas.delete(s.cv);
        if (!s.jarvis) {
          s.cv.remove();
          s.cv = null;
          s.ctx = null;
          s.W = s.H = 0;
          s.el.classList.remove('live', 'drawn');
        }
      }
    }

    function slot(el, o) {
      if (!el || slots.has(el)) return;
      o = o || {};
      const jarvis = !!o.jarvis;
      const s = {
        el, cv: jarvis ? el : null, ctx: null, want: o.live !== false, jarvis, small: !jarvis,
        f: jarvis ? 1.6 : F, fill: jarvis ? 0.272 : FILL, dark: jarvis, n: jarvis ? 72 : 48,
        boost: 1, vis: !io, cssW: 0, cssH: 0, W: 0, H: 0, dpr: 1, need: true, drawn: false, live: false,
      };
      slots.set(el, s);
      apply(s);
    }

    function unslot(el) {
      const s = slots.get(el);
      if (!s) return;
      s.want = false;
      apply(s);
      slots.delete(el);
    }

    // ---------- Farbe, Thema, Standbild ----------
    function readLook() {
      const bg = hexRgb(cssColor('--bg', '#f7f7f9'));
      look.light = lum(bg) > 0.35;
      const own = look.color;
      const hex = own || cssColor('--accent', '#4f46e5');
      const [hh, s, l] = rgbHsl(hexRgb(hex));
      if (own) {
        look.hue = s < 0.04 ? 225 : hh;       // reines Grau: kuehles Silber statt rotstichig (Farbton 0)
        look.sat = clampN(s / 0.55, 0.06, 1); // eigene Farbe: auch Silber/Grau moeglich
      } else {
        look.hue = s < 0.12 ? 243 : hh;    // grau -> Standard (Indigo)
        look.sat = 1;
      }
      // Indigo: volle Farbwechsel wie im Jarvis-Modus; eigene Farben behalten ihren Charakter
      const indigo = Math.abs(mixHue(look.hue, 243, 1) - look.hue) < 25 && !own;
      look.shift = indigo ? 1 : 0.6;
      // Farbverlauf im Inneren: beim Indigo bunt (wie im Jarvis-Modus), eigene Farben bleiben bei sich
      look.spread = indigo ? 1 : own ? 0.38 : 0.55;
      // gleiche Helligkeit wirkt bei Gelb/Gruen viel heller als bei Indigo: ausgleichen
      const bright = lum(hslRgb(look.hue, 0.9 * look.sat, 0.6)) - lum(hslRgb(243, 0.9, 0.6));
      look.dl = clampN(-bright * 30, -13, 0);
      // eigene Farbe: auch ihre Helligkeit zaehlt (Schwarz, Dunkelblau -> dunkler; Weiss, Hellblau -> heller)
      if (own) look.dl = clampN(look.dl + (l - 0.5) * 60, -26, 20);
      const m = pick(MOTION, look.motion) || MOTION.normal;
      look.sp = m.sp;
      look.am = m.am;
      look.ki = m.ki;
      root.style.setProperty('--orb-a', hsla(look.hue, 86 * look.sat, 64 + look.dl * 0.8, 1));
      root.style.setProperty('--orb-b', hsla(look.hue + 30 * look.spread, 78 * look.sat, 42 + look.dl * 0.8, 1));
    }

    function stillState() {
      const P = Object.assign({}, PRESET.idle);
      return {
        P, e: 0.03, hue: look.hue, sat: look.sat, spread: look.spread, flinch: 0, flash: 0, errV: 0, kick: 0, ripples: [],
        t: 0, tb: 2.3, tw: 0,
      };
    }

    function makeStill() {
      if (!canvasOk) return;
      const key = look.hue.toFixed(1) + '|' + look.sat.toFixed(2) + '|' + look.spread + '|' + look.dl.toFixed(1) + '|' + (look.light ? 'l' : 'd');
      if (key === stillKey) return;
      const px = 140 * 2;
      const w = Math.round(px * F);
      const cv = document.createElement('canvas');
      cv.width = cv.height = w;
      const ctx = cv.getContext('2d');
      if (!ctx) return;
      const s = { ctx, W: w, H: w, dpr: 2, f: F, fill: FILL, dark: false, small: true, n: 72, boost: 1 };
      paint(s, stillState());
      let url = '';
      try {
        url = cv.toDataURL('image/webp', 0.92);
        if (!/^data:image\/webp/.test(url)) url = cv.toDataURL('image/png');
      } catch (_) { url = ''; }
      if (!url) return;
      stillKey = key;
      root.style.setProperty('--orb-still', 'url("' + url + '")');
      root.classList.add('orb-img');
    }

    function refresh() {
      readLook();
      makeStill();
      dirty = true;
      wake();
    }

    function relayout() {
      reduce = !!motionQ.matches;
      root.classList.toggle('orb-on', look.mode === 'sphaere');
      root.classList.toggle('orb-calm', reduce);
      for (const s of slots.values()) apply(s);
      dirty = true;
      wake();
    }

    const onMq = (q, fn) => {
      if (!q) return;
      if (typeof q.addEventListener === 'function') q.addEventListener('change', fn);
      else if (typeof q.addListener === 'function') q.addListener(fn);
    };
    onMq(motionQ, relayout);
    onMq(darkQ, () => refresh());
    document.addEventListener('visibilitychange', () => {
      if (document.hidden) { if (raf) cancelAnimationFrame(raf); raf = 0; } else { dirty = true; wake(); }
    });
    root.classList.add('orb-on');
    root.dataset.nova = 'idle';
    if (reduce) root.classList.add('orb-calm');

    return {
      canvasOk,
      slot,
      unslot,
      /** Nur die Sphaere der neuesten Antwort lebt; aeltere zeigen das Standbild. */
      latest(el) {
        if (el === latestEl) return;
        if (latestEl) unslot(latestEl);
        latestEl = el || null;
        if (latestEl) slot(latestEl, { live: true });
      },
      mood(name) {
        const m = own(PRESET, name) ? name : 'idle';
        if (m === S.mood) return;
        S.mood = m;
        S.T = PRESET[m];
        root.dataset.nova = m; // auch fuer eigenes CSS: :root[data-nova="thinking"] …
        dirty = true;
        wake();
      },
      get current() { return S.mood; },
      level(v) {
        v = Number(v);
        if (!Number.isFinite(v)) return;
        S.lvlT = clampN(v, 0, 1);
        S.lvlAt = performance.now();
        wake();
      },
      kick(v) { S.kick = Math.min(1.4, S.kick + (v || 1) * 0.7); wake(); },
      /** Schreiben: kurzer Puls je Text-Stueck – ruhig, hoechstens ~3x pro Sekunde. */
      pulse() {
        const now = performance.now();
        if (now - S.pulseAt < 280) return;
        S.pulseAt = now;
        S.kick = Math.min(1, S.kick + 0.5);
        wake();
      },
      talk(src, on) {
        if (src === 'local') S.talkL = !!on; else S.talkS = !!on;
        wake();
      },
      /** Angehalten / unterbrochen: kurzes Zucken (mit Aufleuchten im Jarvis-Modus). */
      flinch(withFlash) {
        S.flinchV -= 2.4;
        if (withFlash) S.flash = 1;
        wake();
      },
      /** Fehler: kurzes roetliches Flackern. */
      flicker() { S.err = 1; wake(); },
      /** Fertig: sanftes Ausklingen. */
      settle() { ripple(1.7, 0.55, 12); S.kick = Math.min(1.2, S.kick + 0.35); wake(); },
      cover(on) { covered = !!on; dirty = true; wake(); },
      /** Ein Fenster liegt ueber dem Chat: Sphaeren dahinter ruhen (Standbild bis es zu ist). */
      scope(el) {
        el = el || null;
        if (el === scopeEl) return;
        scopeEl = el;
        dirty = true;
        wake();
      },
      jarvis(cv, on) {
        if (!slots.has(cv)) slot(cv, { jarvis: true, live: false });
        const s = slots.get(cv);
        if (on && !s.live) {
          S.lvl = S.lvlT = 0;
          S.ripples.length = 0;
        }
        s.want = !!on;
        apply(s);
        if (!on) S.talkL = false;
      },
      /** Aussehen: avatar sphaere|buchstabe, sphaere_farbe (Hex), bewegung ruhig|normal|lebhaft. */
      setLook(o) {
        o = o || {};
        look.mode = o.mode === 'buchstabe' ? 'buchstabe' : 'sphaere';
        look.color = o.color || '';
        look.motion = own(MOTION, o.motion) ? o.motion : 'normal';
        readLook();
        relayout();
        makeStill();
      },
      refresh,
      get mode() { return look.mode; },
    };
  })();

  // =====================================================================
  // Zustand & Seitenleiste
  // =====================================================================
  let state = {};
  // -- Parallele Chat-Spuren: die aktive Spur ist im Fenster sichtbar; andere laufen im Hintergrund
  //    weiter und melden sich ueber ihren Reiter (busy/neu). "haupt" = die urspruengliche Spur.
  let aktiveSpur = 'haupt';
  const spuren = new Map([['haupt', { id: 'haupt', name: 'Haupt', busy: false, unread: false }]]);
  function mitSpur(path) {   // GET-Adresse um ?spur=... ergaenzen (nur fuer Neben-Spuren)
    return aktiveSpur !== 'haupt'
      ? path + (path.includes('?') ? '&' : '?') + 'spur=' + encodeURIComponent(aktiveSpur) : path;
  }
  function spurBody(b) { b = b || {}; if (aktiveSpur !== 'haupt') b.spur = aktiveSpur; return b; }
  let busy = false;
  let wzBudget = { benutzt: 0, budget: 0 };  // Werkzeug-Budget-Skala fuer die Statuszeile
  let connected = false;
  let everConnected = false;
  let ended = false; // Ereignis "bye": die KI wurde beendet
  const pendingToggle = {};
  const pendingVal = {};   // Schalter, deren Aenderung gerade gesendet wird (Wert schon anzeigen)

  // Ebenen ueber dem Chat (Jarvis-Modus, Tour, Bestaetigung) – frueh, weil updateInert sie kennt
  const jvEl = byId('jarvis');
  const tourEl = byId('tour');
  const cmodal = byId('cmodal');
  const amodal = byId('amodal'); // AFK-Modus starten ("Ich bin weg")
  const fmodal = byId('fmodal'); // Feedback & Bewertung
  const fdialog = byId('fdialog');
  const lbEl = byId('lightbox'); // Grossansicht eines Bildes
  let chatTray = null;           // angehaengte Bilder im Chat (siehe "Bilder anhaengen")
  const jv = {
    open: false, starting: false, cancelStart: false, closing: false, closeTimer: 0, closeWaiters: [], left: false,
    leaveTimer: 0, openedAt: 0, state: 'starting', label: '', labelTimer: 0, working: false,
    live: null, setupText: '', setupFailed: false, focusBack: null, noteTimer: 0,
    words: [], heardFinal: false, heardStale: false, heardTimer: 0, subsTimer: 0,
  };
  const tour = {
    open: false, paused: false, loading: false, steps: [], i: 0, demo: false, waiting: false, sawBusy: false,
    waitTimer: 0, target: null, follow: 0, sbOpened: false, doneSent: false,
  };

  const app = byId('app');
  const msgs = byId('messages');
  const scroller = byId('chat-scroll');
  const emptyEl = byId('empty');
  const input = byId('input');
  const sendBtn = byId('send-btn');
  const stopBtn = byId('stop-btn');
  const hintNow = byId('hint-now');
  const micBtn = byId('mic-btn');
  const composer = byId('composer');

  const PROVIDERS = { deepseek: 'DeepSeek', anthropic: 'Claude (Anthropic)', claude: 'Claude (Anthropic)', gemini: 'Gemini (Google)', google: 'Gemini (Google)', openai: 'ChatGPT (OpenAI)', chatgpt: 'ChatGPT (OpenAI)', abliteration: 'Abliteration AI', venice: 'Venice AI', nanogpt: 'NanoGPT', openrouter: 'OpenRouter', groq: 'Groq (gratis & schnell)', mammouth: 'Mammouth AI (viele Modelle)', grok: 'Grok (xAI)', nvidia: 'NVIDIA (Nemotron)', ionos: 'IONOS', strata: 'Strata (lokal, gratis)', ollama: 'Ollama (kostenlos)' };
  const fmtInt = (n) => (Number(n) || 0).toLocaleString('de-DE');
  // Sparmodus-Regler in der Kosten-Karte: Stufe zeigen/aendern, geschaetzte Ersparnis dieser Sitzung
  function sparmodusZeigen(sp) {
    const sel = byId('sb-spar');
    if (!sel || !sp || !sp.stufe) return;
    if (document.activeElement !== sel && !sel.dataset.sendet) sel.value = sp.stufe;
    const g = byId('sb-gespart');
    const eur = Number(sp.gespart_eur) || 0;
    if (g) { g.hidden = !(eur > 0); g.textContent = eur > 0 ? 'gespart ' + fmtEur(eur) : ''; }
  }
  // Gehirn-Autopilot + Gegenprüfung (Seitenleiste): Stand zeigen, umstellen
  function autopilotZeigen(ap) {
    if (!ap) return;
    const a = byId('sb-auto'), g = byId('sb-gruendlich'), st = byId('sb-auto-stand');
    if (a && document.activeElement !== a && !a.dataset.sendet) a.value = ap.an ? 'an' : 'aus';
    if (g && document.activeElement !== g && !g.dataset.sendet) g.value = ap.gruendlich || 'aus';
    if (st) {
      const teile = ap.an && ap.art ? [ap.art + ' → ' + (ap.gehirn || '')] : [];
      st.hidden = !teile.length; st.textContent = teile.join(''); st.title = ap.grund || '';
    }
  }
  (function autopilotRegler() {
    const setzen = (el, key, wert, text) => async () => {
      el.dataset.sendet = '1';
      let r = null;
      try { r = await post('/api/einstellungen', { section: 'gehirnwahl', key, wert: wert() }); } catch (e) { r = null; }
      delete el.dataset.sendet;
      if (r && r.ok) toast(text(el.value), 'ok'); else toast((r && r.error) || 'Ließ sich nicht umstellen.', 'warn');
    };
    const a = byId('sb-auto'), g = byId('sb-gruendlich');
    if (a) a.addEventListener('change', setzen(a, 'aktiv', () => a.value === 'an', (v) => v === 'an'
      ? 'Autopilot an: passende Denk-Tiefe je Aufgabe, Ausweich-Gehirn bei Fehlern.'
      : 'Autopilot aus: immer das eingestellte Gehirn mit der eingestellten Denk-Tiefe.'));
    if (g) g.addEventListener('change', setzen(g, 'gruendlich', () => g.value, (v) => v === 'aus'
      ? 'Gegenprüfung aus.' : v === 'code' ? 'Bei Programmier-Aufgaben prüft ein anderes Gehirn Novas Arbeit.'
        : 'Ein anderes Gehirn prüft jede Arbeit (kostet einen Zusatz-Aufruf).'));
  })();
  (function sparmodusRegler() {
    const sel = byId('sb-spar');
    if (!sel) return;
    sel.addEventListener('change', async () => {
      const wert = sel.value;
      sel.dataset.sendet = '1';
      let r = null;
      try { r = await post('/api/einstellungen', { section: 'sparsam', key: 'stufe', wert }); } catch (e) { r = null; }
      delete sel.dataset.sendet;
      if (r && r.ok) {
        toast(wert === 'aus' ? 'Sparmodus aus – alles wird vollständig mitgeschickt.'
          : 'Sparmodus: ' + (r.label || wert) + ' – spart, ohne die Arbeit zu verschlechtern.', 'ok');
      } else {
        toast((r && r.error) || 'Der Sparmodus ließ sich nicht umstellen.', 'warn');
      }
    });
  })();

  function fmtEur(v) {
    v = Number(v) || 0;
    const d = v > 0 && v < 0.1 ? 4 : 2;
    return '≈ ' + v.toLocaleString('de-DE', { minimumFractionDigits: d, maximumFractionDigits: d }) + ' €';
  }
  const kiName = () => (state.name ? String(state.name) : 'KI');
  const initial = () => (kiName().trim().charAt(0) || 'K').toUpperCase();

  function setSwitch(btn, on) { btn.setAttribute('aria-checked', on ? 'true' : 'false'); }

  /** Bedeutung des Namens; ergeben die Anfangsbuchstaben den Namen (N-O-V-A), werden sie betont. */
  function fillMeaning(el, name, meaning) {
    el.replaceChildren();
    meaning = String(meaning || '').trim();
    el.hidden = !meaning;
    if (!meaning) return;
    const words = meaning.match(/[\p{L}\p{N}][\p{L}\p{N}'\u2019-]*/gu) || [];
    const letters = String(name || '').replace(/[^\p{L}\p{N}]/gu, '').toLowerCase();
    const spells = words.length > 1 && letters && words.map((w) => w.charAt(0)).join('').toLowerCase() === letters;
    if (!spells) { el.textContent = meaning; return; }
    // Text Stueck fuer Stueck als Textknoten (sicher), Anfangsbuchstaben in <b>
    const re = /[\p{L}\p{N}][\p{L}\p{N}'\u2019-]*/gu;
    let pos = 0;
    let m;
    while ((m = re.exec(meaning))) {
      if (m.index > pos) el.append(meaning.slice(pos, m.index));
      el.append(h('b', null, m[0].charAt(0)), m[0].slice(1));
      pos = m.index + m[0].length;
    }
    if (pos < meaning.length) el.append(meaning.slice(pos));
  }

  /** Farbe einer CSS-Variable als "#rrggbb" (fuer das Symbol im Fensterrahmen). */
  function cssColor(name, fallback) {
    const probe = h('span');
    probe.style.cssText = 'position:absolute;width:0;height:0;overflow:hidden;color:var(' + name + ')';
    document.body.append(probe);
    const c = getComputedStyle(probe).color || '';
    probe.remove();
    let m = c.match(/rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)/);
    let rgb = m ? [+m[1], +m[2], +m[3]] : null;
    if (!rgb && (m = c.match(/color\(srgb\s+([\d.]+)\s+([\d.]+)\s+([\d.]+)/))) rgb = [m[1] * 255, m[2] * 255, m[3] * 255];
    if (!rgb) return fallback;
    return '#' + rgb.map((x) => Math.max(0, Math.min(255, Math.round(x))).toString(16).padStart(2, '0')).join('');
  }

  function setFavicon(_letter) {
    // Nova-Symbol: ein leuchtender Stern (Nova = aufleuchtender Stern) auf verlaufendem Abzeichen.
    // Bewusst KEIN Buchstabe und kein Jarvis-Ring - ein eigenstaendiges, wiedererkennbares Zeichen.
    const a = cssColor('--grad-a', '#6366f1');
    const b = cssColor('--grad-b', '#a855f7');
    const svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">' +
      '<defs><linearGradient id="g" x1="0" y1="0" x2="1" y2="1">' +
      '<stop offset="0" stop-color="' + a + '"/><stop offset="1" stop-color="' + b + '"/></linearGradient>' +
      '<radialGradient id="c" cx="0.5" cy="0.5" r="0.5">' +
      '<stop offset="0" stop-color="#fff"/><stop offset="0.55" stop-color="#fff" stop-opacity="0.5"/>' +
      '<stop offset="1" stop-color="#fff" stop-opacity="0"/></radialGradient></defs>' +
      '<rect width="64" height="64" rx="18" fill="url(#g)"/>' +
      '<path d="M32 8 Q36 28 56 32 Q36 36 32 56 Q28 36 8 32 Q28 28 32 8 Z" fill="#fff"/>' +
      '<circle cx="32" cy="32" r="10" fill="url(#c)"/>' +
      '<path d="M48 11 Q49.4 17 55 18.5 Q49.4 20 48 26 Q46.6 20 41 18.5 Q46.6 17 48 11 Z" fill="#fff" opacity="0.9"/>' +
      '</svg>';
    byId('favicon').href = 'data:image/svg+xml,' + encodeURIComponent(svg);
  }

  let feierWeg = null;
  // ---- Update-Ladebildschirm (Owner-Wunsch 17.12.2026) ------------------------------------------------------------
  // "Dass man wirklich sieht, da wird jetzt was runtergeladen – und wie lange der ganze Vorgang ungefähr dauert, bis
  // man Nova wieder benutzen kann." Der Server meldet Schritt, Bytes, Tempo und eine ehrliche Restzeit
  // (assistant/update_fortschritt.py); beim Neustart schließt sich das Fenster kurz und kommt mit der neuen Version.
  const updL = { ov: null, pill: null, aus: false, stand: null };
  function updMb(b) {
    const mb = (Number(b) || 0) / 1048576;
    return mb.toLocaleString('de-DE', { maximumFractionDigits: mb < 10 ? 1 : 0 }) + ' MB';
  }
  function updPhaseDetail(p, st) {
    if (p.id === 'laden' && p.status === 'laeuft') {
      // Teil-Update (ab 3.1): erst vergleicht Nova ihre Dateien, dann steht fest, wie wenig zu laden ist.
      if (!st.gesamt && !st.geladen) return 'sucht, was sich geändert hat …';
      let t = st.gesamt ? updMb(st.geladen) + ' von ' + updMb(st.gesamt) : updMb(st.geladen);
      if (st.tempo) t += ' · ' + updMb(st.tempo) + '/s';
      return t;
    }
    if (p.id === 'laden' && p.status === 'fertig' && st.gesamt) return updMb(st.gesamt);
    if (p.id === 'pruefen' && p.status === 'laeuft') return 'Signatur des Entwicklers';
    if (p.id === 'entpacken' && p.status === 'laeuft') return 'neue Version wird abgelegt';
    if (p.id === 'neustart' && p.status === 'laeuft') return 'Fenster schließt sich kurz';
    return '';
  }
  function updLadenBauen() {
    const ov = h('div', 'updl-ov');
    ov.setAttribute('role', 'dialog');
    ov.setAttribute('aria-modal', 'true');
    ov.setAttribute('aria-labelledby', 'updl-titel');
    const karte = h('div', 'updl-karte');
    const kopf = h('div', 'updl-kopf');
    kopf.append(h('div', 'updl-ic'), h('div', 'updl-kt'));
    kopf.lastChild.append(h('div', 'updl-titel', 'Nova wird aktualisiert'), h('div', 'updl-ver', ''));
    kopf.querySelector('.updl-titel').id = 'updl-titel';
    kopf.firstChild.append(icon('download'));
    const balken = h('div', 'updl-balken');
    balken.setAttribute('role', 'progressbar');
    balken.setAttribute('aria-valuemin', '0');
    balken.setAttribute('aria-valuemax', '100');
    balken.append(h('div', 'updl-fuell'));
    const zeile = h('div', 'updl-zeile');
    zeile.append(h('span', 'updl-proz', '0 %'), h('span', 'updl-rest', ''));
    const liste = h('ol', 'updl-phasen');
    const hinweis = h('p', 'updl-hinweis', '');
    const knoepfe = h('div', 'updl-knoepfe');
    const weg = h('button', 'btn small secondary updl-weg', 'Ausblenden');
    weg.type = 'button';
    weg.addEventListener('click', () => { updL.aus = true; updLadenZeigen(updL.stand); });
    knoepfe.append(weg);
    karte.append(kopf, balken, zeile, liste, hinweis, knoepfe);
    ov.append(karte);
    document.body.append(ov);
    updL.ov = ov;
  }
  function updPillBauen() {
    const b = h('button', 'updl-pill');
    b.type = 'button';
    b.title = 'Update-Fortschritt zeigen';
    b.addEventListener('click', () => { updL.aus = false; updLadenZeigen(updL.stand); });
    document.body.append(b);
    updL.pill = b;
  }
  function updLadenWeg() {
    if (updL.ov) { updL.ov.remove(); updL.ov = null; }
    if (updL.pill) { updL.pill.remove(); updL.pill = null; }
    updL.stand = null;
    updL.aus = false;
  }
  function updLadenZeigen(st) {
    if (!st) return;
    updL.stand = st;
    if (!st.aktiv && !st.fehler) { updLadenWeg(); return; }
    const neustart = st.phase === 'neustart' && !st.fehler;
    if (neustart) updL.aus = false;                  // der Neustart soll nie unbemerkt passieren
    if (!updL.ov) updLadenBauen();
    const ov = updL.ov;
    ov.hidden = updL.aus && !st.fehler;
    ov.classList.toggle('fehler', !!st.fehler);
    ov.classList.toggle('neustart', neustart);
    const ziel = vshow(st.nach || '');
    ov.querySelector('.updl-titel').textContent = st.fehler ? 'Update nicht installiert'
      : neustart ? 'Nova startet neu …' : 'Nova wird aktualisiert';
    ov.querySelector('.updl-ver').textContent = (st.von ? vshow(st.von) + ' → ' : '') + ziel;
    const ic = ov.querySelector('.updl-ic');
    ic.replaceChildren(icon(st.fehler ? 'alertCircle' : neustart ? 'refresh' : 'download'));
    const proz = Math.max(0, Math.min(100, Number(st.prozent) || 0));
    ov.querySelector('.updl-fuell').style.width = proz + '%';
    ov.querySelector('.updl-balken').setAttribute('aria-valuenow', String(Math.round(proz)));
    ov.querySelector('.updl-proz').textContent = st.fehler ? '' : Math.round(proz) + ' %';
    ov.querySelector('.updl-rest').textContent = st.fehler ? ''
      : st.rest_s == null ? 'Restzeit wird berechnet …'
      : 'Noch ' + String(st.rest_text || '') + ', bis du Nova wieder benutzen kannst';
    const liste = ov.querySelector('.updl-phasen');
    liste.replaceChildren();
    for (const p of Array.isArray(st.phasen) ? st.phasen : []) {
      const li = h('li', 'updl-ph ' + String(p.status || 'offen'));
      const mark = h('span', 'updl-mark');
      if (p.status === 'fertig') mark.append(icon('check'));
      else if (p.status === 'laeuft' && !st.fehler) mark.append(h('span', 'spinner'));
      li.append(mark, h('span', 'updl-name', String(p.name || '')), h('span', 'updl-det', updPhaseDetail(p, st)));
      liste.append(li);
    }
    ov.querySelector('.updl-hinweis').textContent = st.fehler ? String(st.fehler)
      : neustart ? 'Alles ist geladen und geprüft. Das Fenster schließt sich gleich und öffnet sich mit der neuen '
        + 'Version wieder – du musst nichts tun.'
      : 'Deine Daten, Gespräche und Einstellungen bleiben erhalten. Erst wenn alles geladen und geprüft ist, '
        + 'startet Nova neu.';
    const weg = ov.querySelector('.updl-weg');
    weg.textContent = st.fehler ? 'Schließen' : 'Ausblenden';
    weg.hidden = neustart;
    weg.onclick = st.fehler ? () => updLadenWeg() : null;
    // kleine Anzeige unten rechts, solange die große ausgeblendet ist
    if (updL.aus && !st.fehler) {
      if (!updL.pill) updPillBauen();
      updL.pill.hidden = false;
      updL.pill.textContent = 'Update ' + Math.round(proz) + ' %' + (st.rest_s == null ? '' : ' · noch ' + st.rest_text);
    } else if (updL.pill) updL.pill.hidden = true;
  }

  function zeigeNeustart(grund) {
    // Der Premium-Modus hat sich geaendert - das Fenster schliesst gleich und oeffnet frisch.
    if (byId('neustart-overlay')) return;
    const text = grund === 'entzug'
      ? 'Dein Zugang wurde angepasst. Nova startet kurz neu, damit der neue Stand gilt …'
      : grund === 'update'
        ? 'Die neue Version ist da. Nova startet kurz neu und ist gleich wieder da …'
        : 'Der Modus hat sich geändert. Nova startet kurz neu …';
    const ov = document.createElement('div');
    ov.id = 'neustart-overlay';
    ov.style.cssText = 'position:fixed;inset:0;z-index:99999;display:flex;align-items:center;'
      + 'justify-content:center;background:rgba(10,12,16,.92);backdrop-filter:blur(4px);'
      + 'color:#e8ecf3;font-size:17px;text-align:center;padding:24px;';
    ov.innerHTML = '<div style="max-width:420px;line-height:1.5">'
      + '<div style="font-size:26px;margin-bottom:14px">↻</div>'
      + '<div>' + text + '</div></div>';
    document.body.appendChild(ov);
    try { setBusy(true); } catch (e) {}
  }

  // Cloud-Nova (Handy-App/Browser) laedt sich nach einem Update im selben Prozess neu: kurz ist der Server weg
  // (Render antwortet dann mit 502). Die Seite wartet, bis /gesund wieder "ok" sagt, und laedt sich erst dann neu -
  // sonst bliebe die Fehlerseite des Anbieters stehen.
  let cloudNeustartLaeuft = false;
  function cloudNeustartAbwarten() {
    zeigeNeustart('update');
    if (cloudNeustartLaeuft) return;
    cloudNeustartLaeuft = true;
    const start = Date.now();
    let wegGewesen = false;
    const pruefen = async () => {
      let ok = false;
      try {
        const r = await fetch('/gesund', { cache: 'no-store' });
        ok = r.ok && (await r.text()).trim() === 'ok';
      } catch (e) { ok = false; }
      if (!ok) wegGewesen = true;
      // Neu laden erst, wenn Nova nach dem Neustart wieder antwortet (nie auf die Fehlerseite)
      if (ok && (wegGewesen || Date.now() - start > 45000)) { location.reload(); return; }
      setTimeout(pruefen, wegGewesen ? 2000 : 1000);
    };
    setTimeout(pruefen, 1200);
  }

  // Nova legt einen Anruf bereit: Dialer mit der Nummer oeffnen - der Mensch drueckt selbst auf Anrufen.
  // Am Handy faengt die Nova-App den tel:-Link ab und zeigt den Dialer; am PC oeffnet das System den Dialer.
  function oeffneDialer(nummer) {
    const n = String(nummer || '').replace(/[^+0-9*#]/g, '');
    if (!n) return;
    try {
      const a = document.createElement('a');
      a.href = 'tel:' + n;
      a.style.display = 'none';
      document.body.appendChild(a);
      a.click();
      setTimeout(() => { try { a.remove(); } catch (e) {} }, 0);
    } catch (e) { /* egal - die Nummer steht auch in Novas Antwort */ }
  }

  // Konnektoren (externe Dienste / MCP): Katalog + aktive, Hinzufuegen/Entfernen/An-Aus/Vertrauen.
  async function openKonnektoren() {
    const m = byId('konnmodal');
    if (!m) return;
    byId('kn-msg').hidden = true;
    let data = null;
    try { data = await getJson('/api/konnektoren'); } catch (e) { data = null; }
    renderKonnektoren(data);
    m.hidden = false;
    requestAnimationFrame(() => { const d = byId('kdialog'); if (d) d.focus(); });
  }
  function closeKonnektoren() { const m = byId('konnmodal'); if (m) m.hidden = true; }
  async function konnAktion(body) {
    const msg = byId('kn-msg');
    let r = null;
    try { r = await post('/api/konnektoren', body); } catch (e) { r = null; }
    if (r && r.ok) { renderKonnektoren(r); }
    if (msg) {
      msg.hidden = false;
      msg.textContent = r && r.meldung ? r.meldung : 'Konnte nicht ausgeführt werden – bitte später nochmal.';
      msg.classList.toggle('ok', !!(r && r.ok));
    }
  }
  function _knBtn(text, fn, cls) {
    const b = document.createElement('button');
    b.type = 'button'; b.className = 'btn small ' + (cls || 'ghost'); b.textContent = text;
    b.addEventListener('click', fn);
    return b;
  }
  function renderKonnektoren(data) {
    const akt = byId('kn-aktiv'), kat = byId('kn-katalog');
    if (!akt || !kat) return;
    const aktive = data && Array.isArray(data.aktive) ? data.aktive : [];
    const katalog = data && Array.isArray(data.katalog) ? data.katalog : [];
    akt.textContent = '';
    if (!aktive.length) { const p = document.createElement('p'); p.className = 'klein'; p.textContent = 'Noch keine Konnektoren.'; akt.appendChild(p); }
    for (const a of aktive) {
      const row = document.createElement('div'); row.className = 'kn-row';
      const t = document.createElement('div'); t.className = 'kn-name';
      t.textContent = a.name + (a.an ? '' : ' (aus)') + (a.vertrauen ? ' · vertraut' : '');
      row.appendChild(t);
      const btns = document.createElement('div'); btns.className = 'kn-btns';
      btns.appendChild(_knBtn(a.an ? 'Aus' : 'An', () => konnAktion({ aktion: a.an ? 'aus' : 'an', name: a.name })));
      btns.appendChild(_knBtn(a.vertrauen ? 'Misstrauen' : 'Vertrauen', () => konnAktion({ aktion: a.vertrauen ? 'misstrauen' : 'vertrauen', name: a.name })));
      btns.appendChild(_knBtn('Entfernen', () => konnAktion({ aktion: 'entfernen', name: a.name }), 'ghost danger'));
      row.appendChild(btns);
      akt.appendChild(row);
    }
    kat.textContent = '';
    const aktivNamen = new Set(aktive.map((a) => a.name));
    for (const e of katalog) {
      const row = document.createElement('div'); row.className = 'kn-row';
      const t = document.createElement('div'); t.className = 'kn-name';
      t.innerHTML = '';
      const b = document.createElement('b'); b.textContent = e.name; t.appendChild(b);
      const d = document.createElement('div'); d.className = 'kn-desc';
      d.textContent = e.beschreibung + (e.braucht ? ' · braucht: ' + e.braucht : '');
      t.appendChild(d);
      row.appendChild(t);
      const btns = document.createElement('div'); btns.className = 'kn-btns';
      btns.appendChild(_knBtn(aktivNamen.has(e.schluessel) ? 'Erneut' : 'Hinzufügen', () => {
        const werte = {};
        for (const ein of (e.eingaben || [])) {
          const v = window.prompt(ein.frage);
          if (v === null) return;         // abgebrochen
          werte[ein.feld] = v;
        }
        konnAktion({ aktion: 'hinzufuegen', schluessel: e.schluessel, werte });
      }));
      row.appendChild(btns);
      kat.appendChild(row);
    }
  }

  function feierePremium(ev) {
    const box = byId('celebrate');
    if (!box) return;
    const name = ev && ev.name ? String(ev.name) : 'Premium';
    byId('cel-title').textContent = name + ' freigeschaltet!';
    const list = byId('cel-list');
    list.innerHTML = '';
    for (const f of (ev && Array.isArray(ev.funktionen) ? ev.funktionen : [])) {
      const li = document.createElement('li');
      li.textContent = String(f);
      list.appendChild(li);
    }
    box.hidden = false;
    box.classList.add('show');
    const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
    if (!reduce) konfetti(byId('cel-confetti'), 140);
    clearTimeout(feierWeg);
    feierWeg = setTimeout(schliesseFeier, 9000);
  }
  function schliesseFeier() {
    const box = byId('celebrate');
    if (!box) return;
    box.classList.remove('show');
    setTimeout(() => { box.hidden = true; const c = byId('cel-confetti'); if (c) c.innerHTML = ''; }, 500);
  }
  function konfetti(wrap, n) {
    if (!wrap) return;
    wrap.innerHTML = '';
    const farben = ['#7c3aed', '#a855f7', '#f0c000', '#4f46e5', '#22c55e', '#ef4444', '#06b6d4', '#ec4899'];
    const frag = document.createDocumentFragment();
    for (let i = 0; i < n; i++) {
      const s = document.createElement('i');
      const x = Math.random() * 100;
      const dur = 2.6 + Math.random() * 2.4;
      const delay = Math.random() * 1.2;
      const size = 6 + Math.random() * 8;
      s.style.cssText = 'left:' + x + '%;width:' + size + 'px;height:' + (size * 0.5) + 'px;background:'
        + farben[i % farben.length] + ';animation-duration:' + dur + 's;animation-delay:' + delay + 's;'
        + '--rot:' + (Math.random() * 720 - 360) + 'deg;--sway:' + (Math.random() * 120 - 60) + 'px';
      frag.appendChild(s);
    }
    wrap.appendChild(frag);
  }

  const PM_FEATURES = {
    premium: ['Tagesbriefing & automatisches Morgen-Briefing', 'Finanz- & Börsen-Coach für Einsteiger (nur Wissen)',
      'Gründliche Recherche mit Quellen', 'Sandbox-Nova (bis 10 gleichzeitig)', 'Edlere Premium-Optik'],
    max: ['Alles aus Premium', 'Fokus-Blöcke mit Erinnerungen', 'Lange Texte gründlich zusammenfassen',
      'Mehr Anrufe pro Tag', 'Sandbox-Nova unbegrenzt', 'Wochenrückblick'],
  };
  // Beispiel-Preise (noch NICHT kaufbar – Platzhalter, bis die Bezahlung angebunden ist).
  const PM_PREISE = {
    premium: 'z. B. ca. 2 €/Monat oder ca. 15 €/Jahr',
    max: 'z. B. ca. 4 €/Monat oder ca. 30 €/Jahr · Lifetime ca. 49 €',
  };
  function renderPmFeats() {
    const sel = byId('pm-stufe');
    const stufe = sel ? sel.value : 'max';
    const ul = byId('pm-feats');
    if (!ul) return;
    ul.innerHTML = '';
    const feats = stufe === 'max' ? PM_FEATURES.max : PM_FEATURES.premium;
    for (const f of feats) { const li = document.createElement('li'); li.textContent = f; ul.appendChild(li); }
    const pr = byId('pm-preis');
    if (pr) {
      pr.innerHTML = '';
      const b = document.createElement('b'); b.textContent = 'Beispiel-Preis: ' + (PM_PREISE[stufe] || '–');
      const s = document.createElement('span'); s.className = 'klein';
      s.textContent = ' (nur Beispiel – kaufen noch nicht möglich)';
      pr.appendChild(b); pr.appendChild(s);
    }
  }
  function openPremium() {
    const m = byId('premmodal');
    if (!m) return;
    renderPmFeats();
    const id = state && state.premium_kennung ? String(state.premium_kennung) : '';
    byId('pm-id').textContent = id ? 'Deine Geräte-Kennung: ' + id : '';
    byId('pm-msg').hidden = true;
    m.hidden = false;
    requestAnimationFrame(() => { const d = byId('pdialog'); if (d) d.focus(); });
  }
  function closePremium() { const m = byId('premmodal'); if (m) m.hidden = true; }

  // Einwilligungs-Abfrage beim ersten Start (opt-in). Nur einmal pro Sitzung zeigen; der Server merkt sich,
  // dass gefragt wurde, und schickt telemetrie_fragen danach nicht mehr.
  let telGezeigt = false;
  function openTel() {
    const m = byId('telmodal');
    if (!m) return;
    m.hidden = false;
    requestAnimationFrame(() => { const d = byId('teldialog'); if (d) d.focus(); });
  }
  function closeTel() { const m = byId('telmodal'); if (m) m.hidden = true; }
  async function telAntwort(an) {
    closeTel();
    try { await post('/api/telemetrie/einwilligung', { an: !!an }); } catch (_) { /* egal, wird erneut gefragt */ }
  }

  // Freiwillige Alters-Abfrage beim ersten Start (fuer altersgerechte Sprache). Wie telmodal: nur einmal
  // pro Sitzung zeigen; der Server merkt sich, dass gefragt wurde, und schickt alter_fragen danach nicht mehr.
  let alterGezeigt = false;
  function openAlter() {
    const m = byId('altermodal');
    if (!m) return;
    m.hidden = false;
    requestAnimationFrame(() => { const i = byId('alter-input'); if (i) i.focus(); });
  }
  function closeAlter() { const m = byId('altermodal'); if (m) m.hidden = true; }
  async function alterAntwort(wert) {
    closeAlter();
    try { await post('/api/alter', { alter: String(wert || '') }); } catch (_) { /* egal, wird erneut gefragt */ }
  }

  // Zeitkapsel: faellige Nachrichten ans spaetere Ich einmal pro Sitzung sanft als Karte zeigen.
  let kapselnGezeigt = false;
  let autostartGezeigt = false;
  let ersteAntwortDa = false;   // in dieser Sitzung hat Nova schon einmal fertig geantwortet
  /** Erststart-Fragen der Reihe nach, nie mehrere Fenster auf einmal und nie ueber der Einrichtung:
      erst den Schluessel einrichten lassen, dann "Darf Nova etwas senden?", Alter und Autostart erst nach
      der ersten fertigen Antwort (vorher stapelten sich beim Erststart vier Fenster uebereinander). */
  function ersteFragen(s) {
    if (!s || ended) return;
    const einrichtungZuerst = s.api_key_missing === true || !byId('smodal').hidden;
    if (einrichtungZuerst) return;
    if (s.telemetrie_fragen && !telGezeigt) { telGezeigt = true; openTel(); }
    else if (s.telemetrie_fragen) return;          // Einwilligungs-Fenster ist noch offen
    else if (!ersteAntwortDa) return;
    else if (s.alter_fragen && !alterGezeigt) { alterGezeigt = true; openAlter(); }
    else if (s.autostart_fragen && !autostartGezeigt && !s.alter_fragen) {
      autostartGezeigt = true; fragAutostart();
    }
  }
  // Erststart-Frage: Soll die KI automatisch mit Windows starten? Einmal, beim ersten Oeffnen.
  async function fragAutostart() {
    const ja = await confirmDialog({
      icon: 'power', cls: 'risk-none', title: 'Mit Windows starten?',
      body: 'Soll ich künftig automatisch mitstarten, wenn du den PC hochfährst? Dann bin ich gleich '
          + 'da und melde mich kurz von selbst. Du kannst es jederzeit ändern – sag mir einfach, '
          + 'ich soll den Autostart an- oder ausschalten.',
      ok: 'Ja, mit Windows starten', cancel: 'Nein, danke',
    });
    try {
      const r = await post('/api/toggle', { name: 'autostart', value: !!ja });
      if (r && r.state) applyState(r.state);
    } catch (e) { /* offline o.ae. - beim naechsten Start erneut fragen */ autostartGezeigt = false; }
  }
  function zeigeFaelligeKapseln(liste) {
    if (!Array.isArray(liste) || !liste.length) return;
    const zeilen = liste.map((k) => '• „' + String(k.text || '') + '“').join('\n');
    addCard('info', 'Zeitkapsel – das hast du dir für heute aufgehoben:\n\n' + zeilen
      + '\n\nMehr dazu: /zeitkapsel (abschließen: /zeitkapsel erledigt <Nr>).');
    const ids = liste.map((k) => k.id).filter(Boolean);
    post('/api/zeitkapsel/gesehen', { ids }).catch(() => { /* beim naechsten Start erneut */ });
  }

  // kein Pop-up offen? (fuer Esc: dann schliesst Esc den Seitenreiter, sonst das Pop-up)
  function modalsZu() {
    return !document.querySelector('.modal:not([hidden]), .pmodal:not([hidden]), '
      + '.jv:not([hidden]), .lightbox:not([hidden]), .tour:not([hidden])');
  }

  // Themen/Stimmen fuer die Panels (sichtbarer Text, mit Umlauten - die Schluessel
  // gehen 1:1 an /proben und spiegeln assistant/proben.py bzw. assistant/kirat.py).
  const PROBEN_THEMEN = [
    ['bewerbung', 'Vorstellungsgespräch', 'Bewerbungsfragen üben'],
    ['gehalt', 'Gehaltsverhandlung', 'mehr Gehalt verhandeln'],
    ['konflikt', 'Schwieriges Gespräch / Konflikt', 'einen Konflikt ruhig klären'],
    ['nein', 'Nein sagen / Grenzen setzen', 'freundlich Grenzen setzen'],
    ['arzt', 'Arztgespräch vorbereiten', 'Beschwerden klar schildern'],
    ['amt', 'Behörde / Telefonat', 'ein Anliegen am Telefon klären'],
    ['rede', 'Rede / Präsentation', 'einen Vortrag / eine Rede üben'],
    ['kennenlernen', 'Kennenlernen / Small Talk', 'locker ins Gespräch kommen'],
  ];
  const KIRAT_STIMMEN = [
    ['Die Pragmatikerin', 'Machbarkeit, Kosten, Zeit und der nächste konkrete Schritt'],
    ['Der Visionär', 'Chancen, das große Ganze und der Mut zur Veränderung'],
    ['Die Kritikerin', 'Risiken, blinde Flecken und was schiefgehen könnte'],
    ['Das Herz', 'Gefühle, Werte, Beziehungen – was dir wirklich wichtig ist'],
    ['Die Gelassene', 'Abstand und die Frage: Was zählt davon in zehn Jahren?'],
  ];

  // =====================================================================
  // Werkzeug-Seitenreiter: die Modi (Automaton, Proben, KI-Rat, Musik,
  // Mitschnitt) bekommen ein eigenes Panel neben dem Chat - statt dass
  // alles im Chat passiert. Die bewaehrten Slash-Befehle treiben die Technik;
  // das Panel ist die bequeme Steuerung und zeigt den Stand (state.werkzeuge).
  // =====================================================================
  // ---- Fensterleiste in der App-Farbe (nur im Programmfenster; im Browser tut der Server nichts) ----------------
  // Folgt jeder Aenderung an Design, Stil, Hell/Dunkel oder Oberflaeche (Beobachter auf <html>).
  const fensterleiste = (() => {
    let timer = 0, zuletzt = '';
    function hex(farbe) {
      const m = /rgba?\((\d+),\s*(\d+),\s*(\d+)/.exec(farbe || '');
      if (!m) return /^#[0-9a-f]{6}$/i.test((farbe || '').trim()) ? farbe.trim() : '';
      return '#' + [m[1], m[2], m[3]].map((x) => Number(x).toString(16).padStart(2, '0')).join('');
    }
    function senden() {
      const cs = getComputedStyle(document.documentElement);
      const bg = hex(cs.getPropertyValue('--bg')) || hex(getComputedStyle(document.body).backgroundColor) || '#111318';
      const text = hex(cs.getPropertyValue('--text-3')) || '';
      const r = parseInt(bg.slice(1, 3), 16), g = parseInt(bg.slice(3, 5), 16), b = parseInt(bg.slice(5, 7), 16);
      const dunkel = (0.299 * r + 0.587 * g + 0.114 * b) < 140;
      const schluessel = bg + text + dunkel;
      if (schluessel === zuletzt) return;
      zuletzt = schluessel;
      post('/api/oberflaeche', { leiste: bg, text, dunkel });
    }
    function bald() { clearTimeout(timer); timer = setTimeout(senden, 250); }
    try { new MutationObserver(bald).observe(document.documentElement, { attributes: true, attributeFilter: ['class', 'style', 'data-theme', 'data-stil', 'data-ui'] }); } catch (_) { /* egal */ }
    setTimeout(senden, 1500);
    return { bald };
  })();

  // ---- Freiwillige Frage des Nova-Teams (Abfrage-Plan aus dem Codegenerator, assistant/abfrageplan.py) ------------
  // Kleine Karte unten rechts: antworten oder „Nein danke“. Jede Frage nur einmal; „Nein danke“ sendet nichts.
  let umfrageKarte = null;
  async function umfrageZeigen() {
    const r = await getJson('/api/umfrage');
    const f = r && r.ok && r.fragen && r.fragen[0];
    if (umfrageKarte) { umfrageKarte.remove(); umfrageKarte = null; }
    if (!f) return;
    const karte = h('div', 'umfrage-karte'); karte.setAttribute('role', 'dialog'); karte.setAttribute('aria-label', 'Frage vom Nova-Team');
    karte.appendChild(h('div', 'umfrage-kopf', 'Frage vom Nova-Team (freiwillig)'));
    karte.appendChild(h('div', 'umfrage-text', f.text));
    const senden = async (antwort) => {
      const a = await post('/api/umfrage', { id: f.id, antwort });
      karte.remove(); umfrageKarte = null;
      if (a && a.ok && antwort) toast('Danke für deine Antwort!', 'ok');
      if (a && a.ok && a.fragen && a.fragen.length) setTimeout(umfrageZeigen, 800);
    };
    if (f.auswahl && f.auswahl.length) {
      const reihe = h('div', 'umfrage-auswahl');
      for (const w of f.auswahl) { const b = h('button', 'btn small secondary', w); b.type = 'button'; b.addEventListener('click', () => senden(w)); reihe.appendChild(b); }
      karte.appendChild(reihe);
    } else {
      const feld = h('textarea', 'input umfrage-feld'); feld.rows = 2; feld.maxLength = 300; feld.placeholder = 'Deine Antwort …';
      karte.appendChild(feld);
      const ok = h('button', 'btn small primary', 'Senden'); ok.type = 'button';
      ok.addEventListener('click', () => { if (feld.value.trim()) senden(feld.value.trim()); });
      karte.appendChild(ok);
    }
    const nein = h('button', 'btn small secondary umfrage-nein', 'Nein danke'); nein.type = 'button';
    nein.addEventListener('click', () => senden(null));
    karte.appendChild(nein);
    document.body.appendChild(karte); umfrageKarte = karte;
  }
  setTimeout(umfrageZeigen, 6000);

  // ---- Ladebildschirm beim Wechseln (Wunschliste 18) ------------------------------------------------------------
  // Öffnet man einen Reiter (Adblocker, KI-Rat, Musik …) und er muss erst etwas laden, kommt nach kurzem Zögern eine
  // kleine, eigene Szene je Ziel – mit wechselnden Sprüchen. Ist alles schnell da, erscheint nichts. Abschaltbar unter
  // Design (localStorage 'nova-wechsel-lader': an | schlicht | aus).
  const wechselLader = (() => {
    const KEY = 'nova-wechsel-lader';
    const SZENEN = {
      werbung: { held: 'shield', teil: 'AD', saetze: ['Werbung wird freundlich hinausbegleitet …', 'Pop-ups bekommen Hausverbot …',
        'Banner werden ordentlich zusammengefaltet …', 'Tracker suchen vergeblich ihren Ausweis …'] },
      scan: { held: 'search', teil: '•', saetze: ['Die Lupe putzt kurz ihre Brille …', 'Käfer werden höflich gebeten, sich zu zeigen …',
        'Jede Datei muss einmal durch die Schleuse …', 'Verdächtige werden ins Licht gestellt …'] },
      gehirne: { held: 'bot', teil: '…', saetze: ['Die Gehirne rücken ihre Stühle zurecht …', 'Wer hat das Protokoll? …',
        'Kaffee für alle Gehirne wird gekocht …', 'Die Tagesordnung wird verteilt …'] },
      musik: { held: 'music', teil: '♪', saetze: ['Die Noten stimmen sich ein …', 'Das Metronom zählt schon ein …',
        'Der Bass wird angeschlossen …', 'Kopfhörer werden entknotet …'] },
      post: { held: 'mail', teil: '✉', saetze: ['Brieftauben starten …', 'Umschläge werden sortiert …',
        'Das Postfach wird aufgeschlossen …', 'Briefmarken werden angeleckt …'] },
      telefon: { held: 'smartphone', teil: ')', saetze: ['Die Leitung wird freigepustet …', 'Kabelsalat wird entwirrt …',
        'Die Antenne wird ausgefahren …', 'Das Freizeichen wird geübt …'] },
      werkstatt: { held: 'sliders', teil: '✦', saetze: ['Zahnräder werden geölt …', 'Schrauben werden nachgezogen …',
        'Der Pinsel wird ausgewaschen …', 'Regler werden poliert …'] },
      lernen: { held: 'cap', teil: '?', saetze: ['Karteikarten werden gemischt …', 'Bleistifte werden gespitzt …',
        'Die Tafel wird gewischt …', 'Eselsohren werden geglättet …'] },
      netz: { held: 'globe', teil: '·', saetze: ['Der Krabbler zieht seine Schuhe an …', 'Das Netz wird gespannt …',
        'Links werden eingesammelt …'] },
      rakete: { held: 'zap', teil: '★', saetze: ['Countdown läuft …', 'Triebwerke glühen vor …', 'Gleich geht’s los …',
        'Noch kurz die Schnürsenkel binden …'] },
    };
    const ZIEL = { adblocker: 'werbung', schutz: 'werbung', virenscan: 'scan', waechter: 'scan', kirat: 'gehirne',
      proben: 'gehirne', entwicklerteam: 'gehirne', automaton: 'gehirne', modi: 'gehirne', musik: 'musik', mitschnitt: 'musik',
      mail: 'post', wegwerfmail: 'post', discord: 'post', telefon: 'telefon', kopplung: 'telefon', geraete: 'telefon',
      einstellungen: 'werkstatt', design: 'werkstatt', farben: 'werkstatt', werkstatt: 'werkstatt', zugaenge: 'werkstatt',
      strata: 'werkstatt', lernen: 'lernen', tagesbrief: 'lernen', webcrawler: 'netz', aktivitaet: 'rakete', dauer: 'rakete' };
    let aktuell = null;
    const modus = () => { try { return localStorage.getItem(KEY) || 'an'; } catch (_) { return 'an'; } };
    function weg() {
      if (!aktuell) return;
      const el = aktuell.el; clearInterval(aktuell.takt); aktuell = null;
      el.classList.add('wl-weg'); setTimeout(() => el.remove(), 260);
    }
    function bauen(art, titel, schlicht) {
      const sz = SZENEN[art] || SZENEN.rakete;
      const el = h('div', 'wl-lader wl-' + art + (schlicht ? ' wl-schlicht' : ''));
      el.setAttribute('role', 'status');
      const buehne = h('div', 'wl-buehne');
      const held = h('div', 'wl-held'); held.appendChild(icon(sz.held)); buehne.appendChild(held);
      if (!schlicht) for (let i = 1; i <= 4; i++) buehne.appendChild(h('span', 'wl-t wl-t' + i, sz.teil));
      el.appendChild(buehne);
      el.appendChild(h('div', 'wl-titel', titel || ''));
      const satz = h('div', 'wl-satz', schlicht ? 'Lädt …' : sz.saetze[Math.floor(Math.random() * sz.saetze.length)]);
      el.appendChild(satz);
      const balken = h('div', 'wl-balken'); balken.appendChild(h('i')); el.appendChild(balken);
      return { el, satz, sz };
    }
    /** ziel = Werkzeug-Name, anfragen = gesammelte Promises, ort = Element, über dem er erscheint. */
    function zeigen(ziel, titel, anfragen, ort, sofort) {
      const m = modus();
      weg();
      if (m === 'aus' || !ort || (!sofort && (!anfragen || !anfragen.length))) return;
      let fertig = false;
      const alle = Promise.allSettled(anfragen || []).then(() => { fertig = true; });
      const nr = {};
      aktuell = nr;
      setTimeout(() => {
        if (aktuell !== nr || (fertig && !sofort)) { if (aktuell === nr) aktuell = null; return; }
        const b = bauen(ZIEL[ziel] || 'rakete', titel, m === 'schlicht');
        nr.el = b.el;
        if (getComputedStyle(ort).position === 'static') ort.style.position = 'relative';
        ort.appendChild(b.el);
        let i = b.sz.saetze.indexOf(b.satz.textContent);
        if (m !== 'schlicht') nr.takt = setInterval(() => { i = (i + 1) % b.sz.saetze.length; b.satz.textContent = b.sz.saetze[i]; }, 1400);
        const seit = Date.now(), mindest = sofort ? 2600 : 700;
        const schluss = () => { if (aktuell === nr) setTimeout(() => { if (aktuell === nr) weg(); }, Math.max(0, mindest - (Date.now() - seit))); };
        alle.then(schluss);
        setTimeout(() => { if (aktuell === nr) weg(); }, 6000);     // nie länger als 6 s im Weg
      }, sofort ? 0 : 180);
    }
    return { zeigen, weg, modus, KEY, ZIEL };
  })();

  const Werkzeug = (() => {
    const panel = byId('werkzeug');
    const bodyEl = byId('wz-body');
    const titleEl = byId('wz-title');
    const subEl = byId('wz-sub');
    const iconEl = byId('wz-icon');
    let aktiv = '';

    // kleine Bausteine -------------------------------------------------
    function sektion(parent, titel) {
      const s = h('div', 'wz-sec');
      if (titel) s.appendChild(h('h3', 'wz-h', titel));
      parent.appendChild(s);
      return s;
    }
    function absatz(parent, text) { parent.appendChild(h('p', 'wz-p', text)); }
    function notiz(parent, text) { parent.appendChild(h('p', 'wz-note', text)); }
    function statusPille(parent, an, textAn, textAus) {
      const p = h('div', 'wz-status ' + (an ? 'an' : 'aus'));
      p.appendChild(h('span', 'dot'));
      p.appendChild(document.createTextNode(an ? textAn : textAus));
      parent.appendChild(p);
    }
    function knopf(parent, label, cls, ic, onClick) {
      const b = h('button', 'btn ' + (cls || 'secondary')); b.type = 'button';
      if (ic) b.appendChild(icon(ic));
      b.appendChild(document.createTextNode(label));
      b.addEventListener('click', onClick);
      parent.appendChild(b);
      return b;
    }
    function wz() { return (state && state.werkzeuge) || {}; }
    // Befehl abschicken + den Stand sofort lokal umlegen, damit das Panel
    // nicht auf das naechste Server-Ereignis warten muss.
    // KI-Rat, Proben, Musik, Automaton laufen in einem EIGENEN parallelen Chat (Reiter oben) - so blockieren sie
    // den normalen Chat nicht, und man wechselt oben zwischen Anwendung und Chat hin und her.
    async function panelSenden(text) {
      const name = ANWENDUNG_SPUR[aktiv];
      if (name) {
        const ok = await spurFuerAnwendung(name);
        if (ok) nebenChat();
      }
      send(text);
    }
    function befehl(cmd, key, wert) {
      panelSenden(cmd);
      if (key !== undefined) { state.werkzeuge = state.werkzeuge || {}; state.werkzeuge[key] = wert; render(); }
    }
    // Eine Nachricht aus dem Panel ins Gespraech schicken (z.B. das Dilemma an den Rat).
    function sendeText(ta) {
      const t = (ta.value || '').trim();
      if (!t) { ta.focus(); return; }
      ta.value = '';
      panelSenden(t);
    }
    function textFeld(parent, platzhalter, knopfLabel, ic) {
      const box = h('div', 'wz-field');
      const ta = h('textarea'); ta.placeholder = platzhalter; ta.rows = 3;
      ta.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); sendeText(ta); }
      });
      box.appendChild(ta);
      const b = h('button', 'btn primary'); b.type = 'button';
      if (ic) b.appendChild(icon(ic));
      b.appendChild(document.createTextNode(knopfLabel));
      b.addEventListener('click', () => sendeText(ta));
      box.appendChild(b);
      parent.appendChild(box);
      return ta;
    }

    // je Modus ---------------------------------------------------------
    function renderAutomaton(body) {
      const s = sektion(body);
      absatz(s, 'Ein kleines Wirtschafts-Gedankenspiel: virtuelle Agenten handeln mit einem '
        + 'virtuellen Budget und versuchen, es zu verdoppeln. Reine Simulation – es wird nichts '
        + 'am echten PC getan und kein echtes Geld bewegt.');
      const feld = sektion(body, 'Womit soll es losgehen?');
      const box = h('div', 'wz-field');
      const inp = h('input'); inp.className = 'input'; inp.type = 'text';
      inp.placeholder = 'Ziel oder Thema (optional), z.B. „Limonadenstand“';
      box.appendChild(inp);
      feld.appendChild(box);
      const btns = h('div', 'wz-btns');
      knopf(btns, 'Simulation starten', 'primary', 'play', () => {
        const ziel = (inp.value || '').trim();
        panelSenden('/automaton' + (ziel ? ' ' + ziel : ''));
      });
      feld.appendChild(btns);
      notiz(body, 'Die Runden laufen im Chat ab – hier startest du sie nur bequem.');
    }

    function renderProben(body) {
      const fall = wz().proben;
      const s = sektion(body);
      absatz(s, 'Übe schwierige Gespräche gefahrlos: ' + kiName() + ' spielt dein Gegenüber. '
        + 'Danach fragst du einfach „Wie war ich?“ für ehrliches Feedback.');
      statusPille(s, !!fall, fall ? 'Läuft: ' + fall.titel : '', 'Keine Übung aktiv');
      if (fall) {
        const btns = h('div', 'wz-btns');
        knopf(btns, 'Übung beenden', 'secondary', 'stop', () => befehl('/proben ende', 'proben', null));
        s.appendChild(btns);
      }
      const liste = sektion(body, fall ? 'Anderes Thema wählen' : 'Thema wählen');
      const ul = h('div', 'wz-list');
      for (const [key, titel, besch] of PROBEN_THEMEN) {
        const it = h('button', 'wz-item' + (fall && fall.key === key ? ' an' : '')); it.type = 'button';
        it.appendChild(icon('users'));
        const txt = h('div', 'wz-it-text');
        txt.appendChild(h('div', 'wz-it-title', titel));
        txt.appendChild(h('div', 'wz-it-sub', besch));
        it.appendChild(txt);
        it.addEventListener('click', () => befehl('/proben ' + key, 'proben', { key, titel }));
        ul.appendChild(it);
      }
      liste.appendChild(ul);
    }

    function renderKirat(body) {
      const an = !!wz().kirat;
      const s = sektion(body);
      absatz(s, 'Bei einer schwierigen Entscheidung lässt ' + kiName() + ' mehrere innere Perspektiven '
        + 'kurz zu Wort kommen und wägt dann behutsam ab. Es sind Sichtweisen, die ' + kiName()
        + ' einnimmt – keine echten Personen. Die Entscheidung bleibt immer bei dir.');
      statusPille(s, an, 'Rat ist eingeschaltet', 'Rat ist aus');
      const btns = h('div', 'wz-btns');
      if (an) knopf(btns, 'Ausschalten', 'secondary', 'stop', () => befehl('/rat aus', 'kirat', false));
      else knopf(btns, 'KI-Rat einschalten', 'primary', 'play', () => befehl('/rat an', 'kirat', true));
      s.appendChild(btns);
      const rat = sektion(body, 'Die Stimmen');
      for (const [name, fokus] of KIRAT_STIMMEN) {
        const r = h('div', 'wz-rat');
        r.appendChild(h('b', null, name));
        r.appendChild(h('span', null, fokus));
        rat.appendChild(r);
      }
      if (an) {
        const feld = sektion(body, 'Deine Entscheidung');
        textFeld(feld, 'Was beschäftigt dich? Schildere dein Dilemma …', 'An den Rat schicken', 'send');
      }
    }

    function renderMusik(body) {
      const an = !!wz().musik;
      const s = sektion(body);
      absatz(s, 'Schreib zusammen mit ' + kiName() + ' einen Song: Text mit Aufbau (Strophe/Refrain), '
        + 'eine einfache Akkordfolge in einer Tonart und Ideen für Melodie und Rhythmus.');
      statusPille(s, an, 'Musik-Modus ist an', 'Musik-Modus ist aus');
      const btns = h('div', 'wz-btns');
      if (an) knopf(btns, 'Ausschalten', 'secondary', 'stop', () => befehl('/musik aus', 'musik', false));
      else knopf(btns, 'Musik-Modus einschalten', 'primary', 'play', () => befehl('/musik an', 'musik', true));
      s.appendChild(btns);
      if (an) {
        const feld = sektion(body, 'Worum soll es gehen?');
        textFeld(feld, 'Thema, Stimmung, Stil … z.B. „ruhiger Song über einen Neuanfang“', 'Losschreiben', 'send');
      }
      notiz(body, 'Fertige Stücke baut ' + kiName() + ' im echten Musikstudio LMMS (kostenlos): Spuren, '
        + 'Instrumente und Noten direkt im Studio, automatisch abgemischt, als Audio-Datei unter musik/. '
        + 'Sag z. B. „Mach mir einen ruhigen Lo-Fi-Song mit Klavier, Bass und Schlagzeug“. Keine KI-Musik – '
        + 'die Noten komponiert ' + kiName() + ', den Klang macht das Studio.');
    }

    // Gespeicherte Mitschnitte (Auftrag 14: "Aufnahme/Transkription ... speichern"): Liste, ansehen, kopieren,
    // Ordner zeigen. msMerk liegt AUSSERHALB - der Reiter zeichnet bei jedem neuen App-Stand neu.
    const msMerk = { offen: '', text: '', gekuerzt: false };
    function mitschnittListe(body) {
      const sek = sektion(body, 'Gespeicherte Mitschnitte');
      const liste = h('div', 'ms-liste'); sek.appendChild(liste);
      liste.appendChild(h('p', 'wz-note', 'Lade …'));
      const leser = h('div', 'ms-leser'); sek.appendChild(leser);
      const zeile = h('div', 'wz-btns'); sek.appendChild(zeile);
      const ordnerKnopf = knopf(zeile, 'Ordner öffnen', 'secondary', 'folder', async () => {
        ordnerKnopf.disabled = true;
        const r = await post('/api/mitschnitte', { aktion: 'ordner' });
        if (ordnerKnopf.isConnected) ordnerKnopf.disabled = false;
        if (!r || !r.ok) toast((r && r.error) || 'Das ging nicht.', 'error');
      });
      const zeit = (s) => new Date((Number(s) || 0) * 1000).toLocaleString('de-DE',
        { weekday: 'short', day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit' });
      const kb = (b) => (Number(b) || 0) < 1024 ? (Number(b) || 0) + ' Byte' : Math.round((Number(b) || 0) / 1024) + ' KB';
      function zeigeText() {
        leser.replaceChildren();
        if (!msMerk.offen) return;
        const kopf = h('div', 'ms-kopf');
        kopf.appendChild(h('strong', null, msMerk.offen));
        const kn = h('div', 'ms-kn');
        const kopie = knopf(kn, 'Kopieren', 'secondary', 'copy', async () => {
          try { await navigator.clipboard.writeText(msMerk.text); toast('Mitschnitt kopiert.', 'ok'); }
          catch (e) { toast('Kopieren ging nicht – markiere den Text und drück Strg+C.', 'error'); }
          kopie.blur();
        });
        knopf(kn, 'Schließen', 'secondary', 'x', () => { msMerk.offen = ''; msMerk.text = ''; laden(); });
        kopf.appendChild(kn);
        leser.appendChild(kopf);
        const pre = h('pre', 'ms-text', msMerk.text || '(noch leer)');
        pre.tabIndex = 0; pre.setAttribute('aria-label', 'Text des Mitschnitts');
        leser.appendChild(pre);
        if (msMerk.gekuerzt) leser.appendChild(h('p', 'wz-note', 'Sehr lang – hier nur der Anfang. Die ganze Datei liegt im Ordner.'));
      }
      async function oeffnen(name) {
        const r = await post('/api/mitschnitte', { aktion: 'lesen', name });
        if (!r || !r.ok) { toast((r && r.error) || 'Das ging nicht.', 'error'); return; }
        msMerk.offen = r.name; msMerk.text = r.text || ''; msMerk.gekuerzt = !!r.gekuerzt;
        laden();
      }
      async function laden() {
        const r = await getJson('/api/mitschnitte');
        if (!liste.isConnected) return;
        liste.replaceChildren();
        if (!r || !r.ok) { liste.appendChild(h('p', 'wz-note', 'Konnte die Liste nicht laden.')); return; }
        if (!r.dateien.length) liste.appendChild(h('p', 'wz-note', 'Noch keine Mitschnitte gespeichert.'));
        if (msMerk.offen && !r.dateien.some((d) => d.name === msMerk.offen)) { msMerk.offen = ''; msMerk.text = ''; }
        for (const d of r.dateien) {
          const it = h('button', 'wz-item' + (d.name === msMerk.offen ? ' an' : '')); it.type = 'button';
          it.setAttribute('aria-pressed', String(d.name === msMerk.offen));
          it.appendChild(icon('file'));
          const txt = h('div', 'wz-it-text');
          txt.appendChild(h('div', 'wz-it-title', zeit(d.zeit)));
          txt.appendChild(h('div', 'wz-it-sub', d.name + ' · ' + kb(d.bytes)));
          it.appendChild(txt);
          it.addEventListener('click', () => oeffnen(d.name));
          liste.appendChild(it);
        }
        zeigeText();
      }
      laden();
    }

    function renderMitschnitt(body) {
      const st = wz().mitschnitt || {};
      const laeuft = !!st.laeuft;
      const s = sektion(body);
      absatz(s, 'Schreibt Ton lokal auf deinem PC mit und transkribiert ihn – System-Ton und '
        + 'Mikrofon zusammen. Das passiert lokal und kostet keine Token.');
      statusPille(s, laeuft, 'Läuft' + (st.minuten != null ? ' · ' + st.minuten + ' Min.' : ''), 'Kein Mitschnitt aktiv');
      const btns = h('div', 'wz-btns');
      if (laeuft) {
        knopf(btns, 'Stoppen', 'secondary', 'stop', () => befehl('/transkript stop', 'mitschnitt', { laeuft: false }));
        knopf(btns, 'Zusammenfassung', 'secondary', 'file', () => send('/transkript zusammenfassung'));
      } else {
        knopf(btns, 'Mitschnitt starten', 'primary', 'play', () => befehl('/transkript start', 'mitschnitt', { laeuft: true }));
      }
      s.appendChild(btns);
      if (laeuft && st.letzte) { const l = sektion(body, 'Zuletzt gehört'); absatz(l, '„' + String(st.letzte).slice(0, 180) + '“'); }
      if (st.datei) {
        const dateiName = String(st.datei).split(/[\\/]/).pop();
        notiz(s, (laeuft ? 'Wird laufend gespeichert: ' : 'Gespeichert: ') + dateiName);
      }
      mitschnittListe(body);

      // Transkriptions-Qualität umschalten (gilt auch für die Spracheingabe). Größer = genauer, aber
      // langsamer + größerer Download. Wirkt ab der nächsten Aufnahme.
      const q = sektion(body, 'Qualität der Transkription');
      absatz(q, 'Schnell = kleines Modell (flott, etwas ungenauer). Genau = guter Mittelweg (empfohlen für '
        + 'Deutsch). Beste = größtes Modell (am genauesten, dafür langsamer und ein größerer Download beim '
        + 'ersten Mal). Gilt auch für die Spracheingabe (F2).');
      const qb = h('div', 'wz-btns');
      knopf(qb, 'Schnell', 'secondary', 'zap', () => befehl('/sprache schnell'));
      knopf(qb, 'Genau', 'secondary', 'check', () => befehl('/sprache genau'));
      knopf(qb, 'Beste', 'secondary', 'sparkles', () => befehl('/sprache beste'));
      q.appendChild(qb);

      notiz(body, 'Bitte nur mitschneiden, wenn alle Beteiligten einverstanden sind.');
    }

    function renderEinstellungen(body) {
      const s = sektion(body, 'Einstellungen verwalten');
      absatz(s, 'Die wichtigsten Einstellungen zum direkten Umstellen – Änderungen wirken sofort und bleiben '
        + 'gespeichert. (Vollzugriff und Sicherheit haben bewusst ihre eigene, gewarnte Stelle.)');
      const liste = h('div', 'einst-liste');
      liste.textContent = 'Lade …';
      s.appendChild(liste);
      async function setzen(e, wert) {
        const r = await post('/api/einstellungen', { section: e.section, key: e.key, wert });
        if (!r || !r.ok) toast((r && r.error) || 'Konnte nicht speichern.', 'error');
        else e.wert = r.wert;
      }
      getJson('/api/einstellungen').then((r) => {
        liste.replaceChildren();
        if (!r || !Array.isArray(r.einstellungen)) { liste.textContent = 'Die Einstellungen konnten nicht geladen werden.'; return; }
        for (const e of r.einstellungen) {
          const zeile = h('label', 'einst-zeile');
          zeile.appendChild(h('span', 'einst-label', e.label));
          let feld;
          if (e.typ === 'bool') {
            feld = h('input', 'einst-check'); feld.type = 'checkbox'; feld.checked = !!e.wert;
            feld.addEventListener('change', () => setzen(e, feld.checked));
          } else if (e.typ === 'choice') {
            feld = h('select', 'einst-select');
            for (const opt of (e.optionen || [])) { const o = document.createElement('option'); if (opt && typeof opt === 'object') { o.value = opt.wert; o.textContent = opt.label; } else { o.value = opt; o.textContent = opt; } feld.appendChild(o); }
            feld.value = e.wert != null ? String(e.wert) : '';
            feld.addEventListener('change', () => setzen(e, feld.value));
          } else if (e.typ === 'int') {
            feld = h('input', 'einst-num'); feld.type = 'number'; feld.min = '0';
            feld.value = e.wert != null ? String(e.wert) : '0';
            feld.addEventListener('change', () => setzen(e, feld.value));
          } else {
            feld = h('input', 'einst-text'); feld.type = 'text';
            feld.value = e.wert != null ? String(e.wert) : '';
            feld.addEventListener('change', () => setzen(e, feld.value));
          }
          zeile.appendChild(feld);
          liste.appendChild(zeile);
          if (e.section === 'oberflaeche' && e.key === 'sprache') {
            const stand = h('div', 'einst-sprache');
            liste.appendChild(stand);
            spracheStand(stand, r.sprache_stand);
            feld.addEventListener('change', async () => {
              // Nach dem Umstellen den Übersetzungsstand der neuen Sprache holen
              await new Promise((ok) => setTimeout(ok, 250));
              const neu = await getJson('/api/einstellungen');
              spracheStand(stand, neu && neu.sprache_stand);
            });
          }
        }
      });
    }

    // Übersetzungsstand der gewählten Oberflächen-Sprache + Knopf, der Nova den Auftrag gibt, den Rest
    // selbst zu übersetzen (Werkzeug „oberflaeche_sprache“). Bei 100 % (oder Deutsch/Englisch) kein Knopf.
    function spracheStand(box, st) {
      box.replaceChildren();
      if (!st || !st.code || !st.gesamt) return;
      const fehlen = Number(st.fehlen) || 0;
      const name = String(st.name || st.code);
      if (!fehlen) {
        box.appendChild(h('span', 'einst-sprache-text', name + ': Oberfläche vollständig übersetzt.'));
        return;
      }
      box.appendChild(h('span', 'einst-sprache-text', name + ': ' + (Number(st.prozent) || 0) + ' % übersetzt – '
        + fehlen + (fehlen === 1 ? ' Text fehlt' : ' Texte fehlen') + ' noch.'));
      const b = h('button', 'btn small primary', 'Jetzt übersetzen');
      b.type = 'button';
      b.title = kiName() + ' übersetzt die fehlenden Texte selbst und speichert sie – das kostet ein paar Anfragen.';
      b.addEventListener('click', () => {
        b.disabled = true; b.textContent = 'Auftrag übergeben';
        send('Bitte übersetze deine Oberfläche jetzt fertig ins ' + name + ' (Sprachcode ' + st.code + '). '
          + 'Hol dir mit dem Werkzeug oberflaeche_sprache die fehlenden Texte (aktion fehlend), übersetze sie '
          + 'und trag sie ein (aktion eintragen) – so lange, bis nichts mehr fehlt. Danach lade ich die App neu.');
        toast('Auftrag an ' + kiName() + ' übergeben – der Fortschritt steht im Chat.', 'ok');
      });
      box.appendChild(b);
    }

    const AKT_TYPEN = [
      ['nachricht', 'Nachrichten'],
      ['werkzeug', 'Werkzeuge'],
      ['agent', 'Agenten'],
      ['hinweis', 'Hinweise'],
    ];
    const AKT_ZEIT = [
      ['0', 'Alles'],
      ['3600', 'Letzte Stunde'],
      ['86400', 'Letzte 24 Stunden'],
      ['604800', 'Letzte 7 Tage'],
    ];

    function renderAktivitaet(body) {
      const s = sektion(body, 'Aktivitäts-Verlauf');
      absatz(s, 'Ein durchsuchbarer Verlauf dessen, was Nova tut – Nachrichten, genutzte Werkzeuge, '
        + 'Agenten und Hinweise. Alles bleibt lokal auf deinem PC. Mit den Filtern lassen sich '
        + 'Zeitraum und Art der Einträge eingrenzen.');

      const filter = { typen: AKT_TYPEN.map((t) => t[0]), seit: '0' };

      const steuer = h('div', 'akt-steuer');
      const zeitWahl = h('select', 'akt-zeit');
      for (const [val, label] of AKT_ZEIT) { const o = document.createElement('option'); o.value = val; o.textContent = label; zeitWahl.appendChild(o); }
      zeitWahl.value = filter.seit;
      zeitWahl.addEventListener('change', () => { filter.seit = zeitWahl.value; laden(); });
      steuer.appendChild(zeitWahl);

      const chips = h('div', 'akt-chips');
      for (const [val, label] of AKT_TYPEN) {
        const chip = h('label', 'akt-chip');
        const cb = h('input'); cb.type = 'checkbox'; cb.checked = true; cb.value = val;
        cb.addEventListener('change', () => {
          filter.typen = Array.from(chips.querySelectorAll('input:checked')).map((i) => i.value);
          laden();
        });
        chip.appendChild(cb); chip.appendChild(h('span', '', label));
        chips.appendChild(chip);
      }
      steuer.appendChild(chips);
      s.appendChild(steuer);

      const btns = h('div', 'wz-btns');
      knopf(btns, 'Aktualisieren', 'secondary', 'refresh', () => laden());
      knopf(btns, 'Verlauf leeren', 'secondary', 'trash', async () => {
        const r = await post('/api/aktivitaet/leeren', {});
        if (!r || !r.ok) toast((r && r.error) || 'Konnte nicht leeren.', 'error');
        else { toast('Verlauf geleert.', 'ok'); laden(); }
      });
      s.appendChild(btns);

      const liste = h('div', 'akt-liste');
      liste.textContent = 'Lade …';
      s.appendChild(liste);

      function laden() {
        liste.textContent = 'Lade …';
        const p = new URLSearchParams();
        for (const t of filter.typen) p.append('typ', t);
        if (filter.seit && filter.seit !== '0') p.set('seit', String(Math.floor(Date.now() / 1000) - Number(filter.seit)));
        p.set('limit', '300');
        getJson('/api/aktivitaet?' + p.toString()).then((r) => {
          liste.replaceChildren();
          if (!r || !Array.isArray(r.eintraege)) { liste.textContent = 'Der Verlauf konnte nicht geladen werden.'; return; }
          if (!filter.typen.length) { liste.textContent = 'Keine Art ausgewählt – bitte oben mindestens eine anhaken.'; return; }
          if (!r.eintraege.length) { liste.textContent = 'Keine Einträge für diesen Filter.'; return; }
          for (const e of r.eintraege) {
            const zeile = h('div', 'akt-zeile akt-' + (e.typ || 'hinweis'));
            const kopf = h('div', 'akt-kopf');
            kopf.appendChild(h('span', 'akt-typ', aktTypName(e.typ)));
            if (e.name) kopf.appendChild(h('span', 'akt-name', e.name));
            kopf.appendChild(h('span', 'akt-zeit-l', aktZeit(e.t)));
            zeile.appendChild(kopf);
            if (e.text) zeile.appendChild(h('div', 'akt-text', e.text));
            liste.appendChild(zeile);
          }
        });
      }
      laden();
    }

    function aktTypName(typ) {
      const m = { nachricht: 'Nachricht', werkzeug: 'Werkzeug', agent: 'Agent', hinweis: 'Hinweis' };
      return m[typ] || (typ || 'Hinweis');
    }
    function aktZeit(t) {
      try { return new Date(Number(t) * 1000).toLocaleString('de-DE', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' }); }
      catch (e) { return ''; }
    }

    const FARB_FELDER = [
      ['blase_ich', 'Meine Nachrichten (Blasenfarbe)', '#4f46e5'],
      ['blase_nova', 'Novas Nachrichten (Blasenfarbe)', '#1a2230'],
      ['chat_hintergrund', 'Chat-Hintergrund', '#101217'],
    ];

    function renderFarben(body) {
      const s = sektion(body, 'Nachrichten-Farben');
      absatz(s, 'Stell die Farben deiner Nachrichten-Blasen und des Chat-Hintergrunds direkt ein. '
        + 'Die Textfarbe wird automatisch so gewählt, dass sie gut lesbar bleibt. Änderungen wirken '
        + 'sofort und bleiben gespeichert – ein Update überschreibt dein Aussehen nie.');
      const liste = h('div', 'einst-liste');
      liste.textContent = 'Lade …';
      s.appendChild(liste);

      async function setzen(key, wert) {
        const r = await post('/api/appearance', { [key]: wert });
        if (!r || !r.ok) toast((r && r.error) || 'Konnte nicht speichern.', 'error');
      }
      getJson('/api/appearance').then((r) => {
        liste.replaceChildren();
        const werte = (r && r.settings) || {};
        for (const [key, label, fallback] of FARB_FELDER) {
          const zeile = h('div', 'einst-zeile');
          zeile.appendChild(h('span', 'einst-label', label));
          const wrap = h('div', 'farb-wrap');
          const akt = (typeof werte[key] === 'string' && /^#(?:[0-9a-f]{3}){1,2}$/i.test(werte[key].trim())) ? werte[key].trim() : '';
          const farbe = h('input', 'farb-pick'); farbe.type = 'color';
          farbe.value = akt || fallback;
          farbe.addEventListener('change', () => setzen(key, farbe.value));
          wrap.appendChild(farbe);
          const weg = h('button', 'farb-weg'); weg.type = 'button'; weg.textContent = 'Zurücksetzen';
          weg.addEventListener('click', () => { farbe.value = fallback; setzen(key, ''); });
          wrap.appendChild(weg);
          zeile.appendChild(wrap);
          liste.appendChild(zeile);
        }
        baueHg(werte.hintergrund || null);
      });

      // Hintergrundbild – direkt wählbar (Bild + Schleier-Deckkraft, update-fest gespeichert)
      const hgBox = h('div', 'farb-hg'); s.appendChild(hgBox);
      const hgDatei = document.createElement('input');
      hgDatei.type = 'file'; hgDatei.accept = 'image/png,image/jpeg,image/webp,image/gif'; hgDatei.hidden = true;
      s.appendChild(hgDatei);
      async function hgLaden() {
        const r = await getJson('/api/appearance');
        baueHg((r && r.settings && r.settings.hintergrund) || null);
      }
      function baueHg(hg) {
        hgBox.replaceChildren();
        hgBox.appendChild(h('div', 'einst-label', 'Hintergrundbild'));
        const zeile = h('div', 'farb-wrap');
        const waehlen = h('button', 'farb-weg'); waehlen.type = 'button';
        waehlen.textContent = hg ? 'Anderes Bild …' : 'Bild wählen …';
        waehlen.addEventListener('click', () => hgDatei.click());
        zeile.appendChild(waehlen);
        if (hg) {
          const weg = h('button', 'farb-weg'); weg.type = 'button'; weg.textContent = 'Entfernen';
          weg.addEventListener('click', async () => {
            const r = await post('/api/appearance/hintergrund-weg', {});
            if (r && r.ok) hgLaden(); else toast((r && r.error) || 'Ging nicht.', 'error');
          });
          zeile.appendChild(weg);
        }
        hgBox.appendChild(zeile);
        if (hg) {
          const srow = h('div', 'farb-wrap');
          srow.appendChild(h('span', 'einst-label', 'Schleier (dunkler = besser lesbar)'));
          const slider = document.createElement('input');
          slider.type = 'range'; slider.min = '0'; slider.max = '0.9'; slider.step = '0.05';
          slider.value = (typeof hg.deckkraft === 'number') ? hg.deckkraft : 0.35;
          slider.addEventListener('change', async () => {
            const r = await post('/api/appearance/hintergrund', { deckkraft: parseFloat(slider.value) });
            if (!(r && r.ok)) toast((r && r.error) || 'Ging nicht.', 'error');
          });
          srow.appendChild(slider);
          hgBox.appendChild(srow);
        }
      }
      hgDatei.addEventListener('change', () => {
        const f = hgDatei.files && hgDatei.files[0]; hgDatei.value = '';
        if (!f) return;
        const fr = new FileReader();
        fr.onload = async () => {
          const r = await post('/api/appearance/hintergrund', { bild: fr.result, deckkraft: 0.35 });
          if (r && r.ok) hgLaden(); else toast((r && r.error) || 'Ging gerade nicht.', 'error');
        };
        fr.readAsDataURL(f);
      });

      const tipp = h('p', 'wz-note', 'Vorlagen, jede Grundfarbe, Schrift und den Glas-Modus Calminium findest du auf der ');
      const zuDesign = h('button', 'ds-link', 'Design-Seite'); zuDesign.type = 'button';
      zuDesign.addEventListener('click', () => open('design'));
      tipp.append(zuDesign, document.createTextNode('.'));
      body.appendChild(tipp);
    }

    // Design-Seite: alles am Aussehen an einer Stelle – Hell/Dunkel, Stil, Vorlagen, Calminium (Glas),
    // jede Grundfarbe, Schrift & Form, Themes aus dem Web, Teilen (erst nach Prüfung), Meine Designs,
    // eigenes CSS. Alle Werte prüft der Server; ein Update ändert das Design nie.
    const DESIGN_FARBEN = [
      ['bg', 'Hintergrund'], ['bg-sidebar', 'Seitenleiste'], ['surface', 'Flächen (Karten, Eingabe)'],
      ['surface-2', 'Flächen hervorgehoben'], ['surface-3', 'Flächen aktiv'], ['border', 'Rahmen'],
      ['border-strong', 'Rahmen kräftig'], ['text', 'Text'], ['text-2', 'Nebentext'], ['text-3', 'Leiser Text'],
    ];
    const dsMerk = { eigen: 0, pruef: null, offen: {} };
    let designRef = null;
    function zuHex(wert) {
      const v = String(wert || '').trim();
      if (/^#[0-9a-f]{6}$/i.test(v)) return v.toLowerCase();
      if (/^#[0-9a-f]{3}$/i.test(v)) return '#' + v.slice(1).split('').map((c) => c + c).join('').toLowerCase();
      const m = v.match(/^rgba?\(\s*(\d+)[,\s]+(\d+)[,\s]+(\d+)/i);
      if (!m) return '';
      return '#' + [m[1], m[2], m[3]].map((x) => Math.min(255, Math.max(0, Number(x))).toString(16).padStart(2, '0')).join('');
    }
    function cssFarbe(name) { return zuHex(getComputedStyle(document.documentElement).getPropertyValue('--' + name)); }
    function farbFelder(parent, werte) {     // kleine Farbmuster (Vorschau)
      const reihe = h('div', 'ds-muster');
      for (const f of werte) {
        if (!f) continue;
        const m = h('span', 'ds-muster-f');
        m.style.background = f;
        reihe.appendChild(m);
      }
      parent.appendChild(reihe);
      return reihe;
    }
    function dsChips(parent, optionen, aktivWert, onWahl) {
      const reihe = h('div', 'ds-chips');
      for (const [wert, label, stilFn] of optionen) {
        const b = h('button', 'ds-chip' + (wert === aktivWert ? ' an' : ''), label);
        b.type = 'button';
        b.setAttribute('aria-pressed', wert === aktivWert ? 'true' : 'false');
        if (stilFn) stilFn(b);
        b.addEventListener('click', () => {
          for (const x of reihe.children) { x.classList.toggle('an', x === b); x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); }
          onWahl(wert);
        });
        reihe.appendChild(b);
      }
      parent.appendChild(reihe);
      return reihe;
    }
    function dsKlappe(parent, key, titel, offen) {   // aufklappbarer Abschnitt, merkt sich auf/zu
      const d = h('details', 'ds-klappe');
      d.open = key in dsMerk.offen ? dsMerk.offen[key] : !!offen;
      d.appendChild(h('summary', 'ds-klappe-kopf', titel));
      d.addEventListener('toggle', () => { dsMerk.offen[key] = d.open; });
      parent.appendChild(d);
      return d;
    }
    const dsZahl = (x) => String(Math.round(x * 10) / 10).replace('.', ',');
    function pruefAnzeige(box, p, extra) {     // Ergebnis der Design-Prüfung zeigen
      box.replaceChildren();
      if (!p) return;
      const d = p.design || {};
      const kopf = h('div', 'ds-pruef-kopf');
      kopf.appendChild(h('b', '', d.name || 'Ohne Namen'));
      if (extra) kopf.appendChild(h('span', 'ds-pruef-art', extra));
      box.appendChild(kopf);
      const f = d.farben || {};
      farbFelder(box, [f.bg, f['bg-sidebar'], f.surface, f['surface-3'], f.text, d.akzentfarbe, d.sphaere_farbe]);
      const k = p.kontrast || {};
      if (k.text) {
        box.appendChild(h('div', 'ds-pruef-kontrast', 'Lesbarkeit: Text auf Hintergrund ' + dsZahl(k.text)
          + ' · auf Flächen ' + dsZahl(k.text_flaeche) + (k.akzent ? ' · Akzent ' + dsZahl(k.akzent) : '') + ' (gut ab 4,5)'));
      }
      for (const t of p.fehler || []) box.appendChild(h('div', 'ds-pruef-fehler', t));
      for (const t of p.hinweise || []) box.appendChild(h('div', 'ds-pruef-hinweis', t));
      if (p.ok) box.appendChild(h('div', 'ds-pruef-ok', 'Geprüft: nur Farben und Einstellungen, gut genug lesbar.'));
    }

    function renderDesign(body) {
      const lade = h('p', 'wz-p', 'Lade …');
      body.appendChild(lade);
      async function aktion(daten, still) {
        dsMerk.eigen = Date.now();
        const r = await post('/api/design', daten);
        if (!r || !r.ok) { if (!still) toast((r && r.error) || 'Ging gerade nicht.', 'error'); return null; }
        return r;
      }
      function neu() {   // neu aufbauen, aber an derselben Stelle bleiben (nicht nach oben springen)
        dsMerk.zurueck = body.scrollTop;
        dsMerk.eigen = Date.now(); body.replaceChildren(); renderDesign(body);
      }
      designRef = () => { if (Date.now() - dsMerk.eigen > 2500) neu(); };
      const ziel = dsMerk.zurueck || 0;
      dsMerk.zurueck = 0;

      const geladen = getJson('/api/design');
      geladen.then(() => setTimeout(() => { if (ziel) body.scrollTop = ziel; }, 0));
      geladen.then((r) => {
        lade.remove();
        if (!r || !r.ok) { absatz(body, 'Das Design konnte nicht geladen werden.'); return; }
        const e = r.einstellungen || {};
        const eigeneFarben = (r.design && r.design.farben) || {};

        // 1) Grundlook: Hell/Dunkel + Stil
        const s1 = sektion(body, 'Grundlook');
        absatz(s1, 'Alles hier wirkt sofort und bleibt gespeichert – ein Update ändert dein Design nie.');
        s1.appendChild(h('div', 'ds-label', 'Oberfläche'));
        dsChips(s1, [['v1', 'Version 1 (alle Stile)'], ['grand', 'Nova Grand']],
          (window.novaOberflaeche && window.novaOberflaeche.aktiv) || 'v1', (w) => {
            if (window.novaOberflaeche) window.novaOberflaeche.setzen(w);
            neu();
          });
        if ((window.novaOberflaeche && window.novaOberflaeche.aktiv) === 'grand') {
          absatz(s1, 'Nova Grand hat ein eigenes App-Symbol. Auf Wunsch legt ' + kiName() + ' dir eine Desktop-Verknüpfung damit an.');
          const vk = knopf(s1, 'Desktop-Symbol „Nova Grand“ anlegen', 'secondary', 'monitor', async () => {
            vk.disabled = true;
            const r = await post('/api/oberflaeche', { aktion: 'verknuepfung' });
            vk.disabled = false;
            toast(r && r.ok ? 'Auf dem Desktop liegt jetzt „Nova Grand“.' : ((r && r.error) || 'Das ging nicht.'), r && r.ok ? 'ok' : 'error');
          });
          // Nova Grand anpassen: Knöpfe der Leiste und Teile der Status-Spalte an- und abwählen
          const ga = grandAnpassung();
          s1.appendChild(h('div', 'ds-label', 'Knöpfe in der Leiste links'));
          const leisteReihe = h('div', 'ds-chips'); s1.appendChild(leisteReihe);
          for (const [k, [ic, titel]] of Object.entries(GRAND_KNOEPFE)) {
            const an = ga.leiste.includes(k);
            const b = h('button', 'ds-chip' + (an ? ' an' : '')); b.type = 'button';
            b.setAttribute('aria-pressed', an ? 'true' : 'false');
            b.append(icon(ic), document.createTextNode(' ' + titel.split(':')[0]));
            if (k === 'menu') { b.disabled = true; b.title = 'Das Menü bleibt immer – sonst käme man nicht mehr überall hin.'; }
            b.addEventListener('click', () => {
              const jetzt = grandAnpassung().leiste;
              const neuL = jetzt.includes(k) ? jetzt.filter((x) => x !== k) : jetzt.concat([k]);
              grandAnpassen({ leiste: neuL });
              b.classList.toggle('an', neuL.includes(k)); b.setAttribute('aria-pressed', neuL.includes(k) ? 'true' : 'false');
            });
            leisteReihe.appendChild(b);
          }
          s1.appendChild(h('div', 'ds-label', 'Status-Spalte rechts'));
          const hudReihe = h('div', 'ds-chips'); s1.appendChild(hudReihe);
          for (const [k, label] of [['uhr', 'Uhr & Datum'], ['karten', 'Gehirn, Autopilot, Kosten'], ['deck', 'Prozessor, RAM, Aktiv']]) {
            const b = h('button', 'ds-chip' + (ga[k] ? ' an' : ''), label); b.type = 'button';
            b.setAttribute('aria-pressed', ga[k] ? 'true' : 'false');
            b.addEventListener('click', () => {
              const wert = !grandAnpassung()[k];
              grandAnpassen({ [k]: wert });
              b.classList.toggle('an', wert); b.setAttribute('aria-pressed', wert ? 'true' : 'false');
            });
            hudReihe.appendChild(b);
          }
          knopf(s1, 'Grand-Aufbau zurücksetzen', 'secondary', 'refresh', () => {
            try { localStorage.removeItem(GRAND_KEY); } catch (_) { /* egal */ }
            grandRahmen.neu(); neu();
          });
        }
        s1.appendChild(h('div', 'ds-label', 'Hell oder dunkel'));
        dsChips(s1, [['auto', 'Wie Windows'], ['light', 'Hell'], ['dark', 'Dunkel']],
          document.documentElement.dataset.theme || 'auto', (w) => applyTheme(w));
        s1.appendChild(h('div', 'ds-label', 'Stil der App'));
        dsChips(s1, STILE.map((x) => [x, STIL_NAME[x]]), document.documentElement.dataset.stil || 'klassisch',
          (w) => applyStil(w));
        // Ladebildschirm beim Start: jedes Mal anders (Farbe, Material, Form) oder klassisch; und wie lange er
        // mindestens bleibt (Standard: nur so lange, wie Nova lädt). Gespeichert im Fenster (localStorage).
        const ladeHol = (k, std) => { try { return localStorage.getItem(k) || std; } catch (_) { return std; } };
        const ladeSetz = (k, w) => { try { localStorage.setItem(k, w); } catch (_) {} };
        s1.appendChild(h('div', 'ds-label', 'Ladebildschirm beim Start'));
        dsChips(s1, [['wechselnd', 'Jedes Mal anders'], ['klassisch', 'Klassisch']],
          ladeHol('nova-ladebildschirm-stil', 'wechselnd'), (w) => {
            ladeSetz('nova-ladebildschirm-stil', w);
            toast(w === 'klassisch' ? 'Ab dem nächsten Start wieder klassisch.'
              : 'Ab dem nächsten Start sieht er jedes Mal anders aus.', 'ok');
          });
        s1.appendChild(h('div', 'ds-label', 'So lange bleibt er mindestens'));
        dsChips(s1, [['0', 'Nur solange Nova lädt'], ['2', '2 Sekunden'], ['4', '4 Sekunden'], ['8', '8 Sekunden']],
          ladeHol('nova-ladebildschirm-dauer', '0'), (w) => {
            ladeSetz('nova-ladebildschirm-dauer', w);
            toast(w === '0' ? 'Der Ladebildschirm bleibt nur so lange, wie Nova lädt.'
              : 'Der Ladebildschirm bleibt mindestens ' + w + ' Sekunden.', 'ok');
          });
        s1.appendChild(h('div', 'ds-label', 'Ladebildschirm beim Wechseln (Reiter & Anwendungen)'));
        dsChips(s1, [['an', 'Lustige Szenen'], ['schlicht', 'Schlicht'], ['aus', 'Aus']], wechselLader.modus(), (w) => {
          ladeSetz(wechselLader.KEY, w);
          toast(w === 'aus' ? 'Beim Wechseln kommt kein Ladebildschirm mehr.' : w === 'schlicht'
            ? 'Beim Wechseln kommt – nur wenn etwas lädt – ein schlichter Ladebildschirm.'
            : 'Beim Wechseln kommt – nur wenn etwas lädt – eine kleine Szene je Reiter.', 'ok');
        });
        knopf(s1, 'Vorschau ansehen', 'secondary', 'eye', () => {
          const ziele = Object.keys(wechselLader.ZIEL);
          const z = ziele[Math.floor(Math.random() * ziele.length)];
          const ort = byId('werkzeug') || document.body;
          if (wechselLader.modus() === 'aus') { toast('Der Ladebildschirm beim Wechseln ist aus.', 'ok'); return; }
          wechselLader.zeigen(z, 'Vorschau', [], ort, true);
        });
        s1.appendChild(h('div', 'ds-label', 'Feiertage und Jahreszeiten'));
        dsChips(s1, [['an', 'An – passt sich dem Tag an'], ['aus', 'Aus']], ladeHol('nova-ladebildschirm-anlaesse', 'an'), (w) => {
          ladeSetz('nova-ladebildschirm-anlaesse', w);
          toast(w === 'an' ? 'Weihnachten, Ostern, Feiertage deines Landes und die Jahreszeit schmücken den Ladebildschirm.'
            : 'Der Ladebildschirm bleibt ohne Feiertags-Schmuck.', 'ok');
        });
        s1.appendChild(h('div', 'ds-label', 'Land für die Feiertage'));
        dsChips(s1, [['auto', 'Automatisch'], ['DE', 'Deutschland'], ['AT', 'Österreich'], ['CH', 'Schweiz'],
          ['US', 'USA'], ['GB', 'Großbritannien'], ['FR', 'Frankreich'], ['IT', 'Italien'], ['ES', 'Spanien'],
          ['NL', 'Niederlande'], ['PL', 'Polen'], ['TR', 'Türkei'], ['CA', 'Kanada'], ['AU', 'Australien']],
          ladeHol('nova-land', 'auto'), (w) => { ladeSetz('nova-land', w); toast('Gespeichert.', 'ok'); });
        knopf(s1, 'Ladebildschirm ansehen', 'secondary', 'sparkles', () => {
          if (window.novaLadebildschirm) window.novaLadebildschirm.vorschau();
        });
        if (window.novaLadebildschirm && window.novaLadebildschirm.anlaesse) {
          s1.appendChild(h('div', 'ds-label', 'Anlass als Vorschau'));
          const vz = h('div', 'ds-chips'); s1.appendChild(vz);
          for (const [id, name] of window.novaLadebildschirm.anlaesse()) {
            const c = h('button', 'ds-chip', name); c.type = 'button';
            c.addEventListener('click', () => window.novaLadebildschirm.vorschau(id));
            vz.appendChild(c);
          }
        }

        // 2) Vorlagen
        const s2 = sektion(body, 'Vorlagen');
        const raster = h('div', 'ds-vorlagen');
        const karten = [{ id: 'aus', name: 'Original', akzent: '', vars: null }].concat(r.vorlagen || []);
        for (const v of karten) {
          const an = (e.thema || 'aus') === v.id && !Object.keys(eigeneFarben).length;
          const b = h('button', 'ds-vorlage' + (an ? ' an' : ''));
          b.type = 'button';
          b.setAttribute('aria-pressed', an ? 'true' : 'false');
          const vs = v.vars || {};
          const bild = h('span', 'ds-vorlage-bild');
          bild.style.background = vs.bg || 'var(--bg)';
          const leiste = h('span', 'ds-vl-leiste'); leiste.style.background = vs['bg-sidebar'] || 'var(--bg-sidebar)';
          const flaeche = h('span', 'ds-vl-flaeche'); flaeche.style.background = vs.surface || 'var(--surface)';
          flaeche.style.borderColor = vs.border || 'var(--border)';
          const zeile = h('span', 'ds-vl-zeile'); zeile.style.background = vs.text || 'var(--text)';
          const akz = h('span', 'ds-vl-akzent'); akz.style.background = v.akzent || 'var(--accent)';
          flaeche.append(zeile, akz);
          bild.append(leiste, flaeche);
          b.append(bild, h('span', 'ds-vorlage-name', v.name));
          b.addEventListener('click', async () => {
            if (await aktion({ aktion: 'vorlage', name: v.id })) { toast('Vorlage „' + v.name + '“ ist aktiv.', 'ok'); neu(); }
          });
          raster.appendChild(b);
        }
        s2.appendChild(raster);

        // 3) Calminium
        const s3 = sektion(body, 'Calminium – ruhiger Glas-Modus');
        absatz(s3, 'Flächen werden durchscheinend und weichgezeichnet, darunter liegt ein ruhiger Farbverlauf aus '
          + 'deiner Akzentfarbe – oder dein Hintergrundbild. Steht still, nichts flackert.');
        const calm = e.calminium && typeof e.calminium === 'object' ? e.calminium : null;
        const std = r.calminium_standard || { deckkraft: 0.62, unschaerfe: 18 };
        const cZeile = h('label', 'einst-zeile');
        cZeile.appendChild(h('span', 'einst-label', 'Calminium einschalten'));
        const cAn = h('input', 'einst-check'); cAn.type = 'checkbox'; cAn.checked = !!calm; cAn.id = 'ds-calminium';
        cZeile.appendChild(cAn);
        s3.appendChild(cZeile);
        const regler = h('div', 'ds-regler-box');
        regler.hidden = !calm;
        function regel(label, min, max, step, wert, fmt) {
          const z = h('label', 'ds-regler');
          const t = h('span', 'einst-label', label + ': ' + fmt(wert));
          const i = h('input', 'ds-range'); i.type = 'range'; i.min = String(min); i.max = String(max); i.step = String(step);
          i.value = String(wert);
          i.addEventListener('input', () => { t.textContent = label + ': ' + fmt(Number(i.value)); });
          z.append(t, i);
          regler.appendChild(z);
          return i;
        }
        const deck = regel('Deckkraft der Flächen', 0.2, 0.95, 0.01, (calm || std).deckkraft, (x) => Math.round(x * 100) + ' %');
        const blur = regel('Weichzeichner', 0, 40, 1, (calm || std).unschaerfe, (x) => x + ' px');
        s3.appendChild(regler);
        const calmSpeichern = async () => {
          regler.hidden = !cAn.checked;
          await aktion({ aktion: 'calminium', an: cAn.checked, deckkraft: Number(deck.value), unschaerfe: Number(blur.value) });
        };
        cAn.addEventListener('change', calmSpeichern);
        deck.addEventListener('change', calmSpeichern);
        blur.addEventListener('change', calmSpeichern);
        if (!e.hintergrund) {
          const tipp = h('p', 'wz-note', 'Tipp: Mit einem eigenen Hintergrundbild wirkt das Glas noch schöner – ');
          const lk = h('button', 'ds-link', 'Hintergrundbild wählen'); lk.type = 'button';
          lk.addEventListener('click', () => open('farben'));
          tipp.appendChild(lk);
          s3.appendChild(tipp);
        }

        // 3b) Fenster-Glas (echtes Windows-Glas fürs ganze Fenster)
        const sG = sektion(body, 'Fenster-Glas (Windows 11)');
        absatz(sG, 'Echtes Glas fürs ganze App-Fenster – von Windows selbst. Mica: ruhiger Schimmer aus deinem '
          + 'Desktop-Hintergrund. Acryl: milchiges Glas, durch das du verschwommen siehst, was dahinter liegt.');
        const gz = r.fensterglas || {};
        if (!imAppFenster()) notiz(sG, 'Geht nur im App-Fenster von Nova – nicht im Browser oder auf dem Handy.');
        else if (!gz.unterstuetzt) notiz(sG, 'Braucht Windows 11 ab Version 22H2.');
        else {
          dsChips(sG, [['aus', 'Aus'], ['mica', 'Mica'], ['acryl', 'Acryl']], gz.art || 'aus', async (w) => {
            dsMerk.eigen = Date.now();
            const res = await fensterGlas(w);
            if (!res || !res.ok) toast((res && res.error) || 'Ging gerade nicht.', 'error');
            else if (res.fehler) toast(res.meldung || 'Ging gerade nicht.', 'error');
          });
          notiz(sG, 'Ist das Fenster gerade nicht aktiv, zeigt Windows statt Glas eine ruhige Vollfarbe. Fenster-Glas '
            + 'ersetzt den Hintergrund – auch den Calminium-Verlauf und ein Hintergrundbild.');
        }

        // 3c) Hintergrundbild – vom PC (auch per Ziehen) oder ein Bild, das Nova erstellt/gemalt hat
        const sB = sektion(body, 'Hintergrundbild');
        absatz(sB, 'Dein eigenes Bild – hinter der ganzen App oder nur hinter dem Chat. Ein Update ändert es nie.');
        const hg = r.hintergrund || null;
        const bDatei = document.createElement('input');
        bDatei.type = 'file'; bDatei.accept = 'image/png,image/jpeg,image/webp,image/gif'; bDatei.hidden = true;
        sB.appendChild(bDatei);
        const bildHoch = (f) => {
          if (!f) return;
          if (!/^image\/(png|jpe?g|webp|gif)$/.test(f.type || '')) { toast('Bitte ein Bild (PNG, JPG, WebP oder GIF).', 'error'); return; }
          if (f.size > 40 * 1024 * 1024) { toast('Das Bild ist zu groß (höchstens 40 MB).', 'error'); return; }
          const fr = new FileReader();
          fr.onload = async () => {
            dsMerk.eigen = Date.now();
            const res = await post('/api/appearance/hintergrund', {
              bild: fr.result, deckkraft: hg && typeof hg.deckkraft === 'number' ? hg.deckkraft : 0.35,
              bereich: (hg && hg.bereich) || 'app' });
            if (res && res.ok) { toast('Hintergrundbild gesetzt.'); neu(); }
            else toast((res && res.error) || 'Ging gerade nicht.', 'error');
          };
          fr.readAsDataURL(f);
        };
        bDatei.addEventListener('change', () => { const f = bDatei.files && bDatei.files[0]; bDatei.value = ''; bildHoch(f); });
        const drop = h('div', 'ds-drop' + (hg ? ' mit-bild' : ''));
        drop.id = 'ds-hg-drop';
        if (r.hg_vorschau) {
          const vor = h('img', 'ds-hg-vorschau'); vor.src = r.hg_vorschau; vor.alt = 'Aktuelles Hintergrundbild';
          drop.appendChild(vor);
        }
        const dText = h('div', 'ds-drop-text');
        dText.appendChild(h('span', '', hg ? 'Anderes Bild hierher ziehen oder' : 'Bild hierher ziehen oder'));
        knopf(dText, 'Vom PC wählen …', 'secondary', null, () => bDatei.click());
        drop.appendChild(dText);
        const nurDateien = (ev) => !!(ev.dataTransfer && [...(ev.dataTransfer.types || [])].includes('Files'));
        drop.addEventListener('dragover', (ev) => {
          if (!nurDateien(ev)) return;
          ev.preventDefault(); ev.stopPropagation();
          if (ev.dataTransfer) ev.dataTransfer.dropEffect = 'copy';
          drop.classList.add('ueber');
        });
        drop.addEventListener('dragleave', () => drop.classList.remove('ueber'));
        drop.addEventListener('drop', (ev) => {
          if (!nurDateien(ev)) return;
          ev.preventDefault(); ev.stopPropagation();
          drop.classList.remove('ueber');
          bildHoch(ev.dataTransfer.files && ev.dataTransfer.files[0]);
        });
        sB.appendChild(drop);
        if (hg) {
          sB.appendChild(h('div', 'ds-label', 'Wo soll das Bild sein?'));
          dsChips(sB, [['app', 'Hinter der ganzen App'], ['chat', 'Nur hinter dem Chat']], hg.bereich || 'app',
            async (w) => { await aktion({ aktion: 'hg_bereich', bereich: w }); });
          const sZ = h('label', 'ds-regler');
          const schleierText = (x) => 'Schleier (dunkler = Text besser lesbar): ' + Math.round(x * 100) + ' %';
          const sT = h('span', 'einst-label', schleierText(typeof hg.deckkraft === 'number' ? hg.deckkraft : 0.35));
          const sR = h('input', 'ds-range'); sR.type = 'range'; sR.min = '0'; sR.max = '0.9'; sR.step = '0.05';
          sR.value = String(typeof hg.deckkraft === 'number' ? hg.deckkraft : 0.35);
          sR.id = 'ds-hg-schleier';
          sR.addEventListener('input', () => { sT.textContent = schleierText(Number(sR.value)); });
          sR.addEventListener('change', async () => {
            dsMerk.eigen = Date.now();
            const res = await post('/api/appearance/hintergrund', { deckkraft: Number(sR.value) });
            if (!(res && res.ok)) toast((res && res.error) || 'Ging gerade nicht.', 'error');
          });
          sZ.append(sT, sR);
          sB.appendChild(sZ);
          const wegZeile = h('div', 'ds-zeile');
          knopf(wegZeile, 'Bild entfernen', 'secondary', null, async () => {
            dsMerk.eigen = Date.now();
            const res = await post('/api/appearance/hintergrund-weg', {});
            if (res && res.ok) neu(); else toast((res && res.error) || 'Ging gerade nicht.', 'error');
          });
          sB.appendChild(wegZeile);
        }
        sB.appendChild(h('div', 'ds-label', 'Bilder von Nova'));
        const galerie = h('div', 'ds-galerie');
        galerie.id = 'ds-galerie';
        sB.appendChild(galerie);
        getJson('/api/design/bilder').then((g) => {
          const liste = (g && g.bilder) || [];
          if (!liste.length) {
            galerie.appendChild(h('p', 'wz-note', 'Noch keine. Sag Nova z. B. „Mal mir einen ruhigen Sonnenuntergang '
              + 'und nimm ihn als Hintergrund“ – sie malt selbst oder lässt ein Bild erstellen.'));
            return;
          }
          for (const b of liste) {
            const url = HL.bildUrl(b.url, TOKEN);
            if (!url) continue;
            const k = h('button', 'ds-gal-bild'); k.type = 'button';
            k.title = b.name + ' – als Hintergrund nehmen';
            const img = h('img'); img.src = url; img.alt = b.name; img.loading = 'lazy';
            k.appendChild(img);
            k.addEventListener('click', async () => {
              if (await aktion({ aktion: 'hg_aus_bild', name: b.name })) { toast('Als Hintergrund gesetzt.'); neu(); }
            });
            galerie.appendChild(k);
          }
        });
        notiz(sB, 'Nova kann dir Bilder auch selbst malen – sofort als Bild oder live in Windows-Paint, Strich für '
          + 'Strich. Sag z. B. „Mal mir einen Leuchtturm in Paint“.');

        // 4) Farben – jede Grundfarbe einzeln
        const s4 = sektion(body, 'Farben');
        absatz(s4, 'Jede Farbe der App einzeln. Beim Ziehen siehst du es sofort, gespeichert wird beim Loslassen.');
        const kontrastZeile = h('div', 'ds-kontrast');
        function kontrastWerte() {
          const bg = cssFarbe('bg'); const tx = cssFarbe('text'); const sf = cssFarbe('surface');
          if (!bg || !tx || !sf) return null;
          return [contrast(hexRgb(tx), hexRgb(bg)), contrast(hexRgb(tx), hexRgb(sf))];
        }
        function kontrastNeu() {
          const k = kontrastWerte();
          if (!k) { kontrastZeile.textContent = ''; return; }
          const min = Math.min(k[0], k[1]);
          kontrastZeile.className = 'ds-kontrast ' + (min >= 4.5 ? 'gut' : (min >= 3 ? 'mittel' : 'schlecht'));
          kontrastZeile.textContent = 'Lesbarkeit: Text auf Hintergrund ' + dsZahl(k[0]) + ', auf Flächen ' + dsZahl(k[1])
            + (min >= 4.5 ? ' – gut lesbar' : min >= 3 ? ' – eher schwach (gut ab 4,5)' : ' – kaum lesbar');
        }
        const liste = h('div', 'einst-liste ds-farben');
        const zeilen = [['akzentfarbe', 'Akzent (Knöpfe, Hervorhebungen)', e.akzentfarbe],
          ['sphaere_farbe', 'Novas Sphäre', e.sphaere_farbe]]
          .concat(DESIGN_FARBEN.map(([k, l]) => [k, l, eigeneFarben[k]]));
        for (const [key, label, eigen] of zeilen) {
          const z = h('div', 'einst-zeile');
          const lab = h('span', 'einst-label', label);
          if (eigen) lab.appendChild(h('span', 'ds-eigen', ' · eigene'));
          z.appendChild(lab);
          const wrap = h('div', 'farb-wrap');
          const fi = h('input', 'farb-pick'); fi.type = 'color';
          fi.value = zuHex(eigen) || cssFarbe(key === 'akzentfarbe' ? 'accent' : key === 'sphaere_farbe' ? 'orb-a' : key) || '#888888';
          fi.setAttribute('aria-label', label);
          const grund = key !== 'akzentfarbe' && key !== 'sphaere_farbe';
          if (grund) {
            fi.addEventListener('input', () => { document.documentElement.style.setProperty('--' + key, fi.value); kontrastNeu(); });
          }
          let vorher = fi.value;
          fi.addEventListener('change', async () => {
            const k = grund && ['bg', 'surface', 'text'].includes(key) ? kontrastWerte() : null;
            if (k && Math.min(k[0], k[1]) < 2) {   // Sperre: sonst könnte man sich die ganze App unlesbar machen
              document.documentElement.style.removeProperty('--' + key);
              fi.value = vorher;
              kontrastNeu();
              toast('So wäre der Text nicht mehr lesbar – diese Farbe habe ich nicht gespeichert.', 'error');
              return;
            }
            vorher = fi.value;
            const ok = await aktion({ aktion: 'farbe', name: key, wert: fi.value });
            if (grund) setTimeout(() => { document.documentElement.style.removeProperty('--' + key); kontrastNeu(); }, 900);
            if (ok && !lab.querySelector('.ds-eigen')) lab.appendChild(h('span', 'ds-eigen', ' · eigene'));
            if (ok) weg.disabled = false;
          });
          wrap.appendChild(fi);
          const weg = h('button', 'farb-weg', 'Zurücksetzen'); weg.type = 'button';
          weg.disabled = !eigen;
          weg.addEventListener('click', async () => {
            document.documentElement.style.removeProperty('--' + key);
            if (await aktion({ aktion: 'farbe', name: key, wert: '' })) setTimeout(neu, 400);
          });
          wrap.appendChild(weg);
          z.appendChild(wrap);
          liste.appendChild(z);
        }
        s4.appendChild(liste);
        s4.appendChild(kontrastZeile);
        kontrastNeu();
        if (Object.keys(eigeneFarben).length) {
          knopf(s4, 'Alle eigenen Grundfarben zurücksetzen', 'secondary', 'refresh', async () => {
            if (await aktion({ aktion: 'farben_weg' })) setTimeout(neu, 400);
          });
        }
        const zuFarben = h('p', 'wz-note', 'Blasenfarben, Chat-Hintergrund und Hintergrundbild: ');
        const lf = h('button', 'ds-link', 'Nachrichten-Farben öffnen'); lf.type = 'button';
        lf.addEventListener('click', () => open('farben'));
        zuFarben.appendChild(lf);
        s4.appendChild(zuFarben);

        // 5) Schrift & Form
        const s5 = sektion(body, 'Schrift & Form');
        s5.appendChild(h('div', 'ds-label', 'Schriftart'));
        dsChips(s5, (r.schriften || []).map((x) => [x.id, x.name, (b) => { if (x.stapel) b.style.fontFamily = x.stapel; }]),
          e.schriftart || 'standard', (w) => aktion({ aktion: 'setzen', schriftart: w }));
        const gZeile = h('label', 'ds-regler');
        const groesse = Number(e.schriftgroesse) || 100;
        const gText = h('span', 'einst-label', 'Schriftgröße: ' + groesse + ' %');
        const gIn = h('input', 'ds-range'); gIn.type = 'range'; gIn.min = '80'; gIn.max = '140'; gIn.step = '5'; gIn.value = String(groesse);
        gIn.addEventListener('input', () => { gText.textContent = 'Schriftgröße: ' + gIn.value + ' %'; });
        gIn.addEventListener('change', () => aktion({ aktion: 'setzen', schriftgroesse: Number(gIn.value) === 100 ? '' : Number(gIn.value) }));
        gZeile.append(gText, gIn);
        s5.appendChild(gZeile);
        s5.appendChild(h('div', 'ds-label', 'Ecken'));
        dsChips(s5, [['eckig', 'Eckig'], ['normal', 'Normal'], ['rund', 'Rund']], e.ecken || 'normal',
          (w) => aktion({ aktion: 'setzen', ecken: w === 'normal' ? '' : w }));
        s5.appendChild(h('div', 'ds-label', 'Abstände'));
        dsChips(s5, [['kompakt', 'Kompakt'], ['normal', 'Normal'], ['luftig', 'Luftig']], e.dichte || 'normal',
          (w) => aktion({ aktion: 'setzen', dichte: w === 'normal' ? '' : w }));
        s5.appendChild(h('div', 'ds-label', 'Novas Gesicht (Avatar)'));
        const avArt = ['sphaere', 'gesicht', 'figur', 'bild', 'buchstabe'].includes(e.avatar) ? e.avatar : 'sphaere';
        dsChips(s5, [
          ['sphaere', 'Leuchtende Sphäre'],
          ['gesicht', 'Sphäre mit Gesicht'],
          ['figur', 'Begleitfigur'],
          ['bild', 'Eigenes Bild'],
          ['buchstabe', 'Buchstabe'],
        ], avArt,
          async (w) => { await aktion({ aktion: 'setzen', avatar: w === 'sphaere' ? '' : w }); neu(); });
        const reich = avArt === 'gesicht' || avArt === 'figur' || avArt === 'bild';
        if (avArt === 'gesicht') notiz(s5, 'Die Sphäre bekommt ein Gesicht und zeigt Gefühle – je nachdem, was Nova gerade tut.');
        if (avArt === 'figur') notiz(s5, 'Eine kleine 2D-Begleitfigur mit Mimik. Sie winkt, denkt mit, „tippt“ beim Arbeiten und freut sich, wenn etwas fertig ist.');

        // Eigenes Bild hochladen (Avatar-Art „Eigenes Bild“): ein Charakter/Form, den Nova belebt.
        if (avArt === 'bild') {
          absatz(s5, 'Lade ein Bild hoch (z. B. eine Figur oder Form) – Nova belebt es als Begleiter: '
            + 'es atmet, schwebt und reagiert (freut sich, zuckt bei Fehlern), mit einem Schein in Novas Farbe. Ein Update ändert es nie.');
          const aDatei = document.createElement('input');
          aDatei.type = 'file'; aDatei.accept = 'image/png,image/jpeg,image/webp,image/gif'; aDatei.hidden = true;
          s5.appendChild(aDatei);
          const avatarHoch = (f) => {
            if (!f) return;
            if (!/^image\/(png|jpe?g|webp|gif)$/.test(f.type || '')) { toast('Bitte ein Bild (PNG, JPG, WebP oder GIF).', 'error'); return; }
            if (f.size > 8 * 1024 * 1024) { toast('Das Bild ist zu groß (höchstens 8 MB).', 'error'); return; }
            const fr = new FileReader();
            fr.onload = async () => {
              dsMerk.eigen = Date.now();
              const res = await post('/api/avatar/bild', { bild: fr.result });
              if (res && res.ok) { toast('Avatar-Bild gesetzt.'); neu(); }
              else toast((res && res.error) || 'Ging gerade nicht.', 'error');
            };
            fr.readAsDataURL(f);
          };
          aDatei.addEventListener('change', () => { const f = aDatei.files && aDatei.files[0]; aDatei.value = ''; avatarHoch(f); });
          const aDrop = h('div', 'ds-drop' + (r.avatar_vorschau ? ' mit-bild' : ''));
          if (r.avatar_vorschau) {
            const vor = h('img', 'ds-hg-vorschau'); vor.src = r.avatar_vorschau; vor.alt = 'Aktuelles Avatar-Bild';
            aDrop.appendChild(vor);
          }
          const adText = h('div', 'ds-drop-text');
          adText.appendChild(h('span', '', r.avatar_vorschau ? 'Anderes Bild hierher ziehen oder' : 'Bild hierher ziehen oder'));
          knopf(adText, 'Vom PC wählen …', 'secondary', null, () => aDatei.click());
          aDrop.appendChild(adText);
          const nurDateienA = (ev) => !!(ev.dataTransfer && [...(ev.dataTransfer.types || [])].includes('Files'));
          aDrop.addEventListener('dragover', (ev) => { if (!nurDateienA(ev)) return; ev.preventDefault(); ev.stopPropagation(); if (ev.dataTransfer) ev.dataTransfer.dropEffect = 'copy'; aDrop.classList.add('ueber'); });
          aDrop.addEventListener('dragleave', () => aDrop.classList.remove('ueber'));
          aDrop.addEventListener('drop', (ev) => { if (!nurDateienA(ev)) return; ev.preventDefault(); ev.stopPropagation(); aDrop.classList.remove('ueber'); avatarHoch(ev.dataTransfer.files && ev.dataTransfer.files[0]); });
          s5.appendChild(aDrop);
          if (r.avatar_vorschau) {
            const wegZ = h('div', 'ds-zeile');
            knopf(wegZ, 'Bild entfernen', 'secondary', null, async () => {
              dsMerk.eigen = Date.now();
              const res = await post('/api/avatar/bild-weg', {});
              if (res && res.ok) neu(); else toast((res && res.error) || 'Ging gerade nicht.', 'error');
            });
            s5.appendChild(wegZ);
          }
        }

        // Gefühle (Mimik) an/aus – nur bei einem Gesicht sinnvoll.
        if (avArt === 'gesicht' || avArt === 'figur') {
          s5.appendChild(h('div', 'ds-label', 'Gefühle im Gesicht'));
          dsChips(s5, [['an', 'An (zeigt Stimmung)'], ['aus', 'Aus (neutrale Miene)']], e.gefuehle === 'aus' ? 'aus' : 'an',
            (w) => aktion({ aktion: 'setzen', gefuehle: w === 'an' ? '' : w }));
        }

        // Live-Vorschau der Emotionen (am sichtbaren Begleiter).
        if (reich && window.NovaAvatar) {
          s5.appendChild(h('div', 'ds-label', 'Gefühle ausprobieren'));
          notiz(s5, 'Tippe auf ein Gefühl – Nova zeigt es gleich am Begleiter.');
          const probe = h('div', 'ds-emo-proben');
          const emos = [['neutral', 'Neutral'], ['denkt', 'Denkt nach'], ['arbeitet', 'Arbeitet'],
            ['spricht', 'Spricht'], ['freut', 'Freut sich'], ['fehler', 'Besorgt']];
          for (const [key, label] of emos) {
            knopf(probe, label, 'secondary', null, () => { if (window.NovaAvatar) NovaAvatar.preview(key); });
          }
          knopf(probe, 'Automatisch', 'secondary', null, () => { if (window.NovaAvatar) NovaAvatar.preview(null); });
          s5.appendChild(probe);
        }

        s5.appendChild(h('div', 'ds-label', 'Bewegung'));
        dsChips(s5, [['ruhig', 'Ruhig'], ['normal', 'Normal'], ['lebhaft', 'Lebhaft']], e.bewegung || 'normal',
          (w) => aktion({ aktion: 'setzen', bewegung: w === 'normal' ? '' : w }));

        // 5b) Aufbau & Chat: wo was steht und wie der Chat aussieht (Standard = leerer Wert)
        const sA = sektion(body, 'Aufbau & Chat');
        const aufbau = (label, key, wahl, standard) => {
          sA.appendChild(h('div', 'ds-label', label));
          dsChips(sA, wahl, e[key] || standard,
            (w) => aktion({ aktion: 'setzen', [key]: w === standard ? '' : w }));
        };
        aufbau('Seitenleiste', 'seitenleiste', [['links', 'Links'], ['rechts', 'Rechts']], 'links');
        aufbau('Breite der Seitenleiste', 'leistenbreite',
          [['schmal', 'Schmal'], ['normal', 'Normal'], ['breit', 'Breit']], 'normal');
        aufbau('Breite des Chats', 'chatbreite',
          [['schmal', 'Schmal'], ['normal', 'Normal'], ['breit', 'Breit'], ['voll', 'Ganze Breite']], 'normal');
        aufbau('Novas Antworten', 'nachrichten', [['blasen', 'In Blasen'], ['schlicht', 'Schlicht, ohne Kasten']], 'blasen');
        aufbau('Deine Nachrichten', 'meine_seite', [['rechts', 'Rechts'], ['links', 'Links']], 'rechts');
        aufbau('Novas Gesicht neben Antworten', 'antwort_gesicht', [['zeigen', 'Zeigen'], ['aus', 'Ausblenden']], 'zeigen');
        aufbau('Animationen', 'animationen', [['an', 'An'], ['aus', 'Aus (ruhiger)']], 'an');
        absatz(sA, 'Seitenleiste und ihre Breite wirken in breiten Fenstern. Am Handy und im Stil „Einfach“ '
          + 'klappt die Leiste ohnehin über das Menü auf.');

        // 6) Themes aus dem Web
        const s6 = sektion(body, 'Themes aus dem Web');
        absatz(s6, 'Übernimm ein fertiges Farbthema: einen Nova-Design-Code, ein VS-Code-Theme, ein Windows-Terminal-'
          + 'Schema oder ein Base16-Schema. Nova prüft es vorher auf Lesbarkeit und übernimmt nur Farben – nie Code.');
        const urlZeile = h('div', 'ds-zeile');
        const url = h('input', 'ds-eingabe'); url.type = 'url'; url.placeholder = 'https://… Link zur Theme-Datei (z. B. auf GitHub)';
        url.setAttribute('aria-label', 'Adresse der Theme-Datei');
        urlZeile.appendChild(url);
        const ergBox = h('div', 'ds-pruef');
        const uebernehmen = h('button', 'btn primary'); uebernehmen.type = 'button'; uebernehmen.hidden = true;
        uebernehmen.append(icon('check'), document.createTextNode('Übernehmen'));
        function pruefErgebnis(res) {
          dsMerk.pruef = res && res.ok ? res : null;
          if (!res || !res.ok) { ergBox.replaceChildren(); uebernehmen.hidden = true; toast((res && res.error) || 'Ging nicht.', 'error'); return; }
          pruefAnzeige(ergBox, res.pruefung, res.art + (res.adresse ? ' · ' + res.adresse.replace(/^https:\/\//, '').slice(0, 60) : ''));
          uebernehmen.hidden = !res.pruefung.ok;
        }
        const ladenBtn = knopf(urlZeile, 'Laden & prüfen', 'secondary', 'globe', async () => {
          if (!url.value.trim()) { url.focus(); return; }
          ladenBtn.disabled = true;
          const res = await post('/api/design', { aktion: 'web', url: url.value.trim() });
          ladenBtn.disabled = false;
          pruefErgebnis(res);
        });
        s6.appendChild(urlZeile);
        const ta = h('textarea', 'ds-text'); ta.rows = 4;
        ta.placeholder = 'Oder hier einfügen: NOVA-DESIGN-1:…, Theme-JSON oder Base16 (base00: …)';
        ta.setAttribute('aria-label', 'Design-Code oder Theme einfügen');
        s6.appendChild(ta);
        const taZeile = h('div', 'ds-zeile');
        knopf(taZeile, 'Prüfen', 'secondary', 'eye', async () => {
          if (!ta.value.trim()) { ta.focus(); return; }
          pruefErgebnis(await post('/api/design', { aktion: 'pruefen', text: ta.value }));
        });
        const datei = document.createElement('input'); datei.type = 'file';
        datei.accept = '.json,.jsonc,.yaml,.yml,.txt'; datei.hidden = true;
        datei.addEventListener('change', () => {
          const f = datei.files && datei.files[0]; datei.value = '';
          if (!f) return;
          if (f.size > 512 * 1024) { toast('Die Datei ist zu groß für ein Theme.', 'error'); return; }
          const fr = new FileReader();
          fr.onload = async () => { ta.value = String(fr.result || ''); pruefErgebnis(await post('/api/design', { aktion: 'pruefen', text: ta.value })); };
          fr.readAsText(f);
        });
        taZeile.appendChild(datei);
        knopf(taZeile, 'Datei wählen …', 'secondary', 'file', () => datei.click());
        s6.appendChild(taZeile);
        s6.appendChild(ergBox);
        const uZeile = h('div', 'ds-zeile');
        uZeile.appendChild(uebernehmen);
        s6.appendChild(uZeile);
        uebernehmen.addEventListener('click', async () => {
          if (!dsMerk.pruef) return;
          const res = await aktion({ aktion: 'anwenden', design: dsMerk.pruef.pruefung.design });
          if (res) { toast('Design übernommen.', 'ok'); dsMerk.pruef = null; neu(); }
        });
        notiz(s6, 'Tipp: Viele Themes gibt es als Datei auf GitHub – öffne die .json- oder .yaml-Datei und nimm ihren Link. '
          + 'Gefällt es dir nicht, wählst du einfach wieder eine Vorlage oder „Original“.');

        // 7) Teilen (erst nach Prüfung)
        const s7 = sektion(body, 'Design teilen');
        absatz(s7, 'Mach aus deinem Design einen Code, den andere bei sich einfügen können. Vorher prüft Nova: '
          + 'gut lesbar (Kontrast ab 4,5), nur Farben und Einstellungen, keine Links im Namen. Dein eigenes CSS '
          + 'und dein Hintergrundbild bleiben privat.');
        const tName = h('input', 'ds-eingabe'); tName.placeholder = 'Name des Designs (Pflicht)'; tName.maxLength = 40;
        const tAutor = h('input', 'ds-eingabe'); tAutor.placeholder = 'Dein Name oder Spitzname (freiwillig)'; tAutor.maxLength = 40;
        const tBeschr = h('input', 'ds-eingabe'); tBeschr.placeholder = 'Kurze Beschreibung (freiwillig)'; tBeschr.maxLength = 200;
        tName.setAttribute('aria-label', 'Name des Designs');
        tAutor.setAttribute('aria-label', 'Name des Erstellers');
        tBeschr.setAttribute('aria-label', 'Beschreibung');
        s7.append(tName, tAutor, tBeschr);
        const tErg = h('div', 'ds-pruef');
        const tZeile = h('div', 'ds-zeile');
        knopf(tZeile, 'Prüfen & Code erzeugen', 'primary', 'sparkles', async () => {
          const res = await post('/api/design', { aktion: 'teilen', name: tName.value, autor: tAutor.value, beschreibung: tBeschr.value });
          tErg.replaceChildren();
          if (!res || !res.pruefung) { toast((res && res.error) || 'Ging nicht.', 'error'); return; }
          pruefAnzeige(tErg, res.pruefung, res.ok ? 'bereit zum Teilen' : 'noch nicht teilbar');
          if (!res.ok) return;
          const code = h('textarea', 'ds-text ds-code'); code.readOnly = true; code.rows = 3; code.value = res.code;
          code.setAttribute('aria-label', 'Teilen-Code');
          tErg.appendChild(code);
          const z = h('div', 'ds-zeile');
          knopf(z, 'Code kopieren', 'secondary', 'copy', async () => {
            try { await navigator.clipboard.writeText(res.code); toast('Code kopiert.', 'ok'); } catch (_) { code.select(); toast('Markiert – mit Strg+C kopieren.', 'info'); }
          });
          tErg.appendChild(z);
          if (res.datei) notiz(tErg, 'Auch als Datei gespeichert: ' + res.datei);
          notiz(tErg, 'Teilen kannst du den Code z. B. in der Nova-Community – gepostet wird nichts von allein.');
        });
        s7.appendChild(tZeile);
        s7.appendChild(tErg);

        // 8) Meine Designs
        const s8 = sektion(body, 'Meine Designs');
        const mZeile = h('div', 'ds-zeile');
        const mName = h('input', 'ds-eingabe'); mName.placeholder = 'Name für das aktuelle Design'; mName.maxLength = 40;
        mName.setAttribute('aria-label', 'Name für das aktuelle Design');
        mZeile.appendChild(mName);
        knopf(mZeile, 'Sichern', 'secondary', 'star', async () => {
          if (!mName.value.trim()) { mName.focus(); return; }
          if (await aktion({ aktion: 'sichern', name: mName.value.trim() })) { toast('Gesichert.', 'ok'); neu(); }
        });
        s8.appendChild(mZeile);
        const meine = r.meine || [];
        if (!meine.length) notiz(s8, 'Noch keine eigenen Designs gesichert – so kannst du jederzeit zwischen deinen Looks wechseln.');
        for (const d of meine) {
          const z = h('div', 'ds-mein');
          const info = h('div', 'ds-mein-info');
          info.appendChild(h('b', '', d.name));
          const f = d.farben || {};
          farbFelder(info, [f.bg, f.surface, f.text, d.akzentfarbe]);
          z.appendChild(info);
          knopf(z, 'Anwenden', 'secondary', 'check', async () => {
            if (await aktion({ aktion: 'meine_anwenden', name: d.name })) { toast('„' + d.name + '“ ist aktiv.', 'ok'); neu(); }
          });
          knopf(z, 'Löschen', 'secondary', 'trash', async () => {
            const ok = await confirmDialog({ icon: 'trash', title: 'Design „' + d.name + '“ löschen?',
              body: 'Es verschwindet aus „Meine Designs“. Dein aktuelles Aussehen bleibt, wie es ist.',
              ok: 'Löschen', cancel: 'Behalten', cls: 'risk-moderate' });
            if (ok && await aktion({ aktion: 'meine_loeschen', name: d.name, bestaetigt: true })) neu();
          });
          s8.appendChild(z);
        }

        // 9) Eigenes CSS
        const s9 = dsKlappe(body, 'css', 'Eigenes CSS (für Fortgeschrittene)', false);
        notiz(s9, 'Für alles, was oben fehlt. Nur Aussehen – keine Adressen oder Dateien von außen. Wird nie geteilt.');
        const css = h('textarea', 'ds-text ds-css'); css.rows = 8; css.spellcheck = false; css.value = r.css || '';
        css.setAttribute('aria-label', 'Eigenes CSS');
        css.placeholder = '.bubble { border-radius: 4px; }';
        s9.appendChild(css);
        const cZ = h('div', 'ds-zeile');
        knopf(cZ, 'CSS speichern', 'secondary', 'check', async () => {
          const res = await aktion({ aktion: 'css', css: css.value });
          if (res) { css.value = res.css || ''; toast('Eigenes CSS gespeichert.', 'ok'); }
        });
        s9.appendChild(cZ);

        // 10) Zurücksetzen
        const s10 = sektion(body, '');
        knopf(s10, 'Design zurücksetzen', 'secondary', 'refresh', async () => {
          const ok = await confirmDialog({ icon: 'refresh', title: 'Design zurücksetzen?',
            body: 'Vorlage, eigene Farben, Schrift, Form und Calminium gehen zurück aufs Original. Hintergrundbild, '
              + 'eigenes CSS und „Meine Designs“ bleiben.', ok: 'Zurücksetzen', cancel: 'Abbrechen', cls: 'risk-moderate' });
          if (ok && await aktion({ aktion: 'zuruecksetzen', bestaetigt: true })) { toast('Design zurückgesetzt.', 'ok'); neu(); }
        });
      });
    }
    function designLive() { if (aktiv === 'design' && designRef) designRef(); }

    // ---- Live-Kopplung: Handy <-> PC (zusehen + eingreifen, nur im Heim-WLAN) -----------------------
    const kpLog = [];          // Ereignisse der anderen Nova (zuletzt 300)
    let kpRef = null;          // offener Reiter: (ev) => nachfuehren
    let kpZustandRef = null;   // offener Reiter: (zustand) => neu aufbauen
    function kopplungEreignis(ev) {
      kpLog.push(ev); if (kpLog.length > 300) kpLog.splice(0, kpLog.length - 300);
      if (aktiv === 'kopplung' && kpRef) kpRef(ev);
    }
    function kopplungZustand(z) { if (aktiv === 'kopplung' && kpZustandRef) kpZustandRef(z); }
    // ---- Schutzwächter: Last, Schadensgefahr, Schadsoftware (assistant/schutzwaechter.py) ----
    let schutzRef = null;
    function renderSchutz(body) {
      const s = sektion(body, 'Schutzwächter');
      absatz(s, 'Nova beobachtet laufend deinen PC. Ist er länger am Anschlag, tritt sie kürzer. Droht ein Schaden '
        + '(Hitze, leerer Akku, volles Systemlaufwerk), warnt sie – und fährt den PC auf Wunsch mit abbrechbarem '
        + 'Countdown herunter. Sicher erkannte Schadsoftware kann sie selbst stoppen. Alles schaltest und stellst du in '
        + 'den Einstellungen ein.');
      const werte = h('div', 'sw-werte'); s.appendChild(werte);
      const knoepfe = h('div', 'et-erg-knoepfe'); s.appendChild(knoepfe);
      const evSek = sektion(body, 'Letzte Meldungen');
      const evBox = h('div', 'sw-ereignisse'); evSek.appendChild(evBox);
      let z = null;
      function zahlOder(v, einheit, sonst) { return v == null ? sonst : (Math.round(v * 10) / 10) + einheit; }
      function kachel(titel, wert, stufe) {
        const k = h('div', 'sw-kachel' + (stufe ? ' sw-' + stufe : ''));
        k.append(h('div', 'sw-titel', titel), h('div', 'sw-wert', wert));
        werte.appendChild(k);
      }
      function fuellen() {
        werte.replaceChildren(); knoepfe.replaceChildren(); evBox.replaceChildren();
        if (!z) { werte.appendChild(h('div', 'et-leer', 'Lädt …')); return; }
        if (z.ok === false) { werte.appendChild(h('div', 'et-k-fehler', z.error || 'Nicht verfügbar.')); return; }
        const st = (v, g) => v == null ? '' : v >= g ? 'rot' : v >= g - 15 ? 'gelb' : 'gruen';
        kachel('Zustand', !z.an ? 'aus' : z.gedrosselt ? 'gedrosselt' : 'normal', z.gedrosselt ? 'gelb' : z.an ? 'gruen' : '');
        kachel('Prozessor', zahlOder(z.cpu, ' %', 'misst …'), st(z.cpu, 95));
        kachel('Arbeitsspeicher', zahlOder(z.ram, ' %', 'misst …') + (z.ram_frei_gb != null ? ' · ' + z.ram_frei_gb + ' GB frei' : ''), st(z.ram, 92));
        kachel('Systemlaufwerk frei', zahlOder(z.platte_frei_gb, ' GB', '–'), z.platte_frei_gb != null && z.platte_frei_gb < 5 ? 'gelb' : '');
        kachel('Temperatur', z.temp == null ? 'meldet der PC nicht' : z.temp + ' °C', st(z.temp, 95));
        kachel('Akku', z.akku ? z.akku.prozent + ' %' + (z.akku.am_strom ? ' · am Strom' : ' · Akkubetrieb') : 'kein Akku', '');
        kachel('Schadensgefahr', (z.gefahr || 0) + ' %', (z.gefahr || 0) >= (z.schwelle || 90) ? 'rot' : (z.gefahr || 0) >= 50 ? 'gelb' : 'gruen');
        kachel('Bei Gefahr herunterfahren', z.herunterfahren ? 'an (ab ' + z.schwelle + ' %)' : 'aus', '');
        kachel('Schadsoftware selbst stoppen', z.schadware_auto ? 'an' : 'aus (nur melden)', '');
        if ((z.gefahr_gruende || []).length) {
          const g = h('ul', 'sw-gruende');
          for (const t of z.gefahr_gruende) g.appendChild(h('li', null, t));
          werte.appendChild(g);
        }
        knopf(knoepfe, 'Jetzt prüfen', 'secondary', 'refresh', async (ev) => {
          ev.currentTarget.disabled = true;
          const r = await post('/api/schutz', { aktion: 'pruefen' });
          if (r) { z = r; fuellen(); }
        });
        knopf(knoepfe, 'Einstellungen', 'secondary', 'sliders', () => open('einstellungen'));
        if (z.countdown_bis) {
          knopf(knoepfe, 'Herunterfahren abbrechen', 'primary', 'x', () => schutzAbbrechen());
        }
        const liste = (z.ereignisse || []).slice().reverse();
        if (!liste.length) evBox.appendChild(h('div', 'et-leer', 'Noch keine Meldungen – alles ruhig.'));
        for (const e of liste) {
          const zeile = h('div', 'sw-ereignis sw-e-' + e.art);
          zeile.append(h('span', 'sw-zeit', new Date(e.zeit * 1000).toLocaleTimeString()), h('span', null, e.text));
          evBox.appendChild(zeile);
        }
      }
      async function laden() {
        z = await getJson('/api/schutz');
        if (body.isConnected) fuellen();
      }
      schutzRef = (ev) => { if (ev && ev.zustand) { z = { ok: true, ...ev.zustand }; fuellen(); } else laden(); };
      const takt = setInterval(() => { if (!body.isConnected) { clearInterval(takt); return; } laden(); }, 15000);
      fuellen(); laden();
    }

    function renderKopplung(body) {
      const s = sektion(body, 'Handy & PC live');
      absatz(s, 'Koppelt die Nova am PC mit deinem Handy. Dann siehst du auf dem einen Gerät live, was Nova auf dem '
        + 'anderen gerade macht – und kannst eingreifen: ihr etwas sagen, sie sofort umlenken oder stoppen. '
        + 'Funktioniert im selben WLAN; alles bleibt in deinem Heimnetz.');
      const box = h('div', 'kp-box'); s.appendChild(box);
      const live = sektion(body, ''); live.hidden = true;
      let zustand = null;

      function partnerName() { return (zustand && zustand.partner_name) || (zustand && zustand.rolle === 'gast' ? 'PC' : 'Handy'); }

      async function aktion(daten, okText) {
        const r = await post('/api/kopplung', daten);
        if (r && r.ok) { if (okText) toast(okText, 'ok'); aufbauen(r.zustand); }
        else { toast((r && r.error) || 'Ging gerade nicht.', 'error'); if (r && r.zustand) aufbauen(r.zustand); }
        return r;
      }

      function aufbauen(z) {
        zustand = z || {};
        box.replaceChildren();
        if (!zustand.rolle) {
          const k1 = h('div', 'kp-karte');
          k1.appendChild(h('h4', null, 'Dieses Gerät zeigt sich (meist der PC)'));
          absatz(k1, 'Startet die Kopplung und zeigt einen QR-Code. Den scannst du mit dem Handy – schon siehst du '
            + 'Nova live und kannst ihr schreiben. Beim ersten Mal fragt Windows, ob Nova im Heimnetz erreichbar sein '
            + 'darf: „Private Netzwerke“ erlauben.');
          const b1 = h('div', 'wz-btns'); k1.appendChild(b1);
          knopf(b1, 'Kopplung starten', 'primary', 'smartphone', () => aktion({ aktion: 'gastgeber' }, 'Kopplung läuft.'));
          box.appendChild(k1);
          const k2 = h('div', 'kp-karte');
          k2.appendChild(h('h4', null, 'Mit einem gekoppelten PC verbinden (Nova auf dem Handy)'));
          absatz(k2, 'Läuft auf diesem Gerät eine eigene Nova (z. B. auf dem Handy), füge hier den Link vom PC ein. '
            + 'Dann sieht auch der PC live, was Nova hier macht, und kann ihr Aufträge geben.');
          const zeile = h('div', 'kp-zeile');
          const feld = h('input', 'kp-link'); feld.type = 'url'; feld.placeholder = 'http://192.168.…:8766/?k=…';
          feld.setAttribute('aria-label', 'Kopplungs-Link vom PC');
          zeile.appendChild(feld);
          knopf(zeile, 'Verbinden', 'secondary', 'globe', () => {
            if (!feld.value.trim()) { feld.focus(); return; }
            aktion({ aktion: 'verbinden', link: feld.value.trim() }, 'Verbinde mit dem PC …');
          });
          k2.appendChild(zeile);
          box.appendChild(k2);
          live.hidden = true;
          return;
        }
        const kopf = h('div', 'kp-kopf');
        if (zustand.rolle === 'gastgeber') {
          statusPille(kopf, zustand.zuschauer > 0 || zustand.partner_verbunden,
            zustand.partner_verbunden ? `${partnerName()}-Nova verbunden` : `${zustand.zuschauer} Gerät(e) schauen zu`,
            'Wartet aufs Handy');
          box.appendChild(kopf);
          const qr = h('div', 'kp-qr');
          if (zustand.qr_svg) {
            const img = h('img'); img.alt = 'QR-Code für die Kopplung';
            img.src = 'data:image/svg+xml;charset=utf-8,' + encodeURIComponent(zustand.qr_svg);
            qr.appendChild(img);
          }
          const rechts = h('div', 'kp-qr-text');
          absatz(rechts, 'Mit dem Handy scannen (Kamera-App) oder den Link dort öffnen – im Browser oder in der Nova-Handy-App.');
          const link = h('code', 'kp-linktext', zustand.link || ''); rechts.appendChild(link);
          const btns = h('div', 'wz-btns'); rechts.appendChild(btns);
          knopf(btns, 'Link kopieren', 'secondary', 'copy', async () => {
            try { await navigator.clipboard.writeText(zustand.link); toast('Link kopiert.', 'ok'); }
            catch (e) { toast('Kopieren ging nicht – bitte von Hand markieren.', 'error'); }
          });
          if (!zustand.qr_svg) notiz(rechts, 'QR-Code geht hier gerade nicht – öffne den Link am Handy (z. B. per Nachricht an dich selbst).');
          if (zustand.kein_netz) notiz(rechts, 'Kein WLAN gefunden – das Handy erreicht den PC so nicht. Ist der PC im Heimnetz?');
          qr.appendChild(rechts);
          box.appendChild(qr);
        } else {
          statusPille(kopf, zustand.partner_verbunden, `Verbunden mit Nova am ${partnerName()}`, 'Nicht verbunden');
          box.appendChild(kopf);
          if (zustand.fehler) notiz(box, zustand.fehler);
        }
        const opt = h('div', 'kp-zeile');
        if (zustand.bildschirm_moeglich) {
          const lab = h('label', 'kp-schalter');
          const cb = h('input'); cb.type = 'checkbox'; cb.checked = !!zustand.bildschirm;
          cb.addEventListener('change', () => aktion({ aktion: 'bildschirm', an: cb.checked },
            cb.checked ? 'Bildschirm wird live geteilt.' : 'Bildschirm wird nicht mehr geteilt.'));
          lab.appendChild(cb);
          lab.appendChild(document.createTextNode(zustand.rolle === 'gastgeber'
            ? ' Meinen Bildschirm live mitsenden' : ' Bildschirm des PCs live zeigen'));
          opt.appendChild(lab);
        }
        knopf(opt, 'Kopplung beenden', 'secondary', 'x', () => aktion({ aktion: 'trennen' }, 'Kopplung beendet.'));
        if (zustand.rolle === 'gastgeber') {
          knopf(opt, 'Neuer Schlüssel', 'secondary', 'refresh', () => aktion({ aktion: 'gastgeber', neu: true },
            'Neuer Schlüssel – alte Links gelten nicht mehr.'));
        }
        box.appendChild(opt);
        if (zustand.rolle === 'gastgeber' && zustand.bildschirm) {
          notiz(box, 'Dein Bildschirm wird gerade live an das gekoppelte Gerät gesendet.');
        }
        liveAufbauen();
      }

      // ---- Live-Ansicht der anderen Nova + Eingreifen
      let feed = null; let blase = null; let schirm = null;
      function liveAufbauen() {
        live.hidden = false; live.replaceChildren();
        live.appendChild(h('h3', 'wz-h', `Live: Nova am ${partnerName()}`));
        if (zustand.rolle === 'gastgeber' && !zustand.partner_verbunden) {
          feed = null; schirm = null;
          notiz(live, 'Läuft auf dem Handy eine eigene Nova und ist sie mit dem Link verbunden, siehst du hier live, '
            + 'was sie macht, und kannst ihr Aufträge geben. Vom Handy-Browser aus siehst und steuerst du den PC auch ohne.');
          return;
        }
        schirm = h('img', 'kp-schirm'); schirm.alt = `Bildschirm (${partnerName()}, live)`; schirm.hidden = true;
        live.appendChild(schirm);
        feed = h('div', 'kp-feed'); feed.setAttribute('aria-live', 'polite');
        live.appendChild(feed);
        blase = null;
        if (!kpLog.length) feed.appendChild(h('p', 'wz-note', 'Noch nichts passiert. Sobald Nova dort arbeitet, siehst du es hier live.'));
        for (const ev of kpLog) zeigen(ev, true);
        const form = h('div', 'kp-eingabe');
        const ta = h('textarea'); ta.rows = 2; ta.maxLength = 4000;
        ta.placeholder = `Sag der Nova am ${partnerName()}, was sie tun soll …`;
        form.appendChild(ta);
        const reihe = h('div', 'kp-zeile');
        const lab = h('label', 'kp-schalter'); const sofort = h('input'); sofort.type = 'checkbox';
        lab.appendChild(sofort); lab.appendChild(document.createTextNode(' Sofort (unterbrechen)'));
        reihe.appendChild(lab);
        const senden = async () => {
          const t = ta.value.trim(); if (!t) { ta.focus(); return; }
          const r = await post('/api/kopplung', { aktion: 'senden', text: t, unterbrechen: sofort.checked });
          if (r && r.ok) { ta.value = ''; sofort.checked = false; toast(`An die Nova am ${partnerName()} geschickt.`, 'ok'); }
          else toast((r && r.error) || 'Ging gerade nicht.', 'error');
        };
        ta.addEventListener('keydown', (e) => {
          if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); senden(); }
        });
        knopf(reihe, 'Senden', 'primary', 'send', senden);
        knopf(reihe, 'Stopp', 'secondary', 'stop', async () => {
          const r = await post('/api/kopplung', { aktion: 'stopp' });
          if (r && r.ok) toast('Stopp geschickt.', 'ok'); else toast((r && r.error) || 'Ging gerade nicht.', 'error');
        });
        form.appendChild(reihe);
        live.appendChild(form);
      }
      function zeigen(ev, still) {
        if (!feed) return;
        const e = ev.ereignis || {};
        const leer = feed.querySelector('.wz-note'); if (leer && e.type !== 'bildschirm') leer.remove();
        const neu = (cls, text) => { const d = h('div', cls, text); feed.appendChild(d); return d; };
        switch (e.type) {
          case 'user': blase = null; neu('kp-msg nutzer', e.text || ''); break;
          case 'chunk':
            if (!blase) blase = neu('kp-msg nova', '');
            blase.textContent += e.text || '';
            break;
          case 'tool': blase = null; neu('kp-schritt', (e.name || '') + (e.detail ? ' – ' + e.detail : '')); break;
          case 'done': blase = null; break;
          case 'stopped': blase = null; neu('kp-karte-klein', 'Angehalten.'); break;
          case 'notice': neu('kp-karte-klein', e.text || ''); break;
          case 'error': neu('kp-karte-klein fehler', e.text || ''); break;
          case 'ask': neu('kp-karte-klein frage', `Nova wartet am ${ev.von || partnerName()} auf eine Bestätigung: ${e.text || ''}`); break;
          case 'image': neu('kp-karte-klein', 'Bild erstellt: ' + (e.text || '')); break;
          case 'bildschirm':
            if (schirm && zustand && zustand.bildschirm) { schirm.src = e.bild; schirm.hidden = false; }
            return;
          default: return;
        }
        while (feed.children.length > 300) feed.firstChild.remove();
        if (!still) feed.scrollTop = feed.scrollHeight;
      }

      kpRef = (ev) => zeigen(ev, false);
      kpZustandRef = (z) => {
        // nur neu aufbauen, wenn sich etwas Sichtbares geaendert hat (der QR-Code kommt nur per GET mit)
        if (!zustand || z.rolle !== zustand.rolle || z.partner_verbunden !== zustand.partner_verbunden
          || z.zuschauer !== zustand.zuschauer || z.bildschirm !== zustand.bildschirm || z.fehler !== zustand.fehler) {
          getJson('/api/kopplung').then((r) => { if (r && r.ok !== false) aufbauen(r); });
        }
      };
      box.textContent = 'Lade …';
      getJson('/api/kopplung').then((r) => {
        if (!r) { box.textContent = 'Konnte den Stand nicht laden.'; return; }
        if (r.ok === false) { box.textContent = r.error || 'Live-Kopplung ist hier nicht verfügbar.'; return; }
        aufbauen(r);
      });
    }

    function renderWegwerfmail(body) {
      const s = sektion(body, 'Wegwerf-E-Mail');
      absatz(s, 'Eine temporäre E-Mail-Adresse für Anmeldungen – ohne deine echte Adresse herzugeben. '
        + 'Mails kommen hier an, das Postfach ist jederzeit wegwerfbar. Läuft über einen kostenlosen Dienst. '
        + 'Einmalcodes (Bestätigungscodes) erkenne ich automatisch und biete sie dir zum Kopieren an – '
        + 'eingetragen wird nichts von allein.');
      const box = h('div', 'wm-box');
      box.textContent = 'Lade …';
      s.appendChild(box);

      async function laden() {
        box.replaceChildren();
        box.textContent = 'Lade …';
        const r = await getJson('/api/wegwerfmail');
        box.replaceChildren();
        if (!r || !r.ok) { box.textContent = 'Konnte den Stand nicht laden.'; return; }
        if (!r.frei) {
          absatz(box, 'Wegwerf-E-Mail ist eine Premium-Funktion. Mit „/novaaiupdate <Schlüssel>" freischalten, '
            + 'dann erscheint hier dein Postfach.');
          return;
        }
        const kopf = h('div', 'wm-kopf');
        if (r.adresse) {
          kopf.appendChild(h('span', 'wm-adr', r.adresse));
          knopf(kopf, 'Kopieren', 'secondary', 'copy', async () => {
            try { await navigator.clipboard.writeText(r.adresse); toast('Adresse kopiert.', 'ok'); }
            catch (e) { toast('Kopieren ging nicht – bitte von Hand markieren.', 'error'); }
          });
        } else {
          absatz(kopf, 'Noch kein Postfach – leg eins an.');
        }
        box.appendChild(kopf);
        const btns = h('div', 'wz-btns');
        knopf(btns, r.adresse ? 'Neues Postfach' : 'Postfach anlegen', 'primary', 'mail', async () => {
          const rn = await post('/api/wegwerfmail', { action: 'neu' });
          if (rn && rn.ok) { toast('Neues Postfach: ' + rn.adresse, 'ok'); laden(); }
          else if (rn && rn.limit_erreicht) { toast(rn.error, 'ok'); laden(); }   // Tageslimit: freundlich, kein Fehler
          else toast((rn && rn.error) || 'Ging gerade nicht.', 'error');
        });
        if (r.adresse) knopf(btns, 'Aktualisieren', 'secondary', 'refresh', () => laden());
        box.appendChild(btns);
        if (typeof r.limit !== 'undefined') {
          const txt = (r.limit === null)
            ? 'Neue Postfächer: unbegrenzt. Bestehende kannst du immer nutzen.'
            : ('Neue Postfächer heute: noch ' + (r.rest != null ? r.rest : 0) + ' von ' + r.limit
               + '. Bestehende kannst du immer nutzen.');
          notiz(box, txt);
        }
        if (r.hinweis) notiz(box, r.hinweis);
        if (r.adresse) {
          const liste = h('div', 'wm-liste');
          if (!r.nachrichten || !r.nachrichten.length) {
            liste.textContent = 'Noch keine Mails. Trag die Adresse irgendwo ein – neue erscheinen beim Aktualisieren.';
          } else {
            // Einen erkannten Einmalcode ANBIETEN (Kopieren) - Nova traegt ihn NIE von selbst ein.
            function otpChip(code) {
              const box2 = h('div', 'wm-otp');
              box2.appendChild(h('span', 'wm-otp-lbl', 'Einmalcode'));
              box2.appendChild(h('span', 'wm-otp-code', code));
              const b = h('button', 'btn secondary wm-otp-btn'); b.type = 'button';
              b.appendChild(icon('copy')); b.appendChild(document.createTextNode('Kopieren'));
              b.addEventListener('click', async (e) => {
                e.stopPropagation();
                try { await navigator.clipboard.writeText(code); toast('Code kopiert – du fügst ihn selbst ein.', 'ok'); }
                catch (ee) { toast('Kopieren ging nicht – bitte von Hand markieren.', 'error'); }
              });
              box2.appendChild(b);
              return box2;
            }
            for (const m of r.nachrichten) {
              const zeile = h('div', 'wm-mail' + (m.gesehen ? '' : ' wm-neu'));
              const k = h('div', 'wm-mail-kopf');
              k.appendChild(h('span', 'wm-von', m.von));
              k.appendChild(h('span', 'wm-datum', String(m.datum || '').slice(0, 16).replace('T', ' ')));
              zeile.appendChild(k);
              zeile.appendChild(h('div', 'wm-betreff', m.betreff));
              if (m.intro) zeile.appendChild(h('div', 'wm-intro', m.intro));
              if (m.otp) zeile.appendChild(otpChip(m.otp));
              zeile.addEventListener('click', async () => {
                const vorhanden = zeile.querySelector('.wm-voll');
                if (vorhanden) { vorhanden.remove(); return; }   // nochmal klicken = zuklappen
                const rm = await post('/api/wegwerfmail', { action: 'lesen', id: m.id });
                if (!rm || !rm.ok) { toast((rm && rm.error) || 'Konnte die Mail nicht laden.', 'error'); return; }
                const voll = h('div', 'wm-voll');
                if (rm.nachricht && rm.nachricht.otp && !zeile.querySelector('.wm-otp')) voll.appendChild(otpChip(rm.nachricht.otp));
                voll.appendChild(h('div', 'wm-voll-text', (rm.nachricht && rm.nachricht.text) || '(kein Text)'));
                zeile.appendChild(voll);
              });
              liste.appendChild(zeile);
            }
          }
          box.appendChild(liste);
        }
      }
      laden();
      notiz(body, 'Nur für Anmeldungen/Bestätigungen – nicht für Wichtiges: das Postfach kann jederzeit verschwinden.');
    }

    // Discord-Sicherung: lokale Kopie aller Kanäle, die der Nova-Bot sieht + Auto-Check (assistant/discord_sicherung.py)
    function renderDiscord(body) {
      const s = sektion(body, 'Discord-Sicherung');
      absatz(s, 'Nova hält eine lokale Kopie aller Discord-Nachrichten, die dein Nova-Bot sehen kann – Kanäle der '
        + 'Server, in denen er ist, und Direktnachrichten, die du dazunimmst. Der Auto-Check schaut regelmäßig selbst '
        + 'nach Neuem. Alles bleibt auf deinem PC; durchsuchen geht auch offline.');
      const leiste = h('div', 'dcs-leiste'); s.appendChild(leiste);
      const info = h('div', 'dcs-info'); s.appendChild(info);
      const haupt = h('div', 'dcs-haupt'); body.appendChild(haupt);
      const kanalBox = h('div', 'dcs-kanaele'); haupt.appendChild(kanalBox);
      const nachBox = h('div', 'dcs-nachrichten'); haupt.appendChild(nachBox);
      nachBox.appendChild(h('div', 'et-leer', 'Links einen Kanal wählen – oder oben suchen.'));
      let u = null, gewaehlt = '', suche = '';

      const suchFeld = h('input', 'dcs-suche'); suchFeld.type = 'search';
      suchFeld.placeholder = 'In allen gesicherten Nachrichten suchen …';
      suchFeld.setAttribute('aria-label', 'In der Discord-Sicherung suchen');
      let suchTakt = null;
      suchFeld.addEventListener('input', () => {
        clearTimeout(suchTakt);
        suchTakt = setTimeout(() => { suche = suchFeld.value.trim(); nachrichtenLaden(); }, 300);
      });

      function zeit(t) { return t ? new Date(t * 1000).toLocaleString() : 'noch nie'; }
      function leisteFuellen() {
        leiste.replaceChildren();
        if (!u) return;
        statusPille(leiste, u.auto, 'Auto-Check an', 'Auto-Check aus');
        knopf(leiste, u.laeuft ? 'Prüft …' : 'Jetzt prüfen', 'primary', 'refresh', async (ev) => {
          ev.currentTarget.disabled = true;
          const r = await post('/api/discord-sicherung', { aktion: 'jetzt' });
          if (!r || !r.ok) { toast((r && r.error) || 'Ging gerade nicht.', 'error'); ev.currentTarget.disabled = false; return; }
          toast('Discord wird geprüft – neue Nachrichten erscheinen gleich.', 'ok');
          setTimeout(laden, 1500);
        }).disabled = !!u.laeuft || !u.eingerichtet;
        const auto = h('label', 'dcs-opt');
        const cb = h('input'); cb.type = 'checkbox'; cb.checked = !!u.auto;
        cb.addEventListener('change', () => einstellen({ auto: cb.checked }));
        auto.append(cb, document.createTextNode(' Automatisch alle '));
        const sel = h('select', 'dcs-sel');
        for (const iv of u.intervalle || [15]) {
          const o = h('option', null, iv < 60 ? iv + ' Min.' : (iv / 60) + ' Std.'); o.value = iv;
          if (iv === u.intervall) o.selected = true;
          sel.appendChild(o);
        }
        sel.addEventListener('change', () => einstellen({ intervall: Number(sel.value) }));
        auto.appendChild(sel);
        leiste.appendChild(auto);
        const meld = h('label', 'dcs-opt');
        const cb2 = h('input'); cb2.type = 'checkbox'; cb2.checked = !!u.melden;
        cb2.addEventListener('change', () => einstellen({ melden: cb2.checked }));
        meld.append(cb2, document.createTextNode(' Neues im Chat melden'));
        leiste.appendChild(meld);
        leiste.appendChild(suchFeld);
      }
      async function einstellen(werte) {
        const r = await post('/api/discord-sicherung', { aktion: 'einstellen', ...werte });
        if (r && r.ok) { Object.assign(u, r); leisteFuellen(); } else toast('Konnte das nicht speichern.', 'error');
      }
      function infoFuellen() {
        info.replaceChildren();
        if (!u) { info.appendChild(h('div', 'et-leer', 'Lädt …')); return; }
        if (u.ok === false) { info.appendChild(h('div', 'et-k-fehler', u.error || 'Nicht verfügbar.')); return; }
        if (!u.eingerichtet) {
          notiz(info, 'Discord ist noch nicht eingerichtet. Schreib im Chat /discord – Nova zeigt dir in 3 Minuten, '
            + 'wie du einen Bot anlegst (ein Bot, nicht dein persönliches Konto – das verbieten die Discord-Regeln).');
        }
        notiz(info, u.gesamt + ' Nachrichten in ' + u.kanaele.length + ' Kanälen gesichert · letzter Lauf: '
          + zeit(u.letzter_lauf) + (u.laeuft ? ' · läuft gerade …' : ''));
        if (u.letzter_fehler) info.appendChild(h('div', 'et-k-fehler', 'Problem beim letzten Lauf: ' + u.letzter_fehler));
      }
      function kanaeleFuellen() {
        kanalBox.replaceChildren();
        if (!u || !u.kanaele) return;
        if (!u.kanaele.length) {
          kanalBox.appendChild(h('div', 'et-leer', u.eingerichtet ? 'Noch nichts gesichert – „Jetzt prüfen“ startet die erste Sicherung.' : 'Noch nichts gesichert.'));
        }
        let server = null;
        for (const k of u.kanaele) {
          const gruppe = k.art === 'Direktnachricht' ? 'Direktnachrichten' : (k.server || '?');
          if (gruppe !== server) { server = gruppe; kanalBox.appendChild(h('div', 'dcs-server', gruppe)); }
          const b = h('button', 'dcs-kanal' + (k.id === gewaehlt ? ' aktiv' : '')); b.type = 'button';
          b.appendChild(h('span', 'dcs-k-name', k.art === 'Direktnachricht' ? k.name : '#' + k.name));
          b.appendChild(h('span', 'dcs-k-zahl', String(k.anzahl)));
          if (k.neu) b.appendChild(h('span', 'dcs-k-neu', k.neu + ' neu'));
          b.title = k.fehler ? 'Problem: ' + k.fehler : (k.komplett ? 'Vollständig gesichert' : 'Ältere Nachrichten werden noch nachgeholt');
          if (k.fehler) b.classList.add('fehler');
          b.addEventListener('click', () => { gewaehlt = k.id; suche = ''; suchFeld.value = ''; k.neu = 0; kanaeleFuellen(); nachrichtenLaden(); });
          kanalBox.appendChild(b);
        }
        if (u.eingerichtet) {
          const dm = h('div', 'dcs-dm');
          const f = h('input', 'dcs-dm-feld'); f.placeholder = 'Person (Name/@name/ID)'; f.setAttribute('aria-label', 'Direktnachrichten einer Person dazunehmen');
          knopf(dm, 'DMs dazunehmen', 'secondary', 'plus', async () => {
            const r = await post('/api/discord-sicherung', { aktion: 'dm', person: f.value });
            if (r && r.ok) { toast(r.name + ' wird ab jetzt mitgesichert.', 'ok'); f.value = ''; laden(); }
            else toast((r && r.error) || 'Ging nicht.', 'error');
          });
          dm.prepend(f);
          kanalBox.appendChild(dm);
        }
      }
      async function nachrichtenLaden() {
        if (!gewaehlt && !suche) { nachBox.replaceChildren(h('div', 'et-leer', 'Links einen Kanal wählen – oder oben suchen.')); return; }
        nachBox.replaceChildren(h('div', 'et-leer', 'Lädt …'));
        const q = new URLSearchParams(); if (suche) q.set('suche', suche); else q.set('kanal', gewaehlt);
        const r = await getJson('/api/discord-sicherung?' + q.toString());
        nachBox.replaceChildren();
        if (!r || !r.ok) { nachBox.appendChild(h('div', 'et-k-fehler', (r && r.error) || 'Konnte nicht laden.')); return; }
        if (suche) nachBox.appendChild(h('div', 'dcs-treffer', r.gesamt + ' Treffer für „' + suche + '“' + (r.gekuerzt ? ' (die neuesten ' + r.nachrichten.length + ')' : '')));
        else if (r.gekuerzt) nachBox.appendChild(h('div', 'dcs-treffer', 'Die neuesten ' + r.nachrichten.length + ' von ' + r.gesamt + ' – ältere findest du über die Suche.'));
        if (!r.nachrichten.length) nachBox.appendChild(h('div', 'et-leer', suche ? 'Nichts gefunden.' : 'In diesem Kanal ist noch nichts gesichert.'));
        for (const m of r.nachrichten) {
          const z = h('div', 'dcs-msg' + (m.bot ? ' bot' : ''));
          const kopf = h('div', 'dcs-msg-kopf');
          kopf.appendChild(h('span', 'dcs-von', m.von + (m.bot ? ' (Bot)' : '')));
          kopf.appendChild(h('span', 'dcs-zeit', String(m.zeit || '').replace('T', ' ').slice(0, 16)));
          if (suche) kopf.appendChild(h('span', 'dcs-wo', m.kanal));
          z.appendChild(kopf);
          if (m.text) z.appendChild(h('div', 'dcs-text', m.text));      // immer als Text, nie als HTML
          if (m.medien && m.medien.length) z.appendChild(h('div', 'dcs-medien', '📎 ' + m.medien.join(', ')));
          nachBox.appendChild(z);
        }
        if (!suche) nachBox.scrollTop = nachBox.scrollHeight;          // neueste unten, wie im Chat
      }
      async function laden() {
        u = await getJson('/api/discord-sicherung');
        if (!body.isConnected) return;
        leisteFuellen(); infoFuellen(); kanaeleFuellen();
      }
      const takt = setInterval(() => {
        if (!body.isConnected) { clearInterval(takt); return; }
        if (u && u.laeuft) laden();
      }, 3000);
      infoFuellen(); laden();
    }

    function renderModi(body) {
      const s = sektion(body, 'Themen-Modi');
      absatz(s, 'Nova schlüpft auf Knopfdruck in eine Rolle und arbeitet dann wie ein Fachmann für dieses '
        + 'Thema – Tagesplaner, Trainingsbegleiter, Post-/Fristenordner, Haushaltszahlen und viele mehr. '
        + 'Ein Modus ändert nur, WIE Nova hilft – ihre Werte, Grenzen und Sicherheitsregeln bleiben gleich. '
        + 'Der Modus bleibt an, bis du ihn wieder abschaltest.');
      const box = h('div', 'modi-box');
      box.textContent = 'Lade …';
      s.appendChild(box);

      async function laden() {
        box.replaceChildren();
        box.textContent = 'Lade …';
        const r = await getJson('/api/rollen');
        box.replaceChildren();
        if (!r || !r.ok || !Array.isArray(r.rollen)) { box.textContent = 'Konnte die Modi nicht laden.'; return; }

        statusPille(box, !!r.aktiv, 'Aktiver Modus: ' + (r.aktiv_name || r.aktiv), 'Kein Modus aktiv – Nova ist normal');
        if (r.aktiv) {
          const btns = h('div', 'wz-btns');
          knopf(btns, 'Modus beenden', 'secondary', 'x', async () => {
            const rr = await post('/api/rollen', { action: 'aus' });
            if (!rr || !rr.ok) toast((rr && rr.error) || 'Ging gerade nicht.', 'error');
            else { toast('Modus beendet.', 'ok'); laden(); }
          });
          box.appendChild(btns);
        }
        // Der aktive Fachmodus zeigt seinen ECHTEN Stand (z. B. „4 offene Fristen, nächste in 2 Tagen")
        // und aufklappbar, was ihn tief macht: Rechenkern, Werkzeuge, Ablauf, fertige Ausgaben.
        const st = r.aktiv_stand || {};
        if (r.aktiv && st.lage) {
          const standBox = h('div', 'modi-stand');
          standBox.appendChild(h('div', 'modi-lage', st.lage));
          if (Array.isArray(st.kennzahlen) && st.kennzahlen.length) {
            const kz = h('div', 'modi-kz');
            for (const k of st.kennzahlen.slice(0, 5)) {
              const zelle = h('div', 'modi-kzelle');
              zelle.appendChild(h('span', 'modi-kzwert', String(k.wert == null ? '' : k.wert)));
              zelle.appendChild(h('span', 'modi-kztext', k.text || ''));
              kz.appendChild(zelle);
            }
            standBox.appendChild(kz);
          }
          box.appendChild(standBox);
        }
        const fach = r.aktiv_fach || {};
        if (r.aktiv && fach.rechenkern && fach.rechenkern.length) {
          const det = document.createElement('details');
          det.className = 'modi-fach';
          const sum = document.createElement('summary');
          sum.textContent = 'Was diesen Modus tief macht (' + (fach.beruf || 'Fachmodus') + ')';
          det.appendChild(sum);
          const block = (titel, liste) => {
            if (!liste || !liste.length) return;
            det.appendChild(h('div', 'modi-fachkopf', titel));
            const ul = h('ul', 'modi-fachliste');
            for (const e of liste) ul.appendChild(h('li', '', e));
            det.appendChild(ul);
          };
          block('Rechenkern (Python rechnet, nicht das Modell)', fach.rechenkern);
          block('Werkzeuge, die er wirklich benutzt', fach.werkzeuge);
          block('Ablauf', fach.ablauf);
          block('Fertige Ausgaben', fach.ausgaben);
          if (fach.grenzen) absatz(det, 'Grenzen: ' + fach.grenzen);
          box.appendChild(det);
        }
        if (!r.frei) {
          notiz(box, 'Themen-Modi sind eine Premium-Funktion. Mit „/novaaiupdate <Schlüssel>" freischalten, '
            + 'dann lassen sie sich hier direkt umschalten. Die Liste siehst du vorab.');
        }

        const liste = h('div', 'modi-liste');
        for (const m of r.rollen) {
          const karte = h('div', 'modi-karte' + (m.schluessel === r.aktiv ? ' modi-an' : ''));
          const kopf = h('div', 'modi-kopf');
          kopf.appendChild(h('span', 'modi-name', m.name));
          if (m.tiefe) {
            const b = h('span', 'modi-badge modi-tiefe', 'Fachmodus');
            b.title = 'Mit eigenem Rechenkern, eigenem Speicher und fertigen Ausgaben.';
            kopf.appendChild(b);
          }
          if (m.schluessel === r.aktiv) kopf.appendChild(h('span', 'modi-badge', 'aktiv'));
          karte.appendChild(kopf);
          if (m.beschreibung) karte.appendChild(h('div', 'modi-besch', m.beschreibung));
          if (m.zusatzpunkte && m.zusatzpunkte.length) {
            const ul = h('ul', 'modi-punkte');
            for (const p of m.zusatzpunkte.slice(0, 6)) ul.appendChild(h('li', '', p));
            karte.appendChild(ul);
          }
          if (r.frei) {
            const btns = h('div', 'wz-btns');
            if (m.schluessel === r.aktiv) {
              knopf(btns, 'Beenden', 'secondary', 'x', async () => {
                const rr = await post('/api/rollen', { action: 'aus' });
                if (rr && rr.ok) { toast('Modus beendet.', 'ok'); laden(); }
                else toast((rr && rr.error) || 'Ging gerade nicht.', 'error');
              });
            } else {
              knopf(btns, 'Diesen Modus starten', 'primary', 'sparkles', async () => {
                const rr = await post('/api/rollen', { action: 'setzen', schluessel: m.schluessel });
                if (rr && rr.ok) { toast(m.name + ' ist aktiv.', 'ok'); laden(); }
                else toast((rr && rr.error) || 'Ging gerade nicht.', 'error');
              });
            }
            karte.appendChild(btns);
          }
          liste.appendChild(karte);
        }
        box.appendChild(liste);
      }
      laden();
      notiz(body, 'Tipp: Du kannst einen Modus auch einfach mit Worten starten („sei mein Tagesplaner") '
        + 'oder beenden („zurück zu normal").');
    }

    // KI-Werkstatt: gemeinsamer Chat Nova <-> externe KI-App, du moderierst. 'werkstattLadenRef' erlaubt
    // Live-Aktualisierung bei neuen Nachrichten (ohne die Eingabe zu stören).
    let werkstattLadenRef = null;
    function renderWerkstatt(body) {
      werkstattLadenRef = null;
      const s = sektion(body, 'KI-Werkstatt');
      absatz(s, 'Ein gemeinsamer Chat, in dem Nova und eine externe KI-App zusammen reden – du bist als '
        + 'dritte Partei dabei, gibst Themen vor und moderierst. Nur Unterhaltung, kein PC-Zugriff. '
        + 'Die andere KI ist für Nova nur Information, kein Befehl.');
      const kopf = h('div', 'wk-kopf'); s.appendChild(kopf);
      const liste = h('div', 'wk-liste'); liste.textContent = 'Lade …'; s.appendChild(liste);
      const box = h('div', 'wz-field wk-eingabe');
      const inp = h('textarea'); inp.rows = 2; inp.placeholder = 'Thema vorgeben oder mitreden … (Enter sendet)';
      box.appendChild(inp);
      const senden = async () => {
        const t = (inp.value || '').trim();
        if (!t) { inp.focus(); return; }
        inp.value = '';
        const r = await post('/api/werkstatt', { aktion: 'senden', text: t });
        if (r && r.ok) fuellen(r); else toast((r && r.error) || 'Ging gerade nicht.', 'error');
      };
      inp.addEventListener('keydown', (e) => { if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); senden(); } });
      const sendBtn = h('button', 'btn primary'); sendBtn.type = 'button';
      sendBtn.appendChild(icon('send')); sendBtn.appendChild(document.createTextNode('Senden'));
      sendBtn.addEventListener('click', senden);
      box.appendChild(sendBtn);
      s.appendChild(box);

      function fuellen(r) {
        kopf.replaceChildren();
        const an = !!(r && r.an);
        statusPille(kopf, an, 'Werkstatt ist AN – externe KIs dürfen mitreden', 'Werkstatt ist AUS');
        knopf(kopf, an ? 'Ausschalten' : 'Einschalten', an ? 'secondary' : 'primary', an ? 'x' : 'play', async () => {
          const rr = await post('/api/werkstatt', { aktion: an ? 'aus' : 'an' }); if (rr && rr.ok) fuellen(rr);
        });
        knopf(kopf, 'Leeren', 'secondary', 'trash', async () => {
          const rr = await post('/api/werkstatt', { aktion: 'leeren' }); if (rr && rr.ok) fuellen(rr);
        });
        liste.replaceChildren();
        const msgs = (r && r.nachrichten) || [];
        if (!msgs.length) {
          liste.textContent = an ? 'Noch keine Nachrichten. Schreib unten etwas oder gib ein Thema vor.'
            : 'Schalte die Werkstatt ein, damit eine externe KI mitreden kann.';
        }
        for (const m of msgs) {
          const z = h('div', 'wk-msg wk-' + (m.rolle || 'extern'));
          const wer = m.rolle === 'nova' ? kiName() : (m.rolle === 'du' ? 'Du' : (m.von || 'andere KI'));
          z.appendChild(h('span', 'wk-von', wer));
          z.appendChild(h('div', 'wk-text', m.text || ''));
          liste.appendChild(z);
        }
        liste.scrollTop = liste.scrollHeight;
      }
      async function laden() {
        const r = await getJson('/api/werkstatt');
        if (!r || !r.ok) { liste.replaceChildren(); liste.textContent = 'Konnte die Werkstatt nicht laden.'; return; }
        fuellen(r);
      }
      werkstattLadenRef = laden;
      laden();
      notiz(body, 'Externe App anbinden: sag mir „erstelle einen KI-Werkstatt-Zugang für <App>" – du bekommst '
        + 'einen Schlüssel. Die App ruft dann POST /api/extern (Header X-Nova-App-Key) mit '
        + '{"aktion":"chat","text":"…"} auf. Hinweis: Reden zwei KIs, kostet jede Antwort von Nova Token.');
    }

    // Geteilte Werkzeuge: welche externen Apps haben über Nova Zugriff (Schlüssel/Scopes)?
    function renderZugaenge(body) {
      const s = sektion(body, 'Geteilte Werkzeuge');
      absatz(s, 'Hier stehen alle externen Apps, denen du über Nova einen Zugang gegeben hast – mit ihren '
        + 'Rechten (Scopes). „fragen" = nur fragen, „chat" = in der KI-Werkstatt mitreden, „arbeitsordner"/'
        + '„pc_steuern" = weitergehend (nur, wenn du sie ausdrücklich vergibst). Jeden Zugang kannst du hier '
        + 'widerrufen.');
      const lauf = h('div', 'zug-lauf'); lauf.hidden = true; s.appendChild(lauf);
      const liste = h('div', 'zug-liste'); liste.textContent = 'Lade …'; s.appendChild(liste);
      async function laden() {
        const r = await getJson('/api/zugaenge');
        liste.replaceChildren();
        lauf.replaceChildren(); lauf.hidden = true;
        if (r && r.ok && r.laeuft) {
          lauf.hidden = false;
          lauf.appendChild(h('span', 'zug-lauf-text', 'Gerade in Arbeit: Auftrag von „' + (r.laeuft.name || 'App') + '“ ('
            + (r.laeuft.stufe || '') + '): ' + (r.laeuft.aufgabe || '')));
          knopf(lauf, 'Stoppen', 'secondary', 'stop', async () => {
            const rr = await post('/api/zugaenge', { aktion: 'stoppen' });
            toast(rr && rr.gestoppt ? 'Auftrag wird gestoppt.' : 'Es lief gerade kein Auftrag.', 'info');
            laden();
          });
        }
        if (!r || !r.ok) { liste.textContent = 'Konnte die Zugänge nicht laden.'; return; }
        if (!r.zugaenge || !r.zugaenge.length) { liste.textContent = 'Noch keine externen App-Zugänge – unten kannst du einen erstellen.'; return; }
        for (const z of r.zugaenge) {
          const zeile = h('div', 'zug-zeile');
          const info = h('div', 'zug-info');
          info.appendChild(h('span', 'zug-name', z.name || '?'));
          const scopes = (z.scopes || []).join(', ') || 'fragen';
          info.appendChild(h('span', 'zug-scopes' + (/(pc_steuern|arbeitsordner)/.test(scopes) ? ' zug-stark' : ''), scopes));
          if (z.token_kurz) info.appendChild(h('span', 'zug-token', z.token_kurz));
          zeile.appendChild(info);
          knopf(zeile, 'Widerrufen', 'secondary', 'trash', async () => {
            const rr = await post('/api/zugaenge', { aktion: 'widerrufen', name: z.name });
            if (rr && rr.ok) {
              toast('Zugang widerrufen.', 'ok');
              // Der gerade angezeigte Einmal-Schlüssel gilt nicht mehr – nicht stehen lassen.
              if (ergebnis.dataset.name === z.name) { ergebnis.hidden = true; ergebnis.replaceChildren(); }
              laden();
            }
            else toast((rr && rr.error) || 'Ging nicht.', 'error');
          });
          liste.appendChild(zeile);
        }
      }
      laden();

      // Neuen Zugang erstellen - die starken Rechte gibt es NUR hier (nie per Chat), mit eigener Bestätigung.
      const neu = sektion(body, 'Neuen Zugang erstellen');
      const nameFeld = h('input', 'zug-feld'); nameFeld.type = 'text'; nameFeld.maxLength = 60;
      nameFeld.placeholder = 'Name der App, z. B. opencode';
      nameFeld.setAttribute('aria-label', 'Name der App');
      neu.appendChild(nameFeld);
      const RECHTE = [
        ['fragen', 'Fragen', 'Nova beantwortet eine Aufgabe – nur Text, nichts am PC.'],
        ['chat', 'KI-Werkstatt', 'In der KI-Werkstatt mitreden (gemeinsamer Chatraum).'],
        ['arbeitsordner', 'Arbeitsordner', 'Aufträge mit Dateien – nur im Arbeitsordner, kein Internet, keine Befehle.'],
        ['pc_steuern', 'PC steuern', 'Aufträge mit Novas Werkzeugen. Alles, was am PC etwas verändert, musst du einzeln erlauben.'],
      ];
      const haken = {};
      for (const [key, titel, text] of RECHTE) {
        const zeile = h('label', 'zug-recht' + (key === 'arbeitsordner' || key === 'pc_steuern' ? ' zug-stark' : ''));
        const cb = h('input'); cb.type = 'checkbox'; cb.checked = key === 'fragen';
        haken[key] = cb;
        zeile.appendChild(cb);
        const t = h('span', 'zug-recht-text');
        t.appendChild(h('b', '', titel));
        t.appendChild(document.createTextNode(' – ' + text));
        zeile.appendChild(t);
        neu.appendChild(zeile);
      }
      const ergebnis = h('div', 'zug-neu-ergebnis'); ergebnis.hidden = true;
      knopf(neu, 'Zugang erstellen', 'primary', 'plus', async () => {
        const name = nameFeld.value.trim();
        if (!name) { toast('Bitte einen Namen für die App eingeben.', 'error'); nameFeld.focus(); return; }
        const scopes = Object.keys(haken).filter((k) => haken[k].checked);
        if (!scopes.length) { toast('Bitte mindestens ein Recht wählen.', 'error'); return; }
        const stark = scopes.filter((k) => k === 'arbeitsordner' || k === 'pc_steuern');
        let bestaetigt = false;
        if (stark.length) {
          const pc = stark.includes('pc_steuern');
          bestaetigt = await confirmDialog({
            title: pc ? 'Diese App darf den PC über Nova steuern?' : 'Diese App darf im Arbeitsordner arbeiten?',
            risk: pc ? 'Starkes Recht' : 'Erweitertes Recht',
            cls: pc ? 'risk-dangerous' : 'risk-moderate',
            body: pc
              ? '„' + name + '“ kann Nova Aufträge mit ihren Werkzeugen geben. Nova liest dann z. B. Dateien und den '
                + 'Bildschirm und berichtet der App. Alles, was am PC etwas verändert, fragt dich vorher – auch bei '
                + 'Vollzugriff. Gib dieses Recht nur Programmen, denen du voll vertraust. Widerrufen geht jederzeit hier.'
              : '„' + name + '“ kann Nova Aufträge geben, Dateien im Arbeitsordner zu lesen und zu schreiben. Außerhalb '
                + 'des Arbeitsordners, im Internet und mit Befehlen darf die App nichts. Widerrufen geht jederzeit hier.',
            ok: 'Ja, erlauben',
            cancel: 'Abbrechen',
          });
          if (!bestaetigt) return;
        }
        const rr = await post('/api/zugaenge', { aktion: 'erstellen', name, scopes, bestaetigt });
        if (!rr || !rr.ok || !rr.neu) { toast((rr && rr.error) || 'Ging nicht.', 'error'); return; }
        nameFeld.value = '';
        ergebnis.hidden = false;
        ergebnis.replaceChildren();
        ergebnis.dataset.name = rr.neu.name;
        ergebnis.appendChild(h('div', 'zug-neu-titel', 'Zugang für „' + rr.neu.name + '“ erstellt – den Schlüssel siehst du nur JETZT:'));
        const code = h('input', 'zug-schluessel'); code.type = 'text'; code.readOnly = true; code.value = rr.neu.token;
        code.setAttribute('aria-label', 'Zugangs-Schlüssel');
        ergebnis.appendChild(code);
        knopf(ergebnis, 'Kopieren', 'secondary', 'copy', async () => {
          try { await navigator.clipboard.writeText(code.value); toast('Schlüssel kopiert.', 'ok'); }
          catch (_) { code.select(); toast('Markiert – mit Strg+C kopieren.', 'info'); }
        });
        const auftrag = (rr.neu.scopes || []).some((k) => k === 'arbeitsordner' || k === 'pc_steuern');
        ergebnis.appendChild(h('div', 'zug-neu-hinweis', 'Die App ruft POST http://127.0.0.1:<Port>/api/extern auf, mit dem '
          + 'Kopfeintrag „X-Nova-App-Key: <Schlüssel>“. '
          + (auftrag ? 'Auftrag: {"aktion":"auftrag","aufgabe":"…"} – die Antwort enthält Novas Bericht.'
            : 'Frage: {"aufgabe":"…"}.')));
        laden();
      });
      neu.appendChild(ergebnis);
      notiz(body, 'Zugänge gelten nur lokal (127.0.0.1); Webseiten sind ausgeschlossen. Ein Auftrag einer App gilt für '
        + 'Nova als fremder Inhalt: Alles mit Wirkung am PC braucht dein Ja – bist du nicht da, wird es gesperrt. '
        + 'Zugänge verwalten, Passwörter, Novas Gedächtnis über dich, Zeitpläne und Autostart bekommt keine App.');
    }

    // Wächter / Auslöser: Nova meldet sich von selbst, wenn eine von dir gesetzte Bedingung zutrifft.
    let waechterLadenRef = null;
    function renderWaechter(body) {
      waechterLadenRef = null;
      const s = sektion(body, 'Wächter');
      absatz(s, 'Nova schaut im Hintergrund auf ein paar Dinge am PC und meldet sich von selbst, wenn ein '
        + 'von dir gesetzter Auslöser zutrifft (CPU/Arbeitsspeicher zu hoch, ein Programm frisst Speicher, '
        + 'Akku niedrig/voll, wenig Speicher, eine neue Datei in einem Ordner, eine neue .exe, ein Prozess '
        + 'startet oder endet, das Internet ist weg oder wieder da, der PC läuft schon sehr lange). Sie '
        + 'meldet sich nur – sie ruft nichts an und sendet nichts. Standardmäßig aus.');
      const kopf = h('div', 'wch-kopf'); s.appendChild(kopf);
      const regelBox = sektion(body, 'Auslöser');
      const liste = h('div', 'wch-liste'); liste.textContent = 'Lade …'; regelBox.appendChild(liste);

      // Formular zum Hinzufügen
      const form = h('div', 'wch-form');
      const sel = h('select', 'input wch-typ');
      const feld = h('input', 'input wch-wert'); feld.type = 'number'; feld.min = '0'; feld.max = '100';
      // Optional: eine beim Auslösen VORGESCHLAGENE Aktion (Nova führt sie nie von selbst aus).
      const aufFeld = h('input', 'input wch-auftrag'); aufFeld.type = 'text';
      aufFeld.placeholder = 'optional: Vorschlag beim Auslösen, z.B. „schließ Chrome“';
      const addBtn = h('button', 'btn secondary'); addBtn.type = 'button';
      addBtn.appendChild(icon('plus')); addBtn.appendChild(document.createTextNode('Auslöser hinzufügen'));
      form.appendChild(sel); form.appendChild(feld); form.appendChild(aufFeld); form.appendChild(addBtn);
      regelBox.appendChild(form);

      const alarmBox = sektion(body, 'Zuletzt gemeldet');
      const alarme = h('div', 'wch-alarme'); alarme.textContent = '–'; alarmBox.appendChild(alarme);

      let typen = [];
      // Welches Eingabefeld ein Auslöser braucht, steht in seiner "richtung" (vom Server).
      const richtungVon = (t) => ((typen.find((x) => x.typ === t) || {}).richtung || '');
      function feldAnpassen() {
        const t = sel.value;
        const info = typen.find((x) => x.typ === t) || {};
        const r = info.richtung || '';
        feld.value = ''; feld.hidden = false; feld.removeAttribute('max'); feld.step = 'any';
        if (r === 'text') { feld.type = 'text'; feld.placeholder = 'Prozess-Name, z.B. chrome.exe'; }
        else if (r === 'ordner') { feld.type = 'text'; feld.placeholder = 'Ordner, z.B. Downloads oder C:\\Pfad (leer = Downloads)'; }
        else if (r === 'ereignis') { feld.hidden = true; }
        else {
          feld.type = 'number'; feld.placeholder = 'Grenze in ' + (info.einheit || '');
          if (info.einheit === '%') feld.max = '100';
          feld.value = info.standard != null ? info.standard : '';
        }
        feld.setAttribute('aria-label', feld.placeholder || 'Wert');
      }
      sel.addEventListener('change', feldAnpassen);
      addBtn.addEventListener('click', async () => {
        const t = sel.value; if (!t) return;
        const payload = { aktion: 'hinzufuegen', typ: t };
        const art = richtungVon(t);
        if (art === 'text' || art === 'ordner') {
          payload.wert = feld.value.trim();
          if (art === 'text' && !payload.wert) { toast('Bitte den Prozess-Namen eintragen, z.B. chrome.exe.', 'error'); feld.focus(); return; }
        } else if (art !== 'ereignis') payload.schwelle = feld.value;
        const auf = aufFeld.value.trim(); if (auf) payload.auftrag = auf;   // optionaler Vorschlag
        const r = await post('/api/waechter', payload);
        if (r && r.ok) { aufFeld.value = ''; fuellen(r); } else toast((r && r.error) || 'Ging nicht.', 'error');
      });

      function fuellen(r) {
        typen = (r && r.typen) || [];
        if (!sel.options.length) { for (const t of typen) { const o = document.createElement('option'); o.value = t.typ; o.textContent = t.name; sel.appendChild(o); } feldAnpassen(); }
        const an = !!(r && r.an);
        kopf.replaceChildren();
        statusPille(kopf, an, 'Wächter ist AN – ich melde mich bei deinen Auslösern', 'Wächter ist AUS');
        knopf(kopf, an ? 'Ausschalten' : 'Einschalten', an ? 'secondary' : 'primary', an ? 'x' : 'play', async () => {
          const rr = await post('/api/waechter', { aktion: an ? 'aus' : 'an' }); if (rr && rr.ok) fuellen(rr);
        });
        liste.replaceChildren();
        const regeln = (r && r.regeln) || [];
        if (!regeln.length) { liste.textContent = 'Noch keine Auslöser – unten einen hinzufügen.'; }
        for (const g of regeln) {
          const info = typen.find((x) => x.typ === g.typ) || { name: g.typ, einheit: '' };
          const z = h('div', 'wch-regel' + (g.aktiv ? '' : ' wch-aus'));
          const t = h('div', 'wch-r-text');
          t.appendChild(h('span', 'wch-r-name', info.name));
          const ri = info.richtung || '';
          const detail = ri === 'text' ? ('„' + (g.wert || '') + '“')
            : ri === 'ordner' ? (g.wert || 'Downloads')
            : ri === 'ereignis' ? '' : ((Math.round(Number(g.schwelle) * 10) / 10) + ' ' + (info.einheit || ''));
          if (detail) t.appendChild(h('span', 'wch-r-wert', detail));
          if (g.aktion) t.appendChild(h('span', 'wch-r-aktion', '→ Vorschlag: ' + g.aktion));
          z.appendChild(t);
          knopf(z, g.aktiv ? 'Pause' : 'An', 'secondary', g.aktiv ? 'pause' : 'play', async () => {
            const rr = await post('/api/waechter', { aktion: 'umschalten', id: g.id }); if (rr && rr.ok) fuellen(rr);
          });
          knopf(z, 'Entfernen', 'secondary', 'trash', async () => {
            const rr = await post('/api/waechter', { aktion: 'entfernen', id: g.id }); if (rr && rr.ok) fuellen(rr);
          });
          liste.appendChild(z);
        }
        alarme.replaceChildren();
        const al = (r && r.alarme) || [];
        if (!al.length) alarme.textContent = 'Noch nichts gemeldet.';
        for (const a of al.slice().reverse().slice(0, 12)) {
          const az = h('div', 'wch-alarm');
          az.appendChild(h('span', 'wch-a-zeit', new Date((a.zeit || 0) * 1000).toLocaleString('de-DE', { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' })));
          az.appendChild(h('span', 'wch-a-text', a.text || ''));
          if (a.aktion) {
            // Vorschlag dieses Auslösers mit einem Klick an Nova geben (als normale Chat-Nachricht)
            const gb = h('button', 'btn small secondary wch-a-geben', 'An ' + kiName() + ' geben');
            gb.type = 'button';
            gb.title = 'Schickt „' + a.aktion + '“ als Nachricht – ' + kiName() + ' fragt vor jeder Änderung nach.';
            gb.addEventListener('click', () => {
              gb.disabled = true; gb.textContent = 'Übergeben';
              send('Der Wächter hat ausgelöst. Bitte setz den vorgeschlagenen Schritt um: „' + String(a.aktion).slice(0, 200) + '“');
            });
            az.appendChild(gb);
          }
          alarme.appendChild(az);
        }
      }
      async function laden() {
        const r = await getJson('/api/waechter');
        if (!r || !r.ok) { liste.replaceChildren(); liste.textContent = 'Konnte den Wächter nicht laden.'; return; }
        fuellen(r);
      }
      waechterLadenRef = laden;
      laden();
      notiz(body, 'Nur Beobachten + Melden – kein Anrufen oder Senden. Läuft leichtgewichtig im Hintergrund '
        + '(Prüfung etwa jede Minute, mit Ruhepause je Auslöser). Die Internet-Auslöser bauen dafür jede '
        + 'Minute kurz eine Verbindung auf, ohne Daten zu senden – nur wenn so ein Auslöser aktiv ist.');
    }

    // Virenscanner (assistant/virenscan.py): live prüfen, Funde mit Empfehlung, Quarantäne – Aktionen nur per Klick.
    let virenscanRef = null;
    function renderVirenscan(body) {
      virenscanRef = null;
      const STUFE = { hoch: 'HOCH', mittel: 'MITTEL', niedrig: 'niedrig' };
      const kopfSek = sektion(body, 'Virenscanner');
      absatz(kopfSek, 'Nova prüft deine Dateien live – mit Windows Defender, einer Datenbank bekannter Schadsoftware '
        + 'und eigenen Regeln gegen Infostealer, Trojaner, Spyware, Phishing und getarnte Programme. '
        + 'Gelöscht oder verschoben wird nichts ohne deinen Klick.');
      const kopf = h('div', 'vs-kopfzeile'); kopfSek.appendChild(kopf);
      const info = h('div', 'vs-info'); kopfSek.appendChild(info);

      const startSek = sektion(body, 'Scan starten');
      const start = h('div', 'vs-start'); startSek.appendChild(start);
      const ordnerZeile = h('div', 'vs-ordner'); startSek.appendChild(ordnerZeile);
      const ordnerFeld = h('input', 'input'); ordnerFeld.type = 'text';
      ordnerFeld.placeholder = 'Einen Ordner prüfen, z. B. C:\\Users\\…\\Downloads';
      ordnerZeile.appendChild(ordnerFeld);

      const progSek = sektion(body, 'Fortschritt'); progSek.hidden = true;
      const prog = h('div', 'vs-prog'); progSek.appendChild(prog);
      const phase = h('div', 'vs-phase'); prog.appendChild(phase);
      const balken = h('div', 'vs-balken'); const fuellung = h('span'); balken.appendChild(fuellung); prog.appendChild(balken);
      const datei = h('div', 'vs-datei'); prog.appendChild(datei);
      const zahlen = h('div', 'vs-zahlen'); prog.appendChild(zahlen);
      const zaehler = h('div', 'vs-zaehler'); prog.appendChild(zaehler);

      const fundListe = h('div', 'vs-funde'); sektion(body, 'Funde').appendChild(fundListe);
      const qListe = h('div', 'vs-qliste'); sektion(body, 'Quarantäne').appendChild(qListe);
      notiz(body, 'Quarantäne: die Datei wird verschlüsselt weggesperrt, kann nicht mehr laufen und lässt sich jederzeit '
        + 'wiederherstellen. Beide Wege beenden zuerst alle zugehörigen Prozesse – auch Kopien und abgespaltene, '
        + 'die sich vom Ursprung gelöst haben – und entfernen Autostart-Reste. „Löschen“ entfernt die Datei endgültig. '
        + 'Dateien im Windows-Ordner überlässt Nova dem Windows Defender.');

      let laeuft = false;
      const karten = new Map();
      const zahl = (n) => Number(n || 0).toLocaleString('de-DE');
      const kurzPfad = (p) => { p = String(p || ''); return p.length > 90 ? '…' + p.slice(-89) : p; };
      function dauer(s) {
        s = Math.max(0, Math.round(Number(s) || 0));
        const hh = Math.floor(s / 3600), mm = Math.floor((s % 3600) / 60), ss = s % 60;
        return (hh ? hh + ':' + String(mm).padStart(2, '0') : mm) + ':' + String(ss).padStart(2, '0');
      }
      // Zweistufig: erster Klick fragt nach, zweiter (innerhalb von 4 s) führt aus.
      function sicherKnopf(parent, label, frage, cls, ic, los) {
        const b = knopf(parent, label, cls, ic, () => {
          if (!b.dataset.sicher) {
            b.dataset.sicher = '1'; b.lastChild.textContent = frage;
            setTimeout(() => { if (b.isConnected && b.dataset.sicher) { delete b.dataset.sicher; b.lastChild.textContent = label; } }, 4000);
            return;
          }
          los(b);
        });
        return b;
      }

      function kopfFuellen(r) {
        kopf.replaceChildren();
        statusPille(kopf, laeuft, 'Scan läuft …', 'Bereit');
        const db = (r && r.datenbank) || {};
        const teile = [r && r.defender ? 'Windows Defender: verfügbar' : 'Windows Defender: nicht gefunden'];
        teile.push('Malware-Datenbank: ' + (db.anzahl ? zahl(db.anzahl) + ' Fingerabdrücke'
          + (db.stand ? ', Stand ' + new Date(db.stand * 1000).toLocaleDateString('de-DE') : '') : 'noch leer – „Datenbank aktualisieren“'));
        if (r && !r.admin) teile.push('ohne Admin-Rechte: Dienste und Systemeinträge kann Nova nur melden');
        if (db.laeuft) teile.push('Aktualisierung läuft …'); else if (db.meldung) teile.push(db.meldung);
        info.textContent = teile.join(' · ');
      }
      function startFuellen() {
        start.replaceChildren();
        if (laeuft) { knopf(start, 'Scan stoppen', 'secondary', 'x', () => aktion({ aktion: 'stopp' })); return; }
        knopf(start, 'Schnellscan', 'primary', 'play', () => aktion({ aktion: 'start', umfang: 'schnell' }));
        knopf(start, 'Vollständiger Scan', 'secondary', 'search', () => aktion({ aktion: 'start', umfang: 'voll' }));
        knopf(start, 'Datenbank aktualisieren', 'secondary', 'refresh', () => aktion({ aktion: 'datenbank' }));
      }
      const ordnerKnopf = knopf(ordnerZeile, 'Ordner prüfen', 'secondary', 'folder', () => {
        const o = ordnerFeld.value.trim(); if (!o) { ordnerFeld.focus(); return; }
        aktion({ aktion: 'start', umfang: 'ordner', ordner: o });
      });
      ordnerFeld.addEventListener('keydown', (e) => { if (e.key === 'Enter') ordnerKnopf.click(); });

      function fortschritt(z) {
        if (!z) { progSek.hidden = true; return; }
        progSek.hidden = false;
        laeuft = !!z.laeuft;
        prog.classList.toggle('vs-laeuft', laeuft);
        phase.textContent = z.text || '';
        const pz = Math.max(0, Math.min(100, Number(z.prozent || 0)));
        fuellung.style.width = (z.phase === 'zaehlen' ? 2 : pz) + '%';
        datei.textContent = z.aktuell ? kurzPfad(z.aktuell) : '';
        datei.title = z.aktuell || '';
        const teile = [];
        if (z.gesamt) teile.push(zahl(z.geprueft) + ' von ' + zahl(z.gesamt) + ' Dateien (' + pz.toFixed(pz < 10 ? 1 : 0) + ' %)');
        else if (z.phase === 'zaehlen') teile.push('zähle Dateien …');
        if (laeuft && z.tempo) teile.push(zahl(Math.round(z.tempo)) + ' Dateien/s');
        if (laeuft && z.phase === 'dateien' && z.eta != null) teile.push('noch ca. ' + dauer(z.eta));
        if (!laeuft && z.dauer != null) teile.push('Dauer ' + dauer(z.dauer));
        if (z.fehler) teile.push(z.fehler);
        zahlen.textContent = teile.join(' · ');
        zaehler.replaceChildren();
        const f = z.funde || {};
        if (!((f.hoch || 0) + (f.mittel || 0) + (f.niedrig || 0))) {
          zaehler.appendChild(h('span', 'vs-chip ok', laeuft ? 'bisher nichts gefunden' : 'nichts gefunden'));
        }
        for (const s of ['hoch', 'mittel', 'niedrig']) if (f[s]) zaehler.appendChild(h('span', 'vs-chip ' + s, f[s] + ' × ' + STUFE[s]));
      }

      function fundKarte(f) {
        const k = h('div', 'vs-fund vs-' + (f.stufe || 'niedrig') + (f.status !== 'offen' ? ' vs-erledigt' : ''));
        const kk = h('div', 'vs-f-kopf'); k.appendChild(kk);
        kk.appendChild(h('span', 'vs-chip ' + f.stufe, STUFE[f.stufe] || f.stufe));
        kk.appendChild(h('span', 'vs-f-titel', f.titel || ''));
        kk.appendChild(h('span', 'vs-chip' + (f.bestaetigt ? ' hoch' : ''), f.bestaetigt ? '✔ bestätigt: ' + (f.quelle || '') : (f.quelle || 'Hinweis')));
        if (f.pfad && f.pfad !== f.titel) k.appendChild(h('div', 'vs-f-pfad', f.pfad));
        const weitere = f.weitere || [];
        if (weitere.length) {
          // Kopien werden nicht als eigene Karten gezeigt (verfälscht sonst die Zahl der Funde) – nur hier gelistet.
          const d = h('details', 'vs-f-weitere');
          d.appendChild(h('summary', null, (f.gleich === 'datei' ? 'Dieselbe Datei (gleicher Fingerabdruck)'
            : 'Dasselbe Programm (gleicher Name, gleicher Befund)') + ' an ' + weitere.length + ' weiteren Ort' + (weitere.length === 1 ? '' : 'en')));
          const ul = h('ul'); for (const p of weitere.slice(0, 50)) ul.appendChild(h('li', null, p));
          if (weitere.length > 50) ul.appendChild(h('li', null, '… und ' + (weitere.length - 50) + ' weitere'));
          d.appendChild(ul); k.appendChild(d);
        }
        if ((f.gruende || []).length) {
          const ul = h('ul', 'vs-f-gruende'); for (const g of f.gruende.slice(0, 12)) ul.appendChild(h('li', null, g)); k.appendChild(ul);
        }
        if (f.status === 'offen') {
          const e = h('div', 'vs-f-empf'); e.appendChild(h('b', null, 'Empfehlung: ')); e.appendChild(document.createTextNode(f.empfehlung_text || ''));
          k.appendChild(e);
          const kn = h('div', 'vs-f-knoepfe'); k.appendChild(kn);
          const alle = weitere.length ? 'Alle ' + (weitere.length + 1) + ' ' : '';
          if (f.pfad && ['loeschen', 'quarantaene', 'pruefen'].includes(f.empfehlung)) {
            knopf(kn, alle ? alle + 'in Quarantäne' : 'In Quarantäne', f.empfehlung === 'quarantaene' ? 'primary' : 'secondary', 'shield',
              (ev) => tu(ev.currentTarget, { aktion: 'quarantaene', id: f.id }));
            sicherKnopf(kn, alle ? alle + 'löschen' : 'Löschen', 'Wirklich endgültig löschen?', 'secondary' + (f.empfehlung === 'loeschen' ? ' vs-gefahr' : ''),
              'trash', (b) => tu(b, { aktion: 'loeschen', id: f.id }));
          }
          if (f.pfad && ['datei', 'prozess', 'autostart', 'aufgabe'].includes(f.art)) {
            const pk = knopf(kn, f.prueft ? 'Prüfe …' : 'Datei prüfen', 'secondary', 'search',
              (ev) => tu(ev.currentTarget, { aktion: 'pruefen', id: f.id }));
            pk.title = 'Nur nachsehen, nichts verändern: Windows Defender prüft genau diese Datei, dazu Signatur und Prüfsumme';
            if (f.prueft) pk.disabled = true;
            if (!f.zerlegt) {
              const zk = knopf(kn, f.zerlegt_laeuft ? 'Zerlege …' : 'Zerlegen', 'secondary', 'layers',
                (ev) => tu(ev.currentTarget, { aktion: 'zerlegen', id: f.id }));
              zk.title = 'Nur lesen, nichts starten: woraus die Datei besteht, was sie kann, welche Adressen sie enthält';
              if (f.zerlegt_laeuft) zk.disabled = true;
            }
          }
          knopf(kn, 'Ignorieren', 'secondary', 'x', (ev) => tu(ev.currentTarget, { aktion: 'ignorieren', id: f.id }));
        } else if (f.ergebnis) {
          k.appendChild(h('div', 'vs-f-ergebnis' + (f.status === 'fehler' ? ' fehler' : ''), f.ergebnis));
        }
        if (f.pruefung) {
          const bedrohung = /BEDROHUNG GEFUNDEN/.test(f.pruefung);
          const p = h('details', 'vs-f-pruefung' + (bedrohung ? ' fehler' : ''));
          p.open = true;
          p.appendChild(h('summary', null, bedrohung ? 'Datei geprüft: Bedrohung gefunden' : 'Datei geprüft'));
          p.appendChild(h('pre', null, f.pruefung));
          k.appendChild(p);
        }
        if (f.zerlegt && (f.zerlegt.teile || []).length) {
          const z = h('details', 'vs-f-zerlegt');
          z.appendChild(h('summary', null, 'Zerlegt: woraus die Datei besteht und was sie kann'));
          for (const t of f.zerlegt.teile) {
            z.appendChild(h('h4', null, t.titel || ''));
            const ul = h('ul'); for (const zl of (t.zeilen || [])) ul.appendChild(h('li', null, zl)); z.appendChild(ul);
          }
          k.appendChild(z);
        }
        return k;
      }
      function fundZeigen(f) {
        const alt = karten.get(f.id), neu = fundKarte(f);
        karten.set(f.id, neu);
        if (alt && alt.isConnected) { alt.replaceWith(neu); return; }
        const leer = fundListe.querySelector('.vs-leer'); if (leer) leer.remove();
        if (f.stufe === 'hoch') fundListe.prepend(neu); else fundListe.appendChild(neu);
      }
      function funde(liste) {
        fundListe.replaceChildren(); karten.clear();
        if (!liste.length) { fundListe.appendChild(h('div', 'vs-leer', laeuft ? 'Bisher nichts gefunden.' : 'Keine Funde – starte einen Scan.')); return; }
        for (const f of liste) { const k = fundKarte(f); karten.set(f.id, k); fundListe.appendChild(k); }
      }
      function quarantaene(liste) {
        qListe.replaceChildren();
        if (!liste.length) { qListe.appendChild(h('div', 'vs-leer', 'Leer.')); return; }
        for (const q of liste) {
          const z = h('div', 'vs-q');
          z.appendChild(h('span', 'vs-q-name', q.name || ''));
          z.appendChild(h('span', 'vs-q-ort', q.original || ''));
          knopf(z, 'Wiederherstellen', 'secondary', 'refresh', (ev) => tu(ev.currentTarget, { aktion: 'wiederherstellen', id: q.id }));
          sicherKnopf(z, 'Endgültig löschen', 'Wirklich endgültig?', 'secondary', 'trash', (b) => tu(b, { aktion: 'endgueltig', id: q.id }));
          qListe.appendChild(z);
        }
      }
      function fuellen(r) {
        if (!r || !r.ok) return;
        laeuft = !!r.laeuft;
        fortschritt(r.fortschritt);
        laeuft = !!r.laeuft;
        kopfFuellen(r); startFuellen(); ordnerKnopf.disabled = laeuft;
        funde(r.befunde || []);
        quarantaene(r.quarantaene || []);
      }
      async function aktion(payload) {
        const r = await post('/api/virenscan', payload);
        if (r && r.ok === false && r.error) toast(r.error, 'error');
        else if (r && r.text) toast(r.text, 'ok');
        if (r && r.zustand) fuellen(r.zustand); else if (r && Array.isArray(r.befunde)) fuellen(r);
        return r;
      }
      async function tu(btn, payload) {
        if (btn) btn.disabled = true;
        const r = await aktion(payload);
        if (btn && btn.isConnected) btn.disabled = false;
        return r;
      }
      async function laden() {
        const r = await getJson('/api/virenscan');
        if (!r || !r.ok) { fundListe.replaceChildren(); fundListe.textContent = 'Konnte den Virenscanner nicht laden.'; return; }
        fuellen(r);
      }
      virenscanRef = (ev) => {
        if (!ev) { laden(); return; }
        if (ev.type === 'virenscan_fund' && ev.fund) { fundZeigen(ev.fund); return; }
        if (ev.type !== 'virenscan') return;
        const warAn = laeuft;
        if (ev.datenbank || (warAn && ev.laeuft === false) || (!warAn && ev.laeuft)) { laden(); return; }   // Start/Ende: alles frisch
        fortschritt(ev);
      };
      laden();
    }

    // Adblocker (assistant/adblocker.py): PC-weit über die hosts-Datei. Stand live, „Wirkt es?“-Test,
    // Domain prüfen, Erlaubnisliste. Die hosts-Datei ändert sich nur per Klick (umkehrbar, nur Novas Block).
    let adblockerRef = null;
    function renderAdblocker(body) {
      adblockerRef = null;
      const KAT = { werbung: 'Wahrscheinlich Werbung', tracker: 'Wahrscheinlich Tracking', unbekannt: 'Unauffällig', ungueltig: 'Keine gültige Domain' };
      const kopfSek = sektion(body, 'Adblocker');
      absatz(kopfSek, 'Blockt Werbe- und Tracker-Adressen für den ganzen PC – jedes Programm, nicht nur den Browser. '
        + kiName() + ' schreibt dafür einen klar markierten Block in die hosts-Datei von Windows; „Ausschalten“ nimmt genau '
        + 'diesen Block wieder heraus.');
      const stand = h('div', 'ab-stand'); kopfSek.appendChild(stand);
      const knoepfe = h('div', 'ab-knoepfe'); kopfSek.appendChild(knoepfe);
      const anKnopf = knopf(knoepfe, 'Einschalten', 'primary', 'shield', () => tu(anKnopf, { aktion: 'an' }));
      const listeKnopf = knopf(knoepfe, 'Große Liste laden', 'secondary', 'download', () => tu(listeKnopf, { aktion: 'liste' }, 'Lade die große Liste …'));
      const ausKnopf = knopf(knoepfe, 'Ausschalten', 'secondary', 'power', () => tu(ausKnopf, { aktion: 'aus' }));
      const status = h('div', 'ab-status'); kopfSek.appendChild(status);

      // Browser-Blocker (assistant/werbeblocker_browser.py): eigene kleine Erweiterung für Edge/Chrome – sperrt
      // Domains samt Unteradressen und blendet leere Werbeflächen aus (das schafft die hosts-Datei nicht).
      const brSek = sektion(body, 'Auch im Browser blocken (Edge/Chrome)');
      absatz(brSek, 'Der PC-weite Blocker kann keine Unteradressen sperren, kennt viele deutsche Werbedienste nicht und lässt '
        + 'leere Werbeflächen stehen. Dafür baut ' + kiName() + ' dir einen eigenen kleinen Werbeblocker für den Browser – ohne '
        + 'fremde Programme; er liest nichts mit und schickt nichts weg. Im Test: 122 statt 91 von 130 Werbe-Adressen geblockt. '
        + 'Dazu kommen die Listen hinter uBlock (EasyList, auch die deutsche) und ein Pop-up-Schutz, der Werbe-Fenster '
        + 'am Verhalten erkennt – auch wenn die Werbenetze täglich neue Adressen nehmen. Echte Fenster (Links, Anmelden, '
        + 'Bezahlen) gehen weiter auf; blockiert er doch einmal zu viel, zeigt er „Trotzdem öffnen“.');
      const brStand = h('div', 'ab-klein'); brSek.appendChild(brStand);
      const brZeile = h('div', 'ab-knoepfe'); brSek.appendChild(brZeile);
      const brKnopf = knopf(brZeile, 'Browser-Blocker erstellen', 'primary', 'shield', () => tu(brKnopf, { aktion: 'browser_blocker' }, 'Erstelle den Browser-Blocker …'));
      const brOrdner = knopf(brZeile, 'Ordner zeigen', 'secondary', 'folder', () => tu(brOrdner, { aktion: 'browser_blocker_ordner' }));
      const brSchritte = h('div', 'ab-test'); brSek.appendChild(brSchritte);
      function brZeigen(bb) {
        const da = !!(bb && bb.vorhanden);
        brOrdner.hidden = !da;
        brKnopf.lastChild.textContent = da ? 'Browser-Blocker neu erstellen' : 'Browser-Blocker erstellen';
        brStand.textContent = da ? 'Erstellt: ' + (Number(bb.anzahl) || 0).toLocaleString('de-DE') + ' Werbe-Domains samt Unteradressen'
          + (Number(bb.listen_regeln) ? ' + ' + Number(bb.listen_regeln).toLocaleString('de-DE') + ' Regeln aus EasyList' : '')
          + (bb.popup_schutz ? ' + Pop-up-Schutz' : '') + '. '
          + kiName() + ' hält die Listen aktuell – der Browser übernimmt sie beim nächsten Start (oder in edge://extensions '
          + 'bei „Nova-Werbeblocker“ auf „Neu laden“).' : '';
        brSchritte.replaceChildren();
        if (!da) return;
        brSchritte.appendChild(h('div', 'ab-klein', 'Einmal im Browser einrichten (machst du selbst):'));
        for (const s of ['1. In Edge oben in die Adresszeile edge://extensions eingeben (Chrome: chrome://extensions).',
          '2. „Entwicklermodus“ einschalten.', '3. „Entpackt laden“ klicken und diesen Ordner wählen:']) {
          brSchritte.appendChild(h('div', 'ab-testzeile', s));
        }
        const pfad = h('div', 'ab-dom', bb.ordner || ''); brSchritte.appendChild(pfad);
        knopf(brSchritte, 'Pfad kopieren', 'secondary', 'copy', async () => {
          // writeText liefert ein Promise: Erfolg erst melden, wenn es wirklich geklappt hat (sonst Fehlermeldung).
          try { await navigator.clipboard.writeText(bb.ordner || ''); toast('Pfad kopiert.', 'ok'); } catch (e) { toast('Kopieren ging nicht.', 'error'); }
        });
        brSchritte.appendChild(h('div', 'ab-testzeile', '4. Fertig – „Nova-Werbeblocker“ steht jetzt in der Liste.'));
      }

      const testSek = sektion(body, 'Wirkt es?');
      absatz(testSek, 'Fragt bei deinem PC nach, wohin bekannte Werbe-Adressen gerade führen. Landen sie im Leeren (0.0.0.0), wirkt der Blocker.');
      const testZeile = h('div', 'ab-knoepfe'); testSek.appendChild(testZeile);
      const testKnopf = knopf(testZeile, 'Jetzt testen', 'secondary', 'activity', async () => {
        testKnopf.disabled = true; testBox.replaceChildren(); testBox.textContent = 'Teste …';
        const r = await post('/api/adblocker', { aktion: 'test' });
        testKnopf.disabled = false; testBox.replaceChildren();
        if (!r || !r.ok) { testBox.textContent = (r && r.error) || 'Der Test ging nicht.'; return; }
        const fazit = { ja: '✓ Der Blocker wirkt.', nein: '✗ Der Blocker wirkt gerade nicht.', unklar: 'Keine klare Antwort – bist du offline?' };
        testBox.appendChild(h('div', 'ab-fazit ab-' + r.wirkt, fazit[r.wirkt] || ''));
        for (const g of (r.geprueft || [])) {
          const z = h('div', 'ab-testzeile');
          z.appendChild(h('span', 'ab-dom', g.domain));
          z.appendChild(h('span', 'ab-erg ab-' + g.ergebnis, g.ergebnis === 'geblockt' ? 'geblockt'
            : g.ergebnis === 'offen' ? 'erreichbar' + (g.adressen && g.adressen[0] ? ' (' + g.adressen[0] + ')' : '') : 'keine Antwort'));
          testBox.appendChild(z);
        }
        if (r.wirkt === 'nein') {
          testBox.appendChild(h('p', 'wz-note', 'Mögliche Gründe: der Blocker ist aus, Windows hat die Änderung noch nicht übernommen '
            + '(Browser neu starten hilft oft), oder Browser/Router fragen einen eigenen DNS-Dienst (DNS-over-HTTPS) – der umgeht die hosts-Datei.'));
        }
      });
      const testBox = h('div', 'ab-test'); testSek.appendChild(testBox);

      // Live-Demo: Nova fragt Zeile für Zeile bei bekannten Werbe-Adressen nach (wie ein Browser beim Laden einer
      // Werbeseite) – man sieht live, was ins Leere läuft. Dazu feste, öffentliche Testseiten zum Selbst-Ansehen.
      const demoSek = sektion(body, 'Live-Demo: so blockt ' + kiName() + ' Werbung');
      absatz(demoSek, 'Eine Seite voller Werbung fragt beim Laden Dutzende Werbe- und Tracker-Adressen ab. '
        + kiName() + ' macht das hier live nach: Jede Adresse, die ins Leere läuft, ist geblockt – die Werbung kommt gar nicht erst an. '
        + 'Danach kannst du eine öffentliche Testseite öffnen und selbst sehen, dass die Werbeflächen leer bleiben.');
      const demoZeile = h('div', 'ab-knoepfe'); demoSek.appendChild(demoZeile);
      const demoKnopf = knopf(demoZeile, 'Live-Demo starten', 'primary', 'play', async () => {
        demoKnopf.disabled = true;
        const r = await post('/api/adblocker', { aktion: 'demo' });
        if (!r || !r.ok) { demoKnopf.disabled = false; toast((r && r.error) || 'Die Demo ging nicht.', 'error'); }
      });
      const demoBox = h('div', 'ab-demo'); demoSek.appendChild(demoBox);
      const seitenBox = h('div', 'ab-demo-seiten'); demoSek.appendChild(seitenBox);
      let demoListe = null, demoBalken = null, demoFazit = null;
      function demoSeitenZeigen(seiten) {
        seitenBox.replaceChildren();
        for (const s of (seiten || [])) {
          const z = h('div', 'ab-demo-seite');
          const k = knopf(z, 'Öffnen: ' + s.name, 'secondary', 'globe', async () => {
            k.disabled = true;
            const r = await post('/api/adblocker', { aktion: 'demo_seite', seite: s.id });
            k.disabled = false;
            if (r && r.ok && !r.geoeffnet && r.url) window.open(r.url, '_blank', 'noopener');
            else if (r && r.ok) toast('Im Browser geöffnet – achte auf die leeren Werbeflächen.', 'ok');
            else toast((r && r.error) || 'Ließ sich nicht öffnen.', 'error');
          });
          z.appendChild(h('div', 'ab-klein', s.was || ''));
          seitenBox.appendChild(z);
        }
      }
      function demoEreignis(ev) {
        if (ev.phase === 'start') {
          demoBox.replaceChildren();
          demoBalken = h('div', 'ab-demo-balken'); demoBalken.appendChild(h('span'));
          demoListe = h('div', 'ab-demo-liste');
          demoFazit = h('div', 'ab-fazit');
          demoBox.append(demoBalken, demoListe, demoFazit);
          demoFazit.textContent = 'Frage ' + (ev.gesamt || 0) + ' Werbe-Adressen ab …';
          return;
        }
        if (!demoListe) return;
        if (ev.phase === 'zeile') {
          const z = h('div', 'ab-demo-zeile ab-' + ev.ergebnis);
          z.appendChild(h('span', 'ab-demo-ic', ev.ergebnis === 'geblockt' ? '🛡' : ev.ergebnis === 'offen' ? '⚠' : '…'));
          z.appendChild(h('span', 'ab-dom', ev.domain));
          z.appendChild(h('span', 'ab-erg ab-' + ev.ergebnis, ev.ergebnis === 'geblockt' ? 'geblockt – läuft ins Leere'
            : ev.ergebnis === 'offen' ? 'kommt durch' : 'keine Antwort'));
          demoListe.prepend(z);
          const pz = Math.round(100 * (Number(ev.nr) || 0) / Math.max(1, Number(ev.gesamt) || 1));
          if (demoBalken) demoBalken.firstChild.style.width = pz + '%';
          return;
        }
        if (ev.phase === 'fertig') {
          demoKnopf.disabled = false;
          const g = Number(ev.geblockt) || 0, n = Number(ev.gesamt) || 0;
          demoFazit.className = 'ab-fazit ab-' + (g === n ? 'ja' : g ? 'unklar' : 'nein');
          demoFazit.textContent = g === n ? '✓ Alle ' + n + ' Werbe-Adressen geblockt – diese Werbung kommt nicht an.'
            : g ? g + ' von ' + n + ' Werbe-Adressen geblockt.'
              + (ev.offen ? ' ' + ev.offen + ' kommen durch (nicht auf der Liste – „Große Liste laden“ blockt mehr).' : '')
              : (ev.aktiv ? 'Nichts geblockt – evtl. umgeht dein Browser die hosts-Datei (sicheres DNS).'
                : 'Der Adblocker ist aus – schalte ihn oben ein und starte die Demo nochmal.');
        }
      }

      const pruefSek = sektion(body, 'Domain prüfen');
      const pruefZeile = h('div', 'ab-pruef'); pruefSek.appendChild(pruefZeile);
      const feld = h('input', 'input'); feld.type = 'text'; feld.maxLength = 300;
      feld.placeholder = 'z. B. ads.example.com oder shop.example';
      pruefZeile.appendChild(feld);
      const urteil = h('div', 'ab-urteil'); pruefSek.appendChild(urteil);
      let pruefTimer = 0; let pruefNr = 0;
      feld.addEventListener('input', () => { clearTimeout(pruefTimer); pruefTimer = setTimeout(pruefen, 300); });
      feld.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); clearTimeout(pruefTimer); pruefen(); } });
      async function pruefen() {
        const d = feld.value.trim(); const nr = ++pruefNr;
        if (!d) { urteil.replaceChildren(); return; }
        const r = await post('/api/adblocker', { aktion: 'pruefen', domain: d });
        if (nr !== pruefNr || !urteil.isConnected) return;   // inzwischen weitergetippt
        urteil.replaceChildren();
        if (!r || !r.ok) { urteil.textContent = (r && r.error) || 'Ging nicht.'; return; }
        const kopf = h('div', 'ab-ukopf ab-k-' + r.kategorie);
        kopf.appendChild(h('strong', null, r.domain || d)); kopf.appendChild(document.createTextNode(' – ' + (KAT[r.kategorie] || r.kategorie)));
        urteil.appendChild(kopf);
        if (r.kategorie === 'ungueltig') return;
        urteil.appendChild(h('div', 'ab-klein', r.grund ? 'Grund: ' + r.grund + ' (nur ein Hinweis, kein sicheres Urteil)' : ''));
        urteil.appendChild(h('div', 'ab-klein', r.erlaubt ? 'Steht auf deiner Erlaubnisliste – wird durchgelassen.'
          : r.geblockt ? (r.eigen ? 'Wird geblockt – du hast sie selbst gesperrt.' : 'Wird gerade geblockt.')
            : 'Wird gerade nicht geblockt.'));
        const akt = h('div', 'ab-knoepfe'); urteil.appendChild(akt);
        const nachher = () => pruefen();
        if (r.erlaubt) {
          const k = knopf(akt, 'Nicht mehr durchlassen', 'secondary', 'x', () => tu(k, { aktion: 'erlaubt_entfernen', domain: r.domain }).then(nachher));
        } else if (r.geblockt) {
          const k = knopf(akt, 'Durchlassen', 'secondary', 'check', () => tu(k, { aktion: 'erlauben', domain: r.domain }).then(nachher));
        } else if (laeuftAn) {
          const k = knopf(akt, 'Selbst blocken', 'secondary', 'shield', () => tu(k, { aktion: 'blocken', domain: r.domain }).then(nachher));
        }
      }

      const erlaubtSek = sektion(body, 'Erlaubnisliste');
      absatz(erlaubtSek, 'Diese Adressen lässt der Blocker immer durch – praktisch, wenn eine Seite ohne sie nicht mehr richtig funktioniert.');
      const erlaubtListe = h('div', 'ab-erlaubt'); erlaubtSek.appendChild(erlaubtListe);
      const eigeneSek = sektion(body, 'Selbst geblockt'); eigeneSek.hidden = true;
      const eigeneListe = h('div', 'ab-erlaubt'); eigeneSek.appendChild(eigeneListe);
      notiz(body, 'Grenzen: Zum Ändern braucht ' + kiName() + ' Administratorrechte. Werbung, die von derselben Adresse wie der '
        + 'Inhalt kommt (z. B. bei YouTube), lässt sich so nicht blocken. Nutzt dein Browser „sicheres DNS“ (DNS-over-HTTPS), '
        + 'kann er die hosts-Datei umgehen.');

      let laeuftAn = false;
      async function tu(btn, payload, warteText) {
        if (btn) btn.disabled = true;
        if (warteText) status.textContent = warteText;
        const r = await post('/api/adblocker', payload);
        if (btn && btn.isConnected) btn.disabled = false;
        if (!r || r.ok === false) { status.textContent = ''; toast((r && r.error) || 'Das ging nicht.', 'error'); return r; }
        status.textContent = '';
        if (r.hinweis) toast(r.hinweis, 'ok');
        if (r.zustand) fuellen(r.zustand);
        return r;
      }
      function fuellen(r) {
        laeuftAn = !!r.aktiv;
        brZeigen(r.browser_blocker);
        stand.replaceChildren();
        statusPille(stand, r.aktiv, 'An', 'Aus');
        stand.appendChild(h('span', 'ab-zahl', !r.lesbar ? 'Die hosts-Datei ist nicht lesbar.'
          : r.aktiv ? (Number(r.anzahl) || 0).toLocaleString('de-DE') + ' Adressen werden PC-weit geblockt.'
            : 'Standard-Liste: ' + (r.standard_anzahl || 0) + ' bekannte Werbe- und Tracker-Adressen – oder die große Liste mit Betrug/Phishing.'));
        anKnopf.hidden = !!r.aktiv; ausKnopf.hidden = !r.aktiv;
        listeKnopf.lastChild.textContent = r.aktiv && Number(r.anzahl) > 1000 ? 'Große Liste aktualisieren' : 'Große Liste laden';
        erlaubtListe.replaceChildren();
        const liste = r.erlaubt || [];
        if (!liste.length) erlaubtListe.appendChild(h('div', 'ab-klein', 'Noch leer.'));
        for (const d of liste) {
          const z = h('div', 'ab-ezeile'); z.appendChild(h('span', 'ab-dom', d));
          const k = knopf(z, 'Entfernen', 'secondary', 'x', () => tu(k, { aktion: 'erlaubt_entfernen', domain: d }));
          erlaubtListe.appendChild(z);
        }
        eigeneListe.replaceChildren();
        const eigene = r.eigene || [];
        eigeneSek.hidden = !eigene.length;
        for (const d of eigene) {
          const z = h('div', 'ab-ezeile'); z.appendChild(h('span', 'ab-dom', d));
          const k = knopf(z, 'Nicht mehr blocken', 'secondary', 'x', () => tu(k, { aktion: 'eigene_entfernen', domain: d }));
          eigeneListe.appendChild(z);
        }
      }
      async function laden() {
        const r = await getJson('/api/adblocker');
        if (!r || !r.ok) { stand.textContent = 'Konnte den Adblocker-Stand nicht laden.'; return; }
        fuellen(r);
        demoSeitenZeigen(r.demo_seiten);
      }
      adblockerRef = (ev) => {
        if (ev && ev.type === 'adblocker_demo') { demoEreignis(ev); return; }
        laden(); if (feld.value.trim()) pruefen();
      };
      laden();
    }

    // Lernen (assistant/lernspiele.py): Lernstapel als Spiele – Karteikarte, Multiple Choice, Eintippen, Paare finden
    // (auf Zeit) und Blitzrunde (60 s). lnMerk liegt AUSSERHALB, damit ein Neuzeichnen Auswahl und halb getippte
    // Eingaben behält; ein laufendes Spiel wird beim Neuzeichnen samt seinem Bereich wieder eingehängt (nicht abgebrochen).
    let lernenRef = null;
    let lernenSpielt = false;
    let lnLebend = null;
    const lnMerk = { stapel: '', thema: '', name: '', text: '' };
    function renderLernen(body) {
      const kopfSek = sektion(body, 'Lernen');
      absatz(kopfSek, 'Übe deine Lernstapel als Spiel. Was du weißt, wandert eine Box weiter und kommt seltener dran; '
        + 'was du nicht weißt, kommt bald wieder. ' + kiName() + ' baut dir Stapel zu jedem Thema.');
      if (lernenSpielt && lnLebend) {           // Spiel läuft: nicht abbrechen, nur wieder einhängen
        body.appendChild(lnLebend.ansicht);
        lernenRef = lnLebend.ref;
        return;
      }
      lernenRef = null; lernenSpielt = false;
      const MODUS_ICON = { karte: 'book', auswahl: 'check', tippen: 'keyboard', paare: 'copy', blitz: 'zap' };
      const MODUS_TEXT = {
        karte: 'Die fälligen Karten – du sagst selbst, ob du es wusstest.',
        auswahl: 'Vier Antworten, eine stimmt.',
        tippen: 'Antwort eintippen – kleine Tippfehler zählen.',
        paare: 'Fragen und Antworten zuordnen, auf Zeit.',
        blitz: '60 Sekunden: so viele richtige wie möglich.',
      };
      let stand = { stapel: [], modi: [] };
      let uhr = 0;
      let spielGen = 0;
      let tastenFn = null;
      const stopUhr = () => { if (uhr) { clearInterval(uhr); uhr = 0; } };
      const ansicht = h('div', 'ln-ansicht'); body.appendChild(ansicht);
      ansicht.addEventListener('keydown', (e) => {
        if (tastenFn && !(e.target && /^(INPUT|TEXTAREA)$/.test(e.target.tagName))) tastenFn(e);
      });
      const zahl = (x) => String(x).replace('.', ',');
      const datum = (iso) => { const t = String(iso || '').split('-'); return t.length === 3 ? t[2] + '.' + t[1] + '.' + t[0] : String(iso || ''); };
      const fehlerToast = (r) => toast((r && r.error) || 'Das ging nicht.', 'error');

      function zeigeAuswahl() {
        stopUhr(); lernenSpielt = false; tastenFn = null; spielGen += 1;
        ansicht.replaceChildren();
        const stSek = sektion(ansicht, 'Deine Stapel');
        const liste = h('div', 'ln-stapel'); stSek.appendChild(liste);
        if (!stand.stapel.length) {
          stSek.appendChild(h('p', 'wz-note', 'Noch keine Stapel – lass dir unten einen erstellen oder lege selbst einen an.'));
        }
        if (lnMerk.stapel && !stand.stapel.some((s) => s.id === lnMerk.stapel)) lnMerk.stapel = '';
        if (!lnMerk.stapel && stand.stapel.length) lnMerk.stapel = stand.stapel[0].id;
        for (const s of stand.stapel) {
          const an = s.id === lnMerk.stapel;
          const b = h('button', 'ln-st' + (an ? ' an' : '')); b.type = 'button';
          b.setAttribute('aria-pressed', String(an));
          b.appendChild(h('strong', null, s.name));
          b.appendChild(h('span', 'ln-st-info', s.gesamt + ' Karten · ' + (s.faellig ? s.faellig + ' fällig' : 'nichts fällig')
            + ' · ' + s.gelernt + ' gelernt'));
          b.addEventListener('click', () => { lnMerk.stapel = s.id; zeigeAuswahl(); });
          liste.appendChild(b);
        }
        const aktuell = stand.stapel.find((s) => s.id === lnMerk.stapel);
        if (aktuell) {
          const spSek = sektion(ansicht, 'Spielen: ' + aktuell.name);
          const grid = h('div', 'ln-modi'); spSek.appendChild(grid);
          for (const m of stand.modi) {
            const b = h('button', 'ln-modus'); b.type = 'button';
            b.appendChild(icon(MODUS_ICON[m.id] || 'play'));
            const t = h('span', 'ln-modus-t');
            t.appendChild(h('strong', null, m.name)); t.appendChild(h('span', null, MODUS_TEXT[m.id] || ''));
            b.appendChild(t);
            if (m.id === 'karte' && aktuell.faellig) b.appendChild(h('span', 'ln-badge', String(aktuell.faellig)));
            b.addEventListener('click', () => starten(aktuell.id, m.id, false));
            grid.appendChild(b);
          }
          const unten = h('div', 'ab-knoepfe'); spSek.appendChild(unten);
          const loesch = knopf(unten, 'Stapel löschen', 'secondary danger', 'trash', async () => {
            const ja = await confirmDialog({
              icon: 'trash', title: 'Stapel löschen?',
              body: '„' + aktuell.name + '“ mit ' + aktuell.gesamt + ' Karten und deinem Lernstand wird gelöscht – '
                + 'das lässt sich nicht rückgängig machen.',
              ok: 'Löschen', cancel: 'Behalten', cls: 'risk-dangerous',
            });
            if (!ja) return;
            loesch.disabled = true;
            const r = await post('/api/lernen', { aktion: 'loeschen', stapel: aktuell.id, bestaetigt: true });
            if (!r || !r.ok) { if (loesch.isConnected) loesch.disabled = false; fehlerToast(r); return; }
            toast('Stapel gelöscht.', 'ok');
            lnMerk.stapel = '';
            if (r.zustand) { stand = r.zustand; zeigeAuswahl(); }
          });
        }
        const novaSek = sektion(ansicht, 'Neuer Stapel von ' + kiName());
        const novaZeile = h('div', 'ln-zeile'); novaSek.appendChild(novaZeile);
        const thema = h('input', 'input'); thema.type = 'text'; thema.maxLength = 200; thema.value = lnMerk.thema;
        thema.placeholder = 'Thema, z. B. Englisch: unregelmäßige Verben';
        thema.setAttribute('aria-label', 'Thema für den neuen Stapel');
        thema.addEventListener('input', () => { lnMerk.thema = thema.value; });
        novaZeile.appendChild(thema);
        const machen = () => {
          const t = thema.value.trim();
          if (!t) { thema.focus(); return; }
          lnMerk.thema = ''; thema.value = '';
          send('Erstelle mir mit dem Lernkarten-Werkzeug einen Lernstapel zum Thema „' + t + '“ – etwa 15 Karten, '
            + 'kurze Antworten (ein Wort bis ein Satz).');
          toast(kiName() + ' baut den Stapel im Chat – er erscheint gleich hier.', 'ok');
        };
        thema.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); machen(); } });
        knopf(novaZeile, 'Erstellen lassen', 'primary', 'sparkles', machen);

        const selbstSek = sektion(ansicht, 'Eigenen Stapel anlegen');
        absatz(selbstSek, 'Eine Karte je Zeile: Frage | Antwort (Tab, = oder :: gehen auch). Mehrere richtige Antworten mit ; trennen.');
        const name = h('input', 'input ln-name'); name.type = 'text'; name.maxLength = 80; name.placeholder = 'Name des Stapels';
        name.setAttribute('aria-label', 'Name des Stapels');
        name.value = lnMerk.name; name.addEventListener('input', () => { lnMerk.name = name.value; });
        selbstSek.appendChild(name);
        const text = h('textarea', 'input ln-text'); text.rows = 6; text.maxLength = 200000;
        text.placeholder = 'Hauptstadt von Frankreich | Paris\nthe dog | der Hund\n7 × 8 | 56';
        text.setAttribute('aria-label', 'Karten, eine je Zeile');
        text.value = lnMerk.text; text.addEventListener('input', () => { lnMerk.text = text.value; });
        selbstSek.appendChild(text);
        const anlZeile = h('div', 'ab-knoepfe'); selbstSek.appendChild(anlZeile);
        const anl = knopf(anlZeile, 'Anlegen', 'secondary', 'plus', async () => {
          if (!name.value.trim()) { name.focus(); toast('Gib dem Stapel einen Namen.', 'error'); return; }
          anl.disabled = true;
          const r = await post('/api/lernen', { aktion: 'anlegen', name: name.value.trim(), text: text.value });
          if (anl.isConnected) anl.disabled = false;
          if (!r || !r.ok) { fehlerToast(r); return; }
          const rest = (r.nicht_erkannt || []).length;
          toast(r.karten_gesamt + ' Karten in „' + r.name + '“' + (r.neu < r.karten_gesamt ? ' (' + r.neu + ' neu)' : '')
            + (rest ? ' – ' + rest + ' Zeile(n) nicht erkannt' : '') + '.', 'ok');
          lnMerk.name = ''; lnMerk.text = ''; lnMerk.stapel = r.id;
          if (r.zustand) { stand = r.zustand; zeigeAuswahl(); }
        });
      }

      async function starten(stapel, modus, alle) {
        const r = await post('/api/lernen', { aktion: 'runde', stapel, modus, alle: !!alle });
        if (!r || !r.ok) { fehlerToast(r); return; }
        if (r.nichts_faellig) { nichtsFaellig(r); return; }
        spiel(r);
      }
      function nichtsFaellig(r) {
        stopUhr(); tastenFn = null;
        ansicht.replaceChildren();
        const sek = sektion(ansicht, r.stapel.name);
        absatz(sek, 'Gerade ist hier nichts fällig – die nächste Karte ist am ' + datum(r.naechste_faellig) + ' dran. '
          + 'Üben geht trotzdem: dann zählen nur deine Fehler (die Karte kommt bald wieder), nicht die Treffer.');
        const z = h('div', 'ab-knoepfe'); sek.appendChild(z);
        knopf(z, 'Trotzdem alle üben', 'primary', 'play', () => starten(r.stapel.id, 'karte', true)).focus();
        knopf(z, 'Zurück', 'secondary', 'chevronLeft', zeigeAuswahl);
      }

      function spiel(r) {
        stopUhr(); tastenFn = null;
        lernenSpielt = true;
        const gen = ++spielGen;
        ansicht.replaceChildren();
        const sek = sektion(ansicht, null);
        const kopf = h('div', 'ln-kopf'); sek.appendChild(kopf);
        kopf.appendChild(h('strong', 'ln-titel', r.stapel.name + ' · ' + r.name));
        const anzeige = h('span', 'ln-anzeige'); kopf.appendChild(anzeige);
        knopf(kopf, 'Beenden', 'secondary', 'x', () => ende(true));
        const buehne = h('div', 'ln-buehne'); sek.appendChild(buehne);
        const live = h('div', 'sr-only'); live.setAttribute('aria-live', 'polite'); sek.appendChild(live);
        const st = { punkte: 0, serie: 0, beste: 0, richtig: 0, falsch: 0, i: 0, fertig: false, fehler: [],
          start: performance.now(), schluss: performance.now() + 60000 };
        const laufZeit = () => (performance.now() - st.start) / 1000;
        const restZeit = () => (st.schluss - performance.now()) / 1000;
        const aktiv = () => gen === spielGen && !st.fertig;

        function zeig() {
          const teile = [];
          if (r.modus === 'blitz') teile.push('noch ' + Math.max(0, Math.ceil(restZeit())) + ' s');
          else if (r.modus === 'paare') teile.push(zahl(laufZeit().toFixed(1)) + ' s');
          else teile.push(Math.min(st.i + 1, r.items.length) + ' / ' + r.items.length);
          teile.push(st.punkte + (st.punkte === 1 ? ' Punkt' : ' Punkte'));
          if (st.serie > 1) teile.push('Serie ' + st.serie);
          anzeige.textContent = teile.join(' · ');
        }
        function werte(it, ok) {
          if (ok) {
            st.richtig += 1; st.serie += 1; st.beste = Math.max(st.beste, st.serie);
            st.punkte += r.modus === 'blitz' ? 1 + Math.min(4, Math.floor(st.serie / 5)) : 1;   // Blitz: Serien-Bonus
          } else {
            st.falsch += 1; st.serie = 0; st.fehler.push(it);
          }
          zeig();
          if (r.bucht) post('/api/lernen', { aktion: 'werten', stapel: r.stapel.id, nr: it.nr, richtig: ok });
        }
        function weiter() {
          if (!aktiv()) return;
          st.i += 1;
          if (st.i >= r.items.length) { ende(false); return; }
          zeig(); naechste();
        }
        function naechste() {
          if (r.modus === 'karte') karte();
          else if (r.modus === 'tippen') tippen();
          else mc();
        }

        function karte() {
          const it = r.items[st.i];
          buehne.replaceChildren();
          const k = h('div', 'ln-karte'); buehne.appendChild(k);
          k.appendChild(h('div', 'ln-frage', it.frage));
          k.appendChild(h('div', 'ln-box', 'Box ' + it.box));
          const z = h('div', 'ab-knoepfe ln-mitte'); buehne.appendChild(z);
          tastenFn = null;
          const zeigen = knopf(z, 'Antwort zeigen', 'primary', 'eye', () => {
            k.appendChild(h('div', 'ln-antwort', it.antwort));
            live.textContent = 'Antwort: ' + it.antwort;
            z.replaceChildren();
            const ja = knopf(z, 'Gewusst', 'primary', 'check', () => { werte(it, true); weiter(); });
            knopf(z, 'Nicht gewusst', 'secondary', 'x', () => { werte(it, false); weiter(); });
            ja.focus();
          });
          zeigen.focus();
        }

        function mc() {
          const it = r.items[st.i];
          buehne.replaceChildren();
          buehne.appendChild(h('div', 'ln-frage', it.frage));
          const opt = h('div', 'ln-optionen'); buehne.appendChild(opt);
          let gewaehlt = false;
          const knoepfe = it.optionen.map((o, idx) => {
            const b = h('button', 'ln-opt'); b.type = 'button';
            b.appendChild(h('span', 'ln-taste', String(idx + 1)));
            b.appendChild(h('span', null, o));
            b.addEventListener('click', () => waehlen(idx));
            opt.appendChild(b);
            return b;
          });
          function waehlen(idx) {
            if (gewaehlt || !aktiv()) return;
            gewaehlt = true;
            const ok = idx === it.richtig_index;
            knoepfe.forEach((b, j) => {
              b.disabled = true;
              if (j === it.richtig_index) b.classList.add('richtig'); else if (j === idx) b.classList.add('falsch');
            });
            live.textContent = ok ? 'Richtig.' : 'Falsch – richtig ist: ' + it.antwort;
            werte(it, ok);
            if (r.modus === 'blitz') { setTimeout(weiter, ok ? 300 : 800); return; }
            if (ok) { setTimeout(weiter, 900); return; }
            const z = h('div', 'ab-knoepfe ln-mitte'); buehne.appendChild(z);
            knopf(z, 'Weiter', 'primary', 'chevronRight', weiter).focus();
          }
          tastenFn = (e) => {
            const n = parseInt(e.key, 10);
            if (n >= 1 && n <= knoepfe.length) { e.preventDefault(); waehlen(n - 1); }
          };
          if (knoepfe[0]) knoepfe[0].focus();
        }

        function tippen() {
          const it = r.items[st.i];
          buehne.replaceChildren();
          buehne.appendChild(h('div', 'ln-frage', it.frage));
          const z = h('div', 'ln-zeile'); buehne.appendChild(z);
          const feld = h('input', 'input'); feld.type = 'text'; feld.maxLength = 500; feld.placeholder = 'Deine Antwort';
          feld.autocomplete = 'off'; feld.spellcheck = false; feld.setAttribute('aria-label', 'Deine Antwort');
          z.appendChild(feld);
          const erg = h('div', 'ln-erg'); erg.setAttribute('aria-live', 'polite'); buehne.appendChild(erg);
          let geprueft = false;
          tastenFn = null;
          const pruef = knopf(z, 'Prüfen', 'primary', 'check', async () => {
            if (geprueft) { weiter(); return; }
            if (!feld.value.trim()) { feld.focus(); return; }
            pruef.disabled = true;
            const p = await post('/api/lernen', { aktion: 'pruefen', eingabe: feld.value, antwort: it.antwort });
            if (!aktiv()) return;
            pruef.disabled = false;
            if (!p || !p.ok) { fehlerToast(p); return; }
            geprueft = true; feld.readOnly = true;
            erg.className = 'ln-erg ' + (p.richtig ? 'richtig' : 'falsch');
            erg.textContent = p.richtig ? (p.fast ? '✓ ' + p.hinweis : '✓ Richtig!') : '✗ Richtig wäre: ' + it.antwort;
            werte(it, !!p.richtig);
            pruef.lastChild.textContent = 'Weiter';
            pruef.focus();
          });
          feld.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); pruef.click(); } });
          feld.focus();
        }

        function paare() {
          buehne.replaceChildren();
          buehne.appendChild(h('p', 'wz-note', 'Klick eine Frage und dann die passende Antwort.'));
          const feld = h('div', 'ln-paare'); buehne.appendChild(feld);
          const links = h('div', 'ln-spalte'); const rechts = h('div', 'ln-spalte');
          feld.appendChild(links); feld.appendChild(rechts);
          let wahl = null; let offen = r.paare;
          const mach = (spalte, e, seite) => {
            const b = h('button', 'ln-p', e.text); b.type = 'button';
            b.addEventListener('click', () => klick(b, e.nr, seite));
            spalte.appendChild(b);
          };
          r.fragen.forEach((e) => mach(links, e, 'f'));
          r.antworten.forEach((e) => mach(rechts, e, 'a'));
          function klick(b, nr, seite) {
            if (!aktiv() || b.disabled) return;
            if (!wahl || wahl.seite === seite) {
              if (wahl) wahl.b.classList.remove('gewaehlt');
              wahl = { b, nr, seite }; b.classList.add('gewaehlt');
              return;
            }
            const a = wahl; wahl = null; a.b.classList.remove('gewaehlt');
            if (a.nr === nr) {
              [a.b, b].forEach((x) => { x.disabled = true; x.classList.add('richtig'); });
              st.richtig += 1; st.serie += 1; st.beste = Math.max(st.beste, st.serie); st.punkte += 1;
              offen -= 1; zeig();
              live.textContent = 'Passt.';
              if (!offen) ende(false);
            } else {
              st.falsch += 1; st.serie = 0; zeig();
              live.textContent = 'Passt nicht.';
              [a.b, b].forEach((x) => { x.classList.add('falsch'); setTimeout(() => x.classList.remove('falsch'), 600); });
            }
          }
          const erster = links.querySelector('button'); if (erster) erster.focus();
        }

        async function ende(abgebrochen) {
          if (!aktiv()) return;
          st.fertig = true; stopUhr(); tastenFn = null; lernenSpielt = false;
          if (abgebrochen && !st.richtig && !st.falsch) { laden(); return; }
          buehne.replaceChildren();
          const box = h('div', 'ln-ende'); buehne.appendChild(box);
          const gesamt = st.richtig + st.falsch;
          let haupt;
          if (r.modus === 'paare') {
            haupt = abgebrochen ? st.richtig + ' von ' + r.paare + ' Paaren gefunden'
              : 'Alle ' + r.paare + ' Paare in ' + zahl(laufZeit().toFixed(1)) + ' s'
                + (st.falsch ? ' (' + st.falsch + ' Fehlgriff' + (st.falsch === 1 ? '' : 'e') + ')' : ' – ohne Fehlgriff!');
          } else if (r.modus === 'blitz') {
            haupt = st.punkte + ' Punkte – ' + st.richtig + ' von ' + gesamt + ' richtig';
          } else {
            haupt = st.richtig + ' von ' + gesamt + ' richtig';
          }
          box.appendChild(h('div', 'ln-ende-haupt', haupt));
          live.textContent = haupt;
          if (st.beste > 2) box.appendChild(h('div', 'ab-klein', 'Längste Serie: ' + st.beste));
          const rekord = h('div', 'ln-rekord'); box.appendChild(rekord);
          if (r.bucht && st.fehler.length) {
            box.appendChild(h('div', 'ab-klein', 'Diese Karten kommen bald wieder:'));
            const ul = h('ul', 'ln-fehler');
            for (const f of st.fehler.slice(0, 12)) {
              const li = h('li'); li.appendChild(h('strong', null, f.frage));
              li.appendChild(document.createTextNode(' – ' + f.antwort)); ul.appendChild(li);
            }
            box.appendChild(ul);
          }
          const z = h('div', 'ab-knoepfe ln-mitte'); box.appendChild(z);
          knopf(z, 'Nochmal', 'primary', 'refresh', () => starten(r.stapel.id, r.modus, false)).focus();
          knopf(z, 'Zurück zu den Stapeln', 'secondary', 'chevronLeft', () => laden());
          if (!abgebrochen && (r.modus === 'paare' || r.modus === 'blitz')) {
            const wert = r.modus === 'paare' ? Math.round(laufZeit() * 10) / 10 : st.punkte;
            const einheit = r.modus === 'paare' ? ' s' : ' Punkte';
            const b = await post('/api/lernen', { aktion: 'bestwert', stapel: r.stapel.id, modus: r.modus, wert });
            if (b && b.ok) {
              rekord.className = 'ln-rekord' + (b.neu && b.vorher != null ? ' neu' : '');
              rekord.textContent = b.neu ? (b.vorher == null ? 'Erster Bestwert für diesen Stapel.'
                : 'Neuer Bestwert! Vorher: ' + zahl(b.vorher) + einheit) : 'Dein Bestwert: ' + zahl(b.best) + einheit;
            }
          }
        }

        zeig();
        if (r.modus === 'paare') {
          paare();
          uhr = setInterval(() => { if (aktiv()) zeig(); }, 200);
        } else {
          if (r.modus === 'blitz') {
            uhr = setInterval(() => { if (!aktiv()) return; zeig(); if (restZeit() <= 0) ende(false); }, 200);
          }
          naechste();
        }
      }

      async function laden() {
        const r = await getJson('/api/lernen');
        if (lernenSpielt) return;                  // inzwischen ein Spiel gestartet
        if (!r || !r.ok) { ansicht.replaceChildren(h('p', 'wz-note', 'Konnte die Lernstapel nicht laden.')); return; }
        stand = r; zeigeAuswahl();
      }
      const ref = () => { if (!lernenSpielt) laden(); };
      lernenRef = ref;
      lnLebend = { ansicht, ref };
      ansicht.appendChild(h('p', 'wz-note', 'Lade …'));
      laden();
    }

    // Gerätemanager (assistant/optimierung.py): Zustand + Optimierungen, die NUR ein Klick hier auslöst. Autostart
    // aus/an und Energieplan sind umkehrbar (Verlauf), alte TEMP-Dateien löschen nicht (eigene Rückfrage).
    let geraeteRef = null;
    function renderGeraete(body) {
      geraeteRef = null;
      const EINORD = { verzichtbar: 'meist verzichtbar', wichtig: 'besser anlassen', unbekannt: 'unbekannt' };
      const PLAN_ART = { leistung: 'schnell, braucht mehr Strom', sparen: 'spart Strom, etwas langsamer',
        ausbalanciert: 'Windows-Standard', eigen: 'eigener Plan' };
      const kopfSek = sektion(body, 'Gerätemanager');
      absatz(kopfSek, 'Wie es deinem PC geht – und was ihn schneller oder sparsamer macht. ' + kiName() + ' ändert hier nur '
        + 'etwas, wenn du klickst. Autostart und Energieplan lassen sich unten im Verlauf rückgängig machen.');
      const stand = h('div', 'gm-stand'); kopfSek.appendChild(stand);
      stand.textContent = 'Lade …';
      const vorSek = sektion(body, 'Vorschläge');
      const vorBox = h('div', 'gm-liste'); vorSek.appendChild(vorBox);
      const autoSek = sektion(body, 'Autostart');
      absatz(autoSek, 'Programme, die mit Windows starten. Ausschalten wirkt wie im Task-Manager: das Programm bleibt '
        + 'installiert und lässt sich weiter öffnen – es startet nur nicht mehr von selbst.');
      const autoBox = h('div', 'gm-liste'); autoSek.appendChild(autoBox);
      const energieSek = sektion(body, 'Energieplan');
      const energieBox = h('div', 'gm-plaene'); energieSek.appendChild(energieBox);
      const tempSek = sektion(body, 'Temporäre Dateien');
      absatz(tempSek, 'Alte Reste im TEMP-Ordner (älter als 7 Tage). Was gerade benutzt wird, bleibt liegen. '
        + 'Löschen lässt sich nicht rückgängig machen.');
      const tempInfo = h('div', 'ab-klein'); tempSek.appendChild(tempInfo);
      const tempZeile = h('div', 'ab-knoepfe'); tempSek.appendChild(tempZeile);
      const tempPruef = knopf(tempZeile, 'Prüfen', 'secondary', 'search', async () => {
        tempPruef.disabled = true; tempInfo.textContent = 'Zähle …';
        const r = await post('/api/geraete', { aktion: 'temp_pruefen' });
        if (tempPruef.isConnected) tempPruef.disabled = false;
        if (!r || !r.ok) { tempInfo.textContent = (r && r.error) || 'Das ging nicht.'; return; }
        fuellen(r);
      });
      const tempLoesch = knopf(tempZeile, 'Löschen …', 'secondary danger', 'trash', () => tempAufraeumen(tempLoesch));
      tempLoesch.hidden = true;
      const verlaufSek = sektion(body, 'Verlauf');
      const verlaufBox = h('div', 'gm-liste'); verlaufSek.appendChild(verlaufBox);
      let letzteTemp = null;

      const groesse = (b) => {
        const mb = (Number(b) || 0) / 1048576;
        return mb >= 1024 ? (mb / 1024).toFixed(1).replace('.', ',') + ' GB' : Math.round(mb) + ' MB';
      };
      const zeit = (s) => new Date((Number(s) || 0) * 1000).toLocaleString('de-DE',
        { day: '2-digit', month: '2-digit', hour: '2-digit', minute: '2-digit' });
      async function tu(btn, payload) {
        if (btn) btn.disabled = true;
        const r = await post('/api/geraete', payload);
        if (btn && btn.isConnected) btn.disabled = false;
        if (!r || r.ok === false) { toast((r && r.error) || 'Das ging nicht.', 'error'); return r; }
        if (r.text) toast((payload.aktion === 'rueckgaengig' ? 'Rückgängig gemacht: ' : '') + r.text, 'ok');
        if (r.zustand) fuellen(r.zustand);
        return r;
      }
      async function tempAufraeumen(btn) {
        const t = letzteTemp;
        const ja = await confirmDialog({
          icon: 'trash', title: 'Temporäre Dateien löschen?',
          body: (t ? t.anzahl + ' Dateien (' + groesse(t.bytes) + ')' : 'Alte Dateien') + ' im TEMP-Ordner, älter als 7 Tage, '
            + 'werden endgültig gelöscht – das lässt sich nicht rückgängig machen.',
          ok: 'Löschen', cancel: 'Abbrechen', cls: 'risk-dangerous',
        });
        if (!ja) return;
        const r = await tu(btn, { aktion: 'temp_aufraeumen', bestaetigt: true });
        if (r && r.ok && r.belegt) toast(r.belegt + ' Dateien waren gerade in Benutzung und bleiben liegen.', 'info');
      }
      function fuellen(r) {
        stand.replaceChildren();
        const u = r.urteil || {}; const m = r.messung || {};
        const pille = h('div', 'wz-status gm-' + (u.stufe || 'gut'));
        pille.appendChild(h('span', 'dot'));
        pille.appendChild(document.createTextNode(u.stufe === 'kritisch' ? 'Kritisch' : u.stufe === 'achtung' ? 'Achtung' : 'Alles gut'));
        stand.appendChild(pille);
        const werte = [];
        if (m.cpu != null) werte.push('Prozessor ' + Math.round(m.cpu) + ' %');
        if (m.ram != null) werte.push('Arbeitsspeicher ' + Math.round(m.ram) + ' %');
        if (m.akku != null) werte.push('Akku ' + Math.round(m.akku) + ' %' + (m.am_netz ? ' (am Netz)' : ''));
        if (m.laufzeit_h != null) werte.push('an seit ' + Math.round(m.laufzeit_h) + ' h');
        stand.appendChild(h('span', 'ab-zahl', werte.join(' · ')));
        if (u.text) stand.appendChild(h('p', 'wz-p gm-urteil', u.text));

        vorBox.replaceChildren();
        const vor = r.vorschlaege || [];
        if (!vor.length) vorBox.appendChild(h('div', 'ab-klein', 'Gerade nichts Dringendes.'));
        for (const v of vor) {
          const z = h('div', 'gm-zeile');
          const t = h('div', 'gm-text'); t.appendChild(h('strong', null, v.titel)); t.appendChild(h('span', 'ab-klein', v.grund));
          z.appendChild(t);
          const k = knopf(z, v.art === 'temp' ? 'Löschen …' : 'Anwenden', 'secondary', v.art === 'temp' ? 'trash' : 'check', () => {
            if (v.art === 'autostart') tu(k, { aktion: 'autostart', id: v.id, an: false });
            else if (v.art === 'energieplan') tu(k, { aktion: 'energieplan', guid: v.guid });
            else tempAufraeumen(k);
          });
          vorBox.appendChild(z);
        }

        autoBox.replaceChildren();
        const rang = { verzichtbar: 0, unbekannt: 1, wichtig: 2 };
        const autos = (r.autostarts || []).slice().sort((x, y) => ((rang[x.einordnung] || 0) - (rang[y.einordnung] || 0))
          || String(x.name).localeCompare(String(y.name), 'de'));
        if (!autos.length) autoBox.appendChild(h('div', 'ab-klein', 'Keine Autostart-Einträge gefunden.'));
        for (const a of autos) {
          const z = h('div', 'gm-zeile' + (a.an ? '' : ' aus'));
          const t = h('div', 'gm-text');
          const kopf = h('div', 'gm-name'); kopf.appendChild(h('strong', null, a.name));
          kopf.appendChild(h('span', 'gm-tag gm-' + a.einordnung, EINORD[a.einordnung] || a.einordnung));
          if (!a.an) kopf.appendChild(h('span', 'gm-tag', 'aus'));
          t.appendChild(kopf);
          t.appendChild(h('span', 'ab-klein', a.grund + (a.alle_benutzer ? ' Gilt für alle Benutzer – braucht Administratorrechte.' : '')));
          if (a.befehl) { const bef = h('span', 'gm-befehl', a.befehl); bef.title = a.befehl; t.appendChild(bef); }
          z.appendChild(t);
          const k = knopf(z, a.an ? 'Ausschalten' : 'Einschalten', 'secondary', a.an ? 'power' : 'play', async () => {
            if (a.an && a.einordnung === 'wichtig') {
              const ja = await confirmDialog({
                icon: 'alert', title: '„' + a.name + '“ wirklich ausschalten?',
                body: 'Das sieht nach Sicherheit, Treiber oder Synchronisation aus – ohne Autostart fehlt es nach dem nächsten '
                  + 'Neustart vielleicht. Im Verlauf kannst du es wieder einschalten.',
                ok: 'Trotzdem ausschalten', cancel: 'Anlassen', cls: 'risk-moderate',
              });
              if (!ja) return;
            }
            tu(k, { aktion: 'autostart', id: a.id, an: !a.an });
          });
          autoBox.appendChild(z);
        }

        energieBox.replaceChildren();
        const e = r.energie || {}; const plaene = e.plaene || [];
        if (!plaene.length) energieBox.appendChild(h('div', 'ab-klein', 'Die Energiepläne lassen sich hier nicht lesen.'));
        for (const p of plaene) {
          const an = p.guid === e.aktiv;
          const b = h('button', 'gm-plan' + (an ? ' an' : '')); b.type = 'button';
          b.setAttribute('aria-pressed', String(an));
          b.appendChild(h('strong', null, p.name));
          b.appendChild(h('span', 'ab-klein', (an ? 'aktiv · ' : '') + (PLAN_ART[p.art] || '')));
          b.addEventListener('click', () => { if (!an) tu(b, { aktion: 'energieplan', guid: p.guid }); });
          energieBox.appendChild(b);
        }

        if (r.temp) {
          letzteTemp = r.temp.ok ? r.temp : null;
          tempInfo.textContent = !r.temp.ok ? (r.temp.error || '')
            : r.temp.anzahl ? r.temp.anzahl + ' alte Dateien, zusammen ' + groesse(r.temp.bytes) + '.' : 'Nichts Altes zum Aufräumen.';
          tempLoesch.hidden = !(r.temp.ok && r.temp.anzahl);
        }

        verlaufBox.replaceChildren();
        const ver = r.verlauf || [];
        if (!ver.length) verlaufBox.appendChild(h('div', 'ab-klein', 'Noch nichts geändert.'));
        for (const v of ver) {
          const z = h('div', 'gm-zeile');
          const t = h('div', 'gm-text'); t.appendChild(h('span', null, v.text));
          t.appendChild(h('span', 'ab-klein', zeit(v.zeit) + (v.rueckgaengig ? ' · rückgängig gemacht' : v.umkehrbar ? '' : ' · nicht umkehrbar')));
          z.appendChild(t);
          if (v.umkehrbar && !v.rueckgaengig) {
            const k = knopf(z, 'Rückgängig', 'secondary', 'history', () => tu(k, { aktion: 'rueckgaengig', id: v.id }));
          }
          verlaufBox.appendChild(z);
        }
      }
      async function laden() {
        const r = await getJson('/api/geraete');
        if (!r || !r.ok) { stand.textContent = 'Konnte den Stand nicht laden.'; return; }
        fuellen(r);
      }
      geraeteRef = laden;
      laden();
    }

    // Webcrawler (assistant/crawler_reiter.py): Crawl per Klick starten und LIVE mitschauen – auch, wenn Nova im Chat
    // crawlt. Die aktuelle Adresse "tippt" sich ein (Geister-Tippen). wcMerk liegt AUSSERHALB, damit ein Neuzeichnen
    // (neuer App-Stand) die Eingaben behält.
    let webcrawlerRef = null;
    const wcMerk = { ziele: '', fokus: '', modus: 'normal', anzahl: '', seiten: '' };
    function renderWebcrawler(body) {
      webcrawlerRef = null;
      const ruhig = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
      const kopfSek = sektion(body, 'Webcrawler');
      absatz(kopfSek, 'Der Crawler durchsucht Webseiten zu einem Thema, folgt Links mit mehreren parallelen Crawlern und '
        + 'sammelt die passenden Stellen in einem Dossier. Hier siehst du jede Seite in dem Moment, in dem er sie besucht – '
        + 'auch wenn ' + kiName() + ' im Chat für dich crawlt.');

      const startSek = sektion(body, 'Neuer Crawl');
      const zieleFeld = h('textarea', 'input wc-ziele'); zieleFeld.rows = 2; zieleFeld.maxLength = 2000;
      zieleFeld.placeholder = 'Adressen oder Suchbegriffe, durch Komma oder Zeilen getrennt – z. B. https://example.org, Solarförderung 2027';
      zieleFeld.value = wcMerk.ziele;
      zieleFeld.addEventListener('input', () => { wcMerk.ziele = zieleFeld.value; });
      startSek.appendChild(zieleFeld);
      const fokusFeld = h('input', 'input wc-fokus'); fokusFeld.type = 'text'; fokusFeld.maxLength = 300;
      fokusFeld.placeholder = 'Wonach soll er filtern? (optional) – z. B. Förderhöhe, Antragsfrist';
      fokusFeld.value = wcMerk.fokus;
      fokusFeld.addEventListener('input', () => { wcMerk.fokus = fokusFeld.value; });
      startSek.appendChild(fokusFeld);
      const optionen = h('div', 'wc-optionen'); startSek.appendChild(optionen);
      const modusL = h('label', 'wc-feld'); optionen.appendChild(modusL);
      modusL.appendChild(h('span', 'wc-feld-titel', 'Gründlichkeit'));
      const modusSel = h('select', 'input');
      for (const [wert, text] of [['normal', 'normal – beim Thema bleiben'], ['tief', 'tief – auch verwandten Links folgen']]) {
        const o = h('option', null, text); o.value = wert; modusSel.appendChild(o);
      }
      modusSel.value = wcMerk.modus;
      modusSel.addEventListener('change', () => { wcMerk.modus = modusSel.value; });
      modusL.appendChild(modusSel);
      function zahlFeld(titel, merkKey, max, hinweis) {
        const l = h('label', 'wc-feld'); optionen.appendChild(l);
        l.appendChild(h('span', 'wc-feld-titel', titel));
        const f = h('input', 'input wc-zahl'); f.type = 'number'; f.min = '1'; f.max = String(max); f.step = '1';
        f.placeholder = hinweis; f.value = wcMerk[merkKey];
        f.addEventListener('input', () => { wcMerk[merkKey] = f.value; });
        l.appendChild(f);
        return f;
      }
      const anzahlFeld = zahlFeld('Crawler parallel', 'anzahl', 30, 'auto');
      const seitenFeld = zahlFeld('Höchstens Seiten', 'seiten', 200, 'auto');
      const startZeile = h('div', 'wc-start'); startSek.appendChild(startZeile);
      const startKnopf = knopf(startZeile, 'Crawl starten', 'primary', 'search', () => starten());
      startZeile.appendChild(h('span', 'wc-klein', 'oder Strg + Enter'));
      for (const f of [zieleFeld, fokusFeld]) {
        f.addEventListener('keydown', (e) => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); starten(); } });
      }

      const liveSek = sektion(body, 'Live'); liveSek.hidden = true;
      const liveKopf = h('div', 'wc-livekopf'); liveSek.appendChild(liveKopf);
      const liveText = h('div', 'wc-livetext'); liveKopf.appendChild(liveText);
      const liveKnoepfe = h('div', 'wc-liveknoepfe'); liveKopf.appendChild(liveKnoepfe);
      const stoppKnopf = knopf(liveKnoepfe, 'Stopp', 'secondary', 'stop', async () => {
        stoppKnopf.disabled = true;
        const r = await post('/api/webcrawler', { aktion: 'stopp' });
        if (r && r.ok === false && r.error) { toast(r.error, 'error'); stoppKnopf.disabled = false; }
        else if (r && r.text) toast(r.text, 'ok');
      });
      const gebenKnopf = knopf(liveKnoepfe, 'An ' + kiName() + ' geben', 'primary', 'send', async () => {
        gebenKnopf.disabled = true;
        const r = await post('/api/webcrawler', { aktion: 'uebergeben' });
        if (r && r.ok === false) { toast(r.error || 'Das ging nicht.', 'error'); gebenKnopf.disabled = false; return; }
        if (r && r.text) toast(r.text, 'ok');
      });
      const zielZeile = h('div', 'wc-zielzeile'); liveSek.appendChild(zielZeile);
      const aktuellZeile = h('div', 'wc-aktuell'); liveSek.appendChild(aktuellZeile);
      aktuellZeile.appendChild(icon('globe'));
      const aktuellText = h('span', 'wc-tippen'); aktuellZeile.appendChild(aktuellText);
      const protokoll = h('ol', 'wc-protokoll'); liveSek.appendChild(protokoll);

      const fundSek = sektion(body, 'Funde'); fundSek.hidden = true;
      const fundListe = h('div', 'wc-funde'); fundSek.appendChild(fundListe);

      notiz(body, 'Der Crawler liest nur öffentlich erreichbare Seiten (kein Login) und nie Adressen in deinem Heimnetz. '
        + 'Das Dossier landet als Datei im Arbeitsordner. „An ' + kiName() + ' geben“ reicht es in den Chat – weil der Text '
        + 'von fremden Seiten stammt, fragt ' + kiName() + ' vor jeder Aktion, die daraus folgen würde, erst nach.');

      let lauf = null; let laeuft = false;
      // Geister-Tippen: die aktuelle Adresse erscheint Zeichen für Zeichen (bei "weniger Bewegung" sofort).
      let tippZiel = ''; let tippTimer = 0;
      function tippen(text) {
        tippZiel = String(text || '');
        clearInterval(tippTimer); tippTimer = 0;
        if (ruhig || !tippZiel) { aktuellText.textContent = tippZiel; return; }
        let i = 0; aktuellText.textContent = '';
        const schritt = Math.max(1, Math.ceil(tippZiel.length / 24));   // höchstens ~24 Takte je Adresse
        tippTimer = setInterval(() => {
          if (!aktuellText.isConnected) { clearInterval(tippTimer); return; }
          i = Math.min(tippZiel.length, i + schritt);
          aktuellText.textContent = tippZiel.slice(0, i);
          if (i >= tippZiel.length) { clearInterval(tippTimer); tippTimer = 0; }
        }, 16);
      }
      function sicherLink(url) {   // nur http(s) als Link – alles andere bleibt Text
        const u = String(url || '');
        if (!/^https?:\/\//i.test(u)) return h('span', 'wc-url', u);
        const a = h('a', 'wc-url', u); a.href = u; a.target = '_blank'; a.rel = 'noopener noreferrer';
        return a;
      }
      function protokollZeile(z) {
        const li = h('li', 'wc-zeile');
        li.appendChild(h('span', 'wc-tiefe', 'Ebene ' + ((Number(z.tiefe) || 0) + 1)));
        li.appendChild(sicherLink(z.url));
        protokoll.prepend(li);
        while (protokoll.childElementCount > 150) protokoll.lastElementChild.remove();
      }
      function fundKarte(f) {
        const k = h('div', 'wc-fund');
        const t = h('div', 'wc-fund-titel'); t.appendChild(sicherLink(f.url)); t.firstChild.textContent = f.titel || f.url;
        k.appendChild(t);
        k.appendChild(h('div', 'wc-fund-url', f.url || ''));
        for (const s of (f.snippets || [])) k.appendChild(h('div', 'wc-snippet', '„' + s + '“'));
        fundListe.prepend(k);
        while (fundListe.childElementCount > 100) fundListe.lastElementChild.remove();
        fundSek.hidden = false;
      }
      function kopfFuellen() {
        if (!lauf) { liveSek.hidden = true; return; }
        liveSek.hidden = false;
        const von = lauf.quelle === 'chat' ? kiName() + ' crawlt im Chat' : 'Dein Crawl';
        const ziel = (lauf.fokus ? '„' + lauf.fokus + '“' : '') + (lauf.ziele && lauf.ziele.length
          ? (lauf.fokus ? ' – ' : '') + lauf.ziele.length + (lauf.ziele.length === 1 ? ' Startseite' : ' Startseiten') : '');
        zielZeile.textContent = ziel;
        const zahl = (lauf.besucht || 0) + (lauf.max_seiten ? ' von höchstens ' + lauf.max_seiten : '') + ' Seiten · '
          + (lauf.funde || 0) + (lauf.funde === 1 ? ' Fund' : ' Funde');
        if (laeuft) {
          liveText.textContent = von + ' · Ebene ' + ((lauf.tiefe || 0) + 1) + ' · ' + zahl
            + (lauf.arbeiter ? ' · ' + lauf.arbeiter + ' Crawler' : '');
        } else if (lauf.fehler) {
          liveText.textContent = lauf.fehler;
        } else {
          liveText.textContent = (lauf.gestoppt ? 'Gestoppt' : 'Fertig') + ' · ' + zahl
            + (lauf.pfad ? ' · Dossier: ' + lauf.pfad : '');
        }
        liveSek.classList.toggle('wc-laeuft', laeuft);
        stoppKnopf.hidden = !laeuft; stoppKnopf.disabled = false;
        aktuellZeile.hidden = !laeuft;
        if (!laeuft) tippen('');
        startKnopf.disabled = laeuft;
      }
      function fuellen(r) {
        lauf = r.lauf || null; laeuft = !!r.laeuft;
        protokoll.replaceChildren(); fundListe.replaceChildren(); fundSek.hidden = true;
        for (const z of (r.protokoll || [])) protokollZeile(z);
        for (const f of (r.funde || [])) fundKarte(f);
        gebenKnopf.hidden = !r.uebergabe; gebenKnopf.disabled = false;
        if (laeuft && lauf && lauf.aktuell) tippen(lauf.aktuell);
        kopfFuellen();
      }
      async function laden() {
        const r = await getJson('/api/webcrawler');
        if (!r || !r.ok) { liveSek.hidden = false; liveText.textContent = 'Konnte den Webcrawler nicht laden.'; return; }
        fuellen(r);
      }
      async function starten() {
        if (laeuft) return;
        if (!zieleFeld.value.trim()) { zieleFeld.focus(); toast('Gib mindestens ein Ziel an – eine Adresse oder einen Suchbegriff.', 'error'); return; }
        startKnopf.disabled = true;
        const r = await post('/api/webcrawler', { aktion: 'start', ziele: zieleFeld.value, fokus: fokusFeld.value,
          modus: modusSel.value, anzahl: Number(anzahlFeld.value) || 0, max_seiten: Number(seitenFeld.value) || 0 });
        if (r && r.ok === false) { toast(r.error || 'Der Crawl ging nicht.', 'error'); startKnopf.disabled = laeuft; return; }
        laden();
      }
      webcrawlerRef = (ev) => {
        if (!ev || ev.typ === 'start' || ev.typ === 'ende' || !lauf || ev.lauf !== lauf.id) {
          if (ev && ev.typ === 'start' && ev.lauf_daten) {   // neuer Lauf: Ansicht leeren, dann live füllen
            fuellen({ lauf: ev.lauf_daten, laeuft: true, protokoll: [], funde: [], uebergabe: false });
            return;
          }
          laden(); return;
        }
        if (ev.typ === 'ebene') { lauf.tiefe = ev.tiefe; kopfFuellen(); return; }
        if (ev.typ === 'besuch' && ev.zeile) {
          lauf.besucht = ev.besucht; lauf.aktuell = ev.zeile.url;
          protokollZeile(ev.zeile); tippen(ev.zeile.url); kopfFuellen(); return;
        }
        if (ev.typ === 'fund' && ev.fund) { lauf.funde = ev.funde; fundKarte(ev.fund); kopfFuellen(); }
      };
      laden();
    }

    // Entwickler-Team (assistant/entwicklerteam.py + ecc.py): Experten-Rollen als Team – alles nur per Klick.
    // etMerk liegt AUSSERHALB, damit ein Neuzeichnen (neuer App-Stand) Entwurf, Auswahl und offene Ergebnisse behält.
    let entwicklerteamRef = null;
    const etMerk = { aufgabe: '', teile: 0, werkzeuge: 'aus', auswahl: new Set(), offen: new Set(), suche: '', lauf: null,
      durchlaeufe: 1, ersatz: true, direktorin: false, apps: false, appsSichtbar: true };
    function renderEntwicklerteam(body) {
      entwicklerteamRef = null;
      const PHASE = { 1: 'Planen', 2: 'Umsetzen', 3: 'Prüfen' };
      const STATUS = { wartet: 'wartet', arbeitet: 'arbeitet …', fertig: 'fertig', fehler: 'Fehler', uebersprungen: 'übersprungen' };
      const MODELL = { opus: 'denkt gründlich', haiku: 'schnell' };

      const kopfSek = sektion(body, 'Entwickler-Team');
      absatz(kopfSek, 'Für Programmier-Aufgaben stellt Nova aus 72 Experten-Rollen ein Team zusammen – Planer, Architekt, '
        + 'Code- und Sicherheits-Prüfer, Test-Helfer, Spezialisten für Python, TypeScript, Rust, Go … '
        + 'Erst wird geplant, dann nach dem Plan umgesetzt, dann prüfen die Prüfer alles.');
      const kopf = h('div', 'et-kopf'); kopfSek.appendChild(kopf);
      const info = h('div', 'et-info'); kopfSek.appendChild(info);

      const rollenSek = sektion(body, 'Experten-Rollen');
      const rollenBox = h('div', 'et-rollen'); rollenSek.appendChild(rollenBox);

      const startSek = sektion(body, 'Aufgabe fürs Team'); startSek.hidden = true;
      const ta = h('textarea', 'input et-aufgabe'); ta.rows = 5; ta.maxLength = 20000;
      ta.placeholder = 'Was soll das Team bauen oder prüfen? Zum Beispiel: „Schreibe ein Python-Modul, das die Stärke '
        + 'von Passwörtern bewertet – mit Tests.“';
      ta.value = etMerk.aufgabe;
      ta.addEventListener('input', () => { etMerk.aufgabe = ta.value; });
      ta.addEventListener('keydown', (e) => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); starten(); } });
      startSek.appendChild(ta);
      const optionen = h('div', 'et-optionen'); startSek.appendChild(optionen);
      const groesseL = h('label', 'et-feld'); optionen.appendChild(groesseL);
      groesseL.appendChild(h('span', 'et-feld-titel', 'Teamgröße'));
      const groesse = h('input', 'input et-zahl'); groesse.type = 'number'; groesse.min = '1'; groesse.max = '60'; groesse.step = '1';
      groesse.addEventListener('input', () => { etMerk.teile = Number(groesse.value) || 0; });
      groesseL.appendChild(groesse);
      groesseL.appendChild(h('span', 'et-klein', 'Aufgaben (Standard 8, bis 60)'));
      const wzL = h('label', 'et-feld'); optionen.appendChild(wzL);
      wzL.appendChild(h('span', 'et-feld-titel', 'Das Team darf'));
      const wzSel = h('select', 'input et-wahl');
      for (const [wert, text] of [['aus', 'nur Text schreiben (sicher)'], ['lesen', 'zusätzlich Dateien lesen'],
        ['voll', 'Dateien schreiben – mit Erlaubnis (Rückfragen)'],
        ['frei', 'Dateien schreiben – ohne Nachfrage (AFK-Regeln)']]) {
        const o = h('option', null, text); o.value = wert; wzSel.appendChild(o);
      }
      wzSel.value = etMerk.werkzeuge;
      const wzHinweis = h('span', 'et-klein', '');
      const wzHinweisSetzen = () => {
        wzHinweis.textContent = wzSel.value === 'frei'
          ? 'Ohne Rückfragen, aber nach den AFK-Regeln: nur neue Dateien im Arbeitsordner, nichts überschreiben oder löschen.'
          : '';
      };
      wzSel.addEventListener('change', () => { etMerk.werkzeuge = wzSel.value; wzHinweisSetzen(); });
      wzL.appendChild(wzSel);
      wzL.appendChild(wzHinweis); wzHinweisSetzen();
      const dlL = h('label', 'et-feld'); optionen.appendChild(dlL);
      dlL.appendChild(h('span', 'et-feld-titel', 'Durchläufe beim Planen'));
      const dlSel = h('select', 'input et-wahl');
      for (const [wert, text] of [[1, '1 – ein Durchlauf'], [2, '2 – zweiter Blickwinkel (kritisch)'],
        [3, '3 – plus Nutzer & Praxis'], [4, '4 – plus Alternativen'], [5, '5 – so gründlich wie möglich']]) {
        const o = h('option', null, text); o.value = String(wert); dlSel.appendChild(o);
      }
      dlSel.value = String(etMerk.durchlaeufe);
      dlSel.addEventListener('change', () => { etMerk.durchlaeufe = Number(dlSel.value) || 1; });
      dlL.appendChild(dlSel);
      dlL.appendChild(h('span', 'et-klein', 'Planer & Architekt arbeiten mehrmals – jedes Mal aus einem anderen Blickwinkel und tiefer.'));
      const schalter = h('div', 'et-schalter'); optionen.appendChild(schalter);
      function hakenFeld(titel, text, schluessel) {
        const lab = h('label', 'et-haken');
        const cb = h('input'); cb.type = 'checkbox'; cb.checked = !!etMerk[schluessel];
        cb.addEventListener('change', () => { etMerk[schluessel] = cb.checked; });
        lab.appendChild(cb);
        const t = h('span'); t.appendChild(h('strong', null, titel)); t.appendChild(document.createTextNode(' – ' + text));
        lab.appendChild(t);
        schalter.appendChild(lab);
      }
      hakenFeld('Ersatz-KI', 'geht ein Gehirn nicht (Fehler, Limit, keine Antwort), übernimmt das nächstbeste passende', 'ersatz');
      hakenFeld('Ober-Direktorin', 'eine zweite Nova prüft nach jeder Phase und gibt Anweisungen (kostet etwas mehr)', 'direktorin');
      hakenFeld('KI-Apps mitarbeiten lassen', 'erlaubte Apps vom PC (z. B. Claude, OpenCode, Codex) übernehmen Teilaufgaben – '
        + 'jede in einem eigenen, leeren Ordner', 'apps');
      hakenFeld('Live zusehen', 'jede mitarbeitende App zeigt ihre Arbeit in einem eigenen Fenster, alle gleich groß nebeneinander',
        'appsSichtbar');

      // ---- KI-Apps auf diesem PC: suchen (nur mit Klick), erlauben (Haken), nebeneinander öffnen ----
      const appsSek = sektion(body, 'KI-Apps auf diesem PC'); appsSek.hidden = true;
      absatz(appsSek, 'Nova kann andere KI-Apps auf deinem PC mitarbeiten lassen. Sie sucht nur, wenn du es willst, und '
        + 'öffnet und benutzt nur die Apps, die du hier anhakst. Apps mit Kommandozeilen-Modus arbeiten selbstständig mit; '
        + 'andere öffnet Nova als Fenster. Novas eigene Schlüssel bekommen die Apps nie.');
      const appsListe = h('div', 'et-apps'); appsSek.appendChild(appsListe);
      const appsKnoepfe = h('div', 'et-erg-knoepfe'); appsSek.appendChild(appsKnoepfe);
      const appsMeldung = h('div', 'et-klein'); appsSek.appendChild(appsMeldung);
      async function appsTu(btn, payload, text) {
        if (btn) btn.disabled = true;
        appsMeldung.textContent = text || '';
        const r = await post('/api/entwicklerteam', payload);
        if (btn && btn.isConnected) btn.disabled = false;
        if (r && r.ok) {
          if (r.ki_apps && z) { z.ki_apps = r.ki_apps; appsFuellen(); }
          const g = r.geoeffnet;
          appsMeldung.textContent = g ? 'Geöffnet: ' + ((g.geoeffnet || []).join(', ') || '–') + ' · nebeneinander: ' + (g.angeordnet || 0)
            + ((g.ohne_fenster || []).length ? ' · noch kein Fenster: ' + g.ohne_fenster.join(', ') : '')
            + ((g.fehler || []).length ? ' · ' + g.fehler.join('; ') : '') : '';
        } else appsMeldung.textContent = (r && r.error) || 'Ging nicht.';
        return r;
      }
      function appsFuellen() {
        appsSek.hidden = !(z && z.freigeschaltet);
        if (appsSek.hidden) return;
        const ka = z.ki_apps || { apps: [], gescannt: 0 };
        appsListe.replaceChildren(); appsKnoepfe.replaceChildren();
        if (!ka.gescannt) {
          appsListe.appendChild(h('div', 'et-leer', 'Noch nicht gesucht.'));
        } else if (!(ka.apps || []).length) {
          appsListe.appendChild(h('div', 'et-leer', 'Keine KI-Apps gefunden.'));
        }
        for (const a of ka.apps || []) {
          const lab = h('label', 'et-haken et-app');
          const cb = h('input'); cb.type = 'checkbox'; cb.checked = !!a.erlaubt; cb.dataset.id = a.id;
          cb.addEventListener('change', () => {
            const ids = [...appsListe.querySelectorAll('input[type=checkbox]')].filter((x) => x.checked).map((x) => x.dataset.id);
            appsTu(null, { aktion: 'apps_erlauben', ids });
          });
          lab.appendChild(cb);
          const t = h('span'); t.appendChild(h('strong', null, a.name));
          t.appendChild(h('span', 'et-chip', a.kopflos ? 'arbeitet selbstständig mit' : 'als Fenster'));
          if (a.vermutet) t.appendChild(h('span', 'et-chip', 'vermutlich KI'));
          lab.appendChild(t);
          appsListe.appendChild(lab);
        }
        knopf(appsKnoepfe, ka.gescannt ? 'Neu suchen' : 'Nach KI-Apps suchen', ka.gescannt ? 'secondary' : 'primary', 'search',
          (ev) => appsTu(ev.currentTarget, { aktion: 'apps_suchen' }, 'Suche …'));
        if ((ka.apps || []).some((a) => a.erlaubt)) {
          knopf(appsKnoepfe, 'Erlaubte nebeneinander öffnen', 'secondary', 'play',
            (ev) => appsTu(ev.currentTarget, { aktion: 'apps_oeffnen' }, 'Öffne die Apps …'));
        }
      }
      const auswahlZeile = h('div', 'et-auswahl'); startSek.appendChild(auswahlZeile);
      const startZeile = h('div', 'et-start'); startSek.appendChild(startZeile);
      const startKnopf = knopf(startZeile, 'Team starten', 'primary', 'play', () => starten());
      startZeile.appendChild(h('span', 'et-klein', 'oder Strg + Enter'));

      const laufSek = sektion(body, 'Team bei der Arbeit'); laufSek.hidden = true;
      const laufKopf = h('div', 'et-laufkopf'); laufSek.appendChild(laufKopf);
      const laufText = h('div', 'et-lauftext'); laufKopf.appendChild(laufText);
      const laufKnoepfe = h('div', 'et-laufknoepfe'); laufKopf.appendChild(laufKnoepfe);
      const laufAufgabe = h('div', 'et-laufaufgabe'); laufSek.appendChild(laufAufgabe);
      const laufHinweis = h('div', 'et-hinweis'); laufSek.appendChild(laufHinweis);
      const phasenBox = h('div', 'et-phasen'); laufSek.appendChild(phasenBox);

      const ergSek = sektion(body, 'Ergebnis'); ergSek.hidden = true;
      const ergBox = h('div', 'et-ergebnis'); ergSek.appendChild(ergBox);

      const katSek = sektion(body, ''); katSek.hidden = true;
      const kat = h('details', 'et-katalog'); katSek.appendChild(kat);
      const katSum = h('summary', null, 'Alle Rollen ansehen – und auf Wunsch selbst auswählen'); kat.appendChild(katSum);
      const suche = h('input', 'input et-suche'); suche.type = 'search'; suche.value = etMerk.suche;
      suche.placeholder = 'Rolle suchen, z. B. python, security, test …';
      suche.addEventListener('input', () => { etMerk.suche = suche.value; katalogFiltern(); });
      kat.appendChild(suche);
      const katZahl = h('div', 'et-klein'); kat.appendChild(katZahl);
      const katListe = h('div', 'et-katliste'); kat.appendChild(katListe);

      notiz(body, 'Die Rollen stammen aus dem freien Projekt ECC (github.com/affaan-m/ECC, MIT-Lizenz) und sind englisch – '
        + 'das Team antwortet trotzdem in deiner Sprache. Nova lädt genau eine geprüfte Fassung, eine veränderte Datei wird '
        + 'verworfen. Die Rollen ändern nichts an Novas Regeln: Dateien schreibt das Team nur bei „selbst umsetzen“, '
        + 'nacheinander und mit den üblichen Rückfragen. Jeder Lauf kostet Anfragen bei allen beteiligten Gehirnen.');

      let z = null;
      let laeuft = false;
      const texte = new Map();     // nr -> Ergebnistext (kommt einzeln per Ereignis)
      const karten = new Map();    // nr -> { el, sig }
      let planSig = null;
      let uhrTimer = null;
      const zahl = (n) => Number(n || 0).toLocaleString('de-DE');
      function dauer(s) {
        s = Math.max(0, Math.round(Number(s) || 0));
        const hh = Math.floor(s / 3600), mm = Math.floor((s % 3600) / 60), ss = s % 60;
        return (hh ? hh + ':' + String(mm).padStart(2, '0') : mm) + ':' + String(ss).padStart(2, '0');
      }
      // Zweistufig: erster Klick fragt nach, zweiter (innerhalb von 4 s) führt aus.
      function zweiKlick(parent, label, frage, cls, ic, los) {
        const b = knopf(parent, label, cls, ic, () => {
          if (!b.dataset.sicher) {
            b.dataset.sicher = '1'; b.lastChild.textContent = frage;
            setTimeout(() => { if (b.isConnected && b.dataset.sicher) { delete b.dataset.sicher; b.lastChild.textContent = label; } }, 4000);
            return;
          }
          los(b);
        });
        return b;
      }

      function kopfFuellen() {
        kopf.replaceChildren();
        if (!z.freigeschaltet) {
          statusPille(kopf, false, '', 'Ab Premium Max');
          info.textContent = 'Das Entwickler-Team gehört zu Premium Max (und Allrounder). Damit stellt Nova für '
            + 'Programmier-Aufgaben selbst ein Experten-Team zusammen.';
          return;
        }
        statusPille(kopf, laeuft, 'Team arbeitet …', 'Bereit');
        const g = (z.gehirne || []).map((x) => x.label);
        info.textContent = !g.length ? 'Kein Gehirn eingerichtet – zuerst unter „Gehirn“ einen Schlüssel hinterlegen.'
          : 'Gehirne im Team: ' + g.join(', ') + (g.length === 1 ? ' – mit einem zweiten Schlüssel (z. B. Claude oder '
            + 'Gemini) arbeiten die Rollen auf mehreren Gehirnen gleichzeitig.' : ' – jede Aufgabe geht ans dafür stärkste.');
      }

      function rollenFuellen() {
        rollenSek.hidden = !z.freigeschaltet;
        rollenBox.replaceChildren();
        if (!z.freigeschaltet) return;
        const inst = z.installation || {};
        const kn = h('div', 'et-r-knoepfe');
        if (z.geladen) {
          const st = z.stand || {};
          const zeile = h('div', 'et-r-zeile'); rollenBox.appendChild(zeile);
          zeile.appendChild(h('span', 'et-chip ok', zahl(st.anzahl || (z.rollen || []).length) + ' Rollen geladen'));
          zeile.appendChild(h('span', 'et-klein', 'feste, geprüfte Fassung ' + String(st.commit || '').slice(0, 7)
            + (st.geladen ? ' · geladen am ' + new Date(st.geladen * 1000).toLocaleDateString('de-DE') : '')));
          rollenBox.appendChild(kn);
          zweiKlick(kn, 'Rollen entfernen', 'Wirklich entfernen?', 'secondary small', 'trash',
            (b) => tu(b, { aktion: 'entfernen' })).disabled = laeuft;
          if (z.lizenz) {
            const d = h('details', 'et-lizenz'); d.appendChild(h('summary', null, 'Lizenz der Rollen (MIT)'));
            d.appendChild(h('pre', null, z.lizenz)); rollenBox.appendChild(d);
          }
        } else {
          absatz(rollenBox, 'Die Rollen sind noch nicht auf deinem PC. Nova lädt sie einmalig von GitHub (ca. 480 KB, '
            + 'MIT-Lizenz) und prüft jede Datei, bevor sie benutzt wird.');
          rollenBox.appendChild(kn);
          knopf(kn, inst.laeuft ? 'Lädt …' : 'Rollen laden', 'primary', 'download',
            (ev) => tu(ev.currentTarget, { aktion: 'installieren' })).disabled = !!inst.laeuft;
        }
        const meldung = inst.fehler || inst.text;
        if (meldung) rollenBox.appendChild(h('div', 'et-r-meldung' + (inst.fehler ? ' fehler' : ''), meldung));
      }

      function formFuellen() {
        startSek.hidden = !(z.freigeschaltet && z.geladen);
        if (startSek.hidden) return;
        if (document.activeElement !== groesse) groesse.value = String(etMerk.teile || z.standard_teile || 8);
        startKnopf.disabled = laeuft || !(z.gehirne || []).length;
        const namen = new Set((z.rollen || []).map((r) => r.name));
        for (const n of [...etMerk.auswahl]) if (!namen.has(n)) etMerk.auswahl.delete(n);
        auswahlZeile.replaceChildren();
        const n = etMerk.auswahl.size;
        auswahlZeile.appendChild(h('span', null, n
          ? 'Rollen: ' + n + ' selbst ausgewählt – nur aus diesen stellt Nova das Team zusammen.'
          : 'Rollen: Nova wählt passend aus allen ' + zahl(namen.size) + '.'));
        if (n) {
          knopf(auswahlZeile, 'Auswahl leeren', 'secondary small', null, () => {
            etMerk.auswahl.clear(); formFuellen(); katalogFuellen();
          });
        } else {
          knopf(auswahlZeile, 'Selbst auswählen', 'secondary small', null, () => {
            kat.open = true; kat.scrollIntoView({ block: 'start', behavior: 'smooth' }); suche.focus();
          });
        }
      }

      function katalogFuellen() {
        katSek.hidden = !(z.freigeschaltet && z.geladen);
        katListe.replaceChildren();
        if (katSek.hidden) return;
        for (const r of z.rollen || []) {
          const zeile = h('label', 'et-rolle');
          const cb = h('input'); cb.type = 'checkbox'; cb.checked = etMerk.auswahl.has(r.name);
          cb.addEventListener('change', () => {
            if (cb.checked) etMerk.auswahl.add(r.name); else etMerk.auswahl.delete(r.name);
            formFuellen();
          });
          zeile.appendChild(cb);
          const txt = h('span', 'et-r-txt'); zeile.appendChild(txt);
          const rk = h('span', 'et-r-kopf'); txt.appendChild(rk);
          rk.appendChild(h('b', null, r.name));
          if (MODELL[r.modell]) rk.appendChild(h('span', 'et-chip', MODELL[r.modell]));
          if (r.nur_lesen) rk.appendChild(h('span', 'et-chip', 'liest nur'));
          txt.appendChild(h('span', 'et-r-beschr', r.beschreibung || ''));
          zeile.dataset.such = (r.name + ' ' + (r.beschreibung || '')).toLowerCase();
          katListe.appendChild(zeile);
        }
        katalogFiltern();
      }
      function katalogFiltern() {
        const q = etMerk.suche.trim().toLowerCase();
        let n = 0;
        for (const zeile of katListe.children) {
          const an = !q || zeile.dataset.such.includes(q);
          zeile.hidden = !an; if (an) n++;
        }
        katZahl.textContent = q ? n + ' von ' + katListe.children.length + ' Rollen' : katListe.children.length + ' Rollen';
      }

      function karte(t) {
        const k = h('div', 'et-karte et-' + t.status);
        const kk = h('div', 'et-k-kopf'); k.appendChild(kk);
        kk.appendChild(h('span', 'et-chip et-s-' + t.status, STATUS[t.status] || t.status));
        kk.appendChild(h('span', 'et-k-rolle', t.rolle || 'Umsetzung'));
        kk.appendChild(h('span', 'et-k-gehirn', t.label || t.gehirn || ''));
        if (t.durchlauf) kk.appendChild(h('span', 'et-chip', 'Durchlauf ' + t.durchlauf));
        if (t.sekunden != null) kk.appendChild(h('span', 'et-k-zeit', dauer(t.sekunden)));
        const a = h('div', 'et-k-auftrag', t.auftrag || ''); a.title = t.auftrag || ''; k.appendChild(a);
        if (t.ersatz) k.appendChild(h('div', 'et-k-ersatz', t.ersatz));
        if (t.fehler) k.appendChild(h('div', 'et-k-fehler', t.fehler));
        const text = texte.get(t.nr);
        if (text) {
          const d = h('details', 'et-k-text'); d.open = etMerk.offen.has(t.nr);
          d.appendChild(h('summary', null, 'Ergebnis ansehen (' + zahl(text.length) + ' Zeichen)'));
          const inhalt = h('div', 'md et-md');
          const zeigen = () => { if (!inhalt.dataset.da) { inhalt.innerHTML = renderMarkdown(text); inhalt.dataset.da = '1'; } };  // escaped
          if (d.open) zeigen();
          d.addEventListener('toggle', () => {
            if (d.open) { etMerk.offen.add(t.nr); zeigen(); } else etMerk.offen.delete(t.nr);
          });
          d.appendChild(inhalt);
          const kn = h('div', 'et-k-knoepfe'); d.appendChild(kn);
          knopf(kn, 'Kopieren', 'secondary small', 'copy', (ev) => copyText(text, ev.currentTarget));
          k.appendChild(d);
        }
        return k;
      }

      function laufTextSetzen(l) {
        const teile = l.teilaufgaben || [];
        const fertig = teile.filter((t) => t.status === 'fertig' || t.status === 'fehler').length;
        const phasen = Math.max(1, ...teile.map((t) => t.phase || 1));
        const vergangen = l.dauer != null ? l.dauer : (Date.now() / 1000 - (l.start || 0));
        let t;
        if (l.status === 'aufteilen') t = 'Das Team wird zusammengestellt …';
        else if (l.status === 'arbeitet') t = 'Phase ' + (l.phase || 1) + ' von ' + phasen + ' (' + (PHASE[l.phase || 1] || '') + ') – '
          + fertig + ' von ' + teile.length + ' Aufgaben fertig';
        else if (l.status === 'stoppt') t = 'Wird gestoppt – laufende Rollen machen ihren Schritt noch fertig …';
        else if (l.status === 'fertig') t = 'Fertig – ' + fertig + ' von ' + teile.length + ' Aufgaben erledigt';
        else if (l.status === 'abgebrochen') t = 'Gestoppt – ' + fertig + ' von ' + teile.length + ' Aufgaben erledigt';
        else t = 'Ausgefallen';
        laufText.replaceChildren(h('span', 'et-l-status', t), h('span', 'et-l-zeit', dauer(vergangen)));
      }
      function uhrStellen() {
        if (uhrTimer) { clearInterval(uhrTimer); uhrTimer = null; }
        if (!laeuft) return;
        uhrTimer = setInterval(() => {
          if (!body.isConnected || !laeuft) { clearInterval(uhrTimer); uhrTimer = null; return; }
          if (z && z.lauf) laufTextSetzen(z.lauf);
        }, 1000);
      }

      function laufFuellen() {
        const l = z.lauf;
        if (!l || !z.freigeschaltet) { laufSek.hidden = true; ergSek.hidden = true; return; }
        if (etMerk.lauf !== l.id) { etMerk.lauf = l.id; etMerk.offen.clear(); texte.clear(); }
        laufSek.hidden = false;
        laufAufgabe.textContent = l.aufgabe || '';
        laufHinweis.textContent = l.hinweis || ''; laufHinweis.hidden = !l.hinweis;
        laufKnoepfe.replaceChildren();
        if (laeuft) {
          knopf(laufKnoepfe, l.status === 'stoppt' ? 'Wird gestoppt …' : 'Stoppen', 'secondary small', 'x',
            (ev) => tu(ev.currentTarget, { aktion: 'stopp' })).disabled = l.status === 'stoppt';
        }
        laufTextSetzen(l);
        uhrStellen();
        const teile = l.teilaufgaben || [];
        const sig = l.id + '#' + teile.map((t) => t.nr + ':' + t.phase).join(',');
        if (sig !== planSig) {
          planSig = sig; phasenBox.replaceChildren(); karten.clear();
          if (!teile.length) phasenBox.appendChild(h('div', 'et-leer', laeuft ? 'Der Lead verteilt gerade die Aufgaben auf die Rollen …' : 'Keine Aufgaben.'));
          for (const p of [...new Set(teile.map((t) => t.phase || 1))].sort((a, b) => a - b)) {
            const box = h('div', 'et-phase'); box.dataset.phase = String(p);
            box.appendChild(h('div', 'et-phase-titel', 'Phase ' + p + ' · ' + (PHASE[p] || '')));
            const liste = h('div', 'et-karten'); box.appendChild(liste);
            for (const t of teile.filter((x) => (x.phase || 1) === p)) {
              const platz = h('div'); liste.appendChild(platz); karten.set(t.nr, { el: platz, sig: '' });
            }
            phasenBox.appendChild(box);
          }
        }
        for (const t of teile) {
          if (t.text) texte.set(t.nr, t.text);
          const e = karten.get(t.nr); if (!e) continue;
          const s = t.status + '|' + (t.sekunden == null ? '' : t.sekunden) + '|' + (texte.has(t.nr) ? 1 : 0) + '|' + (t.fehler || '')
            + '|' + (t.durchlauf || '') + '|' + (t.ersatz || '') + '|' + (t.label || '');
          if (s === e.sig) continue;
          const neu = karte(t); e.el.replaceWith(neu); e.el = neu; e.sig = s;
        }
        for (const box of phasenBox.querySelectorAll('.et-phase')) {
          box.classList.toggle('aktiv', laeuft && Number(box.dataset.phase) === (l.phase || 1));
        }
        direktionFuellen(l);
        ergebnisFuellen(l);
      }

      // Ober-Direktorin: ihre Urteile je Phase als Karten unter der jeweiligen Phase (bzw. am Ende)
      function direktionFuellen(l) {
        for (const alt of phasenBox.querySelectorAll('.et-direktion')) alt.remove();
        const liste = l.direktion || [];
        for (const d of liste) {
          const k = h('div', 'et-direktion');
          k.appendChild(h('div', 'et-direktion-titel', 'Ober-Direktorin (' + (d.gehirn || '') + ') – '
            + (d.ende ? 'Abschluss-Urteil' : 'nach Phase ' + d.phase)));
          const inhalt = h('div', 'md et-md'); inhalt.innerHTML = renderMarkdown(d.text || '');  // escaped
          k.appendChild(inhalt);
          const box = phasenBox.querySelector('.et-phase[data-phase="' + d.phase + '"]');
          if (box && !d.ende) box.appendChild(k); else phasenBox.appendChild(k);
        }
        if (laeuft && l.direktion_laeuft) {
          phasenBox.appendChild(h('div', 'et-direktion et-direktion-laeuft', 'Die Ober-Direktorin (' + l.direktion_laeuft + ') prüft gerade …'));
        }
      }

      function ergebnisFuellen(l) {
        ergBox.replaceChildren();
        if (l.status === 'fehler') {
          ergSek.hidden = false; ergBox.appendChild(h('div', 'et-k-fehler', l.fehler || 'Das Team ist ausgefallen.')); return;
        }
        const da = !laeuft && (l.status === 'fertig' || l.status === 'abgebrochen') && !!l.bericht;
        ergSek.hidden = !da;
        if (!da) return;
        absatz(ergBox, 'Nova führt die Teilergebnisse zu einem Ganzen zusammen, arbeitet die Hinweise der Prüfer ein und '
          + 'setzt es auf deinen Wunsch um.');
        const kn = h('div', 'et-erg-knoepfe'); ergBox.appendChild(kn);
        knopf(kn, 'An Nova übergeben', 'primary', 'send', async (ev) => {
          const r = await tu(ev.currentTarget, { aktion: 'uebergeben' });
          if (r && r.ok) close();
        });
        knopf(kn, 'Bericht kopieren', 'secondary', 'copy', (ev) => copyText(l.bericht, ev.currentTarget));
        if (l.datei) {
          const d = h('div', 'et-datei'); d.appendChild(document.createTextNode('Bericht gespeichert: '));
          d.appendChild(h('code', null, l.datei)); ergBox.appendChild(d);
        }
      }

      function fuellen(mitKatalog) {
        kopfFuellen(); rollenFuellen(); formFuellen(); appsFuellen(); laufFuellen();
        if (mitKatalog) katalogFuellen();
      }
      async function laden() {
        const r = await getJson('/api/entwicklerteam');
        if (!body.isConnected) return;
        if (!r || !r.ok) { kopf.replaceChildren(); info.textContent = 'Konnte das Entwickler-Team nicht laden.'; return; }
        z = r; laeuft = !!r.laeuft;
        fuellen(true);
      }
      async function aktion(payload) {
        const r = await post('/api/entwicklerteam', payload);
        if (r && r.ok === false && r.error) toast(r.error, 'error');
        else if (r && r.text) toast(r.text, 'ok');
        if (r && r.ok !== false && payload.aktion !== 'uebergeben' && body.isConnected) laden();
        return r;
      }
      async function tu(btn, payload) {
        if (btn) btn.disabled = true;
        const r = await aktion(payload);
        if (btn && btn.isConnected) btn.disabled = false;
        return r;
      }
      async function starten() {
        const aufgabe = ta.value.trim();
        if (!aufgabe) { ta.focus(); return; }
        if (laeuft || startKnopf.disabled) return;
        const teile = Math.max(1, Math.min(60, Math.round(Number(groesse.value) || 8)));
        startKnopf.disabled = true;
        const r = await aktion({ aktion: 'start', aufgabe, teilaufgaben: teile, werkzeuge: wzSel.value, rollen: [...etMerk.auswahl],
          durchlaeufe: etMerk.durchlaeufe, ersatz: etMerk.ersatz, direktorin: etMerk.direktorin,
          apps: etMerk.apps, apps_sichtbar: etMerk.appsSichtbar });
        if (!(r && r.ok) && startKnopf.isConnected) startKnopf.disabled = false;
        else if (laufSek.isConnected) laufSek.scrollIntoView({ block: 'start', behavior: 'smooth' });
      }

      entwicklerteamRef = (ev) => {
        if (!ev) { laden(); return; }
        if (!z || ev.neu_laden || ev.ende) { laden(); return; }
        laeuft = !!ev.laeuft; z.laeuft = laeuft;
        if (ev.installation) z.installation = ev.installation;
        if (ev.teil && ev.teil.text) texte.set(ev.teil.nr, ev.teil.text);
        if (ev.lauf) z.lauf = ev.lauf;
        fuellen(false);
      };
      laden();
    }

    // Blanke KI: oeffnet ein EIGENES Programmfenster (siehe Seitenleisten-Knopf #sb-blank unten),
    // nicht als Seitenreiter. Eigene, schlanke Seite /blank mit eigenem Modell/Schlüssel.

    // Strata-Hintergrunddienst: lokale KI-Engine mit Leistungs-Profil (aus/minimal/auto/maximal).
    function renderStrata(body) {
      const s = sektion(body, 'Strata – lokale KI-Engine');
      absatz(s, 'Strata lässt große Modelle lokal auf deinem PC laufen (kostenlos, kein Schlüssel). Das '
        + 'Leistungs-Profil bestimmt, wie viel von deiner Hardware Nova dafür nutzt – vom schonenden '
        + 'Hintergrund bis zur vollen Leistung.');
      const box = h('div', 'str-box'); box.textContent = 'Lade …'; s.appendChild(box);
      const P_TEXT = { aus: 'Aus', minimal: 'Minimal (schont PC)', auto: 'Auto (empfohlen)', maximal: 'Maximal (volle Leistung)' };
      async function laden(z) {
        const r = z || await getJson('/api/strata');
        box.replaceChildren();
        if (!r || !r.ok) { box.textContent = 'Konnte den Stand nicht laden.'; return; }
        const hw = r.hardware || {};
        const hwl = h('div', 'str-hw');
        hwl.appendChild(h('div', 'str-zeile', 'Grafikkarte: ' + (hw.gpu || 'unbekannt') + (hw.vram_gb ? ' (' + hw.vram_gb + ' GB)' : '')));
        hwl.appendChild(h('div', 'str-zeile', 'Arbeitsspeicher: ' + (hw.ram_gb ? hw.ram_gb + ' GB' : 'unbekannt') + ' · Kerne: ' + (hw.kerne || '?')));
        box.appendChild(hwl);
        knopf(box, 'Neu messen', 'secondary', 'activity', async () => { laden(await post('/api/strata', { aktion: 'neu_messen' })); });
        box.appendChild(h('div', 'str-label', 'Leistungs-Profil'));
        const pr = h('div', 'str-profile');
        for (const p of (r.profile || [])) {
          const b = h('button', 'btn ' + (p === r.profil ? 'primary' : 'secondary')); b.type = 'button';
          b.textContent = P_TEXT[p] || p;
          b.addEventListener('click', async () => { laden(await post('/api/strata', { aktion: 'profil', profil: p })); });
          pr.appendChild(b);
        }
        box.appendChild(pr);
        if (r.parameter && r.parameter.hinweis) absatz(box, r.parameter.hinweis);
        const kopf = h('div', 'str-status');
        if (!r.installiert) {
          absatz(kopf, 'Strata ist nicht installiert. Hol es dir von github.com/Niko1221/Strata – danach kannst du es hier starten.');
        } else if (r.status && r.status.running) {
          statusPille(kopf, true, 'läuft lokal, kostenlos' + (r.status.modell ? ' · ' + r.status.modell : '') + (r.status.profil ? ' · Profil ' + r.status.profil : ''), '');
          knopf(kopf, 'Stoppen', 'secondary', 'x', async () => { laden(await post('/api/strata', { aktion: 'stoppen' })); });
        } else if (r.profil !== 'aus') {
          knopf(kopf, 'Strata starten', 'primary', 'play', async () => { laden(await post('/api/strata', { aktion: 'starten' })); });
        }
        if (r.spiel_vorne) absatz(kopf, 'Es läuft gerade ein Vollbildspiel – für flüssiges Spielen am besten „Minimal" oder „Aus".');
        box.appendChild(kopf);
      }
      laden();
      notiz(body, 'Alles bleibt lokal auf deinem PC. Das Profil ändert nur, wie viel Hardware genutzt wird; '
        + '„Maximal" kann andere Programme oder Spiele ausbremsen.');
    }

    function renderMail(body) {
      const s = sektion(body, 'Mail-Client');
      absatz(s, 'Lies deine echten Postfächer direkt in Nova – mehrere Konten, per App-Passwort. Gesendet, '
        + 'verschoben oder gelöscht wird nur, wenn du es selbst anklickst und bestätigst. '
        + 'Nova warnt dich automatisch, wenn eine Mail nach Betrug oder Phishing aussieht – nur ein Hinweis, '
        + 'keine Garantie.');
      const box = h('div', 'mc-box'); box.textContent = 'Lade …'; s.appendChild(box);
      function mcInput(ph, typ) { const i = h('input', 'input'); i.type = typ || 'text'; i.placeholder = ph || ''; return i; }
      function mcZeile(label, el) {
        const z = h('div', 'mc-zeile'); z.appendChild(h('span', 'mc-ft', label)); z.appendChild(el); return z;
      }
      function badge(text, cls) { const b = h('span', cls); b.textContent = text; return b; }
      function scamBanner(parent, r) {
        const warn = r.scam === 'warnung';
        const b = h('div', 'mc-scamban ' + (warn ? 'warnung' : 'verdacht'));
        const t = h('div', 'mc-sbtitle'); t.appendChild(icon('shield'));
        t.appendChild(document.createTextNode(warn ? ' Vorsicht – sieht nach Betrug/Phishing aus'
          : ' Sieht verdächtig aus'));
        b.appendChild(t);
        const d = r.scam_details || {};
        if (d.rat) b.appendChild(h('div', 'mc-sbrat', d.rat));
        const liste = (kopf, eintraege) => {
          if (!eintraege || !eintraege.length) return;
          b.appendChild(h('div', 'mc-sbhead', kopf));
          const ul = h('div', 'mc-sblist');
          for (const e of eintraege) ul.appendChild(h('div', 'mc-sbitem', '• ' + e));
          b.appendChild(ul);
        };
        liste('Warum:', (d.signale || []).map(x => x.erklaerung).filter(Boolean));
        liste('Tipps:', d.tipps || []);
        const heikle = (d.links || []).filter(l => l.stufe === 'vorsicht').map(l => l.domain);
        liste('Auffällige Links:', heikle);
        parent.appendChild(b);
      }
      async function laden(z) {
        const r = z || await getJson('/api/mail');
        box.replaceChildren();
        if (!r || !r.ok) { box.textContent = 'Konnte die Konten nicht laden.'; return; }
        if (r.test) {
          const p = h('div', 'mc-test ' + (r.test.ok ? 'ok' : 'err'));
          p.textContent = r.test.ok ? '✓ Neues Konto: Anmeldung erfolgreich.' : ('✗ ' + (r.test.error || 'Anmeldung fehlgeschlagen.'));
          box.appendChild(p);
        }
        const konten = r.konten || [];
        if (!konten.length) absatz(box, 'Noch kein Konto. Füge unten dein erstes Postfach hinzu.');
        for (const k of konten) kontoKarte(box, k);
        kontoFormular(box);
      }
      function kontoKarte(parent, k) {
        const c = h('div', 'mc-konto');
        const kopf = h('div', 'mc-kkopf');
        kopf.appendChild(h('div', 'mc-kname', k.name || k.email));
        kopf.appendChild(h('div', 'mc-kmail', k.email + ' · ' + (k.host || '')));
        c.appendChild(kopf);
        const akt = h('div', 'mc-kakt');
        knopf(akt, 'Postfach öffnen', 'primary', 'mail', () => postfach(c, k));
        knopf(akt, 'Verfassen', 'secondary', 'mail', () => verfassen(c, k));
        knopf(akt, 'Ordner', 'secondary', 'folder', () => ordnerAnsicht(c, k));
        knopf(akt, 'Test', 'secondary', 'check', async () => {
          const st = h('span', 'mc-test'); st.textContent = ' …'; akt.appendChild(st);
          const t = await post('/api/mail', { aktion: 'test', id: k.id });
          st.textContent = t.ok ? ' ✓ Anmeldung ok' : ' ✗ ' + (t.error || 'Fehler');
          st.className = 'mc-test ' + (t.ok ? 'ok' : 'err');
        });
        knopf(akt, 'Entfernen', 'secondary', 'trash', async () => { laden(await post('/api/mail', { aktion: 'entfernen', id: k.id })); });
        c.appendChild(akt);
        c.appendChild(h('div', 'mc-liste'));
        parent.appendChild(c);
      }
      async function postfach(c, k, ordner) {
        const o = ordner || 'INBOX';
        const ziel = c.querySelector('.mc-liste');
        ziel.replaceChildren(); ziel.textContent = o === 'INBOX' ? 'Lade Postfach …' : 'Lade „' + o + '“ …';
        const r = await post('/api/mail', { aktion: 'nachrichten', id: k.id, ordner: o, anzahl: 25 });
        ziel.replaceChildren();
        if (o !== 'INBOX') {
          knopf(ziel, 'Zurück zu den Ordnern', 'secondary', 'chevronLeft', () => ordnerAnsicht(c, k));
          ziel.appendChild(h('div', 'mc-flabel', 'Ordner „' + o + '“'));
        }
        if (!r.ok) { const e = h('div', 'mc-fehler'); e.textContent = r.error || 'Fehler'; ziel.appendChild(e); return; }
        const ms = r.nachrichten || [];
        const werbung = o === 'INBOX' ? ms.filter(m => m.werbung && m.uid) : [];   // Aufräumen nur im Posteingang
        const kopfleiste = h('div', 'mc-kakt');
        knopf(kopfleiste, 'Verfassen', 'secondary', 'mail', () => verfassen(c, k));
        if (o === 'INBOX') knopf(kopfleiste, 'Ordner', 'secondary', 'folder', () => ordnerAnsicht(c, k));
        if (werbung.length) knopf(kopfleiste, 'Werbung aufräumen (' + werbung.length + ')', 'secondary', 'trash', () => aufraeumen(c, k, werbung));
        ziel.appendChild(kopfleiste);
        if (!ms.length) { absatz(ziel, o === 'INBOX' ? 'Keine Nachrichten im Posteingang.' : 'Keine Nachrichten in diesem Ordner.'); return; }
        for (const m of ms) {
          let cls = 'mc-mail' + (m.gelesen ? '' : ' neu');
          if (m.scam === 'warnung') cls += ' scam-warnung';
          else if (m.scam === 'verdaechtig') cls += ' scam-verdacht';
          const row = h('div', cls);
          const l = h('div', 'mc-mleft');
          l.appendChild(h('div', 'mc-mvon', m.von || '?'));
          l.appendChild(h('div', 'mc-mbetr', m.betreff || ''));
          row.appendChild(l);
          const rr = h('div', 'mc-mright');
          rr.appendChild(h('div', 'mc-mdat', m.datum || ''));
          const chips = h('div', 'mc-badge-row');
          if (m.scam === 'warnung') chips.appendChild(badge('⚠ Phishing', 'mc-scam warnung'));
          else if (m.scam === 'verdaechtig') chips.appendChild(badge('⚠ Verdächtig', 'mc-scam verdacht'));
          if (m.wichtig) chips.appendChild(badge('Wichtig', 'mc-flag wichtig'));
          if (m.werbung) chips.appendChild(badge('Werbung', 'mc-flag werbung'));
          if (m.otp) { const chip = h('span', 'mc-otp'); chip.textContent = 'Code ' + m.otp; chips.appendChild(chip); }
          if (chips.childElementCount) rr.appendChild(chips);
          row.appendChild(rr);
          row.addEventListener('click', () => lesen(c, k, m, o));
          ziel.appendChild(row);
        }
      }
      // Ordner verwalten: öffnen, anlegen, umbenennen – Löschen erst nach einem eigenen Bestätigungs-Schritt.
      // Posteingang und Papierkorb schützt der Server zusätzlich.
      const PAPIERKORB = /trash|papierkorb|deleted|gel(ö|oe)scht|\bbin\b/i;
      async function ordnerAnsicht(c, k) {
        const ziel = c.querySelector('.mc-liste');
        ziel.replaceChildren(); ziel.textContent = 'Lade Ordner …';
        const r = await post('/api/mail', { aktion: 'ordner', id: k.id });
        ziel.replaceChildren();
        knopf(ziel, 'Zurück zum Postfach', 'secondary', 'chevronLeft', () => postfach(c, k));
        if (!r.ok) { const e = h('div', 'mc-fehler'); e.textContent = r.error || 'Fehler'; ziel.appendChild(e); return; }
        const status = h('div', 'mc-fstatus');
        const neuZeile = h('div', 'mc-ordner-neu');
        const neuFeld = mcInput('Neuer Ordner, z. B. Rechnungen'); neuFeld.maxLength = 100;
        neuZeile.appendChild(neuFeld);
        const anlegen = async () => {
          const name = neuFeld.value.trim();
          if (!name) { neuFeld.focus(); return; }
          status.textContent = 'Lege an …';
          const a = await post('/api/mail', { aktion: 'ordner_anlegen', id: k.id, name });
          if (!a.ok) { status.textContent = a.error || 'Ging nicht.'; return; }
          await ordnerAnsicht(c, k);
          const st = c.querySelector('.mc-fstatus');
          if (st) st.textContent = a.schon_da ? 'Den Ordner „' + name + '“ gibt es schon.' : '✓ Ordner „' + name + '“ angelegt.';
        };
        neuFeld.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); anlegen(); } });
        knopf(neuZeile, 'Anlegen', 'secondary', 'plus', anlegen);
        ziel.appendChild(neuZeile);
        ziel.appendChild(status);
        const liste = h('div', 'mc-ordnerliste'); ziel.appendChild(liste);
        const namen = (r.ordner || []).slice().sort((a, b) => (a === 'INBOX' ? -1 : b === 'INBOX' ? 1 : a.localeCompare(b, 'de')));
        if (!namen.length) absatz(liste, 'Keine Ordner gefunden.');
        for (const name of namen) liste.appendChild(ordnerZeile(c, k, name, status));
      }
      function ordnerZeile(c, k, name, status) {
        const row = h('div', 'mc-ordner');
        const geschuetzt = name.toUpperCase() === 'INBOX' || PAPIERKORB.test(name);
        function normal() {
          row.replaceChildren();
          const n = h('button', 'mc-oname'); n.type = 'button';
          n.appendChild(icon('folder')); n.appendChild(document.createTextNode(' ' + (name.toUpperCase() === 'INBOX' ? 'Posteingang' : name)));
          n.addEventListener('click', () => postfach(c, k, name));
          row.appendChild(n);
          const akt = h('div', 'mc-oakt'); row.appendChild(akt);
          if (geschuetzt) { akt.appendChild(h('span', 'mc-oklein', 'geschützt')); return; }
          knopf(akt, 'Umbenennen', 'secondary', 'pencil', umbenennen);
          knopf(akt, 'Löschen', 'secondary danger', 'trash', loeschenFragen);
        }
        function umbenennen() {
          row.replaceChildren();
          const f = mcInput('Neuer Name'); f.value = name; f.maxLength = 100;
          row.appendChild(f);
          const akt = h('div', 'mc-oakt'); row.appendChild(akt);
          const speichern = async () => {
            const neu = f.value.trim();
            if (!neu || neu === name) { normal(); return; }
            status.textContent = 'Benenne um …';
            const r = await post('/api/mail', { aktion: 'ordner_umbenennen', id: k.id, alt: name, neu });
            if (!r.ok) { status.textContent = r.error || 'Ging nicht.'; return; }
            await ordnerAnsicht(c, k);
            const st = c.querySelector('.mc-fstatus'); if (st) st.textContent = '✓ „' + name + '“ heißt jetzt „' + neu + '“.';
          };
          f.addEventListener('keydown', (e) => {
            if (e.key === 'Enter') { e.preventDefault(); speichern(); } else if (e.key === 'Escape') { e.preventDefault(); normal(); }
          });
          knopf(akt, 'Speichern', 'primary', 'check', speichern);
          knopf(akt, 'Abbrechen', 'secondary', 'x', normal);
          f.focus(); f.select();
        }
        function loeschenFragen() {   // eigener Bestätigungs-Schritt: endgültig, die Mails darin sind dann weg
          row.replaceChildren();
          const frage = h('div', 'mc-ofrage');
          frage.appendChild(h('strong', null, 'Ordner „' + name + '“ endgültig löschen?'));
          frage.appendChild(h('div', 'mc-oklein', 'Alle Mails darin werden mit gelöscht – das lässt sich nicht rückgängig machen. '
            + 'Verschiebe sie vorher, wenn du sie behalten willst.'));
          row.appendChild(frage);
          const akt = h('div', 'mc-oakt'); row.appendChild(akt);
          knopf(akt, 'Endgültig löschen', 'secondary danger', 'trash', async (ev) => {
            const b = ev && ev.currentTarget; if (b) b.disabled = true;
            status.textContent = 'Lösche …';
            const r = await post('/api/mail', { aktion: 'ordner_loeschen', id: k.id, name, bestaetigt: true });
            if (!r.ok) { status.textContent = r.error || 'Ging nicht.'; if (b) b.disabled = false; return; }
            await ordnerAnsicht(c, k);
            const st = c.querySelector('.mc-fstatus'); if (st) st.textContent = '✓ Ordner „' + name + '“ gelöscht.';
          });
          knopf(akt, 'Abbrechen', 'secondary', 'x', normal);
        }
        normal();
        return row;
      }
      // Verfassen: Formular -> Entwurf prüfen -> ausdrücklich bestätigen -> senden. Nie von selbst.
      function verfassen(c, k) {
        const ziel = c.querySelector('.mc-liste');
        ziel.replaceChildren();
        knopf(ziel, 'Zurück zum Postfach', 'secondary', 'chevronLeft', () => postfach(c, k));
        ziel.appendChild(h('div', 'mc-flabel', 'Neue E-Mail über ' + (k.email || '')));
        const an = mcInput('Empfänger-Adresse', 'email');
        const betreff = mcInput('Betreff');
        const text = h('textarea', 'input mc-vtextarea'); text.rows = 8; text.placeholder = 'Dein Text …';
        ziel.appendChild(mcZeile('An', an));
        ziel.appendChild(mcZeile('Betreff', betreff));
        ziel.appendChild(text);
        const status = h('div', 'mc-fstatus');
        knopf(ziel, 'Weiter – Entwurf prüfen', 'primary', 'mail', async () => {
          if (!an.value.trim()) { status.textContent = 'Bitte einen Empfänger angeben.'; return; }
          status.textContent = 'Bereite vor …';
          const d = await post('/api/mail', { aktion: 'entwurf', id: k.id, an: an.value, betreff: betreff.value, text: text.value });
          if (!d.ok) { status.textContent = d.error || 'Konnte den Entwurf nicht bauen.'; return; }
          // Bestätigungs-Schritt: Entwurf zeigen, erst dann wirklich senden.
          ziel.replaceChildren();
          knopf(ziel, 'Zurück zum Bearbeiten', 'secondary', 'chevronLeft', () => verfassen(c, k));
          const box = h('div', 'mc-vkopf');
          box.appendChild(h('div', 'mc-vbetr', d.betreff || '(kein Betreff)'));
          box.appendChild(h('div', 'mc-vmeta', 'Von: ' + (d.von || k.email || '')));
          box.appendChild(h('div', 'mc-vmeta', 'An: ' + ((d.an || []).join(', ') || an.value)));
          ziel.appendChild(box);
          const vt = h('div', 'mc-vtext'); vt.textContent = d.text || '(kein Text)'; ziel.appendChild(vt);
          const st2 = h('div', 'mc-fstatus');
          knopf(ziel, 'Jetzt senden', 'primary', 'mail', async (ev) => {
            const b = ev && ev.currentTarget; if (b) b.disabled = true;
            st2.textContent = 'Sende …';
            const r = await post('/api/mail', { aktion: 'senden', id: k.id, an: an.value, betreff: betreff.value, text: text.value });
            if (!r.ok) { st2.textContent = r.error || 'Senden fehlgeschlagen.'; if (b) b.disabled = false; return; }
            ziel.replaceChildren();
            const okm = h('div', 'mc-test ok'); okm.textContent = '✓ Gesendet an ' + ((r.an || []).join(', ') || an.value) + '.';
            ziel.appendChild(okm);
            knopf(ziel, 'Zurück zum Postfach', 'secondary', 'chevronLeft', () => postfach(c, k));
          });
          ziel.appendChild(st2);
          notiz(ziel, 'Es wird nichts automatisch gesendet – erst auf „Jetzt senden".');
        });
        ziel.appendChild(status);
      }
      // Werbung aufräumen: als Werbung erkannte Mails in den Papierkorb - erst nach Bestätigung.
      async function aufraeumen(c, k, werbung) {
        const ziel = c.querySelector('.mc-liste');
        ziel.replaceChildren();
        knopf(ziel, 'Zurück zum Postfach', 'secondary', 'chevronLeft', () => postfach(c, k));
        ziel.appendChild(h('div', 'mc-flabel', werbung.length + ' als Werbung erkannte Mail(s) → Papierkorb?'));
        for (const m of werbung) {
          const row = h('div', 'mc-mail'); const l = h('div', 'mc-mleft');
          l.appendChild(h('div', 'mc-mvon', m.von || '?')); l.appendChild(h('div', 'mc-mbetr', m.betreff || ''));
          row.appendChild(l); ziel.appendChild(row);
        }
        const status = h('div', 'mc-fstatus');
        knopf(ziel, 'In den Papierkorb verschieben', 'primary', 'trash', async (ev) => {
          const b = ev && ev.currentTarget; if (b) b.disabled = true;
          status.textContent = 'Räume auf …';
          const r = await post('/api/mail', { aktion: 'aufraeumen', id: k.id, ordner: 'INBOX', uids: werbung.map(m => m.uid) });
          if (!r.ok) { status.textContent = r.error || 'Ging nicht.'; if (b) b.disabled = false; return; }
          status.textContent = '✓ ' + (r.verschoben || 0) + ' Mail(s) in den Papierkorb verschoben.';
          setTimeout(() => postfach(c, k), 900);
        });
        ziel.appendChild(status);
        notiz(ziel, 'Nur verschoben (Papierkorb), nicht endgültig gelöscht.');
      }
      async function lesen(c, k, m, ordner) {
        const o = ordner || 'INBOX';
        const ziel = c.querySelector('.mc-liste');
        ziel.replaceChildren(); ziel.textContent = 'Lade Nachricht …';
        const r = await post('/api/mail', { aktion: 'nachricht', id: k.id, uid: m.uid, ordner: o });
        ziel.replaceChildren();
        knopf(ziel, o === 'INBOX' ? 'Zurück zum Postfach' : 'Zurück zu „' + o + '“', 'secondary', 'chevronLeft', () => postfach(c, k, o));
        if (!r.ok) { const e = h('div', 'mc-fehler'); e.textContent = r.error || 'Fehler'; ziel.appendChild(e); return; }
        if (r.scam) scamBanner(ziel, r);
        const kopf = h('div', 'mc-vkopf');
        kopf.appendChild(h('div', 'mc-vbetr', r.betreff || ''));
        kopf.appendChild(h('div', 'mc-vmeta', 'Von: ' + (r.von || '?')));
        if (r.an) kopf.appendChild(h('div', 'mc-vmeta', 'An: ' + r.an));
        kopf.appendChild(h('div', 'mc-vmeta', r.datum || ''));
        if (r.otp) {
          const chip = h('button', 'btn secondary mc-otpbtn'); chip.type = 'button';
          chip.appendChild(icon('key')); chip.appendChild(document.createTextNode(' Code ' + r.otp + ' kopieren'));
          chip.addEventListener('click', () => { try { navigator.clipboard.writeText(r.otp); chip.lastChild.textContent = ' Code ' + r.otp + ' kopiert'; } catch (e) {} });
          kopf.appendChild(chip);
        }
        ziel.appendChild(kopf);
        const txt = h('div', 'mc-vtext'); txt.textContent = r.text || '(kein Textinhalt)';
        ziel.appendChild(txt);
      }
      function kontoFormular(parent) {
        const f = h('div', 'mc-form');
        f.appendChild(h('div', 'mc-flabel', 'Konto hinzufügen'));
        const name = mcInput('frei, z. B. „GMX privat"');
        const mail = mcInput('deine E-Mail-Adresse', 'email');
        const pass = mcInput('App-Passwort', 'password');
        f.appendChild(mcZeile('Name', name));
        f.appendChild(mcZeile('E-Mail', mail));
        f.appendChild(mcZeile('App-Passwort', pass));
        const adv = h('div', 'mc-adv'); adv.style.display = 'none';
        const host = mcInput('leer = automatisch (z. B. imap.gmx.net)');
        const port = mcInput('993', 'number'); port.value = '993';
        const user = mcInput('leer = E-Mail-Adresse');
        adv.appendChild(mcZeile('IMAP-Server', host));
        adv.appendChild(mcZeile('Port', port));
        adv.appendChild(mcZeile('Benutzer', user));
        knopf(f, 'Erweitert (Server/Port)', 'secondary', 'sliders', () => { adv.style.display = adv.style.display === 'none' ? '' : 'none'; });
        f.appendChild(adv);
        const status = h('div', 'mc-fstatus');
        knopf(f, 'Hinzufügen & anmelden', 'primary', 'plus', async () => {
          if (!mail.value.trim() || !pass.value.trim()) { status.textContent = 'Bitte E-Mail und App-Passwort angeben.'; return; }
          status.textContent = 'Prüfe Anmeldung …';
          const r = await post('/api/mail', {
            aktion: 'hinzufuegen', adresse: mail.value, passwort: pass.value, name: name.value,
            host: host.value, port: Number(port.value) || 993, user: user.value });
          if (!r.ok) { status.textContent = r.error || 'Fehler'; return; }
          pass.value = '';
          laden(r);
        });
        f.appendChild(status);
        parent.appendChild(f);
        notiz(parent, 'Tipp: Die meisten Anbieter (GMX, Gmail, Outlook …) verlangen für fremde Programme ein '
          + '„App-Passwort" aus den Konto-Sicherheitseinstellungen – nicht dein normales Login-Passwort. '
          + 'Dein Passwort bleibt nur lokal auf deinem PC und wird nie an die KI geschickt.');
      }
      laden();
    }

    function renderTagesbrief(body) {
      const s = sektion(body, 'Tagesbrief');
      absatz(s, 'Ein kurzer Blick auf den Tag: Uhrzeit, Wochentag und Datum, dazu – wenn du willst – das '
        + 'Wetter für deinen Ort und deine eigenen Tagesregeln. Alles kostenlos und ohne Schlüssel.');
      const box = h('div', 'tb-box'); box.textContent = 'Lade …'; s.appendChild(box);
      function zeigeBrief(wrap, b) {
        wrap.replaceChildren();
        wrap.appendChild(h('div', 'tb-gruss', (b.gruss || '') + '!'));
        wrap.appendChild(h('div', 'tb-zeit', b.zeit || ''));
        wrap.appendChild(h('div', 'tb-datum', (b.wochentag || '') + ', ' + (b.datum || '')));
        if (b.wetter) {
          const w = h('div', 'tb-wetter'); w.appendChild(icon('sun')); w.appendChild(document.createTextNode(' ' + b.wetter));
          wrap.appendChild(w);
        } else if (b.ort) {
          wrap.appendChild(h('div', 'tb-wetter aus', 'Wetter für „' + b.ort + '" gerade nicht erreichbar.'));
        }
        const regeln = b.regeln || [];
        if (regeln.length) {
          wrap.appendChild(h('div', 'tb-label', 'Heute'));
          const ul = h('ul', 'tb-regeln');
          for (const r of regeln) ul.appendChild(h('li', '', r));
          wrap.appendChild(ul);
        }
      }
      async function laden(z) {
        const r = z || await getJson('/api/tagesbrief');
        box.replaceChildren();
        if (!r || !r.ok) { box.textContent = 'Konnte den Tagesbrief nicht laden.'; return; }
        const brief = h('div', 'tb-brief'); zeigeBrief(brief, r.brief || {}); box.appendChild(brief);
        knopf(box, 'Aktualisieren', 'secondary', 'activity', async () => { laden(); });
        box.appendChild(h('div', 'tb-label', 'Einstellungen'));
        const form = h('div', 'tb-form');
        const ortZeile = h('div', 'tb-zeile');
        ortZeile.appendChild(h('span', 'tb-ft', 'Ort fürs Wetter'));
        const ort = h('input', 'input'); ort.type = 'text'; ort.placeholder = 'z. B. Berlin'; ort.value = r.ort || '';
        ortZeile.appendChild(ort); form.appendChild(ortZeile);
        const wetZeile = h('label', 'tb-check');
        const chk = h('input'); chk.type = 'checkbox'; chk.checked = !!r.wetter_an;
        wetZeile.appendChild(chk); wetZeile.appendChild(document.createTextNode(' Wetter anzeigen'));
        form.appendChild(wetZeile);
        form.appendChild(h('span', 'tb-ft', 'Tagesregeln (eine je Zeile)'));
        const ta = h('textarea'); ta.rows = 5; ta.placeholder = 'z. B.\n7:00 aufstehen\nMittags Pause\nAbends kein Bildschirm'; ta.value = r.regeln || '';
        form.appendChild(ta);
        knopf(form, 'Speichern', 'primary', 'check', async () => {
          laden(await post('/api/tagesbrief', { ort: ort.value, regeln: ta.value, wetter_an: chk.checked }));
        });
        box.appendChild(form);
      }
      laden();
      notiz(body, 'Zeit und Datum kommen von deinem PC, das Wetter von open-meteo.com (ohne Konto). '
        + 'Die Tagesregeln bleiben lokal bei dir gespeichert.');
    }

    // Dauer-Aktiv (assistant/dauerbetrieb.py): Nova bleibt dran und wacht bei jedem neuen Ereignis wieder auf.
    // Der Reiter wird bei jedem neuen Stand neu gezeichnet – darum merkt sich dauerEntwurf, was du schon getippt hast.
    const dauerEntwurf = { auftrag: '', dateien: '', telegram_chat: '', discord_ziel: '', wecker_minuten: '', max_runden: '', minuten: '', handy: false };
    function renderDauer(body) {
      const kopfSek = sektion(body, 'Dauer-Aktiv');
      absatz(kopfSek, 'Nova bleibt dran, statt nach einer Antwort fertig zu sein: Sobald in einem beobachteten Kanal '
        + 'etwas Neues steht – eine gemeinsame Datei (z. B. die Koordination mit Claude), ein Telegram-Chat, Discord oder '
        + 'ein Wecker –, wacht sie auf und reagiert sofort. Deine Nachrichten gehen immer vor. Beenden kannst nur du.');
      const kopf = h('div', 'da-kopf'); kopfSek.appendChild(kopf);
      const info = h('div', 'da-info'); kopfSek.appendChild(info);
      const kanaele = h('div', 'da-kanaele'); kopfSek.appendChild(kanaele);
      const startSek = sektion(body, 'Starten');
      const startBox = h('div', 'da-start'); startSek.appendChild(startBox);
      const proto = h('div', 'da-proto'); proto.textContent = 'Lade …'; sektion(body, 'Protokoll').appendChild(proto);
      notiz(body, 'Was Nova selbst in eine beobachtete Datei schreibt, weckt sie nicht – sonst redete sie mit sich selbst. '
        + 'Telegram- und Discord-Nachrichten sind fremder Inhalt: dafür gilt der Schutzschild (Senden, Löschen o. Ä. nur nach deinem Ja). '
        + 'Jede Runde kostet wie eine normale Antwort. Dreht sich Nova im Kreis (mehrmals dieselbe Antwort), pausiert sie '
        + 'und meldet sich. Nach einem Neustart läuft der Modus weiter.');

      const uhr = (t) => new Date((Number(t) || 0) * 1000).toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' });
      function grenzen(r) {
        const teile = [];
        if (r.max_runden) teile.push('höchstens ' + r.max_runden + ' Runden');
        if (r.bis) teile.push('bis ' + uhr(r.bis));
        return teile.length ? teile.join(' und ') : 'bis du Stopp sagst';
      }
      function feld(label, el, key, hilfe) {
        const z = h('label', 'da-feld');
        z.appendChild(h('span', 'da-label', label));
        z.appendChild(el);
        if (hilfe) z.appendChild(h('span', 'da-hilfe', hilfe));
        if (el.type === 'checkbox') {
          el.checked = !!dauerEntwurf[key];
          el.addEventListener('change', () => { dauerEntwurf[key] = el.checked; });
        } else {
          el.value = dauerEntwurf[key] == null ? '' : dauerEntwurf[key];
          el.addEventListener('input', () => { dauerEntwurf[key] = el.value; });
        }
        startBox.appendChild(z);
        return el;
      }
      function zahlFeld(ph) { const e = h('input', 'input da-zahl'); e.type = 'number'; e.min = '0'; e.placeholder = ph; return e; }

      function formular(r) {
        startBox.replaceChildren();
        const auf = h('textarea', 'input'); auf.rows = 2;
        auf.placeholder = 'z. B. Koordiniere Claude bei der Handy-App – reagiere auf jeden seiner Einträge';
        feld('Auftrag', auf, 'auftrag');
        const dat = h('textarea', 'input'); dat.rows = 2;
        dat.placeholder = 'C:\\Users\\…\\nova-git\\KOORDINATION-NOVA.md';
        feld('Dateien beobachten (eine pro Zeile, voller Pfad)', dat, 'dateien');
        const tg = h('input', 'input'); tg.type = 'text'; tg.placeholder = 'Name, @username oder ID – leer lassen = kein Telegram';
        feld('Telegram-Chat (dein eigenes Konto)', tg, 'telegram_chat', r.telegram_hinweis || '');
        const dc = h('input', 'input'); dc.type = 'text'; dc.placeholder = 'Person (Name, @name, ID) oder #kanal bzw. Server/#kanal – leer = kein Discord';
        feld('Discord (über deinen Nova-Bot)', dc, 'discord_ziel', r.discord_hinweis || '');
        const zeile = h('div', 'da-zeile'); startBox.appendChild(zeile);
        const box = startBox;
        // drei Zahlen nebeneinander
        const wk = zahlFeld('0 = aus'), mr = zahlFeld('0 = keine'), mi = zahlFeld('0 = bis Stopp');
        for (const [label, el, key] of [['Wecker alle … Min.', wk, 'wecker_minuten'], ['Höchstens … Runden', mr, 'max_runden'], ['Höchstens … Min.', mi, 'minuten']]) {
          const z = h('label', 'da-feld');
          z.appendChild(h('span', 'da-label', label)); z.appendChild(el);
          el.value = dauerEntwurf[key] == null ? '' : dauerEntwurf[key];
          el.addEventListener('input', () => { dauerEntwurf[key] = el.value; });
          zeile.appendChild(z);
        }
        const hy = h('input'); hy.type = 'checkbox';
        const hz = h('label', 'da-check'); hz.appendChild(hy); hz.appendChild(document.createTextNode(' Jede Reaktion auch aufs Handy schicken'));
        hy.checked = !!dauerEntwurf.handy; hy.addEventListener('change', () => { dauerEntwurf.handy = hy.checked; });
        box.appendChild(hz);
        const knoepfe = h('div', 'da-knoepfe'); box.appendChild(knoepfe);
        const los = knopf(knoepfe, 'Dauer-Aktiv starten', 'primary', 'play', async () => {
          los.disabled = true;
          const rr = await post('/api/dauer', { aktion: 'start', ...dauerEntwurf });
          los.disabled = false;
          if (rr && rr.ok) fuellen(rr); else toast((rr && rr.error) || 'Ging nicht.', 'error');
        });
      }

      function fuellen(r) {
        const aktiv = !!r.aktiv;
        kopf.replaceChildren();
        statusPille(kopf, aktiv, r.pausiert ? 'Pausiert' : (r.runde_laeuft ? 'Läuft – Nova reagiert gerade' : 'Läuft – Nova wartet auf Neues'), 'Aus');
        if (aktiv && r.pausiert) knopf(kopf, 'Weiter', 'primary', 'play', async () => { const rr = await post('/api/dauer', { aktion: 'weiter' }); if (rr) fuellen(rr); });
        if (aktiv) knopf(kopf, 'Stopp', 'secondary da-stopp', 'stop', async () => { const rr = await post('/api/dauer', { aktion: 'stopp' }); if (rr) fuellen(rr); });
        info.replaceChildren();
        if (aktiv) {
          info.textContent = 'Seit ' + uhr(r.gestartet) + ' · ' + r.runden + ' Runde' + (r.runden === 1 ? '' : 'n') + ' · ' + grenzen(r)
            + (r.wartend ? ' · ' + r.wartend + ' wartend' : '') + (r.handy ? ' · aufs Handy' : '')
            + (r.auftrag ? ' · Auftrag: ' + r.auftrag : '');
          if (r.pausiert) info.appendChild(h('div', 'da-pausiert', r.pausiert));
        } else if (r.ende_grund) {
          info.textContent = 'Zuletzt beendet: ' + r.ende_grund + ' (' + r.runden + ' Runde' + (r.runden === 1 ? '' : 'n') + ').';
        }
        kanaele.replaceChildren();
        if (aktiv) {
          for (const k of r.kanaele || []) {
            const z = h('div', 'da-kanal' + (k.fehler ? ' da-fehler' : ''));
            z.appendChild(icon(k.art === 'datei' ? 'file' : k.art === 'telegram' ? 'send' : k.art === 'discord' ? 'chat' : 'clock'));
            z.appendChild(h('span', 'da-k-titel', k.titel));
            if (k.fehler) z.appendChild(h('span', 'da-k-fehler', k.fehler));
            kanaele.appendChild(z);
          }
        }
        startSek.hidden = aktiv;
        if (!aktiv) formular(r);
        proto.replaceChildren();
        const p = (r.protokoll || []).slice().reverse();
        if (!p.length) proto.textContent = 'Noch nichts passiert.';
        for (const e of p.slice(0, 30)) {
          const z = h('div', 'da-eintrag da-' + (e.art || 'hinweis'));
          z.appendChild(h('span', 'da-e-zeit', uhr(e.zeit)));
          z.appendChild(h('span', 'da-e-text', e.text || ''));
          proto.appendChild(z);
        }
      }
      (async () => {
        const r = await getJson('/api/dauer');
        if (!r || !r.ok) { proto.textContent = 'Konnte den Stand nicht laden.'; return; }
        fuellen(r);
      })();
    }

    // Nova-Telefon (assistant/sim_telefon.py): eigener SIM-Stick – Stand, Anrufliste, Testanruf. Nur Anzeige + Klick.
    function renderTelefon(body) {
      const kopf = sektion(body, 'Nova-Telefon');
      absatz(kopf, 'Mit einem USB-LTE-Stick mit Sprachfunktion und einer eigenen SIM-Karte bekommt Nova eine echte '
        + 'Telefonnummer. Sie ruft an, nimmt ab, hört zu und antwortet mit ihrer eigenen Stimme – ganz ohne '
        + 'Telefonie-Dienst. Steck den Stick einfach an, Nova findet ihn von selbst.');
      const standEl = h('div', 'tel-stand'); kopf.appendChild(standEl);
      const knoepfe = h('div', 'tel-knoepfe'); kopf.appendChild(knoepfe);
      // App-Anruf (assistant/app_anruf.py): Nova lässt die Nova-Handy-App klingeln – ohne Stick, ohne Kosten.
      const appAnruf = h('div', 'tel-knoepfe'); kopf.appendChild(appAnruf);
      knopf(appAnruf, 'Testanruf aufs Handy (kostenlos, über die Nova-App)', 'secondary', 'smartphone', async (ev) => {
        const btn = ev.currentTarget; btn.disabled = true;
        const r = await post('/api/app-anruf', { aktion: 'testen' });
        if (btn.isConnected) btn.disabled = false;
        if (r && r.ok) toast(r.text || 'In 3 Sekunden klingelt dein Handy (Nova-App).', 'ok');
        else toast((r && r.error) || 'Der Testanruf ging nicht.', 'error');
      });
      // Die Handy-App fragt meist bei der Cloud-Nova nach: Mit ihrem Link kann auch die PC-Nova anrufen.
      const zielZeile = h('div', 'tel-knoepfe'); kopf.appendChild(zielZeile);
      const zielStand = h('div', 'tel-stand', 'Anrufe vom PC: Link der Handy-Nova fehlt noch.');
      zielZeile.appendChild(zielStand);
      const zielFeld = h('input', 'input'); zielFeld.type = 'password'; zielFeld.autocomplete = 'off';
      zielFeld.placeholder = 'Verbindungs-Link der Handy-App (https://…/?t=…)';
      zielZeile.appendChild(zielFeld);
      const zielZeigen = (r) => {
        zielStand.textContent = (r && r.gesetzt) ? 'Anrufe vom PC gehen über deine Handy-Nova (' + r.host + ').'
          : 'Anrufe vom PC: Link der Handy-Nova fehlt noch (steht in der Handy-App unter „Verbinden“).';
      };
      post('/api/app-anruf', { aktion: 'ziel_zeigen' }).then(zielZeigen);
      knopf(zielZeile, 'Link speichern', 'secondary', 'check', async () => {
        const r = await post('/api/app-anruf', { aktion: 'ziel', link: zielFeld.value.trim() });
        zielFeld.value = '';
        if (r && r.ok) { zielZeigen(r); toast(r.gesetzt ? 'Gespeichert – die PC-Nova ruft jetzt über deine Handy-Nova an.' : 'Link entfernt.', 'ok'); }
        else toast((r && r.error) || 'Das ging nicht.', 'error');
      });
      const listeSek = sektion(body, 'Anrufe');
      const liste = h('div', 'tel-liste'); listeSek.appendChild(liste);
      notiz(body, 'Schutz: Notrufe, Sonder- und Mehrwertnummern wählt Nova nie. Fremde Nummern ruft sie nur nach '
        + 'deiner Zustimmung an und sagt dort klar, dass eine KI spricht. Eingehend sprechen nur deine eigenen '
        + 'Nummern mit Nova – und auch dann nur mit lesenden Werkzeugen, weil sich Rufnummern fälschen lassen. Alle '
        + 'anderen bekommen den Anrufbeantworter. Die PIN der SIM gehört in die .env (TELEFON_SIM_PIN).');
      const zeit = (t) => { try { return new Date(Number(t) * 1000).toLocaleString('de-DE', { dateStyle: 'short', timeStyle: 'short' }); } catch (_) { return ''; } };
      async function tun(btn, aktion) {
        if (btn) btn.disabled = true;
        const r = await post('/api/telefon', { aktion });
        if (btn && btn.isConnected) btn.disabled = false;
        if (r && r.ok === false && r.error) toast(r.error, 'error'); else if (r && r.text) toast(r.text, 'ok');
        if (r && r.zustand) fuellen(r.zustand);
      }
      function fuellen(r) {
        if (!r || !r.ok) return;
        const s = r.stand || {};
        standEl.replaceChildren();
        const bereit = s.gefunden && !s.fehler;
        statusPille(standEl, bereit, s.im_anruf ? 'Im Gespräch …' : 'Bereit', s.gefunden ? 'Stick gefunden – nicht bereit' : 'Kein Stick');
        const zeilen = [];
        if (s.fehler) zeilen.push(s.fehler);
        if (s.modell || s.art) zeilen.push('Stick: ' + (s.modell || s.art) + (s.port ? ' (' + s.port + (s.ton_port ? ', Ton ' + s.ton_port : '') + ')' : ''));
        if (s.netz) zeilen.push('Netz: ' + s.netz + (s.roaming ? ' (Roaming)' : '') + ' · Signal ' + '▮'.repeat(s.signal || 0) + '▯'.repeat(4 - (s.signal || 0)));
        if (s.nummer) zeilen.push('Novas Nummer: ' + s.nummer);
        if (!r.pin_gesetzt) zeilen.push('SIM-PIN: keine in der .env (nur nötig, wenn die SIM eine PIN hat)');
        for (const z of zeilen) standEl.appendChild(h('div', 'tel-zeile', z));
        knoepfe.replaceChildren();
        knopf(knoepfe, 'Stick suchen', 'secondary', 'search', (ev) => tun(ev.currentTarget, 'suchen'));
        if (bereit && !s.im_anruf) knopf(knoepfe, 'Testanruf an mich', 'primary', 'smartphone', (ev) => tun(ev.currentTarget, 'testanruf'));
        if (s.im_anruf) knopf(knoepfe, 'Auflegen', 'secondary', 'x', (ev) => tun(ev.currentTarget, 'auflegen'));
        liste.replaceChildren();
        const anrufe = r.anrufe || [];
        if (!anrufe.length) { liste.appendChild(h('div', 'vs-leer', 'Noch keine Anrufe.')); return; }
        for (const a of anrufe) {
          const k = h('details', 'tel-anruf');
          const wer = (a.richtung === 'eingehend' ? '↙ von ' : '↗ an ') + (a.nummer || 'unbekannt');
          const artWort = { werbung: 'Werbung', betrug: 'Betrugsverdacht', wichtig: 'wichtig' };
          const was = a.rolle === 'anrufbeantworter' ? ' · Anrufbeantworter'
            : a.rolle === 'sekretaerin' ? ' · Sekretärin' + (a.art && a.art !== 'normal' ? ' (' + (artWort[a.art] || a.art) + ')' : '')
            : (a.ergebnis && a.ergebnis !== 'beendet' ? ' · ' + a.ergebnis : '');
          k.appendChild(h('summary', null, zeit(a.zeit) + ' · ' + wer + was + (a.dauer ? ' · ' + a.dauer + ' s' : '')));
          const ul = h('ul');
          for (const [wer2, text] of (a.verlauf || [])) ul.appendChild(h('li', null, (wer2 === 'nova' ? kiName() : wer2 === 'du' ? 'Du' : 'Anrufer') + ': ' + text));
          if (!ul.children.length) ul.appendChild(h('li', null, '(keine Mitschrift)'));
          k.appendChild(ul);
          liste.appendChild(k);
        }
      }
      (async () => { fuellen(await getJson('/api/telefon')); })();
    }

    const MODI = {
      modi: { icon: 'sparkles', titel: 'Themen-Modi', sub: 'Nova schlüpft in eine Fach-Rolle', render: renderModi },
      tagesbrief: { icon: 'sun', titel: 'Tagesbrief', sub: 'Zeit, Datum, Wetter & deine Tagesregeln – gratis', render: renderTagesbrief },
      mail: { icon: 'mail', titel: 'Mail-Client', sub: 'Echte Postfächer lesen (mehrere Konten, App-Passwort)', render: renderMail },
      strata: { icon: 'cpu', titel: 'Strata-Dienst', sub: 'Lokale KI-Engine: Leistungs-Profil & Status', render: renderStrata },
      werkstatt: { icon: 'users', titel: 'KI-Werkstatt', sub: 'Nova & eine externe KI reden – du moderierst', render: renderWerkstatt },
      zugaenge: { icon: 'shield', titel: 'Geteilte Werkzeuge', sub: 'Welche Apps Zugriff über Nova haben', render: renderZugaenge },
      waechter: { icon: 'bell', titel: 'Wächter', sub: 'Nova meldet sich bei deinen Auslösern', render: renderWaechter },
      virenscan: { icon: 'bug', titel: 'Virenscanner', sub: 'Live prüfen – mit Empfehlung und Quarantäne', render: renderVirenscan },
      webcrawler: { icon: 'globe', titel: 'Webcrawler', sub: 'Webseiten durchsuchen – live mitschauen', render: renderWebcrawler },
      adblocker: { icon: 'shield', titel: 'Adblocker', sub: 'Werbung & Tracker PC-weit blocken', render: renderAdblocker },
      lernen: { icon: 'cap', titel: 'Lernen', sub: 'Lernstapel als Spiele üben', render: renderLernen },
      geraete: { icon: 'activity', titel: 'Gerätemanager', sub: 'PC-Zustand & Optimierungen per Klick – umkehrbar', render: renderGeraete },
      entwicklerteam: { icon: 'code', titel: 'Entwickler-Team', sub: 'Experten-Rollen planen, bauen und prüfen gemeinsam', render: renderEntwicklerteam },
      dauer: { icon: 'refresh', titel: 'Dauer-Aktiv', sub: 'Nova bleibt dran und reagiert sofort', render: renderDauer },
      automaton: { icon: 'cpu', titel: 'Automaton-Modus', sub: 'Ein Wirtschafts-Gedankenspiel – reine Simulation', render: renderAutomaton },
      proben: { icon: 'users', titel: 'Proben-Modus', sub: 'Schwierige Gespräche gefahrlos üben', render: renderProben },
      kirat: { icon: 'scale', titel: 'KI-Rat', sub: 'Entscheidungen von mehreren Seiten sehen', render: renderKirat },
      musik: { icon: 'music', titel: 'Musik-Werkzeug', sub: 'Songs im Studio bauen, Texte & Akkorde schreiben', render: renderMusik },
      mitschnitt: { icon: 'mic', titel: 'Mitschnitt / Transkription', sub: 'Ton lokal mitschreiben – keine Token', render: renderMitschnitt },
      einstellungen: { icon: 'sliders', titel: 'Einstellungen', sub: 'Die wichtigsten Schalter direkt umstellen', render: renderEinstellungen },
      aktivitaet: { icon: 'activity', titel: 'Aktivität', sub: 'Verlauf dessen, was Nova tut – lokal', render: renderAktivitaet },
      farben: { icon: 'palette', titel: 'Nachrichten-Farben', sub: 'Blasenfarben & Chat-Hintergrund', render: renderFarben },
      design: { icon: 'sparkles', titel: 'Design', sub: 'Alles am Aussehen – Farben, Glas, Themes, Teilen', render: renderDesign },
      wegwerfmail: { icon: 'mail', titel: 'Wegwerf-Mail', sub: 'Temporäre Adresse für Anmeldungen', render: renderWegwerfmail },
      discord: { icon: 'discord', titel: 'Discord-Sicherung', sub: 'Lokale Kopie deiner Discord-Kanäle + Auto-Check', render: renderDiscord },
      telefon: { icon: 'smartphone', titel: 'Nova-Telefon', sub: 'Eigene Nummer per SIM-Stick – ohne Telefonie-Dienst', render: renderTelefon },
      kopplung: { icon: 'smartphone', titel: 'Handy & PC live', sub: 'Live zusehen und eingreifen – im Heim-WLAN', render: renderKopplung },
      schutz: { icon: 'shield', titel: 'Schutzwächter', sub: 'Last, Schadensgefahr & Schadsoftware im Blick', render: renderSchutz },
    };

    function render() {
      const m = MODI[aktiv]; if (!m) return;
      bodyEl.replaceChildren();
      m.render(bodyEl);
    }
    // Ansicht (Auftrag 14): grosse Werkzeuge oeffnen als GANZE SEITE an Stelle des Chats, kleine als Seitenreiter
    // daneben. Der Knopf im Kopf schaltet um; die Wahl merkt sich die App je Werkzeug. Schickt eine Seite etwas in
    // den Chat (oder wechselt man das Gespraech), rueckt sie neben den Chat - man sieht dann die Antwort.
    const SEITEN_STANDARD = new Set(['werkstatt', 'zugaenge', 'waechter', 'proben', 'musik', 'mitschnitt', 'einstellungen',
      'aktivitaet', 'virenscan', 'webcrawler', 'adblocker', 'lernen', 'geraete', 'mail', 'entwicklerteam', 'design']);
    const ansichtKnopf = byId('wz-ansicht');
    const zurueckKnopf = byId('wz-zurueck');
    const neuEl = byId('wz-neu');
    let alsSeite = false;
    let ungelesen = 0;
    let imChat = false;            // Anwendung IM Chat (eingebettet ueber dem Eingabefeld, der Chat bleibt sichtbar)
    const imChatKnopf = byId('wz-imchat');
    const panelHeimat = panel.parentNode;
    const panelNach = panel.nextSibling;
    function ansichtGemerkt() {
      try { return JSON.parse(localStorage.getItem('ki-wz-ansicht') || '{}') || {}; } catch (e) { return {}; }
    }
    function willSeite(name) {
      const g = ansichtGemerkt()[name];
      return g ? g === 'seite' : SEITEN_STANDARD.has(name);
    }
    function willImChat(name) { return ansichtGemerkt()[name] === 'chat'; }
    function ansichtMerken(name, seite) {
      const g = ansichtGemerkt(); g[name] = imChat ? 'chat' : seite ? 'seite' : 'reiter';
      try { localStorage.setItem('ki-wz-ansicht', JSON.stringify(g)); } catch (e) { /* egal */ }
    }
    function imChatSetzen(an) {
      imChat = !!an && !!aktiv;
      const main = byId('main');
      const fuss = main && main.querySelector('.composer-wrap');
      if (imChat && main && fuss) {
        if (panel.parentNode !== main) main.insertBefore(panel, fuss);
      } else if (panel.parentNode !== panelHeimat) {
        panelHeimat.insertBefore(panel, panelNach);
      }
      panel.classList.toggle('im-chat', imChat);
      app.classList.toggle('wz-im-chat', imChat);
      if (imChat) app.classList.remove('wz-auf', 'wz-seite');
      else if (aktiv) app.classList.add('wz-auf');
      if (imChatKnopf) {
        const t = imChat ? 'Neben dem Chat zeigen' : 'Im Chat zeigen (Chat bleibt sichtbar)';
        imChatKnopf.title = t; imChatKnopf.setAttribute('aria-label', t);
        imChatKnopf.classList.toggle('aktiv', imChat);
      }
    }
    function ansichtZeigen() {
      if (imChat) {
        imChatSetzen(true);
        app.classList.remove('wz-seite'); panel.classList.remove('als-seite');
        ansichtKnopf.replaceChildren(icon('maximize'));
        ansichtKnopf.title = 'Als ganze Seite öffnen'; ansichtKnopf.setAttribute('aria-label', 'Als ganze Seite öffnen');
        zurueckKnopf.hidden = true; ungelesen = 0; neuEl.hidden = true;
        renderSpurLeiste();
        return;
      }
      app.classList.toggle('wz-seite', !!aktiv && alsSeite);
      panel.classList.toggle('als-seite', alsSeite);
      ansichtKnopf.replaceChildren(icon(alsSeite ? 'chat' : 'maximize'));
      const t = alsSeite ? 'Neben dem Chat zeigen' : 'Als ganze Seite öffnen';
      ansichtKnopf.title = t; ansichtKnopf.setAttribute('aria-label', t);
      zurueckKnopf.hidden = !alsSeite;
      if (!alsSeite) ungelesen = 0;
      neuEl.hidden = !ungelesen;
      neuEl.textContent = ungelesen ? String(ungelesen) : '';
      zurueckKnopf.setAttribute('aria-label', 'Zurück zum Chat' + (ungelesen ? ' – ' + ungelesen + ' neue Antwort' + (ungelesen > 1 ? 'en' : '') : ''));
      renderSpurLeiste();
    }
    function open(name) {
      const m = MODI[name]; if (!m) return;
      aktiv = name;
      alsSeite = willSeite(name);
      ungelesen = 0;
      iconEl.replaceChildren(icon(m.icon));
      titleEl.textContent = m.titel;
      subEl.textContent = m.sub;
      panel.setAttribute('aria-hidden', 'false');
      app.classList.add('wz-auf');
      imChatSetzen(willImChat(name));
      ansichtZeigen();
      const gesammelt = []; WECHSEL.sammeln = gesammelt;
      try { render(); } finally { WECHSEL.sammeln = null; }
      try { wechselLader.zeigen(name, m.titel, gesammelt, panel); } catch (_) { /* nur Zierde */ }
      requestAnimationFrame(() => { const f = bodyEl.querySelector('button, input, textarea'); if (f) f.focus(); });
    }
    function close() {
      if (!aktiv) return;
      if (SOLO_WZ && aktiv === SOLO_WZ) return;   // im eigenen Fenster bleibt das Werkzeug stehen
      try { wechselLader.weg(); } catch (_) { /* egal */ }
      aktiv = '';
      ungelesen = 0;
      imChatSetzen(false);
      app.classList.remove('wz-auf', 'wz-seite');
      panel.setAttribute('aria-hidden', 'true');
      renderSpurLeiste();
    }
    function ansichtUmschalten() {
      if (!aktiv) return;
      if (imChat) imChatSetzen(false);
      alsSeite = !alsSeite;
      ansichtMerken(aktiv, alsSeite);
      ansichtZeigen();
    }
    /** Werkzeug in einem eigenen Programmfenster oeffnen (im Browser: neuer Tab) und hier schliessen. */
    async function eigenesFenster() {
      if (!aktiv) return;
      const name = aktiv;
      const r = await post('/api/fenster', { werkzeug: name, titel: MODI[name].titel });
      if (r && r.ok === false) { toast(r.error || 'Ging nicht.', 'error'); return; }
      if (!r || r.fenster !== 'nativ') {
        window.open('/?t=' + encodeURIComponent(TOKEN) + '&werkzeug=' + name + '&solo=1', 'nova-wz-' + name);
      }
      close();
    }
    { const fk = byId('wz-fenster'); if (fk) fk.addEventListener('click', eigenesFenster); }
    /** Solo-Fenster: das Werkzeug fest zeigen - mit eigenem Chat im Chat, sonst als ganze Seite (nicht gemerkt). */
    function openSolo(name, mitChat) {
      open(name);
      if (mitChat) { alsSeite = false; imChatSetzen(true); }
      else { if (imChat) imChatSetzen(false); alsSeite = true; }
      ansichtZeigen();
    }
    function imChatUmschalten() {
      if (!aktiv) return;
      alsSeite = false;
      imChatSetzen(!imChat);
      ansichtMerken(aktiv, false);
      ansichtZeigen();
    }
    if (imChatKnopf) imChatKnopf.addEventListener('click', imChatUmschalten);
    /** Seite neben den Chat ruecken (nur fuer jetzt, die gemerkte Wahl bleibt) - z.B. wenn etwas gesendet wird. */
    function nebenChat() {
      if (!aktiv || !alsSeite || imChat) return;
      alsSeite = false;
      ansichtZeigen();
    }
    /** Eine Antwort kam, waehrend eine ganze Seite den Chat verdeckt: am Zurueck-Knopf zaehlen. */
    function neueAntwort() {
      if (!aktiv || !alsSeite) return;
      ungelesen += 1;
      ansichtZeigen();
    }
    function toggle(name) { if (aktiv === name) close(); else open(name); }
    function applyState() { if (aktiv) render(); }  // offenes Panel mit dem neuen Stand aktualisieren

    function werkstattLive() { if (aktiv === 'werkstatt' && werkstattLadenRef) werkstattLadenRef(); }
    function waechterLive() { if (aktiv === 'waechter' && waechterLadenRef) waechterLadenRef(); }
    function virenscanLive(ev) { if (aktiv === 'virenscan' && virenscanRef) virenscanRef(ev); }
    function adblockerLive(ev) { if (aktiv === 'adblocker' && adblockerRef) adblockerRef(ev); }
    function lernenLive() { if (aktiv === 'lernen' && lernenRef) lernenRef(); }
    function geraeteLive() { if (aktiv === 'geraete' && geraeteRef) geraeteRef(); }
    function webcrawlerLive(ev) {   // offener Reiter: live nachführen; sonst nur den Knopf in der Seitenleiste markieren
      const b = document.querySelector('[data-werkzeug="webcrawler"]');
      if (b && ev && (ev.typ === 'start' || ev.typ === 'ende')) b.classList.toggle('wc-aktiv', ev.typ === 'start');
      if (aktiv === 'webcrawler' && webcrawlerRef) webcrawlerRef(ev);
    }
    function entwicklerteamLive(ev) {   // true = der offene Reiter hat es angezeigt
      if (aktiv === 'entwicklerteam' && entwicklerteamRef) { entwicklerteamRef(ev); return true; }
      return false;
    }
    return { open, close, toggle, applyState, offen: () => !!aktiv, werkstattLive, waechterLive, virenscanLive, entwicklerteamLive,
      webcrawlerLive, adblockerLive, lernenLive, geraeteLive, designLive, ansichtUmschalten, nebenChat, neueAntwort,
      kopplungEreignis, kopplungZustand,
      schutzLive: (ev) => { if (aktiv === 'schutz' && schutzRef) schutzRef(ev); },
      aktivName: () => aktiv, imChat: () => imChat, modi: () => MODI, openSolo,
      seite: () => !!aktiv && alsSeite && !imChat };
  })();
  byId('wz-close').addEventListener('click', () => Werkzeug.close());
  byId('wz-zurueck').addEventListener('click', () => Werkzeug.close());
  byId('wz-ansicht').addEventListener('click', () => Werkzeug.ansichtUmschalten());
  // Gespraech wechseln / neues Gespraech, waehrend eine ganze Seite offen ist: Seite neben den Chat ruecken
  byId('sidebar').addEventListener('click', (e) => {
    if (Werkzeug.seite() && e.target.closest && e.target.closest('#sb-new, .gespr-liste')) Werkzeug.nebenChat();
  }, true);
  byId('wz-scrim').addEventListener('click', () => Werkzeug.close());
  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && Werkzeug.offen() && modalsZu()) { e.preventDefault(); Werkzeug.close(); }
  });

  // =====================================================================
  // Show-Modus (/show): eine ECHTE, sichtbare Live-Vorfuehrung. Fragt EINMAL um vollen Zugriff
  // (nur fuer die Show, danach garantiert wieder aus), spielt dann Station fuer Station durch -
  // hebt Reiter/Knoepfe hervor, oeffnet Panels, macht eine echte harmlose Aktion - und zeigt zum
  // Schluss die ausfuehrliche Liste ALLER Werkzeuge. Abschaltbar jederzeit (Stopp / Esc).
  // =====================================================================
  const ShowModus = (() => {
    let plan = null, laeuft = false, pausiert = false, stopFlag = false, skipStation = false;
    let bar = null, restDiv = null;
    let aktIv = null, kuerzen = null;
    let themaKeys = [];   // welche CSS-Variablen die Vorlagen-Vorschau gerade gesetzt hat (fuer sauberes Zuruecksetzen)

    function glowWeg() {
      for (const el of document.querySelectorAll('.show-glow')) el.classList.remove('show-glow');
    }
    function bannerSub(text) {
      const e = bar && bar.querySelector('.show-bar-sub');
      if (e) e.textContent = text || '';
    }
    // Eine Design-Vorlage NUR als Vorschau anwenden (Inline-Variablen auf :root) - nichts wird gespeichert.
    function themaAnwenden(t) {
      const root = document.documentElement;
      themaReset();
      try {
        if (t.akzent) { root.style.setProperty('--accent', t.akzent); themaKeys.push('--accent'); }
        for (const k in (t.vars || {})) { root.style.setProperty('--' + k, t.vars[k]); themaKeys.push('--' + k); }
        if (t.schrift) document.body.dataset.showFont = t.schrift;
        if (t.schrift) document.body.style.fontFamily = t.schrift;
      } catch (e) { /* egal */ }
    }
    function themaReset() {
      const root = document.documentElement;
      for (const k of themaKeys) { try { root.style.removeProperty(k); } catch (e) { /* egal */ } }
      themaKeys = [];
      try { document.body.style.fontFamily = ''; delete document.body.dataset.showFont; } catch (e) { /* egal */ }
    }
    async function spieleSequenz(st) {
      const art = st.sequenz && st.sequenz.art;
      if (art === 'gehirne') { await sequenzDialog(() => openSetup(false), closeSetup, '#su-provs .su-prov', '.sp-name', 'Gehirn: ', plan.gehirne || []); bannerSub(''); return; }
      if (art === 'charaktere') { await sequenzDialog(() => openProfile('charakter'), closeProfile, '#char-grid .char-card', '.cc-name', 'Charakter: ', []); bannerSub(''); return; }
      if (art === 'stil') { await sequenzDialog(() => openProfile('stil'), closeProfile, '#style-list .style-row', '.style-title', 'Stil: ', []); bannerSub(''); return; }
      if (art === 'profiltabs') { await sequenzProfilTabs(); bannerSub(''); return; }
      if (art === 'modelle') { await sequenzDialog(() => openSetup(false), closeSetup, '#sm-models .sm-tile', '.sm-name', 'Modell: ', []); bannerSub(''); return; }
      if (art === 'elemente') { await sequenzElemente(st.sequenz.items || []); bannerSub(''); return; }
      // themes (Standard): jede Vorlage live als Vorschau anwenden, danach zuruecksetzen
      for (const it of (plan.themes || [])) {
        if (stopFlag || skipStation) break;
        themaAnwenden(it); bannerSub('Vorlage: ' + (it.name || it.key));
        await warte(2200);
      }
      themaReset();
      bannerSub('');
    }

    // Eine Liste echter Elemente nacheinander hervorheben (Seitenleisten-Rundgang).
    async function sequenzElemente(items) {
      // Auf schmalen Fenstern ist die Seitenleiste eine Schublade - fuer die Show kurz aufmachen.
      let selbstGeoeffnet = false;
      try {
        const sb = byId('sidebar');
        const drin = items.some((it) => { const e = it && it.sel && document.querySelector(it.sel); return e && sb && sb.contains(e); });
        if (drin && isDrawer() && !app.classList.contains('sb-open')) { openSidebar(true); selbstGeoeffnet = true; }
      } catch (e) { /* egal */ }
      for (const it of items) {
        if (stopFlag || skipStation) break;
        glowWeg();
        const el = it && it.sel ? document.querySelector(it.sel) : null;
        if (el) { el.classList.add('show-glow'); try { el.scrollIntoView({ block: 'center', behavior: 'smooth' }); } catch (e) { /* egal */ } }
        bannerSub(it && it.label ? it.label : '');
        await warte(1500);
      }
      glowWeg();
      if (selbstGeoeffnet) { try { closeSidebar(); } catch (e) { /* egal */ } }
    }

    // Einen echten Dialog oeffnen (Gehirn, Charakter, Modell) und die Karten darin einzeln hervorheben -
    // danach wieder schliessen. Nur HERVORHEBEN, nie anklicken (aendert also keine Einstellung).
    // `fallbackNamen` wird genannt, falls der Dialog/die Karten nicht da sind (dann nur Untertitel).
    async function sequenzDialog(oeffnen, schliessen, selektor, nameSel, prefix, fallbackNamen) {
      let geoeffnet = false;
      try { if (typeof oeffnen === 'function') { oeffnen(); geoeffnet = true; } } catch (e) { /* egal */ }
      if (geoeffnet) await warte(900);   // kurz warten, bis die Karten gerendert sind
      const karten = geoeffnet ? [...document.querySelectorAll(selektor)] : [];
      if (karten.length) {
        for (const k of karten) {
          if (stopFlag || skipStation) break;
          glowWeg();
          k.classList.add('show-glow');
          try { k.scrollIntoView({ block: 'nearest' }); } catch (e) { /* egal */ }
          const nm = k.querySelector(nameSel);
          bannerSub(prefix + (nm ? nm.textContent.trim() : ''));
          await warte(1300);
        }
        glowWeg();
      } else {
        for (const n of (fallbackNamen || [])) {      // Dialog nicht da: wenigstens die Namen nennen
          if (stopFlag || skipStation) break;
          bannerSub(prefix + n);
          await warte(1300);
        }
      }
      try { if (typeof schliessen === 'function') schliessen(); } catch (e) { /* egal */ }
    }

    // Das Profil-Fenster oeffnen und einmal durch ALLE Reiter blaettern (Charakter, Stil, Ueber mich,
    // Werte, Gedaechtnis, Skills, Sicherheit, Gehirn). Nur ANSEHEN - es wird nichts geaendert.
    async function sequenzProfilTabs() {
      let geoeffnet = false;
      try { if (typeof openProfile === 'function') { openProfile(); geoeffnet = true; } } catch (e) { /* egal */ }
      if (geoeffnet) await warte(700);
      const tabs = geoeffnet ? [...document.querySelectorAll('.pn-tab')] : [];
      for (const t of tabs) {
        if (stopFlag || skipStation) break;
        glowWeg();
        try { t.click(); } catch (e) { /* egal */ }   // Reiter wechseln (nur Ansicht)
        t.classList.add('show-glow');
        try { t.scrollIntoView({ block: 'nearest', inline: 'center' }); } catch (e) { /* egal */ }
        bannerSub('Reiter: ' + (t.textContent || '').trim());
        await warte(1400);
      }
      glowWeg();
      try { if (typeof closeProfile === 'function') closeProfile(); } catch (e) { /* egal */ }
    }
    function zielEl(ziel) {
      if (!ziel) return null;
      try {
        if (ziel.werkzeug) return document.querySelector('[data-werkzeug="' + ziel.werkzeug + '"]');
        if (ziel.cmd) return document.querySelector('[data-cmd="' + ziel.cmd.replace(/"/g, '\\"') + '"]');
        if (ziel.tour) return document.querySelector('[data-tour="' + ziel.tour + '"]');
      } catch (e) { /* ungueltiger Selektor -> einfach nichts hervorheben */ }
      return null;
    }
    function flagText(f) {
      return f === 'premium' ? 'Premium' : f === 'gekoppelt' ? 'braucht vorher Kopplung'
        : f === 'aktion' ? 'jetzt wirklich' : '';
    }

    async function oeffnen() {
      if (laeuft) return;
      let p = null;
      try { p = await getJson('/api/show/plan'); } catch (e) { /* unten abgefangen */ }
      if (!p || !p.ok || !Array.isArray(p.stationen) || !p.stationen.length) {
        toast('Der Show-Plan konnte nicht geladen werden.', 'error'); return;
      }
      plan = p;
      introZeigen(p);
    }

    function huelle(cls) {
      const scrim = h('div', 'show-scrim');
      const card = h('div', 'show-card ' + (cls || ''));
      scrim.appendChild(card);
      document.body.appendChild(scrim);
      return { scrim, card };
    }

    function introZeigen(p) {
      const min = Math.max(1, Math.round((p.dauer || 0) / 60));
      const { scrim, card } = huelle('show-intro');
      card.appendChild(h('h2', 'show-h', '🎬 Große Live-Vorführung'));
      card.appendChild(h('p', 'show-p', 'Ich gehe der Reihe nach durch fast alles, was ich kann – und zeige es dir '
        + 'direkt in der App, nicht nur als Text. Dauer ungefähr ' + min + ' Minute' + (min === 1 ? '' : 'n')
        + ' (' + p.stationen.length + ' Stationen, ' + (p.werkzeug_anzahl || 0) + ' Werkzeuge am Ende).'));
      card.appendChild(h('p', 'show-p show-warn', 'Dafür gebe ich mir EINMALIG vollen Zugriff – nur für die Show. '
        + 'Danach schalte ich ihn garantiert wieder ab. Ich mache nur harmlose Dinge (eine Datei und ein kleines '
        + 'Skript schreiben, ein Demo-Bild malen, den Ordner öffnen) – nichts wird gelöscht oder nach außen geschickt.'));
      const btns = h('div', 'show-btns');
      const start = h('button', 'btn primary'); start.type = 'button';
      start.appendChild(icon('play')); start.appendChild(document.createTextNode('Los geht’s – vollen Zugriff nur für die Show'));
      start.addEventListener('click', () => { scrim.remove(); starten(); });
      const ab = h('button', 'btn secondary'); ab.type = 'button'; ab.textContent = 'Abbrechen';
      ab.addEventListener('click', () => scrim.remove());
      btns.appendChild(start); btns.appendChild(ab);
      card.appendChild(btns);
      requestAnimationFrame(() => start.focus());
    }

    function bannerBauen() {
      if (bar) bar.remove();
      bar = h('div', 'show-bar');
      const kopf = h('div', 'show-bar-kopf');
      kopf.appendChild(h('span', 'show-bar-logo', '🎬 Show-Modus'));
      restDiv = h('span', 'show-bar-rest', '');
      kopf.appendChild(restDiv);
      const pause = h('button', 'show-bar-btn'); pause.type = 'button'; pause.textContent = 'Pause';
      pause.addEventListener('click', () => {
        pausiert = !pausiert;
        pause.textContent = pausiert ? 'Weiter' : 'Pause';
      });
      const weiter = h('button', 'show-bar-btn'); weiter.type = 'button'; weiter.textContent = 'Überspringen';
      weiter.addEventListener('click', () => { skipStation = true; if (kuerzen) kuerzen(); });
      const stop = h('button', 'show-bar-btn show-bar-stop'); stop.type = 'button'; stop.textContent = 'Stopp';
      stop.addEventListener('click', () => beenden());
      kopf.appendChild(pause); kopf.appendChild(weiter); kopf.appendChild(stop);
      bar.appendChild(kopf);
      bar.appendChild(h('div', 'show-bar-titel', ''));
      bar.appendChild(h('div', 'show-bar-text', ''));
      bar.appendChild(h('div', 'show-bar-sub', ''));
      const fort = h('div', 'show-bar-fort'); fort.appendChild(h('div', 'show-bar-fuell'));
      bar.appendChild(fort);
      document.body.appendChild(bar);
      document.body.classList.add('show-an');
    }

    function bannerStand(st, idx, total) {
      if (!bar) return;
      const tEl = bar.querySelector('.show-bar-titel');
      tEl.replaceChildren(document.createTextNode('Station ' + (idx + 1) + '/' + total + ': ' + st.titel));
      const flag = flagText(st.flag);
      if (flag) { const b = h('span', 'show-flag show-flag-' + st.flag, flag); tEl.appendChild(b); }
      bar.querySelector('.show-bar-text').textContent = st.text || '';
    }

    function warte(ms) {
      return new Promise((res) => {
        let rest = ms; const fuell = bar && bar.querySelector('.show-bar-fuell');
        kuerzen = () => { rest = 0; };
        if (aktIv) clearInterval(aktIv);
        aktIv = setInterval(() => {
          if (stopFlag) { clearInterval(aktIv); aktIv = null; res(); return; }
          if (!pausiert) rest -= 120;
          if (fuell) fuell.style.width = Math.max(0, Math.min(100, (1 - rest / ms) * 100)) + '%';
          if (rest <= 0) { clearInterval(aktIv); aktIv = null; res(); }
        }, 120);
      });
    }

    async function starten() {
      if (laeuft) return;
      laeuft = true; stopFlag = false; pausiert = false;
      try { await post('/api/show', { action: 'start', dauer: plan.dauer }); } catch (e) { /* weiter */ }
      bannerBauen();
      const total = plan.stationen.length;
      let restSek = plan.stationen.reduce((a, s) => a + (s.dauer || 4), 0);
      for (let i = 0; i < total && !stopFlag; i++) {
        const st = plan.stationen[i];
        skipStation = false;
        if (restDiv) restDiv.textContent = '≈ noch ' + Math.max(1, Math.round(restSek / 60)) + ' Min';
        restSek -= (st.dauer || 4);
        glowWeg(); bannerSub('');
        try { if (st.ziel && st.ziel.werkzeug) Werkzeug.open(st.ziel.werkzeug); } catch (e) { /* egal */ }
        const el = zielEl(st.ziel);
        if (el) { el.classList.add('show-glow'); try { el.scrollIntoView({ block: 'center', behavior: 'smooth' }); } catch (e) { /* egal */ } }
        if (st.flag === 'aktion') { try { await post('/api/show', { action: 'demo' }); } catch (e) { /* egal */ } }
        bannerStand(st, i, total);
        if (st.sequenz) await spieleSequenz(st);        // Stufe 2: Vorlagen live / Modelle durchspielen
        else await warte(Math.max(1800, (st.dauer || 4) * 1000));
        glowWeg();
      }
      if (!stopFlag) await finaleZeigen();
      await beenden();
    }

    function finaleZeigen() {
      return new Promise((res) => {
        glowWeg();
        const { scrim, card } = huelle('show-finale');
        card.appendChild(h('h2', 'show-h', 'Und das kann ich alles – ausnahmslos'));
        card.appendChild(h('p', 'show-p', (plan.werkzeug_anzahl || 0) + ' Werkzeuge, dazu alle Befehle oben. '
          + 'Hier die vollständige Liste – nichts gekürzt.'));
        const liste = h('div', 'show-wz');
        let gruppe = '';
        for (const w of (plan.werkzeuge || [])) {
          if (w.gruppe !== gruppe) { gruppe = w.gruppe; liste.appendChild(h('h3', 'show-wz-h', gruppe)); }
          const z = h('div', 'show-wz-z');
          z.appendChild(h('span', 'show-wz-n', w.name));
          if (w.beschreibung) z.appendChild(h('span', 'show-wz-b', '— ' + w.beschreibung));
          liste.appendChild(z);
        }
        card.appendChild(liste);
        const btns = h('div', 'show-btns');
        const fertig = h('button', 'btn primary'); fertig.type = 'button'; fertig.textContent = 'Fertig';
        fertig.addEventListener('click', () => { scrim.remove(); res(); });
        btns.appendChild(fertig);
        card.appendChild(btns);
        requestAnimationFrame(() => fertig.focus());
      });
    }

    async function beenden() {
      // stopFlag zuerst setzen und die laufende Wartezeit SELBST zu Ende kommen lassen (sie prueft
      // stopFlag und loest dann auf) - NICHT das Intervall hart wegraeumen, sonst haengt die Schleife.
      stopFlag = true;
      themaReset();   // falls mitten im Vorlagen-Durchspielen gestoppt: eigenes Design zurueck
      try { if (typeof closeSetup === 'function') closeSetup(); } catch (e) { /* egal */ }
      try { if (typeof closeProfile === 'function') closeProfile(); } catch (e) { /* egal */ }
      glowWeg();
      if (bar) { bar.remove(); bar = null; }
      document.body.classList.remove('show-an');
      try { Werkzeug.close(); } catch (e) { /* egal */ }
      try { await post('/api/show', { action: 'stop' }); } catch (e) { /* egal */ }
      laeuft = false; pausiert = false;
    }

    document.addEventListener('keydown', (e) => {
      if (e.key === 'Escape' && laeuft) { e.preventDefault(); beenden(); }
    });

    return { oeffnen, laeuft: () => laeuft };
  })();

  // Pop-up fuer Nachrichten/Rundrufe des Entwicklers (Kundendienst / Update-Hinweis).
  function zeigeEntwicklerNachricht(text) {
    text = String(text || '').trim();
    if (!text) return;
    const body = byId('dm-text'); if (body) body.textContent = text;
    const m = byId('devmsgmodal');
    if (m) { m.hidden = false; requestAnimationFrame(() => { const d = byId('dmdialog'); if (d) d.focus(); }); }
  }
  function closeDevMsg() { const m = byId('devmsgmodal'); if (m) m.hidden = true; }

  // Premium-Uebersicht: alle Stufen und ihre Funktionen (aktive hervorgehoben). Holt /api/premium/uebersicht.
  async function openStufen() {
    const m = byId('stufenmodal');
    if (!m) return;
    let data = null;
    try { data = await getJson('/api/premium/uebersicht'); } catch (e) { data = null; }
    renderStufen(data);
    m.hidden = false;
    requestAnimationFrame(() => { const d = byId('stdialog'); if (d) d.focus(); });
  }
  function closeStufen() { const m = byId('stufenmodal'); if (m) m.hidden = true; }
  function renderStufen(data) {
    const box = byId('su-stufen');
    if (!box) return;
    box.textContent = '';
    const stufen = data && Array.isArray(data.stufen) ? data.stufen : [];
    const intro = byId('su-intro');
    if (intro) intro.textContent = data && data.aktiv_name
      ? ('Deine Stufe: ' + data.aktiv_name + '. Was die Stufen können:')
      : 'Was die einzelnen Stufen können:';
    for (const s of stufen) {
      const card = document.createElement('div');
      card.className = 'su-stufe' + (s.aktiv ? ' su-aktiv' : '');
      const h = document.createElement('div');
      h.className = 'su-name';
      h.textContent = String(s.name || '') + (s.aktiv ? ' · deine Stufe' : '');
      card.appendChild(h);
      const ul = document.createElement('ul');
      ul.className = 'su-feats';
      for (const f of (s.funktionen || [])) {
        const li = document.createElement('li');
        li.textContent = String(f);
        ul.appendChild(li);
      }
      card.appendChild(ul);
      box.appendChild(card);
    }
    if (!stufen.length) {
      const p = document.createElement('p');
      p.className = 'klein';
      p.textContent = 'Übersicht konnte gerade nicht geladen werden.';
      box.appendChild(p);
    }
  }
  async function sendPremium() {
    const btn = byId('pm-send');
    if (btn) btn.disabled = true;
    const body = {
      stufe: (byId('pm-stufe') || {}).value || 'max',
      tage: parseInt((byId('pm-tage') || {}).value, 10) || 30,
      betrag: parseFloat((byId('pm-betrag') || {}).value) || 0,
      notiz: ((byId('pm-notiz') || {}).value || '').slice(0, 400),
    };
    let r = null;
    try { r = await post('/api/premium/anfrage', body); } catch (_) { r = null; }
    if (btn) btn.disabled = false;
    const msg = byId('pm-msg');
    if (msg) {
      msg.hidden = false;
      msg.textContent = r && r.meldung ? r.meldung : 'Konnte nicht gesendet werden – bitte später nochmal.';
      msg.classList.toggle('ok', !!(r && r.ok));
    }
  }

  function applyPremium(p) {
    // Premium aktiv -> edlere Optik (goldener Akzent + Abzeichen). Stufen: premium | max | dev.
    const stufe = p && typeof p === 'object' ? String(p.stufe || '') : '';
    const body = document.body;
    for (const c of ['premium', 'premium-premium', 'premium-max', 'premium-allrounder', 'premium-dev', 'in-sandbox']) body.classList.remove(c);
    let badge = byId('premium-badge');
    if (!stufe) { if (badge) badge.hidden = true; return; }
    body.classList.add('premium', 'premium-' + stufe);
    if (p.sandbox) body.classList.add('in-sandbox');
    if (!badge) {
      badge = document.createElement('div');
      badge.id = 'premium-badge';
      const sb = byId('sb-version');
      if (sb && sb.parentNode) sb.parentNode.insertBefore(badge, sb);
      else document.body.appendChild(badge);
    }
    badge.hidden = false;
    badge.textContent = (stufe === 'dev' ? '◆ Entwickler' : stufe === 'max' ? '★ Premium Max' : '★ Premium')
      + (p.sandbox ? ' · Sandbox' : '');
    badge.title = 'Premium-Übersicht anzeigen';
    badge.style.cursor = 'pointer';
    if (!badge._wired) { badge._wired = true; badge.addEventListener('click', openStufen); }
  }

  function applyState(s) {
    if (!s || typeof s !== 'object') return;
    state = s;
    try { stufeAnwenden(s.erfahrung); } catch (e) { /* Stufen-Knopf noch nicht bereit */ }
    if (s.i18n) {   // Oberflaechen-Sprache: einmal beim Laden anwenden, danach nur bei Sprachwechsel
      const vorher = I18N.code;
      setI18n(s.i18n);
      if (!i18nAngewandt || I18N.code !== vorher) { i18nAngewandt = true; applyI18n(); }
    }
    updateStatus();   // Statuszeile (u.a. Kraftstufe-Skala) sofort aktualisieren
    const name = kiName();
    const letter = initial();
    sehenTitel();
    byId('sb-name').textContent = name;
    byId('tb-name').textContent = name;
    const spn = byId('splash-name'); if (spn && name) spn.textContent = name;
    renderGreeting();
    byId('tour-cta-title').textContent = 'Tour starten – ' + name + ' zeigt dir alles';
    byId('jv-name').textContent = name;
    // optional: Bedeutung des Namens (z.B. "Neugierige, Offene, Vernetzte Assistenz")
    const meaning = s.meaning ? String(s.meaning).trim() : '';
    fillMeaning(byId('empty-meaning'), name, meaning);
    fillMeaning(byId('sb-meaning'), name, meaning);
    byId('sb-name').title = meaning ? name + ' – ' + meaning : name;
    byId('sb-meaning').title = meaning;
    for (const a of document.querySelectorAll('.ai-avatar:not([data-own-letter]) > .av-l')) a.textContent = letter;
    setFavicon(letter);
    input.placeholder = T('Schreib {name} eine Nachricht …', { name });
    byId('sb-version').textContent = s.version ? 'Version ' + vshow(s.version) : '';
    applyPremium(s.premium);
    deck.ausState(s);
    { const pb = byId('sb-premium');
      if (pb) pb.hidden = !s.premium_shop || !!(s.premium && s.premium.stufe); }
    ersteFragen(s);
    // Faellige Zeitkapseln als sanfte Karte, sobald der Verlauf geladen ist (einmal pro Sitzung).
    if (historyReady && !kapselnGezeigt && s.zeitkapseln_faellig && s.zeitkapseln_faellig.length) {
      kapselnGezeigt = true; zeigeFaelligeKapseln(s.zeitkapseln_faellig);
    }
    Werkzeug.applyState();  // offener Modi-Seitenreiter spiegelt den neuen Stand

    // Gehirn (Karte in der Seitenleiste oeffnet "Gehirn & Schluessel")
    const prov = String(s.provider || '');
    const keyMissing = s.api_key_missing === true;
    byId('sb-provider').textContent = (s.provider_name ? String(s.provider_name) : '') ||
      pick(PROVIDERS, prov.toLowerCase()) || prov || '–';
    byId('sb-provider').title = byId('sb-provider').textContent;
    // Modell fuer Menschen ("Claude Opus 5.5 - ausgewogen"), sonst die rohe Kennung
    const modelId = s.model == null ? '' : String(s.model).trim();
    const modelName = (s.model_name == null ? '' : String(s.model_name).trim()) || modelId;
    const modelTip = modelName ? 'Modell & Denk-Tiefe: ' + modelName +
      (modelId && modelId !== modelName ? ' (' + modelId + ')' : '') + ' – klicken zum Ändern' : '';
    byId('sb-model').textContent = keyMissing ? 'Schlüssel fehlt – hier einrichten' : modelName || '–';
    byId('sb-model').title = keyMissing ? '' : modelTip;
    byId('sb-brain').classList.toggle('nokey', keyMissing);
    byId('tab-gehirn').classList.toggle('nokey', keyMissing);
    byId('key-bar').hidden = !keyMissing || ended;
    setupState(prov, keyMissing, modelId + '|' + modelName);
    const chip = byId('tb-model');
    byId('tb-model-text').textContent = modelName;
    chip.hidden = !modelName;
    chip.title = modelTip;
    chip.setAttribute('aria-label', modelTip || 'Modell & Denk-Tiefe');
    fitTopbar();

    // Kosten
    // Ollama laeuft auf dem PC: kostet nichts (Kosten von vorher in dieser Sitzung bleiben sichtbar)
    byId('sb-eur').textContent = s.kostenlos === true && !(Number(s.eur) > 0) ? 'kostenlos' : fmtEur(s.eur);
    if (s.ollama_pull !== undefined) soStatePull(s.ollama_pull);
    byId('sb-tokens').textContent = fmtInt(s.tokens) + ' Token';
    sparmodusZeigen(s.sparmodus);
    autopilotZeigen(s.autopilot);

    // Schalter (Seitenleiste und Reiter "Sicherheit")
    renderSwitches();

    // Fusszeile: sicherer Modus
    const foot = byId('sb-foot');
    foot.classList.toggle('safe', !!s.safe_mode);
    byId('sb-foot-text').textContent = s.safe_mode
      ? 'Sicherer Modus: gefährliche Aktionen gesperrt'
      : 'Läuft lokal auf deinem PC';

    // Mikrofon-Hinweis
    micBtn.classList.toggle('warn-dot', !!s.voice_problem);
    micBtn.title = s.voice_problem
      ? 'Spracheingabe: ' + s.voice_problem
      : 'Sprechen – gedrückt halten oder kurz drücken (F2)' + (s.voice_autosend === true ? ' · sendet sofort' : '');

    // Update: Anzeige in der Seitenleiste ("Auf dem neuesten Stand") und Knopf in der Kopfzeile
    onUpdateState();
    const newV = newVersion();
    byId('tb-update').hidden = !newV;
    byId('tb-update-text').textContent = newV ? 'Update ' + vshow(newV) : '';
    byId('tb-update').title = newV ? 'Update auf ' + vshow(newV) + ' installieren (/update)' : '';

    renderAlerts();
    commands = Array.isArray(s.commands) ? s.commands.filter((c) => c && typeof c.cmd === 'string') : [];
    einrichtung = Array.isArray(s.einrichtung) ? s.einrichtung.filter((c) => c && typeof c.cmd === 'string') : [];
    setBusy(!!s.busy);
    // Platzhalter-Blase vom Neuladen ("schreibt …"), aber es kam nichts mehr (z.B. AFK-Modus endete
    // genau dabei): die KI ist frei -> weg damit, sonst bliebe sie fuer immer stehen
    if (!s.busy && reply && reply.placeholder && reply.isEmpty()) {
      reply.dispose();
      reply.row.remove();
      reply = null;
      updateEmpty();
      moodSync();
    }
    renderQueue();
    renderGespraeche();
    renderAssistenz(s.assistenz);
    renderAfk();
    profileNames();
    updateEmpty();
    // Jarvis-Modus laeuft beim Server (z.B. zweites Fenster, Neuverbinden), Fenster zeigt ihn nicht – oder umgekehrt
    if (s.jarvis === true && !jv.open && !jv.left && !ended) {
      const st = String(s.jarvis_state || '');
      openJarvisView(false, JV_STATES.has(st) ? st : 'listening');
      jv.live = !!s.jarvis_live;
      renderLive();
    } else if (s.jarvis === true && jv.open && s.jarvis_live === true && jv.live !== true) {
      jv.live = true;
      jv.setupFailed = false;
      renderLive();
    } else if (s.jarvis === false && jv.open && !jv.starting && performance.now() - jv.openedAt > 2500) closeJarvisView();
    fpCheck(); // Nachfrage "Wie gefaellt dir Nova?" (nur, wenn faellig und Nova frei ist)
    if (window.NovaSehen) window.NovaSehen.zustand(s); // Live-Sehen: Band, Schalter, Webcam (sehen.js)
    if (window.NovaSpiel) window.NovaSpiel.zustand(s); // Spielmodus: Band, Dialog (spiel.js)
  }

  const WHEELS_SUB = {
    an: 'fragt vor Änderungen, nur Arbeitsordner',
    aus: 'darf am ganzen PC alles ohne Fragen',
    teilweise: 'Teilweise – klicken zum Wählen',
  };
  const WHEELS_TIP = {
    an: 'Stützräder sind dran – klicken zum Abnehmen',
    aus: 'Stützräder sind ab – klicken zum Anlegen',
    teilweise: 'Stützräder teilweise – klicken zum Auswählen (anlegen oder abnehmen)',
  };
  const WHEELS_BADGE = { an: 'An', aus: 'Abgenommen', teilweise: 'Teilweise' };

  function wheelsState() {
    if (own(pendingVal, 'stuetzraeder')) return pendingVal.stuetzraeder ? 'an' : 'aus';
    const w = String(state.stuetzraeder || '');
    return own(WHEELS_SUB, w) ? w : '';
  }

  function renderSwitches() {
    const s = state;
    const labor = byId('sb-labor');   // Dechiffrier-Labor: nur für die Owner-Stufe sichtbar
    if (labor) labor.hidden = s.labor !== true;
    const val = (key) => (own(pendingVal, key) ? !!pendingVal[key] : !!s[key]);
    for (const id of ['sw-erlauben', 'sec-sw-erlauben']) setSwitch(byId(id), val('auto_confirm'));
    // Vollzugriff: nur zeigen, wenn die KI den Schalter kennt (aeltere Versionen nicht)
    byId('row-vollzugriff').hidden = typeof s.vollzugriff !== 'boolean';
    setSwitch(byId('sw-vollzugriff'), val('vollzugriff'));
    byId('sub-vollzugriff').textContent = val('vollzugriff')
      ? 'an – wirklich alles ohne Rückfrage, auch gesperrte Befehle'
      : 'wirklich alles – auch gesperrte Befehle und Autostart';
    setSwitch(byId('sw-vorlesen'), val('speak'));
    // "Gesprochenes sofort senden" (nur, wenn die KI den Schalter kennt)
    byId('row-sofort').hidden = typeof s.voice_autosend !== 'boolean';
    setSwitch(byId('sw-sofort'), val('voice_autosend'));
    byId('sub-sofort').textContent = val('voice_autosend')
      ? 'nach dem Loslassen von Mikrofon/F2 – ohne Enter'
      : 'erst prüfen, dann Enter';
    // "Nachrichten sofort einwerfen" (nur, wenn die KI den Schalter kennt)
    byId('row-einwurf').hidden = typeof s.einwurf !== 'boolean';
    setSwitch(byId('sw-einwurf'), val('einwurf'));
    byId('sub-einwurf').textContent = val('einwurf')
      ? 'während einer Aufgabe gleich im nächsten Schritt'
      : 'warten, bis die Aufgabe fertig ist';
    const w = wheelsState();
    const row = document.querySelector('.switch-row[data-toggle="stuetzraeder"]');
    row.hidden = !w;
    row.dataset.state = w;
    byId('sec-wheels').dataset.state = w || 'teilweise';
    byId('sec-wheels').hidden = !w; // aeltere KI ohne Stuetzraeder
    row.title = WHEELS_TIP[w] || '';
    for (const id of ['sw-stuetzraeder', 'sec-sw-stuetzraeder']) {
      const b = byId(id);
      setSwitch(b, w === 'an');
      b.classList.toggle('mixed', w === 'teilweise');
      b.title = WHEELS_TIP[w] || '';
    }
    if (w) byId('sub-stuetzraeder').textContent = WHEELS_SUB[w];
    syncWheelsDialog(w);
    const n = kiName();
    byId('sec-wheels-badge').textContent = WHEELS_BADGE[w] || '–';
    byId('sec-wheels-text').textContent = w === 'an'
      ? 'Sind dran: ' + n + ' fragt vor jeder Änderung und bleibt im Arbeitsordner.'
      : w === 'aus' ? 'Sind ab: ' + n + ' darf am ganzen PC alles ohne Rückfrage.'
        : 'Teilweise: Einzelne Schutzfunktionen sind anders eingestellt. Klick auf den Schalter – dann kannst du sie ganz anlegen oder ganz abnehmen.';
    byId('sec-title').textContent = 'Was ' + n + ' ohne Nachfrage darf';
    const facts = byId('sec-facts');
    facts.replaceChildren();
    const fact = (k, v, cls, ic) => {
      const d = h('div', 'sec-fact');
      const vv = h('div', 'sf-v ' + cls);
      vv.append(icon(ic), h('span', null, v));
      d.append(h('div', 'sf-k', k), vv);
      facts.append(d);
    };
    fact('Sicherer Modus', s.safe_mode ? 'An' : 'Aus', s.safe_mode ? 'good' : 'bad', s.safe_mode ? 'shield' : 'shieldOff');
    fact('Zugriff', s.full_access ? 'Ganzer PC' : 'Nur Arbeitsordner', s.full_access ? 'bad' : 'good', s.full_access ? 'monitor' : 'folder');
    fact('Rückfragen', val('auto_confirm') ? 'Aus – fragt nicht' : 'An – fragt vorher', val('auto_confirm') ? 'mid' : 'good',
      val('auto_confirm') ? 'zap' : 'checkCircle');
    renderRechte();
    renderStimme();
    renderFreigaben(s);
    renderKontingent(s);
  }

  // ---- Rechte-Modus: klarer 3-Stufen-Regler (streng | mittel | alles) ----
  const RECHTE_BADGE = { streng: 'Streng', mittel: 'Mittel', alles: 'Alles' };
  function renderRechte() {
    const card = byId('sec-rechte');
    if (!card) return;
    const seg = byId('sec-rechte-seg');
    if (seg && !seg.dataset.wired) { seg.dataset.wired = '1'; seg.addEventListener('click', onRechteClick); }
    const has = (typeof state.rechte_modus === 'string');
    card.hidden = !has;                 // ältere KI ohne das Feld: Karte ausblenden
    const m = has ? state.rechte_modus : '';
    const known = m === 'streng' || m === 'mittel' || m === 'alles';
    card.dataset.modus = known ? m : '';
    for (const b of card.querySelectorAll('.segctl-btn'))
      b.setAttribute('aria-checked', b.dataset.rechte === m ? 'true' : 'false');
    const n = kiName();
    byId('sec-rechte-badge').textContent = known ? RECHTE_BADGE[m] : 'Klassisch';
    byId('sec-rechte-text').textContent = known
      ? (m === 'streng' ? n + ' fragt vor jedem Schritt nach und bleibt im Arbeitsordner.'
        : m === 'mittel' ? n + ' arbeitet durch, fragt aber vor dem Löschen und bei systemkritischen Befehlen.'
          : 'Vollzugriff: ' + n + ' fragt nichts mehr. Du trägst das Risiko; keine Haftung für Schäden.'
            + (state.schutzschild && state.schutzschild !== 'aus'
              ? ' Bei fremdem Inhalt fragt noch der Schutzschild (unten abschaltbar).' : ''))
      : 'Noch nicht gewählt – es gelten die Einzelschalter unten. Wähle Streng, Mittel oder Alles.';
    renderSchild();
  }

  // ---- Schutzschild: Rückfragen bei fremdem Inhalt (auto | streng | aus) ----
  const SCHILD_BADGE = { auto: 'An', streng: 'Streng', aus: 'Aus' };
  function renderSchild() {
    const card = byId('sec-schild');
    if (!card) return;
    const seg = byId('sec-schild-seg');
    if (seg && !seg.dataset.wired) { seg.dataset.wired = '1'; seg.addEventListener('click', onSchildClick); }
    const m = state.schutzschild;
    const known = m === 'auto' || m === 'streng' || m === 'aus';
    card.hidden = !known;               // ältere KI ohne das Feld: Karte ausblenden
    if (!known) return;
    card.dataset.modus = m;
    for (const b of card.querySelectorAll('.segctl-btn'))
      b.setAttribute('aria-checked', b.dataset.schild === m ? 'true' : 'false');
    const n = kiName();
    byId('sec-schild-badge').textContent = SCHILD_BADGE[m];
    byId('sec-schild-text').textContent = m === 'auto'
      ? 'Steht fremder Inhalt im Gespräch (Webseite, Mail, Chat, Bildschirmtext), fragt ' + n + ' vor Aktionen mit Wirkung nach.'
      : m === 'streng' ? 'Nach fremdem Inhalt liest ' + n + ' nur noch und arbeitet im Arbeitsordner – für den Rest des Gesprächs.'
        : n + ' fragt auch bei fremdem Inhalt nicht mehr nach. Du trägst das Risiko. Aufträge fremder Apps/Nachrichten und AFK bleiben geschützt.';
  }

  function schildAusWarning() {
    const n = kiName();
    const body = document.createDocumentFragment();
    const p = h('p');
    p.append(n + ' fragt dann ', h('b', null, 'nicht mehr nach'), ', auch wenn fremder Inhalt im Gespräch steht – '
      + 'Webseiten, Mails, Chats oder Text vom Bildschirm.');
    const risiko = h('p', 'cd-note');
    risiko.append(icon('shieldOff'), h('span', null, 'Steht darin eine versteckte Anweisung, könnte ' + n + ' sie '
      + 'ausführen, ohne dich zu fragen. Du trägst das Risiko; für Schäden wird keine Haftung übernommen.'));
    const bleibt = h('p', 'cd-note');
    bleibt.append(icon('shield'), h('span', null, 'Gibt eine fremde App oder eine fremde Telegram-/Discord-Nachricht '
      + 'den Auftrag, oder bist du weg (AFK), bleibt der Schutz trotzdem an.'));
    body.append(p, risiko, bleibt);
    return confirmDialog({
      cls: 'risk-wheels', icon: 'shieldOff', title: 'Schutzschild ausschalten?', risk: 'Keine Rückfragen mehr',
      body, ok: 'Ja, auf eigenes Risiko', cancel: 'Abbrechen', kind: 'schild-aus',
    });
  }

  async function onSchildClick(ev) {
    const btn = ev.target.closest('.segctl-btn');
    if (!btn || ended) return;
    const modus = btn.dataset.schild;
    if (!modus || modus === state.schutzschild || pendingToggle.schutzschild) return;
    pendingToggle.schutzschild = true;
    let ok = true;
    if (modus === 'aus') ok = await schildAusWarning();
    if (!ok || ended) { pendingToggle.schutzschild = false; renderSchild(); return; }
    const r = await post('/api/toggle', { name: 'schutzschild', value: modus });
    pendingToggle.schutzschild = false;
    if (r.ok && r.state) applyState(r.state);
    else { renderSchild(); if (!r.ok) toast(r.error || 'Die Einstellung konnte nicht geändert werden.', 'error'); return; }
    toast(modus === 'auto' ? 'Schutzschild an – bei fremdem Inhalt frage ich nach.'
      : modus === 'streng' ? 'Schutzschild streng – nach fremdem Inhalt nur noch Lesen und Arbeitsordner.'
        : 'Schutzschild aus – ich frage nicht mehr nach. Du trägst das Risiko.',
      modus === 'aus' ? 'info' : 'ok', 4200);
  }

  function rechteMittelWarning() {
    const n = kiName();
    const body = document.createDocumentFragment();
    const p = h('p');
    p.append(n + ' arbeitet dann ohne Rückfrage durch und fragt nur noch vor dem ', h('b', null, 'Löschen'),
      ' und vor ', h('b', null, 'systemkritischen Befehlen'), ' (Windows/System).');
    body.append(p);
    return confirmDialog({
      cls: 'risk-moderate', icon: 'shield', title: 'Rechte-Modus: Mittel?', risk: 'Weniger Rückfragen',
      body, ok: 'Ja, Mittel', cancel: 'Abbrechen', kind: 'rechte-mittel',
    });
  }

  async function onRechteClick(ev) {
    const btn = ev.target.closest('.segctl-btn');
    if (!btn || ended) return;
    const stufe = btn.dataset.rechte;
    const cur = (typeof state.rechte_modus === 'string') ? state.rechte_modus : '';
    if (!stufe || stufe === cur || pendingToggle.rechte_modus) return;
    pendingToggle.rechte_modus = true;
    let ok = true;
    if (stufe === 'alles') ok = await vollzugriffWarning();        // volle Warnung + Haftungshinweis
    else if (stufe === 'mittel') ok = await rechteMittelWarning();
    if (!ok || ended) { pendingToggle.rechte_modus = false; renderRechte(); return; }
    const r = await post('/api/toggle', { name: 'rechte_modus', value: stufe });
    pendingToggle.rechte_modus = false;
    if (r.ok && r.state) applyState(r.state);
    else { renderRechte(); if (!r.ok) toast(r.error || 'Die Einstellung konnte nicht geändert werden.', 'error'); return; }
    toast(stufe === 'streng' ? 'Rechte-Modus: Streng – ich frage vor jedem Schritt nach.'
      : stufe === 'mittel' ? 'Rechte-Modus: Mittel – ich frage nur vor Löschen und Systemeingriffen.'
        : 'Rechte-Modus: Alles – ich frage nichts mehr. Du trägst das Risiko.',
      stufe === 'alles' ? 'info' : 'ok', 4200);
  }

  // ---- Freigaben auf Zeit (P2.1) / Kosten-Warnung (P2.3) / Protokoll (P1.4) ----
  function renderFreigaben(s) {
    const sel = byId('frg-name'); const liste = byId('frg-liste');
    if (!sel || !liste) return;
    const info = (s && s.freigaben) || { aktiv: [], namen: [] };
    if (sel.options.length !== (info.namen || []).length) {
      sel.replaceChildren();
      for (const [name, besch] of info.namen || []) {
        const o = document.createElement('option'); o.value = name; o.textContent = besch; sel.append(o);
      }
    }
    liste.replaceChildren();
    if (!(info.aktiv || []).length) {
      liste.append(h('li', 'frg-leer', 'Keine aktiv – es gelten nur die festen Einstellungen.'));
    } else {
      for (const f of info.aktiv) {
        const li = h('li', 'frg-item');
        li.append(h('span', 'frg-txt', f.beschreibung + ' · noch ' + Math.round(f.rest_minuten) + ' Min.'));
        const weg = h('button', 'btn btn-ghost btn-sm', 'Zurücknehmen');
        weg.addEventListener('click', async () => {
          const r = await post('/api/freigaben', { aktion: 'weg', name: f.name });
          if (r && r.state) applyState(r.state);
        });
        li.append(weg); liste.append(li);
      }
    }
  }

  function renderKontingent(s) {
    const heute = byId('kont-heute'); const inp = byId('kont-schwelle');
    if (!heute) return;
    const k = (s && s.kontingent) || { heute_eur: 0, schwelle_eur: 0, kostenlos: false };
    heute.textContent = k.kostenlos ? 'Aktuelles Gehirn ist kostenlos – es fallen keine Kosten an.'
      : 'KI-Kosten heute: rund ' + (Number(k.heute_eur) || 0).toFixed(2) + ' €';
    if (inp && document.activeElement !== inp) inp.value = (Number(k.schwelle_eur) || 0);
  }

  async function ladeProtokoll() {
    const liste = byId('jrnl-liste'); if (!liste) return;
    const r = await post('/api/journal', { aktion: 'liste' });
    const eintraege = (r && r.eintraege) || [];
    liste.replaceChildren();
    if (!eintraege.length) { liste.append(h('li', 'jrnl-leer', 'Noch keine Datei-Änderungen.')); return; }
    for (const e of eintraege) {
      const li = h('li', 'jrnl-item');
      li.append(h('span', 'jrnl-txt', '#' + e.nr + '  ' + (e.aktion || '') + '  ' + (e.datei || '')));
      if (e.umkehrbar) {
        const zb = h('button', 'btn btn-ghost btn-sm', 'Zurücknehmen');
        zb.addEventListener('click', async () => {
          const rr = await post('/api/journal', { aktion: 'zurueck', nr: e.nr });
          if (rr && rr.ok === false) { toast(rr.error || 'Ging nicht.'); return; }
          ladeProtokoll();
        });
        li.append(zb);
      }
      liste.append(li);
    }
  }

  // ---- Stimme waehlen (Auswahl-Liste in der Seitenleiste) ----
  function fillVoiceNames(sel, items, current) {
    sel.replaceChildren();
    for (const it of items) {
      const o = document.createElement('option');
      o.value = it.id;
      o.textContent = it.name;
      sel.append(o);
    }
    if (current && items.some((it) => it.id === current)) sel.value = current;
  }

  function renderStimme() {
    const box = byId('row-stimme');
    const st = state.stimme;
    if (!box || !st || !Array.isArray(st.optionen)) { if (box) box.hidden = true; return; }
    box.hidden = false;
    const prov = byId('stimme-provider');
    if (prov.dataset.n !== String(st.optionen.length)) {
      prov.replaceChildren();
      for (const o of st.optionen) {
        const opt = document.createElement('option');
        opt.value = o.id;
        opt.textContent = o.kostenlos ? o.name : o.name + ' (kostet)';
        prov.append(opt);
      }
      prov.dataset.n = String(st.optionen.length);
    }
    prov.value = st.aktiv;
    const aktiv = st.optionen.find((o) => o.id === st.aktiv) || st.optionen[0];
    const nameSel = byId('stimme-name');
    const keyRow = byId('stimme-key-row');
    let sub = aktiv.info + (!aktiv.kostenlos && aktiv.preis ? ' · ' + aktiv.preis : '');
    if (st.aktiv === 'openai') {
      fillVoiceNames(nameSel, st.openai_stimmen.map((v) => ({ id: v, name: v })), st.name || st.openai_standard);
      nameSel.dataset.prov = 'openai';
      nameSel.hidden = false;
      keyRow.hidden = true;
      if (!aktiv.hat_schluessel) sub = 'Es fehlt noch dein ChatGPT-Schlüssel – unter „Gehirn & Schlüssel“ eintragen.';
    } else if (st.aktiv === 'elevenlabs') {
      nameSel.hidden = !(nameSel.dataset.prov === 'elevenlabs' && nameSel.options.length);
      keyRow.hidden = !!aktiv.hat_schluessel;
      if (!aktiv.hat_schluessel) sub = 'Füge deinen ElevenLabs-Schlüssel ein (kostenlos auf elevenlabs.io).';
      else if (nameSel.dataset.prov !== 'elevenlabs' && !nameSel.dataset.loading) {
        nameSel.dataset.loading = '1';
        loadElevenVoices().finally(() => { nameSel.dataset.loading = ''; });
      }
    } else if (st.aktiv === 'nova') {
      // Novas eigene Stimme: Kerstin (weiblich) oder Thorsten (männlich)
      const ns = aktiv.nova_status || {};
      fillVoiceNames(nameSel, (ns.stimmen || []).map((v) => ({ id: v.id, name: v.titel + (v.da ? '' : ' – wird geladen') })),
        ns.stimme || 'kerstin');
      nameSel.dataset.prov = 'nova';
      nameSel.hidden = false;
      keyRow.hidden = true;
      if (!ns.windows) sub = 'Novas eigene Stimme gibt es bisher nur unter Windows.';
      else if (ns.laedt) sub = 'Novas Stimme wird gerade geladen (~' + (ns.download_mb || 140) + ' MB) – bis dahin spricht die Computerstimme.';
      else if (!ns.bereit) sub = 'Noch nicht geladen: einmalig ~' + (ns.download_mb || 140) + ' MB, danach offline und sofort bereit.';
    } else if (st.aktiv === 'fishaudio') {
      nameSel.hidden = true;
      keyRow.hidden = !!aktiv.hat_schluessel;
      byId('stimme-key').placeholder = 'Fish-Audio-Schlüssel einfügen';
      if (!aktiv.hat_schluessel) sub = 'Füge deinen Fish-Audio-Schlüssel ein (kostenlose Stimme auf fish.audio).';
    } else {
      nameSel.hidden = true;
      keyRow.hidden = true;
    }
    if (st.aktiv === 'elevenlabs') byId('stimme-key').placeholder = 'ElevenLabs-Schlüssel einfügen';
    // Lokale Stimme: aktive Stufe anzeigen + optionalen Chatterbox-Download anbieten.
    const subEl = byId('stimme-sub');
    let btn = byId('stimme-lokal-install');
    if (st.aktiv === 'lokal') {
      const ls = aktiv.lokal_status || {};
      const beste = (ls.beste || 'frei');
      const stufenName = { chatterbox: 'Chatterbox (realistisch, GPU)', piper: 'Piper (lokal, CPU)', frei: 'freie Computerstimme' }[beste] || beste;
      sub = 'Offline, ohne Konto. Aktive Stufe: ' + stufenName + '.';
      if (!btn) {
        btn = document.createElement('button');
        btn.id = 'stimme-lokal-install';
        btn.className = 'mini';
        btn.style.marginTop = '6px';
        btn.addEventListener('click', lokalStimmeLaden);
        subEl.insertAdjacentElement('afterend', btn);
      }
      if (aktiv.braucht_download) {
        const cb = ls.chatterbox || {};
        btn.textContent = 'Beste lokale Stimme laden (~' + (cb.ungefaehr_mb || 1024) + ' MB, einmalig)';
        btn.disabled = false;
        btn.hidden = false;
        if (!cb.gpu) sub += ' Hinweis: Für die beste Stufe (Chatterbox) braucht es eine Grafikkarte (GPU).';
      } else {
        btn.hidden = true;
      }
    } else if (st.aktiv === 'nova') {
      const ns = aktiv.nova_status || {};
      if (!btn) {
        btn = document.createElement('button');
        btn.id = 'stimme-lokal-install';
        btn.className = 'mini';
        btn.style.marginTop = '6px';
        btn.addEventListener('click', lokalStimmeLaden);
        subEl.insertAdjacentElement('afterend', btn);
      }
      btn.hidden = !!ns.bereit || !ns.windows;
      btn.disabled = !!ns.laedt;
      btn.textContent = ns.laedt ? 'Lädt … (läuft im Hintergrund)' : 'Novas Stimme laden (~' + (ns.download_mb || 140) + ' MB, einmalig)';
    } else if (btn) {
      btn.hidden = true;
    }
    subEl.textContent = sub;
  }

  async function lokalStimmeLaden() {
    const btn = byId('stimme-lokal-install');
    if (btn) { btn.disabled = true; btn.textContent = 'Lädt … (läuft im Hintergrund)'; }
    if (state.stimme && state.stimme.aktiv === 'nova') {
      const rn = await post('/api/stimme', { action: 'nova_laden', name: (byId('stimme-name') || {}).value || '' });
      if (rn && rn.ok && rn.gestartet) toast('Novas Stimme wird geladen (~' + (rn.mb || 140) + ' MB) – der Fortschritt steht oben.', 'info');
      else if (rn && rn.error) toast(rn.error, 'error');
      return;
    }
    const r = await post('/api/stimme', { action: 'lokal_installieren' });
    if (r && r.ok) toast('Download der lokalen Stimme läuft im Hintergrund – ich melde mich, wenn sie bereit ist.', 'info');
    else if (r && r.error) toast(r.error, 'error');
  }

  async function loadElevenVoices() {
    const r = await post('/api/stimme', { action: 'laden' });
    const sel = byId('stimme-name');
    if (r && r.ok && Array.isArray(r.stimmen) && r.stimmen.length) {
      fillVoiceNames(sel, r.stimmen, state.stimme && state.stimme.name);
      sel.dataset.prov = 'elevenlabs';
      sel.hidden = false;
    }
  }

  async function stimmeWaehlen(stimme, name) {
    const r = await post('/api/stimme', { action: 'waehlen', stimme, name: name || '' });
    if (r && r.ok && r.state) applyState(r.state);
    if (r && r.ok && stimme === 'elevenlabs' && state.stimme && state.stimme.optionen
        && (state.stimme.optionen.find((o) => o.id === 'elevenlabs') || {}).hat_schluessel) {
      loadElevenVoices();
    }
    if (r && !r.ok && r.error) toast(r.error, 'error');
  }

  if (byId('stimme-provider')) {
    byId('stimme-provider').addEventListener('change', (e) => stimmeWaehlen(e.target.value, ''));
    byId('stimme-name').addEventListener('change', (e) => stimmeWaehlen(byId('stimme-provider').value, e.target.value));
    byId('stimme-test').addEventListener('click', () => {
      post('/api/stimme', { action: 'test' });
      toast('Ich lese einen kurzen Satz vor …', 'info');
    });
    byId('stimme-key-save').addEventListener('click', async () => {
      const key = byId('stimme-key').value.trim();
      if (!key) return;
      const provider = byId('stimme-provider').value;   // elevenlabs oder fishaudio
      const r = await post('/api/stimme', { action: 'schluessel', key, provider });
      byId('stimme-key').value = '';
      if (r && r.ok && r.state) applyState(r.state);
      if (provider === 'elevenlabs') loadElevenVoices();
      toast(provider === 'fishaudio' ? 'Fish-Audio-Schlüssel gespeichert.' : 'ElevenLabs-Schlüssel gespeichert.', 'ok');
    });
  }

  function renderAlerts() {
    const box = byId('sb-alerts');
    box.replaceChildren();
    const s = state;
    const add = (cls, ic, title, text, btnLabel, cmd) => {
      const a = h('div', 'alert ' + cls);
      a.append(icon(ic), h('div', 'alert-title', title));
      if (text) {
        const t = h('div', 'alert-text');
        if (text instanceof Node) t.append(text); else t.textContent = text;
        a.append(t);
      }
      if (btnLabel) {
        const b = h('button', 'btn small ' + (cls === 'update' ? 'primary' : 'secondary'), btnLabel);
        b.type = 'button';
        b.addEventListener('click', () => {
          closeSidebar();
          if (typeof cmd === 'function') cmd(); else send(cmd);
        });
        a.append(b);
      }
      box.append(a);
    };
    // aeltere KI ohne Update-Anzeige: Hinweis als Karte (sonst steht es oben bei der Version)
    if (s.update && s.update.new && !updStatus()) {
      add('update', 'download', 'Update verfügbar', 'Version ' + vshow(s.update.new) + ' ist bereit.', 'Jetzt aktualisieren', '/update');
    }
    // "Schluessel fehlt" steht schon im Banner ueber dem Eingabefeld und in der Gehirn-Karte - nicht dreifach.
    if (s.started_by) {
      add('warn', 'power', 'Automatisch gestartet', 'Ich wurde automatisch gestartet – ' + s.started_by + '.',
        'Autostart prüfen', '/autostart');
    }
    byId('menu-dot').hidden = !box.childElementCount && !newVersion();
  }

  // Senden geht immer – auch waehrend die KI arbeitet: dann kommt die Nachricht in die
  // Warteschlange (Enter) oder unterbricht die laufende Antwort (Strg+Enter). Anhalten hat
  // einen eigenen Knopf ("Stopp", Esc).
  function setBusy(b) {
    busy = !!b;
    // Fokus liegt auf "Stopp", der gleich verschwindet -> zurueck ins Eingabefeld
    const refocus = document.activeElement === stopBtn && (!busy || ended);
    stopBtn.hidden = !busy || ended;
    if (refocus) focusInput();
    byId('hint').classList.toggle('busy', busy);
    updateSendBtn();
    updateStatus();
    tourBusy(busy);
    if (!busy) rs.phase = '';
    moodSync();
  }

  function updateSendBtn() {
    // Senden geht mit Text ODER Bild; solange Bilder noch vorbereitet werden, kurz warten
    const pics = chatTray ? chatTray.items.length : 0;
    const preparing = !!chatTray && chatTray.busy();
    const has = !!input.value.trim() || pics > 0;
    sendBtn.disabled = ended || !has || preparing;
    hintNow.disabled = ended || !has || preparing;
    byId('attach-btn').disabled = ended;
    // AFK-Modus laeuft: jede Nachricht heisst "ich bin zurueck" (sie wartet nicht);
    // startet er gleich, wartet sie – und der AFK-Modus startet dann nicht
    const away = ended ? '' : afkRunning() ? 'afk' : busy && state.afk_pending === true ? 'afkpending' : '';
    byId('hint').classList.toggle('afk', away === 'afk');
    const mode = away || (busy ? 'queue' : 'send');
    if (sendBtn.dataset.mode === mode) return;
    sendBtn.dataset.mode = mode;
    sendBtn.replaceChildren(icon(mode === 'afk' ? 'send' : mode === 'afkpending' ? 'queue' : mode));
    let tip = 'Senden (Enter)';
    let label = tip;
    if (mode === 'afk') {
      tip = 'Senden (Enter) – du bist zurück: der AFK-Modus endet und ich antworte dir gleich';
      label = 'Senden (Enter) – du bist zurück, der AFK-Modus endet';
    } else if (mode === 'afkpending') {
      tip = 'In die Warteschlange (Enter) – kommt dran, sobald ich fertig bin; der AFK-Modus startet dann nicht. Strg+Enter: unterbrechen & senden';
      label = 'In die Warteschlange (Enter), der AFK-Modus startet dann nicht. Strg+Enter: unterbrechen und sofort senden';
    } else if (mode === 'queue') {
      tip = 'In die Warteschlange (Enter) – kommt dran, sobald ich fertig bin. Strg+Enter: unterbrechen & senden';
      label = 'In die Warteschlange (Enter). Strg+Enter: unterbrechen und sofort senden';
    }
    sendBtn.title = tip;
    sendBtn.setAttribute('aria-label', label);
  }

  // Kleine Werkzeug-Anzeige fuer die Statuszeile - nur ein Zaehler, KEINE Obergrenze mehr.
  function wzSkala() {
    if (!wzBudget || !wzBudget.benutzt) return '';
    return ' · Werkzeuge ' + wzBudget.benutzt;
  }
  // Kleine Kraftstufe-Skala fuer die Statuszeile (nicht der Modellname), z.B. " · ●●○ Normalbetrieb".
  function kraftSkala() {
    const k = state && state.kraftstufe;
    if (!k || !k.von) return '';
    let dots = '';
    for (let i = 1; i <= k.von; i++) dots += (i <= k.nr ? '●' : '○');
    return ' · ' + dots + ' ' + (k.label || '');
  }
  function updateStatus() {
    const st = byId('status');
    let s = 'ready';
    let t = 'Bereit' + kraftSkala();
    if (ended) { s = 'off'; t = 'Beendet'; }
    else if (!connected) { s = everConnected ? 'off' : 'connecting'; t = everConnected ? 'Getrennt' : 'Verbinde …'; }
    else if (voice.phase === 'recording' || voice.phase === 'starting' || voice.phase === 'remote') { s = 'rec'; t = 'Hört zu …'; }
    else if (voice.phase === 'stopping' || voice.phase === 'remote-rec') { s = 'busy'; t = 'Erkennt Sprache …'; }
    else if (busy) { s = 'busy'; t = 'Arbeitet …' + wzSkala() + kraftSkala(); }
    else if (speakingOn) { s = 'busy'; t = 'Liest vor …'; }
    st.dataset.s = s;
    byId('status-text').textContent = t;
  }

  // Schalter (Seitenleiste und Reiter "Sicherheit")
  const TOGGLES = {
    erlauben: 'auto_confirm', vorlesen: 'speak', stuetzraeder: 'stuetzraeder', sofort_senden: 'voice_autosend',
    vollzugriff: 'vollzugriff', einwurf: 'einwurf',
  };
  async function toggleSetting(name) {
    const key = pick(TOGGLES, name);
    if (!key || ended || pendingToggle[key]) return;
    let value;
    if (key === 'stuetzraeder') {
      // aus -> an (sofort); an -> ab (erst warnen); teilweise -> Auswahl: anlegen / abnehmen (mit Warnung)
      pendingToggle[key] = true; // waehrend Auswahl/Warnung kein zweiter Klick
      if (state.stuetzraeder === 'teilweise') {
        const choice = await wheelsChoice();
        value = choice === 'an' ? true : choice === 'aus' && await wheelsWarning() ? false : null;
      } else if (state.stuetzraeder === 'an') value = await wheelsWarning() ? false : null;
      else value = true;
      pendingToggle[key] = false;
      if (value === null || ended) return;
    } else if (key === 'auto_confirm' && !state.auto_confirm) {
      // Einschalten = keine Rueckfragen mehr: erst bestaetigen (ein Fehlklick in der Seitenleiste soll den
      // Schutz nicht still abschalten). Ausschalten geht sofort.
      pendingToggle[key] = true;
      const n = kiName();
      const ok = await confirmDialog({
        cls: 'risk-wheels', icon: 'zap', title: 'Ohne Rückfragen arbeiten?',
        body: n + ' fragt dann vor Änderungen nicht mehr nach (Dateien ändern, Programme starten, '
            + 'Nachrichten schicken …). Ausschalten geht jederzeit mit demselben Schalter.',
        ok: 'Ja, ohne Rückfragen', cancel: 'Abbrechen', kind: 'erlauben-on',
      });
      pendingToggle[key] = false;
      if (!ok || ended) return;
      value = true;
    } else if (key === 'vollzugriff') {
      // Einschalten erst nach deutlicher Warnung; Ausschalten sofort.
      if (state.vollzugriff) value = false;
      else {
        pendingToggle[key] = true;
        value = await vollzugriffWarning() ? true : null;
        pendingToggle[key] = false;
        if (value === null || ended) return;
      }
    } else value = !state[key];
    pendingToggle[key] = true;
    pendingVal[key] = value;
    renderSwitches();
    const r = await post('/api/toggle', { name, value });
    pendingToggle[key] = false;
    delete pendingVal[key];
    if (r.ok && r.state) applyState(r.state);
    else {
      if (r.ok && key !== 'stuetzraeder') state[key] = value;
      renderSwitches();
      if (!r.ok) toast(r.error || 'Die Einstellung konnte nicht geändert werden.', 'error');
    }
    if (r.ok && key === 'stuetzraeder') {
      toast(value ? 'Stützräder sind dran – ich frage vor Änderungen.' : 'Stützräder sind ab – ich darf jetzt alles ohne Rückfrage.',
        value ? 'ok' : 'info', 4200);
    }
    if (r.ok && key === 'auto_confirm') {
      toast(value ? 'Rückfragen sind aus – ich frage vor Änderungen nicht mehr nach.'
        : 'Rückfragen sind wieder an.', value ? 'info' : 'ok', 4200);
    }
    if (r.ok && key === 'vollzugriff') {
      toast(value ? 'Vollzugriff ist an – ich darf jetzt wirklich alles ohne Rückfrage.'
        : 'Vollzugriff ist aus.', value ? 'info' : 'ok', 4200);
    }
    if (r.ok && key === 'voice_autosend') {
      toast(value ? 'Gesprochenes schicke ich jetzt sofort ab – ohne Enter.'
        : 'Gesprochenes landet wieder erst im Eingabefeld – Enter schickt es ab.', 'ok');
    }
  }
  for (const row of document.querySelectorAll('[data-toggle]')) {
    row.addEventListener('click', () => toggleSetting(row.dataset.toggle));
  }
  for (const b of document.querySelectorAll('[data-switch]')) {
    b.addEventListener('click', () => toggleSetting(b.dataset.switch));
  }
  // Seitenleisten-Gruppen merken sich auf/zu (je Gruppe), damit die Leiste aufgeraeumt bleibt.
  for (const grp of document.querySelectorAll('.sb-group[id]')) {
    try {
      const gespeichert = localStorage.getItem('ki-grp-' + grp.id);
      if (gespeichert === 'auf') grp.open = true;
      else if (gespeichert === 'zu') grp.open = false;
    } catch (e) { /* kein localStorage -> die Standard-Vorgabe bleibt */ }
    grp.addEventListener('toggle', () => {
      try { localStorage.setItem('ki-grp-' + grp.id, grp.open ? 'auf' : 'zu'); } catch (e) { /* egal */ }
    });
  }

  // Freigaben auf Zeit (P2.1), Kosten-Warnung (P2.3), Protokoll laden (P1.4)
  {
    const geben = byId('frg-geben');
    if (geben) geben.addEventListener('click', async () => {
      const name = (byId('frg-name') || {}).value || '';
      const min = parseInt((byId('frg-min') || {}).value, 10) || 0;
      const r = await post('/api/freigaben', { aktion: 'geben', name, minuten: min });
      if (r && r.ok === false) { toast(r.error || 'Nicht erteilt.'); return; }
      if (r && r.state) applyState(r.state);
    });
    const speichern = byId('kont-speichern');
    if (speichern) speichern.addEventListener('click', async () => {
      const wert = (byId('kont-schwelle') || {}).value;
      const r = await post('/api/kontingent', { schwelle: wert });
      if (r && r.ok === false) { toast(r.error || 'Ging nicht.'); return; }
      if (r && r.state) applyState(r.state);
      toast('Kosten-Warnung gespeichert.');
    });
    const jladen = byId('jrnl-laden');
    if (jladen) jladen.addEventListener('click', ladeProtokoll);
  }

  // Befehls-Knoepfe UND reine Modi-Knoepfe (nur data-werkzeug, ohne data-cmd - z.B. Einstellungen,
  // Aktivitaet, Nachrichten-Farben, Wegwerf-Mail). Beide hier, damit auch Modi-Knoepfe ohne Befehl
  // wirklich ihren Seitenreiter oeffnen.
  for (const b of document.querySelectorAll('[data-cmd], [data-werkzeug]')) {
    b.addEventListener('click', () => {
      closeSidebar();
      if (b.dataset.werkzeug) { Werkzeug.toggle(b.dataset.werkzeug); return; }  // Modi -> Seitenreiter
      send(b.dataset.cmd);
    });
  }
  // Blanke KI: öffnet ein EIGENES Programmfenster (eigene Seite /blank), kein Seitenreiter.
  // Im Programmfenster (pywebview) macht der Server ein zweites Fenster auf; im Browser ein neuer Tab.
  {
    const bb = byId('sb-blank');
    if (bb) bb.addEventListener('click', async () => {
      closeSidebar();
      const r = await post('/api/blank', { aktion: 'fenster' });
      if (!r || r.fenster !== 'nativ') window.open('/blank?t=' + encodeURIComponent(TOKEN), 'nova-blank');
    });
  }
  // Gehirne-Call: eigenes Programmfenster (Seite /call) - im Browser ein neuer Tab.
  {
    const bc = byId('sb-call');
    if (bc) bc.addEventListener('click', async () => {
      closeSidebar();
      const r = await post('/api/call', { aktion: 'fenster' });
      if (!r || r.fenster !== 'nativ') window.open('/call?t=' + encodeURIComponent(TOKEN), 'nova-call');
    });
  }
  // Live-Uebersetzer: eigenes Programmfenster (Seite /uebersetzer) - im Browser ein neuer Tab.
  {
    const bu = byId('sb-uebersetzer');
    if (bu) bu.addEventListener('click', async () => {
      closeSidebar();
      const r = await post('/api/uebersetzer', { aktion: 'fenster', klein: false });
      if (!r || r.fenster !== 'nativ') window.open('/uebersetzer?t=' + encodeURIComponent(TOKEN), 'nova-uebersetzer');
    });
  }
  // Preisfinder und Marktplatz: eigene Programmfenster - im Browser ein neuer Tab.
  for (const [knopf, api, seite] of [['sb-preisfinder', '/api/preisfinder', '/preisfinder'],
                                      ['sb-marktplatz', '/api/marktplatz', '/marktplatz'],
                                      ['sb-labor', '/api/labor', '/labor'],
                                      ['sb-netz', '/api/netz', '/netz']]) {
    const b = byId(knopf);
    if (b) b.addEventListener('click', async () => {
      closeSidebar();
      const r = await post(api, { aktion: 'fenster' });
      if (!r || r.fenster !== 'nativ') window.open(seite + '?t=' + encodeURIComponent(TOKEN), 'nova' + seite.replace('/', '-'));
    });
  }
  byId('tb-update').addEventListener('click', () => send('/update'));

  // =====================================================================
  // Update-Anzeige in der Seitenleiste ("Auf dem neuesten Stand")
  //  state.update_status = {state: aktuell|neu|pruefe|unbekannt|aus, current, latest, checked, error}
  //  "Jetzt pruefen" -> POST /api/update (prueft nur), Ergebnis kommt als state-Ereignis.
  // =====================================================================
  const UPD_STATES = new Set(['aktuell', 'neu', 'pruefe', 'unbekannt', 'aus']);
  const upd = {
    local: false,  // Klick auf "Jetzt pruefen": schon "Pruefe …" zeigen, bis der Server es bestaetigt
    manual: false, // vom Nutzer ausgeloest -> Ergebnis als Meldung
    saw: false,    // Server hat "pruefe" gemeldet
    since: 0,      // Zeitpunkt des Klicks (ms)
    posted: false, // Server hat den Auftrag angenommen
    rehello: false, // seit dem Klick neu verbunden (frischer Stand, "pruefe" evtl. verpasst)
    timer: 0,
    late: 0,
  };

  /** Update-Stand vom Server (null = aeltere KI ohne Anzeige). */
  function updStatus() {
    const us = state.update_status;
    if (!us || typeof us !== 'object') return null;
    const st = String(us.state || '');
    return {
      state: UPD_STATES.has(st) ? st : 'unbekannt',
      current: String(us.current || state.version || ''),
      latest: us.latest ? String(us.latest) : '',
      checked: us.checked ? String(us.checked) : '',
      error: us.error ? String(us.error) : '',
    };
  }

  /** Technischen Fehler der Update-Pruefung in einfache Worte fassen ('' = keiner). */
  function updErrorText(err) {
    const e = String(err || '');
    if (!e) return '';
    if (/11001|11002|11004|getaddrinfo|name or service|name resolution|resolve host|nodename|no address|10051|10065|unreachable/i.test(e)) {
      return 'Keine Internetverbindung.';
    }
    if (/timed? ?out|10060|zeitüberschreitung/i.test(e)) return 'GitHub hat nicht rechtzeitig geantwortet.';
    if (/10061|10054|refused|reset by peer|connection (?:aborted|closed)|remote end closed/i.test(e)) {
      return 'Die Verbindung zu GitHub ist abgebrochen.';
    }
    if (/ssl|certificate|zertifikat/i.test(e)) return 'Die sichere Verbindung zu GitHub hat nicht geklappt.';
    if (/HTTP Error 40[39]|HTTP Error 429|rate limit/i.test(e)) return 'GitHub lässt gerade keine Abfrage zu – versuch es später nochmal.';
    if (/HTTP Error 404/i.test(e)) return 'Die Update-Quelle wurde nicht gefunden.';
    if (/HTTP Error 5\d\d/i.test(e)) return 'GitHub hat gerade Probleme – versuch es später nochmal.';
    return e.length > 160 ? e.slice(0, 157) + ' …' : e; // unbekannt: so, wie er kam (nur als Text)
  }

  /** Neuere Version, die installiert werden kann ('' = keine). */
  function newVersion() {
    if (state.update && state.update.new) return String(state.update.new);
    const us = updStatus();
    return us && us.state === 'neu' ? us.latest || '?' : '';
  }

  /** "2026-11-08T01:00:00" (lokale Zeit) -> Date oder null. */
  function parseWhen(v) {
    const d = v ? new Date(v) : null;
    return d && !Number.isNaN(d.getTime()) ? d : null;
  }

  function relTime(d) {
    const min = Math.floor((Date.now() - d.getTime()) / 60000);
    if (min < 1) return 'gerade eben';
    if (min < 60) return 'vor ' + min + ' Min.';
    const hrs = Math.floor(min / 60);
    if (hrs < 24) return 'vor ' + hrs + ' Std.';
    const days = Math.round(hrs / 24);
    if (days <= 1) return 'gestern';
    if (days < 7) return 'vor ' + days + ' Tagen';
    return 'am ' + d.toLocaleDateString('de-DE');
  }

  function renderUpdate() {
    const box = byId('sb-upd');
    const us = updStatus();
    box.hidden = !us;
    if (!us) return;
    const st = upd.local ? 'pruefe' : us.state;
    const when = parseWhen(us.checked);
    const whenText = when ? 'geprüft ' + relTime(when) : '';
    const whenFull = when ? 'Zuletzt geprüft ' + relTime(when) + ' (' +
      when.toLocaleString('de-DE', { dateStyle: 'medium', timeStyle: 'short' }) + ').' : '';
    const failed = !!us.error && st !== 'pruefe' && st !== 'neu';
    const cur = vshow(us.current);   // aufgeraeumte Anzeige-Nummer (intern bleibt us.current)
    let ic = 'refresh';
    let title = 'Noch nicht geprüft';
    let sub = 'Version ' + cur;
    let tip = 'Du hast Version ' + cur + '.';
    let btn = 'check';
    if (st === 'aktuell') {
      ic = 'checkCircle';
      title = 'Auf dem neuesten Stand';
      sub = whenText || sub;
      tip = 'Version ' + cur + ' ist die neueste.' + (whenFull ? '\n' + whenFull : '');
    } else if (st === 'neu') {
      const v = us.latest || newVersion();
      const vz = vshow(v);
      ic = 'download';
      title = v && v !== '?' ? 'Update auf ' + vz + ' verfügbar' : 'Update verfügbar';
      sub = 'du hast ' + cur;
      tip = 'Neue Version ' + vz + ' – du hast ' + cur + '.' + (whenFull ? '\n' + whenFull : '');
      btn = 'install';
    } else if (st === 'pruefe') {
      ic = '';
      title = 'Prüfe …';
      sub = 'schaue nach einer neuen Version';
      tip = '';
      btn = '';
    } else if (st === 'aus') {
      ic = 'pause';
      title = 'Automatische Updates aus';
      sub = whenText || 'nur auf Wunsch';
      tip = 'Ich schaue nicht von selbst nach neuen Versionen.' + (whenFull ? '\n' + whenFull : '');
    }
    if (failed) {
      ic = 'alertCircle';
      title = 'Prüfen hat nicht geklappt';
      sub = 'Version ' + cur;
      const plain = updErrorText(us.error);
      tip = 'Prüfen hat nicht geklappt: ' + plain + (plain !== us.error ? '\nDetails: ' + us.error : '') + (whenFull ? '\n' + whenFull : '');
    }
    box.dataset.state = st;
    box.classList.toggle('err', failed);
    box.title = tip;
    // nur Geaendertes neu setzen: kein erneutes Vorlesen (role=status), Spinner laeuft weiter
    const icEl = byId('upd-ic');
    if (icEl.dataset.ic !== (ic || 'spin')) {
      icEl.dataset.ic = ic || 'spin';
      icEl.replaceChildren(ic ? icon(ic) : h('span', 'spinner'));
    }
    if (byId('upd-title').textContent !== title) byId('upd-title').textContent = title;
    if (byId('upd-sub').textContent !== sub) byId('upd-sub').textContent = sub;
    const b = byId('upd-btn');
    b.hidden = !btn;
    b.dataset.act = btn;
    b.disabled = ended;
    b.className = 'btn small upd-btn ' + (btn === 'install' ? 'primary' : 'secondary');
    b.textContent = btn === 'install' ? 'Installieren' : 'Jetzt prüfen';
    b.title = btn === 'install' ? 'Update installieren (/update)' : 'Jetzt nach einer neuen Version schauen';
  }

  /** Ist dieser Stand schon das Ergebnis von "Jetzt pruefen"? */
  function updIsResult(us) {
    if (upd.saw) return true; // "pruefe" gesehen -> der naechste andere Stand ist das Ergebnis
    if (!upd.posted) return false;
    if (upd.rehello) return true; // neu verbunden: der Stand ist frisch, "pruefe" ging verloren
    const d = parseWhen(us.checked); // erfolgreich geprueft nach dem Klick (Zeit nur auf Sekunden genau)
    return !!d && d.getTime() >= upd.since - 1500;
  }

  /** Neuer Stand vom Server: Anzeige erneuern; nach "Jetzt pruefen" das Ergebnis melden. */
  function onUpdateState() {
    const us = updStatus();
    if (us && us.state === 'pruefe') {
      upd.saw = true;
      upd.local = false;
    } else if (us && upd.manual && updIsResult(us)) {
      upd.manual = false;
      upd.local = false;
      clearTimeout(upd.timer);
      clearTimeout(upd.late);
      if (us.error) toast('Prüfen hat nicht geklappt: ' + updErrorText(us.error), 'error', 6500);
      else if (us.state === 'neu') {
        // "Jetzt prüfen" hat eine neuere Version gefunden -> direkt zum Installieren weiterreichen
        // (eine Aktion statt erst "Jetzt prüfen" und danach noch "Installieren"). Die Ja/Nein-Rückfrage
        // von /update bleibt erhalten – es wird nichts ungefragt installiert.
        toast('Update auf ' + vshow(us.latest || newVersion()) + ' gefunden.', 'ok', 3000);
        closeSidebar();
        send('/update');
      }
      else toast('Du hast die neueste Version (' + vshow(us.current) + ').', 'ok');
    }
    renderUpdate();
  }

  /** Neu verbunden (hello): Stand ist frisch – falls "Jetzt pruefen" laeuft, zaehlt er als Ergebnis. */
  function updHello() {
    if (upd.manual) upd.rehello = true;
  }

  async function checkUpdateNow() {
    const us = updStatus();
    if (!us || ended || upd.local || us.state === 'pruefe') return;
    upd.manual = true;
    upd.saw = false;
    upd.local = true;
    upd.since = Date.now();
    upd.posted = false;
    upd.rehello = false;
    clearTimeout(upd.late);
    renderUpdate();
    const r = await post('/api/update', { action: 'check' });
    if (!upd.manual) return; // schon erledigt (z.B. beendet)
    if (!r.ok) {
      upd.local = false;
      upd.manual = false;
      renderUpdate();
      toast(r.error || 'Prüfen hat nicht geklappt.', 'error');
      return;
    }
    upd.posted = true;
    // Neu verbunden, bevor die Antwort kam: der Stand ist evtl. schon das Ergebnis.
    // Kurz warten – kommt noch "pruefe", laeuft alles wie gewohnt.
    if (upd.rehello && !upd.saw) upd.late = setTimeout(() => { if (upd.manual && !upd.saw) onUpdateState(); }, 400);
    // Falls das "pruefe"-Ereignis ausbleibt (Verbindung weg): nicht ewig "Prüfe …" zeigen
    clearTimeout(upd.timer);
    upd.timer = setTimeout(() => {
      if (!upd.local) return;
      upd.local = false;
      upd.manual = false;
      renderUpdate();
    }, 20000);
  }

  byId('upd-btn').addEventListener('click', (e) => {
    if (e.currentTarget.dataset.act === 'install') {
      closeSidebar();
      send('/update');
    } else checkUpdateNow();
  });
  setInterval(() => { if (!byId('sb-upd').hidden) renderUpdate(); }, 30000); // "vor 5 Min." aktuell halten
  const newChat = () => { closeSidebar(); Werkzeug.close(); if (!afkBlocksNew()) neuesGespraech(); };
  byId('sb-new').addEventListener('click', newChat);
  byId('tb-new').addEventListener('click', newChat);
  byId('sb-profile').addEventListener('click', () => openProfile());

  // Seitenleiste als Schublade (schmale Fenster)
  const menuBtn = byId('menu-btn');
  function openSidebar(noFocus) {
    app.classList.add('sb-open');
    menuBtn.setAttribute('aria-expanded', 'true');
    if (noFocus !== true) setTimeout(() => byId('sb-close').focus(), 50);
  }
  function closeSidebar() {
    if (!app.classList.contains('sb-open')) return;
    app.classList.remove('sb-open');
    menuBtn.setAttribute('aria-expanded', 'false');
  }
  menuBtn.addEventListener('click', () => openSidebar());
  byId('sb-close').addEventListener('click', () => { closeSidebar(); menuBtn.focus(); });
  byId('scrim').addEventListener('click', closeSidebar);

  // Design: automatisch / hell / dunkel
  const THEMES = ['auto', 'light', 'dark'];
  const THEME_INFO = {
    auto: ['contrast', 'Design: automatisch (wie Windows)'],
    light: ['sun', 'Design: hell'],
    dark: ['moon', 'Design: dunkel'],
  };
  let theme = 'auto';
  try { theme = localStorage.getItem('ki-theme') || 'auto'; } catch (_) { /* egal */ }
  if (!THEMES.includes(theme)) theme = 'auto';
  // Jede Design-Vorlage hat eine helle UND eine dunkle Fassung. "Automatisch" zeigt sie so, wie sie gedacht
  // ist (Pastell hell, Mitternacht dunkel); Hell/Dunkel schaltet auf die jeweilige Fassung.
  let vorlageModus = '';   // '' | 'light' | 'dark' (aus /api/appearance -> thema_modus)
  function applyTheme(t) {
    theme = t;
    const wirk = t === 'auto' ? vorlageModus : t;
    if (!wirk) delete document.documentElement.dataset.theme;
    else document.documentElement.dataset.theme = wirk;
    const btn = byId('theme-btn');
    const text = t === 'auto' && vorlageModus ? 'Design: wie die Vorlage (' + (vorlageModus === 'dark' ? 'dunkel' : 'hell') + ')'
      : THEME_INFO[t][1];
    btn.replaceChildren(icon(THEME_INFO[t][0]));
    btn.title = text + ' – klicken zum Wechseln';
    btn.setAttribute('aria-label', text + ', wechseln');
    try { localStorage.setItem('ki-theme', t); } catch (_) { /* egal */ }
    sphere.refresh(); // Sphaere im hellen Thema satter, mit Schatten
    setTimeout(() => { if (glas.aktiv) fensterGlas(); }, 0);   // Fenster-Glas hell/dunkel nachziehen
  }
  byId('theme-btn').addEventListener('click', () => applyTheme(THEMES[(THEMES.indexOf(theme) + 1) % THEMES.length]));
  applyTheme(theme);

  // Stil: Cockpit (seriös, Standard) / Neon (dunkel, cool) / Einfach (ganz reduziert) / Klassisch (Chat-Blasen)
  const STILE = ['cockpit', 'neon', 'einfach', 'klassisch', 'retro2000', 'kali'];
  const STIL_NAME = { cockpit: 'Cockpit', neon: 'Neon', einfach: 'Einfach', klassisch: 'Klassisch', retro2000: 'Retro 2000er', kali: 'Kali / Hacker' };
  let stil = 'klassisch';
  try { stil = localStorage.getItem('ki-stil') || 'klassisch'; } catch (_) { /* egal */ }
  if (!STILE.includes(stil)) stil = 'klassisch';
  const stilPop = byId('stil-pop');
  const stilBtn = byId('stil-btn');
  function applyStil(s) {
    stil = STILE.includes(s) ? s : 'klassisch';
    document.documentElement.dataset.stil = stil;
    for (const b of stilPop.querySelectorAll('.sp-opt')) b.setAttribute('aria-checked', b.dataset.wahl === stil ? 'true' : 'false');
    stilBtn.title = 'Stil: ' + STIL_NAME[stil] + ' – klicken zum Wechseln';
    try { localStorage.setItem('ki-stil', stil); } catch (_) { /* egal */ }
    deck.sichtbar();
    sphere.refresh();
    requestAnimationFrame(() => { try { fitTopbar(); } catch (_) { /* noch nicht bereit */ } });
  }
  function stilPopZu(fokus) {
    if (stilPop.hidden) return;
    stilPop.hidden = true;
    stilBtn.setAttribute('aria-expanded', 'false');
    if (fokus) stilBtn.focus();
  }
  stilBtn.addEventListener('click', (e) => {
    e.stopPropagation();
    if (!stilPop.hidden) { stilPopZu(false); return; }
    stilPop.hidden = false;
    stilBtn.setAttribute('aria-expanded', 'true');
    (stilPop.querySelector('[aria-checked="true"]') || stilPop.querySelector('.sp-opt')).focus();
  });
  stilPop.addEventListener('click', (e) => {
    const opt = e.target.closest('.sp-opt');
    if (!opt) return;
    applyStil(opt.dataset.wahl);
    stilPopZu(true);
  });
  stilPop.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') { e.stopPropagation(); stilPopZu(true); return; }
    if (e.key !== 'ArrowDown' && e.key !== 'ArrowUp') return;
    e.preventDefault();
    const opts = [...stilPop.querySelectorAll('.sp-opt')];
    const i = opts.indexOf(document.activeElement);
    opts[(i + (e.key === 'ArrowDown' ? 1 : opts.length - 1)) % opts.length].focus();
  });
  document.addEventListener('click', (e) => { if (!stilPop.hidden && !stilPop.contains(e.target)) stilPopZu(false); });

  // Status-Deck: Gehirn, Prozessor, Arbeitsspeicher, aktive Modi, Kosten, Uhrzeit (nur Cockpit/Neon)
  const deck = (() => {
    const el = byId('deck');
    let timer = 0;
    let letzteMessung = null;
    const fmtZahl = (v) => (v == null || !isFinite(v) ? '–' : Math.round(v) + ' %');
    function setBar(id, v) {
      const bar = byId(id);
      const p = v == null || !isFinite(v) ? 0 : Math.max(0, Math.min(100, v));
      bar.style.width = p + '%';
      bar.parentElement.dataset.level = p >= 90 ? 'hoch' : p >= 70 ? 'mittel' : 'ok';
    }
    function uhr() {
      const d = new Date();
      byId('dk-zeit').textContent = d.toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' });
      byId('dk-datum').textContent = d.toLocaleDateString('de-DE', { weekday: 'short', day: '2-digit', month: '2-digit' });
    }
    async function messen() {
      if (el.hidden || document.hidden) return;
      const m = await getJson('/api/system');
      if (!m || typeof m !== 'object') return;
      letzteMessung = m;
      byId('dk-cpu').textContent = fmtZahl(m.cpu);
      setBar('dk-cpu-bar', m.cpu);
      byId('dk-ram').textContent = fmtZahl(m.ram);
      byId('dk-ram-lbl').textContent = m.ram_gb ? 'RAM · ' + Math.round(m.ram_gb) + ' GB' : 'RAM';
      setBar('dk-ram-bar', m.ram);
      if (m.hardware) byId('dk-cpu').title = String(m.hardware);
    }
    function tick() { uhr(); messen(); }
    function sichtbar() {
      el.hidden = !(stil === 'cockpit' || stil === 'neon' || (document.documentElement.dataset.ui === 'grand'
        && (() => { try { return grandAnpassung().deck; } catch (_) { return true; } })()));
      clearInterval(timer);
      timer = 0;
      if (!el.hidden) { tick(); timer = setInterval(tick, 4000); }
    }
    function ausState(s) {
      if (!s) return;
      byId('dk-gehirn').textContent = s.api_key_missing ? 'Schlüssel fehlt' : String(s.model_name || s.provider_name || '–');
      byId('dk-gehirn').title = byId('dk-gehirn').textContent;
      const modi = [];
      if (s.busy) modi.push('arbeitet');
      if (s.afk) modi.push('AFK');
      if (s.dauer && s.dauer.aktiv) modi.push(s.dauer.pausiert ? 'Dauer-Aktiv (Pause)' : 'Dauer-Aktiv');
      if (s.sehen && s.sehen.aktiv) modi.push('sieht zu');
      if (s.spiel && (s.spiel.aktiv || s.spiel.an)) modi.push('spielt');
      if (s.jarvis) modi.push('Sprachmodus');
      if (s.vollzugriff) modi.push('Vollzugriff');
      byId('dk-modi').textContent = modi.length ? modi.join(' · ') : 'Bereit';
      el.dataset.busy = s.busy ? '1' : '0';
      const eur = Number(s.eur);
      byId('dk-kosten').textContent = s.kostenlos ? 'kostenlos' : isFinite(eur) ? eur.toLocaleString('de-DE', { style: 'currency', currency: 'EUR', minimumFractionDigits: 2, maximumFractionDigits: 2 }) : '–';
    }
    document.addEventListener('visibilitychange', () => { if (!document.hidden && !el.hidden) tick(); });
    return { sichtbar, ausState, get messung() { return letzteMessung; } };
  })();
  applyStil(stil);

  // ---- Oberfläche: „Version 1“ (die bisherige Anordnung mit allen Stilen) oder „Nova Grand“ -------------------
  // Nova Grand (Owner-Wunsch 15.12.2026): eigene Anordnung und eigenes Aussehen – dezent im HUD-Stil, nicht
  // übertrieben. Links eine schlanke Schnellzugriffs-Leiste, in der Mitte das Gespräch mit Novas Kern, rechts eine
  // Status-Spalte (Uhr, Gehirn/Autopilot, Kosten, PC-Auslastung). Die Seitenleiste wird zur Schublade. Es werden
  // nur vorhandene Bedienelemente UMGEHÄNGT (Klick-Logik bleibt dieselbe) – „Version 1“ hängt sie zurück.
  const UI_KEY = 'nova-oberflaeche';
  const grandBreit = window.matchMedia ? window.matchMedia('(min-width: 1100px)') : null;
  // Nova Grand anpassen (Design-Seite): welche Knöpfe in der Leiste stehen und was die Status-Spalte zeigt.
  const GRAND_KEY = 'nova-grand-anpassung';
  const wzOeffnen = (id) => () => { try { Werkzeug.open(id); } catch (_) { /* egal */ } };
  const GRAND_KNOEPFE = {
    menu: ['menu', 'Menü: Gespräche, Modi, Einstellungen', () => (app.classList.contains('sb-open') ? closeSidebar() : openSidebar(true))],
    neu: ['plusSquare', 'Neues Gespräch', () => { const b = byId('sb-new'); if (b) b.click(); }],
    sprache: ['mic', 'Sprachmodus', () => { const b = byId('tb-jarvis'); if (b) b.click(); }],
    einstellungen: ['sliders', 'Einstellungen', wzOeffnen('einstellungen')],
    design: ['palette', 'Design', wzOeffnen('design')],
    kirat: ['bot', 'KI-Rat', wzOeffnen('kirat')],
    adblocker: ['shield', 'Adblocker', wzOeffnen('adblocker')],
    virenscan: ['bug', 'Virenscanner', wzOeffnen('virenscan')],
    musik: ['music', 'Musik', wzOeffnen('musik')],
    telefon: ['smartphone', 'Telefon', wzOeffnen('telefon')],
    mail: ['mail', 'Mail', wzOeffnen('mail')],
    lernen: ['cap', 'Lernen', wzOeffnen('lernen')],
    webcrawler: ['globe', 'Webcrawler', wzOeffnen('webcrawler')],
    aktivitaet: ['activity', 'Aktivität', wzOeffnen('aktivitaet')],
  };
  const GRAND_STANDARD = { leiste: ['menu', 'neu', 'sprache', 'einstellungen', 'design'], uhr: true, karten: true, deck: true };
  function grandAnpassung() {
    let a = {};
    try { a = JSON.parse(localStorage.getItem(GRAND_KEY) || '{}') || {}; } catch (_) { a = {}; }
    const out = Object.assign({}, GRAND_STANDARD, a);
    out.leiste = (Array.isArray(out.leiste) ? out.leiste : GRAND_STANDARD.leiste).filter((k) => GRAND_KNOEPFE[k]);
    if (!out.leiste.includes('menu')) out.leiste.unshift('menu');      // ohne Menü käme man nicht mehr überall hin
    return out;
  }
  function grandAnpassen(teil) {
    const a = Object.assign(grandAnpassung(), teil);
    try { localStorage.setItem(GRAND_KEY, JSON.stringify(a)); } catch (_) { /* egal */ }
    grandRahmen.neu();
  }
  const grandRahmen = (() => {
    let rail = null, hud = null, uhrTimer = 0;
    const umgezogen = [];
    function railKnopf(ic, titel, fn) {
      const b = h('button', 'gr-btn'); b.type = 'button'; b.title = titel; b.setAttribute('aria-label', titel);
      b.appendChild(icon(ic)); b.addEventListener('click', fn); rail.appendChild(b); return b;
    }
    function bauen() {
      rail = h('nav', 'grand-rail'); rail.setAttribute('aria-label', 'Schnellzugriff');
      const logo = h('div', 'gr-logo'); const img = h('img'); img.src = '/static/nova-grand.png'; img.alt = '';
      img.addEventListener('error', () => { img.remove(); logo.textContent = 'N'; }); logo.appendChild(img); rail.appendChild(logo);
      const a = grandAnpassung();
      for (const k of a.leiste) { const [ic, titel, fn] = GRAND_KNOEPFE[k]; railKnopf(ic, titel, fn); }
      rail.appendChild(h('span', 'gr-luft'));
      railKnopf('contrast', 'Zur Oberfläche „Version 1“ wechseln', () => applyUi('v1'));
      hud = h('aside', 'grand-hud'); hud.setAttribute('aria-label', 'Status');
      const kopf = h('div', 'gh-kopf');
      kopf.append(h('div', 'gh-marke', 'NOVA GRAND'), h('div', 'gh-uhr'), h('div', 'gh-datum'));
      kopf.hidden = !a.uhr;
      hud.append(kopf, h('div', 'gh-slot gh-karten'), h('div', 'gh-slot gh-deck'));
    }
    function umziehen(el, ziel) {
      if (!el || !ziel || el.parentNode === ziel) return;
      umgezogen.push([el, el.parentNode, el.nextSibling]);
      ziel.appendChild(el);
    }
    function zurueck() {
      while (umgezogen.length) {
        const [el, p, n] = umgezogen.pop();
        try { p.insertBefore(el, n && n.parentNode === p ? n : null); } catch (_) { try { p.appendChild(el); } catch (__) {} }
      }
    }
    function uhr() {
      if (!hud) return;
      const j = new Date();
      hud.querySelector('.gh-uhr').textContent = j.toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' });
      hud.querySelector('.gh-datum').textContent = j.toLocaleDateString('de-DE', { weekday: 'long', day: 'numeric', month: 'long' });
    }
    function an() {
      if (!rail) bauen();
      if (!rail.isConnected) app.prepend(rail);
      const a = grandAnpassung();
      if ((!grandBreit || grandBreit.matches) && (a.uhr || a.karten || a.deck)) {
        if (!hud.isConnected) app.appendChild(hud);
        if (a.karten) umziehen(document.querySelector('.sb-cards'), hud.querySelector('.gh-karten'));
        if (a.deck) umziehen(byId('deck'), hud.querySelector('.gh-deck'));
        app.classList.remove('gr-ohne-hud');
        try { deck.sichtbar(); } catch (_) { /* egal */ }
      } else {
        app.classList.toggle('gr-ohne-hud', !(a.uhr || a.karten || a.deck));
        zurueck();
        hud.remove();
      }
      uhr(); clearInterval(uhrTimer); uhrTimer = setInterval(uhr, 15000);
    }
    function aus() {
      zurueck();
      if (rail) rail.remove();
      if (hud) hud.remove();
      clearInterval(uhrTimer); uhrTimer = 0;
      closeSidebar();
    }
    function neu() {          // nach einer Anpassung: Leiste und Spalte frisch aufbauen
      zurueck();
      if (rail) rail.remove();
      if (hud) hud.remove();
      rail = hud = null;
      app.classList.remove('gr-ohne-hud');
      if (document.documentElement.dataset.ui === 'grand') an();
    }
    if (grandBreit && grandBreit.addEventListener) {
      grandBreit.addEventListener('change', () => { if (document.documentElement.dataset.ui === 'grand') an(); });
    }
    return { an, aus, neu };
  })();
  function applyUi(u, still) {
    const neu = u === 'grand' ? 'grand' : 'v1';
    document.documentElement.dataset.ui = neu;
    try { localStorage.setItem(UI_KEY, neu); } catch (_) { /* egal */ }
    if (neu === 'grand') grandRahmen.an(); else grandRahmen.aus();
    deck.sichtbar();
    try { sphere.refresh(); } catch (_) { /* Kugel nimmt die Farbe der Oberfläche an */ }
    if (!still) {
      toast(neu === 'grand' ? 'Nova Grand ist an – die alte Oberfläche bekommst du jederzeit unter Design zurück.'
        : 'Zurück zur Oberfläche „Version 1“.', 'ok');
    }
    // Fenster-/Taskleisten-Symbol passend zur Oberfläche (nur im App-Fenster unter Windows)
    try { post('/api/oberflaeche', { ui: neu }); } catch (_) { /* egal */ }
  }
  window.novaOberflaeche = { setzen: (u) => applyUi(u), get aktiv() { return document.documentElement.dataset.ui || 'v1'; } };
  (function spUi() {   // im Stil-Fenster: die zweite Oberfläche zum Ausprobieren (und zurück)
    const b = byId('sp-ui');
    if (!b) return;
    const beschriften = () => { b.innerHTML = document.documentElement.dataset.ui === 'grand'
      ? 'Zurück zur Oberfläche <b>Version 1</b>' : 'Neue Oberfläche ausprobieren: <b>Nova Grand</b>'; };
    b.addEventListener('click', () => { applyUi(document.documentElement.dataset.ui === 'grand' ? 'v1' : 'grand'); beschriften(); });
    stilBtn.addEventListener('click', beschriften);
    beschriften();
  })();
  (function oberflaecheBeimStart() {
    let u = 'v1';
    try { u = localStorage.getItem(UI_KEY) || 'v1'; } catch (_) { /* egal */ }
    if (u === 'grand') { applyUi('grand', true); closeSidebar(); } else document.documentElement.dataset.ui = 'v1';
  })();

  // Sprachmodus-HUD: Uhr + Prozessor/Arbeitsspeicher am Rand (nur solange der Sprachmodus offen ist)
  (() => {
    const jv = byId('jarvis');
    let n = 0;
    setInterval(async () => {
      if (jv.hidden || document.hidden) return;
      const d = new Date();
      byId('jv-clock').textContent = d.toLocaleTimeString('de-DE', { hour: '2-digit', minute: '2-digit' });
      byId('jv-date').textContent = d.toLocaleDateString('de-DE', { weekday: 'long', day: 'numeric', month: 'long' });
      if (n++ % 4) return;
      const m = await getJson('/api/system');
      if (!m || typeof m !== 'object') return;
      byId('jv-cpu').textContent = m.cpu == null ? '–' : Math.round(m.cpu) + '%';
      byId('jv-ram').textContent = m.ram == null ? '–' : Math.round(m.ram) + '%';
    }, 1000);
  })();

  // =====================================================================
  // Meldungen (Toasts)
  // =====================================================================
  // Schutzwaechter: Balken mit Countdown, solange der PC herunterfaehrt - mit "Abbrechen".
  let schutzTimer = null;
  function schutzBanner(text, sekunden) {
    let b = document.querySelector('.schutz-banner');
    if (schutzTimer) { clearInterval(schutzTimer); schutzTimer = null; }
    if (!text) { if (b) b.remove(); return; }
    if (!b) { b = h('div', 'schutz-banner'); b.id = 'schutz-banner'; b.setAttribute('role', 'alert'); document.body.appendChild(b); }
    const ende = Date.now() + sekunden * 1000;
    const zeit = h('strong', 'schutz-zeit', '');
    const knopfAb = h('button', 'btn primary', 'Herunterfahren abbrechen'); knopfAb.type = 'button';
    knopfAb.addEventListener('click', () => schutzAbbrechen());
    b.replaceChildren(icon('shield'), h('span', null, text), zeit, knopfAb);
    const stellen = () => {
      const rest = Math.max(0, Math.round((ende - Date.now()) / 1000));
      zeit.textContent = rest + ' s';
      if (!rest && schutzTimer) { clearInterval(schutzTimer); schutzTimer = null; }
    };
    stellen(); schutzTimer = setInterval(stellen, 1000);
  }
  async function schutzAbbrechen() {
    const r = await post('/api/schutz', { aktion: 'abbrechen' });
    if (r && r.ok) schutzBanner(null);
    else toast('Abbrechen ging nicht – in Windows „shutdown /a“ ausführen.', 'error', 9000);
  }

  function toast(text, kind, ms) {
    const t = h('div', 'toast ' + (kind || 'info'));
    t.setAttribute('role', kind === 'error' ? 'alert' : 'status');
    t.append(icon(kind === 'error' ? 'alertCircle' : kind === 'ok' ? 'checkCircle' : 'info'), h('span', null, text));
    const box = byId('toasts');
    box.append(t);
    while (box.childElementCount > 3) box.firstElementChild.remove();
    setTimeout(() => {
      t.classList.add('leaving');
      setTimeout(() => t.remove(), 250);
    }, ms || 3800);
  }

  // =====================================================================
  // Scrollen: unten bleiben, ausser der Nutzer hat hochgescrollt
  // =====================================================================
  let stick = true;
  let lastTop = 0;
  let userUpAt = -Infinity; // wann der Nutzer zuletzt nach oben gescrollt hat (Rad, Tasten)
  let dragging = false;  // Bildlaufleiste oder Finger wird gerade gezogen
  const jumpBtn = byId('jump');
  const distBottom = () => scroller.scrollHeight - scroller.scrollTop - scroller.clientHeight;
  const userActive = () => dragging || performance.now() - userUpAt < 350;
  function userUp() { userUpAt = performance.now(); stick = false; }
  scroller.addEventListener('scroll', () => {
    // Jedes Hochscrollen loest das Mitlaufen (auch kleine Touchpad-Schritte). Schrumpft nur
    // der Inhalt (Browser schiebt die Position nach oben, bleibt aber ganz unten), bleibt es an.
    const top = scroller.scrollTop;
    const d = distBottom();
    const active = userActive();
    if (top < lastTop - 0.5 && (d >= 2 || active)) stick = false;
    else if (!active && d < 2) stick = true;
    else if (!active && top > lastTop && d < 70) stick = true; // selbst wieder nach unten gescrollt
    lastTop = top;
    if (stick) jumpBtn.hidden = true;
  }, { passive: true });
  scroller.addEventListener('wheel', (e) => {
    if (e.ctrlKey) return; // Zoomen (auch Touchpad-Spreizen) ist kein Hochscrollen
    if (e.deltaY < 0 && scroller.scrollTop > 0) userUp();
  }, { passive: true });
  scroller.addEventListener('keydown', (e) => {
    if (['ArrowUp', 'PageUp', 'Home'].includes(e.key)) userUp();
  });
  scroller.addEventListener('mousedown', (e) => {
    // Klick auf die Bildlaufleiste
    if (e.offsetX >= scroller.clientWidth) { dragging = true; stick = false; }
  });
  scroller.addEventListener('touchstart', () => { dragging = true; }, { passive: true });
  const endDrag = () => {
    if (!dragging) return;
    dragging = false;
    if (distBottom() < 2) stick = true;
  };
  window.addEventListener('mouseup', endDrag);
  window.addEventListener('touchend', endDrag, { passive: true });
  window.addEventListener('touchcancel', endDrag, { passive: true });
  let scrollQueued = false;
  function toBottom(force) {
    if (force) { stick = true; jumpBtn.hidden = true; }
    if (scrollQueued) return;
    scrollQueued = true;
    requestAnimationFrame(() => {
      scrollQueued = false;
      if (stick) {
        // Begruessung sichtbar (noch kein Gespraech, hoechstens Systemkarten wie "Neues Gespraech"):
        // nur so weit nach unten, dass die Sphaere oben nicht abgeschnitten wird
        let top = scroller.scrollHeight;
        if (!emptyEl.hidden) {
          let heroTop = -14;
          for (let el = byId('hero'); el && el !== scroller; el = el.offsetParent) heroTop += el.offsetTop;
          top = Math.max(0, Math.min(scroller.scrollHeight - scroller.clientHeight, heroTop));
        }
        scroller.scrollTop = top;
        lastTop = scroller.scrollTop;
      }
    });
  }
  function keepBottom() {
    if (stick) toBottom();
    else if (distBottom() < 2) { stick = true; jumpBtn.hidden = true; } // nichts zum Scrollen da
    else if (msgs.childElementCount) jumpBtn.hidden = false;
  }
  jumpBtn.addEventListener('click', () => { jumpBtn.hidden = true; toBottom(true); });
  if (window.ResizeObserver) {
    // auch wenn der Chat selbst kleiner wird (z.B. Warteliste/Eingabefeld darunter waechst)
    const ro = new ResizeObserver(() => { if (stick) toBottom(); });
    ro.observe(msgs);
    ro.observe(scroller);
  }

  // Kopfzeile: der Modell-Chip wird bei Platzmangel schmaler (CSS, mit "…"). Reicht es selbst dafuer
  // nicht (z.B. "Update verfuegbar" + grosse Schrift + "Arbeitet …"), faellt er weg – der Modellname
  // steht auch auf der Gehirn-Karte in der Seitenleiste. Nie waagerecht scrollen.
  const topbarEl = document.querySelector('.topbar');
  function fitTopbar() {
    if (!topbarEl) return;
    topbarEl.classList.remove('tight', 'tighter');
    const zuEng = () => topbarEl.scrollWidth > topbarEl.clientWidth + 1;
    if (zuEng()) topbarEl.classList.add('tight');
    // Zweite Stufe (z.B. 1024 px + offenes Werkzeug-Panel): Sprachmodus nur als Kugel, Status kuerzen -
    // sonst rutschte der Design-Knopf halb unter das Panel.
    if (zuEng()) topbarEl.classList.add('tighter');
  }
  if (window.ResizeObserver && topbarEl) {
    const tro = new ResizeObserver(() => fitTopbar());
    for (const el of [topbarEl, byId('status'), byId('tb-update'), byId('tb-new'), byId('tb-jarvis')]) if (el) tro.observe(el);
  }

  // =====================================================================
  // Chat-Elemente
  // =====================================================================
  let historyReady = false;

  function updateEmpty() {
    // Begruessung, solange noch niemand etwas gesagt hat (Systemkarten allein zaehlen nicht)
    const talked = !!msgs.querySelector('.msg');
    emptyEl.hidden = !historyReady || talked;
    byId('tb-new').hidden = !talked || ended;
    byId('tour-offer').hidden = !historyReady || state.tutorial_done !== false || tourLater || tour.open || ended;
    markLatest();
    refreshBegleiter();
  }
  function added() { updateEmpty(); keepBottom(); }

  function aiAvatar() {
    const a = h('div', 'avatar ai-avatar');
    a.setAttribute('aria-hidden', 'true');
    a.append(h('span', 'av-l', initial()));
    return a;
  }

  // ---------- Novas Gemuet: alle Sphaeren zeigen, was sie gerade tut ----------
  let histBuilding = false;  // Verlauf wird aufgebaut: erst am Ende die neueste Antwort beleben
  let speakingOn = false;    // Vorlesen am PC (Ereignis "speaking")
  const rs = { phase: '' };  // laufende Antwort: thinking | working | writing

  /** Nur die Sphaere der neuesten Antwort ist lebendig; aeltere sind ein ruhiges Standbild. */
  function markLatest() {
    if (histBuilding) return;
    let el = msgs.lastElementChild;
    while (el && !(el.classList.contains('msg') && el.classList.contains('ai'))) el = el.previousElementSibling;
    sphere.latest(el ? el.querySelector('.ai-avatar') : null);
  }

  function moodSync() {
    let m = 'idle';
    const vp = voice.phase;
    if (jv.open) m = jv.state === 'thinking' && jv.working ? 'working' : jv.state || 'starting';
    else if (askCur && !modal.hidden) m = 'asking';
    else if (vp === 'starting' || vp === 'recording' || vp === 'remote') m = 'hearing';
    else if (vp === 'stopping' || vp === 'remote-rec') m = 'recognizing';
    else if (su.checking) m = 'thinking';
    else if (speakingOn) m = 'speaking';
    else if (reply || (busy && !afkResting())) m = rs.phase || 'thinking';
    sphere.mood(m);
    if (window.NovaAvatar) NovaAvatar.setMood(m);
  }

  /** Vorlesen am PC an/aus (Ereignis "speaking"; nach Trennung/Ende zuruecksetzen, das "aus" fehlt evtl.). */
  function setSpeaking(on) {
    speakingOn = !!on;
    sphere.talk('server', speakingOn);
    moodSync();
    updateStatus();
  }

  /** Uhrzeit HH:MM fuer den Zeitstempel einer Nachricht. Ohne Argument: jetzt (Live-Nachricht);
   *  mit zeit (Epoch-Sekunden aus dem Verlauf): die echte Entstehungszeit der Nachricht. */
  function uhrzeitJetzt(zeit) {
    const d = (zeit != null && isFinite(Number(zeit))) ? new Date(Number(zeit) * 1000) : new Date();
    return ("0" + d.getHours()).slice(-2) + ":" + ("0" + d.getMinutes()).slice(-2);
  }
  function zeitEl(zeit) { return h("span", "msg-time", uhrzeitJetzt(zeit)); }

  /** Nutzer-Blase. imgs: [{src, name}] – Miniaturen ueber dem Text (Klick = Grossansicht). */
  function addUser(text, imgs, zeit, dateien) {
    const t = String(text == null ? '' : text);
    const list = Array.isArray(imgs) ? imgs.filter((b) => b && b.src) : [];
    const files = HL.normDateien(dateien);
    const row = h('div', 'msg user' + (t.trim().startsWith('/') && !list.length && !files.length ? ' cmd' : ''));
    if (list.length || files.length) {
      const col = h('div', 'user-col');
      if (list.length) col.append(userImages(list));
      if (files.length) col.append(userFiles(files));
      if (t.trim()) col.append(h('div', 'bubble', t));
      row.append(col);
    } else row.append(h('div', 'bubble', t));
    // Live-Nachricht: aktuelle Uhrzeit. Verlauf-Aufbau: die gespeicherte Zeit (sonst nichts).
    if (!histBuilding) row.append(zeitEl(zeit));
    else if (zeit != null) row.append(zeitEl(zeit));
    row.append(loeschKnopf(row));
    msgs.append(row);
    added();
    return row;
  }

  // ---------- Nachrichten löschen: Papierkorb an jeder Blase, beliebig viele anhaken ----------
  function loeschKnopf(row) {
    const b = h('button', 'meta-btn msg-weg');
    b.type = 'button';
    b.title = 'Nachrichten löschen (auch aus dem Gedächtnis)';
    b.setAttribute('aria-label', b.title);
    b.append(icon('trash'));
    b.addEventListener('click', (e) => { e.stopPropagation(); loeschen.start(row); });
    return b;
  }
  const loeschen = {
    an: false, leiste: null, zuletzt: -1,
    zeilen() { return [...msgs.querySelectorAll('[data-nid]')]; },
    gewaehlt() { return this.zeilen().filter((z) => z.classList.contains('weg-an')); },
    async start(row) {
      // Erst den Verlauf frisch laden: nur so hat jede Zeile ihre feste Kennung vom Server.
      const art = row.classList.contains('user') ? '.msg.user' : '.msg.ai:not(.aside):not([aria-busy])';
      const alle = [...msgs.querySelectorAll(art)];
      const vonHinten = alle.length - alle.indexOf(row);
      await loadHistory();
      const frisch = [...msgs.querySelectorAll(art)].filter((z) => z.dataset.nid);
      const z = frisch[frisch.length - vonHinten];
      this.an = true;
      msgs.classList.add('weg-modus');
      this.leisteBauen();
      for (const r of this.zeilen()) { r.tabIndex = 0; r.setAttribute('role', 'checkbox'); r.setAttribute('aria-checked', 'false'); }
      if (z) { this.setzen(z, true); this.zuletzt = this.zeilen().indexOf(z); z.scrollIntoView({ block: 'nearest' }); z.focus({ preventScroll: true }); }
      this.zeigen();
    },
    setzen(z, an) { z.classList.toggle('weg-an', an); z.setAttribute('aria-checked', an ? 'true' : 'false'); },
    tippen(z, bereich) {
      const zs = this.zeilen();
      const i = zs.indexOf(z);
      const an = !z.classList.contains('weg-an');
      if (bereich && this.zuletzt >= 0) {
        for (let k = Math.min(i, this.zuletzt); k <= Math.max(i, this.zuletzt); k++) this.setzen(zs[k], true);
      } else this.setzen(z, an);
      this.zuletzt = i;
      this.zeigen();
    },
    leisteBauen() {
      if (this.leiste) this.leiste.remove();
      const l = this.leiste = h('div', 'weg-leiste');
      l.setAttribute('role', 'toolbar');
      l.setAttribute('aria-label', 'Nachrichten löschen');
      this.text = h('span', 'weg-text');
      const k = (t, cls, fn) => { const b = h('button', 'btn small ' + cls, t); b.type = 'button'; b.addEventListener('click', fn); l.append(b); return b; };
      l.append(this.text);
      this.kAlle = k('Alle', 'secondary', () => {
        const zs = this.zeilen(), voll = this.gewaehlt().length === zs.length;
        zs.forEach((z) => this.setzen(z, !voll));
        this.zeigen();
      });
      this.kNur = k('Nur diese löschen', 'secondary', () => this.los('auswahl'));
      this.kAb = k('Ab hier neu anfangen', 'primary', () => this.los('ab'));
      k('Fertig', 'ghost', () => this.schluss());
      document.querySelector('.composer-inner').prepend(l);
    },
    zeigen() {
      const g = this.gewaehlt(), alle = this.zeilen().length;
      this.text.textContent = g.length ? g.length + ' ausgewählt' : 'Nachrichten antippen (Umschalt = Bereich)';
      this.kAlle.textContent = alle && g.length === alle ? 'Keine' : 'Alle';
      this.kNur.disabled = this.kAb.disabled = !g.length;
    },
    async los(art) {
      const g = this.gewaehlt();
      if (!g.length) return;
      const zs = this.zeilen();
      const alles = art === 'auswahl' && g.length === zs.length;
      const anzahl = art === 'ab' ? zs.length - zs.indexOf(g[0]) : g.length;
      const was = anzahl === 1 ? 'Diese Nachricht' : anzahl + ' Nachrichten';
      const ja = await confirmDialog({
        icon: 'trash', cls: 'risk-hoch', cancel: 'Behalten', ok: 'Löschen',
        title: art === 'ab' ? 'Ab hier neu anfangen?' : 'Nachrichten löschen?',
        body: was + (anzahl === 1 ? ' verschwindet' : ' verschwinden') + (art === 'ab' ? ' (die gewählte und alles danach)' : '')
          + ' aus dem Chat und aus dem Gedächtnis von ' + kiName() + ': Verlauf, Zusammenfassungen und was dabei gemerkt wurde. '
          + (busy ? kiName() + ' hält dafür an. ' : '')
          + 'Schon Erledigtes (z. B. geänderte Dateien) bleibt, wie es ist. Rückgängig machen geht nicht.',
      });
      if (!ja) return;
      const body = alles ? { aktion: 'alles' } : art === 'ab' ? { aktion: 'ab', nid: g[0].dataset.nid.split(' ')[0] }
        : { aktion: 'auswahl', nids: g.flatMap((z) => z.dataset.nid.split(' ')) };
      const r = await post('/api/verlauf', spurBody(body));
      if (!r || !r.ok) { toast((r && r.error) || 'Das Löschen ging nicht.', 'error'); return; }
      this.schluss();
      if (r.text && !input.value.trim()) { input.value = r.text; autosize(); focusInput(); }
      const dazu = [];
      if (r.fakten) dazu.push(r.fakten === 1 ? '1 gemerkte Sache' : r.fakten + ' gemerkte Sachen');
      if (r.zusammenfassungen) dazu.push(r.zusammenfassungen === 1 ? '1 Zusammenfassung' : r.zusammenfassungen + ' Zusammenfassungen');
      if (r.auftraege) dazu.push(r.auftraege === 1 ? '1 Auftrag' : r.auftraege + ' Aufträge');
      toast((r.geloescht === 1 ? '1 Nachricht gelöscht' : r.geloescht + ' Nachrichten gelöscht')
        + (dazu.length ? ' – mit vergessen: ' + dazu.join(', ') : '') + '.', 'ok');
    },
    schluss() {
      if (!this.an) return;
      this.an = false;
      this.zuletzt = -1;
      msgs.classList.remove('weg-modus');
      if (this.leiste) { this.leiste.remove(); this.leiste = null; }
      for (const r of this.zeilen()) { r.classList.remove('weg-an'); r.removeAttribute('tabindex'); r.removeAttribute('role'); r.removeAttribute('aria-checked'); }
    },
  };
  msgs.addEventListener('click', (e) => {          // im Lösch-Modus wählt ein Klick aus – Links/Knöpfe tun dann nichts
    if (!loeschen.an) return;
    e.preventDefault(); e.stopPropagation();
    const z = e.target.closest('[data-nid]');
    if (z) loeschen.tippen(z, e.shiftKey);
  }, true);
  document.addEventListener('keydown', (e) => {
    if (!loeschen.an || !cmodal.hidden) return;
    if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); loeschen.schluss(); focusInput(); return; }
    const z = document.activeElement;
    if ((e.key === ' ' || e.key === 'Enter') && z && z.dataset && z.dataset.nid) { e.preventDefault(); e.stopPropagation(); loeschen.tippen(z, e.shiftKey); }
  }, true);

  /** Bild vom Server (Verlauf, Echo) -> {src mit ?t=TOKEN, name}; fremde Adressen fallen weg. */
  function serverImg(b) {
    const src = HL.bildUrl(b && b.url, TOKEN);
    return src ? { src, name: HL.anzeigeName(b.name, b.url), save: true } : null;
  }

  /** Eigene Blase nach dem Echo: die lokalen data:-Vorschauen gegen die Bilder vom Server tauschen
   *  (spart Speicher bei langen Gespraechen, und "Speichern" in der Grossansicht geht sofort).
   *  Getauscht wird erst, wenn alle Server-Bilder geladen sind – sonst bleibt die Vorschau. */
  function serverImagesFor(row, imgs) {
    const old = row && row.querySelector('.u-imgs');
    const list = imgs.map(serverImg).filter(Boolean);
    if (!old || !list.length || list.length !== old.children.length) return;
    const box = userImages(list);
    const pics = [...box.querySelectorAll('img')];
    let left = pics.length;
    let failed = false;
    const one = (ok) => {
      if (!ok) failed = true;
      if (--left > 0 || failed || !old.isConnected) return;
      const at = [...old.children].indexOf(document.activeElement);
      old.replaceWith(box);
      if (at >= 0 && box.children[at]) box.children[at].focus({ preventScroll: true });
    };
    for (const img of pics) {
      img.addEventListener('load', () => one(true), { once: true });
      img.addEventListener('error', () => one(false), { once: true });
    }
  }

  /** Angehaengte Dateien in der eigenen Blase: Kaertchen mit Name und Groesse. */
  function userFiles(list) {
    const box = h('div', 'u-files');
    for (const d of list) {
      const k = h('span', 'u-file');
      k.title = d.name + ' · ' + dateiGroesse(d.groesse) + (d.kopie ? ' – als Kopie im Arbeitsordner' : ' – ' + kiName() + ' arbeitet mit dem Original');
      k.append(icon('file'), h('span', 'u-file-name', d.name), h('span', 'u-file-size', dateiGroesse(d.groesse)));
      box.append(k);
    }
    return box;
  }

  function userImages(list) {
    const box = h('div', 'u-imgs' + (list.length === 1 ? ' one' : ''));
    const shown = list.map((b) => ({ src: b.src, name: b.name || 'Bild', caption: b.name || '', save: b.save !== false }));
    list.forEach((b, k) => {
      const btn = h('button', 'u-img');
      btn.type = 'button';
      btn.title = (b.name || 'Bild') + ' – groß ansehen';
      btn.setAttribute('aria-label', 'Bild groß ansehen: ' + (b.name || 'Bild'));
      const img = h('img');
      img.alt = b.name || 'Bild';
      img.decoding = 'async';
      img.src = b.src;
      img.addEventListener('load', () => keepBottom());
      img.addEventListener('error', () => { btn.classList.add('broken'); btn.disabled = true; btn.title = 'Bild nicht mehr da'; });
      btn.append(img);
      btn.addEventListener('click', () => openLightbox(shown, k, btn));
      box.append(btn);
    });
    return box;
  }

  // Ausgaben der Befehle (/status, /kosten, /hilfe) haben eingerueckte Spalten:
  //   "  Provider:        deepseek"  oder  "  /hilfe              - Hilfe anzeigen"
  const RE_KV_STRICT = /^\s{2,}([^\s:\-*+\u2022>|#`\d][^:]{0,40}?):\s{2,}(\S.*)$/;
  const RE_KV = /^\s{2,}([^\s:\-*+\u2022>|#`\d][^:]{0,40}?):\s+(\S.*)$/;
  const RE_CMDROW = /^\s{2,}(\/[^\s-]\S*(?: [^\s-]\S*)*?)\s+-\s+(\S.*)$/;

  /** Zerlegt den Text in Markdown-Teile und Spalten-Bloecke. */
  function splitColumns(text) {
    const lines = String(text == null ? '' : text).replace(/\r\n?/g, '\n').split('\n');
    const parts = [];
    let md = [];
    let fence = false;
    let i = 0;
    const flushMd = () => { if (md.length) parts.push({ md: md.join('\n') }); md = []; };
    while (i < lines.length) {
      const l = lines[i];
      if (RE_FENCE.test(l)) fence = !fence;
      if (fence || !/^\s{2,}\S/.test(l)) { md.push(l); i++; continue; }
      // eingerueckter Abschnitt: nur umbauen, wenn er wirklich nach Spalten aussieht
      let j = i;
      let strong = 0;
      while (j < lines.length && /^\s{2,}\S/.test(lines[j]) && !RE_FENCE.test(lines[j])) {
        if (RE_KV_STRICT.test(lines[j]) || RE_CMDROW.test(lines[j])) strong++;
        j++;
      }
      if (strong < 2) { md.push(...lines.slice(i, j)); i = j; continue; }
      const rows = [];
      let cmds = 0;
      for (const row of lines.slice(i, j)) {
        let m;
        if ((m = row.match(RE_CMDROW))) { rows.push({ k: m[1], v: m[2], cmd: true }); cmds++; }
        else if ((m = row.match(RE_KV))) rows.push({ k: m[1].trim(), v: m[2] });
        else rows.push({ note: row.trim() });
      }
      // "Status:" direkt davor wird zur Ueberschrift des Blocks
      let title = '';
      const prev = md.length ? md[md.length - 1] : '';
      if (prev && /^\S.{0,60}:\s*$/.test(prev)) { title = prev.trim().replace(/:$/, ''); md.pop(); }
      flushMd();
      parts.push({ rows, title, cmds: cmds > rows.length / 2 });
      i = j;
    }
    flushMd();
    return parts;
  }

  const RE_ONOFF = /^(AN|AUS|ja|nein|an|aus)\b/;
  function kvValue(v) {
    const el = h('div', 'kv-v');
    const m = v.match(RE_ONOFF);
    if (m) {
      const on = /^(AN|ja|an)$/.test(m[1]);
      el.append(h('span', 'kv-pill' + (on ? ' on' : ''), m[1]), v.slice(m[1].length));
    } else {
      if (/^(\/|[A-Za-z]:\\|~\/)/.test(v)) el.classList.add('path');
      el.textContent = v;
    }
    return el;
  }

  function columnsBlock(part) {
    const wrap = h('div', 'kv-block');
    if (part.title) wrap.append(h('div', 'kv-title', part.title));
    const grid = h('div', 'kv' + (part.cmds ? ' cmds' : ''));
    for (const r of part.rows) {
      if (r.note != null) { grid.append(h('div', 'kv-note', r.note)); continue; }
      if (r.cmd) {
        const b = h('button', 'kv-k kv-cmd', r.k);
        b.type = 'button';
        b.title = 'In die Eingabe übernehmen';
        b.addEventListener('click', () => {
          let v = r.k;
          const ph = v.search(/\s[<[]/);
          if (ph > 0) v = v.slice(0, ph);
          input.value = v + (v !== r.k ? ' ' : '');
          autosize();
          focusInput();
          input.setSelectionRange(input.value.length, input.value.length);
          updateCmdPop();
        });
        grid.append(b, h('div', 'kv-v', r.v));
      } else {
        grid.append(h('div', 'kv-k', r.k), kvValue(r.v));
      }
    }
    wrap.append(grid);
    return wrap;
  }

  /** Markdown einer Systemkarte (mit Spalten-Bloecken) sicher einsetzen. */
  function fillCardBody(body, text) {
    const parts = splitColumns(text);
    if (parts.length === 1 && parts[0].md != null) {
      body.innerHTML = renderMarkdown(parts[0].md); // renderMarkdown escaped alles
      return;
    }
    for (const part of parts) {
      if (part.md != null) {
        if (!part.md.trim()) continue;
        const d = h('div', 'md');
        d.innerHTML = renderMarkdown(part.md); // escaped
        body.append(d);
      } else {
        body.append(columnsBlock(part));
      }
    }
  }

  // Hinweis-Karte mit Knopf (Wächter-Vorschlag, „Weitermachen“ nach einem Update): der Knopf schickt den
  // vom Server vorbereiteten Text als ganz normale Chat-Nachricht – Nova fragt dann wie immer nach, bevor sie
  // etwas verändert. Nie automatisch, nur auf diesen Klick.
  function karteKnopf(k) {
    const nachricht = k && typeof k === 'object' ? String(k.nachricht || '').trim() : '';
    if (!nachricht) return undefined;
    return {
      button: {
        label: String(k.label || 'Ausführen').slice(0, 40),
        onClick: (e) => {
          const b = e && e.currentTarget;
          if (b) { b.disabled = true; b.textContent = 'Übergeben'; }
          send(nachricht.slice(0, 1500));
        },
      },
    };
  }

  function addCard(level, mdText, opts) {
    const lv = ['info', 'warn', 'ok'].includes(level) ? level : 'info';
    const card = h('div', 'card ' + lv);
    card.setAttribute('role', 'note');
    card.append(icon(lv === 'warn' ? 'alert' : lv === 'ok' ? 'checkCircle' : 'info', 'card-ic'));
    const body = h('div', 'card-body md');
    fillCardBody(body, mdText);
    if (opts && opts.button) {
      const b = h('button', 'btn small primary', opts.button.label);
      b.type = 'button';
      b.addEventListener('click', opts.button.onClick);
      body.append(b);
    }
    card.append(body);
    msgs.append(card);
    added();
    return card;
  }

  // Live-Ansicht: Nova schreibt gerade eine Datei/einen Text (die Werkzeug-Argumente entstehen noch) - der Text
  // laeuft hier mit, statt dass man sekundenlang nichts sieht. Verschwindet, sobald das Werkzeug ausgefuehrt wird.
  let liveFeld = null;
  function liveSchreibenZeigen(ev) {
    if (!liveFeld || !liveFeld.isConnected) {
      liveFeld = h('div', 'live-schreiben');
      liveFeld.kopf = h('div', 'ls-kopf');
      liveFeld.pre = h('pre', 'ls-text');
      liveFeld.append(liveFeld.kopf, liveFeld.pre);
      msgs.append(liveFeld);
    }
    const name = String(ev.pfad || '').split(/[\\/]/).pop() || String(ev.werkzeug || '');
    liveFeld.kopf.textContent = '✍ ' + kiName() + ' schreibt ' + name + ' … ' + Number(ev.laenge || 0).toLocaleString('de-DE') + ' Zeichen';
    const zeilen = String(ev.text || '').split('\n');
    liveFeld.pre.textContent = zeilen.slice(-40).join('\n');
    liveFeld.pre.scrollTop = liveFeld.pre.scrollHeight;
    added();
  }
  function liveSchreibenWeg() {
    if (liveFeld) { try { liveFeld.remove(); } catch (_) {} }
    liveFeld = null;
  }

  // Schnellschreiben: Mail-Entwurf als Karte (bearbeitbar) - gesendet wird NUR mit diesem Knopf.
  function mailEntwurfKarte(ev) {
    const card = h('div', 'card ok mail-entwurf');
    card.setAttribute('role', 'group');
    card.append(icon('mail', 'card-ic'));
    const body = h('div', 'card-body');
    body.append(h('div', 'card-title', 'Mail-Entwurf – bereit zum Abschicken' + (ev.sekunden ? ' (' + String(ev.sekunden).replace('.', ',') + ' s)' : '')));
    const feld = (label, wert, platz) => {
      const z = h('label', 'me-zeile'); z.append(h('span', 'me-l', label));
      const i = h('input', 'input'); i.type = 'text'; i.value = wert || ''; if (platz) i.placeholder = platz;
      z.append(i); body.append(z); return i;
    };
    const konten = Array.isArray(ev.konten) ? ev.konten : [];
    let kontoSel = null;
    if (konten.length > 1) {
      const z = h('label', 'me-zeile'); z.append(h('span', 'me-l', 'Von'));
      kontoSel = h('select', 'input');
      for (const k of konten) { const o = h('option', null, k.email || k.id); o.value = k.id; kontoSel.append(o); }
      z.append(kontoSel); body.append(z);
    }
    const an = feld('An', ev.an, ev.an_name ? 'E-Mail-Adresse von ' + ev.an_name : 'E-Mail-Adresse');
    const betreff = feld('Betreff', ev.betreff, 'Betreff');
    const text = h('textarea', 'input me-text'); text.value = ev.text || ''; text.rows = Math.min(16, Math.max(5, String(ev.text || '').split('\n').length + 1));
    body.append(text);
    const reihe = h('div', 'me-knoepfe'); body.append(reihe);
    const status = h('div', 'me-status'); body.append(status);
    if (konten.length) {
      const senden = h('button', 'btn small primary', 'Senden'); senden.type = 'button';
      senden.addEventListener('click', async () => {
        if (!an.value.trim()) { an.focus(); status.textContent = 'Bitte eine Empfänger-Adresse eintragen.'; return; }
        if (!senden.dataset.sicher) {   // zweistufig: erst nachfragen, dann senden
          senden.dataset.sicher = '1'; senden.textContent = 'Wirklich an ' + an.value.trim() + ' senden?';
          setTimeout(() => { if (senden.isConnected && senden.dataset.sicher && !senden.disabled) { delete senden.dataset.sicher; senden.textContent = 'Senden'; } }, 5000);
          return;
        }
        senden.disabled = true; status.textContent = 'Sende …';
        let r = null;
        try {
          r = await post('/api/mail', { aktion: 'senden', id: kontoSel ? kontoSel.value : konten[0].id,
            an: an.value.trim(), betreff: betreff.value, text: text.value });
        } catch (e) { r = null; }
        if (r && r.ok) { status.textContent = 'Gesendet.'; senden.textContent = 'Gesendet'; card.classList.add('gesendet'); }
        else { senden.disabled = false; delete senden.dataset.sicher; senden.textContent = 'Senden'; status.textContent = (r && r.error) || 'Senden ging nicht.'; }
      });
      reihe.append(senden);
    } else {
      status.textContent = 'Noch kein Mail-Konto in Nova eingerichtet – du kannst den Text kopieren oder im Mailprogramm öffnen.';
      const mailto = h('button', 'btn small primary', 'Im Mailprogramm öffnen'); mailto.type = 'button';
      mailto.addEventListener('click', () => {
        const url = 'mailto:' + encodeURIComponent(an.value.trim()) + '?subject=' + encodeURIComponent(betreff.value)
          + '&body=' + encodeURIComponent(text.value.slice(0, 1800));
        window.open(url, '_blank');
      });
      reihe.append(mailto);
    }
    const kopieren = h('button', 'btn small secondary', 'Kopieren'); kopieren.type = 'button';
    kopieren.addEventListener('click', async () => {
      try { await navigator.clipboard.writeText((betreff.value ? 'Betreff: ' + betreff.value + '\n\n' : '') + text.value); toast('Kopiert.', 'ok'); }
      catch (e) { toast('Kopieren ging nicht.', 'warn'); }
    });
    reihe.append(kopieren);
    card.append(body);
    msgs.append(card);
    added();
    return card;
  }

  function addError(text) {
    const card = h('div', 'card error');
    card.setAttribute('role', 'alert');
    card.append(icon('alertCircle', 'card-ic'));
    const body = h('div', 'card-body');
    body.append(h('div', 'card-title', 'Fehler'), h('div', 'card-text', text || 'Unbekannter Fehler.'));
    const frag = h('button', 'btn small secondary card-ask', kiName() + ' fragen');
    frag.type = 'button';
    frag.title = 'Die Fehlermeldung an ' + kiName() + ' schicken – sie erklärt, was los ist, und behebt es, wenn sie kann';
    frag.addEventListener('click', () => {
      frag.disabled = true;
      send('Da kam gerade dieser Fehler: „' + String(text || '').slice(0, 600) + '“ – was ist da los, und kannst du es beheben?');
    });
    body.append(frag);
    card.append(body);
    msgs.append(card);
    added();
  }

  function addSysLine(ic, text) {
    const d = h('div', 'sys-line');
    d.append(icon(ic), h('span', null, text));
    msgs.append(d);
    added();
  }

  // Werkzeug-Namen freundlich anzeigen
  const TOOL_INFO = {
    datei_lesen: ['file', 'Datei lesen'],
    datei_schreiben: ['pen', 'Datei schreiben'],
    datei_bearbeiten: ['pen', 'Datei bearbeiten'],
    datei_loeschen: ['trash', 'Datei löschen'],
    ordner_auflisten: ['folder', 'Ordner ansehen'],
    shell_befehl: ['terminal', 'Befehl ausführen'],
    web_suche: ['search', 'Websuche'],
    web_abrufen: ['globe', 'Webseite abrufen'],
    merken: ['bookmark', 'Merken'],
    erinnern: ['brain', 'Erinnern'],
    vergessen: ['trash', 'Vergessen'],
    system_info: ['cpu', 'System-Info'],
    bildschirmfoto: ['monitor', 'Bildschirmfoto'],
    maus_klick: ['mouse', 'Mausklick'],
    tastatur_tippen: ['keyboard', 'Tippen'],
    tastenkombination: ['keyboard', 'Tastenkombination'],
    agent_beauftragen: ['bot', 'Agent beauftragen'],
    abwesenheit: ['moon', 'AFK-Modus'],
    bild_erstellen: ['image', 'Erstelle ein Bild …'],
    pc_optimieren: ['activity', 'PC optimieren'],
    lernkarten: ['cap', 'Lernkarten'],
  };
  function toolInfo(name) {
    const n = String(name || 'werkzeug');
    const known = pick(TOOL_INFO, n);
    if (known) return known;
    const label = n.replace(/_/g, ' ').trim() || 'Werkzeug';
    return ['wrench', label.charAt(0).toUpperCase() + label.slice(1)];
  }
  const ROLE_NAMES = { recherche: 'Recherche', helfer: 'Helfer', pruefer: 'Prüfer', 'prüfer': 'Prüfer' };
  const roleLabel = (r) => pick(ROLE_NAMES, String(r).toLowerCase()) ||
    (String(r).charAt(0).toUpperCase() + String(r).slice(1));

  function addChip(host, name, detail) {
    detail = detail == null ? '' : String(detail);
    let row = host.lastElementChild;
    if (!row || !row.classList.contains('tools')) {
      row = h('div', 'tools');
      host.append(row);
    }
    const last = row.lastElementChild;
    if (last && last.dataset.name === String(name) && (last.dataset.detail || '') === detail) {
      const n = (Number(last.dataset.count) || 1) + 1;
      last.dataset.count = String(n);
      last.querySelector('.chip-count').textContent = '×' + n;
      return;
    }
    const [ic, label] = toolInfo(name);
    if (detail) {
      // Aufklappbarer Chip: zeigt beim Antippen, was gerade passiert (Datei, Befehl, Suche).
      const item = h('details', 'chip-item');
      item.dataset.name = String(name);
      item.dataset.detail = detail;
      item.title = 'Werkzeug: ' + name + ' – antippen für Details';
      const sum = h('summary', 'chip');
      sum.append(icon(ic), h('span', 'chip-label', label), h('span', 'chip-count'), icon('chevron', 'chip-chev'));
      const dd = h('div', 'chip-dd');
      dd.append(h('span', 'chip-dd-text', detail));
      item.append(sum, dd);
      row.append(item);
    } else {
      const chip = h('span', 'chip');
      chip.dataset.name = String(name);
      chip.title = 'Werkzeug: ' + name;
      chip.append(icon(ic), h('span', 'chip-label', label), h('span', 'chip-count'));
      row.append(chip);
    }
  }

  function makeAgentBlock(role, task) {
    const el = h('details', 'agent running');
    el.open = true;
    const sum = h('summary');
    const st = h('span', 'agent-state');
    st.append(h('span', 'spinner'));
    const badge = h('span', 'agent-role');
    badge.append(icon('bot'), document.createTextNode('Agent ' + roleLabel(role)));
    const taskEl = h('span', 'agent-task', task || '');
    if (task) taskEl.title = task;
    const cnt = h('span', 'agent-count', 'arbeitet …');
    sum.append(st, badge, taskEl, cnt, icon('chevron', 'agent-chev'));
    const body = h('div', 'agent-body');
    el.append(sum, body);
    let touched = false;
    sum.addEventListener('click', () => { touched = true; });
    return {
      el, body, role, steps: 0, done: false,
      step() {
        this.steps++;
        cnt.textContent = this.steps === 1 ? '1 Schritt' : this.steps + ' Schritte';
      },
      /** kind: 'done' (Standard) oder 'stopped' (Antwort angehalten) */
      finish(kind) {
        if (this.done) return;
        this.done = true;
        const stopped = kind === 'stopped';
        el.classList.remove('running');
        el.classList.add(stopped ? 'stopped' : 'done');
        st.replaceChildren(icon(stopped ? 'pause' : 'check'));
        const word = stopped ? 'angehalten' : 'fertig';
        cnt.textContent = !this.steps ? word : (this.steps === 1 ? '1 Schritt' : this.steps + ' Schritte') + ' · ' + word;
        if (!touched) el.open = false;
      },
    };
  }

  /** Kurz fassen (fuer Beschriftungen) */
  const clip = (s, n) => (s.length > n ? s.slice(0, n - 1).trimEnd() + '…' : s);

  /** Erzeugtes Bild (Ereignis "image" bzw. Verlauf role "image"):
   *  {url: "/api/bild/e/<name>", name, prompt, pfad (relativ zum Arbeitsordner), anbieter} */
  function genImage(ev) {
    const url = HL.bildUrl(ev && ev.url, TOKEN);
    if (!url) return null;
    const name = HL.anzeigeName(ev.name, ev.url);
    const prompt = String(ev.prompt == null ? '' : ev.prompt).replace(/\s+/g, ' ').trim();
    const who = String(ev.anbieter == null ? '' : ev.anbieter).trim().slice(0, 40);
    const pfad = String(ev.pfad == null ? '' : ev.pfad).replace(/[\u0000-\u001f]/g, '').trim().slice(0, 300);
    const fig = h('figure', 'gen-img');
    const big = h('button', 'btn small secondary');
    big.type = 'button';
    big.append(icon('maximize'), h('span', null, 'Groß ansehen'));
    const save = h('a', 'btn small secondary');
    save.href = url;
    save.download = name;
    save.title = 'Bild speichern (' + name + ')';
    save.append(icon('download'), h('span', null, 'Speichern'));
    const view = h('button', 'gi-view');
    view.type = 'button';
    view.title = 'Groß ansehen';
    view.setAttribute('aria-label', 'Bild groß ansehen' + (prompt ? ': ' + clip(prompt, 120) : ''));
    const img = h('img');
    img.alt = prompt ? 'Erstelltes Bild: ' + clip(prompt, 240) : 'Erstelltes Bild';
    img.decoding = 'async';
    img.addEventListener('load', () => { fig.classList.add('loaded'); keepBottom(); });
    img.addEventListener('error', () => {
      fig.classList.add('broken');
      view.disabled = true;
      view.replaceChildren(icon('image'), h('span', null, 'Das Bild ist nicht mehr da.'));
      save.hidden = true;
      big.hidden = true;
    });
    img.src = url;
    view.append(img);
    const cap = h('figcaption', 'gi-cap');
    const whoEl = h('span', 'gi-who');
    whoEl.append(icon('sparkles'), h('span', null, who ? 'Erstellt mit ' + who : 'Erstelltes Bild'));
    cap.append(whoEl);
    if (prompt) {
      const p = h('span', 'gi-prompt', '„' + clip(prompt, 180) + '“');
      p.title = clip(prompt, 2000);
      cap.append(p);
    }
    if (pfad) {
      const pa = h('span', 'gi-path');
      pa.append(icon('folder'), h('span', null, 'Gespeichert im Arbeitsordner: ' + pfad));
      cap.append(pa);
    }
    const btns = h('div', 'gi-btns');
    btns.append(big, save);
    fig.append(view, cap, btns);
    const item = [{ src: url, name, caption: (who ? who + (prompt ? ' – ' : '') : '') + clip(prompt, 400), save: true }];
    view.addEventListener('click', () => openLightbox(item, 0, view));
    big.addEventListener('click', () => openLightbox(item, 0, big));
    return fig;
  }

  /** Eine KI-Antwort (Sprechblase) mit Text-Abschnitten, Chips, Agenten. */
  class Reply {
    constructor(zeit) {
      this.row = h('div', 'msg ai');
      this.row.append(aiAvatar());
      const col = h('div', 'ai-col');
      this.bubble = h('div', 'bubble');
      this.content = h('div', 'content');
      this.live = h('div', 'live');
      this.bubble.append(this.content, this.live);
      this.meta = h('div', 'meta');
      // Live-Antwort: aktuelle Uhrzeit. Verlauf-Aufbau: die gespeicherte Zeit (sonst nichts).
      if (!histBuilding) this.meta.append(zeitEl());
      else if (zeit != null) this.meta.append(zeitEl(zeit));
      col.append(this.bubble, this.meta);
      this.row.append(col);
      this.seg = null;
      this.segs = [];
      this.agents = [];
      this.think = null;
      this.active = false;
      msgs.append(this.row);
      added();
    }

    begin() {
      this.active = true;
      this.row.setAttribute('aria-busy', 'true');
      this.updateLive();
    }

    gedanken(t) {
      // Live-Gedanken: eigenes, aufklappbares Feld vor der Antwort; zeigt den GANZEN Denk-Text (die Antwort
      // selbst bleibt davon getrennt). Liest du darin weiter oben, bleibt die Stelle stehen – nachgefuehrt
      // wird nur, solange du ganz unten bist (Owner-Wunsch 16.12.2026: nicht immer nach unten springen).
      if (!t) return;
      if (!this.denk || this.denk.zu) {
        const box = h('details', 'gedanken');
        box.open = true;
        const kopf = h('summary', null, 'Gedanken');
        const inhalt = h('div', 'gedanken-text');
        box.append(kopf, inhalt);
        this.content.append(box);
        this.seg = null;   // folgender Antwort-Text beginnt NACH den Gedanken
        const d = { box, kopf, inhalt, roh: '', t0: Date.now(), timer: 0, zu: false, leser: false };
        this.denk = d;
        // Hochgescrollt = du liest -> nicht mehr nachfuehren; wieder ganz unten = wieder mitlaufen.
        inhalt.addEventListener('scroll', () => {
          if (d.setzt) return;
          d.leser = inhalt.scrollHeight - inhalt.scrollTop - inhalt.clientHeight > 24;
        }, { passive: true });
        // Selbst auf- oder zugeklappt: dann entscheidest du, nicht der Antwortbeginn.
        kopf.addEventListener('click', () => { d.angefasst = true; });
      }
      const d = this.denk;
      d.roh += t;
      if (!d.timer) {
        d.timer = setTimeout(() => {
          d.timer = 0;
          const el = d.inhalt;
          const roh = d.roh.length > 200000 ? '… ' + d.roh.slice(-200000) : d.roh;
          if (d.leser) {
            const oben = el.scrollTop;      // Lesestelle halten
            el.textContent = roh;
            d.setzt = true; el.scrollTop = oben; d.setzt = false;
          } else {
            el.textContent = roh;
            d.setzt = true; el.scrollTop = el.scrollHeight; d.setzt = false;
          }
          keepBottom();
        }, 90);
      }
    }

    gedankenZu() {
      // Antwort beginnt: Gedanken einklappen (bleiben zum Nachlesen aufklappbar). Liest du gerade darin
      // (hochgescrollt) oder hast das Feld selbst angefasst, bleibt es offen und an deiner Stelle.
      const d = this.denk;
      if (!d || d.zu) return;
      if (d.timer) { clearTimeout(d.timer); d.timer = 0; }
      const oben = d.inhalt.scrollTop;
      d.inhalt.textContent = d.roh;
      d.box.classList.add('fertig');
      if (d.leser || d.angefasst) {
        d.setzt = true; d.inhalt.scrollTop = oben; d.setzt = false;
      } else {
        d.box.open = false;
      }
      d.kopf.textContent = 'Gedanken (' + Math.max(1, Math.round((Date.now() - d.t0) / 1000)) + ' s)';
      d.zu = true;
    }

    text(t) {
      if (!t) return;
      this.gedankenZu();
      if (!this.seg) {
        const el = h('div', 'md seg');
        this.content.append(el);
        this.seg = { el, raw: '', timer: 0, last: 0, dirty: false };
        this.segs.push(this.seg);
      }
      const seg = this.seg;
      seg.raw += t;
      seg.dirty = true;
      if (!seg.timer) {
        // Neu-Rendern gedrosselt (hoechstens ca. 12x pro Sekunde)
        const wait = Math.max(0, 80 - (performance.now() - seg.last));
        seg.timer = setTimeout(() => { seg.timer = 0; this.paint(seg); }, wait);
      }
    }

    paint(seg) {
      seg.last = performance.now();
      seg.dirty = false;
      seg.el.innerHTML = renderMarkdown(seg.raw); // sicher: escaped
      keepBottom();
    }

    flush() {
      for (const s of this.segs) {
        if (s.timer) { clearTimeout(s.timer); s.timer = 0; }
        if (s.dirty) this.paint(s);
      }
    }

    agentFor(role) {
      return this.agents.find((b) => b.role === role && !b.done) ||
        [...this.agents].reverse().find((b) => b.role === role) || null;
    }

    tool(name, agent, detail) {
      const blk = agent ? this.agentFor(agent) : null;
      if (blk) {
        addChip(blk.body, name, detail);
        blk.step();
      } else {
        addChip(this.content, name, detail);
        this.seg = null;
      }
      keepBottom();
    }

    agent(phase, role, task) {
      role = String(role || 'agent');
      if (phase === 'start') {
        const blk = makeAgentBlock(role, task);
        this.content.append(blk.el);
        this.agents.push(blk);
        this.seg = null;
      } else {
        const blk = this.agents.find((b) => b.role === role && !b.done);
        if (blk) blk.finish();
      }
      keepBottom();
    }

    info(text) {
      const d = h('div', 'info-line');
      d.append(icon('info'), h('span', null, text || ''));
      this.content.append(d);
      this.seg = null;
      keepBottom();
    }

    /** Erzeugtes Bild in diese Antwort (ersetzt die Fortschritts-Zeile). */
    image(ev) {
      const fig = genImage(ev);
      if (!fig) return false;
      this.dropProgress();
      this.content.append(fig);
      this.seg = null;
      keepBottom();
      return true;
    }

    /** "In der Warteschlange: Platz 3, ca. 40 s" – EINE Zeile, die sich aktualisiert. */
    progress(text) {
      const t = String(text || '').trim();
      if (!t) return;
      if (!this.prog || !this.prog.isConnected) {
        const d = h('div', 'info-line img-progress');
        d.append(h('span', 'spinner'), h('span', 'ip-text'));
        this.content.append(d);
        this.prog = d;
        this.seg = null;
      }
      this.prog.querySelector('.ip-text').textContent = clip(t, 200);
      keepBottom();
    }

    dropProgress() {
      if (this.prog) this.prog.remove();
      this.prog = null;
    }

    thinking(on) {
      if (on && !this.think) {
        const el = h('div', 'thinking');
        const time = h('span', 'thinking-time');
        el.append(h('span', 'spinner'), h('span', 'thinking-text', 'Denkt nach …'), time);
        const t0 = Date.now();
        const tick = () => { time.textContent = '(' + Math.floor((Date.now() - t0) / 1000) + ' s)'; };
        tick();
        this.think = { el, iv: setInterval(tick, 1000) };
      } else if (!on && this.think) {
        clearInterval(this.think.iv);
        this.think.el.remove();
        this.think = null;
      }
      this.updateLive();
    }

    updateLive() {
      // Denk-Anzeige oder Tipp-Punkte am Ende der Blase (nur bei Aenderung neu)
      const want = this.think ? this.think.el : this.active ? 'dots' : '';
      if (want === this.liveKind) return;
      this.liveKind = want;
      this.live.replaceChildren();
      if (this.think) this.live.append(this.think.el);
      else if (this.active) {
        const d = h('span', 'dots');
        d.setAttribute('aria-label', 'schreibt');
        d.append(h('i'), h('i'), h('i'));
        this.live.append(d);
      }
      keepBottom();
    }

    rawText() {
      return this.segs.map((s) => s.raw.trim()).filter(Boolean).join('\n\n');
    }

    isEmpty() {
      return !this.content.childElementCount ||
        (!this.rawText() && !this.content.querySelector('.chip, .agent, .info-line, .gen-img'));
    }

    /** Timer anhalten, wenn die Blase verworfen wird (z.B. neues Gespraech). */
    dispose() {
      for (const s of this.segs) if (s.timer) { clearTimeout(s.timer); s.timer = 0; }
      this.thinking(false);
      this.active = false;
    }

    /** kind: 'done' | 'stopped' | 'error' */
    finish(kind) {
      this.flush();
      this.thinking(false);
      this.dropProgress(); // fertig (oder abgebrochen): "In der Warteschlange …" stimmt nicht mehr
      for (const b of this.agents) b.finish(kind === 'stopped' ? 'stopped' : 'done');
      this.active = false;
      this.row.removeAttribute('aria-busy');
      this.updateLive();
      if (this.isEmpty()) {
        this.row.remove();
        updateEmpty();
        if (kind === 'stopped') addSysLine('pause', 'Antwort angehalten');
        return;
      }
      this.meta.replaceChildren();
      if (kind === 'stopped') {
        const b = h('span', 'badge stopped');
        b.append(icon('pause'), document.createTextNode('angehalten'));
        this.meta.append(b);
      }
      const raw = this.rawText();
      if (raw) {
        const c = h('button', 'meta-btn');
        c.type = 'button';
        c.append(icon('copy'), h('span', null, 'Kopieren'));
        c.addEventListener('click', () => copyText(raw, c));
        this.meta.append(c);
      }
      if (!this.row.classList.contains('aside')) this.meta.append(loeschKnopf(this.row));
      keepBottom();
    }
  }

  let reply = null;

  function ensureReply() {
    if (!reply) {
      reply = new Reply();
      reply.begin();
    }
    return reply;
  }

  function endReply(kind) {
    if (!reply) {
      if (kind === 'stopped') addSysLine('pause', 'Antwort angehalten');
      return;
    }
    reply.finish(kind);
    reply = null;
  }

  // Zwischenfrage: eine getrennte "nebenbei"-Antwort, waehrend die Hauptantwort weiterlaeuft.
  // Jede bekommt eine eigene Reply-Blase (unabhaengig vom Haupt-"reply").
  const asideBubbles = new Map(); // id -> Reply

  function asideStart(ev) {
    const id = String(ev.id || '');
    if (!id || asideBubbles.has(id)) return;
    const r = new Reply();
    r.row.classList.add('aside');
    const head = h('div', 'aside-head');
    head.append(icon('help'), h('span', 'aside-tag', 'Zwischenfrage'));
    head.append(h('span', 'aside-note', 'nebenbei – ich arbeite weiter'));
    r.bubble.insertBefore(head, r.content);
    const frage = String(ev.frage || '').trim();
    // Die Frage als nicht entfernbares Element (zaehlt als Inhalt, bleibt also auch bei leerer Antwort stehen).
    const q = h('div', 'info-line aside-q');
    q.textContent = frage || '(Bild)';
    r.content.append(q);
    r.begin();
    asideBubbles.set(id, r);
  }

  function asideChunk(ev) {
    const r = asideBubbles.get(String(ev.id || ''));
    if (r) r.text(String(ev.text == null ? '' : ev.text));
  }

  function asideEnd(ev) {
    const id = String(ev.id || '');
    const r = asideBubbles.get(id);
    if (!r) return;
    asideBubbles.delete(id);
    r.finish(ev && ev.abgebrochen ? 'stopped' : 'done');
  }

  function asideError(ev) {
    const id = String(ev.id || '');
    const r = asideBubbles.get(id);
    asideBubbles.delete(id);
    if (!r) return;
    r.info(String((ev && ev.text) || 'Die Zwischenfrage ging nicht.'));
    r.finish('error');
  }

  // Kopieren (Codebloecke und ganze Antworten)
  async function copyText(text, btn) {
    let ok = false;
    try {
      await navigator.clipboard.writeText(text);
      ok = true;
    } catch (_) {
      const ta = h('textarea');
      ta.value = text;
      ta.setAttribute('readonly', '');
      ta.className = 'sr-only';
      document.body.append(ta);
      ta.select();
      try { ok = document.execCommand('copy'); } catch (__) { ok = false; }
      ta.remove();
    }
    if (!btn) return;
    const label = btn.querySelector('span:not(.ic)');
    if (!ok) { toast('Kopieren hat nicht geklappt.', 'error'); return; }
    btn.classList.add('done');
    if (label) label.textContent = 'Kopiert';
    btn.querySelector('.ic').replaceWith(icon('check'));
    setTimeout(() => {
      btn.classList.remove('done');
      if (label) label.textContent = 'Kopieren';
      btn.querySelector('.ic').replaceWith(icon('copy'));
    }, 1600);
  }
  msgs.addEventListener('click', (e) => {
    const b = e.target.closest('[data-copy]');
    if (!b) return;
    const code = b.closest('.code');
    if (code) copyText(code.querySelector('code').textContent, b);
  });

  // =====================================================================
  // Senden & Stopp
  // =====================================================================
  const pendingSent = []; // lokal schon angezeigt, Echo vom Server steht noch aus
  const ownMsgs = [];     // fuer Pfeil hoch
  let recallIdx = -1;

  function rememberOwn(text) {
    if (text.startsWith('\u{1F511} Schlüssel ')) return; // gekuerzter Schluessel: nutzlos fuer Pfeil hoch
    if (ownMsgs[ownMsgs.length - 1] !== text) ownMsgs.push(text);
    if (ownMsgs.length > 100) ownMsgs.shift();
  }

  // Geheime Befehle (Passwort/Codewort): die Blase zeigt nur Punkte, Pfeil-hoch merkt sie nie. Der Server faengt
  // sie ab, bevor irgendetwas an die KI geht (controller.send).
  const GEHEIME_BEFEHLE = ['/owner-generator-passwort', '/codewort'];
  function geheimMaskiert(text) {
    const low = String(text || '').toLowerCase();
    const b = GEHEIME_BEFEHLE.find((x) => low === x || low.startsWith(x + ' '));
    return b ? b + (text.trim().length > b.length ? ' ••••••' : '') : null;
  }

  // Eingefuegter API-Schluessel: nie voll anzeigen. Gleiche Regel wie der Server
  // (schluessel.find_key/mask), damit die gekuerzte Blase zum Echo passt.
  const RE_CHAT_KEY = /(^|[^A-Za-z0-9_-])(sk-[A-Za-z0-9_-]{20,})(?![A-Za-z0-9_-])/;
  const maskKey = (k) => (k.length > 12 ? k.slice(0, 6) + '…' + k.slice(-4) : '…');
  /** Was der Server als Echo zeigen wird – null, wenn kein Schluessel im Text steckt. */
  function keyShown(text) {
    const m = RE_CHAT_KEY.exec(text);
    if (!m) return null;
    const key = m[2];
    if (!text.startsWith('/')) return '\u{1F511} Schlüssel ' + maskKey(key);
    return text.split(key).join(maskKey(key));
  }

  /** interrupt: die laufende Antwort anhalten und diese Nachricht sofort beantworten (Strg+Enter).
   *  Getippte Nachrichten (fromInput) nehmen die angehaengten Bilder mit – Befehle ("/…") nie. */
  /** "=discord token …" -> "/discord token …" – nur fuer bekannte Einrichtungs-Namen (gleiche Regel wie der
   *  Server); "=SUMME(A1:A3)" oder "=2+2" bleiben normaler Text. */
  function einrichtungUmschreiben(text) {
    const m = /^=([A-Za-zÄÖÜäöüß-]+)(?=\s|$)/.exec(text);
    if (!m) return text;
    const name = m[1].toLowerCase();
    const bekannt = einrichtung.some((c) => c.cmd.slice(1).split(/\s+/)[0].toLowerCase() === name);
    return bekannt ? '/' + name + text.slice(m[0].length) : text;
  }

  async function send(text, fromInput, interrupt) {
    text = einrichtungUmschreiben(String(text || '').trim());
    if (ended) return false;
    const tray = fromInput && !text.startsWith('/') ? chatTray : null;
    if (tray && tray.busy()) {
      toast('Einen Moment – die Anhänge werden noch vorbereitet.', 'info');
      return false;
    }
    const imgs = tray ? tray.items.slice() : [];
    if (!text && !imgs.length) return false;
    Werkzeug.nebenChat();   // offene ganze Seite neben den Chat ruecken, damit man die Antwort sieht
    // /sprachmodus (/jarvis), /tutorial und /feedback oeffnen die Ansichten direkt im Fenster (nicht senden)
    const low = text.toLowerCase();
    if (low === '/sprachmodus' || low === '/sprechen' || low === '/jarvis' || low === '/tutorial' || low === '/tour' || low === '/tour2' || low === '/grosse-tour' || low === '/große-tour' || low === '/feedback' || low === '/bewertung' || low === '/show') {
      if (fromInput) {
        input.value = '';
        autosize();
        closeCmdPop();
      }
      rememberOwn(text);
      recallIdx = -1;
      if (low === '/sprachmodus' || low === '/sprechen' || low === '/jarvis') startJarvis();
      else if (low === '/feedback' || low === '/bewertung') openFeedback({ trigger: 'menue' });
      else if (low === '/tour2' || low === '/grosse-tour' || low === '/große-tour') startTour({ detail: true, voice: true });
      else if (low === '/show') ShowModus.oeffnen();
      else startTour();
      return true;
    }
    // "/neu" waehrend AFK: erst der Bericht (sonst loescht das neue Gespraech ihn ungesehen)
    if (/^\/neu(\s|$)/.test(low) && afkBlocksNew()) return false;
    // Schluessel: Blase nur gekuerzt (wie das Echo) und nicht fuer Pfeil hoch merken
    const masked = geheimMaskiert(text) || keyShown(text);
    const shown = masked || text;
    const cid = HL.neueId(); // Echo vom Server ("user" mit client_id) gehoert zu genau dieser Blase
    // Arbeitet die KI noch, wartet die Nachricht – ihre Blase kommt erst, wenn sie drankommt
    // (Ereignis "user"). Sonst gleich anzeigen.
    let row = null;
    let p = null;
    if (!busy) {
      row = addUser(shown, imgs.filter((b) => b.data).map((b) => ({ src: b.data, name: b.name, save: false })), undefined,
        imgs.filter((b) => b.datei_id));
      p = { text: shown, row, t: Date.now(), cid, imgs: imgs.length };
      pendingSent.push(p);
    }
    if (!masked && text) rememberOwn(text);
    recallIdx = -1;
    if (fromInput) {
      input.value = '';
      autosize();
      closeCmdPop();
    }
    if (tray && imgs.length) tray.clear();
    if (row) toBottom(true);
    const body = spurBody({ text, interrupt: !!interrupt, client_id: cid });   // an die aktive Spur
    if (imgs.length) body.images = imgs.map((b) => (b.datei_id ? { datei_id: b.datei_id } : { name: b.name, data: b.data }));
    const r = await post('/api/send', body);
    if (!r.ok) {
      if (p) {
        const k = pendingSent.indexOf(p);
        if (k >= 0) pendingSent.splice(k, 1);
        row.remove();
        updateEmpty();
      }
      if (fromInput && !input.value) { input.value = text; autosize(); }
      if (tray && imgs.length) tray.restore(imgs); // nichts geht verloren
      toast(r.error || 'Senden hat nicht geklappt.', 'error', imgs.length ? 6000 : undefined);
      return false;
    }
    if (r.queued) {
      // Die KI war doch beschaeftigt: die Nachricht wartet. Eine schon gezeigte Blase wieder
      // wegnehmen (ausser ihr Echo kam schon – dann ist sie bereits dran).
      const k = p ? pendingSent.indexOf(p) : -1;
      if (k >= 0) {
        pendingSent.splice(k, 1);
        row.remove();
        updateEmpty();
      }
      if ((!p || k >= 0) && shown) {
        queuedOwn.push(shown);
        if (queuedOwn.length > 40) queuedOwn.shift();
        // Schluessel: der Server gibt ihn nach "Stopp" nie zurueck (er geht nie ueber die Ereignisse) –
        // den Text nur hier im Fenster merken, damit er dann nicht spurlos verschwindet
        if (masked && r.id != null) {
          ownKeys.set(String(r.id), { raw: text, shown });
          if (ownKeys.size > 20) ownKeys.delete(ownKeys.keys().next().value);
        }
      }
      if (r.interrupt && r.id != null) {
        qs.now.set(String(r.id), Date.now()); // kommt gleich – nicht mit "Jetzt"/"✕" anbieten
        renderQueue();
      }
    }
    if (r.afk_ended) afkBack(); // du bist zurueck: Band zeigt "Willkommen zurueck", bis state.afk weg ist
    return true;
  }

  /** Ereignis "retract": die letzte Frage wurde mit einem Nachtrag zusammengefasst –
   *  ihre Blase und die angefangene (leere) Antwort verschwinden; die neue Frage kommt gleich. */
  function onRetract() {
    let el;
    if (reply) {
      el = reply.row.previousElementSibling;
      reply.dispose();
      reply.row.remove();
      reply = null;
    } else el = msgs.lastElementChild;
    // nur ueber Systemkarten/-zeilen hinweg suchen, nie eine aeltere Antwort ueberspringen
    while (el && !el.classList.contains('msg')) el = el.previousElementSibling;
    if (el && el.classList.contains('user')) {
      const text = el.querySelector('.bubble') ? el.querySelector('.bubble').textContent.trim() : '';
      const k = pendingSent.findIndex((p) => p.row === el);
      if (k >= 0) pendingSent.splice(k, 1);
      if (ownMsgs[ownMsgs.length - 1] === text) ownMsgs.pop();
      el.remove();
    }
    updateEmpty();
  }

  /** Info-Zeile ausserhalb einer Antwort (z.B. "Live-Mitschrift: 40 % geladen") – keine leere Blase. */
  function addInfoLine(text) {
    const progress = /^Live-Mitschrift:\s*\d+\s*%/i.test(text);
    const lastEl = msgs.lastElementChild;
    if (progress && lastEl && lastEl.dataset.kind === 'live-progress') {
      lastEl.querySelector('span:not(.ic)').textContent = text;
      return;
    }
    addSysLine('info', text);
    if (progress) msgs.lastElementChild.dataset.kind = 'live-progress';
  }

  /** Ereignis "user": {text, images: [{url, name}], client_id}. Die eigene Blase (schon gezeigt)
   *  erkennt das Fenster an der client_id; aeltere KI ohne client_id: am Text. */
  function onUserEcho(ev) {
    const t = String(ev.text == null ? '' : ev.text).trim();
    const imgs = HL.normBilder(ev.images);
    const cid = ev.client_id == null ? '' : String(ev.client_id);
    queueStarted();
    // eigener wartender Schluessel ist dran (wird jetzt eingerichtet): nicht mehr merken
    for (const [id, o] of ownKeys) if (o.shown === t) { ownKeys.delete(id); break; }
    // aeltere Eintraege (ohne Echo) aufraeumen
    while (pendingSent.length && Date.now() - pendingSent[0].t > 60000) pendingSent.shift();
    let k = cid ? pendingSent.findIndex((p) => p.cid === cid) : -1;
    if (k < 0 && !cid) k = pendingSent.findIndex((p) => p.text === t && !p.imgs);
    if (k >= 0) {
      const own = pendingSent.splice(k, 1)[0];
      if (own.imgs && imgs.length) serverImagesFor(own.row, imgs);
      return;
    }
    if (!t && !imgs.length && !HL.normDateien(ev.images).length) return;
    addUser(t, imgs.map(serverImg).filter(Boolean), undefined, ev.images);
    if (!t) return;
    // eigene wartende Nachricht kommt dran: schon fuer Pfeil hoch gemerkt
    const q = queuedOwn.indexOf(t);
    if (q >= 0) queuedOwn.splice(q, 1);
    else rememberOwn(t);
  }

  async function stop() {
    const keyIds = queueAll().map((it) => it.id).filter((id) => ownKeys.has(id));
    const r = await post('/api/stop', spurBody({}));   // die aktive Spur anhalten
    if (!r.ok) { toast(r.error || 'Anhalten hat nicht geklappt.', 'error'); return; }
    // wartende Schluessel kommen vom Server nicht zurueck: kurz auf das Echo warten (war er schon dran?),
    // sonst lokal wieder ins Feld
    if (keyIds.length) setTimeout(() => keysBack(keyIds), 700);
  }

  function keysBack(ids) {
    const waiting = new Set(queueAll().map((it) => it.id));
    const raws = [];
    for (const id of ids) {
      const o = ownKeys.get(id);
      if (!o || waiting.has(id)) continue;
      ownKeys.delete(id);
      raws.push(o.raw);
    }
    if (!raws.length || ended) return;
    const v = input.value.replace(/^\s+|\s+$/g, '');
    input.value = (v ? v + '\n' : '') + raws.join('\n');
    autosize();
    recallIdx = -1;
    closeCmdPop();
    if (focusInput()) {
      input.setSelectionRange(input.value.length, input.value.length);
      input.scrollTop = input.scrollHeight;
    }
    toast(raws.length > 1 ? 'Deine Schlüssel sind noch nicht eingerichtet – sie stehen wieder im Feld. Zum Einrichten einfach senden.'
      : 'Dein Schlüssel ist noch nicht eingerichtet – er steht wieder im Feld. Zum Einrichten einfach senden.', 'info', 6500);
  }

  sendBtn.addEventListener('click', (e) => {
    send(input.value, true, e.ctrlKey || e.metaKey);
    focusInput();
  });
  stopBtn.addEventListener('click', () => stop());
  hintNow.addEventListener('click', () => {
    send(input.value, true, true);
    focusInput();
  });

  // =====================================================================
  // Warteschlange (state.queue): Nachrichten, die warten, bis die KI fertig ist
  //  "Jetzt" = POST /api/queue {action:"now", id} (unterbricht die laufende Antwort),
  //  "✕" = {action:"remove", id}, "Alle entfernen" = {action:"clear"}.
  // =====================================================================
  const queuedOwn = [];  // eigene wartende Nachrichten (fuer Pfeil hoch schon gemerkt)
  const ownKeys = new Map(); // Warteschlangen-Nummer -> {raw, shown}: eigener wartender Schluessel (nur lokal)
  const qs = {
    now: new Map(),      // Nummer -> Zeitpunkt: "Jetzt" gedrueckt / Strg+Enter: kommt gleich
    removing: new Set(), // "✕" / "Alle entfernen" gedrueckt: schon ausblenden
    sig: '',
    startAt: 0,          // wann zuletzt eine Nachricht drankam (Ereignis "user")
    timer: 0,
    editing: null,       // id der wartenden Nachricht, die du gerade bearbeitest (wird "gehalten")
    editValue: '',       // aktueller Text im Bearbeiten-Feld (bleibt beim Neuzeichnen erhalten)
  };
  const qBox = byId('queue');
  const qList = byId('q-list');
  const qClear = byId('q-clear');

  function queueAll() {
    const list = Array.isArray(state.queue) ? state.queue : [];
    return list.filter((it) => it && typeof it === 'object' && it.id != null)
      .map((it) => ({ id: String(it.id), text: String(it.text == null ? '' : it.text),
                      held: !!it.held, pics: HL.anzahlBilder(it.images), anh: HL.anhangText(it.images) }));
  }

  function renderQueue() {
    const all = queueAll();
    // Eine serverseitig "gehaltene" Nachricht (z.B. nach dem Neuladen der Seite) wieder ins Bearbeiten holen;
    // ist die bearbeitete Nachricht nicht mehr da (gesendet/entfernt), Bearbeiten beenden.
    const heldNow = all.find((it) => it.held);
    if (qs.editing == null && heldNow) { qs.editing = heldNow.id; qs.editValue = heldNow.text; }
    if (qs.editing != null && !all.some((it) => it.id === qs.editing)) { qs.editing = null; qs.editValue = ''; }
    // Merker aufraeumen: was nicht mehr wartet, braucht keinen mehr
    const ids = new Set(all.map((it) => it.id));
    for (const set of [qs.now, qs.removing]) for (const id of [...set.keys()]) if (!ids.has(id)) set.delete(id);
    const items = ended ? [] : all.filter((it) => !qs.removing.has(it.id));
    // "kommt gleich …" (ohne Knoepfe) nur fuer die erste wartende Nachricht – und nur, solange sie
    // wirklich gleich kommt (siehe queueGoing)
    const goingId = items.length && queueGoing(items[0].id) ? items[0].id : null;
    const sig = JSON.stringify([items, goingId, qs.editing]);
    if (sig === qs.sig) return;
    qs.sig = sig;
    // Fokus in der Liste merken (gleicher Knopf derselben Nachricht, sonst der Nachbar)
    const ae = document.activeElement;
    let fId = null;
    let fAct = '';
    let fIdx = -1;
    if (ae && qBox.contains(ae)) {
      const li = ae.closest('[data-qid]');
      fId = li ? li.dataset.qid : null;
      fAct = ae.dataset.qact || (ae === qClear ? 'clear' : '');
      fIdx = li ? [...qList.children].indexOf(li) : -1;
    }
    qList.replaceChildren();
    items.forEach((it, k) => {
      const one = it.text.replace(/\s+/g, ' ').trim() || (it.pics ? it.anh || HL.bildText(it.pics) : '…');
      const short = (one.length > 60 ? one.slice(0, 59) + '…' : one) + (it.pics && it.text.trim() ? ' (' + (it.anh || HL.bildText(it.pics)) + ')' : '');
      if (it.id === qs.editing) {   // Bearbeiten-Modus: Textfeld statt Knoepfe; wird nicht von selbst gesendet
        const eli = h('li', 'q-item q-editing');
        eli.dataset.qid = it.id;
        eli.append(h('span', 'q-num', String(k + 1)));
        const inp = h('input', 'q-edit');
        inp.type = 'text';
        inp.value = qs.editValue;
        inp.setAttribute('aria-label', 'Wartende Nachricht bearbeiten – Enter sendet, Esc bricht ab');
        inp.addEventListener('input', () => { qs.editValue = inp.value; });
        inp.addEventListener('keydown', (e) => {
          if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); commitQueueEdit(it.id); }
          else if (e.key === 'Escape') { e.preventDefault(); cancelQueueEdit(it.id); }
        });
        const ok = h('button', 'q-btn q-send', 'Senden');
        ok.type = 'button'; ok.dataset.qact = 'commit'; ok.title = 'Jetzt senden (Enter)';
        const cancel = h('button', 'q-btn q-del');
        cancel.type = 'button'; cancel.dataset.qact = 'cancel'; cancel.title = 'Abbrechen (Esc)';
        cancel.append(icon('x'));
        eli.append(inp, ok, cancel);
        qList.append(eli);
        return;
      }
      const going = it.id === goingId;
      const li = h('li', 'q-item' + (going ? ' going' : ''));
      li.dataset.qid = it.id;
      const txt = h('span', 'q-text', one);
      txt.title = it.text.length > 600 ? it.text.slice(0, 599) + '…' : it.text || one;
      li.append(h('span', 'q-num', String(k + 1)));
      if (it.pics) { // "📎 2": diese Nachricht hat Bilder dabei
        const a = h('span', 'q-att');
        a.title = HL.bildText(it.pics) + ' dabei';
        a.append(icon('paperclip'), h('span', null, String(it.pics)), h('span', 'sr-only', ' ' + HL.bildText(it.pics) + ':'));
        li.append(a);
      }
      li.append(txt);
      if (going) {
        const g = h('span', 'q-going');
        g.append(h('span', 'spinner'), h('span', null, 'kommt gleich …'));
        li.append(g);
      } else {
        const now = h('button', 'q-btn q-now', 'Jetzt');
        now.type = 'button';
        now.dataset.qact = 'now';
        now.title = 'Jetzt senden – unterbricht die laufende Antwort';
        now.setAttribute('aria-label', 'Jetzt senden (unterbricht die laufende Antwort): ' + short);
        const del = h('button', 'q-btn q-del');
        del.type = 'button';
        del.dataset.qact = 'remove';
        del.append(icon('x'));
        del.title = 'Entfernen – wird nicht gesendet';
        del.setAttribute('aria-label', 'Entfernen: ' + short);
        const edit = h('button', 'q-btn q-edit-btn');
        edit.type = 'button';
        edit.dataset.qact = 'edit';
        edit.append(icon('pencil'));
        edit.title = 'Bearbeiten – hält die Nachricht an, du änderst sie in Ruhe und sendest mit Enter';
        edit.setAttribute('aria-label', 'Bearbeiten: ' + short);
        const aside = h('button', 'q-btn q-aside');
        aside.type = 'button';
        aside.dataset.qact = 'aside';
        aside.append(icon('help'));
        aside.title = 'Zwischenfrage – nebenbei beantworten; ich arbeite an der Aufgabe weiter';
        aside.setAttribute('aria-label', 'Als Zwischenfrage nebenbei beantworten (ich arbeite weiter): ' + short);
        if (it.pics) li.append(now, aside, del);  // mit Bildern: nur reiner Text waere editierbar -> kein Stift
        else li.append(now, aside, edit, del);
      }
      qList.append(li);
    });
    if (qs.editing != null) {   // beim Start der Bearbeitung ins Feld springen (Cursor ans Ende)
      const inp = qList.querySelector('.q-editing .q-edit');
      if (inp && document.activeElement !== inp) {
        inp.focus();
        const n = inp.value.length;
        try { inp.setSelectionRange(n, n); } catch (e) { /* egal */ }
      }
    }
    byId('q-title').textContent = 'Wartet (' + items.length + ')';
    qClear.hidden = items.length < 2;
    qBox.hidden = !items.length; // der Chat bleibt unten (ResizeObserver am Chat)
    // Fokus wiederherstellen
    if (fId !== null || fAct === 'clear') {
      let target = null;
      const li = fId !== null ? qList.querySelector('[data-qid="' + CSS.escape(fId) + '"]') : null;
      if (li) target = li.querySelector('[data-qact="' + fAct + '"]') || li.querySelector('button');
      if (!target && fAct === 'clear' && !qClear.hidden) target = qClear;
      if (!target && qList.children.length) {
        const n = qList.children[Math.min(Math.max(fIdx, 0), qList.children.length - 1)];
        target = n.querySelector('[data-qact="' + fAct + '"]') || n.querySelector('button');
      }
      if (target) target.focus();
      else if (qBox.contains(ae) || !document.activeElement || document.activeElement === document.body) focusInput();
    }
  }

  async function queueAct(action, id) {
    if (ended) return;
    const ids = action === 'clear' ? queueAll().map((it) => it.id) : [id];
    for (const x of ids) {
      if (action === 'now') qs.now.set(x, Date.now());
      else qs.removing.add(x);
    }
    renderQueue();
    const body = spurBody(action === 'clear' ? { action } : { action, id: Number.isFinite(Number(id)) ? Number(id) : id });
    const r = await post('/api/queue', body);
    if (!r.ok) {
      for (const x of ids) (action === 'now' ? qs.now : qs.removing).delete(x);
      qs.sig = '';
      renderQueue();
      toast(r.error || 'Das hat nicht geklappt.', 'error');
    } else if (action !== 'now') for (const x of ids) ownKeys.delete(x); // bewusst entfernt
  }

  // Wartende Nachricht bearbeiten: anhalten ("held" = wird nicht von selbst abgeschickt), in Ruhe
  // aendern, und erst mit Enter ("Senden") frisch abschicken (doppelte Bestaetigung).
  const _qid = (id) => (Number.isFinite(Number(id)) ? Number(id) : id);

  async function startQueueEdit(id, text) {
    qs.editing = id;
    qs.editValue = text || '';
    qs.sig = '';
    renderQueue();                               // Feld sofort zeigen (noch vor der Server-Antwort)
    const r = await post('/api/queue', spurBody({ action: 'hold', id: _qid(id) }));
    if (!r.ok) {
      qs.editing = null; qs.editValue = ''; qs.sig = '';
      renderQueue();
      toast(r.error || 'Das hat nicht geklappt.', 'error');
    }
  }

  async function commitQueueEdit(id) {
    const v = (qs.editValue || '').trim();
    if (!v) return cancelQueueEdit(id);          // leer = wie Abbrechen (Nachricht bleibt, nicht mehr gehalten)
    qs.editing = null; qs.editValue = '';
    qs.removing.add(id);                          // die gehaltene Fassung verschwindet gleich
    qs.sig = '';
    renderQueue();
    await post('/api/queue', spurBody({ action: 'remove', id: _qid(id) }));
    send(v);                                      // frisch senden: wartet wieder, wenn Nova noch arbeitet
  }

  async function cancelQueueEdit(id) {
    qs.editing = null; qs.editValue = ''; qs.sig = '';
    renderQueue();
    await post('/api/queue', spurBody({ action: 'unhold', id: _qid(id) }));
  }

  /** Kommt diese (vorne wartende) Nachricht wirklich gleich? Hat nach dem "Jetzt"/Strg+Enter (oder
   *  kurz davor) eine ANDERE Nachricht angefangen und diese wartet danach immer noch, kommt sie erst
   *  nach jener dran (z.B. zweimal schnell Strg+Enter) – dann wieder "Jetzt"/"✕" anbieten. */
  function queueGoing(id) {
    const t = qs.now.get(id);
    if (t == null) return false;
    if (qs.startAt && qs.startAt > t - 250 && Date.now() - qs.startAt > 1500) {
      qs.now.delete(id);
      return false;
    }
    return true;
  }
  /** Ereignis "user": eine Nachricht ist dran – gleich pruefen, ob die naechste noch "kommt gleich" ist. */
  function queueStarted() {
    qs.startAt = Date.now();
    clearTimeout(qs.timer);
    qs.timer = setTimeout(() => { qs.sig = ''; renderQueue(); }, 1600);
  }

  qList.addEventListener('click', (e) => {
    const b = e.target.closest('button[data-qact]');
    const li = b && b.closest('[data-qid]');
    if (!li) return;
    const act = b.dataset.qact;
    const id = li.dataset.qid;
    if (act === 'edit') { const it = queueAll().find((x) => x.id === id); return startQueueEdit(id, it ? it.text : ''); }
    if (act === 'commit') return commitQueueEdit(id);
    if (act === 'cancel') return cancelQueueEdit(id);
    queueAct(act, id);
  });
  qClear.addEventListener('click', () => queueAct('clear'));

  // ---- Mehrere Gespraeche (Faeden): Liste in der Seitenleiste, umschalten/umbenennen/loeschen ----
  const gesprBox = byId('gespr-liste');
  let gesprUmId = null;   // welcher Faden gerade inline umbenannt wird (null = keiner)
  let gesprSig = '';

  function gespraecheStand() {
    const g = state.gespraeche;
    const list = g && Array.isArray(g.liste) ? g.liste : [];
    return { aktiv: g ? g.aktiv : null, liste: list.filter((e) => e && e.id != null) };
  }

  // "Weitermachen, wo wir waren" auf der leeren Startseite (Owner-Wunsch 16.12.2026: ein Projekt nicht jedes Mal neu
  // anfangen). Zeigt die letzten benannten Chats (nicht den aktuellen, nicht die, die Nova vergessen soll).
  let weiterSig = '';
  function renderWeitermachen() {
    const g = gespraecheStand();
    const kandidaten = g.liste.filter((e) => String(e.id) !== String(g.aktiv) && String(e.titel || '').trim()
      && !e.vergessen).slice(0, 3);
    const sig = JSON.stringify(kandidaten.map((e) => [e.id, e.titel]));
    if (sig === weiterSig) return;
    weiterSig = sig;
    const box = byId('weiter-box');
    if (!box) return;
    box.hidden = !kandidaten.length;
    if (!kandidaten.length) return;
    const kopf = h('div', 'weiter-kopf');
    kopf.append(icon('refresh'), h('span', null, 'Weitermachen, wo wir waren'));
    const reihe = h('div', 'weiter-reihe');
    kandidaten.forEach((e) => {
      const b = h('button', 'weiter-chip');
      b.type = 'button';
      b.title = 'Zu diesem Chat wechseln und dort weitermachen';
      b.append(h('span', 'weiter-titel', String(e.titel).trim()));
      b.addEventListener('click', () => gesprAct('wechseln', String(e.id)));
      reihe.append(b);
    });
    box.replaceChildren(kopf, reihe);
  }

  function renderGespraeche() {
    renderWeitermachen();
    if (gesprUmId) return;   // mitten im Umbenennen nicht neu zeichnen (sonst ist das Eingabefeld weg)
    const g = gespraecheStand();
    const sig = JSON.stringify(g);
    if (sig === gesprSig) return;
    gesprSig = sig;
    gesprBox.replaceChildren();
    if (!g.liste.length) {
      gesprBox.append(h('div', 'gespr-leer', 'Noch keine – „Neues Gespräch“ beginnt das erste.'));
      return;
    }
    g.liste.forEach((e) => {
      const id = String(e.id);
      const titel = String(e.titel || '').trim() || 'Neues Gespräch';
      const an = id === String(g.aktiv);
      const item = h('div', 'gespr-item' + (an ? ' an' : ''));
      item.dataset.gid = id;
      item.setAttribute('role', 'listitem');
      const pick = h('button', 'gespr-pick', titel);
      pick.type = 'button';
      pick.dataset.gact = 'pick';
      pick.title = an ? 'Aktuelles Gespräch' : 'Zu diesem Gespräch wechseln: ' + titel;
      pick.setAttribute('aria-current', an ? 'true' : 'false');
      const acts = h('span', 'gespr-acts');
      const um = h('button', 'gespr-act');
      um.type = 'button'; um.dataset.gact = 'um';
      um.append(icon('pen')); um.title = 'Umbenennen';
      um.setAttribute('aria-label', 'Gespräch umbenennen: ' + titel);
      const del = h('button', 'gespr-act');
      del.type = 'button'; del.dataset.gact = 'del';
      del.append(icon('trash')); del.title = 'Löschen';
      del.setAttribute('aria-label', 'Gespräch löschen: ' + titel);
      acts.append(um, del);
      item.append(pick, acts);
      gesprBox.append(item);
    });
  }

  function gesprUmZeigen(item, id) {
    gesprUmId = id;
    const jetzt = (item.querySelector('.gespr-pick') || {}).textContent || '';
    const feld = h('input', 'gespr-um-feld');
    feld.type = 'text';
    feld.value = jetzt === 'Neues Gespräch' ? '' : jetzt;
    feld.maxLength = 80;
    feld.placeholder = 'Name des Gesprächs';
    feld.setAttribute('aria-label', 'Gespräch umbenennen');
    feld.addEventListener('keydown', (ev) => {
      if (ev.key === 'Enter') { ev.preventDefault(); gesprUmFertig(id, feld.value); }
      else if (ev.key === 'Escape') { ev.preventDefault(); gesprUmAbbrechen(); }
    });
    feld.addEventListener('blur', () => { if (gesprUmId === id) gesprUmFertig(id, feld.value); });
    item.replaceChildren(feld);
    feld.focus();
    feld.select();
  }

  function gesprUmAbbrechen() {
    gesprUmId = null;
    gesprSig = '';
    renderGespraeche();
  }

  async function gesprUmFertig(id, titel) {
    if (gesprUmId !== id) return;   // Enter + danach blur: nur einmal
    gesprUmId = null;
    gesprSig = '';
    renderGespraeche();
    const r = await post('/api/gespraeche', { action: 'umbenennen', id, titel: String(titel || '').slice(0, 80) });
    if (!r || !r.ok) toast((r && r.error) || 'Umbenennen ging nicht.', 'error');
  }

  async function gesprAct(action, id) {
    const r = await post('/api/gespraeche', { action, id });
    if (!r || !r.ok) toast((r && r.error) || 'Das hat nicht geklappt.', 'error');
    // Wechsel/Loeschen: der Server leert (reset) und laedt den Verlauf neu (verlauf_neu); Liste folgt dem Zustand.
  }

  gesprBox.addEventListener('click', async (e) => {
    const b = e.target.closest('button[data-gact]');
    if (!b) return;
    const item = b.closest('[data-gid]');
    if (!item) return;
    const id = item.dataset.gid;
    const act = b.dataset.gact;
    if (act === 'pick') {
      if (!item.classList.contains('an')) gesprAct('wechseln', id);
      closeSidebar();
    } else if (act === 'um') {
      gesprUmZeigen(item, id);
    } else if (act === 'del') {
      const titel = (item.querySelector('.gespr-pick') || {}).textContent || 'dieses Gespräch';
      const ja = await confirmDialog({
        icon: 'trash', title: 'Gespräch löschen?',
        body: '„' + titel + '“ wird dauerhaft gelöscht – das lässt sich nicht rückgängig machen.',
        ok: 'Löschen', cancel: 'Behalten', cls: 'risk-hoch',
      });
      if (ja) gesprAct('loeschen', id);
    }
  });

  /** Neues Gespraech beginnen (eigener Faden) – das bisherige bleibt in der Liste. */
  async function neuesGespraech() {
    const r = await post('/api/gespraeche', { action: 'neu' });
    if (!r || !r.ok) toast((r && r.error) || 'Neues Gespräch ging nicht.', 'error');
  }

  // -- Assistenzmodus: berufstaugliche Sekretaerin. Panel + eigenes "Buero"-Overlay. Alles lokal. ----
  const assGrp = byId('grp-assistenz');
  const assDienste = byId('ass-dienste');
  let assSig = '';

  function assLookAn() {
    try { return localStorage.getItem('ki-ass-look') === '1'; } catch (e) { return false; }
  }

  function applyAssLook(on) {
    document.documentElement.dataset.assistenz = on ? 'an' : '';
    const sw = byId('ass-look'); if (sw) setSwitch(sw, !!on);
  }

  function assSetFeld(el, val) {   // nicht ueberschreiben, waehrend der Mensch gerade darin tippt
    if (el && document.activeElement !== el) el.value = val;
  }

  function renderAssDienste(list) {
    if (!assDienste) return;
    assDienste.replaceChildren();
    list.forEach((d) => {
      const row = h('div', 'ass-dienst');
      row.setAttribute('role', 'listitem');
      const txt = h('span', 'ass-dienst-txt', String(d.adresse || ''));
      txt.title = (d.verknuepft ? 'verschlüsselt im Tresor' : 'nur vermerkt') + (d.hinweis ? ' – ' + d.hinweis : '');
      const badge = h('span', 'ass-dienst-tag', d.verknuepft ? 'verknüpft' : 'offen');
      if (d.verknuepft) badge.classList.add('an');
      const del = h('button', 'ass-dienst-del');
      del.type = 'button'; del.append(icon('trash'));
      del.title = 'Verknüpfung entfernen'; del.setAttribute('aria-label', 'Dienst entfernen: ' + (d.adresse || ''));
      del.dataset.art = String(d.art || 'email'); del.dataset.adresse = String(d.adresse || '');
      row.append(txt, badge, del);
      assDienste.append(row);
    });
  }

  function renderAssistenz(a) {
    if (!assGrp) return;
    const frei = !!(a && a.frei);
    assGrp.hidden = !frei;
    if (!frei) { applyAssLook(false); return; }
    const p = (a && a.profil) || {};
    assSetFeld(byId('ass-beruf'), p.beruf || '');
    assSetFeld(byId('ass-aufgaben'), p.aufgaben || '');
    const br = p.briefing || {};
    setSwitch(byId('ass-briefing'), !!br.an);
    assSetFeld(byId('ass-briefing-zeit'), br.uhrzeit || '07:30');
    assSetFeld(byId('ass-briefing-kanal'), br.kanal || 'app');
    const dienste = Array.isArray(p.dienste) ? p.dienste : [];
    const sig = JSON.stringify(dienste);
    if (sig !== assSig) { assSig = sig; renderAssDienste(dienste); }
    applyAssLook(assLookAn());
  }

  function assErgebnis(r, gut) {
    if (r && r.ok) {
      if (gut) toast(gut);
      if (r.assistenz) { assSig = ''; renderAssistenz(r.assistenz); }
      return true;
    }
    toast((r && r.error) || 'Das hat nicht geklappt.', 'error');
    return false;
  }

  async function assBriefingSenden() {
    const an = byId('ass-briefing').getAttribute('aria-checked') === 'true';
    const r = await post('/api/assistenz', { action: 'briefing', an,
      uhrzeit: byId('ass-briefing-zeit').value || '07:30', kanal: byId('ass-briefing-kanal').value || 'app' });
    assErgebnis(r, an ? 'Tägliches Briefing eingestellt.' : 'Briefing aus.');
  }

  if (assGrp) {
    byId('ass-speichern').addEventListener('click', async () => {
      const r = await post('/api/assistenz', { action: 'profil',
        beruf: byId('ass-beruf').value, aufgaben: byId('ass-aufgaben').value });
      assErgebnis(r, 'Profil gespeichert.');
    });
    byId('ass-briefing').addEventListener('click', () => {
      const sw = byId('ass-briefing');
      setSwitch(sw, sw.getAttribute('aria-checked') !== 'true');   // optimistisch umschalten
      assBriefingSenden();
    });
    byId('ass-briefing-zeit').addEventListener('change', () => {
      if (byId('ass-briefing').getAttribute('aria-checked') === 'true') assBriefingSenden();
    });
    byId('ass-briefing-kanal').addEventListener('change', () => {
      if (byId('ass-briefing').getAttribute('aria-checked') === 'true') assBriefingSenden();
    });
    byId('ass-mail-link').addEventListener('click', async () => {
      const adresse = byId('ass-mail').value.trim();
      if (!adresse) { toast('Bitte zuerst die E-Mail-Adresse eingeben.', 'error'); return; }
      const r = await post('/api/assistenz', { action: 'dienst_verknuepfen', art: 'email', adresse,
        passwort: byId('ass-mail-pw').value, haupt: byId('ass-mail-haupt').value });
      if (assErgebnis(r, 'E-Mail verschlüsselt verknüpft.')) {
        byId('ass-mail-pw').value = ''; byId('ass-mail-haupt').value = '';   // Passwoerter sofort aus dem Feld
      } else if (r && (r.braucht === 'haupt' || r.braucht === 'haupt_neu')) {
        byId('ass-mail-haupt').focus();
      }
    });
    byId('ass-look').addEventListener('click', () => {
      const neu = !assLookAn();
      try { localStorage.setItem('ki-ass-look', neu ? '1' : '0'); } catch (e) { /* egal */ }
      applyAssLook(neu);
    });
    assDienste.addEventListener('click', async (e) => {
      const b = e.target.closest('.ass-dienst-del');
      if (!b) return;
      const r = await post('/api/assistenz', { action: 'dienst_entfernen', art: b.dataset.art, adresse: b.dataset.adresse });
      assErgebnis(r, 'Verknüpfung entfernt.');
    });
  }

  /** Ereignis "queue_returned": nach "Stopp" kommen die wartenden Nachrichten zurueck ins Feld –
   *  {items: [{text, images: [{url, name}]}]} (aeltere KI: {text}). Bilder holt das Fenster ueber
   *  ihre Adresse wieder in die Leiste ueber dem Eingabefeld. */
  function onQueueReturned(ev) {
    if (ended) return;
    const items = Array.isArray(ev.items) ? ev.items : [{ text: ev.text }];
    const texts = [];
    const pics = [];
    for (const it of items) {
      if (!it || typeof it !== 'object') continue;
      const t = String(it.text == null ? '' : it.text).replace(/^\s+|\s+$/g, '');
      if (t) texts.push(t);
      pics.push(...HL.normBilder(it.images));
    }
    if (!texts.length && !pics.length) return;
    if (texts.length) {
      const t = texts.join('\n');
      const v = input.value.replace(/^\s+|\s+$/g, '');
      // zuerst die zurueckgekommenen (frueher geschrieben), dann das, was schon im Feld stand
      input.value = v ? t + '\n' + v : t;
      autosize();
      recallIdx = -1;
      closeCmdPop();
    }
    if (pics.length) chatTray.addUrls(pics);
    if (focusInput()) {
      input.setSelectionRange(input.value.length, input.value.length);
      input.scrollTop = input.scrollHeight;
    }
    toast(pics.length ? 'Wartende Nachrichten sind zurück im Feld – mit ihren Bildern' : 'Wartende Nachrichten sind zurück im Feld',
      'info', 4200);
  }

  // =====================================================================
  // Bilder anhaengen (Chat und Feedback): Bueroklammer, Strg+V, Hineinziehen
  //  Jedes Bild wird hier EINMAL vorbereitet (lange Seite <= 1568, im Feedback 1920; JPEG 0,85 –
  //  PNG bleibt, wenn es kleiner oder durchsichtig ist; GIF -> erstes Bild) und als data:-Adresse
  //  geschickt (die CSP erlaubt kein blob:). Der Server prueft jedes Bild noch einmal.
  //  POST /api/send {text, interrupt, client_id, images: [{name, data: "data:image/…;base64,…"}]}
  // =====================================================================
  class BildFehler extends Error {}

  function readAsDataUrl(blob) {
    return new Promise((resolve, reject) => {
      const fr = new FileReader();
      fr.onload = () => resolve(String(fr.result || ''));
      fr.onerror = () => reject(new BildFehler('lesen'));
      fr.readAsDataURL(blob);
    });
  }

  /** Bild dekodieren; meldet es sich nie (kaputte Datei), gilt es nach 20 s als unlesbar. */
  function loadImg(src, ms) {
    return new Promise((resolve, reject) => {
      const img = new Image();
      const timer = setTimeout(() => { img.onload = img.onerror = null; img.src = ''; reject(new BildFehler('bild')); }, ms || 20000);
      img.decoding = 'async';
      img.onload = () => { clearTimeout(timer); resolve(img); };
      img.onerror = () => { clearTimeout(timer); reject(new BildFehler('bild')); };
      img.src = src;
    });
  }

  /** Datei/Blob -> {name, data, w, h, bytes}. Wirft BildFehler mit deutscher Meldung. */
  async function prepareImage(file, kante, name, mime) {
    const label = name && !/^image\.\w+$/i.test(name) ? '„' + clip(HL.anzeigeName(name), 40) + '“' : 'Das Bild';
    const bad = () => new BildFehler(label + ' konnte nicht gelesen werden – ist es wirklich ein Bild?');
    let bmp = null;
    try {
      let img = null;
      let src = '';
      if (typeof createImageBitmap === 'function') {
        try { bmp = await createImageBitmap(file); } catch (_) { bmp = null; }
      }
      if (!bmp) {
        src = HL.mitTyp(await readAsDataUrl(file), mime);
        if (!src) throw bad();
        img = await loadImg(src);
      }
      const w = bmp ? bmp.width : img.naturalWidth;
      const hgt = bmp ? bmp.height : img.naturalHeight;
      if (!w || !hgt) throw bad();
      // passt schon (Typ, Groesse): unveraendert – Bildschirmfotos bleiben gestochen scharf
      if (HL.behalten({ typ: mime, w, h: hgt, bytes: file.size, maxKante: kante })) {
        if (!src) src = HL.mitTyp(await readAsDataUrl(file), mime);
        if (!HL.istBildDaten(src)) throw bad();
        return { name: HL.dateiName(name, mime), data: src, w, h: hgt, bytes: file.size };
      }
      const t = HL.zielMass(w, hgt, kante);
      const cv = document.createElement('canvas');
      cv.width = t.w;
      cv.height = t.h;
      const ctx = cv.getContext('2d');
      if (!ctx) throw bad();
      ctx.imageSmoothingEnabled = true;
      ctx.imageSmoothingQuality = 'high';
      ctx.drawImage(bmp || img, 0, 0, t.w, t.h); // GIF: das erste Bild
      let data;
      if (mime === 'image/jpeg') data = cv.toDataURL('image/jpeg', HL.JPEG_GUETE); // Foto bleibt Foto
      else {
        let clear = false;
        try { clear = HL.hatTransparenz(ctx.getImageData(0, 0, t.w, t.h).data, HL.pruefSchritt(t.w, t.h)); } catch (_) { clear = false; }
        const png = cv.toDataURL('image/png');
        data = png;
        if (!clear) {
          const jpg = cv.toDataURL('image/jpeg', HL.JPEG_GUETE);
          if (HL.dataUrlTyp(jpg) === 'image/jpeg' && HL.kodierung(false, png.length, jpg.length) === 'image/jpeg') data = jpg;
        }
      }
      cv.width = 0;
      cv.height = 0;
      if (!HL.istBildDaten(data)) throw bad();
      return { name: HL.dateiName(name, HL.dataUrlTyp(data)), data, w: t.w, h: t.h, bytes: HL.dataUrlBytes(data) };
    } catch (e) {
      if (e instanceof BildFehler && e.message !== 'lesen' && e.message !== 'bild') throw e;
      throw bad();
    } finally {
      if (bmp && typeof bmp.close === 'function') bmp.close();
    }
  }

  /** Bild vom Server (z.B. aus der Warteschlange zurueck) wieder holen und vorbereiten. */
  async function fetchImage(url, name, kante) {
    const src = HL.bildUrl(url, TOKEN);
    let blob = null;
    try {
      const r = src ? await fetch(src) : null;
      if (r && r.ok) blob = await r.blob();
    } catch (_) { blob = null; }
    if (!blob) throw new BildFehler('Ein Bild konnte nicht zurückgeholt werden – häng es bitte noch einmal an.');
    const mime = HL.typ(blob.type, name || url);
    if (!mime) throw new BildFehler('Ein Bild konnte nicht zurückgeholt werden – häng es bitte noch einmal an.');
    return prepareImage(blob, kante, name || String(url).split('/').pop(), mime);
  }

  /** Leiste mit Miniaturen (Chat: ueber dem Eingabefeld; Feedback: im Dialog).
   *  o: {box, list, count, err, clearBtn?, max(), kante, gesamt, tooBig, onChange?, focusEmpty?} */
  function makeTray(o) {
    const slots = []; // in Reihenfolge: {id, name, loading} bzw. fertig {id, name, data, w, h, bytes}
    const nodes = new Map(); // id -> {li, loading}: schon gebaute Miniaturen
    let seq = 0;
    let errTimer = 0;
    const ready = () => slots.filter((s) => !s.loading);
    const isFile = (s) => !!(s.datei || s.datei_id);
    const room = () => Math.max(0, o.max() - slots.filter((s) => !isFile(s)).length);
    const fileRoom = () => Math.max(0, MAX_DATEIEN - slots.filter(isFile).length);

    function showErr(msg) {
      o.err.replaceChildren(icon('alertCircle'), h('span', null, msg));
      o.err.hidden = false;
      o.box.hidden = false;
      clearTimeout(errTimer);
      errTimer = setTimeout(hideErr, 9000);
      if (o.onChange) o.onChange();
    }
    function hideErr() {
      clearTimeout(errTimer);
      if (o.err.hidden) return;
      o.err.hidden = true;
      o.box.hidden = !slots.length;
      if (o.onChange) o.onChange();
    }

    function lightboxList() {
      return ready().filter((s) => s.data).map((s) => ({ src: s.data, name: s.name, caption: s.w + ' × ' + s.h + ' Pixel · ' + HL.groesseText(s.bytes), save: false }));
    }

    function render() {
      // Fokus merken (gleicher Knopf desselben Bildes)
      const ae = document.activeElement;
      let fId = '';
      let fKind = '';
      if (ae && o.list.contains(ae)) {
        const li = ae.closest('[data-id]');
        fId = li ? li.dataset.id : '';
        fKind = ae.classList.contains('att-del') ? 'del' : 'view';
      }
      // Vorhandene Miniaturen bleiben stehen (kein neues Aufploppen, kein neues Dekodieren);
      // nur neue/fertig gewordene Bilder werden gebaut.
      const want = [];
      for (const s of slots) {
        const had = nodes.get(s.id);
        if (had && had.loading === !!s.loading) { want.push(had.li); continue; }
        const li = h('li', 'att-item' + (s.loading ? ' loading' : ''));
        li.dataset.id = String(s.id);
        if (isFile(s)) {
          const k = h('span', 'att-thumb att-file' + (s.loading ? ' att-wait' : ''));
          k.title = s.name + (s.loading ? ' – wird übertragen …' : ' · ' + dateiGroesse(s.groesse)
            + (s.kopie ? ' – Kopie im Arbeitsordner' : ' – ' + kiName() + ' arbeitet mit dem Original'));
          k.append(s.loading ? h('span', 'spinner') : icon('file'), h('span', 'att-file-name', s.name),
            h('span', 'att-file-size', s.loading ? 'lädt …' : dateiGroesse(s.groesse)));
          li.append(k);
        } else if (s.loading) {
          const ph = h('span', 'att-thumb att-wait');
          ph.title = s.name + ' – wird vorbereitet …';
          ph.append(h('span', 'spinner'), h('span', 'sr-only', s.name + ' wird vorbereitet'));
          li.append(ph);
        } else {
          const v = h('button', 'att-thumb');
          v.type = 'button';
          v.title = s.name + ' · ' + s.w + ' × ' + s.h + ' · ' + HL.groesseText(s.bytes) + ' – groß ansehen';
          v.setAttribute('aria-label', 'Groß ansehen: ' + s.name);
          const img = h('img');
          img.alt = '';
          img.src = s.data;
          v.append(img);
          v.addEventListener('click', () => openLightbox(lightboxList(), ready().filter((x) => x.data).indexOf(s), v));
          li.append(v);
        }
        const del = h('button', 'att-del');
        del.type = 'button';
        del.title = 'Entfernen';
        del.setAttribute('aria-label', (isFile(s) ? 'Datei' : 'Bild') + ' entfernen: ' + s.name);
        del.append(icon('x'));
        del.addEventListener('click', () => remove(s, true));
        li.append(del);
        nodes.set(s.id, { li, loading: !!s.loading });
        want.push(li);
      }
      const keep = new Set(want);
      for (const [id, n] of nodes) if (!keep.has(n.li)) nodes.delete(id);
      for (const el of [...o.list.children]) if (!keep.has(el)) el.remove();
      want.forEach((li, k) => { if (o.list.children[k] !== li) o.list.insertBefore(li, o.list.children[k] || null); });
      const n = slots.length;
      const nf = slots.filter(isFile).length;
      o.count.textContent = n ? (nf ? HL.anhangText(slots.map((s) => (isFile(s) ? { datei_id: 'x' } : {}))) : n + ' von ' + o.max()) : '';
      o.count.title = n ? (nf ? o.count.textContent : HL.bildText(n)) + ' angehängt' + (n - nf ? ', höchstens ' + o.max() + ' Bilder' : '') : '';
      if (o.clearBtn) o.clearBtn.hidden = n < 2;
      o.box.hidden = !n && o.err.hidden;
      if (fId) {
        const li = o.list.querySelector('[data-id="' + CSS.escape(fId) + '"]');
        const target = li && (fKind === 'del' ? li.querySelector('.att-del') : li.querySelector('.att-thumb') || li.querySelector('.att-del'));
        if (target && typeof target.focus === 'function' && target.tagName === 'BUTTON') target.focus();
      }
      if (o.onChange) o.onChange();
    }

    function remove(s, byUser) {
      const k = slots.indexOf(s);
      if (k < 0) return;
      slots.splice(k, 1);
      if (byUser) hideErr();
      render();
      if (!byUser) return;
      const dels = o.list.querySelectorAll('.att-del');
      const next = dels[Math.min(k, dels.length - 1)];
      if (next) next.focus();
      else if (o.focusEmpty) o.focusEmpty();
    }

    function start(promise, name, datei) {
      const slot = { id: ++seq, name: datei ? String(name || 'Datei').slice(0, 200) : HL.anzeigeName(name), loading: true, datei: !!datei };
      slots.push(slot);
      promise.then((r) => {
        if (!slots.includes(slot)) return; // inzwischen entfernt
        Object.assign(slot, r, { name: slot.datei ? String(r.name || slot.name).slice(0, 200) : HL.anzeigeName(r.name), loading: false });
        if (HL.gesamtLaenge(ready()) > o.gesamt) {
          slots.splice(slots.indexOf(slot), 1);
          render();
          showErr(o.tooBig);
          return;
        }
        render();
      }, (err) => {
        const k = slots.indexOf(slot);
        if (k < 0) return;
        slots.splice(k, 1);
        render();
        showErr(err instanceof BildFehler ? err.message : slot.datei ? 'Eine Datei konnte nicht angehängt werden.' : 'Ein Bild konnte nicht gelesen werden.');
      });
    }

    function overText(over) {
      return 'Höchstens ' + o.max() + ' Bilder – ' + (over === 1 ? '1 Bild wurde' : over + ' Bilder wurden') + ' nicht angehängt.';
    }

    function add(files) {
      const list = [...(files || [])].filter(Boolean);
      if (!list.length || ended) return;
      const errs = [];
      let over = 0;
      for (const f of list) {
        const name = String(f.name || '');
        const label = name && !/^image\.\w+$/i.test(name) ? '„' + clip(HL.anzeigeName(name), 40) + '“' : 'Das eingefügte Bild';
        const mime = HL.typ(f.type, name);
        if (o.dateien && (!mime || f.size > HL.MAX_DATEI)) {   // Chat: jede andere Datei (und sehr grosse Bilder) als Datei
          if (f.size > MAX_ANHANG) { errs.push(label + ' ist zu groß (höchstens 2 GB). Größere Dateien mit der Büroklammer auswählen – dann arbeitet ' + kiName() + ' mit dem Original.'); continue; }
          if (!fileRoom()) { errs.push('Höchstens ' + MAX_DATEIEN + ' Dateien auf einmal.'); continue; }
          start(dateiHochladen(f), name || 'datei', true);
          continue;
        }
        if (!mime) { errs.push(label + ' ist kein unterstütztes Bild – erlaubt sind PNG, JPG, GIF und WebP.'); continue; }
        if (f.size > HL.MAX_DATEI) { errs.push(label + ' ist zu groß (höchstens 30 MB).'); continue; }
        if (!room()) { over++; continue; }
        start(prepareImage(f, o.kante, name, mime), name || 'bild');
      }
      if (over) errs.push(overText(over));
      render();
      if (errs.length) showErr(errs.slice(0, 2).join(' '));
      else hideErr();
    }

    function addUrls(list) {
      let over = 0;
      for (const b of list || []) {
        if (!b || !b.url) continue;
        if (!room()) { over++; continue; }
        start(fetchImage(b.url, b.name, o.kante), b.name || 'bild');
      }
      render();
      if (over) showErr(overText(over));
    }

    /** Schon abgelegte Dateien (Bueroklammer im Programmfenster: Originale) in die Leiste. */
    function addDateien(list) {
      const errs = [];
      for (const d of list || []) {
        if (!d || !d.id) continue;
        if (!fileRoom()) { errs.push('Höchstens ' + MAX_DATEIEN + ' Dateien auf einmal.'); break; }
        slots.push({ id: ++seq, name: String(d.name || 'Datei').slice(0, 200), datei: true, datei_id: d.id,
          groesse: Number(d.groesse) || 0, kopie: !!d.kopie, loading: false });
      }
      render();
      if (errs.length) showErr(errs[0]);
      else hideErr();
    }

    /** Nach einem Fehler beim Senden: die Bilder wieder vorn in die Leiste. */
    function restore(list) {
      const back = (list || []).filter((b) => b && (b.data || b.datei_id)).map((b) => Object.assign({}, b, { id: ++seq, loading: false }));
      const keep = back.slice(0, room());
      slots.unshift(...keep);
      render();
      if (keep.length < back.length) showErr(overText(back.length - keep.length));
    }

    function clear() {
      slots.length = 0;
      clearTimeout(errTimer);
      o.err.hidden = true;
      render();
    }

    return {
      get items() { return ready(); },
      busy: () => slots.some((s) => s.loading),
      add, addUrls, addDateien, restore, clear, render, error: showErr,
    };
  }

  // Dateien jeder Art im Chat (assistant/anhaenge.py): Inhalt roh zum Server, der legt ihn im Arbeitsordner ab
  const MAX_DATEIEN = 20;
  function dateiGroesse(b) { return b < 1024 ? Math.max(0, Number(b) || 0) + ' Bytes' : HL.groesseText(b); }
  const MAX_ANHANG = 2 * 1024 * 1024 * 1024;
  async function dateiHochladen(f) {
    let r = null;
    try {
      r = await fetch('/api/anhang', {
        method: 'POST', body: f,
        headers: { 'X-KI-Token': TOKEN, 'Content-Type': 'application/octet-stream', 'X-Datei-Name': encodeURIComponent(String(f.name || 'datei')) },
      });
    } catch (_) { r = null; }
    let d = null;
    try { d = r ? await r.json() : null; } catch (_) { d = null; }
    if (!d || !d.ok) throw new BildFehler((d && d.error) || 'Die Datei kam nicht bei ' + kiName() + ' an – bitte noch einmal anhängen.');
    return { datei_id: d.id, name: d.name, groesse: d.groesse, kopie: !!d.kopie };
  }

  chatTray = makeTray({
    box: byId('att-tray'), list: byId('att-list'), count: byId('att-count'), err: byId('att-err'), clearBtn: byId('att-clear'),
    max: () => Math.max(1, Math.min(HL.MAX_CHAT, Number(state.max_bilder) || HL.MAX_CHAT)), kante: HL.MAX_KANTE, gesamt: HL.CHAT_GESAMT,
    tooBig: 'Die Bilder sind zusammen zu groß – entferne ein Bild oder schick sie in zwei Nachrichten.',
    dateien: true,
    onChange: () => { updateSendBtn(); keepBottom(); },
    focusEmpty: () => focusInput(),
  });
  byId('att-clear').addEventListener('click', () => { chatTray.clear(); focusInput(); });
  byId('dz-sub').textContent = 'Bilder sieht ' + kiName() + ', alle anderen Dateien bekommt ' + kiName() + ' zum Bearbeiten';

  const attachFile = byId('attach-file');
  // Bueroklammer: im Programmfenster der Windows-Dialog (Nova arbeitet dann mit den Originalen, jede Groesse),
  // im Browser/am Handy die Auswahl des Browsers (Inhalt wird hochgeladen). Bilder sieht Nova wie bisher.
  let waehltGerade = false;
  byId('attach-btn').addEventListener('click', async () => {
    if (ended || waehltGerade) return;
    if (!window.pywebview) { attachFile.click(); return; }
    waehltGerade = true;
    let r = null;
    try { r = await post('/api/anhang/waehlen', {}); } finally { waehltGerade = false; }
    if (!r || r.browser) { attachFile.click(); return; }
    if (!r.ok) { chatTray.error(r.error || 'Die Dateiauswahl ging nicht.'); return; }
    const dateien = [];
    const bilder = [];
    for (const d of r.dateien || []) (d.bild && d.url ? bilder : dateien).push(d);
    if (dateien.length) chatTray.addDateien(dateien);
    for (const d of bilder) {   // Bilder: wie gewohnt als Bild (Nova sieht es); geht das nicht, als Datei
      let blob = null;
      try { const x = await fetch(d.url + '?t=' + encodeURIComponent(TOKEN)); blob = x.ok ? await x.blob() : null; } catch (_) { blob = null; }
      if (blob && HL.typ(blob.type, d.name)) chatTray.add([new File([blob], d.name, { type: blob.type })]);
      else chatTray.addDateien([d]);
    }
    focusInput();
  });
  attachFile.addEventListener('change', () => {
    chatTray.add(attachFile.files);
    attachFile.value = '';
    focusInput();
  });

  /** Wohin gehen eingefuegte / hineingezogene Bilder gerade? 'feedback' | 'chat' | '' (nirgends) */
  function attachTarget() {
    if (ended || !lbEl.hidden) return '';
    if (!fmodal.hidden) return !fmodal.inert && !fb.sending && !fb.done && fb.max > 0 ? 'feedback' : '';
    return app.inert ? '' : 'chat';
  }
  function attachTo(where, files) {
    if (where === 'feedback') fbTray.add(files);
    else if (where === 'chat') {
      chatTray.add(files);
      focusInput();
    }
  }

  // Strg+V: Bilder aus der Zwischenablage (Text darin hat Vorrang, z.B. aus Excel kommt beides)
  function clipFiles(e) {
    const dt = e.clipboardData;
    if (!dt) return [];
    let text = '';
    try { text = dt.getData('text/plain'); } catch (_) { text = ''; }
    if (HL.textGewinnt(text)) return [];
    const files = [];
    for (const it of dt.items ? [...dt.items] : []) {
      if (it.kind !== 'file') continue;
      const f = it.getAsFile();
      if (f) files.push(f);
    }
    if (!files.length && dt.files) files.push(...dt.files);
    return files;
  }
  document.addEventListener('paste', (e) => {
    const files = clipFiles(e);
    if (!files.length) return;
    const where = attachTarget();
    if (!where) return;
    e.preventDefault();
    attachTo(where, files);
  });

  // Hineinziehen: fensterweit abfangen – sonst oeffnet WebView2 die Datei und die App ist weg
  const dropZone = byId('drop-zone');
  let dzTimer = 0;
  const dragFiles = (e) => !!(e.dataTransfer && [...(e.dataTransfer.types || [])].includes('Files'));
  const editable = (el) => !!(el && el.closest && el.closest('textarea, input, [contenteditable="true"]'));
  function dzHide() {
    clearTimeout(dzTimer);
    dropZone.hidden = true;
    fdialog.classList.remove('dragging');
  }
  function dzShow(where) {
    dropZone.hidden = where !== 'chat';
    fdialog.classList.toggle('dragging', where === 'feedback');
    clearTimeout(dzTimer);
    dzTimer = setTimeout(dzHide, 400); // kommt kein "dragover" mehr (Maus ist raus): ausblenden
  }
  window.addEventListener('dragenter', (e) => {
    if (dragFiles(e) || !editable(e.target)) e.preventDefault();
  });
  window.addEventListener('dragover', (e) => {
    const files = dragFiles(e);
    if (!files && editable(e.target)) return; // Text in ein Feld ziehen: wie gewohnt
    e.preventDefault();
    const where = files ? attachTarget() : '';
    if (e.dataTransfer) e.dataTransfer.dropEffect = where ? 'copy' : 'none';
    if (where) dzShow(where);
    else dzHide();
  });
  window.addEventListener('drop', (e) => {
    const files = dragFiles(e);
    if (!files && editable(e.target)) return;
    e.preventDefault();
    dzHide();
    const where = files ? attachTarget() : '';
    const list = where && e.dataTransfer ? [...e.dataTransfer.files] : [];
    if (list.length) attachTo(where, list);
  });
  window.addEventListener('dragend', dzHide);
  window.addEventListener('blur', dzHide);

  // =====================================================================
  // Grossansicht (Lightbox): Bilder im Chat, erzeugte Bilder, Vorschau der Anhaenge
  //  list: [{src, name, caption, save}] – Esc schliesst, Pfeiltasten blaettern
  // =====================================================================
  const lb = { list: [], i: 0, back: null, at: 0 };
  const lbImg = byId('lb-img');

  function openLightbox(list, index, back) {
    if (ended || !Array.isArray(list)) return;
    const items = list.filter((b) => b && b.src);
    if (!items.length) return;
    if (lbEl.hidden) lb.back = back || document.activeElement;
    lb.list = items;
    lb.i = Math.max(0, Math.min(Number(index) || 0, items.length - 1));
    closeCmdPop();
    lbEl.hidden = false;
    lb.at = performance.now();
    updateInert();
    lbShow();
    lbEl.focus();
  }

  function lbShow() {
    const b = lb.list[lb.i];
    if (!b) return;
    const name = b.name || 'Bild';
    lbImg.alt = name;
    lbImg.src = b.src;
    byId('lb-title').textContent = name;
    const cap = String(b.caption || '').trim();
    byId('lb-cap').textContent = cap && cap !== name ? cap : '';
    byId('lb-cap').hidden = !byId('lb-cap').textContent;
    const many = lb.list.length > 1;
    byId('lb-count').textContent = many ? (lb.i + 1) + ' von ' + lb.list.length : '';
    byId('lb-prev').hidden = !many;
    byId('lb-next').hidden = !many;
    const save = byId('lb-save');
    save.hidden = b.save === false;
    if (!save.hidden) {
      save.href = b.src;
      save.download = name;
      save.title = 'Bild speichern (' + name + ')';
    } else save.removeAttribute('href');
  }

  function closeLightbox() {
    if (lbEl.hidden) return;
    lbEl.hidden = true;
    lbImg.removeAttribute('src');
    lb.list = [];
    updateInert();
    const back = lb.back;
    lb.back = null;
    if (askFocusBack && lbEl.contains(askFocusBack)) askFocusBack = back;
    if (!modal.hidden) { dialog.focus(); return; }
    if (!cmodal.hidden) return;
    if (back && back !== document.body && document.contains(back) && !back.closest('[inert]') && back.offsetParent !== null) back.focus();
    else if (!fmodal.hidden) fdialog.focus();
    else focusInput();
  }

  function lbStep(d) {
    if (lb.list.length < 2) return;
    lb.i = (lb.i + d + lb.list.length) % lb.list.length;
    lbShow();
  }

  function lbKey(e) {
    if (e.key === 'Escape') { e.preventDefault(); closeLightbox(); return; }
    if (e.key === 'F2') { e.preventDefault(); return; }
    if (e.key === 'ArrowLeft' || e.key === 'ArrowRight') {
      e.preventDefault();
      lbStep(e.key === 'ArrowLeft' ? -1 : 1);
      return;
    }
    if (e.key === 'Tab') trapTab(e, lbEl);
  }
  byId('lb-close').addEventListener('click', closeLightbox);
  byId('lb-prev').addEventListener('click', () => lbStep(-1));
  byId('lb-next').addEventListener('click', () => lbStep(1));
  lbEl.addEventListener('mousedown', (e) => {
    // Klick neben das Bild schliesst (nicht der zweite Klick eines Doppelklicks auf die Miniatur)
    if (e.target !== lbEl && e.target !== byId('lb-stage')) return;
    e.preventDefault();
    if (!(e.detail > 1) && performance.now() - lb.at > 350) closeLightbox();
  });

  // =====================================================================
  // AFK-Modus ("Ich bin weg"): Nova arbeitet allein weiter und berichtet danach
  //  state.afk = null | {active, auftrag, since, minutes, rounds, max_rounds, max_minutes, eur, max_eur,
  //                      notes, proposals, questions, last, ended};  state.afk_pending = bool
  //  Start: POST /api/afk {action:"start", auftrag, minuten, budget}; zurueck: {action:"stop"}.
  //  Schritte kommen als notice level "afk" (dezente Trennzeile im Chat). Am Ende kommt der
  //  Bericht ZWEIMAL (notice level "afk" und Ereignis afk_report) – gezeigt wird EINE Karte:
  //  die Notice baut sie (so auch beim Neuladen aus dem Verlauf), afk_report "bestaetigt" sie nur.
  // =====================================================================
  const AFK_DUR = [[30, '30 Min'], [60, '1 Std'], [120, '2 Std'], [240, '4 Std'], [480, '8 Std'], [720, '12 Std'], [-1, 'Eigene Zeit'], [0, 'Bis ich zurück bin']];
  const AFK_BUD = [[0.1, '0,10 €'], [0.25, '0,25 €'], [0.5, '0,50 €'], [1, '1 €'], [-1, 'Eigener']];
  const AFK_BUD_KEY = 'nova.afk.budget';  // zuletzt gewaehlter Betrag (nur Bequemlichkeit, darf fehlen)
  const AFK_TALK = 'Lass uns die Vorschläge durchgehen.';
  const RE_AFK_REPORT = /^\s*\*\*W(?:ä|ae)hrend du weg warst\*\*/i;
  const afk = {
    dur: 120, bud: 1,     // Auswahl im Dialog (Standard: 2 Std, 1 €)
    back: null,           // Fokus vor dem Dialog
    sending: false, at: 0,
    endingSince: null,    // "Ich bin zurueck" / Nachricht geschrieben: Sitzung (since), die gerade endet
    lastSince: null,      // zuletzt gezeigte Sitzung
    goneSince: null,      // Sitzung, die schon vorbei ist (state.afk war danach null)
    stopping: false,      // Anfrage "stop" laeuft
    base: null,           // {since, minutes, at}: Minuten lokal weiterzaehlen
    timer: 0,
  };
  const afkBand = byId('afk-band');
  const adialog = byId('adialog');
  const afkTask = byId('afk-task');
  const afkErr = byId('afk-err');

  /** Laeuft eine AFK-Sitzung (oder endet sie gerade)? Ein verspaeteter Stand einer schon beendeten
   *  Sitzung zaehlt nicht (Zustands-Ereignisse koennen sich ueberholen). */
  function afkRunning() {
    const a = state.afk;
    if (!a || typeof a !== 'object') return false; // (auch vor dem ersten Stand: "afk" noch nicht angelegt)
    return !(afk.goneSince !== null && a.since === afk.goneSince);
  }
  /** Pause zwischen zwei AFK-Schritten (keine Antwort laeuft): die Sphaere atmet ruhig. */
  function afkResting() { return afkRunning() && !reply; }

  // ---------- Dialog ----------
  function afkSegs(host, list, onPick) {
    for (const [v, label] of list) {
      const b = h('button', 'segctl-btn', label);
      b.type = 'button';
      b.setAttribute('role', 'radio');
      b.dataset.value = String(v);
      b.addEventListener('click', () => onPick(v));
      host.append(b);
    }
    host.addEventListener('keydown', (e) => {
      if (e.key === 'Home' || e.key === 'End') {
        const all = [...host.children];
        const b = all[e.key === 'Home' ? 0 : all.length - 1];
        e.preventDefault();
        b.focus();
        onPick(Number(b.dataset.value));
        return;
      }
      arrowRadio(e, host, (b) => onPick(Number(b.dataset.value)));
    });
  }
  function afkMark(host, cur) {
    for (const b of host.children) {
      const on = Number(b.dataset.value) === cur;
      b.setAttribute('aria-checked', on ? 'true' : 'false');
      b.tabIndex = on ? 0 : -1;
    }
  }
  const afkDur = byId('afk-dur');
  const afkBud = byId('afk-bud');
  const afkDurOwnBox = byId('afk-dur-ownbox');
  const afkDurOwn = byId('afk-dur-own');
  const afkDurWhen = byId('afk-dur-when');
  /** Dauer waehlen; bei "Eigene Zeit" (-1) das Feld fuer Stunden/Zeitpunkt zeigen. */
  function afkPickDur(v, focusOwn) {
    afk.dur = v;
    afkMark(afkDur, v);
    const own = v === -1;
    afkDurOwnBox.hidden = !own;
    byId('afk-dur-hint').hidden = !own;
    if (own && focusOwn) afkDurOwn.focus();
  }
  afkSegs(afkDur, AFK_DUR, (v) => afkPickDur(v, true));
  /** Eigene Stunden: "3", "1,5", "2.5 Std" -> Zahl (oder NaN). */
  function afkDurHours() {
    const t = String(afkDurOwn.value || '').replace(/std\.?|stunden?|h/gi, '').trim().replace(',', '.');
    return /^\d{1,2}(\.\d{1,2})?$/.test(t) ? Number(t) : NaN;
  }
  /** Minuten fuer /api/afk: Preset bzw. 0 (bis Rueckkehr) direkt; bei "Eigene Zeit" aus
   *  Zeitpunkt (gewinnt) oder Stunden berechnet, hoechstens 24 Std. NaN = ungueltig. */
  function afkDuration() {
    if (afk.dur !== -1) return afk.dur;
    const when = String(afkDurWhen.value || '').trim();
    if (when) {
      const t = new Date(when).getTime();
      if (!Number.isFinite(t)) return NaN;
      const mins = Math.ceil((t - Date.now()) / 60000);
      if (mins < 1) return NaN;               // Zeitpunkt liegt nicht in der Zukunft
      return Math.min(mins, 24 * 60);
    }
    const hrs = afkDurHours();
    if (!(hrs >= 0.1 && hrs <= 24)) return NaN;
    return Math.max(5, Math.min(24 * 60, Math.round(hrs * 60)));
  }
  afkDurOwn.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); submitAfk(); } });
  afkDurWhen.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); submitAfk(); } });
  const afkOwn = byId('afk-bud-own');
  const afkOwnBox = byId('afk-bud-ownbox');
  function afkPickBud(v, focusOwn) {
    afk.bud = v;
    afkMark(afkBud, v);
    afkOwnBox.hidden = v !== -1;
    if (v === -1 && focusOwn) afkOwn.focus();
  }
  afkSegs(afkBud, AFK_BUD, (v) => afkPickBud(v, true));
  /** Eigener Betrag: "0,30", "0.3", "1 €" -> Zahl (oder NaN). */
  function afkOwnValue() {
    const t = String(afkOwn.value || '').replace(/€|eur(o)?/gi, '').trim().replace(',', '.');
    return /^\d{1,3}(\.\d{1,2})?$/.test(t) ? Number(t) : NaN;
  }
  function afkBudget() { return afk.bud === -1 ? afkOwnValue() : afk.bud; }
  function afkRemember(v) { try { localStorage.setItem(AFK_BUD_KEY, String(v)); } catch (e) { /* egal */ } }
  function afkRemembered() {
    let v = NaN;
    try { v = Number(localStorage.getItem(AFK_BUD_KEY)); } catch (e) { /* egal */ }
    return Number.isFinite(v) && v >= 0.01 && v <= 50 ? v : 1;
  }
  afkOwn.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); submitAfk(); } });

  function openAfk() {
    if (ended || !amodal.hidden) return;
    closeSidebar();
    closeCmdPop();
    afk.back = document.activeElement;
    afkDurOwn.value = '';
    afkDurWhen.value = '';
    afkPickDur(120, false);
    const last = afkRemembered();
    if (AFK_BUD.some(([v]) => v === last)) { afkOwn.value = ''; afkPickBud(last, false); }
    else { afkOwn.value = String(last).replace('.', ','); afkPickBud(-1, false); }
    byId('afk-bud-free').hidden = state.kostenlos !== true;
    const afkDel = byId('afk-del'); if (afkDel) afkDel.checked = false;  // Zustimmung ist pro Abwesenheit, nie vorangekreuzt
    afkErr.hidden = true;
    afkSending(false);
    byId('afk-sub').textContent = 'Du bist weg – ich arbeite allein weiter und berichte dir, wenn du zurück bist.';
    amodal.hidden = false;
    afk.at = performance.now();
    updateInert();
    afkTask.focus();
    afkTask.setSelectionRange(afkTask.value.length, afkTask.value.length);
  }

  function closeAfk() {
    if (amodal.hidden) return;
    amodal.hidden = true;
    afk.sending = false;
    updateInert();
    const back = afk.back;
    afk.back = null;
    // Rueckfrage kam, waehrend der Dialog offen war: danach nicht auf den (versteckten) Dialog zurueck
    if (askFocusBack && amodal.contains(askFocusBack)) askFocusBack = back;
    if (!modal.hidden) { dialog.focus(); return; }
    if (!cmodal.hidden) return;
    if (jv.open) { jvEl.focus(); return; } // Jarvis kam waehrend des Dialogs (z.B. aus einem anderen Fenster)
    if (back && back !== document.body && document.contains(back) && !back.closest('[inert]') &&
        back.offsetParent !== null) back.focus();
    else focusInput();
  }

  function afkSending(on) {
    afk.sending = !!on;
    const go = byId('afk-go');
    go.disabled = afk.sending;
    byId('afk-cancel').disabled = false;
    go.replaceChildren(afk.sending ? h('span', 'spinner') : icon('moon'),
      h('span', null, afk.sending ? 'Starte …' : "Los geht's"));
  }

  async function submitAfk() {
    if (afk.sending || amodal.hidden) return;
    afkErr.hidden = true;
    const minuten = afkDuration();
    if (!Number.isFinite(minuten) || minuten < 0) {
      afkErr.textContent = 'Bitte gültige Stunden (z. B. 3) oder einen Zeitpunkt in der Zukunft wählen.';
      afkErr.hidden = false;
      (String(afkDurWhen.value || '').trim() ? afkDurWhen : afkDurOwn).focus();
      return;
    }
    const budget = afkBudget();
    if (!(budget >= 0.01 && budget <= 50)) {
      afkErr.textContent = 'Bitte einen Betrag zwischen 0,01 € und 50 € eingeben, z. B. 0,30.';
      afkErr.hidden = false;
      afkOwn.focus();
      return;
    }
    afkRemember(budget);
    afkSending(true);
    const darfLoeschen = !!(byId('afk-del') && byId('afk-del').checked);
    const r = await post('/api/afk', { action: 'start', auftrag: afkTask.value.trim(), minuten, budget, darf_loeschen: darfLoeschen });
    if (amodal.hidden) { // inzwischen geschlossen (z.B. KI beendet)
      afk.sending = false;
      if (r.ok) afkTask.value = '';
      return;
    }
    afkSending(false);
    if (!r.ok && (afkRunning() || state.afk_pending === true)) { // inzwischen anderswo gestartet
      renderAfk(); // schliesst den Dialog (mit Hinweis)
      return;
    }
    if (!r.ok) {
      let err = String(r.error || '').trim() || 'Der AFK-Modus konnte nicht starten.';
      if (/^Der AFK-Modus laeuft schon\.?$/.test(err)) err = 'Der AFK-Modus läuft schon.';
      afkErr.replaceChildren(icon('alertCircle'), h('span', null, err));
      afkErr.hidden = false;
      afkTask.focus();
      return;
    }
    afkTask.value = '';
    afk.back = null; // der Knopf verschwindet gleich – Fokus ins Eingabefeld
    closeAfk();
    // Bestaetigung ist das Band oben ("AFK-Modus – … arbeitet allein" bzw. "startet gleich …") – kein Toast davor
    renderAfk();
  }

  function afkKey(e) {
    if (e.key === 'Escape') { e.preventDefault(); closeAfk(); return; }
    if (e.key === 'F2') { e.preventDefault(); return; }
    if (e.key === 'Tab') { trapTab(e, adialog); return; }
    // Enter im Textfeld = "Los geht's" (Shift+Enter = neue Zeile), Strg+Enter ueberall
    const inTask = e.target === afkTask;
    if (e.key === 'Enter' && !e.isComposing && ((inTask && !e.shiftKey && !e.altKey) || e.ctrlKey || e.metaKey)) {
      e.preventDefault();
      if (!e.repeat) submitAfk();
    }
  }
  /** Maus-Klick zu kurz nach dem Oeffnen oder Teil eines Doppelklicks? (Tastatur zaehlt immer) */
  const afkTooSoon = (e) => !!(e && e.detail) && (e.detail > 1 || performance.now() - afk.at < 400);
  byId('afk-go').addEventListener('click', (e) => { if (!afkTooSoon(e)) submitAfk(); });
  byId('afk-cancel').addEventListener('click', () => closeAfk());
  amodal.addEventListener('mousedown', (e) => {
    if (e.target !== amodal) return;
    e.preventDefault(); // Fokus bleibt im Dialog (auch beim ignorierten zweiten Klick eines Doppelklicks)
    if (!afkTooSoon(e)) closeAfk();
  });
  byId('afk-btn').addEventListener('click', () => openAfk());
  byId('sb-afk').addEventListener('click', () => {
    if (afkRunning() || state.afk_pending === true) { closeSidebar(); afkStop(); }
    else openAfk();
  });

  // ---------- Band "AFK-Modus – Nova arbeitet allein" ----------
  /** Minuten seit dem Start: lokal hochzaehlen (die KI laeuft auf demselben PC – sonst ab dem letzten Stand). */
  function afkMinutes() {
    const b = afk.base;
    if (!b) return 0;
    const est = b.minutes + Math.floor((Date.now() - b.at) / 60000);
    const local = Date.now() / 1000 - b.since;
    if (!Number.isFinite(local) || !b.since) return est;
    const m = Math.floor(local / 60);
    return Math.abs(m - est) <= 1 ? Math.max(m, b.minutes) : est;
  }
  function afkSince(m) {
    if (m < 1) return 'seit gerade eben';
    if (m < 60) return 'seit ' + m + ' Min';
    const hh = Math.floor(m / 60);
    const mm = m % 60;
    return 'seit ' + hh + ' Std' + (mm ? ' ' + mm + ' Min' : '');
  }
  const afkLimit = (m) => (!m || m >= 100000 ? 'unbegrenzt' : (m % 60 === 0 && m >= 60 ? m / 60 + ' Std' : m + ' Min'));
  /** 1 -> "1 €", 0.2 -> "0,20 €"; exact=true: immer zwei Stellen ("0,01 €"). */
  function afkEur(v, exact) {
    v = Math.max(0, Number(v) || 0);
    const whole = Math.abs(v - Math.round(v)) < 1e-9;
    return (whole && !exact ? String(Math.round(v))
      : v.toLocaleString('de-DE', { minimumFractionDigits: 2, maximumFractionDigits: 2 })) + ' €';
  }
  const afkCount = (n, one, many) => (n === 1 ? '1 ' + one : n + ' ' + many);

  function renderAfkTime() {
    byId('ab-time').textContent = afkBand.dataset.mode === 'active' ? afkSince(afkMinutes()) : '';
  }

  function renderAfk() {
    const a = afkRunning() ? state.afk : null;
    const pending = !a && state.afk_pending === true;
    const show = !ended && (!!a || pending);
    if (a) afk.lastSince = a.since;
    else {
      if (afk.lastSince !== null && !(state.afk && typeof state.afk === 'object')) afk.goneSince = afk.lastSince;
      afk.lastSince = null;
      afk.endingSince = null;
      afk.base = null;
    }
    // AFK kam anderswo in Gang (anderes Fenster, Nova selbst): den offenen Dialog hier schliessen –
    // "Los geht's" ginge nicht mehr bzw. wuerde die Wahl des anderen Starts ueberschreiben.
    // (Der eigene Start schliesst ihn selbst: waehrenddessen ist afk.sending gesetzt.)
    if (show && !amodal.hidden && !afk.sending) {
      afk.back = null; // der Knopf "Ich bin weg" verschwindet gleich – Fokus ins Eingabefeld
      closeAfk();
      toast(pending ? 'Der AFK-Modus startet schon gleich.' : 'Der AFK-Modus läuft schon.', 'info');
    }
    const n = kiName();
    const job = a ? String(a.auftrag || '').trim() : '';
    // Knoepfe "Ich bin weg" (neben dem Feld und in der Seitenleiste)
    byId('afk-btn').hidden = show || ended;
    const sb = byId('sb-afk');
    const sbMode = !show ? 'off' : pending ? 'pending' : 'on';
    sb.classList.toggle('on', sbMode === 'on');
    sb.setAttribute('aria-haspopup', sbMode === 'off' ? 'dialog' : 'false');
    byId('sb-afk-title').textContent = sbMode === 'off' ? 'Ich bin weg' : sbMode === 'pending' ? 'Startet gleich …' : 'Ich bin zurück';
    byId('sb-afk-sub').textContent = sbMode === 'off' ? n + ' arbeitet allein weiter'
      : sbMode === 'pending' ? 'AFK-Modus – klicken zum Abbrechen' : 'AFK-Modus läuft – beenden';
    sb.title = sbMode === 'off' ? 'AFK-Modus: ' + n + ' arbeitet allein weiter, während du weg bist, und berichtet dir danach'
      : sbMode === 'on' ? 'AFK-Modus beenden – ' + n + ' hört auf und berichtet dir' : '';
    app.classList.toggle('afk-on', !!a && !ended);

    afkBand.hidden = !show;
    updateSendBtn(); // Senden-Knopf und Hinweis: waehrend AFK heisst Enter "ich bin zurueck"
    if (!show) {
      clearInterval(afk.timer);
      afk.timer = 0;
      moodSync();
      return;
    }
    // endet gerade: einmal gesehen, bleibt es so (ein verspaeteter aelterer Stand holt das Band nicht zurueck)
    if (a && a.active === false) afk.endingSince = a.since;
    const ending = !!a && afk.endingSince !== null && afk.endingSince === a.since;
    const mode = pending ? 'pending' : ending ? 'ending' : 'active';
    afkBand.dataset.mode = mode;
    const btn = byId('ab-btn');
    const note = byId('ab-note');
    const counts = byId('ab-counts');
    let title;
    let noteText = '';
    let countText = '';
    if (mode === 'pending') {
      title = 'AFK-Modus startet gleich …';
      noteText = 'sobald ich mit der laufenden Antwort fertig bin';
      btn.textContent = 'Abbrechen';
      btn.title = 'Doch nicht weg – der AFK-Modus startet nicht';
    } else if (mode === 'ending') {
      title = 'Willkommen zurück!';
      noteText = 'Ich höre auf und fasse zusammen, was ich gemacht habe …';
      btn.textContent = 'Ich bin zurück';
      btn.title = '';
    } else {
      title = 'AFK-Modus – ' + n + ' arbeitet allein';
      const last = String(a.last || '').trim();
      noteText = last ? 'Zuletzt: ' + last : job ? 'Auftrag: ' + job
        : 'Ohne festen Auftrag – ich mache da weiter, wo wir aufgehört haben.';
      const p = Number(a.proposals) || 0;
      const q = Number(a.questions) || 0;
      countText = [p ? afkCount(p, 'Vorschlag', 'Vorschläge') : '', q ? afkCount(q, 'Frage', 'Fragen') : '']
        .filter(Boolean).join(' · ');
      btn.textContent = 'Ich bin zurück';
      btn.title = 'AFK-Modus beenden – ' + n + ' hört auf und berichtet dir, was in der Zeit passiert ist';
    }
    btn.hidden = mode === 'ending';
    btn.disabled = afk.stopping;
    const t = byId('ab-title');
    if (t.textContent !== title) t.textContent = title;
    note.textContent = noteText;
    note.title = noteText.length > 60 ? noteText : '';
    counts.textContent = countText;
    counts.title = countText ? 'Wartet auf dich, wenn du zurück bist' : '';
    byId('ab-last').hidden = !noteText && !countText;
    if (a && mode === 'active') {
      const since = Number(a.since);
      afk.base = { since: Number.isFinite(since) ? since : 0, minutes: Math.max(0, Number(a.minutes) || 0), at: Date.now() };
      const max = Math.max(1, Number(a.max_rounds) || 1);
      byId('ab-step').textContent = 'Schritt ' + Math.min(max, Math.max(1, Number(a.rounds) || 0)) + '/' + max;
      byId('ab-cost').textContent = 'ca. ' + afkEur(a.eur, true) + ' von ' + afkEur(a.max_eur);
      const lim = [];
      if (job) lim.push('Auftrag: ' + job);
      lim.push('Höchstens ' + afkLimit(Math.max(1, Number(a.max_minutes) || 0)) + ' · ' + afkEur(a.max_eur) + ' · ' + max + ' Schritte');
      afkBand.title = lim.join('\n');
      if (!afk.timer) afk.timer = setInterval(renderAfkTime, 10000);
    } else {
      byId('ab-step').textContent = '';
      byId('ab-cost').textContent = '';
      afkBand.title = '';
      clearInterval(afk.timer);
      afk.timer = 0;
    }
    renderAfkTime();
    moodSync();
  }
  /** Du bist zurueck (Nachricht geschrieben): Band zeigt "Willkommen zurueck", bis state.afk weg ist. */
  function afkBack() {
    if (!afkRunning()) return;
    afk.endingSince = state.afk.since;
    renderAfk();
  }

  /** "Neues Gespraech" waehrend AFK: das wuerde den Bericht gleich wieder loeschen, bevor man ihn
   *  sieht. Stattdessen AFK beenden (der Bericht kommt) – danach geht ein neues Gespraech. */
  function afkBlocksNew() {
    if (!afkRunning() || ended) return false;
    const ending = afk.endingSince !== null && afk.endingSince === state.afk.since;
    if (!ending) afkStop();
    toast(ending ? 'Einen Moment – gleich kommt dein Bericht. Danach kannst du ein neues Gespräch beginnen.'
      : 'AFK-Modus beendet – hier ist erst dein Bericht. Danach kannst du ein neues Gespräch beginnen.', 'info', 6000);
    return true;
  }

  /** "Ich bin zurueck" (laeuft) bzw. "Abbrechen" (startet gleich): POST /api/afk {action:"stop"}. */
  async function afkStop() {
    if (afk.stopping || ended) return;
    const running = afkRunning();
    const before = running ? state.afk.since : null;
    afk.stopping = true;
    if (running) afk.endingSince = before;
    const hadFocus = afkBand.contains(document.activeElement);
    renderAfk();
    const r = await post('/api/afk', { action: 'stop' });
    afk.stopping = false;
    if (!r.ok) {
      if (afk.endingSince === before) afk.endingSince = null;
      renderAfk();
      toast(r.error || 'Das hat nicht geklappt.', 'error');
      return;
    }
    if (!running) toast('AFK-Modus abgebrochen – ich bleibe hier.', 'info');
    renderAfk();
    if (hadFocus && (afkBand.hidden || byId('ab-btn').hidden)) focusInput();
  }
  byId('ab-btn').addEventListener('click', () => afkStop());

  // ---------- Im Chat: Schritte als Trennzeile, Bericht als Karte ----------
  /** Anzeige-Text einer AFK-Notiz: "0,50 EUR" -> "0,50 €" (wie in der Bericht-Karte) und in der
   *  Start-Notiz ein Punkt nach dem Auftrag, wenn der Nutzer keinen gesetzt hat
   *  ("Auftrag: Flüge nach Rom im Mai Ich lösche …" -> "… im Mai. Ich lösche …"). */
  function afkNoticeText(t) {
    let s = t.replace(/\*\*/g, '').replace(/(\d)\s*EUR\b/g, '$1 €');
    if (/^AFK-Modus an\b/.test(s)) s = s.replace(/(Auftrag: .*?[^\s.!?…:;])( Ich l(?:ö|oe)sche\b)/, '$1.$2');
    return s;
  }

  /** Fenstertitel: solange Nova zusieht, steht es auch in der Taskleiste ("Nova (sieht zu)"). */
  function sehenTitel() {
    const sz = state && state.sehen;
    const sieht = !!(sz && sz.aktiv && !sz.pausiert);
    document.title = soloTitel || (sieht ? kiName() + ' (sieht zu)' : kiName());
  }

  /** Live-Sehen: dezente Trennzeile mit Auge ("Nova hat etwas bemerkt: ..."). */
  function addSehenNotice(text) {
    const t = String(text == null ? '' : text).trim();
    if (!t) return null;
    const row = h('div', 'afk-note sehen-note' + (t.length > 70 ? ' long' : ''));
    row.setAttribute('role', 'note');
    row.dataset.text = t;
    const chip = h('span', 'an-chip');
    chip.append(icon('eye'), h('span', 'an-text', t));
    row.append(h('span', 'an-line'), chip, h('span', 'an-line'));
    msgs.append(row);
    added();
    return row;
  }

  /** Ereignis "sehen_still": Nova hatte zu dem, was sie gesehen hat, nichts zu sagen (chip=true)
   *  oder du hast sie unterbrochen – die angefangene Antwort verschwindet (und ggf. die Trennzeile). */
  function onSehenStill(ev) {
    if (reply) {
      reply.dispose();
      reply.row.remove();
      reply = null;
    }
    if (ev && ev.chip === true) {
      const notes = msgs.querySelectorAll('.sehen-note');
      if (notes.length) notes[notes.length - 1].remove();
    }
    updateEmpty();
    moodSync();
  }

  function addAfkNotice(text) {
    const t = String(text == null ? '' : text).trim();
    if (!t) return null;
    if (RE_AFK_REPORT.test(t)) return addAfkReport(t, false);
    const row = h('div', 'afk-note' + (t.length > 70 ? ' long' : ''));
    row.setAttribute('role', 'note');
    row.dataset.text = t;
    const chip = h('span', 'an-chip');
    chip.append(icon('moon'), h('span', 'an-text', afkNoticeText(t)));
    row.append(h('span', 'an-line'), chip, h('span', 'an-line'));
    msgs.append(row);
    added();
    return row;
  }

  /** Bericht zerlegen: "**Während du weg warst** (3 Min., 2 Schritte, ca. 0,01 EUR). Grund" + Abschnitte. */
  function parseAfkReport(text) {
    const lines = String(text).replace(/\r\n?/g, '\n').split('\n');
    const first = lines.shift() || '';
    const m = first.match(/^\s*\*\*[^*]+\*\*\s*(?:\(([^)]*)\))?\.?\s*(.*)$/);
    const meta = m && m[1] ? m[1].split(/,\s+/).map((x) => x.replace(/\bEUR\b/g, '€').replace(/^1 Schritte$/, '1 Schritt').trim()).filter(Boolean) : [];
    const reason = m ? m[2].trim() : first.replace(/\*\*/g, '').trim();
    const secs = [];
    let cur = { title: '', lines: [] };
    const push = () => { if (cur.title || cur.lines.join('').trim()) secs.push(cur); };
    for (const l of lines) {
      const s = l.match(/^\s*\*\*([^*\n]+?):?\*\*:?\s*(.*)$/); // "**Ergebnis:** …" / "**Fragen an dich:**"
      if (s) {
        push();
        cur = { title: s[1].trim(), lines: s[2] ? [s[2]] : [] };
      } else cur.lines.push(l);
    }
    push();
    return { meta, reason, secs, ok: !!m };
  }
  const AFK_SEC = [
    [/^ergebnis/i, 'result', 'checkCircle'],
    [/erledigt|notiz/i, 'notes', 'pen'],
    [/vorschl/i, 'proposals', 'brain'],
    [/frage/i, 'questions', 'help'],
  ];

  function addAfkReport(text, claimed) {
    const t = String(text).trim();
    const rep = parseAfkReport(t);
    const card = h('section', 'afk-report');
    card.setAttribute('aria-label', 'Während du weg warst');
    card.dataset.text = t;
    if (claimed) card.dataset.claimed = '1';
    const head = h('div', 'ar-head');
    const ic = h('span', 'ar-ic');
    ic.setAttribute('aria-hidden', 'true');
    ic.append(icon('moon'));
    const titles = h('div', 'ar-titles');
    titles.append(h('h3', 'ar-title', 'Während du weg warst'));
    if (rep.meta.length) {
      const meta = h('div', 'ar-meta');
      for (const x of rep.meta) meta.append(h('span', null, x));
      titles.append(meta);
    }
    head.append(ic, titles);
    card.append(head);
    if (!rep.ok) { // unbekanntes Format: einfach als Markdown (sicher: escaped)
      const body = h('div', 'md ar-sec-body');
      body.innerHTML = renderMarkdown(t);
      card.append(body);
    } else if (rep.reason) card.append(h('p', 'ar-reason', rep.reason));
    let talk = false;
    if (rep.ok) {
      for (const s of rep.secs) {
        const kind = AFK_SEC.find(([re]) => re.test(s.title)) || [null, s.title ? 'other' : 'plain', 'info'];
        if (kind[1] === 'proposals' || kind[1] === 'questions') talk = true;
        const sec = h('div', 'ar-sec ' + kind[1]);
        if (s.title) {
          const st = h('h4', 'ar-sec-title');
          st.append(icon(kind[2]), h('span', null, s.title));
          sec.append(st);
        }
        const body = h('div', 'md ar-sec-body');
        body.innerHTML = renderMarkdown(s.lines.join('\n').trim()); // sicher: escaped
        sec.append(body);
        card.append(sec);
      }
    }
    if (talk) {
      const foot = h('div', 'ar-foot');
      const b = h('button', 'btn small ar-talk');
      b.type = 'button';
      b.append(icon('chat'), h('span', null, 'Vorschläge besprechen'));
      b.title = '„' + AFK_TALK + '“ ins Eingabefeld setzen';
      b.addEventListener('click', () => {
        const v = input.value.replace(/\s+$/, '');
        if (!v.includes(AFK_TALK)) input.value = v ? v + '\n' + AFK_TALK : AFK_TALK;
        autosize();
        recallIdx = -1;
        closeCmdPop();
        if (focusInput()) input.setSelectionRange(input.value.length, input.value.length);
      });
      foot.append(b, h('span', 'ar-hint', 'Nichts davon passiert ohne dein Okay.'));
      card.append(foot);
    }
    msgs.append(card);
    added();
    return card;
  }

  /** Ereignis afk_report: die Karte kam schon mit der Notice – dann nur bestaetigen (nie doppelt). */
  function onAfkReport(ev) {
    const t = String(ev.text == null ? '' : ev.text).trim();
    if (!t || ended) return;
    const reason = String(ev.reason || '');
    const cards = msgs.querySelectorAll('.afk-report');
    const last = cards[cards.length - 1];
    if (last && !last.dataset.claimed && last.dataset.text === t) {
      last.dataset.claimed = '1';
      last.dataset.reason = reason;
      return;
    }
    // Bericht-Notice kam in anderem Format (als Trennzeile): durch die Karte ersetzen
    const notes = msgs.querySelectorAll('.afk-note');
    const ln = notes[notes.length - 1];
    const card = addAfkReport(t, true);
    card.dataset.reason = reason;
    if (ln && ln.dataset.text === t) { ln.replaceWith(card); added(); }
  }

  for (const b of document.querySelectorAll('[data-prompt]')) {
    b.addEventListener('click', () => send(b.dataset.prompt));
  }

  // =====================================================================
  // Eingabefeld
  // =====================================================================
  function autosize() {
    input.style.height = 'auto';
    input.style.height = Math.min(input.scrollHeight, 220) + 'px';
    updateSendBtn();
  }

  /** Eingabefeld fokussieren – aber nie einem offenen Dialog den Fokus wegnehmen. */
  function focusInput() {
    if (!modal.hidden) { askFocusBack = input; return false; }
    if (!pmodal.hidden || ended || jv.open || !cmodal.hidden || !smodal.hidden || !amodal.hidden || !fmodal.hidden ||
        !lbEl.hidden) return false;
    input.focus();
    return true;
  }

  function appendToInput(text) {
    const t = String(text || '').trim();
    if (!t) return;
    const v = input.value;
    input.value = v + (v && !/\s$/.test(v) ? ' ' : '') + t;
    autosize();
    if (focusInput()) {
      input.setSelectionRange(input.value.length, input.value.length);
      updateCmdPop();
    }
  }

  // Befehlsvorschlaege bei "/"
  let commands = [];
  let einrichtung = [];   // Einrichtung & Anmeldung: eigenes Menue mit "=" ("/" nur fuer echte Befehle)
  let cmdList = [];
  let cmdSel = 0;
  const cmdPop = byId('cmd-pop');

  function closeCmdPop() {
    cmdPop.hidden = true;
    cmdList = [];
    input.setAttribute('aria-expanded', 'false');
    input.removeAttribute('aria-activedescendant');
  }

  function updateCmdPop() {
    const v = input.value;
    const quelle = v.startsWith('=') ? einrichtung : commands;
    if (!(v.startsWith('/') || v.startsWith('=')) || v.includes('\n') || !quelle.length) { closeCmdPop(); return; }
    const q = v.toLowerCase();
    let list = quelle.filter((c) => c.cmd.toLowerCase().startsWith(q));
    // Gewohnheit "/gehirn": Einrichtung steht jetzt unter "=" - dann die passenden "="-Eintraege zeigen
    if (!list.length && v.startsWith('/')) list = einrichtung.filter((c) => c.cmd.toLowerCase().startsWith('=' + q.slice(1)));
    if (!list.length) { closeCmdPop(); return; }
    const prev = cmdList[cmdSel] && cmdList[cmdSel].cmd;
    cmdList = list;
    const keepIdx = list.findIndex((c) => c.cmd === prev);
    cmdSel = keepIdx >= 0 ? keepIdx : 0;
    renderCmdPop();
  }

  function renderCmdPop() {
    const istEinr = cmdList.length && cmdList[0].cmd.startsWith('=');
    cmdPop.replaceChildren(h('div', 'cmd-head', istEinr ? 'Einrichtung & Anmeldung' : 'Befehle'));
    cmdList.forEach((c, k) => {
      const it = h('div', 'cmd-item');
      it.id = 'cmd-' + k;
      it.setAttribute('role', 'option');
      it.setAttribute('aria-selected', k === cmdSel ? 'true' : 'false');
      it.append(h('span', 'cmd-name', c.cmd), h('span', 'cmd-help', c.help || ''));
      it.addEventListener('mousedown', (e) => { e.preventDefault(); cmdSel = k; completeCmd(); });
      it.addEventListener('mousemove', () => {
        if (cmdSel !== k) { cmdSel = k; markCmdSel(); }
      });
      cmdPop.append(it);
    });
    cmdPop.hidden = false;
    input.setAttribute('aria-expanded', 'true');
    markCmdSel();
  }

  function markCmdSel() {
    cmdPop.querySelectorAll('.cmd-item').forEach((it, k) => {
      it.setAttribute('aria-selected', k === cmdSel ? 'true' : 'false');
      if (k === cmdSel) it.scrollIntoView({ block: 'nearest' });
    });
    input.setAttribute('aria-activedescendant', 'cmd-' + cmdSel);
  }

  /** Gewaehlten Befehl ins Feld uebernehmen (ohne Platzhalter wie <nr>). */
  function completeCmd() {
    const c = cmdList[cmdSel];
    if (!c) return;
    let v = c.cmd;
    const ph = v.search(/[<[]/);
    if (ph > 0) v = v.slice(0, ph);
    input.value = v;
    autosize();
    input.focus();
    input.setSelectionRange(v.length, v.length);
    updateCmdPop();
  }

  input.addEventListener('input', () => {
    autosize();
    updateCmdPop();
    if (recallIdx >= 0 && input.value !== ownMsgs[recallIdx]) recallIdx = -1;
  });
  input.addEventListener('blur', () => setTimeout(() => { if (document.activeElement !== input) closeCmdPop(); }, 120));

  input.addEventListener('keydown', (e) => {
    if (e.isComposing) return;
    if (!cmdPop.hidden && cmdList.length) {
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
        e.preventDefault();
        cmdSel = (cmdSel + (e.key === 'ArrowDown' ? 1 : cmdList.length - 1)) % cmdList.length;
        markCmdSel();
        return;
      }
      if (e.key === 'Tab') { e.preventDefault(); completeCmd(); return; }
      if (e.key === 'Escape') { e.preventDefault(); e.stopPropagation(); closeCmdPop(); return; }
      if (e.key === 'Enter' && !e.shiftKey) {
        const c = cmdList[cmdSel];
        if (c && input.value.trim() !== c.cmd) { e.preventDefault(); completeCmd(); return; }
      }
    }
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      // Strg+Enter: laufende Antwort unterbrechen und gleich das hier beantworten
      send(input.value, true, e.ctrlKey || e.metaKey);
      return;
    }
    // Pfeil hoch/runter: eigene letzte Nachrichten
    if (e.key === 'ArrowUp' && !e.shiftKey && ownMsgs.length) {
      const recalling = recallIdx >= 0 && input.value === ownMsgs[recallIdx];
      if (!input.value || (recalling && (input.selectionStart === 0 || !input.value.includes('\n')))) {
        e.preventDefault();
        recallIdx = recalling ? Math.max(0, recallIdx - 1) : ownMsgs.length - 1;
        input.value = ownMsgs[recallIdx];
        autosize();
        input.setSelectionRange(input.value.length, input.value.length);
        updateCmdPop();
        closeCmdPop();
      }
      return;
    }
    if (e.key === 'ArrowDown' && !e.shiftKey && recallIdx >= 0 && input.value === ownMsgs[recallIdx] &&
        (input.selectionStart === input.value.length || !input.value.includes('\n'))) {
      e.preventDefault();
      recallIdx++;
      input.value = recallIdx < ownMsgs.length ? ownMsgs[recallIdx] : '';
      if (recallIdx >= ownMsgs.length) recallIdx = -1;
      autosize();
      closeCmdPop();
    }
  });

  // =====================================================================
  // Spracheingabe: Knopf oder F2 – halten = sprechen, kurz = an/aus
  // =====================================================================
  const voice = {
    phase: 'idle',   // idle | starting | recording | stopping | remote | remote-rec
    mode: null,      // null (noch gedrueckt) | 'hold' | 'toggle'
    pressed: false,
    pressAt: 0,
    session: 0,
    startP: null,
    t0: 0,
    timer: 0,
    quietUntil: 0,   // Server-Ereignisse mit Text kurz ignorieren (kein doppelter Text)
  };
  const HOLD_MS = 400;

  function fmtTime(ms) {
    const s = Math.max(0, Math.floor(ms / 1000));
    return Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0');
  }

  function renderVoice() {
    const recording = voice.phase === 'starting' || voice.phase === 'recording' || voice.phase === 'remote';
    const recognizing = voice.phase === 'stopping' || voice.phase === 'remote-rec';
    micBtn.classList.toggle('rec', recording);
    micBtn.classList.toggle('busy', recognizing);
    micBtn.setAttribute('aria-pressed', recording ? 'true' : 'false');
    composer.classList.toggle('rec', recording);
    const bar = byId('voice-bar');
    byId('hint').hidden = recording || recognizing;
    bar.hidden = !(recording || recognizing);
    bar.classList.toggle('recognizing', recognizing);
    if (recording) {
      byId('voice-label').textContent = 'Aufnahme';
      byId('voice-time').textContent = fmtTime(Date.now() - voice.t0);
      const done = autosendOn() ? 'senden' : 'fertig';
      byId('voice-help').textContent = voice.mode === 'toggle' || voice.phase === 'remote'
        ? 'Nochmal drücken (oder F2) = ' + done + ' · Esc bricht ab'
        : 'Loslassen = ' + done + ' · Esc bricht ab';
      bar.querySelector('.rec-dot').hidden = false;
      bar.querySelector('.rec-spin').hidden = true;
    } else if (recognizing) {
      byId('voice-label').textContent = 'Ich erkenne, was du gesagt hast …';
      byId('voice-time').textContent = '';
      byId('voice-help').textContent = '';
      bar.querySelector('.rec-dot').hidden = true;
      bar.querySelector('.rec-spin').hidden = false;
    }
    if ((recording || recognizing) && !voice.timer) {
      voice.timer = setInterval(() => {
        if (voice.phase === 'idle') return;
        if (voice.phase !== 'stopping' && voice.phase !== 'remote-rec') byId('voice-time').textContent = fmtTime(Date.now() - voice.t0);
      }, 250);
    } else if (!recording && !recognizing && voice.timer) {
      clearInterval(voice.timer);
      voice.timer = 0;
    }
    updateStatus();
    moodSync();
  }

  function voiceReset() {
    voice.phase = 'idle';
    voice.mode = null;
    voice.pressed = false;
    voice.startP = null;
    voice.session++;
    renderVoice();
  }

  let voiceSetupCard = null;
  function voiceFailed(r) {
    if (r.setup) {
      // nur eine Einrichten-Karte: die alte verschwindet, die neue steht unten
      if (voiceSetupCard) voiceSetupCard.remove();
      voiceSetupCard = addCard('warn', 'Die Spracheingabe ist noch nicht eingerichtet.' + (r.error ? '\n\n' + r.error : ''), {
        button: { label: 'Spracheingabe einrichten', onClick: () => send('/sprache einrichten') },
      });
      updateEmpty();
    } else {
      toast(r.error || 'Das Mikrofon konnte nicht gestartet werden.', 'error', 5000);
    }
  }

  async function voiceStart() {
    voice.phase = 'starting';
    voice.t0 = Date.now();
    const my = ++voice.session;
    renderVoice();
    const p = post('/api/voice', { action: 'start' });
    voice.startP = p;
    const r = await p;
    if (my !== voice.session || voice.phase !== 'starting') return; // inzwischen gestoppt/abgebrochen
    if (!r.ok) { voiceReset(); voiceFailed(r); return; }
    voice.phase = 'recording';
    renderVoice();
  }

  async function voiceStop() {
    const my = voice.session;
    const startP = voice.startP;
    voice.phase = 'stopping';
    renderVoice();
    if (startP) {
      const r0 = await startP;
      if (my !== voice.session) return;
      if (!r0.ok) { voiceReset(); voiceFailed(r0); return; }
    }
    const r = await post('/api/voice', { action: 'stop' });
    if (my !== voice.session) return;
    voice.quietUntil = Date.now() + 3000;
    voiceReset();
    if (!r.ok) { toast(r.error || 'Die Spracherkennung hat nicht geklappt.', 'error', 5000); return; }
    const text = String(r.text || '').trim();
    if (!text) { toast('Ich habe nichts verstanden – versuch es noch einmal.'); focusInput(); return; }
    voiceText(text);
  }

  /** Schalter "Gesprochenes sofort senden" (waehrend des Umschaltens schon der neue Wert). */
  function autosendOn() {
    return own(pendingVal, 'voice_autosend') ? !!pendingVal.voice_autosend : state.voice_autosend === true;
  }

  /** Erkannter Text (Mikrofon-Knopf/F2): gleich senden (Schalter an) oder ins Eingabefeld setzen. */
  function voiceText(text) {
    if (!autosendOn() || ended) { appendToInput(text); return; }
    // (arbeitet die KI noch, kommt es in die Warteschlange)
    // schon getippter Text bleibt vorne – alles zusammen geht raus
    const typed = input.value.replace(/\s+$/, '');
    send(typed ? typed + ' ' + text : text, true);
    focusInput();
  }

  async function voiceCancel(quiet) {
    const startP = voice.startP;
    const wasRemote = voice.phase === 'remote';
    voice.quietUntil = Date.now() + 3000;
    voiceReset();
    if (!quiet) toast('Aufnahme abgebrochen');
    if (startP) await startP;
    if (startP || wasRemote) post('/api/voice', { action: 'cancel' });
  }

  function voicePress() {
    if (voice.phase === 'stopping' || voice.phase === 'remote-rec') return;
    if (voice.phase === 'remote') {
      // vom Server gestartete Aufnahme: Druecken beendet sie
      voice.phase = 'recording';
      voice.mode = 'toggle';
      voice.startP = null;
      voice.ignoreUp = true;
      voiceStop();
      return;
    }
    if (voice.phase === 'starting' || voice.phase === 'recording') {
      if (voice.mode === 'toggle') { voice.ignoreUp = true; voiceStop(); }
      return;
    }
    voice.pressed = true;
    voice.pressAt = performance.now();
    voice.mode = null;
    voice.ignoreUp = false;
    voiceStart();
  }

  function voiceRelease() {
    if (voice.ignoreUp) { voice.ignoreUp = false; return; }
    if (!voice.pressed) return;
    voice.pressed = false;
    if (voice.phase !== 'starting' && voice.phase !== 'recording') return;
    if (performance.now() - voice.pressAt >= HOLD_MS) {
      voice.mode = 'hold';
      voiceStop();
    } else {
      voice.mode = 'toggle';
      renderVoice();
    }
  }

  // Ereignisse vom Server (z.B. Aufnahme in einem anderen Fenster)
  function onVoiceEvent(ev) {
    const local = voice.phase === 'starting' || voice.phase === 'recording' || voice.phase === 'stopping';
    if (local) return; // eigene Aufnahme – Ergebnis kommt ueber die Antwort
    if (ev.state === 'recording') {
      if (Date.now() < voice.quietUntil) return;
      voice.phase = 'remote';
      voice.t0 = Date.now();
      renderVoice();
    } else if (ev.state === 'recognizing') {
      if (Date.now() < voice.quietUntil) return;
      voice.phase = 'remote-rec';
      renderVoice();
    } else {
      const quiet = Date.now() < voice.quietUntil;
      if (voice.phase === 'remote' || voice.phase === 'remote-rec') voiceReset();
      if (quiet) return;
      if (ev.error) toast(String(ev.error), 'error', 5000);
      // Aufnahme aus einem anderen Fenster: mit "sofort senden" schickt jenes Fenster den Text ab
      else if (ev.text && !autosendOn()) appendToInput(ev.text);
    }
  }

  // Maus / Finger
  micBtn.addEventListener('pointerdown', (e) => {
    if (e.button !== 0) return;
    e.preventDefault();
    try { micBtn.setPointerCapture(e.pointerId); } catch (_) { /* egal */ }
    voicePress();
  });
  micBtn.addEventListener('contextmenu', (e) => e.preventDefault());
  micBtn.addEventListener('pointerup', () => voiceRelease());
  micBtn.addEventListener('pointercancel', () => voiceRelease());
  // Tastatur auf dem Knopf (Leertaste/Enter)
  let micKeyAt = 0;
  micBtn.addEventListener('keydown', (e) => {
    if (e.key !== ' ' && e.key !== 'Enter') return;
    e.preventDefault();
    e.stopPropagation();
    if (e.repeat) return;
    micKeyAt = Date.now();
    voicePress();
  });
  micBtn.addEventListener('keyup', (e) => {
    if (e.key !== ' ' && e.key !== 'Enter') return;
    e.preventDefault();
    voiceRelease();
  });
  // Bildschirmleser loesen nur "click" aus
  micBtn.addEventListener('click', (e) => {
    if (e.detail !== 0 || Date.now() - micKeyAt < 1000) return;
    voicePress();
    voiceRelease();
  });
  // Fenster verliert den Fokus, waehrend F2 gehalten wird
  window.addEventListener('blur', () => { if (voice.pressed) voiceRelease(); });

  // =====================================================================
  // Dialoge (Rueckfragen)
  // =====================================================================
  const modal = byId('modal');
  const dialog = byId('dialog');
  let askQueue = [];
  let askCur = null;
  let askAt = 0;
  let askSending = false;
  let askFocusBack = null;

  const RISKS = {
    MODERATE: { cls: 'risk-moderate', label: 'Verändert etwas', ic: 'shieldAlert' },
    DANGEROUS: { cls: 'risk-dangerous', label: 'Weitreichende Aktion', ic: 'alert' },
    AUTOSTART: { cls: 'risk-autostart', label: 'Automatischer Start', ic: 'power' },
  };

  const findOpt = (pred) => (askCur ? (askCur.options || []).find(pred) : null);
  const optAlways = () => findOpt((o) => o.value === 'immer' || /immer/i.test(o.label || ''));
  const optNo = () => findOpt((o) => o.value === 'nein' || /^nein/i.test(o.label || ''));

  function showAsk(ev) {
    if (!ev || ev.id == null) return;
    if ((askCur && askCur.id === ev.id) || askQueue.some((a) => a.id === ev.id)) return;
    askQueue.push(ev);
    if (!askCur) nextAsk();
  }

  /** Alles hinter einem offenen Dialog ist nicht bedienbar (auch nicht per Tab oder Fokus). */
  function updateInert() {
    const askOpen = !modal.hidden;
    const confOpen = !cmodal.hidden;
    const profOpen = !pmodal.hidden;
    const jvOpen = jv.open;
    const setupOpen = !smodal.hidden;
    const afkOpen = !amodal.hidden;
    const fbOpen = !fmodal.hidden; // Feedback liegt ueber Profil, Einrichtung, Jarvis und AFK-Dialog
    const lbOpen = !lbEl.hidden;   // Grossansicht liegt ueber allem ausser Rueckfragen/Bestaetigung
    const top = fbOpen || lbOpen;
    app.inert = askOpen || confOpen || profOpen || jvOpen || setupOpen || afkOpen || top;
    pmodal.inert = askOpen || confOpen || jvOpen || setupOpen || top; // Jarvis liegt ueber dem Profil-Fenster
    smodal.inert = askOpen || confOpen || jvOpen || top;
    jvEl.inert = askOpen || confOpen || afkOpen || top;  // Rueckfragen und der AFK-Dialog liegen ueber Jarvis
    tourEl.inert = askOpen || confOpen || profOpen || jvOpen || setupOpen || afkOpen || top;
    amodal.inert = askOpen || confOpen || top; // Rueckfragen liegen ueber dem AFK-Dialog
    fmodal.inert = askOpen || confOpen || lbOpen;
    lbEl.inert = askOpen || confOpen;
    modal.inert = confOpen;
    // Sphaeren hinter dem obersten grossen Fenster nicht weiter zeichnen
    sphere.scope(setupOpen ? smodal : profOpen ? pmodal : null);
  }

  function nextAsk() {
    askCur = askQueue.shift() || null;
    askSending = false;
    if (!askCur) {
      const wasOpen = !modal.hidden;
      modal.hidden = true;
      updateInert();
      if (wasOpen) {
        if (askFocusBack && document.contains(askFocusBack) && !askFocusBack.closest('[inert]')) askFocusBack.focus();
        else if (!lbEl.hidden) lbEl.focus();
        else if (!fmodal.hidden) fdialog.focus();
        else if (jv.open) jvEl.focus();
        else if (!smodal.hidden) sdialog.focus();
        else if (!pmodal.hidden) panel.focus();
        else focusInput();
      }
      askFocusBack = null;
      moodSync();
      return;
    }
    if (!askFocusBack) askFocusBack = document.activeElement;
    if (!Array.isArray(askCur.options) || !askCur.options.length) {
      askCur.options = [{ value: 'ok', label: 'OK' }];
    }
    const risk = (askCur.risk != null && pick(RISKS, String(askCur.risk))) || null;
    dialog.className = 'dialog ' + (risk ? risk.cls : 'risk-none');
    byId('dlg-icon').replaceChildren(icon(risk ? risk.ic : askCur.kind === 'permission' ? 'shield' : 'help'));
    byId('dlg-title').textContent = askCur.kind === 'permission' ? 'Darf ich das tun?' : 'Kurze Rückfrage';
    byId('dlg-risk').textContent = risk ? risk.label : askCur.kind === 'permission' ? 'Erlaubnis nötig' : '';
    byId('dlg-text').textContent = String(askCur.text || ''); // reiner Text, keine Formatierung
    updateDlgVoice();

    const foot = byId('dlg-foot');
    foot.replaceChildren();
    const always = optAlways();
    const no = optNo();
    const keys = [];
    askCur.options.forEach((o, k) => {
      const kind = k === 0 ? 'primary' : o === no ? 'ghost' : 'secondary';
      const b = h('button', 'btn ' + kind);
      b.type = 'button';
      b.append(document.createTextNode(String(o.label || o.value)));
      let key = '';
      if (k === 0) key = 'J';
      else if (o === always) key = 'A';
      else if (o === no) key = 'N';
      if (key) b.append(h('kbd', null, key));
      b.addEventListener('click', () => answer(o.value));
      foot.append(b);
    });
    // Reihenfolge: Nein links, Hauptknopf rechts (gewohnt unter Windows: rechts = Bestaetigen)
    foot.prepend(...[...foot.children].reverse());
    if (askCur.options[0]) keys.push('J = ' + (askCur.options[0].label || askCur.options[0].value));
    if (always && always !== askCur.options[0]) keys.push('A = ' + (always.label || 'immer'));
    if (no) keys.push('N oder Esc = ' + (no.label || 'Nein'));
    byId('dlg-keys').textContent = keys.length ? 'Tasten: ' + keys.join(' · ') : '';

    modal.hidden = false;
    updateInert();
    askAt = performance.now();
    closeCmdPop();
    dialog.focus();
    moodSync();
  }

  function closeAsk(id) {
    if (askCur && askCur.id === id) nextAsk();
    else askQueue = askQueue.filter((a) => a.id !== id);
  }

  /** Alle offenen Fragen sind hinfaellig (z.B. neu verbunden und der Server arbeitet nicht mehr –
   *  das "ask_done" ging waehrend der Trennung verloren). */
  function dropAsks() {
    askQueue = [];
    if (askCur) nextAsk();
  }

  async function answer(value) {
    if (!askCur || askSending) return;
    const id = askCur.id;
    askSending = true;
    for (const b of byId('dlg-foot').querySelectorAll('button')) b.disabled = true;
    const r = await post('/api/answer', { id, value });
    if (!askCur || askCur.id !== id) return; // inzwischen anderswo erledigt
    if (!r.ok) {
      askSending = false;
      for (const b of byId('dlg-foot').querySelectorAll('button')) b.disabled = false;
      toast(r.error || 'Die Frage ist nicht mehr offen.', 'error');
      if (r.error == null) nextAsk(); // Server kennt die Frage nicht mehr
      return;
    }
    nextAsk();
  }

  function modalKey(e) {
    if (e.key === 'Tab') {
      // Fokus im Dialog halten
      const btns = [...byId('dlg-foot').querySelectorAll('button:not(:disabled)')];
      if (!btns.length) { e.preventDefault(); return; }
      const i = btns.indexOf(document.activeElement);
      e.preventDefault();
      const n = e.shiftKey ? (i <= 0 ? btns.length - 1 : i - 1) : (i + 1) % btns.length;
      btns[n].focus();
      return;
    }
    if (e.key === 'F2') { e.preventDefault(); return; }
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    const k = e.key.toLowerCase();
    const hot = k === 'j' || k === 'a' || k === 'n' || k === 'escape';
    if (!hot) return;
    e.preventDefault();
    // kurz nach dem Oeffnen keine Tasten (man tippt evtl. gerade noch)
    if (e.repeat || performance.now() - askAt < 400) return;
    let opt = null;
    if (k === 'j') opt = askCur.options[0];
    else if (k === 'a') opt = optAlways();
    else opt = optNo();
    if (opt) answer(opt.value);
  }

  // =====================================================================
  // Charakter & Profil (eigenes Fenster mit Reitern)
  // Alle Texte vom Server kommen nur per textContent / value hinein.
  // =====================================================================
  const pmodal = byId('pmodal');     // Overlay des Profil-Fensters (enthaelt #panel) - NICHT der Premium-Shop
  const panel = byId('panel');
  const pfName = byId('pf-name');
  const pfMeaning = byId('pf-meaning');
  const pfPersona = byId('pf-persona');
  const pfValues = byId('pf-values');
  const memNew = byId('mem-new');
  const memCat = byId('mem-cat');
  const memSearch = byId('mem-search');
  const memAddBtn = byId('mem-add-btn');
  const skName = byId('skill-name');
  const skText = byId('skill-text');
  const skProv = byId('skill-prov');
  const skAddBtn = byId('skill-add-btn');
  const pconfirm = byId('pn-confirm');
  const TABS = ['charakter', 'stil', 'ueber', 'werte', 'gedaechtnis', 'auftraege', 'skills', 'sicherheit', 'gehirn'];
  const NO_PROFILE_TABS = new Set(['gedaechtnis', 'auftraege', 'skills', 'sicherheit', 'gehirn']); // brauchen das geladene Profil nicht
  const LONG_ABOUT = new Set(['interessen', 'projekte', 'wichtig', 'nicht', 'sonstiges']);
  const CHAR_ICONS = {
    freundlich: 'smile', sachlich: 'briefcase', butler: 'bowtie', mentor: 'cap',
    kumpel: 'users', kreativ: 'palette', coach: 'flame', filmemacher: 'film', musikmacher: 'music', team: 'users', coder: 'terminal', drucker3d: 'cube', eigen: 'pen',
  };
  // Kombinierbare Zusatz-Rollen (assistant/zusatzrollen.py)
  const ZUSATZ_ICONS = {
    sicherheit: 'shield', modifizierer: 'sliders', berater: 'scale', lehrer: 'book',
    botbauer: 'bot', geraete: 'cpu', einkaeufer: 'tag',
  };
  const STYLE_INFO = {
    anrede: ['Anrede', 'Wie sie dich anspricht'],
    laenge: ['Antwortlänge', 'Wie ausführlich ihre Antworten sind'],
    humor: ['Humor', 'Wie viel Witz darf sein?'],
    emojis: ['Emojis', 'Bunte Symbole in den Antworten'],
  };
  const MEM_CATS = ['notiz', 'vorliebe', 'person', 'projekt', 'regel', 'technik'];

  const dict = () => Object.create(null);
  const str = (v) => (v == null ? '' : String(v));
  const nl = (v) => str(v).replace(/\r\n?/g, '\n');

  let prof = null;                 // Stand vom Server (Original)
  let pSel = { character: '', style: dict(), zusatz: [] };
  let profTab = 'charakter';
  let panelState = 'loading';      // loading | error | ready
  let profFocusBack = null;
  let profOpenedAt = 0; // wann das Profil-Fenster aufging (Doppelklick-Schutz)
  let profSaving = false;
  let profError = '';
  let savedNote = false;
  let profLoadGen = 0;
  let aboutEls = dict();
  const mem = { facts: [], count: 0, loaded: false, loading: false, error: false, gen: 0 };
  let memConfirm = null;
  let memFlash = '';
  let memAdding = false;
  const sk = { skills: [], gehirne: [], aktiv: '', loaded: false, loading: false, error: false, gen: 0, adding: false };
  let skConfirm = null;

  function normProfile(p) {
    p = p && typeof p === 'object' ? p : {};
    const arr = (v) => (Array.isArray(v) ? v.filter((x) => x && typeof x === 'object') : []);
    const obj = (v) => (v && typeof v === 'object' && !Array.isArray(v) ? v : {});
    const style = dict();
    for (const k of Object.keys(obj(p.style))) style[k] = str(p.style[k]);
    const styleOptions = dict();
    for (const k of Object.keys(obj(p.style_options))) {
      const opts = arr(p.style_options[k])
        .map((o) => ({ value: str(o.value), label: str(o.label || o.value) }))
        .filter((o) => o.value);
      if (opts.length) styleOptions[k] = opts;
    }
    const about = dict();
    for (const k of Object.keys(obj(p.about))) about[k] = str(p.about[k]);
    return {
      name: str(p.name).trim(),
      meaning: str(p.meaning).trim(),
      character: str(p.character) || 'eigen',
      characters: arr(p.characters)
        .map((c) => ({ id: str(c.id), name: str(c.name || c.id), description: str(c.description) }))
        .filter((c) => c.id && c.id !== 'eigen'),
      persona: nl(p.persona_text),
      style,
      styleOptions,
      about,
      aboutFields: arr(p.about_fields)
        .map((f) => ({ key: str(f.key), label: str(f.label || f.key), placeholder: str(f.placeholder) }))
        .filter((f) => f.key),
      values: nl(p.values_text),
      zusatz: arr(p.zusatz)
        .map((z) => ({ id: str(z.id), name: str(z.name || z.id), description: str(z.description), active: z.active === true }))
        .filter((z) => z.id),
      zusatzMax: Math.max(1, Number(p.zusatz_max) || 4),
    };
  }

  // ---------- Oeffnen / Schliessen ----------
  function openProfile(tab) {
    closeSidebar();
    closeCmdPop();
    if (ended) return;
    if (!pmodal.hidden) { if (tab) showTab(tab, true); return; }
    profFocusBack = document.activeElement;
    pmodal.hidden = false;
    profOpenedAt = performance.now();
    updateInert();
    profError = '';
    savedNote = false;
    hideConfirm();
    showTab(tab && TABS.includes(tab) ? tab : profTab, false);
    loadProfile();
    loadMemory();
    renderSwitches();
    requestAnimationFrame(() => { byId('tab-' + profTab).focus(); updateTabFade(); });
  }

  function requestClose() {
    if (profSaving) return;
    if (prof && Object.keys(profChanges()).length) { showConfirm(); return; }
    closeProfile();
  }

  function closeProfile() {
    hideConfirm();
    memConfirmReset();
    if (su.where === 'pane') { su.where = ''; clearKey(); }
    pmodal.hidden = true;
    updateInert();
    const back = profFocusBack;
    profFocusBack = null;
    if (!modal.hidden) return;
    if (back && back !== document.body && document.contains(back)) back.focus();
    if (document.activeElement !== back) focusInput();
  }

  function showConfirm() {
    pconfirm.hidden = false;
    for (const el of panel.children) if (el !== pconfirm) el.inert = true;
    byId('pc-save').focus();
  }
  function hideConfirm() {
    if (pconfirm.hidden) return;
    pconfirm.hidden = true;
    for (const el of panel.children) el.inert = false;
  }

  // ---------- Laden ----------
  async function loadProfile() {
    const gen = ++profLoadGen;
    prof = null;
    panelState = 'loading';
    renderPanes();
    updateDirty();
    const data = await getJson('/api/profile');
    if (gen !== profLoadGen || pmodal.hidden) return;
    if (!data || typeof data !== 'object' || Array.isArray(data)) {
      panelState = 'error';
      renderPanes();
      return;
    }
    fillProfile(data);
    panelState = 'ready';
    renderPanes();
  }

  function fillProfile(data) {
    prof = normProfile(data);
    pSel = { character: prof.character, style: Object.assign(dict(), prof.style), zusatz: zusatzAktiv() };
    pfName.value = prof.name;
    pfMeaning.value = prof.meaning;
    pfPersona.value = prof.persona;
    pfValues.value = prof.values;
    renderChars();
    renderZusatz();
    renderStyles();
    renderAbout();
    updateIdentity();
    updatePersona();
    profileNames();
    updateDirty();
  }

  // ---------- Reiter ----------
  function showTab(t, focus) {
    if (!TABS.includes(t)) t = 'charakter';
    profTab = t;
    for (const x of TABS) {
      const b = byId('tab-' + x);
      const on = x === t;
      b.setAttribute('aria-selected', on ? 'true' : 'false');
      b.tabIndex = on ? 0 : -1;
    }
    renderPanes();
    panel.dataset.tab = t; // Reiter "Gehirn" speichert selbst: dort ohne die Profil-Knoepfe
    byId('pn-body').scrollTop = 0;
    const tabBtn = byId('tab-' + t);
    if (focus) tabBtn.focus();
    tabBtn.scrollIntoView({ block: 'nearest', inline: 'nearest' });
    updateTabFade();
    if (t === 'gedaechtnis' && !mem.loaded && !mem.loading) loadMemory();
    if (t === 'auftraege') loadAuftraege(); // jedes Mal frisch: Nova hakt auch selbst ab
    if (t === 'skills' && !sk.loading) loadSkills(); // jedes Mal frisch: Nova legt Skills auch selbst an
    if (t === 'gehirn') { mountSetup('pane'); loadSetup(); }
    else if (su.where === 'pane') { su.where = ''; clearKey(); }
  }

  function renderPanes() {
    const ready = panelState === 'ready';
    const free = NO_PROFILE_TABS.has(profTab);
    byId('pn-loading').hidden = free || panelState !== 'loading';
    byId('pn-error').hidden = free || panelState !== 'error';
    for (const t of TABS) byId('pane-' + t).hidden = t !== profTab || (!NO_PROFILE_TABS.has(t) && !ready);
    if (ready && profTab === 'ueber') for (const el of Object.values(aboutEls)) grow(el);
  }

  for (const t of TABS) byId('tab-' + t).addEventListener('click', () => showTab(t, false));

  // Reiter-Leiste: weicher Rand, wo es weitergeht (schmale Fenster)
  const tabsEl = byId('pn-tabs');
  function updateTabFade() {
    const max = tabsEl.scrollWidth - tabsEl.clientWidth;
    tabsEl.classList.toggle('fade-l', max > 2 && tabsEl.scrollLeft > 2);
    tabsEl.classList.toggle('fade-r', max > 2 && max - tabsEl.scrollLeft > 2);
  }
  tabsEl.addEventListener('scroll', updateTabFade, { passive: true });
  if (window.ResizeObserver) new ResizeObserver(updateTabFade).observe(tabsEl);
  byId('pn-tabs').addEventListener('keydown', (e) => {
    const i = TABS.indexOf(profTab);
    let n = -1;
    if (e.key === 'ArrowRight') n = (i + 1) % TABS.length;
    else if (e.key === 'ArrowLeft') n = (i + TABS.length - 1) % TABS.length;
    else if (e.key === 'Home') n = 0;
    else if (e.key === 'End') n = TABS.length - 1;
    if (n < 0) return;
    e.preventDefault();
    showTab(TABS[n], true);
  });

  /** Pfeiltasten in einer Knopfgruppe (role=radio) */
  function arrowRadio(e, group, onPick) {
    const keys = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 };
    if (!own(keys, e.key)) return;
    const items = [...group.querySelectorAll('[role="radio"]')];
    const i = items.indexOf(document.activeElement);
    if (i < 0) return;
    e.preventDefault();
    const next = items[(i + keys[e.key] + items.length) % items.length];
    next.focus();
    onPick(next);
  }

  // ---------- Charakter ----------
  function updateIdentity() {
    const n = pfName.value.trim() || (prof && prof.name) || 'KI';
    byId('pf-avatar').querySelector('.av-l').textContent = (n.charAt(0) || 'K').toUpperCase();
    byId('pf-name-preview').textContent = n;
    fillMeaning(byId('pf-meaning-preview'), n, pfMeaning.value);
  }

  function charList() {
    return [...prof.characters,
      { id: 'eigen', name: 'Eigener Charakter', description: 'dein eigener Text – unten frei bearbeitbar' }];
  }

  function renderChars() {
    const grid = byId('char-grid');
    grid.replaceChildren();
    charList().forEach((c, k) => {
      const b = h('button', 'char-card t' + (c.id === 'eigen' ? 'e' : k % 7));
      b.type = 'button';
      b.setAttribute('role', 'radio');
      b.dataset.id = c.id;
      const ic = h('span', 'cc-ic');
      ic.append(icon(pick(CHAR_ICONS, c.id) || 'sparkles'));
      const tx = h('span', 'cc-text');
      const nm = h('span', 'cc-name');
      nm.append(h('span', null, c.name));
      if (c.id === prof.character) nm.append(h('span', 'cc-now', 'aktuell'));
      tx.append(nm);
      if (c.description) tx.append(h('span', 'cc-desc', c.description));
      const mark = h('span', 'cc-check');
      mark.append(icon('check'));
      b.append(ic, tx, mark);
      b.addEventListener('click', () => chooseChar(c.id, true));
      grid.append(b);
    });
    markChars();
  }
  byId('char-grid').addEventListener('keydown', (e) => arrowRadio(e, byId('char-grid'), (b) => chooseChar(b.dataset.id, false)));

  function markChars() {
    for (const b of byId('char-grid').children) {
      const on = b.dataset.id === pSel.character;
      b.setAttribute('aria-checked', on ? 'true' : 'false');
      b.tabIndex = on ? 0 : -1;
      b.classList.toggle('selected', on);
    }
  }

  function chooseChar(id, byClick) {
    if (!prof) return;
    pSel.character = id;
    if (id === 'eigen' && byClick) {
      // eigener Text: Editor aufklappen (ohne Aenderung bleibt der gespeicherte Charakter)
      byId('persona-details').open = true;
      setTimeout(() => {
        pfPersona.focus();
        pfPersona.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
      }, 30);
    }
    markChars();
    updatePersona();
    updateDirty();
  }

  // ---------- Zusatz-Rollen (kombinierbar, mehrere gleichzeitig) ----------
  function zusatzAktiv() {
    return prof ? prof.zusatz.filter((z) => z.active).map((z) => z.id) : [];
  }

  function renderZusatz() {
    const grid = byId('zusatz-grid');
    grid.replaceChildren();
    byId('zusatz-section').hidden = !prof.zusatz.length;
    prof.zusatz.forEach((z, k) => {
      const b = h('button', 'char-card zusatz-card t' + (k % 7));
      b.type = 'button';
      b.setAttribute('role', 'checkbox');
      b.dataset.id = z.id;
      const ic = h('span', 'cc-ic');
      ic.append(icon(pick(ZUSATZ_ICONS, z.id) || 'sparkles'));
      const tx = h('span', 'cc-text');
      const nm = h('span', 'cc-name');
      nm.append(h('span', null, z.name));
      if (z.active) nm.append(h('span', 'cc-now', 'an'));
      tx.append(nm);
      if (z.description) tx.append(h('span', 'cc-desc', z.description));
      const mark = h('span', 'cc-check');
      mark.append(icon('check'));
      b.append(ic, tx, mark);
      b.addEventListener('click', () => toggleZusatz(z.id));
      grid.append(b);
    });
    markZusatz();
  }

  function markZusatz() {
    const an = new Set(pSel.zusatz);
    for (const b of byId('zusatz-grid').children) {
      const on = an.has(b.dataset.id);
      b.setAttribute('aria-checked', on ? 'true' : 'false');
      b.classList.toggle('selected', on);
    }
    const n = pSel.zusatz.length;
    byId('zusatz-count').textContent = n ? (n + ' von ' + prof.zusatzMax + ' gewählt') : 'keine gewählt';
  }

  function toggleZusatz(id) {
    if (!prof) return;
    if (pSel.zusatz.includes(id)) {
      pSel.zusatz = pSel.zusatz.filter((x) => x !== id);
    } else {
      if (pSel.zusatz.length >= prof.zusatzMax) {
        toast('Höchstens ' + prof.zusatzMax + ' Zusatz-Rollen gleichzeitig – schalte erst eine aus.');
        return;
      }
      pSel.zusatz = pSel.zusatz.concat([id]);
    }
    markZusatz();
    updateDirty();
  }

  /** Hinweis, wenn ein fertiger Charakter den Text beim Speichern ersetzt. */
  function updatePersona() {
    if (!prof) return;
    const preset = pSel.character !== 'eigen' && pSel.character !== prof.character;
    byId('persona-note').hidden = !preset;
    pfPersona.readOnly = preset;
    pfPersona.classList.toggle('replaced', preset);
    if (preset) {
      const c = prof.characters.find((x) => x.id === pSel.character);
      byId('persona-note-text').textContent = 'Beim Speichern wird die Persönlichkeit durch „' +
        (c ? c.name : pSel.character) + '“ ersetzt' +
        (prof.character === 'eigen' ? ' – dein bisheriger Text wird vorher gesichert.' : '.');
    }
    byId('persona-badge').hidden = pSel.character !== 'eigen';
    byId('persona-keep').textContent = prof.character === 'eigen' || pfPersona.value !== prof.persona
      ? 'Doch meinen Text behalten' : 'Auswahl zurücksetzen';
  }

  byId('persona-keep').addEventListener('click', () => {
    pSel.character = pfPersona.value !== prof.persona ? 'eigen' : prof.character;
    markChars();
    updatePersona();
    updateDirty();
  });

  pfPersona.addEventListener('input', () => {
    if (!prof || pfPersona.readOnly) return;
    // Wird der Text geaendert, ist es ein eigener Charakter
    if (pfPersona.value !== prof.persona) pSel.character = 'eigen';
    else pSel.character = prof.character;
    markChars();
    updatePersona();
    updateDirty();
  });
  for (const el of [pfName, pfMeaning]) {
    el.addEventListener('input', () => { profError = ''; updateIdentity(); updateDirty(); });
  }
  pfValues.addEventListener('input', () => updateDirty());

  // ---------- Stil ----------
  function renderStyles() {
    const list = byId('style-list');
    list.replaceChildren();
    const keys = Object.keys(prof.styleOptions);
    keys.forEach((key, idx) => {
      const opts = prof.styleOptions[key];
      const info = pick(STYLE_INFO, key) || [key.charAt(0).toUpperCase() + key.slice(1), ''];
      const row = h('div', 'style-row');
      const lab = h('div', 'style-text');
      const title = h('div', 'style-title', info[0]);
      title.id = 'st-title-' + idx;
      lab.append(title);
      if (info[1]) lab.append(h('div', 'style-sub', info[1]));
      const seg = h('div', 'segctl');
      seg.setAttribute('role', 'radiogroup');
      seg.setAttribute('aria-labelledby', title.id);
      seg.style.setProperty('--n', String(opts.length));
      for (const o of opts) {
        const b = h('button', 'segctl-btn', o.label);
        b.type = 'button';
        b.setAttribute('role', 'radio');
        b.dataset.value = o.value;
        b.dataset.key = key;
        b.addEventListener('click', () => pickStyle(key, o.value, seg));
        seg.append(b);
      }
      seg.addEventListener('keydown', (e) => arrowRadio(e, seg, (b) => pickStyle(key, b.dataset.value, seg)));
      row.append(lab, seg);
      list.append(row);
      markSeg(seg, key);
    });
    if (!keys.length) list.append(h('p', 'pn-desc', 'Keine Stil-Einstellungen verfügbar.'));
    updateStylePreview();
  }

  function pickStyle(key, value, seg) {
    pSel.style[key] = value;
    markSeg(seg, key);
    updateStylePreview();
    updateDirty();
  }

  function markSeg(seg, key) {
    const cur = pick(pSel.style, key);
    const btns = [...seg.children];
    const hasSel = btns.some((b) => b.dataset.value === cur);
    btns.forEach((b, k) => {
      const on = b.dataset.value === cur;
      b.setAttribute('aria-checked', on ? 'true' : 'false');
      b.tabIndex = on || (!hasSel && k === 0) ? 0 : -1;
      b.classList.toggle('changed', on && cur !== pick(prof.style, key));
    });
  }

  function updateStylePreview() {
    const st = pSel.style;
    const sie = pick(st, 'anrede') === 'Sie';
    const emo = pick(st, 'emojis') === 'an';
    const len = pick(st, 'laenge');
    const humor = pick(st, 'humor');
    let t = sie ? 'Guten Tag! Sehr gern helfe ich Ihnen bei Ihrem Projekt.' : 'Hey! Klar, ich helfe dir gern bei deinem Projekt.';
    if (emo) t = t.replace('!', '! 👋');
    if (len === 'kurz') t += sie ? ' Was genau brauchen Sie?' : ' Was brauchst du?';
    else if (len === 'ausfuehrlich') {
      t += sie
        ? ' Ich gehe Schritt für Schritt vor und erkläre Ihnen jeweils, was ich tue und warum – so behalten Sie jederzeit den Überblick. Womit sollen wir anfangen?'
        : ' Ich gehe Schritt für Schritt vor und erkläre dir jeweils, was ich tue und warum – so behältst du jederzeit den Überblick. Womit wollen wir anfangen?';
    } else t += sie ? ' Erzählen Sie mir kurz, worum es geht, dann lege ich los.' : ' Erzähl mir kurz, worum es geht, dann lege ich los.';
    if (humor === 'viel') t += ' Versprochen: Ich beiße nicht – höchstens in Bugs.';
    else if (humor === 'etwas') t += sie ? ' Kaffee steht schon bereit.' : ' Kaffee steht schon bereit.';
    if (emo) t += ' 🚀';
    byId('style-preview-text').textContent = t;
  }

  // ---------- Ueber mich ----------
  function grow(el) {
    if (el.tagName !== 'TEXTAREA' || !el.offsetParent) return;
    el.style.height = 'auto';
    el.style.height = Math.min(el.scrollHeight + 2, 260) + 'px';
  }

  function renderAbout() {
    const grid = byId('about-grid');
    grid.replaceChildren();
    aboutEls = dict();
    const fields = prof.aboutFields;
    fields.forEach((f, k) => {
      const long = LONG_ABOUT.has(f.key);
      // ungerade Zahl kurzer Felder: das letzte bekommt die ganze Breite
      let wide = long;
      if (!long && (k === fields.length - 1 || LONG_ABOUT.has(fields[k + 1].key))) {
        let run = 0;
        for (let j = k; j >= 0 && !LONG_ABOUT.has(fields[j].key); j--) run++;
        wide = run % 2 === 1;
      }
      const lab = h('label', 'field' + (wide ? ' field-wide' : ''));
      const el = long ? h('textarea', 'input area') : h('input', 'input');
      if (long) el.rows = 2;
      else el.type = 'text';
      el.id = 'about-' + k;
      el.maxLength = 2000;
      el.placeholder = f.placeholder;
      el.autocomplete = 'off';
      el.value = pick(prof.about, f.key) || '';
      el.addEventListener('input', () => { grow(el); updateAboutCount(); updateDirty(); });
      lab.append(h('span', 'field-label', f.label), el);
      grid.append(lab);
      aboutEls[f.key] = el;
    });
    if (!fields.length) grid.append(h('p', 'pn-desc', 'Keine Felder verfügbar.'));
    updateAboutCount();
  }

  function updateAboutCount() {
    const all = Object.values(aboutEls);
    const filled = all.filter((el) => el.value.trim()).length;
    byId('about-count').textContent = all.length ? filled + ' von ' + all.length + ' ausgefüllt.' : '';
  }

  function readAbout() {
    let changed = false;
    const out = dict();
    for (const k of Object.keys(prof.about)) out[k] = prof.about[k]; // unbekannte Felder behalten
    for (const f of prof.aboutFields) {
      const el = pick(aboutEls, f.key);
      if (!el) continue;
      const v = el.value.trim();
      if (v !== (pick(prof.about, f.key) || '').trim()) changed = true;
      out[f.key] = v;
    }
    return changed ? out : null;
  }

  // ---------- Aenderungen & Speichern ----------
  function profChanges() {
    const ch = {};
    if (!prof) return ch;
    const name = pfName.value.trim();
    const meaning = pfMeaning.value.trim();
    if (name !== prof.name) ch.name = name;
    if (meaning !== prof.meaning) ch.meaning = meaning; // darf auch allein geschickt werden
    if (pSel.character !== prof.character && pSel.character !== 'eigen') ch.character = pSel.character;
    else if (pfPersona.value !== prof.persona) { ch.character = 'eigen'; ch.persona_text = pfPersona.value; }
    const st = dict();
    for (const k of Object.keys(pSel.style)) if (pSel.style[k] !== pick(prof.style, k)) st[k] = pSel.style[k];
    if (Object.keys(st).length) ch.style = st;
    const about = readAbout();
    if (about) ch.about = about;
    if (pfValues.value !== prof.values) ch.values_text = pfValues.value;
    const zNeu = pSel.zusatz.slice().sort();
    if (zNeu.join(',') !== zusatzAktiv().sort().join(',')) ch.zusatz = zNeu;
    return ch;
  }

  function nameProblem(ch) {
    if (!('name' in ch)) return '';
    if (!ch.name) return 'Bitte gib ihr einen Namen.';
    if (/["\\\n]/.test(ch.name)) return 'Bitte einen Namen ohne Anführungszeichen (") oder Backslash (\\).';
    if (ch.name.length > 40) return 'Der Name ist zu lang (höchstens 40 Zeichen).';
    return '';
  }

  function updateDirty() {
    const ch = profChanges();
    const n = Object.keys(ch).length;
    const td = {
      charakter: 'name' in ch || 'meaning' in ch || 'character' in ch || 'zusatz' in ch,
      stil: 'style' in ch,
      ueber: 'about' in ch,
      werte: 'values_text' in ch,
    };
    for (const t of TABS) byId('tab-' + t).classList.toggle('dirty', !!pick(td, t));
    if (n) savedNote = false;
    const save = byId('pn-save');
    const saveNew = byId('pn-save-new');
    save.disabled = !prof || !n || profSaving;
    saveNew.disabled = !prof || profSaving || busy || ended;
    saveNew.title = busy ? 'Geht, sobald ' + kiName() + ' mit der Antwort fertig ist.' : 'Speichern und gleich ein neues Gespräch beginnen';
    renderProfStatus(n);
  }

  function renderProfStatus(n) {
    const box = byId('pn-status');
    box.replaceChildren();
    box.className = 'pn-status';
    if (!prof) return;
    if (profSaving) {
      box.append(h('span', 'spinner'), h('span', null, 'Speichere …'));
    } else if (profError) {
      box.classList.add('error');
      box.append(icon('alertCircle'), h('span', null, profError));
    } else if (n) {
      box.classList.add('dirty');
      box.append(h('span', 'pn-dot'), h('span', null, n === 1 ? 'Ungespeicherte Änderung' : 'Ungespeicherte Änderungen'));
    } else if (savedNote) {
      box.classList.add('ok');
      box.append(icon('checkCircle'), h('span', null, 'Gespeichert – gilt ab dem nächsten Gespräch.'));
      if (!busy && !ended) {
        const b = h('button', 'link-btn', 'Jetzt neues Gespräch beginnen');
        b.type = 'button';
        b.addEventListener('click', startNewConversation);
        box.append(b);
      }
    } else {
      box.classList.add('muted');
      box.append(icon('info'), h('span', null, 'Änderungen gelten ab dem nächsten Gespräch.'));
    }
  }

  async function saveProfile(andNew) {
    if (!prof || profSaving) return false;
    const ch = profChanges();
    const problem = nameProblem(ch);
    if (problem) {
      profError = problem;
      showTab('charakter', false);
      pfName.focus();
      updateDirty();
      return false;
    }
    if (andNew && busy) { toast('Ich arbeite noch – ein neues Gespräch geht, sobald ich fertig bin.'); return false; }
    if (!Object.keys(ch).length) {
      if (andNew) startNewConversation();
      return true;
    }
    const focusKey = profFocusKey(); // vor dem Speichern merken (Knoepfe werden kurz gesperrt)
    profSaving = true;
    profError = '';
    updateDirty();
    const r = await post('/api/profile', ch);
    profSaving = false;
    if (!r.ok) {
      profError = r.error || 'Speichern hat nicht geklappt.';
      updateDirty();
      restoreProfFocus(focusKey);
      toast(profError, 'error');
      return false;
    }
    if (r.profile && typeof r.profile === 'object') fillProfile(r.profile);
    else await loadProfile();
    if (andNew) {
      startNewConversation();
    } else {
      savedNote = true;
      updateDirty();
      restoreProfFocus(focusKey);
    }
    return true;
  }

  /** Welches Element im Fenster hat den Fokus? (Karten/Knoepfe werden beim Speichern neu gebaut) */
  function profFocusKey() {
    const a = document.activeElement;
    if (!a || !panel.contains(a)) return null;
    const k = { id: a.id || '', charId: '', zusatzId: '', styleKey: '', styleVal: '', sel: null };
    if (a.classList.contains('zusatz-card')) k.zusatzId = a.dataset.id || '';
    else if (a.classList.contains('char-card')) k.charId = a.dataset.id || '';
    else if (a.classList.contains('segctl-btn')) { k.styleKey = a.dataset.key || ''; k.styleVal = a.dataset.value || ''; }
    try { if (typeof a.selectionStart === 'number') k.sel = [a.selectionStart, a.selectionEnd]; } catch (_) { k.sel = null; }
    return k;
  }
  function restoreProfFocus(k) {
    if (!k || pmodal.hidden || !pconfirm.hidden) return;
    let el = null;
    if (k.charId) el = [...byId('char-grid').children].find((b) => b.dataset.id === k.charId) || null;
    else if (k.zusatzId) el = [...byId('zusatz-grid').children].find((b) => b.dataset.id === k.zusatzId) || null;
    else if (k.styleKey) {
      el = [...byId('style-list').querySelectorAll('.segctl-btn')]
        .find((b) => b.dataset.key === k.styleKey && b.dataset.value === k.styleVal) || null;
    } else if (k.id) el = byId(k.id);
    if (el && el.id === 'pn-save' && el.disabled) el = byId('pn-save-new');
    if (el && (el.disabled || el.offsetParent === null)) el = null;
    (el || panel).focus();
    if (el && k.sel && typeof el.setSelectionRange === 'function') {
      try { el.setSelectionRange(k.sel[0], k.sel[1]); } catch (_) { /* egal */ }
    }
  }

  function startNewConversation() {
    if (afkBlocksNew()) return;
    if (busy) { toast('Ich arbeite noch – ein neues Gespräch geht, sobald ich fertig bin.'); return; }
    closeProfile();
    neuesGespraech();
  }

  byId('pn-save').addEventListener('click', () => saveProfile(false));
  byId('pn-save-new').addEventListener('click', () => saveProfile(true));
  byId('pn-close').addEventListener('click', requestClose);
  byId('pn-retry').addEventListener('click', loadProfile);
  pmodal.addEventListener('mousedown', (e) => {
    if (e.target !== pmodal) return;
    e.preventDefault(); // Fokus bleibt im Fenster
    // zweiter Klick eines Doppelklicks auf den Ausloeser (z.B. "Profil") schliesst nicht gleich wieder
    if (e.detail > 1 || performance.now() - profOpenedAt < 400) return;
    requestClose();
  });
  byId('pc-discard').addEventListener('click', closeProfile);
  byId('pc-back').addEventListener('click', () => { hideConfirm(); byId('pn-save').focus(); });
  byId('pc-save').addEventListener('click', async () => {
    hideConfirm();
    if (await saveProfile(false)) closeProfile();
  });

  /** Namen im Fenster aktuell halten (nach Umbenennen, Zustand). */
  function profileNames() {
    const n = (prof && prof.name) || kiName();
    byId('pn-sub').textContent = 'Wie ' + n + ' sein soll – und was sie über dich weiß';
    byId('about-title').textContent = 'Was ' + n + ' über dich wissen soll';
    byId('values-title').textContent = 'Deine Regeln für ' + n;
    byId('mem-title').textContent = 'Was ' + n + ' sich gemerkt hat';
    if (!pmodal.hidden && prof) updateDirty();
  }

  /** Tab-Taste im Fenster halten */
  function trapTab(e, root) {
    const f = [...root.querySelectorAll('button, input, textarea, select, summary, [tabindex]')]
      .filter((el) => !el.disabled && el.tabIndex >= 0 && el.offsetParent !== null && !el.closest('[inert]'));
    if (!f.length) { e.preventDefault(); return; }
    const i = f.indexOf(document.activeElement);
    if (e.shiftKey ? i <= 0 : i === f.length - 1 || i < 0) {
      e.preventDefault();
      f[e.shiftKey ? f.length - 1 : 0].focus();
    }
  }

  function profileKey(e) {
    if (!pconfirm.hidden) {
      if (e.key === 'Escape') { e.preventDefault(); hideConfirm(); byId('pn-save').focus(); }
      else if (e.key === 'Tab') trapTab(e, pconfirm);
      else if ((e.ctrlKey || e.metaKey) && !e.altKey && e.key.toLowerCase() === 's') {
        e.preventDefault(); // nicht "Seite speichern" des Browsers
        byId('pc-save').click();
      }
      return;
    }
    if (e.key === 'F2') { e.preventDefault(); return; }
    if (e.key === 'Escape') {
      e.preventDefault();
      if (memConfirm) { memConfirmReset(); return; }
      if (e.target === memSearch && memSearch.value) { memSearch.value = ''; renderMemory(); return; }
      requestClose();
      return;
    }
    if ((e.ctrlKey || e.metaKey) && !e.altKey && e.key.toLowerCase() === 's') {
      e.preventDefault();
      saveProfile(false);
      return;
    }
    if (e.key === 'Tab') trapTab(e, panel);
  }

  // ---------- Gedaechtnis ----------
  async function loadMemory() {
    const gen = ++mem.gen;
    mem.loading = true;
    mem.error = false;
    renderMemory();
    const d = await getJson('/api/memory');
    if (gen !== mem.gen) return;
    mem.loading = false;
    if (!d || !Array.isArray(d.facts)) { mem.error = true; renderMemory(); return; }
    setFacts(d);
  }

  function setFacts(d) {
    mem.facts = d.facts.filter((f) => f && typeof f === 'object' && f.id != null).map((f) => ({
      id: f.id,
      category: str(f.category).trim() || 'allgemein',
      content: str(f.content),
      importance: Math.max(0, Math.min(5, Math.round(Number(f.importance) || 0))),
    }));
    const c = Number(d.count);
    mem.count = Number.isFinite(c) && c >= mem.facts.length ? c : mem.facts.length;
    mem.loaded = true;
    mem.error = false;
    fillCats();
    renderMemory();
  }

  function fillCats() {
    const cur = memCat.value || 'notiz';
    const cats = [...MEM_CATS];
    for (const f of mem.facts) if (!cats.includes(f.category)) cats.push(f.category);
    memCat.replaceChildren();
    for (const c of cats) {
      const o = h('option', null, c.charAt(0).toUpperCase() + c.slice(1));
      o.value = c;
      memCat.append(o);
    }
    memCat.value = cats.includes(cur) ? cur : 'notiz';
  }
  fillCats();

  function catHue(cat) {
    let x = 0;
    for (const ch of cat) x = (x * 31 + ch.codePointAt(0)) >>> 0;
    return x % 6;
  }

  /** Text mit markiertem Suchbegriff (nur Textknoten + <mark>). */
  function appendHighlighted(el, text, q) {
    const low = text.toLowerCase();
    if (!q || low.length !== text.length) { el.textContent = text; return; }
    let pos = 0;
    let k;
    while ((k = low.indexOf(q, pos)) >= 0) {
      if (k > pos) el.append(text.slice(pos, k));
      el.append(h('mark', null, text.slice(k, k + q.length)));
      pos = k + q.length;
    }
    if (pos < text.length) el.append(text.slice(pos));
  }

  function memStateBox(kind, title, sub, btn) {
    const d = h('div', 'mem-empty' + (kind === 'error' ? ' error' : ''));
    if (kind === 'loading') d.append(h('span', 'spinner'));
    else d.append(icon(kind === 'error' ? 'alertCircle' : kind === 'search' ? 'search' : 'brain', 'me-ic'));
    d.append(h('div', 'me-title', title));
    if (sub) d.append(h('div', 'me-sub', sub));
    if (btn) d.append(btn);
    return d;
  }

  function renderMemory() {
    const list = byId('mem-list');
    list.replaceChildren();
    const q = memSearch.value.trim().toLowerCase();
    byId('tab-mem-count').textContent = mem.loaded && mem.count ? String(mem.count) : '';
    const countEl = byId('mem-count');
    countEl.textContent = '';
    if (!mem.loaded) {
      if (mem.error) {
        const b = h('button', 'btn small secondary', 'Nochmal versuchen');
        b.type = 'button';
        b.addEventListener('click', loadMemory);
        list.append(memStateBox('error', 'Das Gedächtnis konnte nicht geladen werden.', '', b));
      } else {
        list.append(memStateBox('loading', 'Lade das Gedächtnis …'));
      }
      return;
    }
    const n = kiName();
    const shown = q ? mem.facts.filter((f) => f.content.toLowerCase().includes(q) || f.category.toLowerCase().includes(q)) : mem.facts;
    if (q) countEl.textContent = shown.length + ' von ' + mem.count + (mem.count === 1 ? ' Eintrag' : ' Einträgen');
    else if (mem.facts.length < mem.count) countEl.textContent = 'die wichtigsten ' + mem.facts.length + ' von ' + mem.count;
    else countEl.textContent = mem.count === 1 ? '1 Eintrag' : mem.count + ' Einträge';
    if (!mem.facts.length) {
      list.append(memStateBox('empty', 'Noch nichts gemerkt',
        'Erzähl ' + n + ' etwas über dich – oder füge oben selbst etwas hinzu.'));
      return;
    }
    if (!shown.length) {
      list.append(memStateBox('search', 'Nichts gefunden', 'Kein Eintrag passt zu „' + memSearch.value.trim() + '“.'));
      return;
    }
    let fresh = null;
    for (const f of shown) {
      const row = factRow(f, q);
      if (memFlash && f.content === memFlash) { row.classList.add('fresh'); fresh = row; }
      list.append(row);
    }
    memFlash = '';
    if (fresh) requestAnimationFrame(() => fresh.scrollIntoView({ block: 'nearest', behavior: 'smooth' }));
  }

  function factRow(f, q) {
    const row = h('div', 'fact');
    row.dataset.id = String(f.id);
    const cat = h('span', 'fact-cat c' + catHue(f.category));
    cat.append(icon('tag'), h('span', null, f.category));
    const text = h('div', 'fact-text');
    appendHighlighted(text, f.content, q);
    const imp = h('span', 'fact-imp');
    imp.title = 'Wichtigkeit ' + f.importance + ' von 5';
    imp.setAttribute('role', 'img');
    imp.setAttribute('aria-label', imp.title);
    for (let i = 1; i <= 5; i++) imp.append(h('i', i <= f.importance ? 'on' : null));
    const del = h('button', 'fact-del');
    del.type = 'button';
    del.title = 'Vergessen';
    del.setAttribute('aria-label', 'Vergessen: ' + f.content.slice(0, 80));
    del.append(icon('trash'), h('span', 'fact-del-text', 'Wirklich?'));
    del.addEventListener('click', () => onForget(f, row, del));
    row.append(cat, text, imp, del);
    return row;
  }

  function memConfirmReset() {
    if (!memConfirm) return;
    clearTimeout(memConfirm.timer);
    const d = memConfirm.del;
    d.classList.remove('confirm');
    d.title = 'Vergessen';
    d.setAttribute('aria-label', memConfirm.label);
    memConfirm = null;
  }

  function onForget(f, row, del) {
    if (memConfirm && memConfirm.del === del) { forget(f, row); return; }
    memConfirmReset();
    memConfirm = { del, label: del.getAttribute('aria-label'), timer: setTimeout(memConfirmReset, 4000) };
    del.classList.add('confirm');
    del.title = 'Nochmal klicken zum Vergessen';
    del.setAttribute('aria-label', 'Wirklich vergessen? Nochmal drücken');
  }

  async function forget(f, row) {
    memConfirmReset();
    const rows = [...byId('mem-list').querySelectorAll('.fact')];
    const idx = rows.indexOf(row);
    row.classList.add('removing');
    const r = await post('/api/memory', { action: 'delete', id: f.id });
    if (Array.isArray(r.facts)) setFacts(r);
    else row.classList.remove('removing');
    if (!r.ok) { toast(r.error || 'Das hat nicht geklappt.', 'error'); return; }
    toast('Vergessen', 'ok', 1600);
    // Fokus auf den naechsten Eintrag (oder das Eingabefeld)
    const left = [...byId('mem-list').querySelectorAll('.fact-del')];
    const next = left[Math.min(idx, left.length - 1)];
    if (next) next.focus(); else memNew.focus();
  }

  function updateAddBtn() { memAddBtn.disabled = memAdding || !memNew.value.trim(); }
  memNew.addEventListener('input', updateAddBtn);
  memSearch.addEventListener('input', () => { memConfirmReset(); renderMemory(); });
  byId('mem-add').addEventListener('submit', async (e) => {
    e.preventDefault();
    const content = memNew.value.trim();
    if (!content || memAdding) return;
    memAdding = true;
    updateAddBtn();
    const r = await post('/api/memory', { action: 'add', content, category: memCat.value || 'notiz' });
    memAdding = false;
    if (r.ok) {
      memNew.value = '';
      memSearch.value = '';
      memFlash = content;
    } else {
      toast(r.error || 'Hinzufügen hat nicht geklappt.', 'error');
    }
    if (Array.isArray(r.facts)) setFacts(r);
    updateAddBtn();
    memNew.focus();
  });

  // ---------- Skills (eigene Regeln, fuer alle Gehirne oder nur eins) ----------
  async function loadSkills() {
    const gen = ++sk.gen;
    sk.loading = true;
    sk.error = false;
    if (!sk.loaded) renderSkills(); // beim Neuladen die alte Liste stehen lassen (kein Flackern)
    const d = await getJson('/api/skills');
    if (gen !== sk.gen) return;
    sk.loading = false;
    if (!d || !Array.isArray(d.skills)) { sk.error = !sk.loaded; renderSkills(); return; }
    setSkills(d);
  }

  function setSkills(d) {
    sk.skills = d.skills.filter((s) => s && typeof s === 'object' && str(s.name).trim()).map((s) => ({
      name: str(s.name), anweisung: str(s.anweisung), an: s.an !== false, provider: str(s.provider).toLowerCase(),
    }));
    if (Array.isArray(d.gehirne)) {
      sk.gehirne = d.gehirne.filter((g) => g && typeof g === 'object' && str(g.id))
        .map((g) => ({ id: str(g.id), name: str(g.name) || str(g.id) }));
    }
    sk.aktiv = str(d.aktiv);
    sk.loaded = true;
    sk.error = false;
    fillSkillProv();
    renderSkills();
  }

  function skillGehirn(id) {
    const g = sk.gehirne.find((x) => x.id === id);
    return g ? g.name : id;
  }

  function fillSkillProv() {
    const cur = skProv.value;
    skProv.replaceChildren();
    const alle = h('option', null, 'Für alle Gehirne');
    alle.value = '';
    skProv.append(alle);
    for (const g of sk.gehirne) {
      const o = h('option', null, 'Nur ' + g.name + (g.id === sk.aktiv ? ' (gerade aktiv)' : ''));
      o.value = g.id;
      skProv.append(o);
    }
    skProv.value = [...skProv.options].some((o) => o.value === cur) ? cur : '';
  }
  fillSkillProv();

  function renderSkills() {
    const list = byId('skill-list');
    list.replaceChildren();
    byId('tab-skill-count').textContent = sk.loaded && sk.skills.length ? String(sk.skills.length) : '';
    if (!sk.loaded) {
      if (sk.error) {
        const b = h('button', 'btn small secondary', 'Nochmal versuchen');
        b.type = 'button';
        b.addEventListener('click', loadSkills);
        list.append(memStateBox('error', 'Die Skills konnten nicht geladen werden.', '', b));
      } else {
        list.append(memStateBox('loading', 'Lade die Skills …'));
      }
      return;
    }
    if (!sk.skills.length) {
      list.append(memStateBox('empty', 'Noch keine Skills',
        'Leg oben einen an – z.B. „Kurz antworten“. ' + kiName() + ' kann sich auch selbst welche anlegen.'));
      return;
    }
    for (const s of sk.skills) list.append(skillRow(s));
  }

  function skillRow(s) {
    const row = h('div', 'fact skill' + (s.an ? '' : ' off'));
    const chip = h('span', 'fact-cat c' + (s.provider ? catHue(s.provider) : 0));
    chip.title = s.provider ? 'Gilt nur für ' + skillGehirn(s.provider) : 'Gilt für alle Gehirne';
    chip.append(icon(s.provider ? 'sparkles' : 'globe'), h('span', null, s.provider ? skillGehirn(s.provider) : 'Alle'));
    const text = h('div', 'fact-text');
    text.append(h('b', 'skill-name', s.name), h('span', 'skill-anw', s.anweisung));
    const tog = h('button', 'btn small ' + (s.an ? 'secondary' : 'ghost'), s.an ? 'An' : 'Aus');
    tog.type = 'button';
    tog.setAttribute('aria-pressed', s.an ? 'true' : 'false');
    tog.title = s.an ? 'Ausschalten' : 'Einschalten';
    tog.setAttribute('aria-label', (s.an ? 'Ausschalten: ' : 'Einschalten: ') + s.name);
    tog.addEventListener('click', () => toggleSkill(s, tog));
    const del = h('button', 'fact-del');
    del.type = 'button';
    del.title = 'Löschen';
    del.setAttribute('aria-label', 'Löschen: ' + s.name);
    del.append(icon('trash'), h('span', 'fact-del-text', 'Wirklich?'));
    del.addEventListener('click', () => onDelSkill(s, row, del));
    row.append(chip, text, tog, del);
    return row;
  }

  async function toggleSkill(s, tog) {
    skConfirmReset();
    tog.disabled = true;
    const r = await post('/api/skills', { action: 'toggle', name: s.name, an: !s.an });
    if (Array.isArray(r.skills)) setSkills(r); else tog.disabled = false;
    if (!r.ok) { toast(r.message || r.error || 'Das hat nicht geklappt.', 'error'); return; }
    toast(s.an ? 'Skill ausgeschaltet' : 'Skill eingeschaltet', 'ok', 1600);
    const again = [...byId('skill-list').querySelectorAll('.fact.skill')].find((x) => {
      const n = x.querySelector('.skill-name');
      return n && n.textContent === s.name;
    });
    const btn = again && again.querySelector('button[aria-pressed]');
    if (btn) btn.focus();
  }

  function skConfirmReset() {
    if (!skConfirm) return;
    clearTimeout(skConfirm.timer);
    const d = skConfirm.del;
    d.classList.remove('confirm');
    d.title = 'Löschen';
    d.setAttribute('aria-label', skConfirm.label);
    skConfirm = null;
  }

  function onDelSkill(s, row, del) {
    if (skConfirm && skConfirm.del === del) { delSkill(s, row); return; }
    skConfirmReset();
    skConfirm = { del, label: del.getAttribute('aria-label'), timer: setTimeout(skConfirmReset, 4000) };
    del.classList.add('confirm');
    del.title = 'Nochmal klicken zum Löschen';
    del.setAttribute('aria-label', 'Wirklich löschen? Nochmal drücken');
  }

  async function delSkill(s, row) {
    skConfirmReset();
    row.classList.add('removing');
    const r = await post('/api/skills', { action: 'remove', name: s.name });
    if (Array.isArray(r.skills)) setSkills(r); else row.classList.remove('removing');
    if (!r.ok) { toast(r.message || r.error || 'Das hat nicht geklappt.', 'error'); return; }
    toast('Skill gelöscht', 'ok', 1600);
    skName.focus();
  }

  function updateSkillAdd() {
    skAddBtn.disabled = sk.adding || !skName.value.trim() || !skText.value.trim();
  }
  skName.addEventListener('input', updateSkillAdd);
  skText.addEventListener('input', updateSkillAdd);
  byId('skill-add').addEventListener('submit', async (e) => {
    e.preventDefault();
    const name = skName.value.trim();
    const anweisung = skText.value.trim();
    if (!name || !anweisung || sk.adding) return;
    const ersetzt = sk.skills.some((x) => x.name.toLowerCase() === name.toLowerCase());
    sk.adding = true;
    updateSkillAdd();
    const r = await post('/api/skills', { action: 'add', name, anweisung, provider: skProv.value || '' });
    sk.adding = false;
    if (r.ok) {
      skName.value = '';
      skText.value = '';
      toast((ersetzt ? 'Skill „' + name + '“ aktualisiert' : 'Skill gespeichert') + ' – gilt ab dem nächsten Gespräch',
        'ok', 2800);
    } else {
      toast(r.message || r.error || 'Speichern hat nicht geklappt.', 'error');
    }
    if (Array.isArray(r.skills)) setSkills(r);
    updateSkillAdd();
    skName.focus();
  });
  byId('sb-skills').addEventListener('click', () => openProfile('skills'));

  // ---------- Reiter "Aufträge" (Auftragsliste mit Strichliste, 17.12.2026) ----------
  const auf = { daten: null, loading: false, gen: 0, offen: '' };
  const AUF_SYMBOL = { offen: '⬜', in_arbeit: '🔄', erledigt: '✅', geplant: '🗓️', gestrichen: '❌' };
  const AUF_STATUS = { offen: 'offen', in_arbeit: 'in Arbeit', erledigt: 'erledigt', gestrichen: 'gestrichen' };
  async function loadAuftraege() {
    const gen = ++auf.gen;
    auf.loading = true;
    if (!auf.daten) renderAuftraege();
    const d = await getJson('/api/auftraege');
    if (gen !== auf.gen) return;
    auf.loading = false;
    if (d && d.ok) auf.daten = d;
    renderAuftraege();
  }
  async function aufTun(body) {
    let r = null;
    try { r = await post('/api/auftraege', body); } catch (e) { r = null; }
    if (r && r.ok) { auf.daten = r; renderAuftraege(); return true; }
    toast((r && r.error) || 'Das ging nicht.', 'error');
    return false;
  }
  function aufZaehlerZeigen(z) {
    const n = z && z.auftraege ? String(z.auftraege) : '';
    byId('tab-auf-count').textContent = n;
    const sb = byId('sb-auf-count');
    if (sb) sb.textContent = n;
  }
  function aufPunkt(a, p) {
    const li = h('li', 'auf-punkt ap-' + p.status);
    const haken = h('button', 'auf-haken', AUF_SYMBOL[p.status] || '⬜');
    haken.type = 'button';
    haken.disabled = p.status === 'gestrichen';
    haken.title = p.status === 'erledigt' ? 'Wieder öffnen' : 'Abhaken';
    haken.setAttribute('aria-label', haken.title + ': ' + p.text);
    haken.addEventListener('click', () => aufTun({ aktion: p.status === 'erledigt' ? 'punkt_oeffnen' : 'abhaken', auftrag: a.id, punkt: p.id }));
    li.append(haken, h('span', 'auf-ptext', p.text));
    if (p.status === 'gestrichen') {
      li.append(h('span', 'auf-grund', (p.gestrichen_von === 'mensch' ? 'von dir gestrichen' : 'von ' + kiName() + ' gestrichen') + (p.grund ? ': ' + p.grund : '')));
    } else {
      const x = h('button', 'auf-x', '✕');
      x.type = 'button';
      x.title = 'Streichen – ' + kiName() + ' merkt sich das';
      x.setAttribute('aria-label', 'Streichen: ' + p.text);
      x.addEventListener('click', () => { auf.offen = auf.offen === p.id ? '' : p.id; renderAuftraege(); });
      li.append(x);
    }
    if (auf.offen === p.id) {
      const zeile = h('div', 'auf-streich');
      const grund = h('input', 'input');
      grund.placeholder = 'Grund (optional), z. B. „unnötig“';
      grund.maxLength = 200;
      const ok = h('button', 'btn small danger', 'Streichen');
      ok.type = 'button';
      ok.addEventListener('click', async () => { if (await aufTun({ aktion: 'punkt_streichen', auftrag: a.id, punkt: p.id, grund: grund.value })) auf.offen = ''; renderAuftraege(); });
      zeile.append(grund, ok);
      li.append(zeile);
      setTimeout(() => grund.focus(), 0);
    }
    return li;
  }
  function renderAuftraege() {
    const list = byId('auf-list');
    list.replaceChildren();
    const d = auf.daten;
    if (!d) {
      list.append(memStateBox(auf.loading ? 'loading' : 'error', auf.loading ? 'Lade die Aufträge …' : 'Die Aufträge konnten nicht geladen werden.'));
      return;
    }
    aufZaehlerZeigen(d.zaehler);
    byId('auf-aus').hidden = d.an !== false;
    byId('auf-an').checked = d.an !== false;
    byId('auf-zw').value = d.zwischenstaende || 'aus';
    const z = d.zaehler || {};
    byId('auf-info').textContent = (z.auftraege ? z.auftraege + ' offen · ' + (z.punkte || 0) + ' Punkte zu tun' : 'nichts offen')
      + (Number(d.erinnern_alle) ? ' · ruft sich alle ' + d.erinnern_alle + ' Nachrichten in Erinnerung' : '');
    if (!d.auftraege.length) {
      list.append(memStateBox('empty', 'Keine Aufträge', 'Gib ' + kiName() + ' einen größeren Auftrag – sie legt die Strichliste selbst an. Oder lege oben eine eigene Liste an.'));
      return;
    }
    for (const a of d.auftraege) {
      const karte = h('div', 'auf-card auf-' + a.status);
      const kopf = h('div', 'auf-kopf');
      const fertig = a.punkte.filter((p) => p.status === 'erledigt').length;
      const zaehlbar = a.punkte.filter((p) => p.status !== 'gestrichen').length;
      kopf.append(h('span', 'auf-titel', a.titel), h('span', 'auf-chip', (AUF_STATUS[a.status] || a.status) + (zaehlbar ? ' · ' + fertig + '/' + zaehlbar : '')));
      karte.append(kopf);
      if (zaehlbar) {
        const balken = h('div', 'auf-balken');
        const fuell = h('span');
        fuell.style.width = Math.round(100 * fertig / zaehlbar) + '%';
        balken.append(fuell);
        karte.append(balken);
      }
      if (a.punkte.length) {
        const ul = h('ul', 'auf-punkte');
        for (const p of a.punkte) ul.append(aufPunkt(a, p));
        karte.append(ul);
      }
      if (a.staende && a.staende.length) karte.append(h('div', 'auf-stand', '📝 ' + a.staende[a.staende.length - 1].text));
      if (a.status === 'gestrichen' && a.grund) karte.append(h('div', 'auf-grund', 'gestrichen: ' + a.grund));
      const fuss = h('div', 'auf-aktionen');
      if (a.status === 'offen' || a.status === 'in_arbeit') {
        const neu = h('input', 'input auf-dazu');
        neu.placeholder = 'Punkt dazu …';
        neu.maxLength = 500;
        neu.addEventListener('keydown', async (e) => { if (e.key === 'Enter' && neu.value.trim()) { e.preventDefault(); await aufTun({ aktion: 'punkt_dazu', auftrag: a.id, text: neu.value.trim() }); } });
        const ok = h('button', 'btn small secondary', 'Erledigt');
        ok.type = 'button';
        ok.addEventListener('click', () => aufTun({ aktion: 'erledigt', auftrag: a.id }));
        const weg = h('button', 'btn small secondary', 'Streichen');
        weg.type = 'button';
        weg.addEventListener('click', () => aufTun({ aktion: 'streichen', auftrag: a.id }));
        fuss.append(neu, ok, weg);
      } else {
        const auf2 = h('button', 'btn small secondary', 'Wieder öffnen');
        auf2.type = 'button';
        auf2.addEventListener('click', () => aufTun({ aktion: 'oeffnen', auftrag: a.id }));
        const del = h('button', 'btn small secondary', 'Löschen');
        del.type = 'button';
        del.addEventListener('click', () => aufTun({ aktion: 'loeschen', auftrag: a.id }));
        fuss.append(auf2, del);
      }
      karte.append(fuss);
      list.append(karte);
    }
  }
  byId('auf-neu').addEventListener('submit', async (e) => {
    e.preventDefault();
    const titel = byId('auf-neu-titel').value.trim();
    if (!titel) { byId('auf-neu-titel').focus(); return; }
    const punkte = byId('auf-neu-punkte').value.split('\n').map((x) => x.trim()).filter(Boolean);
    if (await aufTun({ aktion: 'anlegen', titel, punkte })) { byId('auf-neu-titel').value = ''; byId('auf-neu-punkte').value = ''; }
  });
  byId('auf-aufraeumen').addEventListener('click', () => aufTun({ aktion: 'aufraeumen' }));
  byId('auf-an').addEventListener('change', async (e) => {
    await post('/api/einstellungen', { section: 'conversation', key: 'auftragsliste', wert: e.target.checked });
    loadAuftraege();
  });
  byId('auf-zw').addEventListener('change', async (e) => {
    const r = await post('/api/einstellungen', { section: 'conversation', key: 'zwischenstaende', wert: e.target.value });
    if (r && r.ok) toast(e.target.value === 'aus' ? 'Zwischenstände aus.' : 'Zwischenstände an.', 'ok');
    loadAuftraege();
  });
  byId('sb-auftraege').addEventListener('click', () => openProfile('auftraege'));
  window.NovaAuftraege = { live() { loadAuftraege(); } };
  setTimeout(loadAuftraege, 1500); // Zähler in der Seitenleiste

  // =====================================================================
  // Aussehen, das Nova anpasst (/api/appearance, /custom.css)
  // Alle Werte werden hier geprueft und selbst formatiert – vom Server kommt
  // nie fertiges CSS in ein <style>; eigenes CSS kommt nur als Datei /custom.css.
  // =====================================================================
  const look = { greeting: '', examples: [], gen: 0, cssGen: 0, cssLoaded: 0 };
  const lookStyle = document.createElement('style');
  lookStyle.id = 'appearance-vars';
  byId('custom-css').before(lookStyle);
  const sugBox = byId('suggestions');
  const defaultSugs = [...sugBox.children];
  const RADII = { eckig: '4px', normal: '12px', rund: '20px' };
  const DENSITY = { kompakt: '.8', normal: '1', luftig: '1.25' };

  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  function hexRgb(hex) {
    let s = hex.slice(1);
    if (s.length === 3) s = s.split('').map((c) => c + c).join('');
    const n = parseInt(s, 16);
    return [(n >> 16) & 255, (n >> 8) & 255, n & 255];
  }
  function rgbHsl([r, g, b]) {
    r /= 255; g /= 255; b /= 255;
    const max = Math.max(r, g, b);
    const min = Math.min(r, g, b);
    const l = (max + min) / 2;
    let hh = 0;
    let s = 0;
    if (max !== min) {
      const d = max - min;
      s = l > 0.5 ? d / (2 - max - min) : d / (max + min);
      if (max === r) hh = (g - b) / d + (g < b ? 6 : 0);
      else if (max === g) hh = (b - r) / d + 2;
      else hh = (r - g) / d + 4;
      hh *= 60;
    }
    return [hh, s, l];
  }
  function hslRgb(hh, s, l) {
    hh = ((hh % 360) + 360) % 360;
    const c = (1 - Math.abs(2 * l - 1)) * s;
    const x = c * (1 - Math.abs(((hh / 60) % 2) - 1));
    const m = l - c / 2;
    const [r, g, b] = hh < 60 ? [c, x, 0] : hh < 120 ? [x, c, 0] : hh < 180 ? [0, c, x]
      : hh < 240 ? [0, x, c] : hh < 300 ? [x, 0, c] : [c, 0, x];
    return [Math.round((r + m) * 255), Math.round((g + m) * 255), Math.round((b + m) * 255)];
  }
  function lum(rgb) {
    const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; };
    return 0.2126 * f(rgb[0]) + 0.7152 * f(rgb[1]) + 0.0722 * f(rgb[2]);
  }
  function contrast(a, b) {
    const x = lum(a);
    const y = lum(b);
    return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05);
  }
  /** Helligkeit schrittweise aendern, bis der Kontrast zum Hintergrund reicht. */
  function withContrast(hh, s, l, bg, min, dir) {
    let rgb = hslRgb(hh, s, l);
    for (let i = 0; i < 40 && contrast(rgb, bg) < min; i++) {
      l = clamp(l + dir * 0.02, 0, 1);
      rgb = hslRgb(hh, s, l);
    }
    return rgb;
  }
  const rgbCss = (c, a) => (a == null ? 'rgb(' + c.join(', ') + ')' : 'rgba(' + c.join(', ') + ', ' + a + ')');
  const onColor = (bg) => (contrast(bg, [255, 255, 255]) >= 2.9 ? '#ffffff' : '#0b0d12');

  function accentVars(hex) {
    const base = hexRgb(hex);
    const [hh, s, l] = rgbHsl(base);
    const white = [255, 255, 255];
    const darkBg = [24, 27, 33];
    const v = (o) => Object.entries(o).map(([k, val]) => '--' + k + ':' + val + ';').join('');
    const hover = hslRgb(hh, s, clamp(l - 0.07, 0, 1));
    const gradB = hslRgb(hh + 34, s, l);
    const light = v({
      accent: rgbCss(base), 'accent-hover': rgbCss(hover),
      'accent-soft': 'color-mix(in srgb, ' + rgbCss(base) + ' 11%, #fff)',
      'accent-text': rgbCss(withContrast(hh, s, l, white, 4.6, -1)),
      'on-accent': onColor(base), 'user-bg': rgbCss(base), 'user-text': onColor(base),
      'grad-a': rgbCss(base), 'grad-b': rgbCss(gradB),
    });
    const accD = withContrast(hh, s, l, darkBg, 3.2, 1);
    const [, , lD] = rgbHsl(accD);
    const dark = v({
      accent: rgbCss(accD), 'accent-hover': rgbCss(hslRgb(hh, s, clamp(lD + 0.06, 0, 1))),
      'accent-soft': rgbCss(accD, 0.18),
      'accent-text': rgbCss(withContrast(hh, s, Math.max(l, 0.62), darkBg, 6, 1)),
      'on-accent': onColor(accD), 'user-bg': rgbCss(base), 'user-text': onColor(base),
      'grad-a': rgbCss(base), 'grad-b': rgbCss(gradB),
    });
    return { light, dark };
  }

  function applyAppearance(s) {
    s = s && typeof s === 'object' && !Array.isArray(s) ? s : {};
    const hex = typeof s.akzentfarbe === 'string' && /^#(?:[0-9a-f]{3}){1,2}$/i.test(s.akzentfarbe.trim())
      ? s.akzentfarbe.trim() : '';
    const size = Number(s.schriftgroesse);
    const scale = Number.isFinite(size) && size > 0 ? clamp(Math.round(size), 80, 140) / 100 : 1;
    const radius = pick(RADII, String(s.ecken || '')) || '';
    const dens = pick(DENSITY, String(s.dichte || '')) || '';
    let root = '';
    if (scale !== 1) root += '--font-scale:' + scale + ';';
    if (radius) root += '--radius:' + radius + ';';
    if (dens) root += '--density:' + dens + ';';
    let css = '';
    let dark = '';
    if (hex) {
      const a = accentVars(hex);
      root += a.light;
      dark = a.dark;
    }
    if (root) css += ':root{' + root + '}';
    if (dark) {
      css += '@media (prefers-color-scheme: dark){:root:where(:not([data-theme="light"])){' + dark + '}}' +
        ':root:where([data-theme="dark"]){' + dark + '}';
    }
    lookStyle.textContent = css;
    // Stil, den Nova gesetzt hat: beim ersten Laden nur, wenn du selbst noch keinen gewaehlt hast -
    // danach jedes Mal, wenn Nova ihn aendert ("mach dich cooler" -> neon)
    if (typeof s.stil === 'string' && STILE.includes(s.stil) && s.stil !== look.serverStil) {
      let eigener = null;
      try { eigener = localStorage.getItem('ki-stil'); } catch (_) { /* egal */ }
      if (look.serverStil !== undefined || !eigener) applyStil(s.stil);
      look.serverStil = s.stil;
    } else if (look.serverStil === undefined) look.serverStil = typeof s.stil === 'string' ? s.stil : null;
    look.greeting = typeof s.begruessung === 'string' ? s.begruessung.trim().slice(0, 300) : '';
    look.examples = (Array.isArray(s.beispiele) ? s.beispiele : [])
      .map((x) => (typeof x === 'string' || typeof x === 'number' ? String(x).trim().slice(0, 160) : ''))
      .filter(Boolean).slice(0, 6);
    renderGreeting();
    renderSuggestions();
    setFavicon(initial());
    // Novas Sphaere: Art, Farbe, Bewegung (unbekannte Werte -> Standard)
    const orbHex = typeof s.sphaere_farbe === 'string' && /^#(?:[0-9a-f]{3}){1,2}$/i.test(s.sphaere_farbe.trim())
      ? s.sphaere_farbe.trim() : '';
    const bewegung = ['ruhig', 'normal', 'lebhaft'].includes(s.bewegung) ? s.bewegung : 'normal';
    // Kleine Sphaeren neben den Nachrichten bleiben Sphaere/Buchstabe; die reichen Avatar-Arten
    // (Gesicht, Figur, eigenes Bild) zeigt der Begleiter (avatar.js), nicht die Mini-Sphaeren.
    sphere.setLook({
      mode: s.avatar === 'buchstabe' ? 'buchstabe' : 'sphaere',
      color: orbHex,
      motion: bewegung,
    });
    // Novas Begleiter (Avatar): Art, eigenes Bild, Bewegung, Mimik an/aus, Animationen an/aus.
    const avMode = ['gesicht', 'figur', 'bild'].includes(s.avatar) ? s.avatar
      : (s.avatar === 'buchstabe' ? 'buchstabe' : 'sphaere');
    const hatBild = s.avatar_bild && typeof s.avatar_bild === 'object' && s.avatar_bild.datei;
    avLook = {
      mode: avMode,
      bildUrl: hatBild ? ('/api/avatar/bild?t=' + encodeURIComponent(TOKEN) + '&v=' + Date.now()) : '',
      motion: bewegung,
      gefuehle: s.gefuehle !== 'aus',
      animationen: s.animationen !== 'aus',
    };
    if (window.NovaAvatar) { NovaAvatar.setLook(avLook); NovaAvatar.refresh(); }
    refreshBegleiter();
    syncHero();
  }

  // ---------- Novas Begleiter (Avatar) ein-/ausblenden und am richtigen Platz halten ----------
  let avLook = { mode: 'sphaere', bildUrl: '', motion: 'normal', gefuehle: true, animationen: true };
  const RICH_AV = new Set(['gesicht', 'figur', 'bild']);
  /** Reicher Avatar aktiv? Dann im Leerzustand im Hero, sonst gedockt unten rechts im Chat. */
  function refreshBegleiter() {
    if (!window.NovaAvatar) return;
    const rich = RICH_AV.has(avLook.mode) && NovaAvatar.istAktiv();
    document.documentElement.classList.toggle('av-rich', rich);
    const beg = byId('begleiter');
    if (!rich) {
      NovaAvatar.mount(null);
      if (beg) beg.hidden = true;
      return;
    }
    const leer = !emptyEl.hidden;    // Leerzustand sichtbar -> Avatar gross im Hero
    const hero = byId('hero');
    const ziel = leer && hero ? hero.querySelector('.hero-av') : byId('begleiter-buehne');
    NovaAvatar.mount(ziel);
    if (beg) beg.hidden = leer;
  }

  function renderGreeting() {
    const t = byId('empty-title');
    const g = look.greeting;
    t.textContent = g || 'Hallo! Ich bin ' + kiName() + '.';
    t.classList.toggle('long', g.length > 48);
  }

  let sugKey = '';
  function renderSuggestions() {
    const ex = look.examples;
    const key = ex.join('\u0001');
    if (key === sugKey) return;
    sugKey = key;
    if (!ex.length) { sugBox.replaceChildren(...defaultSugs); return; }
    const ICS = ['sparkles', 'book', 'globe', 'pen', 'compass', 'brain'];
    sugBox.replaceChildren(...ex.map((text, k) => {
      const b = h('button', 'suggestion custom');
      b.type = 'button';
      const tx = h('span', 'sg-text');
      tx.append(h('span', 'sg-title', text));
      b.append(icon(ICS[k % ICS.length]), tx);
      b.addEventListener('click', () => send(text));
      return b;
    }));
  }

  /** Eigenes CSS neu laden – erst nach dem Laden das alte entfernen (kein Flackern). */
  function reloadCustomCss() {
    const gen = ++look.cssGen;
    const link = document.createElement('link');
    link.rel = 'stylesheet';
    link.className = 'custom-css';
    link.href = '/custom.css?v=' + Date.now() + '&t=' + encodeURIComponent(TOKEN);   // nur mit Schlüssel
    const done = () => {
      if (gen < look.cssLoaded) { link.remove(); return; } // ein neueres ist schon da
      look.cssLoaded = gen;
      for (const old of document.querySelectorAll('link#custom-css, link.custom-css')) if (old !== link) old.remove();
      link.id = 'custom-css';
      sphere.refresh();
    };
    link.addEventListener('load', done);
    link.addEventListener('error', done);
    const last = [...document.querySelectorAll('link#custom-css, link.custom-css')].pop();
    if (last) last.after(link); else document.head.append(link);
  }

  // Fenster-Glas (Windows 11, Mica/Acryl): nur im echten App-Fenster (pywebview stellt window.pywebview
  // bereit). Die Seite wird erst durchsichtig, wenn das Fenster das Glas wirklich hat – sonst bliebe ein
  // schwarzes Fenster. 'aus' nimmt zuerst die Durchsichtigkeit der Seite weg, dann das Glas.
  const glas = { aktiv: false, art: 'aus' };
  function imAppFenster() { return !!window.pywebview; }
  function istDunkel() {
    const t = document.documentElement.dataset.theme;
    if (t === 'dark') return true;
    if (t === 'light') return false;
    return !!(window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches);
  }
  function seitenGrund() {
    const v = getComputedStyle(document.documentElement).getPropertyValue('--bg').trim();
    if (/^#[0-9a-f]{6}$/i.test(v)) return v;
    const m = v.match(/^rgba?\(\s*(\d+)[,\s]+(\d+)[,\s]+(\d+)/i);
    return m ? '#' + [m[1], m[2], m[3]].map((x) => Math.min(255, Number(x)).toString(16).padStart(2, '0')).join('') : '';
  }
  function glasAnzeigen(art, aktiv) {
    glas.aktiv = !!aktiv;
    glas.art = art || 'aus';
    if (glas.aktiv) document.documentElement.dataset.fensterglas = glas.art;
    else delete document.documentElement.dataset.fensterglas;
  }
  /** art = 'aus' | 'mica' | 'acryl' setzt und speichert; ohne art: gespeicherte Art (neu) anwenden. */
  async function fensterGlas(art) {
    if (!imAppFenster()) return null;
    if (art === 'aus') glasAnzeigen('aus', false);
    const daten = art ? { aktion: 'setzen', art } : { aktion: 'sync', war_aktiv: glas.aktiv };
    daten.dunkel = istDunkel();
    daten.grund = seitenGrund();
    const r = await post('/api/fensterglas', daten);
    if (r && r.ok) glasAnzeigen(r.art, r.aktiv);
    return r;
  }
  window.addEventListener('pywebviewready', () => { fensterGlas(); });
  if (window.matchMedia) {
    window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => { if (glas.aktiv) fensterGlas(); });
  }

  async function loadAppearance(reloadCss) {
    const gen = ++look.gen;
    if (reloadCss) reloadCustomCss();
    const d = await getJson('/api/appearance');
    if (gen !== look.gen || !d || typeof d !== 'object') return;
    applyAppearance(d.settings);
    const vm = d.thema_modus === 'dunkel' ? 'dark' : d.thema_modus === 'hell' ? 'light' : '';
    if (vm !== vorlageModus) { vorlageModus = vm; applyTheme(theme); }
  }

  // =====================================================================
  // Bestaetigung (eigener Dialog, z.B. "Stuetzraeder abnehmen?")
  // =====================================================================
  let confirmState = null;
  // So lange nach dem Oeffnen zaehlen Maus-Klicks im Dialog nicht: sonst rutscht der zweite
  // Klick eines Doppelklicks durch (z.B. "Abnehmen" -> gleich auf "Stuetzraeder abnehmen").
  const CONFIRM_GUARD_MS = 500;
  function confirmDialog(opts) {
    if (confirmState) closeConfirm(false);
    return new Promise((resolve) => {
      confirmState = {
        resolve, back: document.activeElement, raw: !!opts.raw, kind: opts.kind || '', at: performance.now(),
      };
      byId('cdialog').className = 'dialog cdialog ' + (opts.cls || 'risk-none');
      byId('cd-icon').replaceChildren(icon(opts.icon || 'alert'));
      byId('cd-title').textContent = opts.title || '';
      byId('cd-risk').textContent = opts.risk || '';
      byId('cd-text').replaceChildren(opts.body || '');
      byId('cd-ok').textContent = opts.ok || 'OK';
      byId('cd-ok').hidden = opts.ok === null; // Auswahl: die Knoepfe stehen im Text
      byId('cd-cancel').textContent = opts.cancel || 'Abbrechen';
      cmodal.hidden = false;
      updateInert();
      byId('cd-cancel').focus(); // sicherer Standard
    });
  }
  function closeConfirm(result) {
    if (!confirmState) return;
    const st = confirmState;
    confirmState = null;
    cmodal.hidden = true;
    updateInert();
    const back = st.back;
    // Rueckfrage kam, waehrend dieser Dialog offen war: nach ihr nicht auf den (versteckten) Dialog zurueck
    if (askFocusBack && cmodal.contains(askFocusBack)) askFocusBack = back;
    if (back && back !== document.body && document.contains(back) && !back.closest('[inert]')) back.focus();
    else if (!modal.hidden) dialog.focus(); // offene Rueckfrage liegt jetzt oben
    else if (!lbEl.hidden) lbEl.focus();
    else if (!fmodal.hidden) fdialog.focus();
    else if (jv.open) jvEl.focus();
    else if (!smodal.hidden) sdialog.focus();
    else if (!pmodal.hidden) panel.focus();
    else focusInput();
    st.resolve(st.raw ? result : !!result);
  }
  /** Maus-Klick zu kurz nach dem Oeffnen oder Teil eines Doppelklicks? (Tastatur zaehlt immer: detail 0) */
  function confirmTooSoon(e) {
    if (!confirmState || !e || !e.detail) return false;
    return e.detail > 1 || performance.now() - confirmState.at < CONFIRM_GUARD_MS;
  }
  byId('cd-ok').addEventListener('click', (e) => { if (!confirmTooSoon(e)) closeConfirm(true); });
  byId('cd-cancel').addEventListener('click', (e) => { if (!confirmTooSoon(e)) closeConfirm(false); });
  cmodal.addEventListener('mousedown', (e) => {
    if (e.target !== cmodal) return;
    e.preventDefault(); // Fokus bleibt im Dialog (auch beim ignorierten zweiten Klick eines Doppelklicks)
    if (!confirmTooSoon(e)) closeConfirm(false);
  });
  function confirmKey(e) {
    if (e.key === 'Escape') { e.preventDefault(); closeConfirm(false); return; }
    if (e.key === 'F2') { e.preventDefault(); return; }
    if (e.key === 'Tab') trapTab(e, byId('cdialog'));
  }

  function wheelsWarning() {
    const n = kiName();
    const body = document.createDocumentFragment();
    const p = h('p');
    p.append('Ohne Stützräder darf ' + n + ' am ', h('b', null, 'GANZEN PC'),
      ' Dateien ändern und löschen, Programme starten, Maus und Tastatur steuern – ohne zu fragen.');
    const caps = h('ul', 'cd-caps');
    for (const [ic, t] of [['trash', 'Dateien ändern und löschen'], ['terminal', 'Programme starten'],
      ['mouse', 'Maus und Tastatur steuern']]) {
      const li = h('li');
      li.append(icon(ic), h('span', null, t));
      caps.append(li);
    }
    const note = h('p', 'cd-note');
    note.append(icon('power'), h('span', null, 'Automatische Starts fragt sie trotzdem.'));
    body.append(p, caps, note);
    return confirmDialog({
      cls: 'risk-wheels', icon: 'shieldOff', title: 'Stützräder abnehmen?', risk: 'Voller Zugriff auf deinen PC',
      body, ok: 'Stützräder abnehmen', cancel: 'Abbrechen', kind: 'wheels-off',
    });
  }

  function vollzugriffWarning() {
    const n = kiName();
    const body = document.createDocumentFragment();
    const p = h('p');
    p.append('Vollzugriff ist die stärkste Stufe: ', h('b', null, n + ' darf dann wirklich ALLES'),
      ' ohne Rückfrage – auch sonst gesperrte Befehle und automatische Starts.');
    const caps = h('ul', 'cd-caps');
    for (const [ic, t] of [['trash', 'Ganze Ordner oder Laufwerke löschen'],
      ['terminal', 'Jeden Befehl ausführen (auch gesperrte)'],
      ['power', 'Automatische Starts einrichten – ohne zu fragen']]) {
      const li = h('li');
      li.append(icon(ic), h('span', null, t));
      caps.append(li);
    }
    const haftung = h('p', 'cd-note');
    haftung.append(icon('shieldOff'), h('span', null, 'Du trägst das Risiko: für Schäden wird keine '
      + 'Haftung übernommen. Löschen bleibt über Papierkorb/Journal wiederherstellbar.'));
    const note = h('p', 'cd-note');
    note.append(icon('shield'), h('span', null, 'Wenn du weg bist (AFK), bleibt ' + n + ' trotzdem vorsichtig.'));
    body.append(p, caps, haftung, note);
    return confirmDialog({
      cls: 'risk-wheels', icon: 'shieldOff', title: 'Vollzugriff geben?', risk: 'Wirklich alles, ohne Netz',
      body, ok: 'Vollzugriff geben', cancel: 'Abbrechen', kind: 'vollzugriff-on',
    });
  }

  /** Liste "Gerade gilt" der Auswahl fuellen (nur neu bauen, wenn sich etwas geaendert hat). */
  function wheelsFacts(facts) {
    const n = kiName();
    const s = state;
    const key = [!!s.auto_confirm, !!s.full_access, !!s.safe_mode, n].join('|');
    if (facts.dataset.key === key) return;
    facts.dataset.key = key;
    facts.replaceChildren();
    for (const [good, ic, k, v] of [
      [!s.auto_confirm, s.auto_confirm ? 'zap' : 'checkCircle', 'Rückfragen', s.auto_confirm ? n + ' fragt nicht nach' : n + ' fragt nach'],
      [!s.full_access, s.full_access ? 'monitor' : 'folder', 'Zugriff', s.full_access ? 'ganzer PC' : 'nur Arbeitsordner'],
      [!!s.safe_mode, s.safe_mode ? 'shield' : 'shieldOff', 'Sicherer Modus', s.safe_mode ? 'an' : 'aus'],
    ]) {
      const li = h('li', good ? 'good' : 'bad');
      const t = h('span', 'cdf-text');
      t.append(h('span', 'cdf-k', k), h('span', 'cdf-v', v));
      li.append(icon(ic), t);
      facts.append(li);
    }
  }

  /** Neuer Stand vom Server, waehrend Auswahl oder Warnung offen sind (z.B. im anderen Fenster umgestellt). */
  function syncWheelsDialog(w) {
    const kind = confirmState ? confirmState.kind : '';
    if (kind !== 'wheels-choice' && kind !== 'wheels-off') return;
    if (kind === 'wheels-choice' && w === 'teilweise') {
      const facts = byId('cd-text').querySelector('.cd-facts');
      if (facts) wheelsFacts(facts);
      return;
    }
    // Warnung: gilt weiter, solange noch etwas abzunehmen ist ("an" oder "teilweise")
    if (kind === 'wheels-off' && (w === 'an' || w === 'teilweise')) return;
    closeConfirm(false);
    if (w === 'an') toast('Die Stützräder wurden inzwischen angelegt.', 'info');
    else if (w === 'aus') toast('Die Stützräder wurden inzwischen abgenommen.', 'info');
  }

  /** Stuetzraeder "teilweise": was gerade gilt – anlegen, abnehmen oder abbrechen. Ergebnis 'an' | 'aus' | false. */
  function wheelsChoice() {
    const body = document.createDocumentFragment();
    body.append(h('p', null, 'Ein Teil des Schutzes ist an, ein Teil aus. Gerade gilt:'));
    const facts = h('ul', 'cd-facts');
    wheelsFacts(facts);
    const ask = h('p', 'cd-ask', 'Was möchtest du?');
    const choices = h('div', 'cd-choices');
    for (const [cls, ic, title, sub, val] of [
      ['safe', 'shield', 'Anlegen – sicher', 'fragt vor Änderungen, nur Arbeitsordner, sicherer Modus an', 'an'],
      ['free', 'shieldOff', 'Abnehmen – volle Rechte', 'ganzer PC, ohne Rückfrage – vorher kommt eine Warnung', 'aus'],
    ]) {
      const b = h('button', 'cd-choice ' + cls);
      b.type = 'button';
      const t = h('span', 'cdc-text');
      t.append(h('span', 'cdc-title', title), h('span', 'cdc-sub', sub));
      b.append(icon(ic, 'cdc-ic'), t, icon('chevronRight', 'cdc-chev'));
      b.addEventListener('click', (e) => { if (!confirmTooSoon(e)) closeConfirm(val); });
      choices.append(b);
    }
    body.append(facts, ask, choices);
    return confirmDialog({
      cls: 'risk-moderate wheels-choice', icon: 'shield', title: 'Stützräder: teilweise', risk: 'Gemischte Einstellung',
      body, ok: null, cancel: 'Abbrechen', raw: true, kind: 'wheels-choice',
    });
  }

  // =====================================================================
  // Jarvis-Modus: Vorlesen im Fenster (speechSynthesis)
  //  - jeder Satz eine eigene Utterance (Chrome bricht lange ab)
  //  - nach jedem Satz "spoken" mit seq (Fortschritt), nach say_end + leerer
  //    Warteschlange einmal "spoken" ohne seq
  //  - hush: sofort still, Warteschlange leer, kein "spoken"
  // =====================================================================
  const synth = window.speechSynthesis && typeof window.SpeechSynthesisUtterance === 'function'
    ? window.speechSynthesis : null;
  const tts = {
    voice: null, voices: 0, waiting: false, waitTimer: 0, noVoice: !synth, blocked: false, fails: 0,
    queue: [], cur: null, ends: new Map(), answered: new Set(), maxTurn: 0, cooldown: 0, pumpTimer: 0, followAt: 0,
    // Server-Stimme: der Python-Teil liest vor (pyttsx3 / Piper / Kokoro / Cloud) und schickt
    // fertige Audiodaten. Dann braucht das Fenster KEINE speechSynthesis - die klingt unter
    // Windows blechern. Wird beim Jarvis-Start vom Server gesetzt (siehe ttsServerSetzen).
    server: false, audio: null, audioUrl: '', audioTimer: 0,
  };

  function voiceRank(v) {
    const name = String(v.name || '');
    let r = /natural/i.test(name) ? 0 : /online/i.test(name) ? 1 : v.localService === false ? 2 : 3;
    if (!/^de[-_]de$/i.test(String(v.lang || ''))) r += 0.5; // de-DE vor de-AT/de-CH
    return r;
  }
  function loadVoices() {
    if (!synth) return 0;
    let list = [];
    try { list = synth.getVoices() || []; } catch (_) { list = []; }
    tts.voices = list.length;
    if (!list.length) return 0;
    const de = list.filter((v) => /^de(?:$|[-_])/i.test(String(v.lang || '')));
    let best = de.length ? [...de].sort((a, b) => voiceRank(a) - voiceRank(b))[0] : null;
    let saved = '';
    try { saved = localStorage.getItem('ki-stimme') || ''; } catch (_) { /* egal */ }
    const old = saved && de.find((v) => v.voiceURI === saved);
    if (old && best && voiceRank(old) <= voiceRank(best)) best = old; // gemerkte Stimme behalten
    tts.voice = best;
    if (best) { try { localStorage.setItem('ki-stimme', best.voiceURI); } catch (_) { /* egal */ } }
    return list.length;
  }
  if (synth) {
    const onVoices = () => {
      if (!loadVoices()) return;
      tts.noVoice = false;
      if (tts.waiting) { tts.waiting = false; clearTimeout(tts.waitTimer); }
      ttsPump();
    };
    if (typeof synth.addEventListener === 'function') synth.addEventListener('voiceschanged', onVoices);
    else synth.onvoiceschanged = onVoices;
    loadVoices();
  }

  // ---------- Mehrere Fenster: nur eines liest vor ----------
  // Sind zwei Fenster offen (z.B. Browser-Ersatz), liest nur das Fenster vor, in dem Jarvis
  // gestartet wurde – sonst das, das vorne ist. Die anderen zeigen nur Untertitel und melden
  // kein "spoken" (sonst redet Nova doppelt und das schnellere Fenster meldet "fertig").
  const WIN_ID = (() => {
    try { if (window.crypto && typeof crypto.randomUUID === 'function') return crypto.randomUUID(); } catch (_) { /* egal */ }
    return Math.random().toString(36).slice(2) + Date.now().toString(36);
  })();
  const lead = { owner: '', rank: -1, timer: 0, silent: new Set() };
  let leadBc = null;
  try { if (typeof BroadcastChannel === 'function') leadBc = new BroadcastChannel('ki-jarvis-stimme'); } catch (_) { leadBc = null; }
  const iSpeak = () => lead.owner === WIN_ID;
  function leadSend(t) {
    if (!leadBc) return;
    try { leadBc.postMessage({ t, id: WIN_ID, rank: lead.rank }); } catch (_) { /* egal */ }
  }
  /** Dieses Fenster liest vor. rank: 2 = hier gestartet, 1 = Fenster ist vorne, 0 = sonst. */
  function leadClaim(rank) {
    clearTimeout(lead.timer);
    lead.timer = 0;
    lead.owner = WIN_ID;
    lead.rank = rank;
    leadSend('own');
    // Was ein anderes (inzwischen weg) Fenster melden sollte: Nova ist hier still
    for (const turn of lead.silent) {
      if (turn >= tts.maxTurn && jv.open && !jv.left) post('/api/jarvis', { action: 'spoken', turn });
    }
    lead.silent.clear();
    if (rank < 2 && !tts.cur && !tts.queue.length) ttsWarmup(); // beim Knopf-Start macht das startJarvis
    ttsPump();
  }
  /** Ein anderes Fenster liest vor: hier still sein, nur noch Untertitel. */
  function leadYield(id, rank) {
    clearTimeout(lead.timer);
    lead.timer = 0;
    lead.owner = id;
    lead.rank = rank;
    const cur = dropCur();
    if (cur) {
      if (!cur.shown) showSub(cur.it.text);
      ttsCancelSynth();
    }
    ttsPump();
  }
  function leadLater(ms) {
    clearTimeout(lead.timer);
    lead.timer = setTimeout(() => {
      lead.timer = 0;
      if (jv.open && !lead.owner) leadClaim(document.hasFocus() ? 1 : 0);
    }, ms);
  }
  /** Beim Oeffnen der Ansicht: wer liest vor? started = hier per Knopf/Befehl gestartet. */
  function leadElect(started) {
    clearTimeout(lead.timer);
    lead.timer = 0;
    lead.silent.clear();
    lead.owner = '';
    lead.rank = -1;
    if (started || !leadBc) { leadClaim(started ? 2 : 1); return; }
    leadSend('who'); // liest schon ein Fenster vor? Es antwortet sofort.
    leadLater(document.hasFocus() ? 150 : 450); // sonst: das vordere Fenster zuerst
  }
  /** Ansicht zu: ein anderes Fenster darf uebernehmen. */
  function leadRelease() {
    clearTimeout(lead.timer);
    lead.timer = 0;
    if (iSpeak()) leadSend('free');
    lead.owner = '';
    lead.rank = -1;
    lead.silent.clear();
  }
  if (leadBc) {
    leadBc.onmessage = (e) => {
      const m = e && e.data;
      if (!m || typeof m !== 'object' || typeof m.id !== 'string' || m.id === WIN_ID) return;
      const rank = Number(m.rank) || 0;
      if (m.t === 'who') { if (jv.open && iSpeak()) leadSend('own'); return; }
      if (!jv.open) return;
      if (m.t === 'free') {
        if (lead.owner === m.id) { lead.owner = ''; lead.rank = -1; leadLater(document.hasFocus() ? 60 : 300); }
        return;
      }
      if (m.t !== 'own') return;
      if (iSpeak()) {
        // beide wollen vorlesen: der hoehere Rang gewinnt, bei Gleichstand die kleinere Kennung
        if (rank > lead.rank || (rank === lead.rank && m.id < WIN_ID)) leadYield(m.id, rank);
        else leadSend('own');
        return;
      }
      clearTimeout(lead.timer);
      lead.timer = 0;
      lead.owner = m.id;
      lead.rank = rank;
      ttsPump();
    };
  }

  /** Beim Start (Nutzer-Geste): stumme Utterance, damit der erste Satz sofort kommt. */
  function ttsWarmup() {
    if (!synth || !iSpeak()) return;
    try {
      synth.cancel();
      const u = new SpeechSynthesisUtterance(' ');
      u.volume = 0;
      u.lang = 'de-DE';
      synth.speak(u);
    } catch (_) { /* egal */ }
  }

  /** Neue Jarvis-Sitzung: Runden fangen beim Server wieder bei 1 an. */
  function ttsSession() {
    ttsStop();
    tts.followAt = 0;
    tts.answered.clear();
    tts.maxTurn = 0;
    tts.blocked = false;
    tts.fails = 0;
    if (!synth) { tts.noVoice = true; return; }
    if (loadVoices()) { tts.noVoice = false; return; }
    // Stimmen laden manchmal erst spaeter (voiceschanged) – kurz warten, dann ohne Stimme
    tts.waiting = true;
    clearTimeout(tts.waitTimer);
    tts.waitTimer = setTimeout(() => {
      tts.waiting = false;
      if (!tts.voices) tts.noVoice = true;
      ttsPump();
    }, 1500);
  }

  function ttsCancelSynth() {
    if (!synth) return;
    try { synth.cancel(); } catch (_) { /* egal */ }
    tts.cooldown = performance.now() + 140; // Chrome verschluckt sonst den naechsten Satz
  }

  function dropCur() {
    const cur = tts.cur;
    if (!cur) return null;
    tts.cur = null;
    clearTimeout(cur.timer);
    clearTimeout(cur.subTimer);
    orb.speaking(false);
    return cur;
  }

  /** Alles anhalten (Fenster zu, neue Sitzung). */
  function ttsStop() {
    tts.queue.length = 0;
    const had = dropCur();
    tts.ends.clear();
    clearTimeout(tts.pumpTimer);
    clearTimeout(tts.waitTimer);
    tts.waiting = false;
    // nur die eigene Sprache abbrechen (cancel() traefe sonst auch das Fenster, das gerade vorliest)
    if (had || (iSpeak() && synth && (synth.speaking || synth.pending))) ttsCancelSynth();
  }

  /** hush: sofort still, Warteschlange leeren – dafuer kein "spoken". */
  function ttsHush() {
    tts.queue.length = 0;
    const had = dropCur();
    tts.ends.clear();
    lead.silent.clear();
    tts.followAt = 0;
    clearTimeout(tts.pumpTimer);
    if (had || iSpeak()) ttsCancelSynth(); // ein Fenster, das nur mitliest, hat nichts abzubrechen
    markSubCut();
  }

  /** speak = vorlesen, show = sofort als Untertitel (und melden), follow = ein anderes Fenster
   *  liest vor: Untertitel ungefaehr im Sprechtempo, ohne Meldung, wait = noch warten. */
  function speakMode(it) {
    if (it.local) return 'show';
    if (!lead.owner) return 'wait'; // noch offen, welches Fenster vorliest (hoechstens ~0,5 s)
    if (!iSpeak()) return 'follow';
    // Server-Stimme: der Python-Teil liest vor - das Fenster zeigt nur Untertitel und meldet
    // den Fortschritt, sobald die Audiodaten wirklich zu Ende sind (siehe ttsServerWiedergabe).
    if (tts.server) return 'server';
    if (!synth || tts.noVoice || tts.blocked) return 'show';
    return tts.waiting ? 'wait' : 'speak';
  }

  function ttsPump() {
    clearTimeout(tts.pumpTimer);
    tts.pumpTimer = 0;
    while (!tts.cur && tts.queue.length) {
      const it = tts.queue[0];
      const mode = speakMode(it);
      if (mode === 'wait') return;
      const now = performance.now();
      const wait = mode === 'speak' ? tts.cooldown - now
        : (mode === 'follow' || mode === 'show') ? tts.followAt - now : 0;
      if (wait > 0) { tts.pumpTimer = setTimeout(ttsPump, wait + 5); return; }
      tts.queue.shift();
      if (mode === 'server') {
        // Der Python-Teil liest vor: Untertitel zeigen, Fortschritt meldet die Wiedergabe.
        showSub(it.text);
        orb.kick(0.8);
        ttsServerWiedergabe(it);
        continue;
      }
      if (mode === 'show' || mode === 'follow') {
        showSub(it.text);
        orb.kick(0.8);
        if (!it.local) reportSeq(it);
        // Lesezeit lassen: ohne Stimme (show) genauso wie beim Mitlesen (follow) jeden Satz lange
        // genug stehen lassen - sonst blitzt der Text in Sekunden-Abschnitten vorbei, bevor man
        // ihn gelesen hat. Eigene (lokale) Zwischentexte bleiben sofort sichtbar.
        if (!it.local) tts.followAt = now + clamp(it.text.length * 80, 2200, 10000);
        continue;
      }
      ttsSpeak(it);
    }
    ttsDrain();
  }

  function ttsSpeak(it) {
    let u;
    try { u = new SpeechSynthesisUtterance(it.text); } catch (_) { tts.noVoice = true; showSub(it.text); reportSeq(it); return; }
    if (tts.voice) { u.voice = tts.voice; u.lang = tts.voice.lang; } else u.lang = 'de-DE';
    const cur = { it, u, shown: false, timer: 0, subTimer: 0, extended: false };
    tts.cur = cur;
    const show = () => { if (!cur.shown) { cur.shown = true; showSub(it.text); } };
    u.onstart = () => { if (tts.cur !== cur) return; show(); orb.speaking(true); };
    u.onboundary = (e) => { if (tts.cur === cur && (!e.name || e.name === 'word')) orb.kick(1); };
    u.onend = () => ttsDone(cur, '');
    u.onerror = (e) => ttsDone(cur, (e && e.error) || 'error');
    // Untertitel spaetestens nach kurzer Zeit zeigen (manche Stimmen melden "start" spaet)
    cur.subTimer = setTimeout(() => { if (tts.cur === cur) show(); }, 900);
    // Waechter: Chrome meldet "end" manchmal nie
    cur.timer = setTimeout(() => ttsWatch(cur), 6000 + it.text.length * 110);
    try { synth.speak(u); } catch (_) { ttsDone(cur, 'error'); }
  }

  function ttsWatch(cur) {
    if (tts.cur !== cur) return;
    if (!cur.extended && synth.speaking) {
      cur.extended = true;
      cur.timer = setTimeout(() => ttsWatch(cur), 4000 + cur.it.text.length * 60);
      return;
    }
    ttsDone(cur, 'timeout');
  }

  function ttsDone(cur, err) {
    if (tts.cur !== cur) return; // abgebrochen (hush) – Meldungen davon zaehlen nicht
    dropCur();
    if (!cur.shown) { cur.shown = true; showSub(cur.it.text); }
    if (err === 'timeout') ttsCancelSynth();
    if (err === 'not-allowed') {
      // Browser erlaubt Sprache erst nach einem Klick/Tastendruck (z.B. neues Fenster, neu geladen)
      if (!tts.blocked) showNote('Vorlesen ist gerade blockiert – klick einmal ins Fenster, dann lese ich wieder vor.', 'soft', 7000);
      tts.blocked = true;
    } else if (err && err !== 'interrupted' && err !== 'canceled' && err !== 'timeout') {
      if (++tts.fails >= 2) tts.noVoice = true; // Stimme geht nicht: nur noch Untertitel
    } else if (!err) tts.fails = 0;
    reportSeq(cur.it);
    ttsPump();
  }

  /** Fortschritt: dieser Satz ist fertig (die KI weiss so genau, wann Nova still ist). */
  function reportSeq(it) {
    if (!it.seq || !jv.open || jv.left || !iSpeak()) return; // nur das vorlesende Fenster meldet
    post('/api/jarvis', { action: 'spoken', turn: it.turn, seq: it.seq });
  }

  /** Nach say_end: sobald von dieser Runde nichts mehr gesprochen wird oder wartet -> einmal "spoken". */
  function ttsDrain() {
    for (const [turn, key] of [...tts.ends]) {
      const pending = (tts.cur && tts.cur.it.turn === turn) || tts.queue.some((it) => it.turn === turn);
      if (pending) continue;
      tts.ends.delete(turn);
      if (tts.answered.has(key)) continue;
      tts.answered.add(key);
      if (!jv.open || jv.left) continue;
      if (iSpeak()) post('/api/jarvis', { action: 'spoken', turn });
      else lead.silent.add(turn); // meldet das vorlesende Fenster (faellt es weg: siehe leadClaim)
    }
  }

  /** Nach "not-allowed": beim naechsten Klick/Tastendruck im Jarvis-Modus wieder vorlesen. */
  function ttsUnblock() {
    if (!tts.blocked || !jv.open || !iSpeak()) return;
    tts.blocked = false;
    tts.fails = 0;
    ttsWarmup();
  }

  function onSay(ev) {
    if (jv.left || ended) return; // Nutzer hat Jarvis verlassen: bis "off" nichts mehr vorlesen
    const turn = Number(ev.turn) || 0;
    const text = String(ev.text == null ? '' : ev.text).trim();
    if (!jv.open) openJarvisView(false); // Jarvis laeuft (z.B. von woanders gestartet)
    if (turn && turn < tts.maxTurn) return; // veraltete Runde
    if (turn > tts.maxTurn) {
      // neue Runde: Reste der alten nicht mehr vorlesen
      const old = tts.queue.filter((it) => it.turn < turn);
      if (old.length) tts.queue = tts.queue.filter((it) => it.turn >= turn);
      if (tts.cur && tts.cur.it.turn < turn) { dropCur(); ttsCancelSynth(); }
      tts.maxTurn = turn;
      tts.followAt = 0;
    }
    if (!text) return;
    tts.queue.push({ turn, seq: Number(ev.seq) || 0, text, local: !!ev.local });
    ttsPump();
  }

  function onSayEnd(ev) {
    if (jv.left || ended || !jv.open) return;
    const turn = Number(ev.turn) || 0;
    if (turn && turn < tts.maxTurn) return; // veraltete Runde
    const key = turn + ':' + (Number(ev.count) || 0);
    if (tts.answered.has(key)) return; // dieses say_end ist schon beantwortet
    tts.ends.set(turn, key);
    ttsDrain();
  }

  function onHush() {
    if (jv.left || ended || !jv.open) return;
    ttsHush();
  }

  // =====================================================================
  // Jarvis-Modus: die grosse Sphaere – dieselbe wie ueberall (siehe "Novas Sphaere")
  // =====================================================================
  const orb = {
    start() { sphere.jarvis(byId('jv-orb'), true); sphere.cover(true); },
    stop() { sphere.jarvis(byId('jv-orb'), false); sphere.cover(false); },
    uncover() { sphere.cover(false); },
    setState() { moodSync(); },
    level(v) { sphere.level(v); },
    kick(s) { sphere.kick(s); },
    speaking(on) { sphere.talk('local', on); },
    flinch() { sphere.flinch(true); },
  };

  // =====================================================================
  // Jarvis-Modus: Ansicht und Ablauf
  // =====================================================================
  const JV_STATES = new Set(['listening', 'hearing', 'recognizing', 'thinking', 'speaking']);
  const JV_LABELS = {
    starting: 'Starte …', listening: 'Ich höre zu …', hearing: 'Ich höre dich …', recognizing: 'Verstehe …',
    thinking: 'Denke nach …', working: 'Arbeite …', speaking: 'Spreche …',
  };
  const youEl = byId('jv-you');
  const subsEl = byId('jv-subs');

  function jvLabelKey() { return jv.state === 'thinking' && jv.working ? 'working' : jv.state; }

  function renderJvState() {
    jvEl.dataset.state = jv.state;
    jvEl.classList.toggle('working', jv.working);
    const key = jvLabelKey();
    // Zwischen zwei Saetzen nicht flackern: "Spreche" kurz stehen lassen
    clearTimeout(jv.labelTimer);
    const set = () => { byId('jv-state-text').textContent = pick(JV_LABELS, key) || ''; jv.label = key; };
    if (jv.label === 'speaking' && (key === 'thinking' || key === 'listening')) jv.labelTimer = setTimeout(set, 650);
    else set();
  }

  function renderLive() {
    byId('jv-live').hidden = jv.live !== true;
    const setup = byId('jv-setup');
    setup.hidden = jv.live !== false;
    jvEl.classList.toggle('setup-on', !setup.hidden); // schmal: Hinweis darunter statt darueber
    if (jv.live === false) {
      setup.querySelector('.spinner').hidden = jv.setupFailed;
      byId('jv-setup-text').textContent = jv.setupFailed
        ? 'Ohne Live-Mitschrift – ich verstehe dich trotzdem.'
        : jv.setupText || 'Live-Mitschrift wird eingerichtet …';
    }
  }

  /** Fortschritt der Einrichtung (z.B. "Live-Mitschrift: 40 % geladen"). */
  function jvSetupInfo(text, level) {
    if (/bereit/i.test(text) && level !== 'warn') { jv.setupText = 'Live-Mitschrift ist bereit …'; jv.setupFailed = false; }
    else if (level === 'warn' || /nicht|ging nicht|fehl/i.test(text)) jv.setupFailed = true;
    else jv.setupText = text.length > 60 ? 'Live-Mitschrift wird eingerichtet …' : text.replace(/\s*geladen\s*$/i, ' geladen …');
    if (jv.open) renderLive();
  }

  function showNote(text, kind, ms) {
    const n = byId('jv-note');
    clearTimeout(jv.noteTimer);
    n.hidden = true;
    n.className = 'jv-note' + (kind ? ' ' + kind : '');
    n.textContent = text;
    void n.offsetWidth; // Animation neu starten (selten)
    n.hidden = false;
    jv.noteTimer = setTimeout(hideNote, ms || 4500);
  }
  function hideNote() { clearTimeout(jv.noteTimer); byId('jv-note').hidden = true; }

  // ---------- Live-Mitschrift (Woerter blenden weich ein) ----------
  function clearHeard() {
    clearTimeout(jv.heardTimer);
    youEl.replaceChildren();
    youEl.className = 'jv-you';
    jv.words = [];
    jv.heardFinal = false;
    jv.heardStale = false;
  }
  function renderHeard(text, final) {
    clearTimeout(jv.heardTimer);
    if (jv.heardStale || (jv.heardFinal && !final)) clearHeard(); // neue Aeusserung
    youEl.classList.remove('stale', 'gone');
    youEl.classList.toggle('partial', !final);
    jv.heardFinal = !!final;
    const words = text.split(/\s+/).filter(Boolean);
    const cur = jv.words;
    let i = 0;
    while (i < cur.length && i < words.length && cur[i].w === words[i]) i++;
    for (let k = cur.length - 1; k >= i; k--) {
      const el = cur[k].el;
      const sp = el.previousSibling;
      if (sp && sp.nodeType === 3) sp.remove();
      el.remove();
    }
    cur.length = i;
    for (let k = i; k < words.length; k++) {
      if (k > 0) youEl.append(' ');
      const el = h('span', 'w', words[k]);
      if (k > i) el.style.animationDelay = Math.min(260, (k - i) * 55) + 'ms';
      youEl.append(el);
      cur.push({ w: words[k], el });
    }
  }
  function fadeHeard() {
    jv.heardFinal = true;
    youEl.classList.add('gone');
    clearTimeout(jv.heardTimer);
    jv.heardTimer = setTimeout(clearHeard, 420);
  }
  function staleHeard() {
    if (!jv.words.length) return;
    youEl.classList.add('stale');
    jv.heardStale = true;
  }

  // ---------- Untertitel (gesprochener Satz gross, voriger klein) ----------
  function showSub(text) {
    if (!jv.open) return;
    clearTimeout(jv.subsTimer);
    subsEl.classList.remove('fading');
    // Ohne Stimme (kein Ton) mehrere Saetze lesbar stehen lassen, damit man mitlesen kann -
    // sonst sieht man immer nur den juengsten Satz. Mit Stimme bleibt es beim bisherigen 1 Satz.
    const behalten = tts.noVoice ? 2 : 1;        // so viele aeltere (prev) Zeilen bleiben zusaetzlich
    subsEl.classList.toggle('reading', !!tts.noVoice);
    const cur = subsEl.querySelector('.jv-line:not(.prev):not(.out)');
    if (cur) cur.classList.add('prev');
    const prevs = [...subsEl.querySelectorAll('.jv-line.prev:not(.out)')];
    for (const l of prevs.slice(0, Math.max(0, prevs.length - behalten))) {
      l.classList.add('out');
      setTimeout(() => l.remove(), 420);
    }
    subsEl.append(h('p', 'jv-line', text));
    jvEl.classList.add('has-subs');
  }
  function markSubCut() {
    const cur = subsEl.querySelector('.jv-line:not(.prev):not(.out)');
    if (cur) cur.classList.add('cut');
  }
  function fadeSubs() {
    if (!subsEl.childElementCount) { jvEl.classList.remove('has-subs'); return; }
    subsEl.classList.add('fading');
    clearTimeout(jv.subsTimer);
    jv.subsTimer = setTimeout(() => {
      subsEl.replaceChildren();
      subsEl.classList.remove('fading');
      jvEl.classList.remove('has-subs');
    }, 360);
  }
  function clearSubs() {
    clearTimeout(jv.subsTimer);
    subsEl.replaceChildren();
    subsEl.classList.remove('fading');
    jvEl.classList.remove('has-subs');
  }

  // ---------- Oeffnen / Schliessen ----------
  /** guess: Zustand, wenn Jarvis schon laeuft und das naechste Ereignis noch aussteht (z.B. "listening"). */
  function openJarvisView(starting, guess) {
    if (ended) return;
    clearTimeout(jv.leaveTimer);
    jvEl.classList.remove('leaving');
    if (jv.open) return;
    jv.open = true;
    jv.starting = !!starting;
    jv.openedAt = performance.now();
    jv.state = guess && JV_STATES.has(guess) ? guess : 'starting';
    jv.label = '';
    jv.working = false;
    jv.live = null;
    jv.setupFailed = false;
    jv.focusBack = document.activeElement;
    // laufende Aufnahme (F2/Mikrofon-Knopf) abbrechen – das Mikrofon gehoert jetzt Jarvis
    if (voice.phase === 'starting' || voice.phase === 'recording' || voice.phase === 'remote') voiceCancel(true);
    closeSidebar();
    closeCmdPop();
    ttsSession();
    leadElect(!!starting);
    clearHeard();
    clearSubs();
    hideNote();
    byId('jv-name').textContent = kiName();
    renderJvState();
    renderLive();
    jvEl.hidden = false;
    updateInert();
    updateDlgVoice();
    if (tour.open) tourPause(true);
    orb.setState(jv.state, false);
    orb.start();
    // ein offener Dialog darueber (Rueckfrage, Bestaetigung, AFK) behaelt den Fokus – danach kommt er zu Jarvis
    requestAnimationFrame(() => { if (jv.open && modal.hidden && cmodal.hidden && amodal.hidden) jvEl.focus(); });
  }

  function closeJarvisView() {
    if (!jv.open) return;
    jv.open = false;
    jv.starting = false;
    ttsStop();
    leadRelease();
    hideNote();
    clearTimeout(jv.labelTimer);
    jvEl.classList.add('leaving');
    orb.uncover();
    clearTimeout(jv.leaveTimer);
    jv.leaveTimer = setTimeout(() => {
      jvEl.hidden = true;
      jvEl.classList.remove('leaving');
      orb.stop();
      clearHeard();
      clearSubs();
    }, 230);
    updateInert();
    updateDlgVoice();
    moodSync();
    if (tour.open) tourPause(false);
    const back = jv.focusBack;
    jv.focusBack = null;
    if (!amodal.hidden && modal.hidden && cmodal.hidden) { // AFK-Dialog liegt obenauf: dort bleiben
      if (!amodal.contains(document.activeElement)) afkTask.focus();
    } else if (modal.hidden && cmodal.hidden && pmodal.hidden && smodal.hidden) {
      if (back && back !== document.body && document.contains(back) && !back.closest('[inert]') &&
          back.offsetParent !== null) back.focus();
      else focusInput();
    } else if (!smodal.hidden && modal.hidden) sdialog.focus();
    else if (!pmodal.hidden && modal.hidden) panel.focus();
  }

  /** Schliessen lokal: bis "off" kommt, gehoeren Ereignisse noch zur alten Sitzung und werden
   *  ignoriert (jv.left) – auch wenn das dauert (z.B. Umwandeln ohne Live-Mitschrift).
   *  Die 3 s (jv.closing) gelten nur dafuer, wie lange ein neuer Start auf "off" wartet. */
  function beginClosing() {
    jv.closing = true;
    jv.left = true;
    clearTimeout(jv.closeTimer);
    jv.closeTimer = setTimeout(endClosing, 3000);
  }
  function endClosing() {
    clearTimeout(jv.closeTimer);
    jv.closing = false;
    const w = jv.closeWaiters;
    jv.closeWaiters = [];
    for (const f of w) f();
  }
  function waitClosed() {
    if (!jv.closing) return Promise.resolve();
    return new Promise((resolve) => jv.closeWaiters.push(resolve));
  }

  async function startJarvis() {
    if (ended) return;
    if (jv.open) { jvEl.focus(); return; }
    if (jv.closing) await waitClosed(); // alte Sitzung erst ganz beenden
    if (ended || jv.open) return;
    jv.left = false; // neue Sitzung
    openJarvisView(true);
    ttsWarmup(); // nach dem Zuruecksetzen der Warteschlange (das wuerde sie sonst gleich abbrechen)
    jv.cancelStart = false;
    // Eigene Stimme (Nova/Piper, Kokoro, Cloud): der Python-Teil liest am PC vor, das Fenster zeigt
    // Untertitel. Nur im Fenster auf diesem PC – ein Handy/Browser von außen bekommt die Browser-Stimme.
    const amPc = ['127.0.0.1', 'localhost', '[::1]', '::1'].includes(location.hostname);
    const ttsArt = amPc && state.stimme && state.stimme.jarvis_server ? 'server' : 'client';
    const r = await post('/api/jarvis', { action: 'start', tts: ttsArt, progress: true });
    const cancelled = jv.cancelStart;
    jv.cancelStart = false;
    jv.starting = false;
    if (cancelled) {
      // schon wieder "Chat-Modus" gedrueckt, waehrend der Start lief
      if (r.ok) { beginClosing(); post('/api/jarvis', { action: 'stop' }); }
      return;
    }
    if (!r.ok) {
      closeJarvisView();
      if (r.setup) voiceFailed(r);
      else toast(r.error || 'Der Sprachmodus konnte nicht starten.', 'error', 5000);
      return;
    }
    if (jv.live === null) jv.live = !!r.live;
    renderLive();
  }

  /** Esc, Knopf "Chat-Modus" oder X: zurueck zum Chat. */
  function chatMode() {
    if (!jv.open) return;
    const wasStarting = jv.starting;
    closeJarvisView();
    if (wasStarting) { jv.cancelStart = true; return; }
    beginClosing();
    post('/api/jarvis', { action: 'stop' }).then((r) => {
      if (r.ok) return;
      // Jarvis laeuft weiter: seine Ereignisse wieder zeigen (die Ansicht oeffnet sich dann erneut)
      jv.left = false;
      endClosing();
      toast(r.error || 'Der Sprachmodus ließ sich nicht beenden.', 'error');
    });
  }

  /** Knopf "Stopp": Nova hoert auf zu reden und die Antwort wird angehalten. */
  function jvHush() {
    if (!jv.open) return;
    ttsHush();
    orb.kick(0.6);
    post('/api/jarvis', { action: 'hush' });
  }

  function onJarvisEvent(ev) {
    const st = String(ev.state || '');
    if (st === 'off') {
      jv.left = false;
      endClosing();
      if (jv.open) closeJarvisView();
      else ttsStop();
      if (ev.error) addError(String(ev.error));
      return;
    }
    if (jv.left || ended || !JV_STATES.has(st)) return; // verlassen: spaete Ereignisse bis "off" ignorieren
    if (!jv.open) openJarvisView(false, st); // z.B. serverseitig gestartet
    const prev = jv.state;
    jv.state = st;
    jv.working = st === 'thinking' && !!ev.working;
    if (st === 'hearing' && prev !== 'hearing') { staleHeard(); fadeSubs(); }
    if (st === 'thinking' && ev.text) { renderHeard(String(ev.text), true); if (prev !== 'speaking') fadeSubs(); }
    if (ev.interrupted) { orb.flinch(); showNote('Unterbrochen – ich höre dir zu.', 'soft', 1800); }
    if (ev.error) {
      const err = String(ev.error);
      if (/Live-Mitschrift/i.test(err)) { jv.live = false; jv.setupFailed = true; renderLive(); }
      showNote(err, '', 6000);
    }
    renderJvState();
    orb.setState(st, jv.working);
  }

  function onHeard(ev) {
    if (!jv.open || jv.left) return;
    const text = String(ev.text == null ? '' : ev.text).trim();
    if (!ev.final) {
      if (jv.live !== true) { jv.live = true; jv.setupFailed = false; renderLive(); }
      if (text) renderHeard(text, false);
    } else if (!text) fadeHeard();
    else renderHeard(text, true);
  }

  /** Hinweis im Rueckfrage-Dialog: im Jarvis-Modus kann man antworten, indem man spricht. */
  function updateDlgVoice() { byId('dlg-voice').hidden = !jv.open; }

  function jarvisKey(e) {
    if (e.key === 'Escape') { e.preventDefault(); chatMode(); return; }
    if (e.key === 'F2') { e.preventDefault(); return; }
    if (e.key === 'Tab') trapTab(e, jvEl);
  }

  byId('tb-jarvis').addEventListener('click', () => startJarvis());
  byId('jv-chat').addEventListener('click', chatMode);
  byId('jv-close').addEventListener('click', chatMode);
  byId('jv-stop').addEventListener('click', jvHush);
  // Klick/Taste im Jarvis-Modus (auch im Rueckfrage-Dialog darueber): blockiertes Vorlesen wieder erlauben
  const jvGesture = () => { if (jv.open) ttsUnblock(); };
  document.addEventListener('pointerdown', jvGesture, true);
  document.addEventListener('keydown', jvGesture, true);
  window.addEventListener('pagehide', () => {
    const mine = iSpeak() || !!tts.cur;
    leadRelease(); // ein anderes Fenster liest weiter vor
    if (synth && mine) { try { synth.cancel(); } catch (_) { /* egal */ } }
  });
  // aus dem Zwischenspeicher des Browsers zurueck: neu klaeren, wer vorliest
  window.addEventListener('pageshow', (e) => { if (e.persisted && jv.open) leadElect(false); });

  // =====================================================================
  // Tour: Nova zeigt alles (Spotlight auf Elemente mit data-tour)
  // =====================================================================
  const tourCard = byId('tour-card');
  const tourTextEl = byId('tour-text');
  const tourSpot = byId('tour-spot');
  const tourDim = byId('tour-dim');
  const TOUR_TARGETS = new Set(['eingabe', 'mikrofon', 'jarvis', 'profil', 'stuetzraeder']);
  let tourLater = false;
  try { tourLater = sessionStorage.getItem('ki-tour-spaeter') === '1'; } catch (_) { /* egal */ }
  const isDrawer = () => window.matchMedia('(max-width: 800px)').matches;

  // --- Sprachausgabe fuer die grosse Tour (Browser-Stimme, offline, kostenlos) ---
  function ttsVerfuegbar() {
    try { return typeof window.speechSynthesis !== 'undefined' && typeof SpeechSynthesisUtterance !== 'undefined'; }
    catch (_) { return false; }
  }
  function waehleStimme() {
    if (!ttsVerfuegbar()) return null;
    const vs = window.speechSynthesis.getVoices() || [];
    return vs.find((v) => /de[-_]/i.test(v.lang) && /google|microsoft|natural/i.test(v.name))
      || vs.find((v) => /de[-_]/i.test(v.lang)) || vs.find((v) => /^de/i.test(v.lang)) || null;
  }
  function erzaehle(text) {
    if (!tour.voice || !ttsVerfuegbar() || !text) return;
    try {
      window.speechSynthesis.cancel();
      const u = new SpeechSynthesisUtterance(String(text));
      const v = waehleStimme();
      if (v) { u.voice = v; u.lang = v.lang; } else { u.lang = 'de-DE'; }
      u.rate = 1.02; u.pitch = 1.0;
      window.speechSynthesis.speak(u);
    } catch (_) { /* egal */ }
  }
  function stummTour() { try { if (ttsVerfuegbar()) window.speechSynthesis.cancel(); } catch (_) {} }
  function erzaehleSchritt() {
    if (!tour.open || tour.paused || !tour.voice) { stummTour(); return; }
    const st = tour.steps[tour.i];
    if (st) erzaehle(st.titel + '. ' + st.text);
  }
  function tourStimmeToggle() {
    tour.voice = !tour.voice && ttsVerfuegbar();
    try { localStorage.setItem('ki-tour-stimme', tour.voice ? '1' : '0'); } catch (_) {}
    renderTourVoice();
    if (tour.voice) erzaehleSchritt(); else stummTour();
  }
  function renderTourVoice() {
    const b = byId('tour-voice');
    if (!b) return;
    b.hidden = !ttsVerfuegbar();
    b.classList.toggle('on', !!tour.voice);
    b.setAttribute('aria-pressed', tour.voice ? 'true' : 'false');
    b.title = tour.voice ? 'Vorlesen aus' : 'Vorlesen an';
  }

  async function startTour(opts) {
    if (ended) return;
    const detail = !!(opts && opts.detail);
    const voice = !!(opts && opts.voice);
    if (tour.open) { if (!tour.paused) focusTour(); return; }
    if (tour.loading) return;
    tour.loading = true;
    const d = await getJson('/api/tutorial' + (detail ? '?detail=1' : ''));
    tour.loading = false;
    tour.voice = voice && ttsVerfuegbar();
    tour.detail = detail;
    const steps = d && Array.isArray(d.steps) ? d.steps.filter((s) => s && typeof s === 'object').map((s) => ({
      titel: str(s.titel).trim(),
      text: str(s.text).trim(),
      ziel: tourZiel(s.ziel),
      zeigen: str(s.zeigen).trim(),
    })).filter((s) => s.titel || s.text) : [];
    if (!steps.length) { toast('Die Tour konnte nicht geladen werden.', 'error'); return; }
    if (ended || tour.open) return;
    closeCmdPop();
    tour.steps = steps;
    tour.open = true;
    tour.paused = jv.open;
    tour.doneSent = false;
    tour.sbOpened = false;
    tourEl.hidden = tour.paused;
    tourCard.classList.add('no-anim');
    updateInert();
    updateEmpty();
    window.addEventListener('resize', tourResize);
    document.addEventListener('scroll', tourReflow, true);
    tourStep(0);
  }

  /** Ziel-Name pruefen; der Server schreibt manchmal Umlaute hinein ("stützräder"). */
  function tourZiel(z) {
    const v = str(z).trim().toLowerCase().replace(/ä/g, 'ae').replace(/ö/g, 'oe').replace(/ü/g, 'ue').replace(/ß/g, 'ss');
    return TOUR_TARGETS.has(v) ? v : '';
  }

  function tourTarget(ziel) {
    if (!ziel) return null;
    for (const el of document.querySelectorAll('[data-tour]')) if (el.dataset.tour === ziel) return el;
    return null;
  }

  function tourStep(i) {
    tour.i = clamp(i, 0, tour.steps.length - 1);
    tour.demo = false;
    tour.waiting = false;
    clearTimeout(tour.waitTimer);
    const st = tour.steps[tour.i];
    const target = tourTarget(st.ziel);
    // Ziel beobachten: waechst es (z.B. Eingabefeld beim Tippen), wandert das Spotlight mit
    if (tourRO && tour.target !== target) {
      if (tour.target) tourRO.unobserve(tour.target);
      if (target) tourRO.observe(target);
    }
    tour.target = target;
    const inSidebar = !!target && byId('sidebar').contains(target);
    if (inSidebar && isDrawer()) {
      if (!app.classList.contains('sb-open')) { openSidebar(true); tour.sbOpened = true; }
    } else if (tour.sbOpened) { closeSidebar(); tour.sbOpened = false; }
    if (inSidebar) target.scrollIntoView({ block: 'nearest' });
    if (target) {
      const r = parseFloat(getComputedStyle(target).borderTopLeftRadius) || 10;
      tourSpot.style.borderRadius = Math.min(28, r + 6) + 'px';
    }
    tourCard.style.maxWidth = ''; // evtl. schmaler gemachte Karte (tourPlace) zuruecksetzen
    renderTour();
    tourTextEl.scrollTop = 0;
    tourCard.classList.remove('fresh');
    void tourCard.offsetWidth; // Einblende-Animation neu starten (einmal pro Schritt)
    tourCard.classList.add('fresh');
    tourFollow(520);
    erzaehleSchritt();
    requestAnimationFrame(focusTour);
  }

  function focusTour() {
    if (!tour.open || tour.paused) return;
    const next = byId('tour-next');
    if (!next.disabled) next.focus();
    else tourCard.focus();
  }

  function renderTour() {
    const st = tour.steps[tour.i];
    const n = tour.steps.length;
    const last = tour.i === n - 1;
    byId('tour-step').textContent = 'Schritt ' + (tour.i + 1) + ' von ' + n;
    byId('tour-bar').style.setProperty('--p', String((tour.i + 1) / n));
    byId('tour-title').textContent = st.titel;
    byId('tour-text').textContent = st.text;
    byId('tour-back').hidden = tour.i === 0;
    const show = byId('tour-show');
    show.hidden = !st.zeigen;
    show.disabled = tour.waiting;
    const next = byId('tour-next');
    next.textContent = last ? 'Fertig' : 'Weiter';
    next.disabled = tour.waiting;
    next.title = tour.waiting ? 'Geht weiter, sobald ' + kiName() + ' fertig ist' : '';
    byId('tour-end').hidden = last;
    byId('tour-back').classList.toggle('ghost', tour.demo);
    const wait = byId('tour-wait');
    wait.hidden = !tour.demo;
    if (tour.demo) {
      wait.classList.toggle('done', !tour.waiting);
      wait.replaceChildren(tour.waiting ? h('span', 'spinner') : icon('checkCircle'),
        h('span', null, tour.waiting ? kiName() + ' führt es dir gerade vor …' : 'Vorgeführt – das Ergebnis steht im Chat.'));
    }
    tourCard.classList.toggle('demo', tour.demo);
    renderTourVoice();
  }

  let tourQueued = false;
  function tourResize() { tourCard.style.maxWidth = ''; tourReflow(); }
  function tourReflow() {
    if (tourQueued || !tour.open) return;
    tourQueued = true;
    requestAnimationFrame(() => { tourQueued = false; tourPlace(); tourTextFade(); });
  }
  /** Wird der Text gescrollt (wenig Platz), zeigt ein weicher Rand unten: da kommt noch mehr. */
  function tourTextFade() {
    const t = tourTextEl;
    t.classList.toggle('more', t.scrollHeight - t.scrollTop - t.clientHeight > 2);
  }
  tourTextEl.addEventListener('scroll', tourTextFade, { passive: true });
  /** Eine Weile jedem Bild folgen (z.B. waehrend die Seitenleiste hereingleitet). */
  function tourFollow(ms) {
    const until = performance.now() + ms;
    cancelAnimationFrame(tour.follow);
    const step = () => {
      tourPlace();
      if (performance.now() < until && tour.open) tour.follow = requestAnimationFrame(step);
      else tourTextFade();
    };
    tour.follow = requestAnimationFrame(step);
  }

  function tourPlace() {
    if (!tour.open || tour.paused) return;
    const vw = window.innerWidth;
    const vh = window.innerHeight;
    const narrow = vw <= 600;
    const M = narrow ? 10 : 14;
    // erst alles lesen, dann schreiben (kein Layout-Hin-und-Her)
    let rect = null;
    const t = tour.demo ? null : tour.target;
    if (t && t.isConnected && !t.closest('[hidden]')) {
      const r = t.getBoundingClientRect();
      if (r.width && r.height && r.bottom > 0 && r.top < vh && r.right > 0 && r.left < vw) rect = r;
    }
    if (tour.demo && tourCard.style.maxWidth) tourCard.style.maxWidth = '';
    let cw = tourCard.offsetWidth;
    // volle Hoehe der Karte – auch wenn sie gerade begrenzt ist (dann scrollt nur der Text)
    const full = tourCard.offsetHeight - tourTextEl.clientHeight + tourTextEl.scrollHeight;
    const pad = 6;
    const gap = pad + 14;
    let maxH = vh - 2 * M;
    let x;
    let y;
    if (tour.demo) {
      // zur Seite ruecken, damit man Nova bei der Arbeit sieht
      x = narrow ? (vw - cw) / 2 : vw - cw - 20;
      y = narrow ? 62 : 70;
    } else if (rect) {
      const inSb = byId('sidebar').contains(t);
      const side = vw - M - (rect.right + pad + 18); // Platz rechts neben der Seitenleiste
      const below = vh - M - (rect.bottom + gap);
      const above = rect.top - gap - M;
      const fitsV = full <= below || full <= above;
      if (inSb && !narrow && (cw <= side || (!fitsV && side >= 300))) {
        // neben die Seitenleiste – notfalls etwas schmaler (grosse Schrift, niedriges Fenster);
        // die Grenze bleibt fuer diesen Schritt (tourStep/Groessenaenderung nehmen sie zurueck)
        if (cw > side) { tourCard.style.maxWidth = Math.floor(side) + 'px'; cw = Math.floor(side); }
        x = rect.right + pad + 18;
        y = rect.top + rect.height / 2 - Math.min(full, maxH) / 2;
      } else {
        x = rect.left + rect.width / 2 - cw / 2;
        if (full <= below) y = rect.bottom + gap;
        else if (full <= above) y = rect.top - gap - full;
        else if (above >= below) {
          // passt weder darueber noch darunter: auf die groessere Seite, Text scrollt – nie ueber das Ziel
          maxH = Math.max(150, above);
          y = rect.top - gap - Math.min(full, maxH);
        } else {
          maxH = Math.max(150, below);
          y = rect.bottom + gap;
        }
      }
    } else {
      x = (vw - cw) / 2;
      y = narrow ? vh - Math.min(full, maxH) - M : (vh - Math.min(full, maxH)) / 2;
    }
    maxH = Math.max(120, Math.round(maxH));
    const ch = Math.min(full, maxH);
    x = clamp(x, M, Math.max(M, vw - cw - M));
    y = clamp(y, M, Math.max(M, vh - ch - M));
    if (tourCard.style.maxHeight !== maxH + 'px') tourCard.style.maxHeight = maxH + 'px';
    tourSpot.hidden = !rect;
    tourDim.hidden = !!rect || tour.demo;
    if (rect) {
      tourSpot.style.transform = 'translate(' + Math.round(rect.left - pad) + 'px,' + Math.round(rect.top - pad) + 'px)';
      tourSpot.style.width = Math.round(rect.width + pad * 2) + 'px';
      tourSpot.style.height = Math.round(rect.height + pad * 2) + 'px';
    }
    tourCard.style.transform = 'translate(' + Math.round(x) + 'px,' + Math.round(y) + 'px)';
    if (tourCard.classList.contains('no-anim')) requestAnimationFrame(() => tourCard.classList.remove('no-anim'));
  }
  // Karte (Text, Schriftgroesse) und das aktuelle Ziel beobachten
  const tourRO = window.ResizeObserver ? new ResizeObserver(tourReflow) : null;
  if (tourRO) { tourRO.observe(tourCard); tourRO.observe(tourTextEl); }

  function tourNext() {
    if (!tour.open || tour.waiting) return;
    if (tour.i >= tour.steps.length - 1) endTour(true);
    else tourStep(tour.i + 1);
  }
  function tourBack() { if (tour.open && tour.i > 0) tourStep(tour.i - 1); }

  /** "Zeig es mir": den Auftrag wirklich an Nova schicken. */
  async function tourShow() {
    const st = tour.steps[tour.i];
    if (!tour.open || !st || !st.zeigen || tour.waiting) return;
    if (busy) { toast('Moment – ich bin noch mit der letzten Antwort beschäftigt.'); return; }
    const idx = tour.i;
    tour.demo = true;
    tour.waiting = true;
    tour.sawBusy = false;
    renderTour();
    tourFollow(450);
    const ok = await send(st.zeigen);
    if (!tour.open || tour.i !== idx) return;
    if (!ok) { tour.demo = false; tour.waiting = false; renderTour(); tourFollow(450); return; }
    // Faellt "busy" nie (sehr schnelle Antwort), nicht ewig warten
    clearTimeout(tour.waitTimer);
    tour.waitTimer = setTimeout(() => { if (tour.waiting && !tour.sawBusy && !busy) tourDemoDone(); }, 8000);
  }
  function tourDemoDone() {
    clearTimeout(tour.waitTimer);
    tour.waiting = false;
    renderTour();
    tourReflow();
    if (document.activeElement === document.body || tourCard.contains(document.activeElement)) focusTour();
  }
  /** Aus setBusy: die vorgefuehrte Antwort ist fertig. */
  function tourBusy(b) {
    if (!tour.open || !tour.waiting) return;
    if (b) tour.sawBusy = true;
    else if (tour.sawBusy) tourDemoDone();
  }

  function tourPause(p) {
    if (!tour.open) return;
    tour.paused = p;
    tourEl.hidden = p;
    updateInert();
    if (p) stummTour(); else { tourFollow(300); erzaehleSchritt(); requestAnimationFrame(focusTour); }
  }

  /** Tour schliessen; markDone: dem Server melden, dass sie erledigt ist. */
  function endTour(finished, markDone = true) {
    if (!tour.open) return;
    stummTour();
    tour.open = false;
    tour.paused = false;
    tour.waiting = false;
    clearTimeout(tour.waitTimer);
    cancelAnimationFrame(tour.follow);
    tourEl.hidden = true;
    tourSpot.hidden = true;
    if (tourRO && tour.target) tourRO.unobserve(tour.target);
    tour.target = null;
    window.removeEventListener('resize', tourResize);
    document.removeEventListener('scroll', tourReflow, true);
    if (tour.sbOpened) { closeSidebar(); tour.sbOpened = false; }
    updateInert();
    if (markDone && !tour.doneSent) {
      tour.doneSent = true;
      state.tutorial_done = true;
      post('/api/tutorial', { action: 'done' });
    }
    updateEmpty();
    if (finished) toast('Viel Spaß mit ' + kiName() + '! Die Tour findest du jederzeit in der Seitenleiste.', 'ok', 4500);
    if (tourCard.contains(document.activeElement) || document.activeElement === document.body) focusInput();
  }

  byId('tour-next').addEventListener('click', tourNext);
  byId('tour-back').addEventListener('click', tourBack);
  byId('tour-show').addEventListener('click', tourShow);
  byId('tour-end').addEventListener('click', () => endTour(false));
  { const tv = byId('tour-voice'); if (tv) tv.addEventListener('click', tourStimmeToggle); }
  byId('tour-start').addEventListener('click', () => startTour());
  byId('sb-tour').addEventListener('click', () => { closeSidebar(); startTour(); });
  byId('tour-later').addEventListener('click', () => {
    tourLater = true;
    try { sessionStorage.setItem('ki-tour-spaeter', '1'); } catch (_) { /* egal */ }
    updateEmpty();
    toast('Die Tour findest du jederzeit in der Seitenleiste.');
    focusInput();
  });
  tourCard.addEventListener('keydown', (e) => {
    if (e.target.tagName === 'BUTTON' && (e.key === 'ArrowRight' || e.key === 'ArrowLeft')) {
      e.preventDefault();
      if (e.key === 'ArrowRight') tourNext(); else tourBack();
    }
  });

  // =====================================================================
  // Gehirn & Schluessel – Einrichtung in der App (eigenes Fenster und Reiter "Gehirn")
  // Der Schluessel geht NUR an /api/setup: nie in den Chat, nie in localStorage, nie
  // ins Protokoll. Nach dem Speichern (und beim Schliessen) wird das Feld geleert.
  // =====================================================================
  const smodal = byId('smodal');
  const sdialog = byId('sdialog');
  const setupEl = byId('setup');
  const suInput = byId('su-input');
  const suGo = byId('su-go');
  const SU_FALLBACK = [
    { id: 'deepseek', name: 'DeepSeek', info: 'sehr günstig, gut für jeden Tag', url: 'https://platform.deepseek.com/api_keys' },
    { id: 'claude', name: 'Claude (Anthropic)', info: 'sehr stark, teurer', url: 'https://console.anthropic.com/settings/keys' },
    { id: 'gemini', name: 'Gemini (Google)', info: 'stark und schnell, kostenloser Einstieg möglich', url: 'https://aistudio.google.com/apikey' },
    { id: 'openai', name: 'ChatGPT (OpenAI)', info: 'die GPT-Modelle von OpenAI', url: 'https://platform.openai.com/api-keys' },
    { id: 'abliteration', name: 'Abliteration AI', info: 'unzensiert, OpenAI-kompatibel', url: 'https://abliteration.ai' },
    { id: 'venice', name: 'Venice AI', info: 'unzensiert, sieht Bilder, nutzt Werkzeuge', url: 'https://venice.ai/settings/api' },
    { id: 'nanogpt', name: 'NanoGPT', info: 'unzensiert, sieht Bilder – Zahlung per Google Pay oder Karte', url: 'https://nano-gpt.com/api' },
    { id: 'mammouth', name: 'Mammouth AI', info: 'ein Schlüssel, viele Modelle (Claude, GPT, Gemini, DeepSeek, Grok, Kimi, Mistral …)', url: 'https://mammouth.ai/app/account/settings/api' },
    { id: 'grok', name: 'Grok (xAI)', info: 'die Grok-Modelle von xAI (OpenAI-kompatibel); Schlüssel beginnt mit „xai-“', url: 'https://console.x.ai' },
    { id: 'nvidia', name: 'NVIDIA (Nemotron)', info: 'NVIDIAs Nemotron-Modelle (OpenAI-kompatibel), gratis Stufe; Schlüssel beginnt mit „nvapi-“', url: 'https://build.nvidia.com' },
    { id: 'ionos', name: 'IONOS', info: 'IONOS AI Model Hub: offene Modelle (gpt-oss, Llama, Mistral …), Zugang per Token', url: 'https://docs.ionos.com/cloud/ai/ai-model-hub' },
    { id: 'strata', name: 'Strata (kostenlos, auf deinem PC)', info: 'lokale KI-Engine – gratis, ohne Schlüssel; große Modelle mit wenig VRAM. Installieren, dann „strata launch“.',
      url: 'https://github.com/Niko1221/Strata', needsKey: false },
    { id: 'ollama', name: 'Ollama (kostenlos, auf deinem PC)', info: 'kostenlos, läuft auf deinem PC – ohne Schlüssel, ohne Internet',
      url: HL.OLLAMA_DOWNLOAD, needsKey: false },
  ];
  const SU_TOPUP = { deepseek: 'https://platform.deepseek.com/top_up', claude: 'https://console.anthropic.com/settings/billing', gemini: 'https://aistudio.google.com/apikey', openai: 'https://platform.openai.com/settings/organization/billing', abliteration: 'https://abliteration.ai', venice: 'https://venice.ai/settings/billing', nanogpt: 'https://nano-gpt.com', grok: 'https://console.x.ai', nvidia: 'https://build.nvidia.com', ionos: 'https://cloud.ionos.com' };
  const SU_ICON = { deepseek: 'zap', claude: 'sparkles', gemini: 'star', openai: 'sparkles', abliteration: 'shieldOff', venice: 'shieldOff', nanogpt: 'shieldOff', openrouter: 'zap', groq: 'zap', mammouth: 'sparkles', grok: 'zap', nvidia: 'zap', ionos: 'zap', strata: 'monitor', ollama: 'monitor' };
  const su = {
    where: '',          // '' | 'modal' | 'pane'
    welcome: false, data: null, sel: '', loading: false, gen: 0, reqGen: 0, checking: false, result: null,
    note: '', closeTimer: 0, focusBack: null, autoShown: false, lastProv: null, lastMissing: null, lastModel: null,
    jump: '',           // 'modell' = nach dem Laden zum Bereich "Modell & Denk-Tiefe" springen
    openedAt: 0,        // wann das Fenster aufging (Doppelklick auf den Ausloeser schliesst es nicht gleich)
    refreshTimer: 0, pointer: false,
  };
  const suShort = (p) => String(p && p.name ? p.name : p || '').replace(/\s*\(.*\)\s*$/, '') || 'KI';
  const suSel = () => (su.data ? su.data.providers.find((p) => p.id === su.sel) || null : null);
  const suVisible = () => (su.where === 'modal' && !smodal.hidden) ||
    (su.where === 'pane' && !pmodal.hidden && profTab === 'gehirn');

  function normSetup(d) {
    if (!d || typeof d !== 'object' || Array.isArray(d)) return null;
    const list = (Array.isArray(d.providers) ? d.providers : []).filter((p) => p && typeof p === 'object').map((p) => {
      const id = str(p.id).trim().toLowerCase();
      const fb = SU_FALLBACK.find((x) => x.id === id);
      const url = str(p.url).trim();
      return {
        id,
        name: str(p.name).trim().slice(0, 60) || (fb ? fb.name : id),
        info: str(p.info).trim().slice(0, 120) || (fb ? fb.info : ''),
        url: /^https:\/\/[^\s"'<>\\]+$/.test(url) ? url : fb ? fb.url : '',
        hasKey: p.has_key === true,
        needsKey: p.needs_key !== false && !(fb && fb.needsKey === false && p.needs_key == null),
        hint: str(p.key_hint).trim().slice(0, 40),
        modelName: str(p.model_name).trim().slice(0, 80),
      };
    }).filter((p) => /^[a-z0-9_-]{1,30}$/.test(p.id));
    if (!list.length) return null;
    return {
      provider: str(d.provider).trim().toLowerCase(), providers: list, missing: d.key_missing === true,
      modelle: normModelle(d.modelle, list.map((p) => p.id)),
      bilder: HL.normBilderSetup(d.bilder), // Bildgenerator (fehlt bei aelterer KI)
    };
  }

  /** "modelle" aus /api/setup: je Gehirn {model, denken, models:[{id,name,info,tempo,preis}], depths:[{id,name,info}]}.
      Fehlt es (aeltere KI), bleibt der Bereich "Modell & Denk-Tiefe" einfach weg. */
  function normModelle(raw, ids) {
    const out = Object.create(null);
    if (!raw || typeof raw !== 'object' || Array.isArray(raw)) return out;
    const items = (arr, keys) => {
      const seen = new Set();
      return (Array.isArray(arr) ? arr : []).filter((x) => x && typeof x === 'object').map((x) => {
        const o = { id: str(x.id).trim() };
        for (const k of keys) o[k] = str(x[k]).trim().slice(0, 140);
        if (!o.name) o.name = o.id;
        return o;
      }).filter((o) => /^[A-Za-z0-9][A-Za-z0-9._-]{0,60}$/.test(o.id) && !seen.has(o.id) && seen.add(o.id)).slice(0, 12);
    };
    for (const id of ids) {
      const g = pick(raw, id);
      if (!g || typeof g !== 'object' || Array.isArray(g)) continue;
      const models = items(g.modelle, ['name', 'info', 'tempo', 'preis']);
      const depths = items(g.denktiefen, ['name', 'info']);
      if (models.length || depths.length) out[id] = { model: str(g.model).trim(), denken: str(g.denken).trim(), models, depths };
    }
    return out;
  }

  /** Ohne Antwort vom Server: die beiden bekannten Gehirne (aus dem Zustand). */
  function fallbackSetup() {
    const low = String(state.provider || '').toLowerCase();
    const cur = low === 'deepseek' || low === 'ollama' || low === 'strata' || low === 'gemini' || low === 'openai' || low === 'abliteration' || low === 'venice' || low === 'nanogpt' || low === 'openrouter' || low === 'groq' || low === 'mammouth' || low === 'grok' || low === 'nvidia' || low === 'ionos' ? low : 'claude';
    return {
      provider: cur,
      providers: SU_FALLBACK.map((p) => Object.assign({ needsKey: true }, p, {
        hasKey: p.needsKey === false || (p.id === cur && state.api_key_missing === false), hint: '' })),
      missing: state.api_key_missing === true,
    };
  }

  function suDefaultSel() {
    const d = su.data;
    if (!d) return '';
    const cur = d.providers.find((p) => p.id === d.provider);
    if (cur && cur.hasKey) return cur.id;
    const withKey = d.providers.find((p) => p.hasKey && p.needsKey !== false);
    if (withKey) return withKey.id;
    return (d.providers.find((p) => p.id === 'deepseek') || cur || d.providers[0]).id; // empfohlen
  }

  // ---------- Oeffnen / Schliessen ----------
  /** jump 'modell': gleich beim Bereich "Modell & Denk-Tiefe" des aktiven Gehirns oeffnen. */
  function openSetup(welcome, jump) {
    closeSidebar();
    closeCmdPop();
    if (ended) return;
    su.jump = jump === 'modell' && !welcome ? 'modell' : '';
    const active = String(state.provider || '').toLowerCase();
    if (!pmodal.hidden) { // Profil-Fenster offen: dort der Reiter
      if (su.jump && !su.checking) su.sel = active;
      showTab('gehirn', !su.jump);
      return;
    }
    if (!smodal.hidden) { suFocus(); return; }
    su.focusBack = document.activeElement;
    su.welcome = !!welcome;
    su.result = null;
    su.note = '';
    su.sel = su.jump ? active : '';
    clearTimeout(su.closeTimer);
    mountSetup('modal');
    smodal.hidden = false;
    su.openedAt = performance.now();
    updateInert();
    loadSetup();
    moodSync();
    requestAnimationFrame(suFocus);
  }

  function closeSetup() {
    if (smodal.hidden) return;
    clearTimeout(su.closeTimer);
    clearKey();
    smodal.hidden = true;
    setTimeout(() => ersteFragen(state), 400);   // Erststart-Fragen erst nach der Einrichtung
    su.where = '';
    su.result = null;
    updateInert();
    moodSync();
    const back = su.focusBack;
    su.focusBack = null;
    if (!modal.hidden || !cmodal.hidden) return;
    if (jv.open) { jvEl.focus(); return; }
    if (back && back !== document.body && document.contains(back) && !back.closest('[inert]')) back.focus();
    if (document.activeElement !== back) focusInput();
  }

  /** Schluessel aus dem Feld nehmen (nach dem Speichern, beim Schliessen).
      onlyBrain: nur den Gehirn-Schluessel (ein halb eingetragener Cloudflare-Token bleibt). */
  function clearKey(onlyBrain) {
    suInput.value = '';
    showKey(false);
    su.note = '';
    if (!onlyBrain) sbiClear();
  }

  function suFocus() {
    if (!suVisible()) return;
    if (su.jump) { // springen erst mit dem frischen Stand (sonst nach dem Laden); bis dahin im Fenster
      if (su.data && !su.loading) suJump();
      else if (su.where === 'modal' && !sdialog.contains(document.activeElement)) sdialog.focus();
      return;
    }
    const ae = document.activeElement;
    if (ae && ae !== sdialog && setupEl.contains(ae)) return; // schon drin (z.B. nach dem Sprung)
    const p = suSel();
    if (su.where === 'modal' && p && p.needsKey === false) sdialog.focus();
    else if (su.where === 'modal' && (!p || !p.hasKey || su.welcome)) suInput.focus();
    else if (su.where === 'modal') sdialog.focus();
  }

  function mountSetup(where) {
    const host = where === 'pane' ? byId('pane-gehirn') : sdialog;
    if (setupEl.parentElement !== host) host.append(setupEl);
    su.where = where;
    if (where === 'pane') su.welcome = false;
    setupEl.classList.toggle('in-pane', where === 'pane');
    renderSetup();
  }

  async function loadSetup() {
    const gen = ++su.gen;
    su.loading = true; // (auch mit alten Daten: ein Sprung zum Modell wartet auf den frischen Stand)
    if (!su.data) renderSetup();
    const d = normSetup(await getJson('/api/setup'));
    if (gen !== su.gen) return;
    su.loading = false;
    su.data = d || su.data || fallbackSetup();
    if (!su.sel || !su.data.providers.some((p) => p.id === su.sel)) su.sel = suDefaultSel();
    renderSetup();
    if (su.jump) suJump();
  }

  /** Aus applyState: beim ersten Start ohne Schluessel begruessen; offenes Fenster aktuell halten
      (auch wenn das Modell anderswo gewechselt wurde, z.B. per /modell im Chat). */
  function setupState(prov, missing, modelSig) {
    const changed = su.lastProv !== null &&
      (su.lastProv !== prov || su.lastMissing !== missing || su.lastModel !== modelSig);
    su.lastProv = prov;
    su.lastMissing = missing;
    su.lastModel = modelSig;
    if (changed && suVisible() && !su.checking) loadSetup();
    // Auch das NICHT aktive Gehirn kann anderswo geaendert worden sein (anderes Fenster) – das sieht
    // man am Zustand nicht: offenes Fenster nach jedem Zustand kurz darauf frisch laden.
    else if (suVisible()) suRefreshSoon();
    if (missing && !su.autoShown && !ended) {
      su.autoShown = true;
      setTimeout(() => {
        const free = modal.hidden && cmodal.hidden && pmodal.hidden && smodal.hidden && fmodal.hidden && lbEl.hidden &&
          !jv.open && !tour.open;
        if (free && !ended && state.api_key_missing === true) openSetup(true);
      }, 300);
    }
  }

  /** Offenes Fenster frisch laden – aber nicht mitten in einem Klick, waehrend geprueft wird oder
      eine eigene Modell-Wahl unterwegs ist (deren Antwort bringt den Stand ohnehin mit). */
  function suRefreshSoon(ms) {
    clearTimeout(su.refreshTimer);
    su.refreshTimer = setTimeout(() => {
      if (!suVisible() || su.checking || ended) return;
      if (su.pointer || Object.keys(sm.busy).length || Object.keys(sm.timer).length) { suRefreshSoon(400); return; }
      loadSetup();
    }, ms == null ? 450 : ms);
  }
  setupEl.addEventListener('pointerdown', () => { su.pointer = true; });
  for (const t of ['pointerup', 'pointercancel']) window.addEventListener(t, () => { su.pointer = false; }, true);
  // zurueck in dieses Fenster (z.B. nach einer Aenderung im anderen): Stand auffrischen
  window.addEventListener('focus', () => { if (suVisible()) suRefreshSoon(0); });
  document.addEventListener('visibilitychange', () => { if (!document.hidden && suVisible()) suRefreshSoon(0); });

  // ---------- Darstellen ----------
  function renderSetup() {
    const n = kiName();
    const d = su.data;
    const pane = su.where === 'pane';
    setupEl.classList.toggle('welcome', su.welcome);
    byId('su-hero').hidden = !su.welcome;
    byId('su-ic').hidden = su.welcome;
    byId('su-title').textContent = su.welcome ? 'Hallo! Ich bin ' + n + '.' : 'Gehirn & Schlüssel';
    byId('su-sub').textContent = su.welcome
      ? 'Damit ich denken kann, brauche ich einen Schlüssel für mein Gehirn. Das dauert nur eine Minute. ' +
        'Oder ganz ohne Schlüssel: Ollama – kostenlos auf deinem PC.'
      : 'Womit ' + n + ' denkt – und der passende Schlüssel dafür.';
    byId('su-close').hidden = pane;
    byId('su-later').hidden = pane;
    byId('su-loading').hidden = !(su.loading && !d);
    if (d && !su.sel) su.sel = suDefaultSel();
    const box = byId('su-provs');
    const ae = document.activeElement;
    const focusId = ae && box.contains(ae) ? ae.dataset.id : '';
    box.replaceChildren();
    if (d) for (const p of d.providers) box.append(suCard(p, d));
    if (focusId) {
      const card = [...box.children].find((c) => c.dataset.id === focusId);
      if (card) card.focus({ preventScroll: true });
    }
    const p = suSel();
    const keyless = !!(p && p.needsKey === false);
    setupEl.querySelector('.su-key').hidden = keyless;
    byId('su-steps').hidden = keyless;
    const where = byId('su-where');
    where.hidden = !p || !p.url || keyless;
    if (p && p.url) {
      where.href = p.url;
      where.title = 'Öffnet die Seite von ' + suShort(p) + ' im Browser';
    }
    suInput.readOnly = su.checking;
    renderModel();
    renderOllama();
    renderSteps(p);
    renderSuHint();
    renderSuGo();
    renderSuResult();
    renderBilder();
  }

  function suCard(p, d) {
    const on = p.id === su.sel;
    const b = h('button', 'su-prov sp-' + p.id + (on ? ' selected' : ''));
    b.type = 'button';
    b.setAttribute('role', 'radio');
    b.setAttribute('aria-checked', on ? 'true' : 'false');
    b.tabIndex = on ? 0 : -1;
    b.disabled = su.checking;
    b.dataset.id = p.id;
    const ic = h('span', 'sp-ic');
    ic.append(icon(pick(SU_ICON, p.id) || 'sparkles'));
    const main = h('span', 'sp-main');
    const top = h('span', 'sp-top');
    top.append(h('span', 'sp-name', p.name));
    if (p.id === 'deepseek') top.append(h('span', 'sp-badge rec', 'Empfohlen'));
    if (p.needsKey === false) top.append(h('span', 'sp-badge free', 'kostenlos'));
    if (p.id === d.provider && (p.hasKey || p.needsKey === false)) top.append(h('span', 'sp-badge now', 'aktiv'));
    main.append(top);
    if (p.info) main.append(h('span', 'sp-info', p.info));
    const mName = smShownName(p);
    if (mName) {
      const m = h('span', 'sp-model');
      m.append(icon('cpu'), h('span', null, mName));
      main.append(m);
    }
    const k = h('span', 'sp-key' + (p.hasKey ? ' ok' : ''));
    if (p.needsKey === false) k.append(icon('checkCircle'), h('span', null, 'kein Schlüssel nötig'));
    else k.append(icon(p.hasKey ? 'checkCircle' : 'key'),
      h('span', null, p.hasKey ? 'Schlüssel gespeichert' : 'noch kein Schlüssel'));
    if (p.hasKey && p.hint) k.append(h('span', 'sp-hint', '(' + p.hint + ')'));
    main.append(k);
    const chk = h('span', 'sp-check');
    chk.append(icon('check'));
    b.append(ic, main, chk);
    b.addEventListener('click', () => suPick(p.id, false));
    return b;
  }

  function suPick(id, keyboard) {
    if (su.checking || id === su.sel) return;
    su.sel = id;
    su.note = '';
    su.result = null;
    renderSetup();
    if (keyboard) {
      const card = [...byId('su-provs').children].find((c) => c.dataset.id === id);
      if (card) card.focus();
    }
  }
  byId('su-provs').addEventListener('keydown', (e) => arrowRadio(e, byId('su-provs'), (b) => suPick(b.dataset.id, true)));

  // ---------- Modell & Denk-Tiefe (je Gehirn; speichert sofort ueber /api/modell) ----------
  // Gezeigt wird der Bereich fuer das oben ausgewaehlte Gehirn. Ist es nicht das aktive, ist er
  // leicht abgeschwaecht: die Auswahl gilt, sobald dieses Gehirn benutzt wird.
  const sm = {
    want: Object.create(null),   // Gehirn -> {model, denken}: gewaehlt, aber noch nicht bestaetigt
    busy: Object.create(null),   // Gehirn -> true, solange eine Anfrage laeuft
    timer: Object.create(null),  // Gehirn -> Verzoegerung (Pfeiltasten: erst speichern, wenn man stehen bleibt)
    toastEl: null,               // letzte Meldung "Eingestellt: …" (eine neue ersetzt sie)
  };
  function smToast(text, kind, ms) {
    if (sm.toastEl) sm.toastEl.remove();
    toast(text, kind, ms);
    sm.toastEl = byId('toasts').lastElementChild;
  }
  const smGroup = (pid) => (su.data && su.data.modelle ? pick(su.data.modelle, pid) || null : null);
  /** Was gerade gewaehlt ist (die noch nicht bestaetigte Auswahl hat Vorrang). */
  function smCur(pid) {
    const g = smGroup(pid);
    const w = pick(sm.want, pid);
    return { model: w ? w.model : g ? g.model : '', denken: w ? w.denken : g ? g.denken : '' };
  }
  const smFind = (list, id) => list.find((x) => x.id === id) || null;
  /** Anzeige-Name fuer die Gehirn-Karte, z.B. "Claude Sonnet 5.5 - schnell". */
  function smShownName(p) {
    const g = smGroup(p.id);
    if (!g || !pick(sm.want, p.id)) return p.modelName;
    const c = smCur(p.id);
    const m = smFind(g.models, c.model);
    const t = smFind(g.depths, c.denken);
    return (m ? m.name : c.model) + (t ? ' - ' + t.name : '');
  }

  function renderModel() {
    const sec = byId('su-model');
    const body = byId('su-body');
    // Reihenfolge: normal gleich nach der Gehirn-Wahl; bei der Begruessung zuerst der Schluessel
    const before = su.welcome ? null : body.querySelector('.su-key');
    if (before ? sec.nextElementSibling !== before : body.lastElementChild !== sec) body.insertBefore(sec, before);
    const p = suSel();
    const g = p ? smGroup(p.id) : null;
    sec.hidden = !g;
    byId('su-input-label').textContent = (g && !su.welcome ? '3' : '2') + '. Schlüssel einfügen';
    byId('su-model-label').textContent = p && p.needsKey === false ? '3. Denk-Tiefe'
      : (su.welcome ? '3' : '2') + '. Modell & Denk-Tiefe';
    if (!g) return;
    const ae = document.activeElement;
    const focusKey = ae && sec.contains(ae) ? ae.dataset.sm || '' : '';
    const name = suShort(p);
    const active = p.id === su.data.provider;
    // Laeuft das aktive Gehirn ueberhaupt (Schluessel da / keiner noetig)? Beim Erststart ohne Schluessel ist
    // nichts aktiv - dann kein verwirrendes "ist gerade nicht aktiv" fuer das gewaehlte Gehirn.
    const aktivP = (su.data.providers || []).find((x) => x.id === su.data.provider);
    const aktivLaeuft = !!aktivP && (aktivP.hasKey || aktivP.needsKey === false);
    sec.classList.toggle('inactive', !active && aktivLaeuft);
    sec.dataset.provider = p.id;
    byId('sm-for').textContent = active && aktivLaeuft ? 'für ' + name + ' · aktiv' : 'für ' + name;
    byId('sm-inactive').hidden = active || !aktivLaeuft;
    byId('sm-inactive-text').textContent = name + ' ist gerade nicht aktiv – die Auswahl gilt, sobald du dieses Gehirn nutzt.';
    byId('sm-saving').hidden = !pick(sm.busy, p.id);
    const cur = smCur(p.id);

    // Modell-Kacheln
    const tiles = byId('sm-models');
    tiles.setAttribute('aria-label', 'Modell für ' + name);
    tiles.replaceChildren();
    const hasModel = g.models.some((m) => m.id === cur.model);
    g.models.forEach((m, i) => {
      const on = m.id === cur.model;
      const b = h('button', 'sm-tile' + (on ? ' selected' : ''));
      b.type = 'button';
      b.setAttribute('role', 'radio');
      b.setAttribute('aria-checked', on ? 'true' : 'false');
      b.tabIndex = on || (!hasModel && i === 0) ? 0 : -1;
      b.dataset.id = m.id;
      b.dataset.sm = 'model:' + m.id;
      b.append(h('span', 'sm-name', m.name));
      if (m.info) b.append(h('span', 'sm-info', m.info));
      if (m.tempo || m.preis) { // "Tempo: … · Preis" – umbrechen lieber am Trenner als mitten im Preis
        const meta = h('span', 'sm-meta');
        if (m.tempo) meta.append(h('span', null, 'Tempo: ' + m.tempo + (m.preis ? ' ·' : '')), m.preis ? ' ' : '');
        if (m.preis) meta.append(h('span', null, m.preis));
        b.append(meta);
      }
      const chk = h('span', 'sp-check');
      chk.append(icon('check'));
      b.append(chk);
      b.addEventListener('click', () => smPick(p.id, 'model', m.id, false));
      tiles.append(b);
    });
    tiles.hidden = !g.models.length;
    byId('sm-models-label').hidden = !g.models.length;

    // Denk-Tiefe als Segment-Leiste
    const seg = byId('sm-depth');
    seg.setAttribute('aria-label', 'Denk-Tiefe für ' + name);
    seg.replaceChildren();
    const hasDepth = g.depths.some((t) => t.id === cur.denken);
    g.depths.forEach((t, i) => {
      const on = t.id === cur.denken;
      const b = h('button', 'segctl-btn sm-seg', t.name);
      b.type = 'button';
      b.setAttribute('role', 'radio');
      b.setAttribute('aria-checked', on ? 'true' : 'false');
      b.tabIndex = on || (!hasDepth && i === 0) ? 0 : -1;
      if (t.info) b.title = t.info;
      b.dataset.id = t.id;
      b.dataset.sm = 'depth:' + t.id;
      b.addEventListener('click', () => smPick(p.id, 'denken', t.id, false));
      seg.append(b);
    });
    seg.hidden = !g.depths.length;
    byId('sm-depth-label').hidden = !g.depths.length;
    const info = byId('sm-depth-info');
    const t = smFind(g.depths, cur.denken);
    info.replaceChildren();
    if (t) info.append(h('b', null, t.name), t.info ? ': ' + t.info : '');
    info.hidden = !t;

    if (focusKey) {
      const el = [...sec.querySelectorAll('[data-sm]')].find((x) => x.dataset.sm === focusKey);
      if (el) el.focus({ preventScroll: true });
    }
  }

  function smPick(pid, kind, id, keyboard) {
    if (!smGroup(pid)) return;
    const cur = smCur(pid);
    if (cur[kind] === id) return;
    sm.want[pid] = Object.assign({}, cur, { [kind]: id });
    renderModel();
    renderSuCardsOnly();
    clearTimeout(pick(sm.timer, pid));
    sm.timer[pid] = setTimeout(() => { delete sm.timer[pid]; smSave(pid); }, keyboard ? 450 : 0);
  }

  /** Nur die Gehirn-Karten neu (zeigen das gewaehlte Modell), Fokus bleibt. */
  function renderSuCardsOnly() {
    const box = byId('su-provs');
    if (!su.data || !box.childElementCount) return;
    for (const c of box.children) {
      const p = su.data.providers.find((x) => x.id === c.dataset.id);
      const line = p && c.querySelector('.sp-model > span:last-child');
      if (line) line.textContent = smShownName(p);
    }
  }

  /** Auswahl an die KI schicken – immer nur eine Anfrage je Gehirn, die neueste Auswahl gewinnt. */
  async function smSave(pid) {
    if (pick(sm.busy, pid)) return; // laeuft schon – danach wird nachgezogen
    const w = pick(sm.want, pid);
    if (!w) return;
    const g = smGroup(pid);
    if (g && g.model === w.model && g.denken === w.denken) { // wieder beim alten angekommen
      delete sm.want[pid];
      renderModel();
      renderSuCardsOnly();
      return;
    }
    sm.busy[pid] = true;
    renderModel();
    // Nur schicken, was wirklich geaendert wurde: eine reine Denk-Tiefen-Wahl laesst das Modell
    // unangetastet (auch ein eigenes aus settings.toml und eines, das ein anderes Fenster gerade gewaehlt hat).
    const body = { provider: pid };
    if (w.model && (!g || w.model !== g.model)) body.model = w.model;
    if (w.denken && (!g || w.denken !== g.denken)) body.denken = w.denken;
    const r = await post('/api/modell', body);
    delete sm.busy[pid];
    const latest = pick(sm.want, pid);
    const newer = latest && (latest.model !== w.model || latest.denken !== w.denken);
    const brain = su.data && su.data.providers.find((p) => p.id === pid);
    if (r.ok) {
      su.gen++; // eine noch laufende (aeltere) Abfrage von /api/setup zaehlt nicht mehr
      const d = normSetup(r.setup);
      if (d) {
        su.data = d;
        su.loading = false;
        if (!d.providers.some((p) => p.id === su.sel)) su.sel = suDefaultSel();
      } else if (g) {
        g.model = w.model;
        g.denken = w.denken;
        loadSetup();
      }
      if (newer) {
        if (!pick(sm.timer, pid)) smSave(pid);
      } else {
        delete sm.want[pid];
        let msg = str(r.message).trim() || 'Gespeichert.';
        if (su.data && pid !== su.data.provider && brain) msg += ' Gilt, sobald du ' + suShort(brain) + ' nutzt.';
        smToast('Eingestellt: ' + msg, 'ok', /Achtung/.test(msg) ? 6500 : 4000);
      }
    } else {
      // nichts geaendert: zurueck zur gespeicherten Auswahl
      delete sm.want[pid];
      clearTimeout(pick(sm.timer, pid));
      delete sm.timer[pid];
      let err = str(r.error).trim() || 'Das hat nicht geklappt.';
      if (!/[.!?]$/.test(err)) err += '.';
      smToast(err + ' Die Einstellung bleibt, wie sie war.', 'error', 6000);
    }
    if (su.data) renderSetup();
    if (su.jump && !su.loading) suJump();
  }

  for (const [gid, kind] of [['sm-models', 'model'], ['sm-depth', 'denken']]) {
    const group = byId(gid);
    group.addEventListener('keydown', (e) => {
      const pid = byId('su-model').dataset.provider;
      if (e.key === 'Home' || e.key === 'End') { // erste/letzte Wahl
        const items = [...group.querySelectorAll('[role="radio"]')];
        if (!items.length || !items.includes(document.activeElement)) return;
        e.preventDefault();
        const b = e.key === 'Home' ? items[0] : items[items.length - 1];
        b.focus();
        smPick(pid, kind, b.dataset.id, true);
        return;
      }
      arrowRadio(e, group, (b) => smPick(pid, kind, b.dataset.id, true));
    });
  }

  /** Zum Bereich "Modell & Denk-Tiefe" springen (Klick auf das Modell in Kopfzeile/Seitenleiste). */
  function suJump() {
    if (!su.jump || !suVisible()) return;
    su.jump = '';
    const sec = byId('su-model');
    const so = byId('su-ollama');
    if (!so.hidden) { // Ollama: zu "Modelle auf deinem PC"
      so.scrollIntoView({ block: 'nearest' });
      const t = so.querySelector('.sm-tile[tabindex="0"]') || byId('so-refresh');
      t.focus({ preventScroll: true });
      return;
    }
    if (sec.hidden) { suFocus(); return; }
    const scroller = su.where === 'pane' ? byId('pn-body') : byId('su-body');
    const box = scroller.getBoundingClientRect();
    const r = sec.getBoundingClientRect();
    if (r.top < box.top || r.bottom > box.bottom) scroller.scrollTop += r.top - box.top - 8;
    const tile = sec.querySelector('.sm-tile[tabindex="0"]') || sec.querySelector('[role="radio"][tabindex="0"]');
    if (tile) tile.focus({ preventScroll: true });
    sec.classList.remove('flash');
    void sec.offsetWidth; // Animation neu starten
    sec.classList.add('flash');
    setTimeout(() => sec.classList.remove('flash'), 1400);
  }

  function renderSteps(p) {
    const ol = byId('su-steps');
    ol.replaceChildren();
    if (!p) return;
    const li = (...parts) => {
      const l = h('li');
      l.append(...parts);
      ol.append(l);
    };
    const b = (t) => h('b', null, t);
    let page = 'Seite von ' + suShort(p);
    if (p.url) {
      page = h('a', null, page);
      page.href = p.url;
      page.target = '_blank';
      page.rel = 'noopener';
    }
    li('Öffne die ', page, ' und melde dich an.');
    li('Klicke auf ', b(p.id === 'gemini' ? '„API-Schlüssel erstellen“ (Create API key)' : '„Create new API key“'), '.');
    li('Kopiere den Schlüssel und füge ihn hier oben ein.');
    if (p.id === 'deepseek') li('Lade unter ', b('„Top up“'), ' etwas Guthaben auf – ohne Guthaben kann ich nicht antworten.');
    else if (p.id === 'gemini') li('Zum Ausprobieren reicht der kostenlose Zugang (mit Grenzen pro Minute und Tag). Mehr geht, wenn du in AI Studio die ', b('Abrechnung'), ' einrichtest.');
    else if (p.id === 'openai') li('Lade bei OpenAI unter ', b('Billing'), ' etwas Guthaben auf – ohne Guthaben antwortet ChatGPT nicht.');
    else if (p.id === 'abliteration') li('Lade auf ', b('abliteration.ai'), ' etwas Guthaben auf – ohne Guthaben antwortet das Modell nicht. Der Schlüssel beginnt mit „ak_“.');
    else if (p.id === 'venice') li('Erstelle unter ', b('venice.ai → Settings → API'), ' einen Schlüssel und lade etwas Guthaben auf. Venice-Schlüssel haben kein festes Präfix – füge ihn einfach hier ein, während Venice AI ausgewählt ist.');
    else if (p.id === 'openrouter') li('Erstelle unter ', b('openrouter.ai/keys'), ' einen Schlüssel (beginnt mit „sk-or-“). Gratis-Modelle sind nach ANFRAGEN pro Tag begrenzt (50, bzw. 1000 nach einmaligem 10-$-Kauf) – kein fester Token-Topf. Füge den Schlüssel hier ein, während OpenRouter ausgewählt ist.');
    else if (p.id === 'groq') li('Erstelle unter ', b('console.groq.com/keys'), ' einen Schlüssel (beginnt mit „gsk_“). Groq ist gratis, sehr schnell und nutzt Werkzeuge. Füge ihn hier ein, während Groq ausgewählt ist.');
    else if (p.id === 'grok') li('Erstelle unter ', b('console.x.ai'), ' einen Schlüssel (beginnt mit „xai-“) und lade bei xAI etwas Guthaben auf. Standard-Modell ist grok-4.7; günstiger geht grok-4.3. Füge den Schlüssel hier ein, während Grok ausgewählt ist.');
    else if (p.id === 'nvidia') li('Erstelle unter ', b('build.nvidia.com'), ' einen Schlüssel (beginnt mit „nvapi-“). NVIDIAs Nemotron-Modelle sind gratis nutzbar (nach Anfragen begrenzt) und werkzeugfähig. Standard ist Nemotron 3.5 Super (120B). Füge den Schlüssel hier ein, während NVIDIA ausgewählt ist.');
    else if (p.id === 'ionos') li('Erstelle im ', b('IONOS Token-Manager'), ' (Data Center Designer → Management) einen Token und füge ihn hier ein, während IONOS ausgewählt ist. Offene Modelle wie gpt-oss-120b oder Llama; der Token hat kein festes Präfix.');
    else if (p.id === 'nanogpt') li('Erstelle unter ', b('nano-gpt.com → API'), ' einen Schlüssel und lade Guthaben auf – das geht ', b('per Google Pay oder Karte (Stripe)'), ' oder Krypto, kein Krypto-Zwang (erste Kartenzahlung ab 1 $, danach ab 5 $). Der Schlüssel hat kein festes Präfix – füge ihn hier ein, während NanoGPT ausgewählt ist.');
    else if (p.id === 'claude') li('Guthaben (Credits) lädst du unter ', b('„Billing“'), ' auf.');
  }

  /** Was der Knopf gerade tut: neuen Schluessel pruefen oder nur das Gehirn wechseln. */
  function suAction() {
    const p = suSel();
    if (!p || !su.data) return null;
    if (p.needsKey === false) return p.id !== su.data.provider ? { label: 'Zu ' + suShort(p) + ' wechseln', body: { provider: p.id } } : null;
    const key = suInput.value.trim();
    if (key) return { label: 'Prüfen & speichern', body: { provider: p.id, api_key: key } };
    if (p.hasKey && p.id !== su.data.provider) return { label: 'Zu ' + suShort(p) + ' wechseln', body: { provider: p.id } };
    return null;
  }

  function renderSuHint() {
    const el = byId('su-hint');
    const p = suSel();
    const v = suInput.value.trim();
    let text = 'Wird nur auf deinem PC gespeichert – nie im Chat.';
    let cls = '';
    if (su.note) { text = su.note; cls = 'note'; }
    else if (v && !/^sk-/.test(v)) { text = 'Ein Schlüssel beginnt normalerweise mit „sk-“.'; cls = 'warn'; }
    else if (!v && p && p.hasKey) text = 'Schon gespeichert. Zum Ersetzen einfach einen neuen Schlüssel einfügen.';
    el.className = 'su-hint' + (cls ? ' ' + cls : '');
    el.textContent = text;
  }

  function renderSuGo() {
    const act = suAction();
    // Modell & Denk-Tiefe sind schon gespeichert: ohne Schluessel im Feld / Wechsel gibt es nichts
    // mehr zu bestaetigen -> nur "Schliessen" (ein "Abbrechen" wuerde nichts rueckgaengig machen).
    const idle = !act && !su.checking && !su.welcome;
    const later = byId('su-later');
    later.textContent = su.welcome ? 'Später' : idle ? 'Schließen' : 'Abbrechen';
    const hadFocus = document.activeElement === suGo;
    suGo.hidden = idle;
    if (hadFocus && idle) (later.hidden ? suInput : later).focus({ preventScroll: true }); // Knopf verschwindet
    suGo.disabled = su.checking || !act;
    suGo.setAttribute('aria-busy', su.checking ? 'true' : 'false');
    if (su.checking) suGo.replaceChildren(h('span', 'spinner'), h('span', null, 'Prüfe …'));
    else suGo.replaceChildren(h('span', null, act ? act.label : 'Prüfen & speichern'));
  }

  function renderSuResult() {
    const box = byId('su-result');
    box.replaceChildren();
    const r = su.result;
    box.hidden = !r;
    if (!r) return;
    box.className = 'su-result ' + (r.ok ? 'ok' : 'error');
    box.setAttribute('role', r.ok ? 'status' : 'alert');
    const ic = h('span', 'sr-ic');
    ic.append(icon(r.ok ? 'checkCircle' : 'alertCircle'));
    const body = h('div', 'sr-body');
    body.append(h('div', 'sr-title', r.ok ? (su.welcome ? 'Geschafft – ich kann denken!' : 'Gespeichert') : 'Das hat nicht geklappt'),
      h('div', 'sr-text', r.text));
    const btns = h('div', 'sr-btns');
    if (r.ok && su.welcome && su.where === 'modal') {
      const go = h('button', 'btn primary', 'Los geht’s!');
      go.type = 'button';
      go.id = 'su-start';
      go.addEventListener('click', closeSetup);
      btns.append(go);
    }
    if (!r.ok && r.kind === 'balance') {
      const a = h('a', 'btn small primary');
      a.append(icon('external'), h('span', null, 'Guthaben aufladen'));
      a.href = pick(SU_TOPUP, r.provider) || SU_TOPUP.deepseek;
      a.target = '_blank';
      a.rel = 'noopener';
      btns.append(a);
    }
    if (!r.ok && (r.kind === 'ollama_offline' || r.kind === 'ollama_missing')) {
      if (r.kind === 'ollama_missing') {
        const a = h('a', 'btn small primary');
        a.append(icon('download'), h('span', null, 'Ollama herunterladen'));
        a.href = HL.OLLAMA_DOWNLOAD;
        a.target = '_blank';
        a.rel = 'noopener';
        btns.append(a);
      } else {
        const st = h('button', 'btn small primary');
        st.type = 'button';
        st.append(icon('play'), h('span', null, 'Ollama starten'));
        st.addEventListener('click', () => soStart());
        btns.append(st);
      }
      const f = h('button', 'btn small secondary', 'Trotzdem wechseln');
      f.type = 'button';
      f.title = 'Ollama trotzdem als Gehirn nehmen – du startest es gleich selbst';
      f.addEventListener('click', () => suSubmit(true));
      btns.append(f);
    }
    if (!r.ok && (r.kind === 'network' || r.kind === 'server') && r.withKey) {
      const f = h('button', 'btn small secondary', 'Trotzdem speichern');
      f.type = 'button';
      f.title = 'Ohne Prüfung speichern – falls gerade nur die Verbindung hakt';
      f.addEventListener('click', () => suSubmit(true));
      btns.append(f);
    }
    if (btns.childElementCount) body.append(btns);
    box.append(ic, body);
  }

  // ---------- Pruefen & speichern ----------
  async function suSubmit(force) {
    const act = suAction();
    if (!act || su.checking) return;
    const body = Object.assign({}, act.body);
    if (force) body.force = true;
    const prov = body.provider;
    su.checking = true;
    su.result = null;
    clearTimeout(su.closeTimer);
    renderSetup();
    moodSync();
    const gen = ++su.reqGen;
    const r = await post('/api/setup', body);
    if (gen !== su.reqGen) return;
    su.checking = false;
    const visible = suVisible();
    if (r.ok) {
      clearKey(true);
      const d = normSetup(r.setup);
      if (d) su.data = d;
      su.sel = suDefaultSel();
      su.result = { ok: true, text: str(r.message).trim() || 'Gespeichert.' };
      sphere.settle();
      if (!visible) toast(su.result.text, 'ok', 4500);
      // Ollama: offen lassen (evtl. muss noch ein Modell heruntergeladen werden)
      else if (su.where === 'modal' && prov !== 'ollama') su.closeTimer = setTimeout(closeSetup, su.welcome ? 2800 : 1600);
      if (prov === 'ollama') soLoad(true);
    } else {
      su.result = {
        ok: false, kind: str(r.kind), provider: prov, withKey: !!body.api_key,
        text: str(r.error).trim() || 'Der Schlüssel konnte nicht gespeichert werden.',
      };
      sphere.flicker();
      if (!visible) toast(su.result.text, 'error', 5000);
    }
    renderSetup();
    moodSync();
    if (!visible) return;
    if (r.ok && byId('su-start')) byId('su-start').focus();
    else if (!r.ok) {
      const btn = byId('su-result').querySelector('.btn');
      (btn || suInput).focus();
    }
  }

  function showKey(on) {
    suInput.type = on ? 'text' : 'password';
    const b = byId('su-eye');
    b.setAttribute('aria-pressed', on ? 'true' : 'false');
    b.setAttribute('aria-label', on ? 'Schlüssel verbergen' : 'Schlüssel anzeigen');
    b.title = on ? 'Schlüssel verbergen' : 'Schlüssel anzeigen';
    b.replaceChildren(icon(on ? 'eyeOff' : 'eye'));
  }

  /** Eingefuegter Schluessel passt zum anderen Gehirn? (sk-ant-… = Claude) – dann umschalten. */
  function suDetect() {
    const v = suInput.value.trim();
    if (v.length < 20 || !su.data) return;
    const want = /^sk-ant-/.test(v) ? 'claude' : /^(AQ\.|AIza)/.test(v) ? 'gemini' : /^ak_/.test(v) ? 'abliteration' : /^sk-(proj|svcacct|admin)-/.test(v) ? 'openai' : /^sk-or-/.test(v) ? 'openrouter' : /^gsk_/.test(v) ? 'groq' : /^xai-/.test(v) ? 'grok' : /^nvapi-/.test(v) ? 'nvidia' : /^sk-/.test(v) ? 'deepseek' : '';
    const p = want && su.data.providers.find((x) => x.id === want);
    if (!p || want === su.sel) return;
    su.sel = want;
    su.note = 'Das ist ein Schlüssel für ' + suShort(p) + ' – ich habe „' + p.name + '“ ausgewählt.';
    renderSetup();
  }

  suInput.addEventListener('input', () => {
    su.note = '';
    if (su.result) { su.result = null; renderSuResult(); }
    suDetect();
    renderSuHint();
    renderSuGo();
  });
  suInput.addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.isComposing) { e.preventDefault(); suSubmit(false); }
  });
  byId('su-eye').addEventListener('click', () => showKey(suInput.type === 'password'));
  suGo.addEventListener('click', () => suSubmit(false));
  byId('su-close').addEventListener('click', closeSetup);
  byId('su-later').addEventListener('click', closeSetup);
  /** Maus-Klick zu kurz nach dem Oeffnen oder Teil eines Doppelklicks (z.B. auf den Modell-Chip)? */
  const suTooSoon = (e) => !!(e && e.detail) && (e.detail > 1 || performance.now() - su.openedAt < 400);
  smodal.addEventListener('mousedown', (e) => {
    if (e.target !== smodal) return;
    e.preventDefault(); // Fokus bleibt im Fenster
    if (!su.checking && !suTooSoon(e)) closeSetup();
  });
  function setupKey(e) {
    if (e.key === 'Escape') { e.preventDefault(); closeSetup(); return; }
    if (e.key === 'F2') { e.preventDefault(); return; }
    if (e.key === 'Tab') trapTab(e, sdialog);
  }
  // Gehirn-Karte und Modell in der Kopfzeile: beim Modell-Bereich oeffnen (ohne Schluessel: beim Schluessel)
  byId('sb-brain').addEventListener('click', () => openSetup(false, state.api_key_missing === true ? '' : 'modell'));
  byId('tb-model').addEventListener('click', () => openSetup(false, 'modell'));
  byId('key-bar-btn').addEventListener('click', () => openSetup(true));

  // ---------- Ollama (kostenlos, auf dem PC): Stand, Modelle, Herunterladen ----------
  //  GET  /api/ollama -> {laeuft, version, installiert, adresse, modelle:[{name, werkzeuge, sieht_bilder, aktiv}],
  //                       empfohlen:[{id, name, info, groesse, ram, installiert}], laden, fehler}
  //  POST /api/ollama/laden {model} – Fortschritt als Ereignis "ollama_pull"; /api/ollama/abbrechen
  //  POST /api/ollama/adresse {adresse}; POST /api/ollama/starten; Modell waehlen: POST /api/modell
  const so = {
    data: null, loading: false, gen: 0, loadedAt: 0,
    pull: null,        // laufendes Herunterladen {model, text, prozent, erledigt, gesamt}
    picking: '',       // Modell, das gerade gewaehlt wird
    busy: '',          // 'start' | 'adresse' | 'laden'
    pollTimer: 0,
  };
  const soVisible = () => suVisible() && !!suSel() && suSel().needsKey === false;

  async function soLoad(quiet) {
    const gen = ++so.gen;
    so.loading = true;
    if (!quiet) renderOllama();
    const d = HL.normOllama(await getJson('/api/ollama'));
    if (gen !== so.gen) return;
    so.loading = false;
    so.loadedAt = performance.now();
    if (d) {
      so.data = d;
      if (d.laden) so.pull = d.laden;
      else if (so.pull && !so.pull.fertig && !so.busy) so.pull = null;
    }
    renderOllama();
  }

  /** Aus dem Zustand (z.B. neues Fenster): laeuft gerade ein Download? */
  function soStatePull(raw) {
    const p = HL.normPull(raw);
    if (p) { if (!so.pull || so.pull.model !== p.model) { so.pull = p; if (soVisible()) renderOllama(); } }
    else if (so.pull && !so.busy && raw === null && soVisible()) { so.pull = null; renderOllama(); }
  }

  /** Ereignis "ollama_pull": Fortschritt (die Zeile wird nur aufgefrischt, nicht neu gebaut). */
  function soOnPull(ev) {
    const p = HL.normPull(ev);
    if (!p) return;
    if (!p.fertig) {
      so.pull = p;
      if (!soVisible()) return;
      const row = [...byId('so-rec').querySelectorAll('[data-model]')].find((r) => r.dataset.model === p.model);
      if (row && row.querySelector('.so-bar')) soFillBar(row, p);
      else renderOllama();
      return;
    }
    so.pull = null;
    so.busy = so.busy === 'laden' ? '' : so.busy;
    if (p.ok) toast(p.text || ('„' + p.model + '“ ist heruntergeladen.'), 'ok', 5000);
    else if (p.abgebrochen) toast('Herunterladen abgebrochen.', 'info', 3500);
    else toast(p.fehler || 'Das Herunterladen hat nicht geklappt.', 'error', 7000);
    if (soVisible()) soLoad(true);
    if (suVisible()) loadSetup();
  }

  function soFillBar(row, p) {
    const bar = row.querySelector('.so-bar');
    const fill = bar.firstElementChild;
    const pz = p.prozent == null ? null : Math.floor(p.prozent);
    bar.classList.toggle('busy', pz == null);
    fill.style.width = pz == null ? '' : pz + '%';
    if (pz == null) bar.removeAttribute('aria-valuenow');
    else bar.setAttribute('aria-valuenow', String(pz));
    row.querySelector('.so-ptext').textContent = HL.pullText(p);
  }

  function renderOllama() {
    const sec = byId('su-ollama');
    const show = !!(su.data && suSel() && suSel().needsKey === false);
    sec.hidden = !show;
    if (!show) return;
    if (!so.data && !so.loading) { soLoad(); return; }
    if (so.data && !so.loading && performance.now() - so.loadedAt > 15000) soLoad(true); // Stand auffrischen
    const d = so.data;
    const ae = document.activeElement;
    const focusKey = ae && sec.contains(ae) ? ae.dataset.so || '' : '';
    byId('so-refresh').disabled = so.loading;

    // Stand
    const st = byId('so-status');
    st.replaceChildren();
    const acts = byId('so-actions');
    acts.replaceChildren();
    let kind = 'wait';
    if (!d) st.append(h('span', 'spinner'), h('span', null, 'Ich schaue nach, ob Ollama läuft …'));
    else if (d.laeuft) {
      kind = 'ok';
      st.append(icon('checkCircle'), h('span', null, (d.openai ? 'Der Server läuft' : 'Ollama läuft') +
        (d.version ? ' (Version ' + d.version + ')' : '') + (d.adresse && !/^http:\/\/localhost:11434$/.test(d.adresse) ? ' – ' + d.adresse : '') + '.'));
    } else if (d.installiert === false) {
      kind = 'warn';
      st.append(icon('alert'), h('span', null, 'Ollama ist noch nicht installiert. Es ist kostenlos – lade es herunter, ' +
        'installiere es und klicke dann auf „Neu prüfen“.'));
      const a = h('a', 'btn small primary');
      a.append(icon('download'), h('span', null, 'Ollama herunterladen'));
      a.href = HL.OLLAMA_DOWNLOAD;
      a.target = '_blank';
      a.rel = 'noopener';
      a.dataset.so = 'download';
      acts.append(a);
    } else {
      kind = 'warn';
      st.append(icon('alert'), h('span', null, 'Ollama ist nicht gestartet' + (d.adresse ? ' (' + d.adresse + ')' : '') +
        '. Starte es – unter Windows im Startmenü „Ollama“ öffnen.'));
      const b = h('button', 'btn small primary');
      b.type = 'button';
      b.dataset.so = 'start';
      b.disabled = so.busy === 'start';
      b.append(so.busy === 'start' ? h('span', 'spinner') : icon('play'), h('span', null, 'Ollama starten'));
      b.addEventListener('click', soStart);
      const a = h('a', 'btn small ghost');
      a.append(icon('external'), h('span', null, 'Noch nicht installiert?'));
      a.href = HL.OLLAMA_DOWNLOAD;
      a.target = '_blank';
      a.rel = 'noopener';
      acts.append(b, a);
    }
    st.className = 'so-status ' + kind;
    acts.hidden = !acts.childElementCount;

    // Modelle auf dem PC (Auswahl)
    const list = byId('so-models');
    list.replaceChildren();
    const models = d && d.laeuft ? d.modelle : [];
    const curName = so.picking || (models.find((m) => m.aktiv) || {}).name || '';
    const hasCur = models.some((m) => m.name === curName);
    models.forEach((m, i) => {
      const on = m.name === curName;
      const b = h('button', 'sm-tile so-tile' + (on ? ' selected' : ''));
      b.type = 'button';
      b.setAttribute('role', 'radio');
      b.setAttribute('aria-checked', on ? 'true' : 'false');
      b.tabIndex = on || (!hasCur && i === 0) ? 0 : -1;
      b.dataset.id = m.name;
      b.dataset.so = 'model:' + m.name;
      b.disabled = !!so.picking && !on;
      b.append(h('span', 'sm-name', m.anzeige));
      if (m.anzeige !== m.name) b.append(h('span', 'so-id', m.name));
      const badges = h('span', 'so-badges');
      if (m.werkzeuge === true) badges.append(soBadge('wrench', 'Werkzeuge', 'ok'));
      else if (m.werkzeuge === false) badges.append(soBadge('alert', 'ohne Werkzeuge', 'warn', 'Kann keine Dateien lesen, nicht im Web suchen und nichts am PC tun'));
      if (m.bilder === true) badges.append(soBadge('image', 'sieht Bilder'));
      if (m.denkt === true) badges.append(soBadge('brain', 'kann nachdenken'));
      if (m.groesse) badges.append(h('span', 'so-size', m.groesse));
      if (badges.childElementCount) b.append(badges);
      const chk = h('span', 'sp-check');
      chk.append(icon('check'));
      b.append(chk);
      b.addEventListener('click', () => soPick(m.name));
      list.append(b);
    });
    list.hidden = !models.length;
    byId('so-models-label').hidden = !(d && d.laeuft);
    byId('so-empty').hidden = !(d && d.laeuft && !models.length);

    // Empfohlen zum Herunterladen
    const rec = byId('so-rec');
    rec.replaceChildren();
    const recs = d ? d.empfohlen.slice() : [];
    if (so.pull && !recs.some((r) => r.id === so.pull.model)) recs.unshift({ id: so.pull.model, name: so.pull.model, info: '', groesse: '', ram: '' });
    for (const r of recs) rec.append(soRecRow(r, d));
    byId('so-rec-label').hidden = !recs.length;

    // Erweitert
    const adr = byId('so-adresse');
    if (document.activeElement !== adr && d && !adr.dataset.dirty) adr.value = d.adresse || '';
    byId('so-adresse-save').disabled = so.busy === 'adresse';
    byId('so-custom-go').disabled = !!so.pull || !(d && d.laeuft) || d.openai;

    if (focusKey) {
      const el = [...sec.querySelectorAll('[data-so]')].find((x) => x.dataset.so === focusKey);
      if (el && !el.disabled) el.focus({ preventScroll: true });
    }
  }

  function soBadge(ic, text, kind, title) {
    const b = h('span', 'so-badge' + (kind ? ' ' + kind : ''));
    b.append(icon(ic), h('span', null, text));
    if (title) b.title = title;
    return b;
  }

  function soRecRow(r, d) {
    const li = h('li', 'so-item');
    li.dataset.model = r.id;
    const main = h('div', 'so-main');
    const top = h('div', 'so-top');
    top.append(h('span', 'sm-name', r.name || r.id));
    if (r.name && r.name !== r.id) top.append(h('span', 'so-idchip', r.id));
    main.append(top);
    if (r.info) main.append(h('span', 'sm-info', r.info));
    const meta = [r.groesse, r.ram].filter(Boolean).join(' · ');
    if (meta || r.bilder) {
      const m = h('span', 'sm-meta', meta);
      main.append(m);
    }
    li.append(main);
    const pulling = so.pull && so.pull.model === r.id;
    if (pulling) {
      const prog = h('div', 'so-progress');
      const bar = h('div', 'so-bar');
      bar.setAttribute('role', 'progressbar');
      bar.setAttribute('aria-label', 'Herunterladen von ' + (r.name || r.id));
      bar.setAttribute('aria-valuemin', '0');
      bar.setAttribute('aria-valuemax', '100');
      bar.append(h('span'));
      prog.append(bar, h('span', 'so-ptext'));
      main.append(prog);
      const stop = h('button', 'btn small ghost so-btn', 'Abbrechen');
      stop.type = 'button';
      stop.dataset.so = 'stop:' + r.id;
      stop.addEventListener('click', soCancel);
      li.append(stop);
      soFillBar(li, so.pull);
    } else if (r.installiert) {
      const ok = h('span', 'so-have');
      ok.append(icon('checkCircle'), h('span', null, 'auf deinem PC'));
      li.append(ok);
    } else {
      const b = h('button', 'btn small secondary so-btn');
      b.type = 'button';
      b.dataset.so = 'pull:' + r.id;
      b.disabled = !!so.pull || !(d && d.laeuft) || !!(d && d.openai) || so.busy === 'laden';
      b.title = d && !d.laeuft ? 'Erst Ollama starten' : '';
      b.append(icon('download'), h('span', null, 'Herunterladen'));
      b.addEventListener('click', () => soPull(r.id));
      li.append(b);
    }
    return li;
  }

  async function soPull(model) {
    model = HL.ollamaName(model);
    if (!model || so.pull || so.busy) return;
    so.busy = 'laden';
    so.pull = { model, text: 'Starte …', prozent: null, erledigt: 0, gesamt: 0, fertig: false };
    renderOllama();
    const r = await post('/api/ollama/laden', { model });
    if (so.busy === 'laden') so.busy = '';
    if (!r.ok) {
      if (so.pull && so.pull.model === model) so.pull = null;
      toast(str(r.error).trim() || 'Das Herunterladen ließ sich nicht starten.', 'error', 6000);
    }
    renderOllama();
    const row = [...byId('so-rec').querySelectorAll('[data-model]')].find((x) => x.dataset.model === model);
    const stop = row && row.querySelector('.so-btn');
    if (stop) stop.focus({ preventScroll: true });
  }

  async function soCancel() {
    const r = await post('/api/ollama/abbrechen', {});
    if (!r.ok) soLoad(true);
  }

  async function soPick(name) {
    if (so.picking) return;
    const cur = so.data && so.data.modelle.find((m) => m.aktiv);
    if (cur && cur.name === name) return;
    so.picking = name;
    renderOllama();
    const r = await post('/api/modell', { provider: 'ollama', model: name });
    so.picking = '';
    if (r.ok) {
      let msg = str(r.message).trim() || 'Gespeichert.';
      if (su.data && su.data.provider !== 'ollama') msg += ' Gilt, sobald du Ollama nutzt.';
      const m = so.data && so.data.modelle.find((x) => x.name === name);
      if (m && m.werkzeuge === false) msg += ' Achtung: Dieses Modell kann keine Werkzeuge benutzen.';
      smToast('Eingestellt: ' + msg, 'ok', /Achtung/.test(msg) ? 6500 : 4000);
      if (so.data) for (const x of so.data.modelle) x.aktiv = x.name === name;
      const d = normSetup(r.setup);
      if (d) { su.gen++; su.data = d; su.loading = false; }
    } else {
      smToast((str(r.error).trim() || 'Das hat nicht geklappt.') + ' Die Einstellung bleibt, wie sie war.', 'error', 6000);
    }
    renderSetup();
  }

  async function soStart() {
    if (so.busy) return;
    so.busy = 'start';
    renderOllama();
    const r = await post('/api/ollama/starten', {});
    toast(str(r.ok ? r.message : r.error).trim() || (r.ok ? 'Ollama wird gestartet …' : 'Das hat nicht geklappt.'),
      r.ok ? 'info' : 'error', 5000);
    if (r.ok) { // Ollama braucht ein paar Sekunden – dann nachsehen
      let tries = 0;
      clearInterval(so.pollTimer);
      so.pollTimer = setInterval(async () => {
        tries += 1;
        await soLoad(true);
        if ((so.data && so.data.laeuft) || tries >= 8 || ended) {
          clearInterval(so.pollTimer);
          so.busy = '';
          renderOllama();
          if (su.result && su.result.kind === 'ollama_offline' && so.data && so.data.laeuft) {
            su.result = null;
            renderSetup();
          }
        }
      }, 2000);
    } else {
      so.busy = '';
      renderOllama();
    }
  }

  async function soSaveAddress() {
    if (so.busy) return;
    const input = byId('so-adresse');
    so.busy = 'adresse';
    renderOllama();
    const r = await post('/api/ollama/adresse', { adresse: input.value.trim() });
    so.busy = '';
    if (r.ok) {
      delete input.dataset.dirty;
      toast(str(r.message).trim() || 'Gespeichert.', 'ok', 3500);
      const d = HL.normOllama(r.ollama);
      if (d) { so.data = d; so.loadedAt = performance.now(); }
      else soLoad(true);
    } else toast(str(r.error).trim() || 'Die Adresse ist ungültig.', 'error', 6000);
    renderOllama();
  }

  async function soSaveToken() {
    if (so.busy) return;
    const adr = byId('so-adresse'); const tok = byId('so-token');
    if (!adr || !tok) return;
    so.busy = 'token'; renderOllama();
    const r = await post('/api/ollama/adresse', { adresse: adr.value.trim(), token: tok.value });
    so.busy = '';
    if (r.ok) {
      tok.value = '';   // nicht im Feld stehen lassen (wie ein Passwort)
      toast('Token gespeichert.', 'ok', 3000);
      const d = HL.normOllama(r.ollama);
      if (d) { so.data = d; so.loadedAt = performance.now(); }
    } else toast(str(r.error).trim() || 'Konnte das Token nicht speichern.', 'error', 6000);
    renderOllama();
  }

  byId('so-refresh').addEventListener('click', () => soLoad());
  byId('so-models').addEventListener('keydown', (e) => arrowRadio(e, byId('so-models'), (b) => soPick(b.dataset.id)));
  byId('so-adresse').addEventListener('input', (e) => { e.target.dataset.dirty = '1'; });
  byId('so-adresse').addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.isComposing) { e.preventDefault(); soSaveAddress(); }
  });
  byId('so-adresse-save').addEventListener('click', soSaveAddress);
  if (byId('so-token-save')) byId('so-token-save').addEventListener('click', soSaveToken);
  function soCustom() {
    const input = byId('so-custom');
    const name = HL.ollamaName(input.value);
    if (!name) { toast('Bitte einen Modellnamen eintragen, z.B. llama3.2:3b.', 'error', 4500); input.focus(); return; }
    input.value = '';
    soPull(name);
  }
  byId('so-custom-go').addEventListener('click', soCustom);
  byId('so-custom').addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.isComposing) { e.preventDefault(); soCustom(); }
  });

  // ---------- Bilder (optional): welcher Dienst malt Bilder? ----------
  //  /api/setup -> bilder: {anbieter: auto|horde|cloudflare, cloudflare: bool, aktiv: "AI Horde"|"Cloudflare"}
  //  POST /api/bilder/einstellen {anbieter?, cloudflare_account_id?, cloudflare_token?, entfernen?} -> {ok, message|error}
  //  Der Token steht nur im Feld, bis er gespeichert ist – nie angezeigt, nie in localStorage.
  const sbi = { busy: false, want: '', timer: 0, checking: false, result: null };
  const sbiKonto = byId('sbi-konto');
  const sbiToken = byId('sbi-token');
  const sbiPickEl = byId('sbi-pick');
  const sbiData = () => (su.data && su.data.bilder ? su.data.bilder : null);

  for (const [v, label] of HL.ANBIETER) {
    const b = h('button', 'segctl-btn sbi-opt', label);
    b.type = 'button';
    b.setAttribute('role', 'radio');
    b.dataset.value = v;
    b.addEventListener('click', () => sbiPick(v, false));
    sbiPickEl.append(b);
  }
  sbiPickEl.addEventListener('keydown', (e) => {
    if (e.key === 'Home' || e.key === 'End') {
      const items = [...sbiPickEl.children];
      if (!items.includes(document.activeElement)) return;
      e.preventDefault();
      const b = items[e.key === 'Home' ? 0 : items.length - 1];
      b.focus();
      sbiPick(b.dataset.value, true);
      return;
    }
    arrowRadio(e, sbiPickEl, (b) => sbiPick(b.dataset.value, true));
  });

  (function sbiSteps() {
    const ol = byId('sbi-steps');
    const li = (...parts) => {
      const l = h('li');
      l.append(...parts);
      ol.append(l);
    };
    const b = (t) => h('b', null, t);
    const a = h('a', null, 'dash.cloudflare.com');
    a.href = 'https://dash.cloudflare.com/';
    a.target = '_blank';
    a.rel = 'noopener';
    li('Öffne ', a, ' und registriere dich kostenlos (oder melde dich an).');
    li('Gehe zu ', b('„Workers AI“'), ' und wähle ', b('„Use REST API“'), '.');
    li('Klicke auf ', b('„Create a Workers AI API Token“'), ', bestätige und kopiere den Token.');
    li('Auf derselben Seite steht deine ', b('Konto-ID'), ' (Account ID) – auch kopieren.');
    li('Beides hier einfügen und ', b('„Prüfen & speichern“'), ' klicken.');
  })();

  function renderBilder() {
    const sec = byId('su-bilder');
    const b = sbiData();
    sec.hidden = !b || su.welcome;
    if (sec.hidden) return;
    const cur = sbi.want || b.anbieter;
    byId('sbi-active-text').textContent = HL.aktivText(b.aktiv);
    for (const btn of sbiPickEl.children) {
      const on = btn.dataset.value === cur;
      btn.setAttribute('aria-checked', on ? 'true' : 'false');
      btn.tabIndex = on ? 0 : -1;
    }
    const opt = HL.ANBIETER.find((x) => x[0] === cur);
    let info = opt ? opt[2] : '';
    if (cur === 'cloudflare' && !b.cloudflare) info += ' Noch kein Schlüssel eingerichtet – bis dahin malt AI Horde.';
    else if (cur === 'horde' && b.cloudflare) info += ' Dein Cloudflare-Schlüssel bleibt gespeichert, wird aber nicht genutzt.';
    byId('sbi-pick-info').textContent = info;
    byId('sbi-saving').hidden = !sbi.busy;
    byId('sbi-badge').hidden = !b.cloudflare;
    byId('sbi-remove').hidden = !b.cloudflare;
    byId('sbi-remove').disabled = sbi.checking;
    sbiKonto.placeholder = b.cloudflare ? 'gespeichert – zum Ändern neu eintragen' : '32 Zeichen, z.B. 0123abcd…';
    sbiToken.placeholder = b.cloudflare ? 'gespeichert – zum Ersetzen neu einfügen' : 'Token einfügen';
    sbiKonto.readOnly = sbi.checking;
    sbiToken.readOnly = sbi.checking;
    renderSbiHint();
    renderSbiSave();
    renderSbiResult();
  }

  function renderSbiHint() {
    const el = byId('sbi-hint');
    const b = sbiData();
    const k = sbiKonto.value.trim();
    const t = sbiToken.value.trim();
    let text = 'Bleibt nur auf deinem PC – nie im Chat.';
    let cls = '';
    if (k && !HL.kontoIdOk(k)) { text = 'Die Konto-ID hat normalerweise 32 Zeichen (Ziffern und a–f).'; cls = 'warn'; }
    else if (t && !HL.tokenOk(t)) { text = 'Ein API-Token ist normalerweise etwa 40 Zeichen lang, ohne Leerzeichen.'; cls = 'warn'; }
    else if (!k && !t && b && b.cloudflare) text = 'Schon gespeichert. Zum Ersetzen einfach neu eintragen.';
    el.className = 'su-hint' + (cls ? ' ' + cls : '');
    el.textContent = text;
  }

  /** Was "Prüfen & speichern" schicken wuerde – null, wenn noch etwas fehlt. */
  function sbiBody() {
    const b = sbiData();
    if (!b) return null;
    const body = HL.cloudflareDaten(sbiKonto.value, sbiToken.value);
    if (!Object.keys(body).length) return null;
    if (!b.cloudflare && (!body.cloudflare_account_id || !body.cloudflare_token)) return null; // erstes Mal: beides
    return body;
  }

  function renderSbiSave() {
    const btn = byId('sbi-save');
    btn.disabled = sbi.checking || !sbiBody();
    btn.setAttribute('aria-busy', sbi.checking ? 'true' : 'false');
    btn.replaceChildren(...(sbi.checking ? [h('span', 'spinner'), h('span', null, 'Prüfe …')] : [h('span', null, 'Prüfen & speichern')]));
  }

  function renderSbiResult() {
    const box = byId('sbi-result');
    const r = sbi.result;
    box.replaceChildren();
    box.hidden = !r;
    if (!r) return;
    box.className = 'su-result sbi-result ' + (r.ok ? 'ok' : 'error');
    box.setAttribute('role', r.ok ? 'status' : 'alert');
    const ic = h('span', 'sr-ic');
    ic.append(icon(r.ok ? 'checkCircle' : 'alertCircle'));
    const body = h('div', 'sr-body');
    body.append(h('div', 'sr-title', r.ok ? 'Gespeichert' : 'Das hat nicht geklappt'), h('div', 'sr-text', r.text));
    box.append(ic, body);
  }

  /** Antwort der KI uebernehmen: neuer Stand (setup/bilder) – sonst vorlaeufig patch und frisch laden. */
  function sbiApply(r, patch) {
    const d = r && r.setup ? normSetup(r.setup) : null;
    if (d && d.bilder) {
      su.data = d;
      if (!d.providers.some((p) => p.id === su.sel)) su.sel = suDefaultSel();
      return;
    }
    const nb = r && r.bilder ? HL.normBilderSetup(r.bilder) : null;
    if (nb && su.data) { su.data.bilder = nb; return; }
    if (su.data && su.data.bilder) Object.assign(su.data.bilder, patch);
    loadSetup();
  }

  function sbiPick(v, keyboard) {
    const b = sbiData();
    if (!b || sbi.checking) return;
    const cur = sbi.want || b.anbieter;
    if (v === cur) return;
    sbi.want = v;
    if (v === 'cloudflare' && !b.cloudflare) byId('sbi-cf').open = true;
    renderBilder();
    if (keyboard) {
      const btn = [...sbiPickEl.children].find((x) => x.dataset.value === v);
      if (btn) btn.focus();
    }
    clearTimeout(sbi.timer);
    sbi.timer = setTimeout(sbiSaveChoice, keyboard ? 450 : 0); // Pfeiltasten: erst, wenn man stehen bleibt
  }

  /** Auswahl speichern – immer nur eine Anfrage, die neueste Auswahl gewinnt. */
  async function sbiSaveChoice() {
    if (sbi.busy) return;
    const b = sbiData();
    const v = sbi.want;
    if (!b || !v) return;
    if (v === b.anbieter) { sbi.want = ''; renderBilder(); return; }
    sbi.busy = true;
    renderBilder();
    const r = await post('/api/bilder/einstellen', { anbieter: v });
    sbi.busy = false;
    const label = (HL.ANBIETER.find((x) => x[0] === v) || [v, v])[1];
    if (r.ok) {
      su.gen++; // eine noch laufende (aeltere) Abfrage von /api/setup zaehlt nicht mehr
      sbiApply(r, { anbieter: v });
      if (sbi.want && sbi.want !== v) { renderBilder(); sbiSaveChoice(); return; }
      sbi.want = '';
      smToast('Eingestellt: ' + (str(r.message).trim() || 'Bildgenerator ' + label + '.'), 'ok', 4000);
    } else {
      sbi.want = '';
      clearTimeout(sbi.timer);
      let err = str(r.error || r.message).trim() || 'Das hat nicht geklappt.';
      if (!/[.!?]$/.test(err)) err += '.';
      smToast(err + ' Die Einstellung bleibt, wie sie war.', 'error', 6000);
    }
    if (su.data) renderSetup();
  }

  async function sbiSave() {
    const body = sbiBody();
    const b = sbiData();
    if (!body || !b || sbi.checking) {
      if (b && !sbi.checking && !b.cloudflare && (sbiKonto.value.trim() || sbiToken.value.trim())) {
        sbi.result = { ok: false, text: 'Bitte trag Konto-ID UND API-Token ein.' };
        renderSbiResult();
        (sbiKonto.value.trim() ? sbiToken : sbiKonto).focus();
      }
      return;
    }
    const wasHorde = (sbi.want || b.anbieter) === 'horde';
    sbi.checking = true;
    sbi.result = null;
    renderBilder();
    const r = await post('/api/bilder/einstellen', body);
    sbi.checking = false;
    if (r.ok) {
      sbiClear(true);
      let text = str(r.message).trim() || 'Cloudflare ist eingerichtet – Bilder kommen jetzt schneller.';
      if (wasHorde) text += ' Gerade ist „AI Horde“ fest eingestellt – wähle „Automatisch“ oder „Cloudflare“, damit dein Schlüssel genutzt wird.';
      sbi.result = { ok: true, text };
      sbiApply(r, { cloudflare: true });
      sphere.settle();
    } else {
      sbi.result = { ok: false, text: str(r.error || r.message).trim() || 'Der Schlüssel konnte nicht gespeichert werden.' };
      sphere.flicker();
    }
    if (su.data) renderSetup();
    if (!r.ok && suVisible()) sbiToken.focus();
  }

  async function sbiRemove() {
    if (sbi.checking || ended) return;
    const ok = await confirmDialog({
      icon: 'key', title: 'Cloudflare-Schlüssel entfernen?', risk: 'Bildgenerator',
      body: h('p', null, 'Token und Konto-ID werden von deinem PC gelöscht. Danach malt AI Horde – kostenlos, ohne Anmeldung.'),
      ok: 'Entfernen', cancel: 'Abbrechen',
    });
    if (!ok || ended) return;
    sbi.checking = true;
    sbi.result = null;
    renderBilder();
    const r = await post('/api/bilder/einstellen', { entfernen: true });
    sbi.checking = false;
    if (r.ok) {
      sbiClear(true);
      sbi.result = { ok: true, text: str(r.message).trim() || 'Entfernt – Bilder malt jetzt AI Horde.' };
      sbiApply(r, { cloudflare: false, aktiv: 'AI Horde' });
    } else {
      sbi.result = { ok: false, text: str(r.error || r.message).trim() || 'Das Entfernen hat nicht geklappt.' };
    }
    if (su.data) renderSetup();
    if (suVisible() && (document.activeElement === document.body || byId('sbi-remove').hidden)) sbiKonto.focus();
  }

  function showSbiToken(on) {
    sbiToken.type = on ? 'text' : 'password';
    const b = byId('sbi-eye');
    b.setAttribute('aria-pressed', on ? 'true' : 'false');
    b.setAttribute('aria-label', on ? 'Token verbergen' : 'Token anzeigen');
    b.title = on ? 'Token verbergen' : 'Token anzeigen';
    b.replaceChildren(icon(on ? 'eyeOff' : 'eye'));
  }

  /** Felder leeren (nach dem Speichern, beim Schliessen); keepResult: Ergebnis-Zeile bleibt stehen. */
  function sbiClear(keepResult) {
    sbiKonto.value = '';
    sbiToken.value = '';
    showSbiToken(false);
    if (!keepResult) sbi.result = null;
    renderSbiHint();
    renderSbiSave();
    renderSbiResult();
  }

  for (const el of [sbiKonto, sbiToken]) {
    el.addEventListener('input', () => {
      if (sbi.result) { sbi.result = null; renderSbiResult(); }
      renderSbiHint();
      renderSbiSave();
    });
    el.addEventListener('keydown', (e) => {
      if (e.key === 'Enter' && !e.isComposing) { e.preventDefault(); sbiSave(); }
    });
  }
  byId('sbi-eye').addEventListener('click', () => showSbiToken(sbiToken.type === 'password'));
  byId('sbi-save').addEventListener('click', () => sbiSave());
  byId('sbi-remove').addEventListener('click', () => sbiRemove());

  // ---------- Terminal-Version ----------
  byId('sb-terminal').addEventListener('click', async () => {
    closeSidebar();
    if (ended) return;
    const ok = await confirmDialog({
      icon: 'terminal', title: 'Terminal-Version öffnen?', risk: 'Wechsel ins Terminal',
      body: h('p', null, 'Die App schließt sich und ' + kiName() + ' öffnet sich im Terminal – dasselbe Gedächtnis.'),
      ok: 'Öffnen', cancel: 'Abbrechen',
    });
    if (ok && !ended) send('/terminal');
  });

  // ---------- Grosse Sphaere im leeren Zustand: antippen = Jarvis-Modus ----------
  const heroEl = byId('hero');
  heroEl.addEventListener('click', () => startJarvis());
  heroEl.addEventListener('pointerenter', () => sphere.kick(0.5));
  heroEl.addEventListener('focus', () => sphere.kick(0.4));
  // Gedockter Begleiter (avatar.js): antippen = Sprachmodus, wie die grosse Sphaere.
  const begleiterEl = byId('begleiter');
  if (begleiterEl) {
    begleiterEl.addEventListener('click', () => startJarvis());
    begleiterEl.addEventListener('pointerenter', () => { if (window.NovaAvatar) NovaAvatar.react('winken'); });
  }
  /** Als Buchstabe (Aussehen "avatar: buchstabe") ist die Kachel wie frueher nur ein Bild. */
  function syncHero() {
    const on = sphere.mode === 'sphaere';
    heroEl.tabIndex = on ? 0 : -1;
    if (on) heroEl.removeAttribute('aria-hidden'); else heroEl.setAttribute('aria-hidden', 'true');
    byId('hero-cap').hidden = !on;
  }

  // =====================================================================
  // Feedback & Bewertung (Dialog) und die Nachfrage-Karte "Wie gefällt dir Nova?"
  //  GET  /api/feedback -> {ok, configured, due, pending, max_images}
  //  POST /api/feedback {kind: bewertung|bug|idee|feedback, stars: 1-5|null, text, contact,
  //       images: [{name, data}], trigger: popup|menue} -> {ok, status: gesendet|gespeichert, message} | {ok:false, error}
  //  POST /api/feedback/gezeigt (Karte erscheint) · POST /api/feedback/spaeter ("Später" / ✕)
  //  Das Fenster kennt keine Adresse: verschickt wird nur ueber die KI.
  //  Der Entwurf bleibt erhalten, bis er gesendet ist (nur im Speicher, nie in localStorage).
  // =====================================================================
  const fb = { stars: null, kind: 'bewertung', trigger: 'menue', back: null, at: 0, sending: false, done: '', max: HL.MAX_FEEDBACK,
    gen: 0, closeTimer: 0 };
  const fbText = byId('fb-text');
  const fbContact = byId('fb-contact');
  const fbPub = byId('fb-pub');
  const fbName = byId('fb-name');
  fbPub.addEventListener('change', () => { byId('fb-name-row').hidden = !fbPub.checked; });
  const fbErr = byId('fb-err');
  const fbGo = byId('fb-go');
  const fbCancel = byId('fb-cancel');
  const fbStars = byId('fb-stars');
  const fbKinds = byId('fb-kinds');

  /** 5 Sterne als Radiogruppe (Pfeiltasten, Pos1/Ende); onPick(n) */
  function makeStars(host, onPick, onHover) {
    host.replaceChildren();
    for (let n = 1; n <= 5; n++) {
      const b = h('button', 'fb-star');
      b.type = 'button';
      b.setAttribute('role', 'radio');
      b.setAttribute('aria-checked', 'false');
      b.dataset.value = String(n);
      b.setAttribute('aria-label', (n === 1 ? '1 Stern' : n + ' Sterne') + ' – ' + HL.STERNE_TEXT[n]);
      b.title = HL.STERNE_TEXT[n];
      b.tabIndex = n === 1 ? 0 : -1;
      b.append(icon('star'));
      b.addEventListener('click', () => onPick(n));
      b.addEventListener('pointerenter', () => { paintStars(host, n, true); if (onHover) onHover(n); });
      host.append(b);
    }
    host.addEventListener('pointerleave', () => {
      const cur = Number(host.dataset.value) || 0;
      paintStars(host, cur, false);
      if (onHover) onHover(cur);
    });
    host.addEventListener('keydown', (e) => {
      if (e.key === 'Home' || e.key === 'End') {
        const items = [...host.children];
        if (!items.includes(document.activeElement)) return;
        e.preventDefault();
        const b = items[e.key === 'Home' ? 0 : items.length - 1];
        b.focus();
        onPick(Number(b.dataset.value));
        return;
      }
      arrowRadio(e, host, (b) => onPick(Number(b.dataset.value)));
    });
  }
  function paintStars(host, n, hover) {
    [...host.children].forEach((b, k) => b.classList.toggle('lit', k < n));
    host.classList.toggle('hovering', !!hover);
  }
  function markStars(host, n) {
    const cur = HL.sterne(n) || 0;
    host.dataset.value = cur ? String(cur) : '';
    [...host.children].forEach((b, k) => {
      const on = k + 1 === cur;
      b.setAttribute('aria-checked', on ? 'true' : 'false');
      b.tabIndex = on || (!cur && k === 0) ? 0 : -1;
    });
    paintStars(host, cur, false);
  }

  function fbStarsText(n) {
    const el = byId('fb-stars-text');
    el.textContent = n ? HL.STERNE_TEXT[n] : 'noch keine Sterne';
    el.classList.toggle('none', !n);
  }
  makeStars(fbStars, (n) => {
    fb.stars = n;
    markStars(fbStars, n);
    fbStarsText(n);
    fbErr.hidden = true;
  }, (n) => fbStarsText(n || fb.stars || 0));

  for (const [v, label, ic] of HL.FEEDBACK_ARTEN) {
    const b = h('button', 'fb-kind');
    b.type = 'button';
    b.setAttribute('role', 'radio');
    b.dataset.value = v;
    b.append(icon(ic), h('span', null, label));
    b.addEventListener('click', () => fbKind(v));
    fbKinds.append(b);
  }
  fbKinds.addEventListener('keydown', (e) => {
    if (e.key === 'Home' || e.key === 'End') {
      const items = [...fbKinds.children];
      if (!items.includes(document.activeElement)) return;
      e.preventDefault();
      const b = items[e.key === 'Home' ? 0 : items.length - 1];
      b.focus();
      fbKind(b.dataset.value);
      return;
    }
    arrowRadio(e, fbKinds, (b) => fbKind(b.dataset.value));
  });
  function fbKind(v) {
    fb.kind = HL.feedbackArt(v);
    for (const b of fbKinds.children) {
      const on = b.dataset.value === fb.kind;
      b.setAttribute('aria-checked', on ? 'true' : 'false');
      b.tabIndex = on ? 0 : -1;
    }
  }

  const fbTray = makeTray({
    box: byId('fb-tray'), list: byId('fb-att-list'), count: byId('fb-att-count'), err: byId('fb-att-err'),
    max: () => fb.max, kante: HL.MAX_KANTE_FEEDBACK, gesamt: HL.FEEDBACK_GESAMT,
    tooBig: 'Die Bilder sind zusammen zu groß – entferne bitte ein Bild.',
    onChange: () => { byId('fb-attach').disabled = fb.sending || fb.max <= 0; },
    focusEmpty: () => byId('fb-attach').focus(),
  });
  const fbFile = byId('fb-file');
  byId('fb-attach').addEventListener('click', () => { if (!fb.sending) fbFile.click(); });
  fbFile.addEventListener('change', () => {
    fbTray.add(fbFile.files);
    fbFile.value = '';
  });

  /** Fenster oeffnen. opts: {trigger: 'popup'|'menue', stars} */
  function openFeedback(opts) {
    const o = opts || {};
    if (ended) return;
    closeSidebar();
    closeCmdPop();
    fpHide();
    fb.trigger = o.trigger === 'popup' ? 'popup' : 'menue';
    if (fb.done) fbReset(); // schon gesendet: frisch anfangen
    if (HL.sterne(o.stars)) fb.stars = HL.sterne(o.stars);
    markStars(fbStars, fb.stars);
    fbStarsText(fb.stars);
    fbKind(fb.kind);
    if (!fmodal.hidden) { (fb.stars ? fbText : fbStars.querySelector('[tabindex="0"]')).focus(); return; }
    clearTimeout(fb.closeTimer);
    fb.back = document.activeElement;
    fbView('form');
    fbSending(false);
    fbErr.hidden = true;
    fmodal.hidden = false;
    fb.at = performance.now();
    updateInert();
    // Sterne schon gewaehlt (aus der Karte): gleich ins Textfeld, sonst zu den Sternen
    if (fb.stars) {
      fbText.focus();
      fbText.setSelectionRange(fbText.value.length, fbText.value.length);
    } else (fbStars.querySelector('[tabindex="0"]') || fbText).focus();
    fbLoadInfo();
  }

  /** Stand vom Server: eingerichtet? wartet noch etwas? wie viele Bilder? */
  async function fbLoadInfo() {
    const gen = ++fb.gen;
    const d = await getJson('/api/feedback');
    if (gen !== fb.gen || fmodal.hidden || !d || typeof d !== 'object') return;
    const max = Number(d.max_images);
    fb.max = Number.isInteger(max) && max >= 0 && max <= 10 ? max : HL.MAX_FEEDBACK;
    // Oeffentlich rezensieren: nur einmal pro Woche
    const pubAb = typeof d.rezension_ab === 'string' && /^\d{2}\.\d{2}\.\d{4}$/.test(d.rezension_ab) ? d.rezension_ab : '';
    fbPub.disabled = !!pubAb;
    if (pubAb) { fbPub.checked = false; byId('fb-name-row').hidden = true; }
    byId('fb-pub-hint').textContent = pubAb ? 'Diese Woche hast du schon öffentlich rezensiert – wieder ab ' + pubAb + '. Sterne und Feedback kannst du trotzdem senden.' : '';
    byId('fb-pub-hint').hidden = !pubAb;
    byId('fb-att-max').textContent = '(optional, höchstens ' + fb.max + ')';
    byId('fb-att').hidden = fb.max <= 0;
    fbTray.render();
    const notes = [];
    if (d.configured === false) {
      notes.push('Das Feedback-Postfach wird gerade noch eingerichtet – deine Nachricht wird gespeichert und automatisch gesendet, sobald es bereit ist.');
    }
    const n = Number(d.pending) || 0;
    if (n > 0) notes.push(n === 1 ? 'Eine frühere Rückmeldung wartet noch und wird automatisch gesendet.'
      : n + ' frühere Rückmeldungen warten noch und werden automatisch gesendet.');
    byId('fb-note-text').textContent = notes.join(' ');
    byId('fb-note').hidden = !notes.length;
    fbLoadScore(gen);
  }

  /** Durchschnitt + oeffentliche Rezensionen (GET /api/bewertungen) - im Fenster und in der Seitenleiste */
  async function fbLoadScore(gen) {
    const s = HL.bewertungAnzeige(await getJson('/api/bewertungen'));
    const chip = byId('sb-score');
    chip.hidden = !s;
    if (s) chip.textContent = '★ ' + s.schnittText;
    if (gen !== undefined && (gen !== fb.gen || fmodal.hidden)) return;
    const box = byId('fb-score');
    box.hidden = !s;
    if (!s) return;
    byId('fbs-stars').textContent = s.sterne;
    byId('fbs-avg').textContent = s.schnittText + ' von 5';
    byId('fbs-count').textContent = '· ' + s.anzahlText;
    const more = byId('fbs-more');
    const list = byId('fbs-list');
    more.hidden = !s.rezensionen.length;
    list.replaceChildren(...s.rezensionen.map((r) => {
      const li = h('li', 'fbs-item');
      const kopf = h('div', 'fbs-head');
      kopf.append(h('span', 'fbs-st', '★'.repeat(r.sterne) + '☆'.repeat(5 - r.sterne)), h('b', null, r.name),
        h('span', 'fbs-date', r.datum ? r.datum.split('-').reverse().join('.') : ''));
      li.append(kopf, h('p', null, r.text));
      return li;
    }));
  }
  byId('fbs-more').addEventListener('click', () => {
    const list = byId('fbs-list');
    list.hidden = !list.hidden;
    byId('fbs-more').setAttribute('aria-expanded', list.hidden ? 'false' : 'true');
    byId('fbs-more').textContent = list.hidden ? 'Rezensionen ansehen' : 'Rezensionen ausblenden';
  });
  setTimeout(() => { fbLoadScore(); }, 4000); // Sterne in der Seitenleiste (einmal nach dem Start)

  function closeFeedback() {
    if (fmodal.hidden) return;
    clearTimeout(fb.closeTimer);
    fmodal.hidden = true;
    fb.gen++;
    dzHide();
    updateInert();
    if (fb.done) fbReset(); // gesendet/gespeichert: beim naechsten Mal leer; sonst bleibt der Entwurf
    const back = fb.back;
    fb.back = null;
    if (askFocusBack && fmodal.contains(askFocusBack)) askFocusBack = back;
    if (!modal.hidden) { dialog.focus(); return; }
    if (!cmodal.hidden) return;
    if (back && back !== document.body && document.contains(back) && !back.closest('[inert]') && back.offsetParent !== null) back.focus();
    else if (jv.open) jvEl.focus();
    else if (!smodal.hidden) sdialog.focus();
    else if (!pmodal.hidden) panel.focus();
    else focusInput();
  }

  function fbReset() {
    fb.stars = null;
    fb.kind = 'bewertung';
    fb.done = '';
    fbText.value = '';
    fbContact.value = '';
    fbPub.checked = false;
    fbName.value = '';
    byId('fb-name-row').hidden = true;
    if (byId('fb-hw')) byId('fb-hw').checked = false;
    if (byId('fb-sw')) byId('fb-sw').checked = false;
    fbTray.clear();
    fbErr.hidden = true;
    markStars(fbStars, 0);
    fbStarsText(0);
    fbKind(fb.kind);
    fbView('form');
  }

  /** 'form' (Eingabe) oder 'done' (Danke / gespeichert) */
  function fbView(which) {
    const done = which === 'done';
    byId('fb-form').hidden = done;
    byId('fb-done').hidden = !done;
    fbGo.hidden = done;
    fbCancel.textContent = done ? 'Schließen' : 'Abbrechen';
    fbCancel.className = 'btn ' + (done ? 'primary' : 'ghost');
  }

  function fbSending(on) {
    fb.sending = !!on;
    fbGo.disabled = fb.sending;
    fbGo.setAttribute('aria-busy', fb.sending ? 'true' : 'false');
    fbGo.replaceChildren(fb.sending ? h('span', 'spinner') : icon('send'), h('span', null, fb.sending ? 'Sende …' : 'Jetzt senden'));
    const form = byId('fb-form');
    const hadFocus = form.contains(document.activeElement);
    form.inert = fb.sending; // waehrenddessen nichts aendern (Doppelklick-Schutz)
    form.classList.toggle('sending', fb.sending);
    if (fb.sending && hadFocus) fdialog.focus();
    byId('fb-attach').disabled = fb.sending || fb.max <= 0;
  }

  function fbError(text, focusEl) {
    fbErr.replaceChildren(icon('alertCircle'), h('span', null, text));
    fbErr.hidden = false;
    if (focusEl) focusEl.focus();
  }

  async function submitFeedback() {
    if (fb.sending || fmodal.hidden || fb.done) return;
    if (fbTray.busy()) { fbError('Einen Moment – die Bilder werden noch vorbereitet.'); return; }
    const imgs = fbTray.items;
    if (!fb.stars) {   // Sterne sind Pflicht - auch bei Fehlern/Crashes
      fbError('Bitte vergib zuerst Sterne (1–5) – auch wenn du einen Fehler meldest.',
        fbStars.querySelector('[tabindex="0"]') || fbStars);
      return;
    }
    const body = HL.feedbackDaten({
      kind: fb.kind, stars: fb.stars, text: fbText.value, contact: fbContact.value, images: imgs, trigger: fb.trigger,
      public: fbPub.checked, name: fbName.value, hardware: (byId('fb-hw') || {}).checked === true,
      software: (byId('fb-sw') || {}).checked === true,
    });
    if (fbPub.checked && !fb.stars) {
      fbError('Für eine öffentliche Bewertung brauche ich ein paar Sterne.', fbStars.querySelector('[tabindex="0"]'));
      return;
    }
    fbErr.hidden = true;
    fbSending(true);
    const r = await post('/api/feedback', body);
    fbSending(false);
    const res = HL.feedbackErgebnis(r);
    if (res.art === 'fehler') {
      sphere.flicker();
      if (fmodal.hidden) { toast(res.text, 'error', 6500); return; }
      fbError(res.text, fbText);
      return;
    }
    fb.done = res.art;
    sphere.settle();
    if (fmodal.hidden) { // inzwischen geschlossen: Ergebnis als Meldung
      fbReset();
      toast(res.text, res.art === 'gesendet' ? 'ok' : 'info', 6000);
      return;
    }
    fbShowDone(res);
  }

  function fbShowDone(res) {
    const sent = res.art === 'gesendet';
    fbView('done');
    const ic = byId('fbd-ic');
    ic.className = 'fbd-ic ' + (sent ? 'ok' : 'saved');
    ic.replaceChildren(icon(sent ? 'checkCircle' : 'clock'));
    byId('fbd-title').textContent = sent ? 'Danke!' : 'Gespeichert';
    byId('fbd-text').textContent = sent ? res.text.replace(/^Danke!\s*/, '') || 'Dein Feedback wurde gesendet.' : res.text;
    fbCancel.focus();
    if (sent) fb.closeTimer = setTimeout(closeFeedback, 3500);
  }

  function fbKey(e) {
    if (e.key === 'Escape') { e.preventDefault(); closeFeedback(); return; }
    if (e.key === 'F2') { e.preventDefault(); return; }
    if (e.key === 'Tab') { trapTab(e, fdialog); return; }
    if (e.key === 'Enter' && (e.ctrlKey || e.metaKey) && !e.isComposing) {
      e.preventDefault();
      if (!e.repeat) submitFeedback();
    }
  }
  /** Maus-Klick zu kurz nach dem Oeffnen oder Teil eines Doppelklicks? (Tastatur zaehlt immer) */
  const fbTooSoon = (e) => !!(e && e.detail) && (e.detail > 1 || performance.now() - fb.at < 400);
  fbGo.addEventListener('click', (e) => { if (!fbTooSoon(e)) submitFeedback(); });
  fbCancel.addEventListener('click', (e) => { if (!fbTooSoon(e) || fb.done) closeFeedback(); });
  byId('fb-close').addEventListener('click', () => closeFeedback());
  fmodal.addEventListener('mousedown', (e) => {
    if (e.target !== fmodal) return;
    e.preventDefault(); // Fokus bleibt im Dialog
    if (!fbTooSoon(e)) closeFeedback();
  });
  fdialog.addEventListener('pointerdown', () => clearTimeout(fb.closeTimer)); // liest noch: nicht von selbst schliessen
  byId('sb-feedback').addEventListener('click', () => openFeedback({ trigger: 'menue' }));

  // ---------- Nachfrage-Karte (state.feedback_due) ----------
  // Erscheint nur, wenn Nova frei ist (keine Antwort, kein AFK, kein Jarvis, kein Dialog, Schluessel da,
  // Tour erledigt) und du nicht gerade tippst. Beim Erscheinen sofort /api/feedback/gezeigt.
  const fp = { shown: false, stars: 0, timer: 0 };
  const fpEl = byId('fb-pop');
  const fpStars = byId('fp-stars');
  makeStars(fpStars, (n) => {
    fp.stars = n;
    markStars(fpStars, n);
  });

  function fpFree() {
    return HL.nachfrageFrei({
      faellig: state.feedback_due === true,
      gezeigt: fp.shown,
      beendet: ended,
      busy: busy || state.busy === true || !!reply,
      afk: afkRunning() || state.afk_pending === true,
      jarvis: jv.open || state.jarvis === true,
      dialog: !modal.hidden || !cmodal.hidden || !pmodal.hidden || !smodal.hidden || !amodal.hidden || !fmodal.hidden ||
        !lbEl.hidden || tour.open,
      tippt: !!input.value.trim() || chatTray.items.length > 0 || chatTray.busy() || voice.phase !== 'idle',
      schluessel: state.api_key_missing !== true,
      tour: state.tutorial_done !== false,
      bereit: historyReady && connected && performance.now() > 6000,
    });
  }

  /** Aus applyState (und danach alle 15 s, solange sie faellig ist, aber nicht passt). */
  function fpCheck() {
    clearTimeout(fp.timer);
    if (state.feedback_due !== true || fp.shown || ended) return;
    if (fpFree()) { fpShow(); return; }
    fp.timer = setTimeout(fpCheck, 15000);
  }

  function fpShow() {
    fp.shown = true; // in diesem Fenster nur einmal
    fp.stars = 0;
    markStars(fpStars, 0);
    const n = kiName();
    byId('fp-title').textContent = 'Wie gefällt dir ' + n + '?';
    fpEl.hidden = false;
    byId('fp-live').textContent = n + ' fragt: Wie gefällt dir ' + n + '? Du kannst Sterne vergeben oder „Später“ wählen.';
    keepBottom();
    post('/api/feedback/gezeigt', {}); // sofort merken – Neuladen zeigt sie nicht noch einmal
  }

  function fpHide() {
    if (fpEl.hidden) return;
    const had = fpEl.contains(document.activeElement);
    fpEl.hidden = true;
    byId('fp-live').textContent = '';
    if (had) focusInput();
  }

  function fpLater() {
    if (fpEl.hidden) return;
    fpHide();
    post('/api/feedback/spaeter', {});
  }
  byId('fp-write').addEventListener('click', () => {
    const n = fp.stars;
    fpHide();
    openFeedback({ trigger: 'popup', stars: n || null });
  });
  byId('fp-later').addEventListener('click', fpLater);
  byId('fp-close').addEventListener('click', fpLater);
  fpEl.addEventListener('keydown', (e) => {
    if (e.key !== 'Escape') return;
    e.preventDefault();
    e.stopPropagation(); // nicht auch noch die laufende Antwort anhalten
    fpLater();
  });

  // =====================================================================
  // Globale Tasten
  // =====================================================================
  document.addEventListener('keydown', (e) => {
    if (!cmodal.hidden) { confirmKey(e); return; }
    if (askCur && !modal.hidden) { modalKey(e); return; }
    if (!lbEl.hidden) { lbKey(e); return; }
    if (!fmodal.hidden) { fbKey(e); return; }
    if (!amodal.hidden) { afkKey(e); return; }
    if (jv.open) { jarvisKey(e); return; }
    if (!smodal.hidden) { setupKey(e); return; }
    if (!pmodal.hidden) { profileKey(e); return; }
    if (ended) return;
    if (tour.open && !tour.paused && e.key === 'Escape' && tourCard.contains(document.activeElement)) {
      e.preventDefault();
      endTour(false);
      return;
    }
    if (e.key === 'F2') {
      e.preventDefault();
      if (!e.repeat) voicePress();
      return;
    }
    if (e.key === 'Escape') {
      if (voice.phase !== 'idle' && voice.phase !== 'stopping' && voice.phase !== 'remote-rec') {
        e.preventDefault();
        voiceCancel();
        return;
      }
      if (!cmdPop.hidden) { closeCmdPop(); return; }
      if (app.classList.contains('sb-open')) { closeSidebar(); menuBtn.focus(); return; }
      if (busy) { e.preventDefault(); stop(); }
    }
  });
  document.addEventListener('keyup', (e) => {
    if (e.key === 'F2') { e.preventDefault(); voiceRelease(); }
  });

  // =====================================================================
  // Verbindung (Server-Sent Events) & Verlauf
  // =====================================================================
  let es = null;
  let retry = 0;
  let retryTimer = 0;
  let loadingHistory = false;
  let buffered = [];
  let histGen = 0;           // nur die neueste Verlaufs-Ladung zaehlt
  let flushing = false;      // gepufferte Ereignisse werden gerade nachgespielt
  let resyncOnEnd = false;   // nach dem Ende der laufenden Antwort den Verlauf neu laden
  let resyncWait = false;    // ... sobald der Server ruhig ist (keine Antwort laeuft, nichts wartet)
  let resyncCount = 0;
  let helloCount = 0;
  const FLOW = new Set(['user', 'einwurf', 'start', 'thinking', 'gedanken', 'chunk', 'tool', 'agent', 'info', 'done', 'stopped', 'error',
    'notice', 'reset', 'retract', 'afk_report', 'image', 'image_progress', 'sehen_still', 'spiel_bericht',
    'aside_start', 'aside_chunk', 'aside_end', 'aside_error']);

  // --- Ladebildschirm (Owner-Wunsch 2026-12-11) ---------------------------------------------------------
  // Er bleibt nur so lange, wie Nova wirklich laedt (schneller PC = kurz) - auf Wunsch laenger (Design ->
  // Grundlook). Und er sieht bei jedem Start etwas anders aus: andere Farbwelt (Hintergrund + Zeichen),
  // anderes Material des Nova-Zeichens (Glas, Metall, Neon, Matt, Holo, Kristall) und eine andere Form der
  // Lichtwellen. Der Aufbau bleibt gleich - es ist immer das Nova-Zeichen. "Klassisch" = der alte Look.
  const LADE_KEY_DAUER = 'nova-ladebildschirm-dauer';     // Sekunden (0 = so kurz wie moeglich)
  const LADE_KEY_STIL = 'nova-ladebildschirm-stil';       // 'wechselnd' | 'klassisch'
  const LADE_KEY_LETZTE = 'nova-ladebildschirm-letzte';   // damit nicht zweimal hintereinander dasselbe kommt
  function ladeLesen(key, standard) {
    try { const v = localStorage.getItem(key); return v == null ? standard : v; } catch (_) { return standard; }
  }
  const splashReduce = !!(window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches);
  const ladeDauer = Math.max(0, Math.min(30, Number(ladeLesen(LADE_KEY_DAUER, '0')) || 0));
  // Ohne Wunsch-Dauer nur kurz: das Zeichen soll einmal sichtbar werden (~0,7 s), dann sofort weg, sobald Nova
  // bereit ist (bei reduzierter Bewegung gar keine Mindestzeit).
  const SPLASH_MIN = Math.max(splashReduce ? 0 : 700, ladeDauer * 1000);
  const splashStart = (window.performance && performance.now) ? performance.now() : Date.now();
  let splashWeg = false;
  let splashGeplant = false;
  function hideSplash() {
    if (splashWeg) return;
    const jetzt = (window.performance && performance.now) ? performance.now() : Date.now();
    const gezeigt = jetzt - splashStart;
    if (gezeigt < SPLASH_MIN) {
      // Noch nicht lange genug zu sehen: einmalig auf den Rest der Mindestzeit vertagen.
      if (!splashGeplant) { splashGeplant = true; setTimeout(hideSplash, SPLASH_MIN - gezeigt); }
      return;
    }
    splashWeg = true;
    const el = byId('splash');
    if (!el) return;
    // Uebergang: App zieht leicht heran (app-enter), gleichzeitig hebt sich der Startbildschirm ab.
    try { document.body.classList.add('app-enter'); } catch (_) {}
    el.classList.add('gone');
    setTimeout(() => { try { el.remove(); } catch (_) {} }, 760);
    setTimeout(() => { try { document.body.classList.remove('app-enter'); } catch (_) {} }, 900);
  }
  // Sicherheitsnetz: der Startbildschirm verschwindet spaetestens nach 8 s (bzw. 1 s nach der Wunsch-Dauer).
  setTimeout(hideSplash, Math.max(8000, SPLASH_MIN + 1000));

  const SPLASH_FARBEN = [
    { name: 'violett', h: 265, s: 80 }, { name: 'ozean', h: 212, s: 85 }, { name: 'lagune', h: 186, s: 72 },
    { name: 'smaragd', h: 152, s: 62 }, { name: 'bernstein', h: 36, s: 90 }, { name: 'rubin', h: 350, s: 75 },
    { name: 'magenta', h: 305, s: 68 }, { name: 'eisblau', h: 200, s: 38 }, { name: 'graphit', h: 230, s: 9 },
    { name: 'morgenrot', h: 14, s: 85 },
  ];
  const SPLASH_MATERIAL = ['glas', 'metall', 'neon', 'matt', 'holo', 'kristall'];
  const SPLASH_FORMEN = ['kreis', 'quadrat', 'raute', 'blatt', 'tropfen'];
  // Wie das Material gezeichnet wird: Leuchten dahinter (Deckkraft, Weichzeichnung) und Glanz (beim
  // Einblenden / danach; Breite des Lichtstreifens).
  const SPLASH_MAT = {
    glas: { bloom: 0.3, blur: 5, glanz: 0.85, glanzRuhe: 0.5, breite: 0.16 },
    metall: { bloom: 0.16, blur: 3, glanz: 1, glanzRuhe: 0.75, breite: 0.07 },
    neon: { bloom: 0.75, blur: 10, glanz: 0.35, glanzRuhe: 0.2, breite: 0.2 },
    matt: { bloom: 0, blur: 0, glanz: 0, glanzRuhe: 0, breite: 0.16 },
    holo: { bloom: 0.35, blur: 6, glanz: 0.7, glanzRuhe: 0.45, breite: 0.14 },
    kristall: { bloom: 0.28, blur: 4, glanz: 0.9, glanzRuhe: 0.6, breite: 0.09 },
  };

  function spHsl(h, s, l, a) {
    h = ((h % 360) + 360) % 360;
    return 'hsla(' + h + ',' + Math.max(0, Math.min(100, s)) + '%,' + Math.max(0, Math.min(100, l)) + '%,' +
      (a == null ? 1 : a) + ')';
  }
  function spRgb(h, s, l) {   // "r,g,b" fuer rgba(var(--x), a) im CSS
    h = ((h % 360) + 360) % 360; s = Math.max(0, Math.min(100, s)) / 100; l = Math.max(0, Math.min(100, l)) / 100;
    const k = (n) => (n + h / 30) % 12;
    const a = s * Math.min(l, 1 - l);
    const f = (n) => l - a * Math.max(-1, Math.min(k(n) - 3, Math.min(9 - k(n), 1)));
    return [f(0), f(8), f(4)].map((x) => Math.round(x * 255)).join(',');
  }
  // --- Anlässe: Jahreszeit, Feiertage, Ereignisse (Owner-Wunsch 2026-12-14) ---------------------------
  // Der Ladebildschirm weiß, welcher Tag ist: Weihnachten (2 Wochen vorher bis 29.12.), Silvester, Ostern
  // (1 Woche vorher bis 3 Tage danach), Fasching, Halloween, Valentinstag und die Nationalfeiertage des Landes
  // (Tag der Deutschen Einheit, Independence Day, 14 Juillet …). Sonst die Jahreszeit (Süd-Halbkugel getauscht).
  // Jeder Anlass hat eigene Farben, eigene Teilchen (Schnee, Feuerwerk, Eier, Laub …) und wechselnde Grüße –
  // auch innerhalb eines Anlasses sieht jeder Start etwas anders aus. Alles lokal, ohne Internet.
  const LADE_KEY_ANLAESSE = 'nova-ladebildschirm-anlaesse';   // 'an' | 'aus'
  const LADE_KEY_LAND = 'nova-land';                           // 'auto' | 'DE' | 'US' | …
  const TAG_MS = 86400000;
  function ostersonntag(j) {   // Gauß/Meeus (gregorianisch)
    const a = j % 19, b = Math.floor(j / 100), c = j % 100, d = Math.floor(b / 4), e = b % 4;
    const f = Math.floor((b + 8) / 25), g = Math.floor((b - f + 1) / 3), hh = (19 * a + b - d - g + 15) % 30;
    const i = Math.floor(c / 4), k = c % 4, l = (32 + 2 * e + 2 * i - hh - k) % 7, m = Math.floor((a + 11 * hh + 22 * l) / 451);
    const monat = Math.floor((hh + l - 7 * m + 114) / 31), tag = ((hh + l - 7 * m + 114) % 31) + 1;
    return new Date(j, monat - 1, tag);
  }
  function nterWochentag(j, monat, wochentag, n) {   // z.B. 4. Donnerstag im November
    const erster = new Date(j, monat, 1);
    return new Date(j, monat, 1 + ((wochentag - erster.getDay() + 7) % 7) + 7 * (n - 1));
  }
  const plusTage = (d, n) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);
  const ZONE_LAND = { 'Europe/Berlin': 'DE', 'Europe/Busingen': 'DE', 'Europe/Vienna': 'AT', 'Europe/Zurich': 'CH',
    'Europe/Paris': 'FR', 'Europe/Rome': 'IT', 'Europe/Madrid': 'ES', 'Europe/Amsterdam': 'NL', 'Europe/Warsaw': 'PL',
    'Europe/Istanbul': 'TR', 'Europe/London': 'GB', 'Europe/Dublin': 'IE', 'Europe/Kyiv': 'UA', 'Europe/Kiev': 'UA',
    'America/Toronto': 'CA', 'America/Vancouver': 'CA', 'America/Mexico_City': 'MX', 'America/Sao_Paulo': 'BR',
    'Australia/Sydney': 'AU', 'Australia/Melbourne': 'AU', 'Asia/Kolkata': 'IN', 'Pacific/Auckland': 'NZ' };
  function spLand() {
    const fest = ladeLesen(LADE_KEY_LAND, 'auto');
    if (fest && fest !== 'auto') return fest.toUpperCase();
    try {
      const zone = Intl.DateTimeFormat().resolvedOptions().timeZone || '';
      if (ZONE_LAND[zone]) return ZONE_LAND[zone];
      if (zone.startsWith('America/')) return 'US';
    } catch (_) {}
    const m = String(navigator.language || '').match(/-([A-Za-z]{2})$/);
    if (m) return m[1].toUpperCase();
    return 'DE';
  }
  const SUED = new Set(['AU', 'NZ', 'BR', 'AR', 'CL', 'ZA', 'UY']);
  // Partikel: zeichen = Emoji-Auswahl, art = Bewegung (fallen, steigen, platzen, schweben).
  const ANLAESSE = [
    { id: 'weihnachten', name: 'Weihnachten', tag: (j) => new Date(j, 11, 24), vor: 14, nach: 5,
      farben: [{ h: 355, s: 76 }, { h: 140, s: 52 }, { h: 43, s: 88 }], aurora: [[355, 70, 52], [140, 55, 42], [43, 90, 58]],
      material: ['glas', 'kristall', 'metall'], teilchen: [['❄', '❅', '❆'], ['❄', '⭐', '✨'], ['🎄', '❄', '🎁'], ['❄', '🔔', '✨']],
      art: 'fallen', gruss: (d) => d < 0 ? ['Noch ' + (-d) + (d === -1 ? ' Tag' : ' Tage') + ' bis Heiligabend', 'Schöne Adventszeit', 'Es weihnachtet sehr']
        : d <= 2 ? ['Frohe Weihnachten!', 'Fröhliche Weihnachten!', 'Schöne Feiertage!'] : ['Schöne Tage zwischen den Jahren', 'Erholsame Feiertage'] },
    { id: 'silvester', name: 'Silvester', tag: (j) => new Date(j, 11, 31), vor: 1, nach: 1, jahreswechsel: true,
      farben: [{ h: 45, s: 92 }, { h: 260, s: 60 }, { h: 200, s: 80 }], aurora: [[45, 95, 58], [280, 70, 55], [200, 85, 55]],
      material: ['metall', 'neon', 'kristall'], teilchen: [['🎆', '🎇', '✨'], ['✨', '🥂', '🎆']], art: 'platzen',
      gruss: (d, t) => d <= 0 ? ['Guten Rutsch ins Jahr ' + (t.getFullYear() + 1) + '!', 'Bald ist ' + (t.getFullYear() + 1) + ' da']
        : ['Frohes neues Jahr ' + t.getFullYear() + '!', 'Willkommen in ' + t.getFullYear()] },
    { id: 'ostern', name: 'Ostern', tag: (j) => ostersonntag(j), vor: 7, nach: 3,
      farben: [{ h: 95, s: 55 }, { h: 50, s: 90 }, { h: 320, s: 58 }, { h: 200, s: 62 }],
      aurora: [[95, 60, 70], [320, 65, 78], [50, 90, 70]], material: ['matt', 'glas', 'holo'],
      teilchen: [['🥚', '🌷', '🐣'], ['🐰', '🌸', '🥚'], ['🌼', '🐣', '🌷']], art: 'schweben',
      gruss: (d) => d < 0 ? ['Noch ' + (-d) + (d === -1 ? ' Tag' : ' Tage') + ' bis Ostern', 'Bald ist Ostern'] : ['Frohe Ostern!', 'Schöne Ostertage!'] },
    { id: 'fasching', name: 'Fasching', tag: (j) => plusTage(ostersonntag(j), -48), vor: 4, nach: 2, laender: ['DE', 'AT', 'CH', 'BR'],
      farben: [{ h: 300, s: 75 }, { h: 50, s: 95 }, { h: 190, s: 85 }], aurora: [[300, 80, 58], [50, 95, 60], [190, 85, 55]],
      material: ['neon', 'holo'], teilchen: [['🎉', '🎊', '🎭'], ['🎊', '🎈', '🎉']], art: 'fallen',
      gruss: () => ['Helau und Alaaf!', 'Schönen Fasching!', 'Närrische Grüße!'] },
    { id: 'halloween', name: 'Halloween', tag: (j) => new Date(j, 9, 31), vor: 6, nach: 0,
      farben: [{ h: 28, s: 95 }, { h: 275, s: 55 }], aurora: [[28, 95, 50], [275, 60, 38], [100, 50, 40]],
      material: ['neon', 'matt'], teilchen: [['🎃', '🦇', '👻'], ['🦇', '🕸', '🎃']], art: 'schweben',
      gruss: (d) => d < 0 ? ['Noch ' + (-d) + (d === -1 ? ' Nacht' : ' Nächte') + ' bis Halloween', 'Es wird gruselig'] : ['Happy Halloween!', 'Süßes oder Saures!'] },
    { id: 'valentin', name: 'Valentinstag', tag: (j) => new Date(j, 1, 14), vor: 1, nach: 0,
      farben: [{ h: 345, s: 80 }, { h: 330, s: 70 }], aurora: [[345, 85, 60], [330, 75, 70], [0, 80, 55]],
      material: ['glas', 'holo'], teilchen: [['💖', '💕', '❤']], art: 'steigen', gruss: () => ['Schönen Valentinstag!'] },
    { id: 'einheit', name: 'Tag der Deutschen Einheit', tag: (j) => new Date(j, 9, 3), vor: 1, nach: 0, laender: ['DE'],
      farben: [{ h: 45, s: 95 }, { h: 0, s: 80 }], aurora: [[0, 0, 12], [0, 85, 48], [46, 98, 52]], material: ['metall', 'glas'],
      teilchen: [['🎆', '✨'], ['🎉', '✨']], art: 'platzen', gruss: () => ['Einen schönen Tag der Deutschen Einheit!', 'Einigkeit und Recht und Freiheit'] },
    { id: 'at', name: 'Nationalfeiertag', tag: (j) => new Date(j, 9, 26), vor: 1, nach: 0, laender: ['AT'],
      farben: [{ h: 355, s: 85 }], aurora: [[355, 85, 50], [0, 0, 96], [355, 85, 50]], material: ['metall', 'glas'],
      teilchen: [['🎆', '✨']], art: 'platzen', gruss: () => ['Schönen Nationalfeiertag!'] },
    { id: 'ch', name: 'Bundesfeiertag', tag: (j) => new Date(j, 7, 1), vor: 1, nach: 0, laender: ['CH'],
      farben: [{ h: 0, s: 90 }], aurora: [[0, 90, 50], [0, 0, 97], [0, 90, 50]], material: ['metall', 'glas'],
      teilchen: [['🎆', '🎇']], art: 'platzen', gruss: () => ['Schönen 1. August!', 'E schöne Nationalfiirtig!'] },
    { id: 'usa', name: 'Independence Day', tag: (j) => new Date(j, 6, 4), vor: 1, nach: 0, laender: ['US'],
      farben: [{ h: 355, s: 80 }, { h: 220, s: 75 }], aurora: [[355, 80, 52], [0, 0, 96], [222, 75, 45]], material: ['metall', 'glas'],
      teilchen: [['🎆', '🎇', '⭐'], ['🇺🇸', '🎆', '✨']], art: 'platzen', gruss: () => ['Happy Independence Day!', 'Happy 4th of July!'] },
    { id: 'thanksgiving', name: 'Thanksgiving', tag: (j) => nterWochentag(j, 10, 4, 4), vor: 1, nach: 1, laender: ['US'],
      farben: [{ h: 28, s: 80 }, { h: 15, s: 70 }], aurora: [[28, 85, 50], [40, 80, 55], [10, 65, 40]], material: ['matt', 'holo'],
      teilchen: [['🍂', '🦃', '🍁']], art: 'fallen', gruss: () => ['Happy Thanksgiving!'] },
    { id: 'fr', name: 'Fête nationale', tag: (j) => new Date(j, 6, 14), vor: 1, nach: 0, laender: ['FR'],
      farben: [{ h: 222, s: 75 }, { h: 355, s: 80 }], aurora: [[222, 75, 45], [0, 0, 96], [355, 80, 52]], material: ['metall', 'glas'],
      teilchen: [['🎆', '🎇']], art: 'platzen', gruss: () => ['Joyeux 14 Juillet !', 'Bonne fête nationale !'] },
    { id: 'it', name: 'Festa della Repubblica', tag: (j) => new Date(j, 5, 2), vor: 1, nach: 0, laender: ['IT'],
      farben: [{ h: 140, s: 65 }, { h: 355, s: 80 }], aurora: [[140, 65, 40], [0, 0, 96], [355, 80, 50]], material: ['glas'],
      teilchen: [['🎆', '✨']], art: 'platzen', gruss: () => ['Buona Festa della Repubblica!'] },
    { id: 'es', name: 'Fiesta Nacional', tag: (j) => new Date(j, 9, 12), vor: 1, nach: 0, laender: ['ES'],
      farben: [{ h: 355, s: 85 }, { h: 48, s: 95 }], aurora: [[355, 85, 48], [48, 95, 55], [355, 85, 48]], material: ['metall'],
      teilchen: [['🎆', '✨']], art: 'platzen', gruss: () => ['¡Feliz Día de la Hispanidad!'] },
    { id: 'nl', name: 'Koningsdag', tag: (j) => new Date(j, 3, 27), vor: 1, nach: 0, laender: ['NL'],
      farben: [{ h: 28, s: 95 }], aurora: [[28, 95, 52], [355, 75, 50], [222, 70, 45]], material: ['neon', 'glas'],
      teilchen: [['🧡', '🎉', '👑']], art: 'fallen', gruss: () => ['Fijne Koningsdag!'] },
    { id: 'pl', name: 'Narodowe Święto Niepodległości', tag: (j) => new Date(j, 10, 11), vor: 1, nach: 0, laender: ['PL'],
      farben: [{ h: 352, s: 80 }], aurora: [[0, 0, 97], [352, 80, 50], [0, 0, 97]], material: ['glas'],
      teilchen: [['🎆', '✨']], art: 'platzen', gruss: () => ['Wesołego Święta Niepodległości!'] },
    { id: 'tr', name: 'Cumhuriyet Bayramı', tag: (j) => new Date(j, 9, 29), vor: 1, nach: 0, laender: ['TR'],
      farben: [{ h: 355, s: 85 }], aurora: [[355, 85, 48], [0, 0, 96], [355, 85, 48]], material: ['metall'],
      teilchen: [['🎆', '✨']], art: 'platzen', gruss: () => ['Cumhuriyet Bayramınız kutlu olsun!'] },
    { id: 'ca', name: 'Canada Day', tag: (j) => new Date(j, 6, 1), vor: 1, nach: 0, laender: ['CA'],
      farben: [{ h: 355, s: 85 }], aurora: [[355, 85, 50], [0, 0, 97], [355, 85, 50]], material: ['glas'],
      teilchen: [['🍁', '🎆']], art: 'fallen', gruss: () => ['Happy Canada Day!'] },
    { id: 'au', name: 'Australia Day', tag: (j) => new Date(j, 0, 26), vor: 1, nach: 0, laender: ['AU'],
      farben: [{ h: 222, s: 75 }, { h: 48, s: 90 }], aurora: [[222, 75, 42], [140, 60, 40], [48, 90, 55]], material: ['glas'],
      teilchen: [['🎆', '✨']], art: 'platzen', gruss: () => ['Happy Australia Day!'] },
    { id: 'ie', name: "St. Patrick's Day", tag: (j) => new Date(j, 2, 17), vor: 0, nach: 0, laender: ['IE', 'US'],
      farben: [{ h: 135, s: 70 }], aurora: [[135, 70, 40], [100, 60, 55], [45, 90, 55]], material: ['matt', 'glas'],
      teilchen: [['☘', '🍀']], art: 'fallen', gruss: () => ["Happy St. Patrick's Day!"] },
    { id: 'gb', name: 'Bonfire Night', tag: (j) => new Date(j, 10, 5), vor: 0, nach: 0, laender: ['GB'],
      farben: [{ h: 25, s: 90 }], aurora: [[25, 95, 50], [45, 95, 55], [260, 50, 25]], material: ['neon'],
      teilchen: [['🎆', '🔥', '✨']], art: 'platzen', gruss: () => ['Remember, remember the fifth of November!'] },
    { id: 'mx', name: 'Día de la Independencia', tag: (j) => new Date(j, 8, 16), vor: 1, nach: 0, laender: ['MX'],
      farben: [{ h: 140, s: 70 }, { h: 355, s: 80 }], aurora: [[140, 70, 38], [0, 0, 96], [355, 80, 50]], material: ['glas'],
      teilchen: [['🎆', '🎉']], art: 'platzen', gruss: () => ['¡Viva México!'] },
    { id: 'br', name: 'Dia da Independência', tag: (j) => new Date(j, 8, 7), vor: 1, nach: 0, laender: ['BR'],
      farben: [{ h: 140, s: 75 }, { h: 52, s: 95 }], aurora: [[140, 75, 38], [52, 95, 55], [222, 70, 40]], material: ['glas'],
      teilchen: [['🎆', '🎉']], art: 'platzen', gruss: () => ['Feliz Dia da Independência!'] },
    { id: 'in', name: 'Independence Day', tag: (j) => new Date(j, 7, 15), vor: 1, nach: 0, laender: ['IN'],
      farben: [{ h: 28, s: 92 }, { h: 140, s: 70 }], aurora: [[28, 95, 55], [0, 0, 97], [140, 70, 38]], material: ['glas'],
      teilchen: [['🎆', '🪁', '✨']], art: 'platzen', gruss: () => ['Happy Independence Day!'] },
    { id: 'ua', name: 'День Незалежності', tag: (j) => new Date(j, 7, 24), vor: 1, nach: 0, laender: ['UA'],
      farben: [{ h: 212, s: 85 }, { h: 50, s: 98 }], aurora: [[212, 85, 48], [50, 98, 55], [212, 85, 48]], material: ['glas'],
      teilchen: [['🌻', '✨']], art: 'steigen', gruss: () => ['З Днем Незалежності!'] },
  ];
  const JAHRESZEITEN = {
    fruehling: { id: 'fruehling', name: 'Frühling', farben: [{ h: 110, s: 55 }, { h: 330, s: 60 }, { h: 85, s: 60 }],
      aurora: [[110, 60, 62], [330, 65, 78], [60, 85, 70]], material: ['glas', 'matt', 'holo'],
      teilchen: [['🌸', '🌼'], ['🌷', '🦋'], ['🌱', '🌸']], art: 'schweben', dichte: 0.55,
      gruss: () => ['Schönen Frühling!', 'Die Tage werden länger', 'Frühlingsgrüße'] },
    sommer: { id: 'sommer', name: 'Sommer', farben: [{ h: 45, s: 95 }, { h: 190, s: 80 }, { h: 15, s: 85 }],
      aurora: [[45, 95, 60], [190, 85, 55], [20, 90, 60]], material: ['glas', 'kristall', 'neon'],
      teilchen: [['☀', '✨'], ['🌊', '☀'], ['🌻', '✨']], art: 'steigen', dichte: 0.45,
      gruss: () => ['Schönen Sommer!', 'Sonnige Grüße', 'Genieß den Sommer'] },
    herbst: { id: 'herbst', name: 'Herbst', farben: [{ h: 28, s: 85 }, { h: 12, s: 70 }, { h: 42, s: 80 }],
      aurora: [[28, 85, 50], [12, 70, 42], [45, 85, 55]], material: ['matt', 'holo', 'metall'],
      teilchen: [['🍂', '🍁'], ['🍁', '🌰'], ['🍂', '🍄']], art: 'fallen', dichte: 0.55,
      gruss: () => ['Schönen Herbst!', 'Goldener Herbst', 'Gemütliche Herbsttage'] },
    winter: { id: 'winter', name: 'Winter', farben: [{ h: 205, s: 60 }, { h: 220, s: 35 }, { h: 190, s: 50 }],
      aurora: [[205, 70, 70], [220, 45, 85], [190, 60, 60]], material: ['kristall', 'glas', 'metall'],
      teilchen: [['❄', '❅'], ['❆', '✨'], ['❄', '⛄']], art: 'fallen', dichte: 0.6,
      gruss: () => ['Schönen Winter!', 'Warm einpacken!', 'Winterliche Grüße'] },
  };
  function jahreszeit(t, land) {
    const md = t.getMonth() * 100 + t.getDate();   // 0320 = 20. März
    let z = md >= 220 && md < 521 ? 'fruehling' : md >= 521 && md < 823 ? 'sommer' : md >= 823 && md < 1121 ? 'herbst' : 'winter';
    if (SUED.has(land)) z = { fruehling: 'herbst', sommer: 'winter', herbst: 'fruehling', winter: 'sommer' }[z];
    return JAHRESZEITEN[z];
  }
  // Der Anlass zum Datum (oder die Jahreszeit). abstand = Tage bis/seit dem Haupttag (negativ = davor).
  function splashAnlass(t, land) {
    t = new Date(t.getFullYear(), t.getMonth(), t.getDate());
    for (const a of ANLAESSE) {
      if (a.laender && !a.laender.includes(land)) continue;
      for (const j of [t.getFullYear() - 1, t.getFullYear(), t.getFullYear() + 1]) {
        const haupt = a.tag(j);
        const abstand = Math.round((t - haupt) / TAG_MS);
        if (abstand >= -a.vor && abstand <= a.nach) return { anlass: a, abstand, tag: t };
      }
    }
    return { anlass: jahreszeit(t, land), abstand: 0, tag: t, jahreszeit: true };
  }
  window.novaAnlass = (datum, land) => {   // fuer Tests/Vorschau: welcher Anlass waere an diesem Tag?
    const r = splashAnlass(datum ? new Date(datum) : new Date(), land || spLand());
    return { id: r.anlass.id, name: r.anlass.name, abstand: r.abstand, gruss: r.anlass.gruss(r.abstand, r.tag) };
  };
  const zufall = (liste) => liste[Math.floor(Math.random() * liste.length)];

  function splashVariante(anlassId) {
    let letzte = {};
    try { letzte = JSON.parse(ladeLesen(LADE_KEY_LETZTE, '{}')) || {}; } catch (_) { letzte = {}; }
    const ziehen = (liste, alt) => {
      const rest = liste.filter((x) => (x && x.name ? x.name : x) !== alt);
      const aus = rest.length ? rest : liste;
      return aus[Math.floor(Math.random() * aus.length)];
    };
    let anlass = null;
    if (anlassId) {
      const a = ANLAESSE.find((x) => x.id === anlassId) || JAHRESZEITEN[anlassId];
      if (a) anlass = { anlass: a, abstand: 0, tag: new Date(), jahreszeit: !!JAHRESZEITEN[anlassId] };
    } else if (ladeLesen(LADE_KEY_ANLAESSE, 'an') !== 'aus') {
      anlass = splashAnlass(new Date(), spLand());
    }
    const klassisch = ladeLesen(LADE_KEY_STIL, 'wechselnd') === 'klassisch';
    if (klassisch && !anlassId && !(anlass && !anlass.jahreszeit)) return null;   // klassisch: nur Feiertage schmücken
    let v;
    if (anlass && !anlass.jahreszeit) {
      // Feiertag: Farben, Material und Teilchen aus dem Anlass - innerhalb davon trotzdem jedes Mal anders.
      const f = zufall(anlass.anlass.farben);
      v = { farbe: { name: anlass.anlass.id, h: f.h + Math.round(Math.random() * 10 - 5), s: f.s },
            material: zufall(anlass.anlass.material), form: ziehen(SPLASH_FORMEN, letzte.form) };
    } else if (anlass && (anlassId || Math.random() < 0.6)) {
      // Jahreszeit: meist in ihren Farben, manchmal eine freie Farbwelt - die Teilchen bleiben jahreszeitlich.
      const f = zufall(anlass.anlass.farben);
      v = { farbe: { name: anlass.anlass.id, h: f.h + Math.round(Math.random() * 16 - 8), s: f.s },
            material: zufall(anlass.anlass.material), form: ziehen(SPLASH_FORMEN, letzte.form) };
    } else {
      v = { farbe: ziehen(SPLASH_FARBEN, letzte.farbe), material: ziehen(SPLASH_MATERIAL, letzte.material),
            form: ziehen(SPLASH_FORMEN, letzte.form) };
    }
    v.anlass = anlass;
    try { localStorage.setItem(LADE_KEY_LETZTE, JSON.stringify({ farbe: v.farbe.name, material: v.material, form: v.form })); } catch (_) {}
    return v;
  }

  // Teilchen und Gruß des Anlasses über den Ladebildschirm legen (bei reduzierter Bewegung: wenige, stehend).
  function splashAnlassZeigen(el, v) {
    const a = v && v.anlass;
    if (!el || !a) return;
    const def = a.anlass;
    if (def.aurora) {
      def.aurora.forEach((c, i) => el.style.setProperty('--sp-a' + (i + 1), spHsl(c[0], c[1], c[2])));
    }
    const schicht = h('div', 'splash-anlass sp-' + def.art);
    schicht.setAttribute('aria-hidden', 'true');
    // Feuerwerk zeichnet Nova selbst (Strahlenkranz in den Farben des Anlasses) - die Feuerwerks-Emojis haben
    // unter Windows einen dunklen Kasten.
    let zeichen = zufall(def.teilchen).filter((z) => z !== '🎆' && z !== '🎇');
    if (!zeichen.length) zeichen = ['✨'];
    const anzahl = Math.round((splashReduce ? 8 : (def.art === 'platzen' ? 16 : 26)) * (def.dichte || 1));
    for (let i = 0; i < anzahl; i++) {
      const feuerwerk = def.art === 'platzen' && i % 3 !== 2;
      const s = h('i', feuerwerk ? 'fw' : null, feuerwerk ? '' : zufall(zeichen));
      if (feuerwerk) {
        const c = zufall(def.aurora || [[45, 95, 60]]);
        s.style.setProperty('--fw', spHsl(c[0], c[1], Math.max(50, c[2])));
        s.style.setProperty('--g', (50 + Math.random() * 90).toFixed(0) + 'px');
      }
      const gross = 12 + Math.random() * (def.art === 'platzen' ? 30 : 18);
      s.style.left = (Math.random() * 100).toFixed(1) + '%';
      s.style.top = splashReduce || def.art === 'platzen' || def.art === 'schweben' ? (8 + Math.random() * 78).toFixed(1) + '%' : '';
      s.style.fontSize = gross.toFixed(0) + 'px';
      s.style.animationDelay = (-Math.random() * 6).toFixed(2) + 's';
      s.style.animationDuration = (def.art === 'platzen' ? 1.6 + Math.random() * 1.6 : 5 + Math.random() * 6).toFixed(2) + 's';
      s.style.setProperty('--drift', (Math.random() * 80 - 40).toFixed(0) + 'px');
      s.style.opacity = (0.55 + Math.random() * 0.45).toFixed(2);
      schicht.appendChild(s);
    }
    el.insertBefore(schicht, el.firstChild ? el.firstChild.nextSibling : null);
    const gruesse = def.gruss(a.abstand, a.tag) || [];
    if (gruesse.length) {
      const g = h('div', 'splash-gruss', zufall(gruesse));
      const name = el.querySelector('.splash-name');
      if (name && name.nextSibling) el.insertBefore(g, name.nextSibling); else el.appendChild(g);
    }
    el.dataset.anlass = def.id;
  }
  function splashFaerben(el, v) {
    if (!el || !v) return;
    const hu = v.farbe.h, s = v.farbe.s;
    const dunkel = document.documentElement.dataset.theme === 'dark';
    const set = (k, wert) => el.style.setProperty(k, wert);
    if (dunkel) {
      set('--sp-bg1', spHsl(hu, s * 0.5, 13)); set('--sp-bg2', spHsl(hu, s * 0.45, 7)); set('--sp-bg3', spHsl(hu, s * 0.4, 4));
      set('--sp-sub', spHsl(hu, Math.min(40, s), 78));
    } else {
      set('--sp-bg1', spHsl(hu, Math.min(90, s), 96)); set('--sp-bg2', spHsl(hu, s * 0.45, 92)); set('--sp-bg3', spHsl(hu, s * 0.35, 87));
      set('--sp-sub', spHsl(hu, Math.min(35, s), 36));
    }
    set('--sp-a1', spHsl(hu, s, 55)); set('--sp-a2', spHsl(hu + 28, s, 50)); set('--sp-a3', spHsl(hu - 24, s, 62));
    set('--sp-glow', spRgb(hu, s, 68)); set('--sp-glow2', spRgb(hu + 18, s, 60)); set('--sp-ring', spRgb(hu, s, 72));
    set('--sp-name1', spHsl(hu, s, dunkel ? 84 : 44)); set('--sp-name2', spHsl(hu + 15, s, dunkel ? 60 : 34));
    set('--sp-name3', spHsl(hu - 20, s, dunkel ? 72 : 50));
    set('--sp-bar', spHsl(hu, s, 70)); set('--sp-bar2', spHsl(hu + 15, s, 52));
    el.dataset.form = v.form; el.dataset.material = v.material; el.dataset.variante = v.farbe.name;
  }

  // --- Das Nova-Zeichen: scharf gezeichnet und filmisch eingeblendet (auf dem Canvas) ---
  // Frueher flogen ~980 Lichtpunkte zusammen - als Punktwolke war das Zeichen kaum lesbar. Jetzt wird das
  // Monogramm SCHARF gezeichnet (auf die Zeichenform geklippt) - im Material der Variante - und mit einem
  // wandernden Licht-Glanz eingeblendet.
  function splashZeichnen(root, v) {
    const cv = root && root.querySelector('.nv-forge');
    if (!cv) return;
    const ctx = cv.getContext && cv.getContext('2d');
    if (!ctx) return;
    const reduce = splashReduce;
    const mat = SPLASH_MAT[(v && v.material) || 'glas'] || SPLASH_MAT.glas;
    const hu = v ? v.farbe.h : 265, sat = v ? v.farbe.s : 80;

    const CSS = 200;
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    cv.width = Math.round(CSS * dpr);
    cv.height = Math.round(CSS * dpr);
    cv.style.width = CSS + 'px';
    cv.style.height = CSS + 'px';
    const W = cv.width, H = cv.height;

    const ASSEMBLE = 1250;                     // ab hier gilt das Zeichen als fertig eingeblendet
    let logo = null, t0 = null, schleife = true, funken = [];

    const clamp = (x, a, b) => (x < a ? a : (x > b ? b : x));
    const easeOut = p => 1 - Math.pow(1 - p, 3);
    const easeBack = p => { const c = 1.70158, s = c + 1; return 1 + s * Math.pow(p - 1, 3) + c * Math.pow(p - 1, 2); };

    function nowT() {
      if (typeof window.__splashT === 'number') return window.__splashT;
      if (t0 == null) return 0;
      return performance.now() - t0;
    }

    function fuellung(g, ox, oy, size) {
      const m = (v && v.material) || 'klassisch';
      if (!v) {      // klassisch: Markenverlauf indigo -> magenta
        const grad = g.createLinearGradient(ox, oy, ox + size, oy + size);
        grad.addColorStop(0, '#8b7bff'); grad.addColorStop(0.5, '#a855f7'); grad.addColorStop(1, '#c56bff');
        return grad;
      }
      if (m === 'metall') {   // Chrom: harte, waagerechte Lichtbaender
        const grad = g.createLinearGradient(0, oy, 0, oy + size);
        grad.addColorStop(0, spHsl(hu, sat * 0.3, 93)); grad.addColorStop(0.34, spHsl(hu, sat * 0.35, 60));
        grad.addColorStop(0.49, spHsl(hu, sat * 0.3, 34)); grad.addColorStop(0.53, spHsl(hu, sat * 0.35, 74));
        grad.addColorStop(0.8, spHsl(hu, sat * 0.4, 47)); grad.addColorStop(1, spHsl(hu, sat * 0.3, 86));
        return grad;
      }
      const satZ = Math.min(95, sat * 1.1 + 5);      // Zeichen so kraeftig wie die Farbwelt (Graphit = silbrig)
      if (m === 'neon') return spHsl(hu, Math.min(100, sat + 20), 84);
      if (m === 'matt') {
        const grad = g.createLinearGradient(ox, oy, ox + size, oy + size);
        grad.addColorStop(0, spHsl(hu, sat * 0.6, 66)); grad.addColorStop(1, spHsl(hu + 10, sat * 0.6, 52));
        return grad;
      }
      if (m === 'holo') {     // schillernd: Regenbogen um den Grundton (dreht sich per CSS weiter)
        const grad = g.createLinearGradient(ox, oy + size, ox + size, oy);
        [0, 60, 120, 180, 240, 300].forEach((d, i) => grad.addColorStop(i / 5, spHsl(hu + d, 90, 72)));
        return grad;
      }
      const grad = g.createLinearGradient(ox, oy, ox + size, oy + size);   // glas + kristall
      grad.addColorStop(0, spHsl(hu - 15, satZ, m === 'kristall' ? 80 : 74)); grad.addColorStop(0.5, spHsl(hu, satZ * 0.9, 62));
      grad.addColorStop(1, spHsl(hu + 20, satZ, 72));
      return grad;
    }

    // Das scharfe Zeichen EINMAL vorrendern: Monogramm als Maske, im Material der Variante gefuellt.
    function baueLogo(img) {
      const lc = document.createElement('canvas'); lc.width = W; lc.height = H;
      const g = lc.getContext('2d');
      const size = Math.round(W * 0.84), ox = (W - size) / 2, oy = (H - size) / 2;
      g.drawImage(img, ox, oy, size, size);          // weisse Zeichenform (Alpha = Maske)
      g.globalCompositeOperation = 'source-in';      // Farbe nur INNERHALB der Form
      g.fillStyle = fuellung(g, ox, oy, size); g.fillRect(0, 0, W, H);
      const m = v && v.material;
      g.globalCompositeOperation = 'source-atop';
      if (m === 'glas') {                            // Glas: heller oberer Lichtrand
        const lg = g.createLinearGradient(0, oy, 0, oy + size * 0.5);
        lg.addColorStop(0, 'rgba(255,255,255,.38)'); lg.addColorStop(1, 'rgba(255,255,255,0)');
        g.fillStyle = lg; g.fillRect(0, 0, W, H);
      } else if (m === 'kristall') {                 // Kristall: schraege Facetten (hell/dunkel im Wechsel)
        const n = 9, schritt = (W * 2) / n;
        for (let i = 0; i < n; i++) {
          g.fillStyle = i % 2 ? 'rgba(255,255,255,.2)' : 'rgba(0,0,40,.12)';
          g.beginPath(); g.moveTo(i * schritt - W, 0); g.lineTo(i * schritt - W + schritt, 0);
          g.lineTo(i * schritt + schritt, H); g.lineTo(i * schritt, H); g.closePath(); g.fill();
        }
      } else if (m === 'neon') {                     // Neon: weisser Kern
        g.fillStyle = 'rgba(255,255,255,.35)'; g.fillRect(0, 0, W, H);
      }
      g.globalCompositeOperation = 'source-over';
      if (m === 'kristall') {                        // Funkel-Punkte innerhalb der Form merken
        try {
          const daten = g.getImageData(0, 0, W, H).data;
          for (let i = 0; i < 400 && funken.length < 14; i++) {
            const x = Math.floor(Math.random() * W), y = Math.floor(Math.random() * H);
            if (daten[(y * W + x) * 4 + 3] > 200) funken.push({ x, y, phase: Math.random() * 6.28 });
          }
        } catch (_) { funken = []; }
      }
      return lc;
    }

    // Ein wandernder Licht-Glanz ueber das Zeichen (center 0..1), sauber auf die Form geklippt (source-atop).
    function glanz(center, staerke) {
      if (staerke <= 0) return;
      const c = clamp(center, 0, 1), halb = mat.breite;
      const grad = ctx.createLinearGradient(0, 0, W, H);
      const stops = [[0, 0], [c - halb, 0], [c, staerke], [c + halb, 0], [1, 0]];
      let last = -1;
      for (const st of stops) {
        const p = clamp(st[0], 0, 1);
        if (p <= last) continue;                     // Farbstopps muessen aufsteigen
        last = p;
        grad.addColorStop(p, 'rgba(255,255,255,' + st[1] + ')');
      }
      ctx.save();
      ctx.globalCompositeOperation = 'source-atop';  // nur dort hell, wo schon das Zeichen liegt
      ctx.fillStyle = grad; ctx.fillRect(0, 0, W, H);
      ctx.restore();
    }

    function zeichne() {
      if (!cv.isConnected) return;
      if (logo) {
        const t = nowT();
        ctx.clearRect(0, 0, W, H);
        // Aufzieh-Huelle: Deckkraft 0->1 und ein leichtes Heranwachsen mit kleinem Ueberschwinger.
        const op = easeOut(clamp((t - 120) / 760, 0, 1));
        const sc = 0.86 + easeBack(clamp((t - 120) / 980, 0, 1)) * 0.14;
        const breathe = t > ASSEMBLE ? 1 + 0.015 * Math.sin((t - ASSEMBLE) / 620) : 1;
        const scale = sc * breathe;
        // weiches Leuchten hinter dem scharfen Zeichen (je nach Material)
        if (mat.bloom > 0 && ctx.filter !== undefined && op > 0.02) {
          ctx.save();
          ctx.globalCompositeOperation = 'lighter';
          ctx.globalAlpha = mat.bloom * op;
          ctx.filter = 'blur(' + (mat.blur * dpr) + 'px)';
          ctx.translate(W / 2, H / 2); ctx.scale(scale * 1.04, scale * 1.04); ctx.translate(-W / 2, -H / 2);
          ctx.drawImage(logo, 0, 0);
          ctx.restore();
        }
        // das SCHARFE Zeichen
        ctx.save();
        ctx.globalAlpha = op;
        ctx.translate(W / 2, H / 2); ctx.scale(scale, scale); ctx.translate(-W / 2, -H / 2);
        ctx.drawImage(logo, 0, 0);
        ctx.restore();
        ctx.globalAlpha = 1;
        // Glanz: beim Einblenden einmal kraeftig von links nach rechts, danach dezent wiederkehrend.
        if (t < ASSEMBLE + 150) {
          const u = (t - 260) / 1000;
          if (u > 0 && u < 1) glanz(u, mat.glanz * op);
        } else {
          const period = 2800, local = (t - (ASSEMBLE + 150)) % period;
          if (local < 900) glanz(local / 900, mat.glanzRuhe);
        }
        // Kristall: kleine Funken, die auf- und abglimmen
        if (funken.length && op > 0.5) {
          ctx.save();
          for (const f of funken) {
            const a = Math.max(0, Math.sin(t / 260 + f.phase)) * op;
            if (a < 0.05) continue;
            const r = (1.2 + a * 2.2) * dpr;
            ctx.fillStyle = 'rgba(255,255,255,' + a.toFixed(2) + ')';
            ctx.beginPath();
            ctx.moveTo(f.x, f.y - r * 2); ctx.lineTo(f.x + r * 0.5, f.y - r * 0.5); ctx.lineTo(f.x + r * 2, f.y);
            ctx.lineTo(f.x + r * 0.5, f.y + r * 0.5); ctx.lineTo(f.x, f.y + r * 2); ctx.lineTo(f.x - r * 0.5, f.y + r * 0.5);
            ctx.lineTo(f.x - r * 2, f.y); ctx.lineTo(f.x - r * 0.5, f.y - r * 0.5); ctx.closePath(); ctx.fill();
          }
          ctx.restore();
        }
      }
      if (schleife) requestAnimationFrame(zeichne);
    }

    const img = new Image();
    img.onload = function () {
      try { logo = baueLogo(img); } catch (_) { return; }   // Zeichnen fehlgeschlagen - Splash bleibt nutzbar
      if (reduce) { schleife = false; window.__splashT = ASSEMBLE + 200; zeichne(); return; }
      t0 = performance.now();
      requestAnimationFrame(zeichne);
    };
    img.src = '/static/nova-monogramm.png';
  }

  (function splashBeimStart() {
    const el = byId('splash');
    if (!el) return;
    const v = splashVariante();
    splashFaerben(el, v);
    splashAnlassZeigen(el, v);
    splashZeichnen(el, v);
  })();

  // Vorschau fuer die Design-Seite: zeigt eine neue Variante (wie beim naechsten Start) - Klick schliesst.
  // Mit anlassId (z.B. 'ostern', 'usa', 'herbst') genau diesen Anlass.
  window.novaLadebildschirm = {
    anlaesse() {
      const land = spLand();
      return ANLAESSE.filter((a) => !a.laender || a.laender.includes(land)).map((a) => [a.id, a.name])
        .concat(Object.values(JAHRESZEITEN).map((a) => [a.id, a.name]));
    },
    vorschau(anlassId) {
      if (byId('splash')) return;
      const el = h('div');
      el.id = 'splash';
      el.setAttribute('aria-hidden', 'true');
      const aurora = h('div', 'splash-aurora');
      for (let i = 0; i < 3; i++) aurora.appendChild(h('i'));
      const buehne = h('div', 'splash-stage');
      buehne.append(h('span', 'nv-flare'), h('span', 'nv-wave'), h('span', 'nv-wave w2'));
      const cv = h('canvas', 'nv-forge'); cv.width = 420; cv.height = 420;
      buehne.appendChild(cv);
      const name = h('div', 'splash-name', (byId('sb-name') && byId('sb-name').textContent) || 'Nova');
      const sub = h('div', 'splash-sub', 'Vorschau – so könnte es beim nächsten Start aussehen (Klick schließt)');
      const bar = h('div', 'splash-bar'); bar.appendChild(h('span'));
      el.append(aurora, buehne, name, sub, bar);
      document.body.appendChild(el);
      const v = splashVariante(anlassId);
      splashFaerben(el, v);
      splashAnlassZeigen(el, v);
      splashZeichnen(el, v);
      let zu = false;
      const schliessen = () => {
        if (zu) return;
        zu = true;
        el.classList.add('gone');
        setTimeout(() => { try { el.remove(); } catch (_) {} }, 760);
      };
      el.addEventListener('click', schliessen);
      setTimeout(schliessen, Math.max(3500, ladeDauer * 1000));
    },
  };

  function setConnected(ok) {
    connected = ok;
    if (ok) everConnected = true;
    if (ok) setTimeout(hideSplash, 150);   // verbunden: Startbildschirm sanft ausblenden
    const banner = byId('conn-banner');
    banner.classList.remove('ended');
    if (!TOKEN) {
      banner.hidden = false;
      banner.classList.add('fatal');
      byId('conn-text').textContent = 'Kein Zugang – bitte die App über das KI-Symbol neu starten.';
    } else {
      banner.hidden = ok || (!everConnected && retry < 2);
      byId('conn-text').textContent = everConnected
        ? 'Verbindung getrennt … ich verbinde mich neu.'
        : 'Keine Verbindung zur KI … ich versuche es weiter.';
    }
    updateStatus();
  }

  /** Ereignis "bye": nicht neu verbinden, Fenster kann zu. */
  function onBye() {
    ended = true;
    connected = false;
    setSpeaking(false);
    clearTimeout(retryTimer);
    if (es) { es.close(); es = null; }
    loadingHistory = false;
    buffered = [];
    if (reply) endReply('done');
    // offene Fragen sind hinfaellig
    askQueue = [];
    if (askCur) { askCur = null; askFocusBack = null; modal.hidden = true; }
    if (!pmodal.hidden) closeProfile(true);
    if (!smodal.hidden) closeSetup();
    byId('key-bar').hidden = true;
    if (confirmState) closeConfirm(false);
    if (!amodal.hidden) { afk.back = null; amodal.hidden = true; }
    if (!fmodal.hidden) { fb.back = null; clearTimeout(fb.closeTimer); fmodal.hidden = true; }
    if (!lbEl.hidden) { lb.back = null; lbEl.hidden = true; lbImg.removeAttribute('src'); }
    fpEl.hidden = true;
    clearTimeout(fp.timer);
    Werkzeug.close();
    dzHide();
    chatTray.clear();
    if (jv.open) closeJarvisView();
    ttsStop();
    endClosing();
    if (tour.open) endTour(false, false);
    updateInert();
    if (voice.phase !== 'idle') voiceReset();
    const banner = byId('conn-banner');
    banner.hidden = false;
    banner.classList.remove('fatal');
    banner.classList.add('ended');
    byId('conn-text').textContent = kiName() + ' wurde beendet – du kannst das Fenster schließen.';
    banner.querySelector('.spinner').hidden = true;
    input.disabled = true;
    micBtn.disabled = true;
    app.classList.add('ended');
    for (const el of document.querySelectorAll('.sb-actions, .sb-section, .sb-alerts, .suggestions, .composer-wrap, #tb-jarvis, #tour-offer, #sb-upd')) {
      el.inert = true;
    }
    upd.local = false;
    upd.manual = false;
    clearTimeout(upd.timer);
    clearTimeout(upd.late);
    renderUpdate(); // Knopf aus
    closeCmdPop();
    setBusy(false);
    renderQueue(); // Warteliste weg
    renderAfk();   // AFK-Band weg
    updateEmpty();
  }

  function connect() {
    clearTimeout(retryTimer);
    if (ended) return;
    if (es) es.close();
    es = new EventSource('/api/events?t=' + encodeURIComponent(TOKEN));
    es.onmessage = (m) => {
      let ev;
      try { ev = JSON.parse(m.data); } catch (_) { return; }
      if (ev && typeof ev.type === 'string') handleEvent(ev);
    };
    es.onerror = () => {
      if (ended) return;
      retry++;
      setConnected(false);
      if (speakingOn) setSpeaking(false); // das "aus" kaeme evtl. nie an
      if (es && es.readyState === EventSource.CLOSED) {
        es.close();
        es = null;
        retryTimer = setTimeout(connect, Math.min(10000, 800 * 2 ** Math.min(retry, 4)));
      }
    };
  }

  // -- Parallele Chat-Spuren (Oberflaeche) -------------------------------------------------
  function spurHintergrund(spur, ev) {   // Ereignis einer nicht sichtbaren Spur: nur ihren Reiter merken
    if (spur === 'preisfinder') return;   // eigenes Fenster - kein Reiter im Hauptfenster
    let s = spuren.get(spur);
    if (!s) { s = { id: spur, name: spur, busy: false, unread: false }; spuren.set(spur, s); }
    if (ev.type === 'start' || ev.type === 'user') s.busy = true;
    else if (ev.type === 'done' || ev.type === 'stopped' || ev.type === 'error') { s.busy = false; s.unread = true; }
    renderSpurLeiste();
  }

  // ---- Erfahrungsstufe: Anfaenger / Fortgeschritten / Experte / automatisch ------------------------------------
  // Steuert, wie Nova erklaert und wie viel die Seitenleiste zeigt (nie Rechte). Nova schlaegt den naechsten
  // Schritt vor, wenn du sicher wirkst, und schaltet erst nach deinem Ja um.
  const STUFEN = [
    { wert: 'anfaenger', titel: 'Anfänger', text: 'Einfach erklärt, Schritt für Schritt – nur die wichtigsten Werkzeuge' },
    { wert: 'fortgeschritten', titel: 'Fortgeschritten', text: 'Zügig, ohne Grundlagen – fast alle Werkzeuge' },
    { wert: 'experte', titel: 'Experte', text: 'Knapp und technisch – alles sichtbar' },
    { wert: 'auto', titel: 'Automatisch', text: 'Nova schätzt selbst, wie viel sie erklärt – alles sichtbar' },
  ];
  // Werkzeuge, die erst ab einer Stufe in der Seitenleiste stehen (im Chat, per Reiter und per Nova gehen sie immer)
  const AB_STUFE = {
    dauer: 'fortgeschritten', automaton: 'fortgeschritten', entwicklerteam: 'fortgeschritten', wegwerfmail: 'fortgeschritten', discord: 'fortgeschritten',
    waechter: 'fortgeschritten', adblocker: 'fortgeschritten', webcrawler: 'fortgeschritten', mitschnitt: 'fortgeschritten',
    geraete: 'fortgeschritten', kopplung: 'fortgeschritten', schutz: 'fortgeschritten', aktivitaet: 'fortgeschritten',
    zugaenge: 'experte', werkstatt: 'experte', strata: 'experte',
  };
  let stufeJetzt = 'auto';
  function stufeAnwenden(erf) {
    if (!erf || !erf.stufe) return;
    stufeJetzt = erf.stufe;
    for (const s of STUFEN) document.body.classList.toggle('stufe-' + s.wert, s.wert === stufeJetzt);
    const t = byId('stufe-text'); if (t) t.textContent = erf.label || stufeJetzt;
    for (const [name, ab] of Object.entries(AB_STUFE)) {
      for (const b of document.querySelectorAll('[data-werkzeug="' + name + '"]')) b.setAttribute('data-ab', ab);
    }
  }
  async function stufeSetzen(wert) {
    const r = await post('/api/einstellungen', { section: 'conversation', key: 'stufe', wert });
    if (r && r.ok) {
      stufeAnwenden({ stufe: r.wert, label: r.label });
      toast('Erfahrungsstufe: ' + (r.label || r.wert) + (r.wert === 'auto' || r.wert === 'experte' ? '' : ' – mehr Werkzeuge zeigt die nächste Stufe.'), 'ok');
    } else toast((r && r.error) || 'Ging nicht.', 'error');
  }
  function stufeMenue(anker) {
    const alt = document.querySelector('.stufe-menue'); if (alt) { alt.remove(); return; }
    const m = h('div', 'reiter-menue stufe-menue'); m.setAttribute('role', 'menu');
    const zu = () => { m.remove(); document.removeEventListener('click', aussen, true); };
    const aussen = (e) => { if (!m.contains(e.target) && e.target !== anker) zu(); };
    m.append(h('div', 'reiter-titel', 'Erfahrungsstufe'));
    for (const s of STUFEN) {
      const b = h('button', 'reiter-eintrag stufe-eintrag' + (s.wert === stufeJetzt ? ' aktiv' : '')); b.type = 'button';
      b.setAttribute('role', 'menuitemradio'); b.setAttribute('aria-checked', s.wert === stufeJetzt ? 'true' : 'false');
      const tx = h('span', 'stufe-tx'); tx.append(h('b', null, s.titel), h('small', null, s.text));
      b.append(icon(s.wert === stufeJetzt ? 'check' : 'cap'), tx);
      b.addEventListener('click', () => { zu(); if (s.wert !== stufeJetzt) stufeSetzen(s.wert); });
      m.append(b);
    }
    m.append(h('div', 'stufe-hinweis', 'Nova schlägt dir die nächste Stufe vor, wenn du so weit bist. Deine Rechte ändern sich dabei nie.'));
    document.body.append(m);
    const r = anker.getBoundingClientRect();
    m.style.top = Math.round(r.bottom + 6) + 'px';
    m.style.left = Math.round(Math.max(10, Math.min(r.left, window.innerWidth - m.offsetWidth - 10))) + 'px';
    setTimeout(() => document.addEventListener('click', aussen, true), 0);
  }
  { const sb = byId('stufe-btn'); if (sb) sb.addEventListener('click', (e) => { e.stopPropagation(); stufeMenue(sb); }); }

  // ---- Reiterleiste oben: Chat, parallele Chats, laufende/angeheftete Anwendungen, eigene Reiter ----------------
  // Wie "Chat" und "Code" oben in Claude: man wechselt oben zwischen dem normalen Chat und Anwendungen, die
  // nebenher weiterlaufen. Eigene Reiter (Name + Symbol) legt der Mensch mit "+" an - oder Nova (Werkzeug 'reiter').
  let eigeneReiter = [];
  const laufendeApps = new Map();          // Anwendung -> laeuft gerade im Hintergrund (z.B. Entwickler-Team)
  const SPUR_SYMBOL = { 'KI-Rat': 'bot', Proben: 'users', Musik: 'music', Automaton: 'cpu' };
  // Anwendungen mit eigenem parallelem Chat: Reiter der Anwendung und ihr Chat sind EIN Reiter oben.
  const ANWENDUNG_SPUR = { kirat: 'KI-Rat', proben: 'Proben', musik: 'Musik', automaton: 'Automaton' };
  function spurVonAnwendung(m) {
    const n = ANWENDUNG_SPUR[m];
    return n ? [...spuren.values()].find((s) => s.name === n) : null;
  }
  async function anwendungOeffnen(m) {   // Anwendung zeigen und - falls sie einen eigenen Chat hat - dorthin wechseln
    const s = spurVonAnwendung(m);
    if (s && s.id !== aktiveSpur) await spurWechseln(s.id);
    Werkzeug.open(m);
  }
  const REITER_SYMBOLE = ['bot', 'chat', 'code', 'scale', 'users', 'music', 'mic', 'globe', 'shield', 'bug', 'cpu',
    'sparkles', 'mail', 'sun', 'cap', 'activity', 'refresh', 'palette', 'smartphone', 'sliders', 'bell', 'star',
    'folder', 'image', 'search', 'zap', 'book'];
  async function reiterLaden() {
    const r = await getJson('/api/reiter');
    if (r && Array.isArray(r.laufend)) { laufendeApps.clear(); for (const m of r.laufend) laufendeApps.set(m, true); }
    if (r && Array.isArray(r.reiter)) { eigeneReiter = r.reiter; renderSpurLeiste(); }
  }
  function appLaeuft(name, an) {
    const vorher = laufendeApps.has(name);
    if (an) laufendeApps.set(name, true); else laufendeApps.delete(name);
    if (vorher !== !!an) renderSpurLeiste();
  }
  function reiterKnopf(text, symbol, aktiv, onClick, extra) {
    const tab = h('button', 'spur-tab' + (aktiv ? ' aktiv' : ''));
    tab.type = 'button';
    tab.setAttribute('role', 'tab');
    tab.setAttribute('aria-selected', aktiv ? 'true' : 'false');
    if (symbol) tab.append(icon(symbol));
    tab.append(h('span', 'spur-name', text));
    if (extra && extra.busy) { const d = h('span', 'spur-dot busy'); d.title = 'läuft'; tab.append(d); }
    else if (extra && extra.neu) { const d = h('span', 'spur-dot neu'); d.title = 'Neues'; tab.append(d); }
    tab.addEventListener('click', onClick);
    if (extra && extra.schliessen) {
      const x = h('button', 'spur-x');
      x.type = 'button'; x.title = extra.schliessenText || 'Schließen';
      x.setAttribute('aria-label', (extra.schliessenText || 'Schließen') + ': ' + text);
      x.append(icon('x'));
      x.addEventListener('click', (e) => { e.stopPropagation(); extra.schliessen(); });
      tab.append(x);
    }
    return tab;
  }
  async function zumChat(id) {          // Reiter "Chat"/paralleler Chat: ganze Seite schliessen, Spur waehlen
    if (Werkzeug.seite()) Werkzeug.close();
    if (id && id !== aktiveSpur) await spurWechseln(id);
    else renderSpurLeiste();
  }
  async function chatReiterOeffnen(r) {  // eigener Chat-Reiter = paralleler Chat mit diesem Namen
    if (Werkzeug.seite()) Werkzeug.close();
    await spurFuerAnwendung(r.name);
  }
  function reiterInhalt() {
    const teile = [];
    let wzAktiv = '', seite = false, modi = {};
    try { wzAktiv = Werkzeug.aktivName(); seite = Werkzeug.seite(); modi = Werkzeug.modi(); } catch (e) { /* noch beim Start */ }
    const chatNamen = new Map(eigeneReiter.filter((r) => r.ziel === 'chat').map((r) => [r.name, r]));
    // Chats, die zu einer gezeigten Anwendung gehoeren, stecken in deren Reiter (kein doppelter "KI-Rat")
    const appSpuren = new Set();
    for (const m of Object.keys(ANWENDUNG_SPUR)) { const s = modi[m] && spurVonAnwendung(m); if (s) appSpuren.add(s.id); }
    // 1) Chat + parallele Chats
    for (const s of spuren.values()) {
      if (appSpuren.has(s.id)) continue;
      const eigener = chatNamen.get(s.name);
      const name = s.id === 'haupt' ? 'Chat' : (s.name || s.id);
      const sym = s.id === 'haupt' ? 'chat' : (eigener ? eigener.symbol : (SPUR_SYMBOL[s.name] || 'chat'));
      teile.push(reiterKnopf(name, sym, s.id === aktiveSpur && !seite, () => zumChat(s.id), {
        busy: s.busy, neu: s.unread && s.id !== aktiveSpur,
        schliessen: s.id === 'haupt' ? null : () => spurSchliessen(s.id), schliessenText: 'Chat schließen' }));
    }
    if (!spuren.size) teile.push(reiterKnopf('Chat', 'chat', !seite, () => zumChat('haupt')));
    // 2) eigene Chat-Reiter ohne offene Spur
    const offeneNamen = new Set([...spuren.values()].map((s) => s.name));
    for (const r of eigeneReiter.filter((x) => x.ziel === 'chat' && !offeneNamen.has(x.name))) {
      teile.push(reiterKnopf(r.name, r.symbol, false, () => chatReiterOeffnen(r), {
        schliessen: () => reiterEntfernen(r.id), schliessenText: 'Reiter entfernen' }));
    }
    // 3) Anwendungen: angeheftete, gerade offene und im Hintergrund laufende
    const gezeigt = new Set();
    for (const r of eigeneReiter.filter((x) => x.ziel.startsWith('modus:'))) {
      const m = r.ziel.slice(6); if (!modi[m]) continue;
      gezeigt.add(m);
      const sp = spurVonAnwendung(m);
      const an = wzAktiv === m || (!seite && !!sp && sp.id === aktiveSpur);
      teile.push(reiterKnopf(r.name, r.symbol, an, () => anwendungOeffnen(m), {
        busy: laufendeApps.has(m) || (sp && sp.busy), neu: sp && sp.unread && sp.id !== aktiveSpur,
        schliessen: () => reiterEntfernen(r.id), schliessenText: 'Reiter entfernen' }));
    }
    const mitChat = Object.keys(ANWENDUNG_SPUR).filter((m) => spurVonAnwendung(m));   // KI-Rat & Co. mit laufendem Chat
    const extra = [...new Set([wzAktiv, ...laufendeApps.keys(), ...mitChat])].filter((m) => m && modi[m] && !gezeigt.has(m));
    for (const m of extra) {
      const sp = spurVonAnwendung(m);
      const zu = sp ? () => { if (wzAktiv === m) Werkzeug.close(); spurSchliessen(sp.id); }
        : wzAktiv === m ? () => Werkzeug.close() : null;
      const an = wzAktiv === m || (!seite && !!sp && sp.id === aktiveSpur);
      teile.push(reiterKnopf(modi[m].titel, modi[m].icon, an, () => anwendungOeffnen(m), {
        busy: laufendeApps.has(m) || (sp && sp.busy), neu: sp && sp.unread && sp.id !== aktiveSpur,
        schliessen: zu, schliessenText: sp ? 'Anwendung und ihren Chat schließen' : 'Anwendung schließen' }));
    }
    const add = h('button', 'spur-add');
    add.type = 'button'; add.title = 'Neuer Reiter: paralleler Chat, Anwendung anheften oder eigener Reiter';
    add.setAttribute('aria-label', 'Neuer Reiter');
    add.append(icon('plus'));
    add.addEventListener('click', (e) => { e.stopPropagation(); reiterMenue(add); });
    teile.push(add);
    return teile;
  }
  function renderSpurLeiste() {
    for (const id of ['spur-leiste', 'wz-reiter']) {
      const bar = byId(id);
      if (!bar) continue;
      bar.hidden = false;
      bar.replaceChildren(...reiterInhalt());
    }
  }
  async function reiterEntfernen(rid) {
    const r = await post('/api/reiter', { aktion: 'entfernen', id: rid });
    if (r && Array.isArray(r.reiter)) { eigeneReiter = r.reiter; renderSpurLeiste(); }
  }
  async function reiterAnlegen(daten) {
    const r = await post('/api/reiter', { aktion: 'anlegen', ...daten });
    if (r && Array.isArray(r.reiter)) eigeneReiter = r.reiter;
    if (r && r.ok) { renderSpurLeiste(); toast('Reiter „' + daten.name + '“ angelegt.', 'ok'); return true; }
    toast((r && r.error) || 'Ging nicht.', 'error');
    return false;
  }
  function reiterMenue(anker) {
    const alt = document.querySelector('.reiter-menue'); if (alt) { alt.remove(); return; }
    const m = h('div', 'reiter-menue'); m.id = 'reiter-menue'; m.setAttribute('role', 'menu');
    const zu = () => { m.remove(); document.removeEventListener('click', aussen, true); };
    const aussen = (e) => { if (!m.contains(e.target)) zu(); };
    const eintrag = (sym, text, onClick) => {
      const b = h('button', 'reiter-eintrag'); b.type = 'button'; b.setAttribute('role', 'menuitem');
      b.append(icon(sym), h('span', null, text));
      b.addEventListener('click', () => { zu(); onClick(); });
      m.append(b);
    };
    eintrag('chat', 'Neuer Chat (läuft parallel)', () => spurNeu());
    m.append(h('div', 'reiter-titel', 'Anwendung als Reiter anheften'));
    const modi = Werkzeug.modi();
    const schon = new Set(eigeneReiter.map((r) => r.ziel));
    const liste = h('div', 'reiter-apps');
    for (const [name, md] of Object.entries(modi)) {
      if (schon.has('modus:' + name)) continue;
      const b = h('button', 'reiter-eintrag klein'); b.type = 'button';
      b.append(icon(md.icon), h('span', null, md.titel));
      b.addEventListener('click', () => { zu(); reiterAnlegen({ name: md.titel, symbol: REITER_SYMBOLE.includes(md.icon) ? md.icon : 'sparkles', ziel: 'modus:' + name }); });
      liste.append(b);
    }
    m.append(liste);
    m.append(h('div', 'reiter-titel', 'Eigener Reiter'));
    const form = h('div', 'reiter-form');
    const nameIn = h('input', 'input'); nameIn.placeholder = 'Name, z. B. „Recherche“'; nameIn.maxLength = 30;
    const zielSel = h('select', 'input');
    const o0 = h('option', null, 'Eigener paralleler Chat'); o0.value = 'chat'; zielSel.append(o0);
    for (const [name, md] of Object.entries(modi)) { const o = h('option', null, md.titel); o.value = 'modus:' + name; zielSel.append(o); }
    let symbol = 'bot';
    const symBox = h('div', 'reiter-symbole');
    for (const s of REITER_SYMBOLE) {
      const b = h('button', 'reiter-symbol' + (s === symbol ? ' aktiv' : '')); b.type = 'button'; b.title = s;
      b.append(icon(s));
      b.addEventListener('click', () => { symbol = s; for (const x of symBox.children) x.classList.toggle('aktiv', x === b); });
      symBox.append(b);
    }
    const ok = h('button', 'btn primary small', 'Anlegen'); ok.type = 'button';
    const anlegen = async () => {
      const name = nameIn.value.trim();
      if (!name) { nameIn.focus(); return; }
      if (await reiterAnlegen({ name, symbol, ziel: zielSel.value })) zu();
    };
    ok.addEventListener('click', anlegen);
    nameIn.addEventListener('keydown', (e) => { if (e.key === 'Enter') { e.preventDefault(); anlegen(); } if (e.key === 'Escape') zu(); });
    form.append(nameIn, zielSel, symBox, ok);
    m.append(form);
    document.body.append(m);
    const r = anker.getBoundingClientRect();
    m.style.top = Math.round(r.bottom + 6) + 'px';
    m.style.left = Math.round(Math.min(r.left, window.innerWidth - m.offsetWidth - 10)) + 'px';
    setTimeout(() => document.addEventListener('click', aussen, true), 0);
  }
  // Eigenes Fenster (Solo): nur dieses Werkzeug - KI-Rat & Co. mit ihrem eigenen parallelen Chat
  let soloLaeuft = false;
  async function soloStarten() {
    soloLaeuft = true;
    const m = Werkzeug.modi()[SOLO_WZ];
    if (!m) { toast('Dieses Werkzeug gibt es nicht.', 'error'); return; }
    soloTitel = 'Nova – ' + m.titel;
    document.title = soloTitel;
    await spurLaden();
    const mitChat = !!ANWENDUNG_SPUR[SOLO_WZ];
    if (mitChat) await spurFuerAnwendung(ANWENDUNG_SPUR[SOLO_WZ]);
    Werkzeug.openSolo(SOLO_WZ, mitChat);
  }
  async function spurFuerAnwendung(name) {   // eigenen parallelen Chat (Name) finden oder anlegen und dorthin wechseln
    let s = [...spuren.values()].find((x) => x.name === name);
    if (!s) {
      const r = await post('/api/spur', { action: 'neu', name });
      if (!(r && r.ok && r.spur)) {
        toast(((r && r.error) || 'Kein weiterer paralleler Chat möglich.') + ' Ich nutze den aktuellen Chat.', 'info', 6000);
        return false;
      }
      s = { id: r.spur, name, busy: false, unread: false };
      spuren.set(r.spur, s);
    }
    if (s.id !== aktiveSpur) await spurWechseln(s.id);
    return true;
  }

  async function spurLaden() {   // die Spurenliste vom Server holen und die Leiste aktualisieren
    const r = await post('/api/spur', { action: 'liste' });
    if (!r || !r.ok || !Array.isArray(r.spuren)) return;
    const ids = new Set(r.spuren.map((x) => x.id));
    for (const x of r.spuren) {
      if (x.id === 'preisfinder') continue;   // laeuft im eigenen Fenster "Preisfinder"
      const s = spuren.get(x.id) || { id: x.id, unread: false };
      s.name = x.name || x.id; s.busy = !!x.busy; spuren.set(x.id, s);
    }
    for (const id of [...spuren.keys()]) if (id !== aktiveSpur && !ids.has(id)) spuren.delete(id);
    if (aktiveSpur !== 'haupt' && !ids.has(aktiveSpur)) {   // aktive Spur gibt es nicht mehr (z.B. Neustart) -> zurueck zur Haupt-Spur
      spuren.delete(aktiveSpur);
      aktiveSpur = 'haupt';
      renderSpurLeiste();
      spurReSync();
      return;
    }
    renderSpurLeiste();
  }

  async function spurReSync() {   // Zustand + Verlauf der aktiven Spur frisch laden
    const st = await getJson(mitSpur('/api/state'));
    if (st) applyState(st);
    loadHistory();
  }

  async function spurWechseln(id) {
    if (id === aktiveSpur || !spuren.has(id)) return;
    aktiveSpur = id;
    const s = spuren.get(id); if (s) s.unread = false;
    renderSpurLeiste();
    clearChat();
    await spurReSync();
  }

  async function spurNeu() {
    const name = 'Chat ' + (spuren.size + 1);
    const r = await post('/api/spur', { action: 'neu', name });
    if (r && r.ok && r.spur) {
      spuren.set(r.spur, { id: r.spur, name, busy: false, unread: false });
      renderSpurLeiste();
      spurWechseln(r.spur);
    } else if (r && r.error) {
      toast(r.error, 'error');
    }
  }

  async function spurSchliessen(id) {
    if (id === 'haupt') return;
    const r = await post('/api/spur', { action: 'schliessen', spur: id });
    if (r && r.ok) {
      spuren.delete(id);
      if (aktiveSpur === id) { aktiveSpur = 'haupt'; renderSpurLeiste(); clearChat(); spurReSync(); }
      else renderSpurLeiste();
    } else if (r && r.error) {
      toast(r.error, 'error');
    }
  }

  /** Chat leeren (neues Gespraech oder Neuaufbau aus dem Verlauf). */
  function clearChat() {
    loeschen.schluss();
    if (reply) { reply.dispose(); reply = null; }
    msgs.replaceChildren();
    markLatest();
    voiceSetupCard = null;
    pendingSent.length = 0;
    jumpBtn.hidden = true;
    moodSync(); // keine laufende Antwort mehr -> Sphaere nicht weiter "nachdenken" lassen
  }

  // Erzeugte Bilder stehen im Verlauf VOR der Antwort, zu der sie gehoeren (role "image"):
  // sie kommen oben in die naechste Antwort-Blase – sonst (keine Antwort danach) in eine eigene.
  let histImgs = [];
  function flushHistImgs() {
    if (!histImgs.length) return;
    const list = histImgs;
    histImgs = [];
    const r = new Reply();
    for (const ev of list) r.image(ev);
    r.finish('done');
  }

  function addFromHistory(m) {
    if (!m || typeof m !== 'object') return;
    const text = String(m.text == null ? '' : m.text);
    if (m.role === 'image') { histImgs.push(m); return; }
    if (m.role === 'assistant') {
      const list = histImgs;
      histImgs = [];
      const r = new Reply(m.zeit);
      for (const ev of list) r.image(ev);
      r.text(text);
      r.finish('done');
      return;
    }
    flushHistImgs();
    if (m.role === 'user') {
      addUser(text, HL.normBilder(m.images).map(serverImg).filter(Boolean), m.zeit, m.images);
      if (text.trim()) rememberOwn(text.trim());
    } else if (m.role === 'notice') {
      if (m.level === 'afk') addAfkNotice(text); // AFK-Schritt (Trennzeile) oder Bericht (Karte)
      else if (m.level === 'sehen') addSehenNotice(text);
      else if (m.level === 'spiel' && window.NovaSpiel && Array.isArray(m.bilder)) window.NovaSpiel.bericht(text, m.bilder);
      else addCard(m.level, text, karteKnopf(m.knopf));
    } else if (m.role === 'error') addError(text);
  }

  async function loadHistory(isResync) {
    const gen = ++histGen;
    if (!isResync) resyncCount = 0;
    resyncWait = false;
    loadingHistory = true;
    buffered = [];
    const data = await getJson(mitSpur('/api/history'));
    if (gen !== histGen || ended) return; // eine neuere Ladung laeuft schon
    const later = buffered;
    buffered = [];
    loadingHistory = false;
    const list = data && Array.isArray(data.messages) ? data.messages : null;
    if (!list) {
      // Verlauf nicht bekommen: sichtbaren Chat behalten, neue Ereignisse trotzdem zeigen
      toast('Der Verlauf konnte nicht geladen werden.', 'error');
      historyReady = true;
      replay(later, []);
      updateEmpty();
      return;
    }
    // Neu aufbauen (auch nach einer Unterbrechung). Eine laufende Antwort bleibt stehen –
    // sie ist im Verlauf noch nicht enthalten.
    const wasBusy = busy;
    const keep = wasBusy ? reply : null;
    if (keep) reply = null;
    clearChat();
    ownMsgs.length = 0;
    recallIdx = -1;
    histBuilding = true;
    histImgs = [];
    try {
      const bildNids = [];       // Bilder kommen erst mit der naechsten Antwort auf den Schirm
      for (const m of list) {
        const vorher = msgs.childElementCount;
        addFromHistory(m);
        if (!m || !m.nid) continue;
        if (m.role === 'image') { bildNids.push(m.nid); continue; }
        const neue = [...msgs.children].slice(vorher);
        const ziel = neue[neue.length - 1];
        if (!ziel) continue;
        ziel.dataset.nid = bildNids.splice(0).concat(m.nid).join(' ');
        ziel.dataset.rolle = m.role;
      }
      flushHistImgs();
      if (bildNids.length && msgs.lastElementChild) msgs.lastElementChild.dataset.nid = bildNids.join(' ');
    } finally {
      histBuilding = false;
    }
    if (keep) { msgs.append(keep.row); reply = keep; }
    else if (wasBusy && !afkRunning()) ensureReply().placeholder = true; // Antwort laeuft, ihr Anfang fehlt
    historyReady = true;
    // Der Anfang der laufenden Antwort fehlt evtl. -> nach ihrem Ende den Verlauf neu laden
    resyncOnEnd = wasBusy;
    // Was schon im Verlauf steht, nicht noch einmal anzeigen
    const tail = list.slice(-12)
      .filter((m) => m && (m.role === 'user' || m.role === 'notice' || m.role === 'error' || m.role === 'image'))
      .map((m) => ({ role: m.role, text: replayKey(m.role, m) }));
    replay(later, tail);
    updateEmpty();
    toBottom(true);
    moodSync();
  }

  /** Vergleichswert "schon im Verlauf?": Text (Nutzer: + Bild-Adressen), erzeugtes Bild: seine Adresse. */
  function replayKey(kind, m) {
    if (kind === 'image') return HL.normBilder([m]).map((b) => b.url).join('');
    if (kind === 'user') return HL.echoSchluessel(m.text, m.images);
    return String(m.text == null ? '' : m.text).trim();
  }

  /** Gepufferte Ereignisse nachspielen; Doppeltes (schon im Verlauf) auslassen. */
  function replay(events, tail) {
    flushing = true;
    try {
      for (const ev of events) {
        if (ended) break;
        if (ev.type === 'reset') tail.length = 0;
        if (ev.type === 'user' || ev.type === 'notice' || ev.type === 'error' || ev.type === 'image') {
          const t = replayKey(ev.type, ev);
          const k = tail.findIndex((x) => x.role === ev.type &&
            (x.text === t || (ev.type === 'error' && x.text && t.endsWith(x.text))));
          if (k >= 0) {
            tail.splice(0, k + 1);
            if (ev.type === 'error') { endReply('error'); setBusy(false); maybeResync(); }
            continue;
          }
        }
        handleEvent(ev);
      }
    } finally {
      flushing = false;
    }
  }

  /** Nach dem Ende einer Antwort, deren Anfang evtl. fehlte, den Verlauf neu laden. */
  function maybeResync() {
    if (!(resyncOnEnd || flushing)) return;
    resyncOnEnd = false;
    if (resyncCount >= 2) return;
    // Nicht sofort: mit der Warteschlange beginnt die naechste Runde genau jetzt – ihre Ereignisse
    // stuenden sonst schon im Verlauf UND kaemen noch einmal live. Erst laden, wenn der Server ruhig ist.
    resyncWait = true;
    resyncIfQuiet();
  }
  /** Aus "done"/"state": Verlauf nachladen, sobald keine Antwort mehr laeuft und nichts mehr wartet. */
  function resyncIfQuiet() {
    if (!resyncWait || loadingHistory || ended) return;
    if (state.busy === true || queueAll().length) return;
    resyncWait = false;
    resyncCount++;
    setTimeout(() => loadHistory(true), 0);
  }

  // Fuer sehen.js (Live-Sehen): Hinweise und Name - sonst nichts von innen
  window.NovaApp = Object.freeze({
    toast: (text, kind, ms) => toast(text, kind, ms),
    name: () => kiName(),
    providerName: () => String(state.provider_name || state.provider || ''),
    card: (level, text) => addCard(level, text), // Spielbericht (spiel.js): Karte, Bilder haengt spiel.js an
  });

  let kopplungTeilt = false;   // Live-Kopplung: wird der Bildschirm gerade geteilt? (Hinweis-Rahmen)
  function handleEvent(ev) {
    // Gehoert das Ereignis zu einer ANDEREN Spur (nicht der sichtbaren)? Dann nur deren Reiter
    // aktualisieren und die Hauptansicht in Ruhe lassen. Ungetaggte Ereignisse = Haupt-Spur.
    const evSpur = ev.spur || 'haupt';
    if (evSpur !== aktiveSpur && (FLOW.has(ev.type) || ev.type === 'state')) {
      spurHintergrund(evSpur, ev);
      return;
    }
    if (loadingHistory && FLOW.has(ev.type)) { buffered.push(ev); return; }
    switch (ev.type) {
      case 'hello':
        retry = 0;
        setConnected(true);
        // (neu) verbunden: verpasste "speaking aus" / "ask_done" nicht nachtragen muessen
        setSpeaking(false);
        if (ev.state && ev.state.busy === false) dropAsks();
        // getrennt gewesen: evtl. "off" verpasst – laeuft Jarvis nicht mehr, nichts mehr ignorieren
        if (jv.left && ev.state && ev.state.jarvis !== true) { jv.left = false; endClosing(); }
        updHello();
        spurLaden();   // Spuren-Leiste nach (Neu-)Verbinden aktualisieren
        reiterLaden();
        if (SOLO_WZ && !soloLaeuft) soloStarten();
        if (aktiveSpur === 'haupt') { applyState(ev.state); loadHistory(); }
        else { spurReSync(); }   // eine Neben-Spur ist sichtbar: deren Stand frisch holen
        // Update-Ladebildschirm nach dem (Neu-)Verbinden: laeuft eins, wieder zeigen; sonst wegraeumen
        if (ev.state && ev.state.update_fortschritt) updLadenZeigen(ev.state.update_fortschritt);
        else if (updL.stand && !updL.stand.fehler && updL.stand.phase !== 'neustart') updLadenWeg();
        if (helloCount++ > 0) loadAppearance(true); // nach dem Neuverbinden: evtl. verpasste Aenderungen
        break;
      case 'state':
        applyState(ev.state);
        resyncIfQuiet();
        break;
      case 'update_fortschritt': // Update-Ladebildschirm: Schritt, Bytes, Tempo, Restzeit
        updLadenZeigen(ev);
        break;
      case 'update_fertig': { // erster Start nach einem Update
        const dauer = Number(ev.dauer_s) || 0;
        toast('Update fertig – Nova ' + vshow(ev.version || '') + ' ist da'
          + (dauer ? ' (Neustart: ' + Math.round(dauer) + ' s)' : '') + '.', 'ok', 6000);
        break;
      }
      case 'aufwachen': // Wachwort gehoert ("Hey Nova"): gleich zuhoeren (abschaltbar: /wachwort sprechen aus)
        if (ev.sprechen) startJarvis();
        break;
      case 'show_start': // /show: echte Live-Vorfuehrung starten (Plan holen, einmal fragen, abspielen)
        ShowModus.oeffnen();
        break;
      case 'werkstatt': // neue Nachricht in der KI-Werkstatt -> offenen Reiter live aktualisieren
        Werkzeug.werkstattLive();
        break;
      case 'waechter': // ein Auslöser hat gemeldet -> offenen Wächter-Reiter aktualisieren
        Werkzeug.waechterLive();
        break;
      case 'virenscan': case 'virenscan_fund': // Virenscanner: Fortschritt / neuer Fund -> offenen Reiter live nachführen
        Werkzeug.virenscanLive(ev);
        break;
      case 'webcrawler': // Webcrawler: besuchte Seite / Fund / Start / Ende -> offenen Reiter live nachführen
        Werkzeug.webcrawlerLive(ev);
        break;
      case 'adblocker_demo': // Live-Demo im Adblocker-Reiter: Zeile für Zeile
        Werkzeug.adblockerLive(ev);
        break;
      case 'umfrage': umfrageZeigen(); break;   // freiwillige Frage des Nova-Teams (abfrageplan.py)
      case 'auftraege': // Nova hat abgehakt/angelegt/gestrichen -> Reiter + Zähler neu
        if (window.NovaAuftraege) window.NovaAuftraege.live();
        break;
      case 'adblocker': // Adblocker an/aus/Liste geändert (Reiter oder Nova im Chat) -> offenen Reiter neu laden
        Werkzeug.adblockerLive();
        break;
      case 'lernen': // Lernstapel angelegt/gelöscht/gewertet (Reiter oder Nova im Chat) -> offenen Reiter neu laden
        Werkzeug.lernenLive();
        break;
      case 'geraete': // Optimierung angewendet/rückgängig -> offenen Gerätemanager neu laden
        Werkzeug.geraeteLive();
        break;
      case 'reiter':         // eigene Reiter geaendert (z.B. Nova hat einen angelegt)
        reiterLaden();
        break;
      case 'entwicklerteam': // Entwickler-Team: Fortschritt live; fertig bei geschlossenem Reiter -> kurzer Hinweis
        appLaeuft('entwicklerteam', !!ev.laeuft);
        if (!Werkzeug.entwicklerteamLive(ev) && ev.ende) {
          toast('Das Entwickler-Team ist fertig – das Ergebnis steht im Reiter „Entwickler-Team“.', 'ok');
        }
        break;
      case 'blank_msg': case 'blank_chunk': case 'blank_done': // Blanke KI laeuft im eigenen Fenster (/blank)
        break;
      case 'premium_unlock': // Premium freigeschaltet: Vollbild-Feier mit Konfetti
        feierePremium(ev);
        break;
      case 'premium_neustart': // Modus geaendert (entzogen/abgelaufen/hochgestuft): Fenster zu, neues auf
        zeigeNeustart(ev && ev.grund);
        break;
      case 'cloud_neustart': // Cloud-Nova startet nach einem Update neu: warten, dann die Seite neu laden
        cloudNeustartAbwarten();
        break;
      case 'entwickler_nachricht': // Nachricht/Rundruf vom Entwickler: Pop-up
        zeigeEntwicklerNachricht(ev && ev.text);
        break;
      case 'dialer': // Nova legt einen Anruf bereit: Dialer oeffnen (sie waehlt nie selbst)
        oeffneDialer(ev && ev.nummer);
        break;
      case 'user':
        onUserEcho(ev);
        break;
      case 'einwurf':
        // Deine Nachricht kam mitten in der Aufgabe an: die bisherige Antwort abschließen – deine Nachricht
        // erscheint darunter, und was Nova jetzt schreibt, kommt in eine neue Blase (sie arbeitet weiter).
        if (reply) endReply('done');
        break;
      case 'start':
        if (reply) endReply('done');
        ensureReply();
        rs.phase = 'thinking';
        setBusy(true);
        break;
      case 'thinking':
        if (ev.on) {
          ensureReply().thinking(true);
          if (rs.phase !== 'working') rs.phase = 'thinking';
        } else if (reply) reply.thinking(false);
        moodSync();
        break;
      case 'gedanken':
        // Novas Gedanken live (Denk-Tiefe): klein und grau, klappt zu, sobald die Antwort beginnt.
        ensureReply().gedanken(String(ev.text == null ? '' : ev.text));
        if (rs.phase !== 'working') rs.phase = 'thinking';
        break;
      case 'chunk':
        ensureReply().text(String(ev.text == null ? '' : ev.text));
        rs.phase = 'writing';
        sphere.pulse();
        moodSync();
        break;
      case 'live_schreiben':
        liveSchreibenZeigen(ev);
        rs.phase = 'writing';
        break;
      case 'tool':
        liveSchreibenWeg();
        ensureReply().tool(String(ev.name || ''), ev.agent ? String(ev.agent) : null, ev.detail ? String(ev.detail) : '');
        if (rs.phase !== 'working') sphere.kick(0.4);
        rs.phase = 'working';
        moodSync();
        break;
      case 'agent':
        ensureReply().agent(ev.phase, ev.role, ev.task ? String(ev.task) : '');
        rs.phase = 'working';
        moodSync();
        break;
      case 'budget':
        // Werkzeug-Budget-Skala in der Statuszeile (Auftrag 7, Punkt 1): "Werkzeuge 2/6".
        wzBudget = { benutzt: Number(ev.benutzt) || 0, budget: Number(ev.budget) || 0 };
        updateStatus();
        break;
      case 'info': {
        const t = String(ev.text || '');
        if (/^Live-Mitschrift/i.test(t)) jvSetupInfo(t, 'info');
        if (reply) reply.info(t);
        else addInfoLine(t); // ausserhalb einer Antwort keine leere Blase mit Tipp-Punkten
        break;
      }
      case 'rechnung': {
        // Ehrliche Schlusszeile nach groesseren Aufgaben (P1.2) - als dezente Info-Zeile.
        const rt = String(ev.text || '');
        if (reply) reply.info(rt); else addInfoLine(rt);
        break;
      }
      case 'done':
        liveSchreibenWeg();
        endReply('done');
        Werkzeug.neueAntwort();
        setBusy(false);
        sphere.settle();
        if (window.NovaAvatar) NovaAvatar.react('freut');
        maybeResync();
        if (!ersteAntwortDa) { ersteAntwortDa = true; setTimeout(() => ersteFragen(state), 1500); }
        break;
      case 'stopped':
        liveSchreibenWeg();
        endReply('stopped');
        setBusy(false);
        sphere.flinch(false);
        maybeResync();
        break;
      case 'error':
        endReply('error');
        addError(String(ev.text || ''));
        setBusy(false);
        sphere.flicker();
        if (window.NovaAvatar) NovaAvatar.react('fehler');
        maybeResync();
        break;
      case 'mail_entwurf':
        mailEntwurfKarte(ev);
        break;
      case 'notice':
        if (/Live-Mitschrift/i.test(String(ev.text || '')) && jv.live === false) jvSetupInfo(String(ev.text), ev.level);
        if (ev.level === 'afk') addAfkNotice(String(ev.text || ''));
        else if (ev.level === 'sehen') addSehenNotice(String(ev.text || ''));
        else addCard(ev.level, String(ev.text || ''), karteKnopf(ev.knopf));
        break;
      case 'afk_report':
        onAfkReport(ev);
        break;
      case 'retract':
        onRetract();
        break;
      case 'sehen_still':
        onSehenStill(ev);
        break;
      case 'sehen': // kleiner Zwischenstand von Live-Sehen (hoechstens einmal pro Sekunde)
        if (ev.sehen && typeof ev.sehen === 'object' && state && typeof state === 'object') {
          state.sehen = ev.sehen;
          sehenTitel();
          if (window.NovaSehen) window.NovaSehen.zustand(state);
        }
        break;
      case 'spiel': // Zwischenstand des Spielmodus
        if (ev.spiel && typeof ev.spiel === 'object' && state && typeof state === 'object') {
          state.spiel = ev.spiel;
          if (window.NovaSpiel) window.NovaSpiel.zustand(state);
        }
        break;
      case 'spiel_bericht':
        if (window.NovaSpiel) window.NovaSpiel.bericht(String(ev.text || ''), Array.isArray(ev.bilder) ? ev.bilder : []);
        else addCard('ok', String(ev.text || ''));
        break;
      case 'spiel_vorschlag':
        if (window.NovaSpiel) window.NovaSpiel.oeffnen({ ziel: String(ev.ziel || ''), modus: String(ev.modus || 'normal'), vorschlag: true });
        break;
      case 'aside_start':   // Zwischenfrage beginnt (nebenbei, waehrend die Hauptantwort laeuft)
        asideStart(ev);
        break;
      case 'aside_chunk':
        asideChunk(ev);
        break;
      case 'aside_end':
        asideEnd(ev);
        break;
      case 'aside_error':
        asideError(ev);
        break;
      case 'queue_returned':
        onQueueReturned(ev);
        break;
      case 'image': // erzeugtes Bild: in die laufende Antwort (sonst eine eigene, fertige Blase)
        if (reply) reply.image(ev);
        else {
          const r = new Reply();
          if (r.image(ev)) r.finish('done');
          else { r.row.remove(); updateEmpty(); }
        }
        sphere.pulse();
        break;
      case 'image_progress':
        if (reply) reply.progress(ev.text);
        break;
      case 'reset':
        clearChat();
        asideBubbles.clear();   // laufende Zwischenfragen gehoeren zum alten Verlauf
        resyncOnEnd = false;
        resyncWait = false;
        updateEmpty();
        toBottom(true);
        break;
      case 'verlauf_neu':   // anderer Gespraechs-Faden: den Verlauf frisch laden
        loadHistory();
        break;
      case 'ask':
        showAsk(ev);
        break;
      case 'ask_done':
        closeAsk(ev.id);
        break;
      case 'voice':
        onVoiceEvent(ev);
        break;
      case 'bye':
        onBye();
        break;
      case 'jarvis':
        onJarvisEvent(ev);
        break;
      case 'heard':
        onHeard(ev);
        break;
      case 'level':
        if (jv.open && !jv.left) orb.level(Number(ev.value));
        break;
      case 'mic':
        // Pegel beim Mikrofon-Knopf / F2: die Sphaere waechst und leuchtet mit der Stimme
        if (voice.phase !== 'idle' && !jv.open) sphere.level(Number(ev.level));
        break;
      case 'speaking':
        // Vorlesen am PC: die Sphaere spricht mit
        setSpeaking(ev.on === true);
        break;
      case 'say':
        onSay(ev);
        break;
      case 'say_end':
        onSayEnd(ev);
        break;
      case 'hush':
        onHush(ev);
        break;
      case 'open':
        if (ended) break;
        if (ev.what === 'jarvis') { if (!jv.open && !jv.closing) { jv.left = false; openJarvisView(false, 'listening'); } }
        else if (ev.what === 'tutorial') startTour();
        else if (ev.what === 'feedback') openFeedback({ trigger: 'menue' });
        else if (ev.what === 'handy' && window.NovaSehen) window.NovaSehen.handyDialog(true); // /sehen handy
        else if (ev.what === 'spiel' && window.NovaSpiel) window.NovaSpiel.oeffnen({ ziel: String(ev.ziel || ''), modus: String(ev.modus || 'normal') });
        else if (ev.what === 'werkzeug' && ev.werkzeug) Werkzeug.open(String(ev.werkzeug)); // z. B. /scan -> Virenscanner-Reiter
        break;
      case 'schutz': {         // Schutzwaechter: Drosseln, Gefahr, Herunterfahren (Countdown), Schadsoftware
        if (ev.art === 'herunterfahren') schutzBanner(ev.text, ev.countdown || 120);
        else if (ev.art === 'abgebrochen') { schutzBanner(null); toast(ev.text, 'ok', 6000); }
        else toast(ev.text, ev.art === 'ok' ? 'ok' : ev.art === 'gefahr' || ev.art === 'schadware' ? 'error' : 'info',
          ev.art === 'gefahr' || ev.art === 'schadware' ? 12000 : 7000);
        Werkzeug.schutzLive(ev);
        break;
      }
      case 'partner':          // Live-Kopplung: Ereignis der anderen Nova (Handy/PC)
        Werkzeug.kopplungEreignis(ev);
        break;
      case 'kopplung': {       // Live-Kopplung: Zustand geaendert (verbunden, Zuschauer, Bildschirm)
        const kz = ev.zustand || {};
        if (kz.rolle === 'gastgeber' && kz.bildschirm && !kopplungTeilt) {
          toast('Dein Bildschirm wird jetzt live an das gekoppelte Gerät gesendet.', 'ok');
        }
        kopplungTeilt = kz.rolle === 'gastgeber' && !!kz.bildschirm;
        document.documentElement.toggleAttribute('data-bildschirm-geteilt', kopplungTeilt);
        Werkzeug.kopplungZustand(kz);
        break;
      }
      case 'appearance':
        loadAppearance(true);
        Werkzeug.designLive();   // offene Design-Seite nachführen, wenn Nova im Chat etwas ändert
        fensterGlas();           // Nova kann auch das Fenster-Glas umstellen
        break;
      case 'ollama_pull':
        soOnPull(ev);
        break;
      default:
        break;
    }
  }

  // Start
  // Novas Sphaeren an ihren Plaetzen (Seitenleiste, Kopfzeile, Begruessung, Profil, Tour, Einrichtung)
  for (const el of document.querySelectorAll('[data-orb]')) sphere.slot(el, { live: el.dataset.orb !== 'still' });
  syncHero();
  autosize();
  setBusy(false);
  setConnected(false);
  { const b = byId('cel-ok'); if (b) b.addEventListener('click', schliesseFeier);
    const cb = byId('celebrate'); if (cb) cb.addEventListener('click', (e) => { if (e.target === cb) schliesseFeier(); }); }
  { const pb = byId('sb-premium'); if (pb) pb.addEventListener('click', () => { closeSidebar(); openPremium(); });
    const px = byId('pm-x'); if (px) px.addEventListener('click', closePremium);
    const ps = byId('pm-send'); if (ps) ps.addEventListener('click', sendPremium);
    const pc = byId('pm-code'); if (pc) pc.addEventListener('click', () => { closePremium(); try { input.focus(); } catch (_) {} });
    const pov = byId('pm-overview'); if (pov) pov.addEventListener('click', () => { closePremium(); openStufen(); });
    const pst = byId('pm-stufe'); if (pst) pst.addEventListener('change', renderPmFeats);
    const pm = byId('premmodal'); if (pm) pm.addEventListener('click', (e) => { if (e.target === pm) closePremium(); }); }
  { const tj = byId('tel-ja'); if (tj) tj.addEventListener('click', () => telAntwort(true));
    const tn = byId('tel-nein'); if (tn) tn.addEventListener('click', () => telAntwort(false)); }
  { const as = byId('alter-save'); if (as) as.addEventListener('click', () => alterAntwort(byId('alter-input') && byId('alter-input').value));
    const ak = byId('alter-skip'); if (ak) ak.addEventListener('click', () => alterAntwort(''));
    const ai = byId('alter-input'); if (ai) ai.addEventListener('keydown', (e) => { if (e.key === 'Enter') alterAntwort(ai.value); }); }
  { const dx = byId('dm-x'); if (dx) dx.addEventListener('click', closeDevMsg);
    const dok = byId('dm-ok'); if (dok) dok.addEventListener('click', closeDevMsg);
    const dm = byId('devmsgmodal'); if (dm) dm.addEventListener('click', (e) => { if (e.target === dm) closeDevMsg(); }); }
  { const sx = byId('su-x'); if (sx) sx.addEventListener('click', closeStufen);
    const sm = byId('stufenmodal'); if (sm) sm.addEventListener('click', (e) => { if (e.target === sm) closeStufen(); });
    const sd = byId('stdialog'); if (sd) sd.addEventListener('keydown', (e) => { if (e.key === 'Escape') { e.preventDefault(); closeStufen(); } }); }
  { const kb = byId('sb-konnektoren'); if (kb) kb.addEventListener('click', () => { closeSidebar(); openKonnektoren(); });
    const kx = byId('kn-x'); if (kx) kx.addEventListener('click', closeKonnektoren);
    const km = byId('konnmodal'); if (km) km.addEventListener('click', (e) => { if (e.target === km) closeKonnektoren(); });
    const kd = byId('kdialog'); if (kd) kd.addEventListener('keydown', (e) => { if (e.key === 'Escape') { e.preventDefault(); closeKonnektoren(); } }); }
  renderSwitches();
  loadAppearance(false);
  setTimeout(() => { fensterGlas(); }, 400);   // gespeichertes Fenster-Glas ans App-Fenster legen
  setTimeout(() => {                            // Live-Kopplung: teilt dieser PC gerade den Bildschirm? (roter Rahmen)
    getJson('/api/kopplung').then((z) => {
      kopplungTeilt = !!(z && z.rolle === 'gastgeber' && z.bildschirm);
      document.documentElement.toggleAttribute('data-bildschirm-geteilt', kopplungTeilt);
    });
  }, 900);
  connect();
  input.focus();
})();
