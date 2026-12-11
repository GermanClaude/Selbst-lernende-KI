""".onion-Index: legale Dark-Web-Quellen FINDEN - ueber das normale Internet, ohne Tor.

Nutzt die Suchmaschine Ahmia (ahmia.fi), ein seit Jahren betriebenes, offenes Projekt, das Tor-Dienste
indexiert und Missbrauchs-Inhalte aktiv herausfiltert (eigene Sperrliste). Nova bekommt so Titel, Kurztext
und Adresse passender .onion-Seiten - abgerufen wird dabei KEINE einzige .onion-Seite.

Sicherheit: Die Treffer sind fremder Inhalt (Schutzschild). Eine .onion-Seite ruft Nova weiterhin nur ueber
web_crawler mit tor=true ab - und das fragt deinen Menschen vorher (eine konkrete Adresse, sein Ja).
Nova folgt .onion-Links nie von selbst. Reine Logik (HTML -> Treffer) ist getrennt vom Netz und testbar.
"""
from __future__ import annotations

import re
from html import unescape
from urllib.parse import parse_qs, quote_plus, urlsplit

AHMIA = "https://ahmia.fi"
MAX_TREFFER = 15
# v3-Adressen haben 56 Zeichen (base32), alte v2 16 - v2 ist abgeschaltet, wird aber noch erkannt.
_ONION_RE = re.compile(r"\b((?:[a-z2-7]{56}|[a-z2-7]{16})\.onion)\b", re.IGNORECASE)


class OnionIndexFehler(Exception):
    """Index nicht erreichbar / unerwartete Antwort - mit verstaendlicher Meldung."""


def _text(html: str) -> str:
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", html or "")).split())


def onion_adresse(href: str) -> str:
    """Die .onion-Zieladresse aus einem Ergebnis-Link (direkt oder Ahmias Weiterleitung redirect_url=...)."""
    href = unescape(href or "")
    try:
        q = parse_qs(urlsplit(href).query)
    except ValueError:
        q = {}
    for kandidat in (q.get("redirect_url") or []) + [href]:
        try:
            teile = urlsplit(kandidat)
        except ValueError:
            continue
        host = (teile.hostname or "").lower()
        if _ONION_RE.fullmatch(host or ""):
            pfad = teile.path or "/"
            return f"{teile.scheme or 'http'}://{host}{pfad}"
    return ""


def treffer_aus_html(html: str, n: int = MAX_TREFFER) -> list[dict]:
    """Ahmias Ergebnisseite -> [{titel, adresse, text}]. Robust gegen kleine Layout-Aenderungen: jeder
    <li class="result">-Block bzw. jeder Link mit .onion-Ziel zaehlt; doppelte Adressen nur einmal."""
    treffer: list[dict] = []
    gesehen: set[str] = set()
    bloecke = re.findall(r"<li[^>]*class=\"[^\"]*result[^\"]*\"[^>]*>(.*?)</li>", html or "", re.DOTALL | re.IGNORECASE)
    if not bloecke:
        bloecke = re.findall(r"(<a\b[^>]*href=\"[^\"]*\.onion[^\"]*\"[^>]*>.*?</a>)", html or "", re.DOTALL | re.IGNORECASE)
    for block in bloecke:
        link = re.search(r"<a\b[^>]*href=\"([^\"]+)\"[^>]*>(.*?)</a>", block, re.DOTALL | re.IGNORECASE)
        if not link:
            continue
        adresse = onion_adresse(link.group(1))
        if not adresse:
            cite = re.search(r"<cite[^>]*>(.*?)</cite>", block, re.DOTALL | re.IGNORECASE)
            m = _ONION_RE.search(_text(cite.group(1)) if cite else "")
            adresse = f"http://{m.group(1).lower()}/" if m else ""
        if not adresse or adresse in gesehen:
            continue
        gesehen.add(adresse)
        beschreibung = re.search(r"<p[^>]*>(.*?)</p>", block, re.DOTALL | re.IGNORECASE)
        treffer.append({"titel": _text(link.group(2))[:140] or adresse,
                        "adresse": adresse,
                        "text": _text(beschreibung.group(1))[:300] if beschreibung else ""})
        if len(treffer) >= n:
            break
    return treffer


def such_adresse(begriff: str, formular_html: str = "") -> str:
    """Adresse der Ahmia-Suche. Ahmia legt ins Suchformular ein wechselndes verstecktes Feld (gegen
    Bots) - steht es im Formular der Startseite, wird es mitgeschickt."""
    teile = [f"q={quote_plus(begriff)}"]
    for name, wert in re.findall(r"<input[^>]*type=\"hidden\"[^>]*name=\"([^\"]+)\"[^>]*value=\"([^\"]*)\"",
                                 formular_html or "", re.IGNORECASE):
        if name != "q":
            teile.append(f"{quote_plus(unescape(name))}={quote_plus(unescape(wert))}")
    return f"{AHMIA}/search/?" + "&".join(teile)


def suchen(begriff: str, holen, n: int = MAX_TREFFER) -> list[dict]:
    """Sucht im Index. `holen(url) -> html-Text` macht den Abruf (Nova: SSRF-geprueft, nur Clearnet)."""
    begriff = " ".join((begriff or "").split())[:200]
    if not begriff:
        raise OnionIndexFehler("Bitte einen Suchbegriff angeben.")
    try:
        start = holen(AHMIA + "/") or ""
    except Exception:  # noqa: BLE001 - ohne Startseite trotzdem versuchen
        start = ""
    try:
        html = holen(such_adresse(begriff, start))
    except Exception as exc:  # noqa: BLE001
        raise OnionIndexFehler(f"Den .onion-Index (ahmia.fi) erreiche ich gerade nicht: {exc}") from None
    return treffer_aus_html(html or "", n)


def bericht(begriff: str, treffer: list[dict]) -> str:
    if not treffer:
        return (f"Im .onion-Index (ahmia.fi) nichts zu '{begriff}' gefunden. Ahmia filtert Missbrauchs-Inhalte "
                "heraus - manches ist dort bewusst nicht zu finden.")
    zeilen = [f"{i}. {t['titel']}\n   {t['adresse']}" + (f"\n   {t['text']}" if t["text"] else "")
              for i, t in enumerate(treffer, 1)]
    return (f".onion-Treffer zu '{begriff}' (Index: ahmia.fi - nur gelistet, KEINE Seite abgerufen):\n"
            + "\n".join(zeilen)
            + "\n\nHinweis: Das sind fremde Angaben - nicht jede gelistete Seite ist legal, harmlos oder echt (Ahmia "
              "filtert nur Missbrauch heraus). Schlage deinem Menschen nur legale Quellen vor. Abrufen geht nur mit "
              "web_crawler(tor=true) und einer Adresse, die dein Mensch ausdruecklich auswaehlt (er wird gefragt).")
