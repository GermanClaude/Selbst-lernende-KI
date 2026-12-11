"""Werkzeug: Web-Crawler (Roadmap L) - Ziele durchsuchen, Links folgen, Infos zu einem Dossier filtern."""
from __future__ import annotations

import re
import time

from ..permissions import Risk
from .base import Tool, ToolContext


def _suche_urls(requests, soupmod, begriff: str, n: int = 4) -> list[str]:
    from .web import _HEADERS
    try:
        resp = requests.post("https://lite.duckduckgo.com/lite/", data={"q": begriff},
                             headers=_HEADERS, timeout=20)
        resp.raise_for_status()
        soup = soupmod(resp.text, "html.parser")
        urls = []
        for a in soup.select("a.result-link")[:n]:
            h = str(a.get("href", ""))
            if h.startswith(("http://", "https://")):
                urls.append(h)
        return urls
    except Exception:  # noqa: BLE001
        return []


class WebCrawlerTool(Tool):
    name = "web_crawler"
    description = (
        "Durchsucht ein ODER mehrere Ziele (vollstaendige URLs oder Suchbegriffe) zu einem Fokus, folgt "
        "Links (mit mehreren parallelen Crawlern) und filtert die relevanten Infos zu einem DOSSIER (im "
        "Arbeitsordner). modus='normal' bleibt beim Thema/Startseiten; modus='tief' folgt auch verwandten/"
        "fremden Links viel tiefer - fuer oeffentlich erreichbare, aber tief verschachtelte Seiten (NICHT "
        "Login-geschuetzt). anzahl = wie viele Crawler parallel (Standard: normal 3 / tief 8). "
        "tor=true erlaubt zusaetzlich das Abrufen AUSDRUECKLICH angegebener .onion-Adressen ueber Tor "
        "(fuer legale Dark-Web-Quellen; braucht laufendes Tor am PC). WICHTIG/SICHER: Nova ruft dabei NUR die "
        ".onion-Adressen ab, die du selbst angibst, und folgt .onion-Links NIE von selbst - so landet sie nicht "
        "unkontrolliert auf illegalen Seiten. ziele/fokus durch Komma oder Zeilen getrennt."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "ziele": {"type": "string", "description": "URLs oder Suchbegriffe, durch Komma/Zeilen getrennt"},
            "fokus": {"type": "string", "description": "Wonach soll gesucht/gefiltert werden?"},
            "modus": {"type": "string", "description": "normal | tief (tief = verwandte Links, viel tiefer)"},
            "anzahl": {"type": "integer", "description": "Wie viele Crawler parallel (1-30)"},
            "max_seiten": {"type": "integer", "description": "Hoechstzahl besuchter Seiten"},
            "tor": {"type": "boolean",
                    "description": "Nur fuer ausdruecklich angegebene .onion-Ziele (legale Dark-Web-Quellen) "
                                   "ueber Tor. Braucht laufendes Tor. Nova folgt .onion-Links NIE von selbst."},
        },
        "required": ["ziele"],
    }

    def run(self, ctx: ToolContext, ziele: str = "", fokus: str = "", modus: str = "normal",
            anzahl: int = 0, max_seiten: int = 0, tor: bool = False) -> str:
        ctx.permissions.require(Risk.SAFE, f"Web-Crawler: {(fokus or ziele)[:80]}")
        if tor:
            from .. import webcrawler
            roh = ziele if isinstance(ziele, str) else "\n".join(ziele or [])
            onions = [z.strip() for z in re.split(r"[,\n]+", roh) if webcrawler.ist_onion(z.strip())]
            if onions:
                # Eine .onion-Seite abrufen nur mit dem Ja deines Menschen - er sieht genau, welche Adresse(n).
                ctx.permissions.require(Risk.MODERATE, "Dark-Web: ueber Tor abrufen: " + ", ".join(onions[:6])
                                        + (" ..." if len(onions) > 6 else ""))
        # Live-Mitschauen im Reiter "Webcrawler" (falls die App laeuft): jede besuchte Seite, jeder Fund.
        # Der Stopp-Knopf im Reiter haelt auch einen Crawl aus dem Chat an (beobachter.stop).
        live = ctx.extra.get("webcrawler_live")
        try:
            beobachter = live() if callable(live) else None
        except Exception:  # noqa: BLE001 - ohne Live-Ansicht crawlt es sich genauso
            beobachter = None
        try:
            ergebnis = crawl_ausfuehren(ziele, fokus, modus=modus, anzahl=anzahl, max_seiten=max_seiten, tor=tor,
                                        workspace_root=getattr(ctx.permissions, "workspace_root", None),
                                        on_fortschritt=beobachter, stop=getattr(beobachter, "stop", None))
        except Exception as exc:
            if beobachter:   # der Reiter soll nicht ewig "laeuft" zeigen
                beobachter({"typ": "ende", "fehler": f"Der Crawl ist abgebrochen: {exc}"})
            raise
        return ergebnis["text"]


