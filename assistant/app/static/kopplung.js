/* Live-Kopplung: Nova am PC live ansehen und ihr schreiben (Seite vom Live-Tor des PCs, siehe live_kopplung.py). */
(() => {
  'use strict';
  const K = new URLSearchParams(location.search).get('k') || '';
  const $ = (id) => document.getElementById(id);
  const verlauf = $('verlauf');
  const punkt = $('punkt');
  const status = $('status');
  let antwort = null;       // die gerade entstehende Antwort-Blase
  let name = 'PC';
  let verbunden = false;
  let arbeitet = false;

  function el(tag, cls, text) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = text;
    return e;
  }
  function unten() {
    const nah = window.innerHeight + window.scrollY >= document.body.scrollHeight - 160;
    if (nah) window.scrollTo(0, document.body.scrollHeight);
  }
  function anhaengen(e) {
    const leer = verlauf.querySelector('.leer');
    if (leer) leer.remove();
    verlauf.appendChild(e);
    while (verlauf.children.length > 300) verlauf.firstChild.remove();
    unten();
  }
  function toast(text) {
    const t = el('div', 'toast', text);
    document.body.appendChild(t);
    setTimeout(() => t.remove(), 3200);
  }
  function zeigeStatus() {
    punkt.className = 'punkt ' + (!verbunden ? 'aus' : arbeitet ? 'arbeitet' : 'an');
    status.textContent = !verbunden ? 'Nicht verbunden – verbinde neu …'
      : arbeitet ? `Nova am ${name} arbeitet gerade …` : `Verbunden mit Nova am ${name}`;
  }

  async function post(pfad, obj) {
    const r = await fetch(pfad, {
      method: 'POST', headers: { 'Content-Type': 'application/json', 'X-Live-Schluessel': K },
      body: JSON.stringify(obj || {}),
    });
    let d = {};
    try { d = await r.json(); } catch (e) { /* leer */ }
    if (!r.ok || d.ok === false) throw new Error(d.fehler || `Fehler ${r.status}`);
    return d;
  }

  function ereignis(ev) {
    switch (ev.type) {
      case 'hallo':
        name = ev.name || 'PC';
        document.title = `Nova live – ${name}`;
        $('h-name').textContent = `Nova am ${name}`;
        arbeitet = !!ev.beschaeftigt;
        $('schirm-an').checked = !!ev.bildschirm;
        $('schirm-bereich').hidden = ev.bildschirm_moeglich === false;
        if (!verlauf.children.length) anhaengen(el('p', 'leer', 'Hier siehst du live, was Nova macht. Schreib unten, was sie tun soll.'));
        break;
      case 'user':
        antwort = null;
        anhaengen(el('div', 'msg nutzer', ev.text + (ev.bilder ? `  (+${ev.bilder} Bild${ev.bilder > 1 ? 'er' : ''})` : '')));
        break;
      case 'start':
        arbeitet = true; antwort = null;
        break;
      case 'chunk':
        if (!antwort) { antwort = el('div', 'msg nova', ''); anhaengen(antwort); }
        antwort.textContent += ev.text || '';
        unten();
        break;
      case 'tool':
        antwort = null;
        anhaengen(el('div', 'schritt', ev.name + (ev.detail ? ' – ' + ev.detail : '')));
        break;
      case 'done':
      case 'stopped':
        arbeitet = false; antwort = null;
        if (ev.type === 'stopped') anhaengen(el('div', 'karte', 'Angehalten.'));
        break;
      case 'notice':
        anhaengen(el('div', 'karte', ev.text));
        break;
      case 'error':
        anhaengen(el('div', 'karte fehler', ev.text));
        break;
      case 'ask':
        anhaengen(el('div', 'karte frage', `Nova wartet am ${name} auf deine Bestätigung: ${ev.text}`));
        break;
      case 'image':
        anhaengen(el('div', 'karte', `Bild erstellt${ev.anbieter ? ' (' + ev.anbieter + ')' : ''}: ${ev.text || ''}`));
        break;
      case 'bildschirm': {
        const img = $('schirm');
        if ($('schirm-an').checked) { img.src = ev.bild; img.hidden = false; }
        break;
      }
      default:
        return;
    }
    zeigeStatus();
  }

  let quelle = null;
  function verbinden() {
    if (quelle) quelle.close();
    quelle = new EventSource(`/ereignisse?bild=1&k=${encodeURIComponent(K)}`);
    quelle.onopen = () => { verbunden = true; zeigeStatus(); };
    quelle.onmessage = (m) => { try { ereignis(JSON.parse(m.data)); } catch (e) { /* kaputt */ } };
    quelle.onerror = async () => {
      verbunden = false; zeigeStatus();
      try {
        const r = await fetch('/zustand', { headers: { 'X-Live-Schluessel': K } });
        if (r.status === 403 || r.status === 429) {
          quelle.close();
          const d = await r.json().catch(() => ({}));
          status.textContent = d.fehler || 'Dieser Link gilt nicht mehr – am PC neu koppeln.';
        }
      } catch (e) { /* PC weg - EventSource versucht es selbst weiter */ }
    };
  }

  $('form').addEventListener('submit', async (e) => {
    e.preventDefault();
    const t = $('text').value.trim();
    if (!t) return;
    const knopf = e.submitter || document.querySelector('.knopf.haupt');
    knopf.disabled = true;
    try {
      await post('/senden', { text: t, unterbrechen: $('sofort').checked });
      $('text').value = '';
      $('sofort').checked = false;
    } catch (err) { toast(err.message); }
    knopf.disabled = false;
  });
  $('text').addEventListener('keydown', (e) => {
    if (e.key === 'Enter' && !e.shiftKey && !e.isComposing) { e.preventDefault(); $('form').requestSubmit(); }
  });
  $('stopp').addEventListener('click', async () => {
    try { await post('/stopp'); toast('Nova hält an.'); } catch (err) { toast(err.message); }
  });
  $('schirm-an').addEventListener('change', async (e) => {
    const an = e.target.checked;
    $('schirm-hinweis').hidden = an;
    if (!an) $('schirm').hidden = true;
    try { await post('/bildschirm', { an }); } catch (err) { e.target.checked = !an; toast(err.message); }
  });

  if (!K) { status.textContent = 'Im Link fehlt der Schlüssel – öffne den Link vom PC bitte ganz.'; punkt.className = 'punkt aus'; return; }
  $('schirm-hinweis').hidden = false;
  verbinden();
})();
