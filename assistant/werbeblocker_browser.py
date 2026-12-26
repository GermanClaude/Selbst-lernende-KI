"""Nova-Werbeblocker fuer den Browser (Edge/Chrome): eine eigene kleine Erweiterung - ohne fremde Programme.

Warum zusaetzlich zur hosts-Datei (assistant/adblocker.py)? Gemessen am 16.12.2026 beim Owner (Werbung "auf normalen
Seiten"): Der hosts-Block wirkt, aber
  * eine hosts-Datei kennt keine Platzhalter - "ioam.de" sperrt NICHT "script.ioam.de";
  * die grosse (amerikanische) Liste kennt die deutsche Werbetechnik nicht (Stroeer bei t-online, JAD bei Gamestar,
    Yieldlove ...);
  * leere Werbeflaechen bleiben stehen.
Die Erweiterung loest alle drei: Chromes eingebauter Filter (declarativeNetRequest) sperrt jede Domain SAMT allen
Unteradressen ("requestDomains"), dazu kommt eine kleine deutsche Ergaenzung, und ein Stilblatt blendet typische
Werbeflaechen aus. Sie liest nichts mit und schickt nichts weg (keine Rechte ausser dem Filter).

Version 1.1 (2.93, Owner 17.12.2026: "Auf der Extrem-Testseite kommen die Pop-ups durch"): Die Pop-up-Netze
(Clickadu, PopAds ...) wechseln ihre Adressen taeglich - in hosts-Listen stehen sie nie. Darum zwei Ergaenzungen:
  * Pop-up-Schutz (popup_schutz.js, laeuft in der Seite vor ihren Skripten): erkennt Werbe-Pop-ups/Pop-unders am
    VERHALTEN statt an der Adresse - Fenster ohne Klick, "Klick irgendwo auf die Seite" (Lauscher am Dokument),
    unsichtbare Klickflaechen, vorgetaeuschte Klicks, per Skript angeklickte Links, der Umweg ueber leere Rahmen.
    Echte Fenster bleiben erlaubt (eigener Knopf, Link, den du anklickst, gleiche Seite, Anmelden/Bezahlen); ein
    kleiner Hinweis bietet "Trotzdem oeffnen" an.
  * EasyList + EasyList Germany (die Listen hinter uBlock/AdBlock) als zweite Regelliste (listen.json): Domains,
    Adress-Muster (z.B. /bultykh/ipp24/), Ausnahmen, "nur fremde Seiten", "nur auf Seite X". Geholt nur auf Klick
    bzw. hoechstens alle 4 Tage beim Start (wenn der Browser-Blocker eingerichtet ist), zwischengespeichert in
    data/nova-werbeblocker-listen. Nicht Uebersetzbares (Pop-up-/Kosmetik-/Regex-Regeln) wird ausgelassen.
Gemessen in einem abgeschotteten Wegwerf-Edge: canyoublockit.com/extreme-test vorher 1 Pop-up, jetzt 0.

Einrichten (einmal, macht der Mensch selbst - Nova klickt nie in deinem Browser): edge://extensions -> Entwicklermodus
-> "Entpackt laden" -> den Ordner data/nova-werbeblocker waehlen. Nova schreibt die Liste dort neu, wenn sich der
Adblocker aendert; der Browser uebernimmt sie beim naechsten Start (oder "Neu laden" in edge://extensions).
"""
from __future__ import annotations

import json
import re
import shutil
import time
from pathlib import Path

from . import adblocker as A

ORDNER = "nova-werbeblocker"
VERSION = "1.2.0"
LISTEN_ORDNER = "nova-werbeblocker-listen"
LISTEN = (("easylist", "https://easylist.to/easylist/easylist.txt"),
          ("easylistgermany", "https://easylist.to/easylistgermany/easylistgermany.txt"))
LISTEN_MAX_ALTER_S = 4 * 86_400      # so alt duerfen die geholten Listen werden, dann holt Nova sie neu
LISTE_MAX_BYTES = 15_000_000
MAX_LISTEN_REGELN = 25_000           # Chrome garantiert 30.000 Regeln - regeln.json braucht nur wenige
JE_REGEL = 20_000            # so viele Domains je Filterregel (wenige grosse Regeln statt vieler kleiner)

# Deutsche Werbe-/Mess-Technik, die in grossen (amerikanischen) hosts-Listen fehlt. Nur reine Werbe-/Tracking-
# Domains - keine Einwilligungs-Dienste (deren Sperre macht Seiten kaputt) und keine Partner-Links.
DEUTSCH_ERGAENZUNG = (
    "stroeerws.de", "adscale.de", "yieldlab.net", "yieldlab.de", "emetriq.de", "emetriq.com", "theadex.com",
    "yieldlove.com", "yieldlove-ad-serving.net", "getjad.io", "adalliance.io", "seedtag.com", "permutive.com",
    "permutive.app", "id5-sync.com", "adsafeprotected.com", "doubleverify.com", "flashtalking.com",
    "imrworldwide.com", "ioam.de", "xplosion.de", "netpoint-media.de", "ligatus.com", "plista.com", "nativendo.de",
    "adup-tech.com", "uimserv.net", "intelliad.de", "spotxchange.com", "stickyadstv.com", "rlcdn.com",
)