def crawl_ausfuehren(ziele, fokus: str = "", *, modus: str = "normal", anzahl: int = 0, max_seiten: int = 0,
                     tor: bool = False, workspace_root=None, on_fortschritt=None, stop=None,
                     suche=None, holen=None) -> dict:
    """Ein kompletter Crawl wie im Werkzeug - auch fuer den Reiter "Webcrawler" (der ihn per Klick startet).

    on_fortschritt bekommt zusaetzlich {"typ": "start", ...} und am Ende {"typ": "ende", ...}.
    stop() -> True bricht ab. suche/holen nur fuer Tests (ersetzen Suchmaschine bzw. Seitenabruf).
    Rueckgabe: {"ok", "text" (Antwort fuers Modell), "md" (ganzes Dossier), "pfad", "dossier"}."""
    from .. import webcrawler

    def melde(ev):
        if on_fortschritt:
            try:
                on_fortschritt(ev)
            except Exception:  # noqa: BLE001 - Mitschauen darf den Crawl nie stoeren
                pass

    def fehler(text):
        melde({"typ": "ende", "fehler": text})
        return {"ok": False, "text": text, "md": "", "pfad": None, "dossier": None}

    try:
        import requests
    except ImportError:
        return fehler("Das Paket 'requests' fehlt. Installiere es mit: pip install requests")
    try:
        from bs4 import BeautifulSoup
    except ImportError:
        return fehler("Das Paket 'beautifulsoup4' fehlt. Installiere es mit: pip install beautifulsoup4")
    from .web import _get_checked

    roh = ziele if isinstance(ziele, str) else "\n".join(ziele or [])
    ziel_liste = [z.strip() for z in re.split(r"[,\n]+", roh) if z.strip()]
    if not ziel_liste:
        return fehler("Bitte mindestens ein Ziel angeben (eine URL oder einen Suchbegriff).")

    seeds: list[str] = []
    for z in ziel_liste:
        if z.startswith(("http://", "https://")):
            seeds.append(z)
        else:
            seeds += (suche(z) if suche else _suche_urls(requests, BeautifulSoup, z))
    seeds = list(dict.fromkeys(seeds))[:12]
    # .onion-Ziele (Dark-Web) nur, wenn ausdruecklich erlaubt (tor=true) - sonst uebergehen.
    onion = [s for s in seeds if webcrawler.ist_onion(s)]
    hinweis_onion = ""
    if onion and not tor:
        seeds = [s for s in seeds if not webcrawler.ist_onion(s)]
        hinweis_onion = (f"\n\nHinweis: {len(onion)} .onion-Ziel(e) uebergangen - fuer (legale) "
                         "Dark-Web-Quellen setze tor=true UND starte Tor auf dem PC.")
    if not seeds:
        return fehler("Keine Startseiten gefunden (Suche leer?). Gib eine vollstaendige URL an." + hinweis_onion)

    from .web import _HEADERS
    _TOR = {"http": "socks5h://127.0.0.1:9050", "https": "socks5h://127.0.0.1:9050"}

    def _aufbereiten(resp, url):
        resp.raise_for_status()
        if "html" not in (resp.headers.get("Content-Type", "").lower()):
            return None
        soup = BeautifulSoup(resp.text, "html.parser")
        for tag in soup(["script", "style", "nav", "footer", "header"]):
            tag.decompose()
        text = " ".join(soup.get_text(separator=" ").split())
        titel = soup.title.get_text(strip=True) if soup.title else url
        return {"html": resp.text, "titel": titel, "text": text}

    def fetch(url):
        if holen is not None:
            return holen(url)
        try:
            if webcrawler.ist_onion(url):
                if not tor:
                    return None   # Dark-Web nur mit ausdruecklicher Freigabe
                return _aufbereiten(requests.get(url, headers=_HEADERS, timeout=35, proxies=_TOR), url)
            resp = _get_checked(requests, url)   # Clearnet: SSRF-/Sicherheitspruefung
            if isinstance(resp, str):            # Sicherheits-/SSRF-Ablehnung
                return None
            return _aufbereiten(resp, url)
        except Exception:  # noqa: BLE001 - Netz / Tor nicht da / pysocks fehlt
            return None

    tief = str(modus or "").strip().lower() in ("tief", "deep", "deepweb", "beide")
    arbeiter = max(1, min(30, int(anzahl))) if anzahl else (8 if tief else 3)
    seiten = max(1, min(200, int(max_seiten))) if max_seiten else (80 if tief else 20)
    melde({"typ": "start", "ziele": seeds, "fokus": fokus, "modus": "tief" if tief else "normal",
           "arbeiter": arbeiter, "max_seiten": seiten})
    dossier = webcrawler.crawle(seeds, fokus, fetch, max_seiten=seiten, max_tiefe=(6 if tief else 2),
                                arbeiter=arbeiter, breit=tief, on_fortschritt=melde, stop=stop)
    md = webcrawler.dossier_text(dossier)
    pfad = None
    try:
        if workspace_root:
            from pathlib import Path
            p = Path(workspace_root) / f"dossier_{time.strftime('%Y%m%d-%H%M%S')}.md"
            p.write_text(md, encoding="utf-8")
            pfad = p.name
    except OSError:
        pass
    art = ('tief' if tief else 'normal') + (' + Tor/.onion' if (tor and onion) else '')
    kopf = (f"Dossier ({art}, {arbeiter} parallele Crawler): "
            f"{dossier['anzahl']} Fund(e) aus {len(dossier['besucht'])} besuchten Seiten."
            + (" Vorzeitig gestoppt." if dossier.get("gestoppt") else "")
            + (f" Gespeichert als {pfad} im Arbeitsordner." if pfad else ""))
    if tor and onion:
        kopf += ("\n(Dark-Web: nur die angegebenen .onion-Adressen abgerufen, .onion-Links werden nie "
                 "verfolgt. Keine Funde? Pruefe: laeuft Tor auf Port 9050, und ist 'requests[socks]'/"
                 "pysocks installiert?)")
    melde({"typ": "ende", "anzahl": dossier["anzahl"], "besucht": len(dossier["besucht"]), "pfad": pfad,
           "gestoppt": bool(dossier.get("gestoppt")), "md": md})
    return {"ok": True, "text": kopf + hinweis_onion + "\n\n" + md[:3500], "md": md, "pfad": pfad,
            "dossier": dossier}


