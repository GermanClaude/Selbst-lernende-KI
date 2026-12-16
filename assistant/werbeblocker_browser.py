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

Einrichten (einmal, macht der Mensch selbst - Nova klickt nie in deinem Browser): edge://extensions -> Entwicklermodus
-> "Entpackt laden" -> den Ordner data/nova-werbeblocker waehlen. Nova schreibt die Liste dort neu, wenn sich der
Adblocker aendert; der Browser uebernimmt sie beim naechsten Start (oder "Neu laden" in edge://extensions).
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from . import adblocker as A

ORDNER = "nova-werbeblocker"
VERSION = "1.0.0"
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


def manifest(mit_symbol: bool = True) -> dict:
    m = {
        "manifest_version": 3,
        "name": "Nova-Werbeblocker",
        "version": VERSION,
        "description": "Blockt Werbung und Tracker mit der Liste von Nova. Liest nichts mit, schickt nichts weg.",
        "permissions": ["declarativeNetRequest"],
        "declarative_net_request": {"rule_resources": [{"id": "nova", "enabled": True, "path": "regeln.json"}]},
        "content_scripts": [{"matches": ["<all_urls>"], "css": ["flaechen.css"], "all_frames": True,
                             "run_at": "document_start"}],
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
    except OSError as exc:
        return {"ok": False, "error": f"Der Ordner liess sich nicht schreiben ({exc})."}
    return {"ok": True, "ordner": str(ziel), "anzahl": len(domains)}


def vorhanden(root) -> bool:
    return (ordner_fuer(root) / "manifest.json").is_file()