# Typische Werbeflaechen (bewusst vorsichtig: nur eindeutige Merkmale, nichts wie ".ad", das auch Inhalte trifft).
FLAECHEN_CSS = """/* Nova-Werbeblocker: typische Werbeflaechen ausblenden */
ins.adsbygoogle, .adsbygoogle, [data-ad-slot], [data-ad-client], [data-google-query-id],
[id^="div-gpt-ad"], [id^="google_ads_iframe"], [id^="google_ads_frame"], iframe[id^="google_ads"],
iframe[src*="doubleclick.net"], iframe[src*="googlesyndication.com"], iframe[src*="amazon-adsystem.com"],
[id^="taboola-"], .trc_related_container, .trc_rbox_container, .OUTBRAIN, [data-widget-id][class*="outbrain"],
[id^="sdgSlot"], [class*="sdgSlot"], [id^="yieldlove"], [id^="ylAd"], [class*="yieldlove"],
[id^="jad-"], [class^="jad-"], [id^="ad-slot-"], [class*="ad-slot "], [id^="adslot"], [id^="AdSlot"],
[data-adunit], [data-ad-unit], [data-ad-placement], [aria-label="Advertisement"], [aria-label="Werbung"] {
  display: none !important;
}
"""

# Alles ausser der Seite selbst (main_frame): Ein angeklickter Link fuehrt also nie ins Leere.
_ARTEN = ["sub_frame", "stylesheet", "script", "image", "font", "object", "xmlhttprequest", "ping", "csp_report",
          "media", "websocket", "webtransport", "webbundle", "other"]


def ordner_fuer(root) -> Path:
    return Path(root) / "data" / ORDNER


def listen_ordner(root) -> Path:
    return Path(root) / "data" / LISTEN_ORDNER


