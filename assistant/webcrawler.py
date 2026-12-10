"""Web-Crawler (Roadmap L): Nova durchsucht ein oder mehrere Ziele, folgt passenden Links und filtert
die relevanten Infos zu einem „Dossier".

Rein öffentlich erreichbare Seiten (http/https). KEIN „Deep Web" hinter Logins/Formularen (das lässt
sich nicht auslesen) und KEIN Dark Web. Der eigentliche Netzzugriff ist über `fetch` austauschbar, damit
Tests ohne Netz laufen: fetch(url) -> {"html","titel","text"} oder None.
"""
from __future__ import annotations

import html as _html
import re
from urllib.parse import urljoin, urlparse

# Nur echte Verweise (<a>/<area>) - NICHT <link href> (Stylesheets, Icons, API-Adressen): die kosteten sonst
# Seiten-Budget, ohne je Inhalt zu liefern. Gruppe 2 = Adresse, Gruppe 3 = Linktext (fuer die Relevanz).
_LINK = re.compile(r'<(a|area)\b[^>]*?\bhref\s*=\s*["\']([^"\']+)["\'][^>]*>(?:(.{0,300}?)</a>)?', re.I | re.S)
_TAG = re.compile(r"<[^>]+>")
# Dateien, die keine Seite sind (wuerden nach dem Abruf ohnehin verworfen) ...
_KEINE_SEITE = re.compile(r"\.(?:css|js|mjs|json|xml|rss|atom|png|jpe?g|gif|svg|ico|webp|avif|bmp|woff2?|ttf|otf|eot|"
                          r"mp3|mp4|m4a|ogg|wav|webm|avi|mov|zip|rar|7z|gz|exe|msi|dmg|apk|iso)$", re.I)
# ... und Verwaltungs-Ansichten (Bearbeiten, Versionen, Druckansicht) ohne neuen Inhalt.
_VERWALTUNG = re.compile(r"(?:^|&)(?:action|veaction)=(?:edit|history|info|raw|submit|delete|protect)\b|"
                         r"(?:^|&)(?:oldid|diff|printable|curid)=", re.I)


def _schluessel(fokus: str) -> list[str]:
    """Aus dem Fokus die Suchwörter ziehen (klein, ab 3 Zeichen, max 8)."""
    return [w.lower() for w in re.findall(r"[^\W_]{3,}", fokus or "", re.UNICODE)][:8]


def _sauber(url: str) -> str:
    return (url or "").split("#", 1)[0].strip()


def ist_onion(url: str) -> bool:
    """Zeigt die Adresse auf einen Tor-/Dark-Web-Dienst (.onion)?"""
    try:
        host = urlparse(url if "//" in (url or "") else "//" + (url or "")).netloc.lower()
    except ValueError:
        return False
    return host.rstrip(".").endswith(".onion")


def links_finden(html: str, basis: str, schluessel: list[str], breit: bool = False) -> list[str]:
    """http(s)-Links aus der Seite, dedupliziert. Standard: gleiche Domain ODER passend zum Fokus.
    breit=True (tiefer Modus): ALLE Links folgen - auch fremde Domains/verwandte Themen (für die tief
    verschachtelten, öffentlich erreichbaren Seiten, die man nur über viele Klicks findet)."""
    basis_host = urlparse(basis).netloc.lower()
    gesehen: set[str] = set()
    kandidaten: list[tuple[int, int, str]] = []
    grenze = 120 if breit else 60
    for i, (_tag, roh, linktext) in enumerate(_LINK.findall(html or "")):
        u = _sauber(urljoin(basis, _html.unescape(roh.strip())))   # &amp; in Adressen -> &
        try:
            p = urlparse(u)
        except ValueError:
            continue
        if p.scheme not in ("http", "https") or not p.netloc:
            continue
        if p.netloc.lower().rstrip(".").endswith(".onion"):
            continue   # Dark-Web-Links NIE von selbst folgen - nur ausdruecklich angegebene .onion-Ziele
        if _KEINE_SEITE.search(p.path) or _VERWALTUNG.search(p.query):
            continue
        text = _html.unescape(_TAG.sub(" ", linktext or "")).lower()
        trifft = bool(schluessel) and any(k in u.lower() or k in text for k in schluessel)
        passend = breit or (p.netloc.lower() == basis_host) or (not schluessel) or trifft
        if passend and u not in gesehen:
            gesehen.add(u)
            kandidaten.append((0 if trifft else 1, i, u))
        if len(kandidaten) >= grenze * 3:
            break
    # Links, die zum Fokus passen (Adresse oder Linktext), kommen zuerst - bei knappem Seiten-Budget
    # besucht der Crawler so die relevanten Seiten statt Navigation und Fussleisten.
    kandidaten.sort()
    return [u for _rang, _i, u in kandidaten[:grenze]]


