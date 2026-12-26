/* KI-App - Novas Avatar / Begleiter.
   Ein eigenstaendiger, kleiner SVG-Renderer (keine Zusatz-Bibliothek, kein 3D-Laufzeit):
   zeigt Nova als Gesicht auf der Sphaere, als 2D-Begleitfigur oder belebt ein selbst
   hochgeladenes Bild. Das Gesicht bekommt Emotionen (Mimik), die davon abhaengen, was Nova
   gerade tut (denken, arbeiten, schreiben, sprechen, freuen, Fehler ...). app.js meldet den
   Zustand ueber NovaAvatar.setMood()/react() und haengt den Avatar mit mount() in einen Platz.

   Bewusst abschaltbar: Avatar-Art "sphaere"/"buchstabe" oder Animationen aus -> ruhige, neutrale
   Miene (oder ganz aus). prefers-reduced-motion wird beachtet.

   Erweiterbar: EMOTIONEN und die Reaktions-Animationen sind reine Daten; neue kommen einfach
   dazu. (Ein echtes 3D-Modell und das Rigen eines beliebigen hochgeladenen Gesichts waeren der
   naechste Schritt - hier bewusst noch nicht, damit nichts Schweres nachgeladen werden muss.) */
(() => {
  'use strict';

  const SVGNS = 'http://www.w3.org/2000/svg';
  const clamp = (v, a, b) => Math.min(b, Math.max(a, v));
  const motionQ = window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : { matches: false };

  // -- Emotionen: Zielwerte fuer die Mimik. lid = wie weit die Augen offen sind (1 = ganz),
  //    px/py = Blickrichtung der Pupillen (-1..1), brow = Augenbrauen hoch(+)/zusammen(-),
  //    tilt = Augenbrauen-Neigung (innen hoch = fragend/besorgt), mund = Mundform,
  //    talk = Mund bewegt sich (sprechen/schreiben), float = wie stark der Koerper schwebt.
  const EMOTIONEN = {
    neutral: { lid: 1, px: 0, py: 0, brow: 0, tilt: 0, mund: 'laecheln', talk: 0, float: 1, tempo: 1 },
    hoert: { lid: 1.15, px: 0, py: -0.1, brow: 0.5, tilt: 0, mund: 'offen_klein', talk: 0, float: 1.1, tempo: 1.1 },
    denkt: { lid: 0.82, px: 0.7, py: -0.7, brow: 0.2, tilt: 0.3, mund: 'klein', talk: 0, float: 1.2, tempo: 0.9 },
    arbeitet: { lid: 0.72, px: 0, py: 0.45, brow: -0.35, tilt: -0.15, mund: 'konzentriert', talk: 0, float: 1.3, tempo: 1.3 },
    schreibt: { lid: 0.86, px: 0, py: 0.3, brow: -0.1, tilt: 0, mund: 'reden', talk: 0.7, float: 1.1, tempo: 1.2 },
    spricht: { lid: 1, px: 0, py: 0, brow: 0.15, tilt: 0, mund: 'reden', talk: 1, float: 1.15, tempo: 1.2 },
    fragt: { lid: 1.1, px: 0, py: -0.05, brow: 0.6, tilt: 0.55, mund: 'klein', talk: 0, float: 1, tempo: 1 },
    freut: { lid: 0.55, px: 0, py: 0, brow: 0.5, tilt: 0, mund: 'grinsen', talk: 0, float: 1.4, tempo: 1.5 },
    fehler: { lid: 1.05, px: 0, py: 0.1, brow: -0.2, tilt: 0.7, mund: 'sorge', talk: 0, float: 0.8, tempo: 0.9 },
    schlaeft: { lid: 0.12, px: 0, py: 0.2, brow: -0.1, tilt: 0, mund: 'klein', talk: 0, float: 0.7, tempo: 0.6 },
  };
  // Novas Gemuetszustand (sphere.mood in app.js) -> Emotion.
  const MOOD2EMO = {
    idle: 'neutral', starting: 'neutral', listening: 'hoert', hearing: 'hoert',
    recognizing: 'denkt', thinking: 'denkt', working: 'arbeitet', writing: 'schreibt',
    speaking: 'spricht', asking: 'fragt',
  };

  // -- Mundformen als SVG-Pfad in einem 100x100-Gesichtsraster (Mitte x=50, Mund um y=66) ------
  function mundPfad(form, oeffnung) {
    const o = clamp(oeffnung, 0, 1);
    switch (form) {
      case 'laecheln': return 'M38,64 Q50,' + (72 + o * 3) + ' 62,64';
      case 'klein': return 'M44,66 Q50,' + (68 + o * 2) + ' 56,66';
      case 'konzentriert': return 'M42,67 L58,67';
      case 'grinsen': return 'M34,62 Q50,' + (78 + o * 2) + ' 66,62 Q50,70 34,62 Z';
      case 'sorge': return 'M40,70 Q50,' + (62 - o * 2) + ' 60,70';
      case 'offen_klein': {
        const h = 3 + o * 5;
        return 'M44,65 Q50,' + (65 + h) + ' 56,65 Q50,' + (65 - h * 0.5) + ' 44,65 Z';
      }
      case 'reden': {
        const h = 2 + o * 9;              // Mundoeffnung beim Reden/Schreiben
        const w = 8 - o * 2;
        return 'M' + (50 - w) + ',65 Q50,' + (65 + h) + ' ' + (50 + w) + ',65 Q50,' + (65 - h * 0.6) + ' ' + (50 - w) + ',65 Z';
      }
      default: return 'M40,65 Q50,70 60,65';
    }
  }

  let uid = 0;
  /** Baut das Gesicht (Augen, Pupillen, Brauen, Mund) in eine <g> und gibt die Teile zurueck. */
  function baueGesicht(scale) {
    const g = document.createElementNS(SVGNS, 'g');
    const mk = (typ, attrs) => {
      const e = document.createElementNS(SVGNS, typ);
      for (const k in attrs) e.setAttribute(k, attrs[k]);
      g.appendChild(e);
      return e;
    };
    // Augenweiss-los: freundliche dunkle Augen, die sich bewegen. Augapfel als Gruppe (Lid skaliert ihn).
    const augen = {};
    for (const seite of ['l', 'r']) {
      const cx = seite === 'l' ? 38 : 62;
      const lid = document.createElementNS(SVGNS, 'g');
      lid.setAttribute('class', 'nvav-lid');
      const weiss = document.createElementNS(SVGNS, 'ellipse');
      for (const k of [['cx', cx], ['cy', 46], ['rx', 7], ['ry', 9], ['class', 'nvav-eye']]) weiss.setAttribute(k[0], k[1]);
      const pup = document.createElementNS(SVGNS, 'circle');
      for (const k of [['cx', cx], ['cy', 46], ['r', 3.8], ['class', 'nvav-pupil']]) pup.setAttribute(k[0], k[1]);
      const glanz = document.createElementNS(SVGNS, 'circle');
      for (const k of [['cx', cx + 1.4], ['cy', 44], ['r', 1.2], ['class', 'nvav-glanz']]) glanz.setAttribute(k[0], k[1]);
      lid.append(weiss, pup, glanz);
      g.appendChild(lid);
      augen[seite] = { lid, weiss, pup, glanz, cx, cy: 46 };
    }
    const braueL = mk('path', { d: 'M31,34 L45,34', class: 'nvav-brow' });
    const braueR = mk('path', { d: 'M55,34 L69,34', class: 'nvav-brow' });
    const mund = mk('path', { d: mundPfad('laecheln', 0), class: 'nvav-mouth' });
    const wange = {};
    for (const seite of ['l', 'r']) {
      wange[seite] = mk('circle', { cx: seite === 'l' ? 32 : 68, cy: 58, r: 4, class: 'nvav-blush' });
    }
    g.setAttribute('transform', 'scale(' + scale + ')');
    return { g, augen, braueL, braueR, mund, wange };
  }

  // =====================================================================================
  // Der Avatar
  // =====================================================================================
  const stage = document.createElement('div');
  stage.className = 'nv-av';
  stage.setAttribute('aria-hidden', 'true');
  let svg = null;
  let teile = null;         // vom Gesicht
  let figurTeile = null;    // Arme/Fuesse der Begleitfigur
  let bildEl = null;        // <image> im Bild-Modus
  let auraEl = null;

  const look = { mode: 'gesicht', motion: 'normal', gefuehle: true, animationen: true, bildUrl: '' };
  const S = {
    emo: 'neutral', zielEmo: 'neutral', vorschau: null,  // erzwungene Emotion (Design-Vorschau)
    cur: Object.assign({}, EMOTIONEN.neutral),            // aktuell gezeigte Werte (werden sanft nachgezogen)
    blink: 0, blinkAt: 0, naechsterBlink: 1200, talkEnv: 0, t: 0,
    reaktion: '', reaktionBis: 0, feier: [], gebaut: '',
  };
  const MOTION = { ruhig: 0.6, normal: 1, lebhaft: 1.5 };

  function farbe(name, fallback) {
    try {
      const v = getComputedStyle(document.documentElement).getPropertyValue(name).trim();
      return v || fallback;
    } catch (_) { return fallback; }
  }

  /** SVG passend zur Avatar-Art neu aufbauen (nur wenn sich die Art wirklich aendert). */
  function baueSvg() {
    const art = look.mode === 'bild' && look.bildUrl ? 'bild'
      : look.mode === 'figur' ? 'figur'
        : 'gesicht';
    if (S.gebaut === art && svg) return;
    S.gebaut = art;
    stage.textContent = '';
    figurTeile = null; bildEl = null; auraEl = null; teile = null;
    uid += 1;
    svg = document.createElementNS(SVGNS, 'svg');
    svg.setAttribute('viewBox', '0 0 100 100');
    svg.setAttribute('class', 'nvav-svg nvav-' + art);
    // Farbverlauf fuer Koerper/Aura aus dem App-Thema (--orb-a/--orb-b).
    const defs = document.createElementNS(SVGNS, 'defs');
    const gradId = 'nvav-g' + uid;
    const grad = document.createElementNS(SVGNS, 'radialGradient');
    grad.setAttribute('id', gradId);
    grad.setAttribute('cx', '42%'); grad.setAttribute('cy', '38%');
    const s1 = document.createElementNS(SVGNS, 'stop');
    s1.setAttribute('offset', '0'); s1.setAttribute('stop-color', farbe('--orb-a', '#7d7ef6'));
    const s2 = document.createElementNS(SVGNS, 'stop');
    s2.setAttribute('offset', '1'); s2.setAttribute('stop-color', farbe('--orb-b', '#4b2fc4'));
    grad.append(s1, s2);
    defs.appendChild(grad);
    svg.appendChild(defs);

    if (art === 'bild') {
      auraEl = document.createElementNS(SVGNS, 'circle');
      for (const k of [['cx', 50], ['cy', 50], ['r', 46], ['class', 'nvav-aura'], ['fill', 'url(#' + gradId + ')']]) auraEl.setAttribute(k[0], k[1]);
      svg.appendChild(auraEl);
      const clipId = 'nvav-c' + uid;
      const clip = document.createElementNS(SVGNS, 'clipPath');
      clip.setAttribute('id', clipId);
      const kreis = document.createElementNS(SVGNS, 'circle');
      for (const k of [['cx', 50], ['cy', 50], ['r', 40]]) kreis.setAttribute(k[0], k[1]);
      clip.appendChild(kreis); defs.appendChild(clip);
      bildEl = document.createElementNS(SVGNS, 'image');
      for (const k of [['x', 8], ['y', 8], ['width', 84], ['height', 84], ['preserveAspectRatio', 'xMidYMid slice'], ['clip-path', 'url(#' + clipId + ')']]) bildEl.setAttribute(k[0], k[1]);
      bildEl.setAttributeNS('http://www.w3.org/1999/xlink', 'href', look.bildUrl);
      bildEl.setAttribute('href', look.bildUrl);
      svg.appendChild(bildEl);
      const ring = document.createElementNS(SVGNS, 'circle');
      for (const k of [['cx', 50], ['cy', 50], ['r', 40], ['class', 'nvav-ring'], ['fill', 'none']]) ring.setAttribute(k[0], k[1]);
      svg.appendChild(ring);
    } else {
      // Koerper (Sphaere bzw. Figur-Rumpf)
      const koerper = document.createElementNS(SVGNS, 'g');
      koerper.setAttribute('class', 'nvav-koerper');
      if (art === 'figur') {
        // Zwei Arme + Fuesse hinter dem Rumpf, dann der Rumpf.
        const armL = document.createElementNS(SVGNS, 'path');
        armL.setAttribute('class', 'nvav-arm'); armL.setAttribute('d', 'M26,60 Q14,64 16,74');
        const armR = document.createElementNS(SVGNS, 'path');
        armR.setAttribute('class', 'nvav-arm'); armR.setAttribute('d', 'M74,60 Q86,64 84,74');
        const fussL = document.createElementNS(SVGNS, 'ellipse');
        for (const k of [['cx', 40], ['cy', 90], ['rx', 7], ['ry', 4], ['class', 'nvav-fuss']]) fussL.setAttribute(k[0], k[1]);
        const fussR = document.createElementNS(SVGNS, 'ellipse');
        for (const k of [['cx', 60], ['cy', 90], ['rx', 7], ['ry', 4], ['class', 'nvav-fuss']]) fussR.setAttribute(k[0], k[1]);
        const rumpf = document.createElementNS(SVGNS, 'rect');
        for (const k of [['x', 20], ['y', 18], ['width', 60], ['height', 64], ['rx', 26], ['class', 'nvav-rumpf'], ['fill', 'url(#' + gradId + ')']]) rumpf.setAttribute(k[0], k[1]);
        koerper.append(armL, armR, fussL, fussR, rumpf);
        figurTeile = { armL, armR, fussL, fussR, rumpf };
      } else {
        const ball = document.createElementNS(SVGNS, 'circle');
        for (const k of [['cx', 50], ['cy', 50], ['r', 42], ['class', 'nvav-ball'], ['fill', 'url(#' + gradId + ')']]) ball.setAttribute(k[0], k[1]);
        koerper.appendChild(ball);
      }
      svg.appendChild(koerper);
      // Gesicht leicht kleiner und etwas hoeher bei der Figur.
      teile = baueGesicht(art === 'figur' ? 0.78 : 0.92);
      if (art === 'figur') teile.g.setAttribute('transform', 'translate(11,6) scale(0.78)');
      else teile.g.setAttribute('transform', 'translate(4,3) scale(0.92)');
      svg.appendChild(teile.g);
    }
    stage.appendChild(svg);
  }

  function zielEmotion() {
    if (S.vorschau && EMOTIONEN[S.vorschau]) return S.vorschau;
    if (!look.gefuehle) return 'neutral';
    if (S.reaktion && Date.now() < S.reaktionBis) {
      if (S.reaktion === 'freut') return 'freut';
      if (S.reaktion === 'fehler') return 'fehler';
    }
    return EMOTIONEN[S.zielEmo] ? S.zielEmo : 'neutral';
  }

  function sparkle() {
    if (!svg) return;
    const s = document.createElementNS(SVGNS, 'circle');
    const x = 20 + Math.random() * 60;
    for (const k of [['cx', x], ['cy', 20 + Math.random() * 30], ['r', 1.5 + Math.random() * 2], ['class', 'nvav-funke']]) s.setAttribute(k[0], k[1]);
    svg.appendChild(s);
    S.feier.push({ el: s, bis: Date.now() + 900, x, y0: 20 + Math.random() * 30 });
  }

  // -- Zeichnen (ein Schritt) --------------------------------------------------------------
  let raf = 0;
  let letzte = 0;
  function frame(ts) {
    raf = 0;
    const dt = Math.min(0.05, letzte ? (ts - letzte) / 1000 : 0.016);
    letzte = ts;
    const bewegt = look.animationen && !motionQ.matches;
    const speed = (MOTION[look.motion] || 1);
    S.t += dt * speed;

    const ziel = EMOTIONEN[zielEmotion()] || EMOTIONEN.neutral;
    // Werte sanft nachziehen (angenehm weich, kein Rucken).
    const k = bewegt ? clamp(dt * 7, 0, 1) : 1;
    for (const key of ['lid', 'px', 'py', 'brow', 'tilt', 'float']) {
      S.cur[key] += (ziel[key] - S.cur[key]) * k;
    }
    S.cur.mund = ziel.mund;

    // Blinzeln (auch bei ruhiger Mimik, wirkt lebendig).
    if (bewegt) {
      S.blink = Math.max(0, S.blink - dt * 7);
      if (ts - S.blinkAt > S.naechsterBlink) {
        S.blink = 1; S.blinkAt = ts; S.naechsterBlink = 1800 + Math.random() * 3600;
      }
    } else S.blink = 0;

    // Sprech-/Schreib-Huelle.
    const talkZiel = ziel.talk;
    S.talkEnv = bewegt && talkZiel > 0
      ? clamp(0.5 + 0.5 * Math.sin(S.t * 10 * ziel.tempo), 0, 1) * talkZiel
      : 0;

    const bob = bewegt ? Math.sin(S.t * 1.6) * 1.6 * S.cur.float : 0;
    const schweben = bewegt ? Math.sin(S.t * 1.6 + 1) * 0.015 * S.cur.float : 0;

    if (S.gebaut === 'bild') {
      if (bildEl) bildEl.setAttribute('transform', 'translate(0,' + bob.toFixed(2) + ') rotate(' + (schweben * 40).toFixed(2) + ' 50 50)');
      if (auraEl) {
        const puls = bewegt ? (0.9 + 0.1 * Math.sin(S.t * 2.2)) : 1;
        auraEl.setAttribute('r', (44 + (S.cur.float - 1) * 6).toFixed(2));
        auraEl.style.opacity = (0.35 * puls).toFixed(3);
      }
    } else if (teile) {
      // Koerper schwebt leicht.
      const koerper = svg.querySelector('.nvav-koerper');
      if (koerper) koerper.setAttribute('transform', 'translate(0,' + bob.toFixed(2) + ')');
      teile.g.setAttribute('transform',
        (S.gebaut === 'figur' ? 'translate(11,' + (6 + bob).toFixed(2) + ') scale(0.78)'
          : 'translate(4,' + (3 + bob).toFixed(2) + ') scale(0.92)'));

      // Augen: Lidoeffnung * (1 - blink), Pupillen in Blickrichtung.
      const offen = clamp(S.cur.lid * (1 - S.blink), 0.04, 1.3);
      for (const seite of ['l', 'r']) {
        const a = teile.augen[seite];
        a.weiss.setAttribute('ry', (9 * Math.min(1, offen)).toFixed(2));
        a.lid.setAttribute('transform', 'translate(' + (S.cur.px * 2.2).toFixed(2) + ',' + (S.cur.py * 2.2).toFixed(2) + ')');
        const show = offen > 0.35 ? 1 : 0;
        a.pup.style.opacity = show; a.glanz.style.opacity = show;
      }
      // Augenbrauen: hoch/runter (brow) + Neigung innen (tilt).
      const by = 34 - S.cur.brow * 4;
      const tl = S.cur.tilt * 4;
      teile.braueL.setAttribute('d', 'M31,' + (by + tl).toFixed(1) + ' L45,' + (by - tl * 0.3).toFixed(1));
      teile.braueR.setAttribute('d', 'M55,' + (by - tl * 0.3).toFixed(1) + ' L69,' + (by + tl).toFixed(1));
      // Mund.
      teile.mund.setAttribute('d', mundPfad(S.cur.mund, S.talkEnv));
      teile.mund.setAttribute('fill', (S.cur.mund === 'grinsen' || S.cur.mund === 'reden' || S.cur.mund === 'offen_klein') ? farbe('--nvav-mouth', '#3a2140') : 'none');
      // Wangen nur beim Freuen.
      const blush = zielEmotion() === 'freut' ? 0.8 : 0;
      teile.wange.l.style.opacity = blush; teile.wange.r.style.opacity = blush;

      // Figur: Arme. Arbeiten -> "tippen", winken -> Welle, feiern -> Arme hoch.
      if (figurTeile) {
        let aL = 'M26,60 Q14,64 16,74', aR = 'M74,60 Q86,64 84,74';
        const emo = zielEmotion();
        if (bewegt && (emo === 'arbeitet' || emo === 'schreibt')) {
          const t1 = Math.sin(S.t * 9) * 3, t2 = Math.sin(S.t * 9 + Math.PI) * 3;
          aL = 'M26,60 Q18,70 20,' + (76 + t1).toFixed(1);
          aR = 'M74,60 Q82,70 80,' + (76 + t2).toFixed(1);
        } else if (S.reaktion === 'winken' && Date.now() < S.reaktionBis) {
          const w = Math.sin(S.t * 12) * 10;
          aR = 'M74,58 Q88,44 ' + (86 + w).toFixed(1) + ',' + (30 + Math.abs(w) * 0.2).toFixed(1);
        } else if (emo === 'freut') {
          aL = 'M26,56 Q12,44 18,30'; aR = 'M74,56 Q88,44 82,30';
        }
        figurTeile.armL.setAttribute('d', aL);
        figurTeile.armR.setAttribute('d', aR);
      }
    }

    // Feier-Funken bewegen/entfernen.
    if (S.feier.length) {
      const jetzt = Date.now();
      for (const f of S.feier.slice()) {
        if (jetzt >= f.bis) { f.el.remove(); S.feier.splice(S.feier.indexOf(f), 1); continue; }
        const p = 1 - (f.bis - jetzt) / 900;
        f.el.setAttribute('cy', (f.y0 - p * 18).toFixed(1));
        f.el.style.opacity = (1 - p).toFixed(2);
      }
    }

    // Gesamt-Zittern bei Fehler.
    if (S.reaktion === 'fehler' && Date.now() < S.reaktionBis && bewegt) {
      stage.style.transform = 'translateX(' + (Math.sin(S.t * 40) * 2).toFixed(2) + 'px)';
    } else if (stage.style.transform) {
      stage.style.transform = '';
    }

    const lebt = bewegt || Math.abs(offenDiff()) > 0.002;
    if (lebt && montiert) raf = requestAnimationFrame(frame);
    else raf = 0;
  }
  // kleine Hilfe: wie weit ist die Mimik noch vom Ziel entfernt (fuer "einmal nachzeichnen" ohne Dauer-Loop)
  function offenDiff() {
    const ziel = EMOTIONEN[zielEmotion()] || EMOTIONEN.neutral;
    let d = 0;
    for (const key of ['lid', 'px', 'py', 'brow', 'tilt', 'float']) d += Math.abs(ziel[key] - S.cur[key]);
    return d + (S.feier.length ? 1 : 0) + ((S.reaktion && Date.now() < S.reaktionBis) ? 1 : 0);
  }

  let montiert = false;
  let vorschauTimer = 0;
  function wake() {
    if (!raf && montiert && svg) { letzte = 0; raf = requestAnimationFrame(frame); }
  }

  document.addEventListener('visibilitychange', () => { if (!document.hidden) wake(); });

  // =====================================================================================
  // Oeffentliche Schnittstelle
  // =====================================================================================
  window.NovaAvatar = Object.freeze({
    /** Avatar in einen Platz haengen (oder null zum Aushaengen). Gibt zurueck, ob er sichtbar ist. */
    mount(el) {
      if (!el) { if (stage.parentNode) stage.remove(); montiert = false; if (raf) { cancelAnimationFrame(raf); raf = 0; } return false; }
      baueSvg();
      if (stage.parentNode !== el) el.appendChild(stage);
      montiert = true;
      wake();
      return true;
    },
    istAktiv() { return look.mode === 'gesicht' || look.mode === 'figur' || (look.mode === 'bild' && !!look.bildUrl); },
    /** Aussehen setzen. o: {mode, bildUrl, motion, gefuehle, animationen}. */
    setLook(o) {
      o = o || {};
      if (typeof o.mode === 'string') look.mode = o.mode;
      if ('bildUrl' in o) look.bildUrl = o.bildUrl || '';
      if (typeof o.motion === 'string') look.motion = o.motion;
      if ('gefuehle' in o) look.gefuehle = o.gefuehle !== false && o.gefuehle !== 'aus';
      if ('animationen' in o) look.animationen = o.animationen !== false && o.animationen !== 'aus';
      if (montiert) { baueSvg(); wake(); }
    },
    /** Novas Gemuetszustand (sphere.mood). Wird zur passenden Emotion. */
    setMood(m) {
      const emo = MOOD2EMO[m] || 'neutral';
      if (emo !== S.zielEmo) { S.zielEmo = emo; wake(); }
    },
    /** Einmalige Reaktion: 'freut' (fertig), 'fehler', 'winken' (Begruessung), 'start', 'stop'. */
    react(kind) {
      const now = Date.now();
      if (kind === 'freut') { S.reaktion = 'freut'; S.reaktionBis = now + 2000; for (let i = 0; i < 6; i++) setTimeout(sparkle, i * 90); }
      else if (kind === 'fehler') { S.reaktion = 'fehler'; S.reaktionBis = now + 1400; }
      else if (kind === 'winken') { S.reaktion = 'winken'; S.reaktionBis = now + 1800; }
      else if (kind === 'start') { S.blink = 1; S.blinkAt = performance.now(); }
      else if (kind === 'stop') { S.reaktion = ''; }
      wake();
    },
    /** Design-Vorschau: eine Emotion erzwingen (null = wieder dem echten Zustand folgen). Sie loest
        sich nach kurzer Zeit von selbst wieder (damit sie nie haengen bleibt, z.B. wenn das Design
        geschlossen wird). */
    preview(emo) {
      S.vorschau = emo && EMOTIONEN[emo] ? emo : null;
      if (vorschauTimer) { clearTimeout(vorschauTimer); vorschauTimer = 0; }
      if (S.vorschau) vorschauTimer = setTimeout(() => { S.vorschau = null; wake(); }, 10000);
      wake();
    },
    /** Liste der Emotionen (fuer die Vorschau-Knoepfe auf der Design-Seite). */
    emotionen() { return Object.keys(EMOTIONEN); },
    /** Nach Thema-/Farbwechsel die Farben neu aus dem CSS lesen. */
    refresh() { if (svg) { S.gebaut = ''; baueSvg(); wake(); } },
  });
})();