# Pop-up-Schutz: laeuft in der Seite (world MAIN, document_start, alle Rahmen) - siehe Kopf der Datei.
POPUP_JS = r"""/* Nova-Werbeblocker: Pop-up-Schutz. Laeuft IN der Seite, noch vor ihren Skripten, und haelt Werbe-Pop-ups und
   Pop-unders auf - erkannt am Verhalten, nicht an der Adresse (die Werbenetze wechseln ihre Adressen taeglich).
   Echte Fenster bleiben erlaubt: Links, die du selbst anklickst, Fenster der Seite selbst, Anmelden und Bezahlen.
   Liest nichts mit und schickt nichts weg. */
(function () {
  'use strict';
  var W = window;
  var KENNUNG = '__novaPopupSchutz';
  if (W[KENNUNG]) return;
  try { Object.defineProperty(W, KENNUNG, { value: true }); } catch (e) { return; }

  // Anmelden/Bezahlen/Teilen oeffnen echte Fenster - die bleiben immer erlaubt.
  var FREI = ['accounts.google.com', 'google.com', 'youtube.com', 'appleid.apple.com', 'apple.com',
    'login.microsoftonline.com', 'login.live.com', 'microsoft.com', 'live.com', 'facebook.com', 'github.com',
    'discord.com', 'paypal.com', 'klarna.com', 'stripe.com', 'twitter.com', 'x.com', 'steamcommunity.com',
    'steampowered.com', 'twitch.tv', 'amazon.de', 'amazon.com', 'linkedin.com', 'reddit.com', 'whatsapp.com',
    'telegram.org', 't.me', 'pinterest.com', 'instagram.com', 'tiktok.com', 'spotify.com', 'ebay.de', 'ebay.com'];
  // Bekannte Bibliotheks-Server: deren Skripte gelten nicht als "fremdes Werbe-Skript".
  var CDN = ['jsdelivr.net', 'cdnjs.cloudflare.com', 'code.jquery.com', 'ajax.googleapis.com', 'gstatic.com',
    'unpkg.com', 'googleapis.com', 'cloudflare.com', 'bootstrapcdn.com'];
  var KLICK = { click: 1, mousedown: 1, mouseup: 1, pointerdown: 1, pointerup: 1, auxclick: 1, dblclick: 1,
    touchstart: 1, touchend: 1, keydown: 1, keyup: 1, keypress: 1, submit: 1, contextmenu: 1 };

  var hauptOpen = W.open;
  var echt = new WeakMap();                       // Ersatz-Funktion -> Original (damit toString "native" bleibt)
  var fnToString = Function.prototype.toString;
  function tarnen(ersatz, original) { try { echt.set(ersatz, original); } catch (e) { /* egal */ } return ersatz; }
  var neuToString = tarnen(function toString() {
    var o = echt.get(this);
    return fnToString.call(o || this);
  }, fnToString);
  try {
    Object.defineProperty(Function.prototype, 'toString', { value: neuToString, writable: true, configurable: true });
  } catch (e) { /* egal */ }

  function host(url) {
    try { return new URL(String(url), location.href).hostname.toLowerCase().replace(/\.$/, ''); }
    catch (e) { return ''; }
  }
  function basis(h) {
    var t = String(h || '').split('.');
    var n = (t.length > 2 && /^(co|com|org|net|gov|ac|edu|or|ne)$/.test(t[t.length - 2]) &&
             t[t.length - 1].length === 2) ? 3 : 2;
    return t.slice(-n).join('.');
  }
  function meinHost() {
    try { var o = W.origin; if (o && o !== 'null') return new URL(o).hostname.toLowerCase(); } catch (e) { /* weiter */ }
    try { return String(location.hostname || '').toLowerCase(); } catch (e) { return ''; }
  }
  function eigen(h) { var m = meinHost(); return !!(h && m && basis(h) === basis(m)); }
  function inListe(h, liste) {
    for (var i = 0; i < liste.length; i++) {
      var f = liste[i];
      if (h === f || h.slice(-(f.length + 1)) === '.' + f) return true;
    }
    return false;
  }
  function flaechig(el) {
    // Unsichtbare Klickflaeche ueber der Seite: gross, schwebend, durchsichtig.
    try {
      if (!el || el.nodeType !== 1 || !el.getBoundingClientRect) return false;
      var r = el.getBoundingClientRect();
      var vw = W.innerWidth || 1, vh = W.innerHeight || 1;
      var b = Math.max(0, Math.min(r.right, vw) - Math.max(r.left, 0));
      var hh = Math.max(0, Math.min(r.bottom, vh) - Math.max(r.top, 0));
      if (b * hh < 0.4 * vw * vh) return false;
      var s = W.getComputedStyle(el);
      if (s.position !== 'fixed' && s.position !== 'absolute') return false;
      if (parseFloat(s.opacity) < 0.1) return true;
      var leer = (s.backgroundColor === 'rgba(0, 0, 0, 0)' || s.backgroundColor === 'transparent') &&
                 s.backgroundImage === 'none' && !String(el.textContent || '').trim() &&
                 !el.querySelector('img,video,canvas,iframe,svg');
      return leer;
    } catch (e) { return false; }
  }
  function fremdesSkript() {
    try {
      var urls = String(new Error().stack || '').match(/https?:\/\/[^\s)]+/g) || [];
      for (var i = 0; i < urls.length; i++) {
        var h = host(urls[i].replace(/:\d+:\d+$/, '').replace(/:\d+$/, ''));
        if (h && !eigen(h) && !inListe(h, FREI) && !inListe(h, CDN)) return true;
      }
    } catch (e) { /* egal */ }
    return false;
  }
  function linkVon(el) {
    try { return el && el.closest ? el.closest('a[href],area[href]') : null; } catch (e) { return null; }
  }

  // '' = erlaubt, sonst der Grund fuer die Sperre.
  function grund(url) {
    var ziel = url == null ? '' : String(url).trim();
    var leer = !ziel || /^about:/i.test(ziel);
    var h = leer ? '' : (/^(blob|data):/i.test(ziel) ? meinHost() : host(ziel));
    if (!leer && h && (eigen(h) || inListe(h, FREI))) return '';
    // Das laufende Ereignis: in einem leeren Rahmen (about:blank) liegt es beim Elternfenster.
    var ctx = W, ev = W.event;
    if (!ev) {
      try { if (W.parent && W.parent !== W && W.parent.event) { ctx = W.parent; ev = ctx.event; } } catch (e) { /* fremd */ }
    }
    var klick = !!(ev && KLICK[ev.type]);
    var aktiv = klick && ev.isTrusted;
    try { aktiv = aktiv || !!(ctx.navigator.userActivation && ctx.navigator.userActivation.isActive); } catch (e) { /* egal */ }
    if (!aktiv) return 'ohne deinen Klick';
    if (klick) {
      if (!ev.isTrusted) return 'mit einem vorget\u00e4uschten Klick';
      var ct = ev.currentTarget, d = ctx.document;
      if (ct === ctx || ct === d || ct === d.documentElement || ct === d.body) {
        // Klick irgendwo auf die Seite: nur ok, wenn genau ein Link zu diesem Ziel angeklickt wurde
        var a = linkVon(ev.target);
        if (a && !leer && host(a.href) === h) return '';
        return 'beim Klick irgendwo auf die Seite';
      }
      if (flaechig(ct)) return '\u00fcber eine unsichtbare Klickfl\u00e4che';
      return '';
    }
    if (leer) return 'als leeres Fenster ohne Ziel';
    if (fremdesSkript()) return 'von einem fremden Werbe-Skript';
    return '';
  }

  // -- kleiner Hinweis unten rechts (nur im Hauptfenster), mit "Trotzdem oeffnen" -------------------------
  var zuletzt = 0;
  function melden(warum, url, oeffnen) {
    try { console.info('[Nova-Werbeblocker] Pop-up blockiert (' + warum + '): ' + (url || '(leer)')); } catch (e) { /* egal */ }
    if (W !== W.top) return;
    var jetzt = Date.now();
    if (jetzt - zuletzt < 1500) return;
    zuletzt = jetzt;
    try {
      var halter = document.createElement('div');
      halter.style.cssText = 'all:initial;position:fixed;right:16px;bottom:16px;z-index:2147483647;';
      var schatten = halter.attachShadow({ mode: 'closed' });
      var box = document.createElement('div');
      box.style.cssText = 'font:13px/1.4 system-ui,sans-serif;background:#1b1530;color:#fff;border-radius:10px;' +
        'padding:10px 12px;box-shadow:0 6px 24px rgba(0,0,0,.35);max-width:320px;display:flex;gap:10px;' +
        'align-items:center;border:1px solid #6d5cff;';
      var text = document.createElement('div');
      text.textContent = 'Nova hat ein Pop-up blockiert (' + warum + ').';
      box.appendChild(text);
      if (url && !/^about:/i.test(String(url)) && oeffnen) {
        var knopf = document.createElement('button');
        knopf.textContent = 'Trotzdem \u00f6ffnen';
        knopf.style.cssText = 'all:initial;font:600 12px system-ui,sans-serif;color:#fff;background:#6d5cff;' +
          'border-radius:7px;padding:5px 9px;cursor:pointer;white-space:nowrap;';
        knopf.addEventListener('click', function (e) {
          if (!e.isTrusted) return;
          try { oeffnen(); } catch (x) { /* egal */ }
          halter.remove();
        });
        box.appendChild(knopf);
      }
      var zu = document.createElement('button');
      zu.textContent = '\u00d7';
      zu.setAttribute('aria-label', 'Schlie\u00dfen');
      zu.style.cssText = 'all:initial;font:16px system-ui,sans-serif;color:#bbb;cursor:pointer;padding:0 4px;';
      zu.addEventListener('click', function () { halter.remove(); });
      box.appendChild(zu);
      schatten.appendChild(box);
      (document.body || document.documentElement).appendChild(halter);
      setTimeout(function () { try { halter.remove(); } catch (e) { /* egal */ } }, 7000);
    } catch (e) { /* Anzeige ist nur ein Hinweis */ }
  }

  // -- window.open ---------------------------------------------------------------------------------------
  function ersatzOpen(original, fenster) {
    return tarnen(function open(url) {
      var warum = grund(url);
      if (warum) {
        var args = arguments;
        melden(warum, url, function () { original.call(fenster, args[0], '_blank', 'noopener'); });
        return null;
      }
      return original.apply(this, arguments);
    }, original);
  }

  // -- Links, die in ein neues Fenster gehen ----------------------------------------------------------------
  function neuesFenster(a, ev) {
    var t = String(a.getAttribute('target') || '').toLowerCase();
    if (t && t !== '_self' && t !== '_top' && t !== '_parent') return true;
    return !!(ev && (ev.ctrlKey || ev.metaKey || ev.shiftKey || ev.button === 1));
  }
  function linkGrund(a, ev) {
    if (!a || !a.href || a.hasAttribute('download') || !neuesFenster(a, ev)) return '';
    var warum = grund(a.href);
    if (warum) return warum;
    // Vom Skript "angeklickter" Link in ein fremdes neues Fenster, ohne dass gerade ein Klick laeuft:
    // ein typischer Pop-under-Trick (echte Seiten nehmen dafuer window.open).
    var h = host(a.href);
    var laeuft = !!W.event;
    try { laeuft = laeuft || !!(W.parent && W.parent !== W && W.parent.event); } catch (e) { /* fremd */ }
    if (!laeuft && h && !eigen(h) && !inListe(h, FREI) && !/^(blob|data):/i.test(a.href)) {
      return 'per Skript ge\u00f6ffneter Link';
    }
    return '';
  }

  function schuetzen(fenster) {
    var w = fenster;
    try {
      if (w !== W) {
        if (!w || w[KENNUNG]) return;
        Object.defineProperty(w, KENNUNG, { value: true });
      }
      var o = w.open;
      if (typeof o === 'function') w.open = ersatzOpen(o, w);
      var HE = w.HTMLElement && w.HTMLElement.prototype;
      if (HE && HE.click) {
        var origClick = HE.click;
        HE.click = tarnen(function click() {
          var a = linkVon(this);
          var warum = a ? linkGrund(a, null) : '';
          if (warum) { var ziel = a.href; melden(warum, ziel, function () { hauptOpen.call(W, ziel, '_blank', 'noopener'); }); return; }
          return origClick.apply(this, arguments);
        }, origClick);
      }
      var ET = w.EventTarget && w.EventTarget.prototype;
      if (ET && ET.dispatchEvent) {
        var origDispatch = ET.dispatchEvent;
        ET.dispatchEvent = tarnen(function dispatchEvent(ev) {
          if (ev && ev.type === 'click' && this && this.nodeType === 1) {
            var a = linkVon(this);
            var warum = a ? linkGrund(a, ev) : '';
            if (warum) { melden(warum, a.href, null); return false; }
          }
          return origDispatch.apply(this, arguments);
        }, origDispatch);
      }
      var HF = w.HTMLFormElement && w.HTMLFormElement.prototype;
      if (HF && HF.submit) {
        var origSubmit = HF.submit;
        HF.submit = tarnen(function submit() {
          var t = String(this.getAttribute('target') || '').toLowerCase();
          if (t && t !== '_self' && t !== '_top' && t !== '_parent') {
            var warum = grund(this.action || location.href);
            if (warum) { melden(warum, this.action, null); return; }
          }
          return origSubmit.apply(this, arguments);
        }, origSubmit);
      }
    } catch (e) { /* fremdes Fenster o.ae.: ueberspringen */ }
  }
  schuetzen(W);

  // Leere Rahmen (about:blank) bekommen den Schutz sofort - sonst holt sich ein Werbe-Skript dort ein
  // unbewachtes window.open.
  ['HTMLIFrameElement', 'HTMLFrameElement', 'HTMLObjectElement'].forEach(function (n) {
    var P = W[n] && W[n].prototype;
    if (!P) return;
    ['contentWindow', 'contentDocument'].forEach(function (feld) {
      var d = Object.getOwnPropertyDescriptor(P, feld);
      if (!d || !d.get) return;
      var g = d.get;
      Object.defineProperty(P, feld, {
        configurable: true, enumerable: d.enumerable, set: d.set,
        get: tarnen(function () {
          var x = g.call(this);
          try { schuetzen(feld === 'contentWindow' ? x : (x && x.defaultView)); } catch (e) { /* egal */ }
          return x;
        }, g)
      });
    });
  });

  // Echte Klicks auf unsichtbare Links ueber der ganzen Seite und vorgetaeuschte Klicks auf Links
  W.addEventListener('click', function (ev) {
    var a = linkVon(ev.target);
    if (!a || !a.href) return;
    var h = host(a.href);
    if (!h || eigen(h) || inListe(h, FREI)) return;
    var neu = neuesFenster(a, ev);
    if (!ev.isTrusted ? neu : flaechig(a)) {
      ev.preventDefault();
      ev.stopImmediatePropagation();
      if (ev.isTrusted) { try { a.style.setProperty('pointer-events', 'none', 'important'); } catch (e) { /* egal */ } }
      var ziel = a.href;
      melden(ev.isTrusted ? '\u00fcber eine unsichtbare Klickfl\u00e4che' : 'mit einem vorget\u00e4uschten Klick', ziel,
             function () { hauptOpen.call(W, ziel, '_blank', 'noopener'); });
    }
  }, true);
})();
"""