class OnionSucheTool(Tool):
    name = "onion_suche"
    liefert_fremdinhalt = True      # Treffer sind fremde Angaben (Schutzschild)
    description = (
        "Findet LEGALE Dark-Web-Quellen (.onion) zu einem Thema ueber den offenen Index ahmia.fi - ueber das "
        "normale Internet, ohne Tor; es wird dabei KEINE .onion-Seite abgerufen, nur Titel/Kurztext/Adresse "
        "gelistet. Ahmia filtert Missbrauchs-Inhalte heraus. Zum Abrufen einer Seite danach web_crawler mit "
        "tor=true und genau der Adresse, die dein Mensch auswaehlt (er wird gefragt). begriff = Suchbegriff."
    )
    input_schema = {
        "type": "object",
        "properties": {"begriff": {"type": "string", "description": "Wonach suchen (z.B. 'Nachrichten', 'Bibliothek')"}},
        "required": ["begriff"],
    }

    def run(self, ctx: ToolContext, begriff: str = "") -> str:
        from .. import onion_index

        ctx.permissions.require(Risk.SAFE, f".onion-Index durchsuchen: {begriff[:80]}")
        try:
            import requests
        except ImportError:
            return "Das Paket 'requests' fehlt. Installiere es mit: pip install requests"
        from .web import _get_checked

        def holen(url: str) -> str:
            resp = _get_checked(requests, url)       # Clearnet + SSRF-Pruefung wie web_abrufen
            if isinstance(resp, str):
                raise onion_index.OnionIndexFehler(resp)
            resp.raise_for_status()
            return resp.text

        try:
            treffer = onion_index.suchen(begriff, holen)
        except onion_index.OnionIndexFehler as exc:
            return str(exc)
        return onion_index.bericht(begriff, treffer)


def register(registry) -> None:
    registry.register(WebCrawlerTool())
    registry.register(OnionSucheTool())
