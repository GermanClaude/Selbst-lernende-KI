"""Web-Crawler (Roadmap L): Nova durchsucht ein oder mehrere Ziele, folgt passenden Links und filtert
die relevanten Infos zu einem „Dossier".

Rein öffentlich erreichbare Seiten (http/https). KEIN „Deep Web" hinter Logins/Formularen (das lässt
sich nicht auslesen) und KEIN Dark Web. Der eigentliche Netzzugriff ist über `fetch` austauschbar, damit
Tests ohne Netz laufen: fetch(url) -> {"html","titel","text"} oder None.
"""
from __future__ import annotations

import re
from urllib.parse import urljoin, urlparse

_HREF = re.compile(r'href=["\']([^"\']+)["\']', re.I)


def _schluessel(fokus: str) -> list[str]:
    """Aus dem Fokus die Suchwörter ziehen (klein, ab 3 Zeichen, max 8)."""
    return [w.lower() for w in re.findall(r"[^\W_]{3,}", fokus or "", re.UNICODE)][:8]


def _sauber(url: str) -> str:
    return (url or "").split("#", 1)[0].strip()


def links_finden(html: str, basis: str, schluessel: list[str]) -> list[str]:
    """http(s)-Links aus der Seite, auf der gleichen Domain ODER passend zum Fokus; dedupliziert."""
    basis_host = urlparse(basis).netloc.lower()
    gesehen: set[str] = set()
    out: list[str] = []
    for roh in _HREF.findall(html or ""):
        u = _sauber(urljoin(basis, roh))
        p = urlparse(u)
        if p.scheme not in ("http", "https") or not p.netloc:
            continue
        passend = (p.netloc.lower() == basis_host) or (not schluessel) or any(k in u.lower() for k in schluessel)
        if passend and u not in gesehen:
            gesehen.add(u)
            out.append(u)
        if len(out) >= 60:
            break
    return out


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


def crawle(ziele, fokus: str, fetch, max_seiten: int = 25, max_tiefe: int = 2, on_fortschritt=None) -> dict:
    """Von den Start-URLs ausgehend crawlen, passende Links folgen, Funde sammeln. Gibt ein Dossier zurück.
    on_fortschritt(ereignis) erlaubt Live-Mitschauen: {"typ":"besuch"/"fund", "url", ...}."""
    schluessel = _schluessel(fokus)
    start = [_sauber(u) for u in (ziele or []) if _sauber(u).startswith(("http://", "https://"))]
    queue: list[tuple[str, int]] = [(u, 0) for u in start]
    geplant = set(start)
    besucht: list[str] = []
    funde: list[dict] = []
    while queue and len(besucht) < max(1, int(max_seiten)):
        url, tiefe = queue.pop(0)
        besucht.append(url)
        if on_fortschritt:
            try:
                on_fortschritt({"typ": "besuch", "url": url, "tiefe": tiefe})
            except Exception:  # noqa: BLE001
                pass
        try:
            seite = fetch(url)
        except Exception:  # noqa: BLE001 - eine kaputte Seite darf den Crawl nicht stoppen
            seite = None
        if not seite:
            continue
        text = str(seite.get("text") or "")
        titel = str(seite.get("titel") or "").strip() or url
        snaps = snippets(text, schluessel)
        if snaps or not schluessel:
            funde.append({"url": url, "titel": titel, "snippets": snaps})
            if on_fortschritt:
                try:
                    on_fortschritt({"typ": "fund", "url": url, "titel": titel, "treffer": len(snaps)})
                except Exception:  # noqa: BLE001
                    pass
        if tiefe < max_tiefe:
            for link in links_finden(str(seite.get("html") or ""), url, schluessel):
                if link not in geplant:
                    geplant.add(link)
                    queue.append((link, tiefe + 1))
    return {"ziele": start, "fokus": fokus, "besucht": besucht, "funde": funde, "anzahl": len(funde)}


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