# ======================================================================================= EasyList -> Regeln
_TYPEN = {"script": "script", "image": "image", "stylesheet": "stylesheet", "css": "stylesheet",
          "subdocument": "sub_frame", "frame": "sub_frame", "xmlhttprequest": "xmlhttprequest",
          "xhr": "xmlhttprequest", "media": "media", "font": "font", "object": "object", "ping": "ping",
          "websocket": "websocket", "other": "other"}
_DRITT = {"third-party": "thirdParty", "3p": "thirdParty", "~third-party": "firstParty",
          "first-party": "firstParty", "1p": "firstParty", "~first-party": "thirdParty"}
_FILTER_OK = re.compile(r"^[\x21-\x7e]+$")
_NUR_DOMAIN = re.compile(r"^\|\|([a-z0-9.\-]+)\^?$")


def _domainliste(text: str) -> tuple[list[str], list[str]] | None:
    """'a.com|~b.com' -> ([a.com], [b.com]); None bei Platzhaltern (google.*) oder Muell."""
    auf, nicht = [], []
    for d in str(text or "").lower().split("|"):
        neg = d.startswith("~")
        d = d.lstrip("~").strip()
        if not d:
            continue
        if "*" in d or not A._DOMAIN.match(d):
            return None
        (nicht if neg else auf).append(d)
    return auf, nicht


