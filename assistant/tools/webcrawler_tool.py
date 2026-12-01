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
        "passenden Links und filtert die relevanten Infos zu einem DOSSIER (wird im Arbeitsordner "
        "gespeichert). Nur oeffentlich erreichbare Seiten - KEIN Login/Deep-Web, KEIN Dark-Web. "
        "ziele: durch Komma/Zeilen getrennt. fokus: wonach gesucht werden soll. max_seiten begrenzt es."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "ziele": {"type": "string", "description": "URLs oder Suchbegriffe, durch Komma/Zeilen getrennt"},
            "fokus": {"type": "string", "description": "Wonach soll gesucht/gefiltert werden?"},
            "max_seiten": {"type": "integer", "description": "Hoechstzahl besuchter Seiten (Standard 20)"},
        },
        "required": ["ziele"],
    }

    def run(self, ctx: ToolContext, ziele: str = "", fokus: str = "", max_seiten: int = 20) -> str:
        from .. import webcrawler

        ctx.permissions.require(Risk.SAFE, f"Web-Crawler: {(fokus or ziele)[:80]}")
        try:
            import requests
        except ImportError:
            return "Das Paket 'requests' fehlt. Installiere es mit: pip install requests"
        try:
            from bs4 import BeautifulSoup
        except ImportError:
            return "Das Paket 'beautifulsoup4' fehlt. Installiere es mit: pip install beautifulsoup4"
        from .web import _get_checked

        roh = ziele if isinstance(ziele, str) else "\n".join(ziele or [])
        ziel_liste = [z.strip() for z in re.split(r"[,\n]+", roh) if z.strip()]
        if not ziel_liste:
            return "Bitte mindestens ein Ziel angeben (eine URL oder einen Suchbegriff)."

        seeds: list[str] = []
        for z in ziel_liste:
            if z.startswith(("http://", "https://")):
                seeds.append(z)
            else:
                seeds += _suche_urls(requests, BeautifulSoup, z)
        seeds = list(dict.fromkeys(seeds))[:12]
        if not seeds:
            return "Keine Startseiten gefunden (Suche leer?). Gib eine vollstaendige URL an."

        def fetch(url):
            try:
                resp = _get_checked(requests, url)
                if isinstance(resp, str):   # Sicherheits-/SSRF-Ablehnung
                    return None
                resp.raise_for_status()
                if "html" not in (resp.headers.get("Content-Type", "").lower()):
                    return None
                soup = BeautifulSoup(resp.text, "html.parser")
                for tag in soup(["script", "style", "nav", "footer", "header"]):
                    tag.decompose()
                text = " ".join(soup.get_text(separator=" ").split())
                titel = soup.title.get_text(strip=True) if soup.title else url
                return {"html": resp.text, "titel": titel, "text": text}
            except Exception:  # noqa: BLE001
                return None

        dossier = webcrawler.crawle(seeds, fokus, fetch,
                                    max_seiten=max(1, min(60, int(max_seiten or 20))), max_tiefe=2)
        md = webcrawler.dossier_text(dossier)
        pfad = None
        try:
            root = getattr(ctx.permissions, "workspace_root", None)
            if root:
                from pathlib import Path
                p = Path(root) / f"dossier_{time.strftime('%Y%m%d-%H%M%S')}.md"
                p.write_text(md, encoding="utf-8")
                pfad = p.name
        except OSError:
            pass
        kopf = (f"Dossier erstellt: {dossier['anzahl']} Fund(e) aus {len(dossier['besucht'])} besuchten Seiten."
                + (f" Gespeichert als {pfad} im Arbeitsordner." if pfad else ""))
        return kopf + "\n\n" + md[:3500]


def register(registry) -> None:
    registry.register(WebCrawlerTool())