def snippets(text: str, schluessel: list[str], n: int = 3, laenge: int = 220) -> list[str]:
    """Bis zu n Textausschnitte, die ein Suchwort enthalten (Kontext ums Treffer-Wort)."""
    if not text:
        return []
    low = text.lower()
    aus: list[str] = []
    benutzt: list[int] = []
    for k in (schluessel or []):
        start = 0
        while len(aus) < n:
            i = low.find(k, start)
            if i < 0:
                break
            if all(abs(i - b) > laenge for b in benutzt):   # Treffer nicht doppelt zeigen
                a = max(0, i - laenge // 3)
                stueck = " ".join(text[a:a + laenge].split())
                aus.append(("…" if a > 0 else "") + stueck + "…")
                benutzt.append(i)
            start = i + len(k)
        if len(aus) >= n:
            break
    return aus


def crawle(ziele, fokus: str, fetch, max_seiten: int = 25, max_tiefe: int = 2,
           arbeiter: int = 1, breit: bool = False, on_fortschritt=None, stop=None) -> dict:
    """Von den Start-URLs ausgehend crawlen, Links folgen, Funde sammeln. Gibt ein Dossier zurück.

    arbeiter: so viele Seiten je Ebene PARALLEL holen (mehrere Crawler, keine echten Fenster).
    breit:    tiefer Modus - auch verwandten/fremden Links folgen ("alles finden").
    on_fortschritt(ereignis) erlaubt Live-Mitschauen: {"typ":"ebene"/"besuch"/"fund", ...}.
    stop() -> True bricht sauber ab (keine neuen Seiten mehr; das Dossier enthaelt, was schon da ist).
    Gecrawlt wird Ebene für Ebene (BFS); jede Ebene wird mit 'arbeiter' Threads parallel geholt."""
    from concurrent.futures import ThreadPoolExecutor

    def melde(ereignis):
        if on_fortschritt:
            try:
                on_fortschritt(ereignis)
            except Exception:  # noqa: BLE001
                pass

    schluessel = _schluessel(fokus)
    arbeiter = max(1, min(32, int(arbeiter)))
    max_seiten = max(1, int(max_seiten))
    ebene = list(dict.fromkeys(_sauber(u) for u in (ziele or []) if _sauber(u).startswith(("http://", "https://"))))
    start = list(ebene)
    besucht: list[str] = []
    besucht_set: set[str] = set()
    funde: list[dict] = []
    tiefe = 0

    def gestoppt() -> bool:
        try:
            return bool(stop and stop())
        except Exception:  # noqa: BLE001
            return False

    def arbeite(url):
        """In einem Worker-Thread: Seite holen + auswerten. Gibt (fund_oder_None, links) zurück."""
        if gestoppt():
            return None, []
        try:
            seite = fetch(url)
        except Exception:  # noqa: BLE001 - eine kaputte Seite darf den Crawl nicht stoppen
            return None, []
        if not seite:
            return None, []
        text = str(seite.get("text") or "")
        titel = str(seite.get("titel") or "").strip() or url
        snaps = snippets(text, schluessel)
        fund = {"url": url, "titel": titel, "snippets": snaps} if (snaps or not schluessel) else None
        links = links_finden(str(seite.get("html") or ""), url, schluessel, breit) if tiefe < max_tiefe else []
        return fund, links

    while ebene and len(besucht) < max_seiten and tiefe <= max_tiefe and not gestoppt():
        rest = max_seiten - len(besucht)
        jetzt = [u for u in ebene if u not in besucht_set][:rest]
        for u in jetzt:
            besucht_set.add(u)
        if not jetzt:
            break
        melde({"typ": "ebene", "tiefe": tiefe, "anzahl": len(jetzt)})
        naechste: list[str] = []
        with ThreadPoolExecutor(max_workers=min(arbeiter, len(jetzt))) as ex:
            ergebnisse = list(ex.map(arbeite, jetzt))   # Reihenfolge wie 'jetzt'
        for url, (fund, links) in zip(jetzt, ergebnisse):
            besucht.append(url)
            melde({"typ": "besuch", "url": url, "tiefe": tiefe})
            if fund is not None:
                funde.append(fund)
                melde({"typ": "fund", "url": url, "titel": fund["titel"], "treffer": len(fund["snippets"]),
                       "snippets": list(fund["snippets"][:3])})
            naechste.extend(links)
        ebene = list(dict.fromkeys(naechste))
        tiefe += 1
    return {"ziele": start, "fokus": fokus, "besucht": besucht, "funde": funde, "anzahl": len(funde),
            "breit": bool(breit), "arbeiter": arbeiter, "gestoppt": gestoppt()}


def dossier_text(dossier: dict) -> str:
    """Das Dossier als lesbarer Markdown-Text."""
    zeilen = [f"# Dossier: {dossier.get('fokus') or '(ohne Fokus)'}",
              "",
              f"Ziele: {', '.join(dossier.get('ziele') or []) or '-'}",
              f"Besuchte Seiten: {len(dossier.get('besucht') or [])}  ·  Funde: {dossier.get('anzahl', 0)}",
              ""]
    for f in dossier.get("funde") or []:
        zeilen.append(f"## {f.get('titel')}")
        zeilen.append(f"<{f.get('url')}>")
        for s in f.get("snippets") or []:
            zeilen.append(f"- {s}")
        zeilen.append("")
    if not dossier.get("funde"):
        zeilen.append("_Keine passenden Treffer gefunden._")
    return "\n".join(zeilen).strip() + "\n"