def listen_regel(zeile: str) -> dict | None:
    """Eine Netz-Regel im EasyList-Format -> neutrale Beschreibung, None = nicht uebersetzbar/keine Netz-Regel.
    {erlauben, domain | filter, typen, ohne_typen, dritt, auf, nicht_auf, gross}"""
    z = str(zeile or "").strip()
    if not z or z.startswith(("!", "[")) or "#" in z and re.search(r"#[@?$%]?#|#\+js|#@\$#", z):
        return None
    erlauben = z.startswith("@@")
    if erlauben:
        z = z[2:]
    muster, optionen = z, ""
    if "$" in z:
        muster, optionen = z.rsplit("$", 1)
        if "/" in optionen and "domain=" not in optionen and "from=" not in optionen:
            muster, optionen = z, ""          # '$' gehoert zur Adresse, keine Optionen
    if not muster or (muster.startswith("/") and muster.endswith("/") and len(muster) > 2):
        return None                           # Regex-Regeln: lassen wir aus
    r = {"erlauben": erlauben, "typen": [], "ohne_typen": [], "dritt": "", "auf": [], "nicht_auf": [],
         "gross": False}
    for opt in [o.strip() for o in optionen.split(",") if o.strip()]:
        o = opt.lower()
        if o in _DRITT:
            r["dritt"] = _DRITT[o]
        elif o in _TYPEN:
            r["typen"].append(_TYPEN[o])
        elif o.startswith("~") and o[1:] in _TYPEN:
            r["ohne_typen"].append(_TYPEN[o[1:]])
        elif o.startswith(("domain=", "from=")):
            liste = _domainliste(o.split("=", 1)[1])
            if liste is None:
                return None
            r["auf"], r["nicht_auf"] = liste
        elif o == "match-case":
            r["gross"] = True
        elif o == "important":
            continue
        else:
            return None                       # popup, csp, redirect, document, removeparam ...: nicht uebersetzbar
    m = _NUR_DOMAIN.match(muster.lower())
    if m and A._DOMAIN.match(m.group(1)):
        r["domain"] = m.group(1)
    else:
        f = muster
        if not _FILTER_OK.match(f) or len(f.strip("|*^")) < 3 or f.startswith("||*") or "|" in f.strip("|"):
            return None
        r["filter"] = f
    return r


def _arten(r: dict) -> list[str]:
    if r["typen"]:
        return sorted(set(r["typen"]))
    weg = set(r["ohne_typen"])
    return [a for a in _ARTEN if a not in weg]


def listen_regeln(texte, max_regeln: int = MAX_LISTEN_REGELN) -> list[dict]:
    """EasyList-Texte -> Filterregeln fuer listen.json. Reine Domains werden gebuendelt (wenige grosse Regeln),
    Ausnahmen (@@) haben Vorrang (2) vor Sperren (1). Hoechstens max_regeln Regeln."""
    gruppen: dict[tuple, list[str]] = {}
    einzeln: list[dict] = []
    gesehen = set()
    for text in texte or ():
        for zeile in str(text or "").splitlines():
            r = listen_regel(zeile)
            if r is None:
                continue
            schluessel = json.dumps(r, sort_keys=True)
            if schluessel in gesehen:
                continue
            gesehen.add(schluessel)
            if r.get("domain") and not r["auf"] and not r["nicht_auf"]:
                k = (r["erlauben"], tuple(_arten(r)), r["dritt"])
                gruppen.setdefault(k, []).append(r["domain"])
            else:
                einzeln.append(r)
    regeln: list[dict] = []

    def neu(r: dict, bedingung: dict) -> None:
        bedingung["resourceTypes"] = _arten(r)
        if r["dritt"]:
            bedingung["domainType"] = r["dritt"]
        if r["auf"]:
            bedingung["initiatorDomains"] = r["auf"]
        if r["nicht_auf"]:
            bedingung["excludedInitiatorDomains"] = r["nicht_auf"]
        regeln.append({"id": len(regeln) + 1, "priority": 2 if r["erlauben"] else 1,
                       "action": {"type": "allow" if r["erlauben"] else "block"}, "condition": bedingung})

    # Ausnahmen zuerst (falls gekappt wird, sollen sie bleiben), dann gebuendelte Domains, dann Muster
    for erst_erlauben in (True, False):
        for (erl, arten, dritt), domains in sorted(gruppen.items(), key=lambda kv: (kv[0][1], kv[0][2])):
            if erl != erst_erlauben:
                continue
            ds = verdichten(domains)
            for i in range(0, len(ds), JE_REGEL):
                neu({"erlauben": erl, "typen": list(arten), "ohne_typen": [], "dritt": dritt, "auf": [],
                     "nicht_auf": []}, {"requestDomains": ds[i:i + JE_REGEL]})
        for r in einzeln:
            if r["erlauben"] != erst_erlauben:
                continue
            if r.get("domain"):
                neu(r, {"requestDomains": [r["domain"]]})
            else:
                neu(r, {"urlFilter": r["filter"], "isUrlFilterCaseSensitive": bool(r["gross"])})
    return regeln[:max_regeln]


def _liste_ok(text: str) -> bool:
    kopf = str(text or "")[:4000]
    return ("[Adblock" in kopf or "! Title:" in kopf) and kopf.count("\n") > 3


def listen_laden(root) -> list[str]:
    """Die zwischengespeicherten Listen (ohne Netz)."""
    texte = []
    for name, _url in LISTEN:
        pfad = listen_ordner(root) / f"{name}.txt"
        try:
            t = pfad.read_text(encoding="utf-8")
        except OSError:
            continue
        if _liste_ok(t):
            texte.append(t)
    return texte


def listen_alter(root, jetzt: float | None = None) -> float | None:
    """Sekunden seit dem letzten Holen der aeltesten Liste (None = noch nie geholt)."""
    jetzt = time.time() if jetzt is None else jetzt
    zeiten = []
    for name, _url in LISTEN:
        try:
            zeiten.append((listen_ordner(root) / f"{name}.txt").stat().st_mtime)
        except OSError:
            return None
    return max(0.0, jetzt - min(zeiten)) if zeiten else None


def _http_echt(url: str) -> bytes:
    import urllib.request

    from .feedback import testlauf_ohne_netz

    if testlauf_ohne_netz():                  # automatische Tests holen nie etwas aus dem Netz
        raise RuntimeError("Testlauf ohne Netz")

    anfrage = urllib.request.Request(url, headers={"User-Agent": "Selbst-lernende-KI/0.1 (lokaler Assistent)"})
    with urllib.request.urlopen(anfrage, timeout=30) as antwort:   # noqa: S310 - feste https-Adressen
        return antwort.read(LISTE_MAX_BYTES + 1)


def listen_aktualisieren(root, http=None, nur_wenn_alt: bool = False, jetzt: float | None = None) -> dict:
    """EasyList + EasyList Germany holen und zwischenspeichern. http(url)->bytes ist fuer Tests ersetzbar.
    nur_wenn_alt: nur holen, wenn sie fehlen oder aelter als LISTEN_MAX_ALTER_S sind."""
    alter = listen_alter(root, jetzt)
    if nur_wenn_alt and alter is not None and alter < LISTEN_MAX_ALTER_S:
        return {"ok": True, "geholt": [], "fehler": [], "frisch": True}
    http = http or _http_echt
    ziel = listen_ordner(root)
    geholt, fehler = [], []
    for name, url in LISTEN:
        try:
            roh = http(url)
            if len(roh) > LISTE_MAX_BYTES:
                raise ValueError("zu gross")
            text = roh.decode("utf-8", "replace") if isinstance(roh, bytes) else str(roh)
            if not _liste_ok(text):
                raise ValueError("keine Filterliste")
            ziel.mkdir(parents=True, exist_ok=True)
            tmp = ziel / f"{name}.tmp"
            tmp.write_text(text, encoding="utf-8")
            tmp.replace(ziel / f"{name}.txt")
            geholt.append(name)
        except Exception as exc:  # noqa: BLE001 - offline o.ae.: die alte Liste bleibt
            fehler.append(f"{name}: {exc}"[:200])
    return {"ok": bool(geholt) or not fehler, "geholt": geholt, "fehler": fehler, "frisch": False}


def verdichten(domains) -> list[str]:
    """Doppelte und ueberfluessige raus: Steht "ioam.de" drin, braucht es "script.ioam.de" nicht mehr (die Regel
    sperrt Unteradressen ohnehin). Ergebnis sortiert."""
    alle = set(A._gueltige_domains(d.lower() for d in domains))
    raus = []
    for d in sorted(alle, key=lambda x: (x.count("."), x)):
        teile = d.split(".")
        if any(".".join(teile[i:]) in alle for i in range(1, len(teile) - 1)):
            continue
        raus.append(d)
    return sorted(raus)


def _sperr_und_frei(hosts, root) -> tuple[set[str], list[str]]:
    """(alle zu sperrenden Domains, unverdichtet; Erlaubnisliste)."""
    erlaubt = A._gueltige_domains(A.erlaubt_laden(root))
    frei = set(erlaubt)
    roh = set(A.block_domains(hosts)) | set(A.EINGEBAUT) | set(DEUTSCH_ERGAENZUNG) | set(A.gesperrt_laden(root))
    roh -= frei
    roh = {d for d in roh if d not in ("localhost", "localhost.localdomain", "local", "broadcasthost")
           and not all(t.isdigit() for t in d.split("."))}      # IP-Adressen gehoeren nicht in die Domain-Liste
    return roh, erlaubt


def domains_fuer(hosts, root) -> tuple[list[str], list[str]]:
    """(zu sperren, erlaubt): Novas hosts-Block + eingebaute Listen + deutsche Ergaenzung + eigene Sperrliste,
    ohne die Erlaubnisliste."""
    roh, erlaubt = _sperr_und_frei(hosts, root)
    return verdichten(roh), erlaubt


def ausnahmen(erlaubt, gesperrt) -> dict[str, list[str]]:
    """Erlaubte Domain -> gesperrte Unteradressen davon (verdichtet).

    Eine Erlaubnis-Regel mit "requestDomains" gilt in Chrome auch fuer ALLE Unteradressen - und hat Vorrang vor
    den Sperr-Regeln. "example.com" erlauben gaebe so ein gesperrtes "ads.example.com" frei, "google.com" erlauben
    das eingebaute "adservice.google.com". Die hosts-Datei kennt nur genaue Namen und sperrt beide weiter. Darum
    bekommt jede erlaubte Domain ihre gesperrten Unteradressen als "excludedRequestDomains" - was in hosts
    gesperrt ist, bleibt auch im Browser gesperrt. gesperrt: die UNverdichtete Sperrliste (eine verdichtete
    koennte "x.ads.example.com" schon wegen "example.com" weggelassen haben)."""
    frei = {d for d in erlaubt}
    aus: dict[str, set[str]] = {}
    for d in gesperrt:
        teile = d.split(".")
        for i in range(1, len(teile) - 1):
            eltern = ".".join(teile[i:])
            if eltern in frei:
                aus.setdefault(eltern, set()).add(d)
    return {e: verdichten(s) for e, s in aus.items()}


def regeln(domains: list[str], erlaubt: list[str], gesperrt=None) -> list[dict]:
    """Filterregeln: Erlaubnis (Vorrang 2) vor Sperre (Vorrang 1). gesperrt = alle gesperrten Domains
    (unverdichtet) fuer die Ausnahmen der Erlaubnis-Regeln - ohne Angabe die Sperrliste selbst."""
    rs: list[dict] = []
    aus = ausnahmen(erlaubt, domains if gesperrt is None else gesperrt)
    einfach = [d for d in erlaubt if d not in aus]
    if einfach:
        rs.append({"id": 1, "priority": 2, "action": {"type": "allow"},
                   "condition": {"requestDomains": list(einfach)}})
    for d in erlaubt:                       # erlaubt, aber mit gesperrten Unteradressen: eigene Regel mit Ausnahmen
        if d in aus:
            rs.append({"id": len(rs) + 1, "priority": 2, "action": {"type": "allow"},
                       "condition": {"requestDomains": [d], "excludedRequestDomains": list(aus[d])}})
    for i in range(0, len(domains), JE_REGEL):
        rs.append({"id": len(rs) + 1, "priority": 1, "action": {"type": "block"},
                   "condition": {"requestDomains": domains[i:i + JE_REGEL], "resourceTypes": list(_ARTEN)}})
    return rs


# Video-Werbung ueberspringen (2.x, Owner 26.12.2026: "auf YouTube die Werbe-Videos ueberspringen, bei Prime Video
# und sowas automatisch skippen"). Laeuft NUR auf den Video-Seiten (YouTube, Prime Video/Amazon), nicht ueberall -
# so wird nie versehentlich ein normaler Knopf geklickt. Fasst nur den Player an (Skip-Knopf, das Video selbst).
# Ehrlich: Fest in den Stream eingebaute (server-seitige) Werbung laesst sich so NICHT ueberspringen; nur ein
# sichtbarer Ueberspringen-Knopf bzw. eine getrennte Werbe-Einblendung.
VIDEO_SKIP_MATCHES = ["*://*.youtube.com/*", "*://*.youtube-nocookie.com/*",
                      "*://*.primevideo.com/*", "*://*.amazon.de/*", "*://*.amazon.com/*"]

VIDEO_SKIP_JS = r"""/* Nova-Werbeblocker: Video-Werbung ueberspringen. Laeuft nur auf YouTube und Prime Video/Amazon.
   YouTube: Skip-Knopf druecken; geht das noch nicht, die Werbung stumm ans Ende spulen; Overlay-Werbung schliessen.
   Streaming: nur einen Knopf druecken, dessen Text eindeutig Werbung meint ("Werbung ueberspringen", "Skip ad").
   Fasst nur den Player an, liest nichts mit, schickt nichts weg. Server-seitig eingebaute Werbung geht nicht. */
(function () {
  'use strict';
  if (window.__novaVideoSkip) return;
  window.__novaVideoSkip = true;
  var host = location.hostname;
  var istYoutube = /(^|\.)youtube(-nocookie)?\.com$/.test(host);

  function sichtbar(el) {
    if (!el) return false;
    var r = el.getBoundingClientRect();
    return r.width > 0 && r.height > 0;
  }
  function klick(el) { if (sichtbar(el)) { el.click(); return true; } return false; }

  function youtube() {
    var sel = '.ytp-ad-overlay-close-button, .ytp-ad-overlay-close-container, .ytp-ad-overlay-close-button-container';
    document.querySelectorAll(sel).forEach(klick);                 // Overlay-/Banner-Werbung schliessen
    var spieler = document.querySelector('.html5-video-player');
    if (!spieler || !spieler.classList.contains('ad-showing')) return;
    var skip = document.querySelector('.ytp-ad-skip-button, .ytp-ad-skip-button-modern, .ytp-skip-ad-button, ' +
      '.ytp-ad-skip-button-container button, button.ytp-ad-skip-button-modern');
    if (klick(skip)) return;
    var v = spieler.querySelector('video');                        // noch kein Skip: Werbung stumm ans Ende
    if (v && isFinite(v.duration) && v.duration > 0 && v.currentTime < v.duration - 0.3) {
      try { v.muted = true; v.currentTime = v.duration; } catch (e) {}
    }
  }

  var WERBE_TEXT = /werbung \u00fcberspringen|anzeige \u00fcberspringen|skip ad\b|skip ads|skip advert|advertisement \u00fcberspringen|werbung\b.*\u00fcberspringen/i;
  function streaming() {
    var kn = document.querySelectorAll('button, [role="button"], .atvwebplayersdk-skipelement-button');
    for (var i = 0; i < kn.length; i++) {
      var t = ((kn[i].textContent || '') + ' ' + (kn[i].getAttribute('aria-label') || '')).trim();
      if (WERBE_TEXT.test(t) && klick(kn[i])) return;
    }
  }

  function tick() { try { istYoutube ? youtube() : streaming(); } catch (e) {} }
  setInterval(tick, 500);
  document.addEventListener('visibilitychange', tick);
})();
"""


def manifest(mit_symbol: bool = True) -> dict:
    m = {
        "manifest_version": 3,
        "name": "Nova-Werbeblocker",
        "version": VERSION,
        "description": ("Blockt Werbung, Tracker und Werbe-Pop-ups mit den Listen von Nova. Liest nichts mit, "
                        "schickt nichts weg."),
        "permissions": ["declarativeNetRequest"],
        "declarative_net_request": {"rule_resources": [
            {"id": "nova", "enabled": True, "path": "regeln.json"},
            {"id": "listen", "enabled": True, "path": "listen.json"}]},
        "content_scripts": [
            {"matches": ["<all_urls>"], "css": ["flaechen.css"], "all_frames": True, "run_at": "document_start"},
            {"matches": ["<all_urls>"], "js": ["popup_schutz.js"], "world": "MAIN", "all_frames": True,
             "match_about_blank": True, "run_at": "document_start"},
            {"matches": VIDEO_SKIP_MATCHES, "js": ["video_skip.js"], "run_at": "document_idle"}],
    }
    if mit_symbol:
        m["icons"] = {"128": "symbol.png"}
    return m


def erzeugen(hosts, root, ordner: Path | None = None) -> dict:
    """Die Erweiterung (neu) schreiben. -> {"ok", "ordner", "anzahl"}"""
    ziel = Path(ordner) if ordner is not None else ordner_fuer(root)
    gesperrt, erlaubt = _sperr_und_frei(hosts, root)
    domains = verdichten(gesperrt)
    if not domains:
        return {"ok": False, "error": "Keine Adressen zum Blocken."}
    try:
        ziel.mkdir(parents=True, exist_ok=True)
        symbol = Path(__file__).resolve().parent / "app" / "static" / "nova-grand.png"
        if symbol.is_file():
            shutil.copyfile(symbol, ziel / "symbol.png")
        mit_symbol = (ziel / "symbol.png").is_file()
        (ziel / "manifest.json").write_text(json.dumps(manifest(mit_symbol), ensure_ascii=False, indent=1),
                                            encoding="utf-8")
        (ziel / "regeln.json").write_text(json.dumps(regeln(domains, erlaubt, gesperrt), separators=(",", ":")),
                                          encoding="utf-8")
        (ziel / "flaechen.css").write_text(FLAECHEN_CSS, encoding="utf-8")
        (ziel / "popup_schutz.js").write_text(POPUP_JS, encoding="utf-8")
        (ziel / "video_skip.js").write_text(VIDEO_SKIP_JS, encoding="utf-8")
        listen = listen_regeln(listen_laden(root))
        (ziel / "listen.json").write_text(json.dumps(listen, separators=(",", ":")), encoding="utf-8")
    except OSError as exc:
        return {"ok": False, "error": f"Der Ordner liess sich nicht schreiben ({exc})."}
    return {"ok": True, "ordner": str(ziel), "anzahl": len(domains), "listen_regeln": len(listen)}


def vorhanden(root) -> bool:
    return (ordner_fuer(root) / "manifest.json").is_file()


def veraltet(root) -> bool:
    """Steht im Ordner eine aeltere Erweiterung (z.B. 1.0 ohne Pop-up-Schutz)? Dann schreibt Nova sie neu."""
    try:
        m = json.loads((ordner_fuer(root) / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return True
    return (str(m.get("version") or "") != VERSION
            or not (ordner_fuer(root) / "popup_schutz.js").is_file()
            or not (ordner_fuer(root) / "video_skip.js").is_file())


def auffrischen(hosts, root, http=None, jetzt: float | None = None) -> dict:
    """Beim Start (nur wenn der Browser-Blocker eingerichtet ist): eine aeltere Erweiterung sofort neu schreiben,
    die Listen hoechstens alle 4 Tage neu holen. -> {"neu": bool, "listen": {...}}"""
    if not vorhanden(root):
        return {"neu": False}
    neu = veraltet(root)
    if neu:
        erzeugen(hosts, root)                 # sofort, ohne Netz: der Pop-up-Schutz kommt gleich mit
    l = listen_aktualisieren(root, http=http, nur_wenn_alt=True, jetzt=jetzt)
    if l.get("geholt"):
        erzeugen(hosts, root)
        neu = True
    return {"neu": neu, "listen": l}
