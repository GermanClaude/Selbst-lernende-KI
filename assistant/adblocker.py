"""PC-weiter Adblocker ueber die hosts-Datei.

Bekannte Werbe-/Tracker-Domains werden auf 0.0.0.0 umgeleitet - das wirkt fuer das GANZE System
(jedes Programm, nicht nur der Browser), ohne Zusatzsoftware. Umkehrbar: Nova schreibt ihre Eintraege
in einen klar markierten Block und ruehrt den Rest der hosts-Datei nie an; "aus" entfernt genau diesen
Block wieder. Vor der ersten Aenderung wird eine Sicherung (hosts.nova-bak) angelegt.

GRENZEN (ehrlich): braucht Administratorrechte; blockt keine Werbung, die von derselben Domain wie der
Inhalt kommt (z.B. YouTube/Facebook); DNS-over-HTTPS im Browser kann die hosts-Datei umgehen.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

_MARK_START = "# === Nova-Adblocker AN (nicht von Hand bearbeiten) ==="
_MARK_END = "# === Nova-Adblocker ENDE ==="
_DOMAIN = re.compile(r"^(?!-)[A-Za-z0-9-]{1,63}(?<!-)(\.(?!-)[A-Za-z0-9-]{1,63}(?<!-))+$")
_MAX_DOMAINS = 150_000   # Schutz vor einer riesigen hosts-Datei (macht die Namensaufloesung langsam)

# Kleine, sofort nutzbare Standard-Liste bekannter Werbe-/Tracker-Domains (funktioniert ohne Download).
STANDARD_DOMAINS = (
    "doubleclick.net", "googlesyndication.com", "googleadservices.com", "google-analytics.com",
    "googletagmanager.com", "googletagservices.com", "adservice.google.com", "pagead2.googlesyndication.com",
    "ads.yahoo.com", "adserver.yahoo.com", "ads.youtube.com", "static.ads-twitter.com", "ads-api.twitter.com",
    "ads.facebook.com", "an.facebook.com", "pixel.facebook.com", "analytics.facebook.com",
    "ads.tiktok.com", "analytics.tiktok.com", "business-api.tiktok.com", "scorecardresearch.com",
    "adnxs.com", "adsrvr.org", "criteo.com", "criteo.net", "taboola.com", "outbrain.com",
    "amazon-adsystem.com", "advertising.com", "rubiconproject.com", "pubmatic.com", "openx.net",
    "casalemedia.com", "moatads.com", "bidswitch.net", "smartadserver.com", "zedo.com",
    "adcolony.com", "applovin.com", "unityads.unity3d.com", "chartboost.com", "flurry.com",
    "bluekai.com", "demdex.net", "everesttech.net", "serving-sys.com", "2mdn.net", "adform.net",
    "quantserve.com", "mathtag.com", "yieldmo.com", "sharethrough.com", "mopub.com",
)


# Heuristik fuer das Urteil je Domain (nur ein Hinweis, kein sicheres Wissen).
# Ganze Namensteile (Labels), die auf Werbung bzw. Tracking deuten ...
_WERBE_LABELS = {"ad", "ads", "adv", "adserver", "adservice", "adsystem", "ad-delivery", "banner",
                 "popunder", "sponsor", "promoted"}
_TRACK_LABELS = {"track", "tracker", "tracking", "analytics", "telemetry", "metrics", "stats",
                 "beacon", "pixel", "collector", "logging"}
# ... und eindeutige Wortbestandteile, die auch mitten im Namen zaehlen.
_WERBE_WORTE = ("adserver", "adservice", "adsystem", "doubleclick", "pagead", "popunder", "adnxs", "adroll")
_TRACK_WORTE = ("analytics", "telemetry", "tracker", "tracking", "scorecard", "quantserve", "clarity")


def urteil(domain: str) -> dict:
    """Heuristisches Urteil zu einer Domain: 'werbung', 'tracker' oder 'unbekannt' (nur ein Hinweis,
    kein sicheres Wissen). -> {domain, kategorie, grund}."""
    dom = str(domain or "").strip().lower().rstrip(".")
    if dom.startswith(("http://", "https://")):
        dom = dom.split("://", 1)[1]
    dom = dom.split("/", 1)[0].split(":", 1)[0]
    if not dom or not _DOMAIN.match(dom):
        return {"domain": dom, "kategorie": "ungueltig", "grund": "keine gueltige Domain"}
    for bekannt in STANDARD_DOMAINS:
        if dom == bekannt or dom.endswith("." + bekannt):
            return {"domain": dom, "kategorie": "werbung",
                    "grund": f"steht auf der bekannten Werbe-/Tracker-Liste ({bekannt})"}
    labels = set(dom.split("."))
    if labels & _WERBE_LABELS or any(w in dom for w in _WERBE_WORTE):
        return {"domain": dom, "kategorie": "werbung",
                "grund": "Name deutet auf Werbung (z.B. 'ads', 'adserver', 'doubleclick')"}
    if labels & _TRACK_LABELS or any(w in dom for w in _TRACK_WORTE):
        return {"domain": dom, "kategorie": "tracker",
                "grund": "Name deutet auf Tracking/Statistik (z.B. 'analytics', 'telemetry', 'pixel')"}
    return {"domain": dom, "kategorie": "unbekannt",
            "grund": "kein eindeutiges Werbe-/Tracking-Merkmal im Namen - sieht nach normalem Inhalt aus"}


def urteil_text(domain: str) -> str:
    u = urteil(domain)
    if u["kategorie"] == "ungueltig":
        return f"'{domain}' ist keine gueltige Domain."
    kopf = {"werbung": "Wahrscheinlich WERBUNG", "tracker": "Wahrscheinlich TRACKING/Statistik",
            "unbekannt": "Unauffaellig"}.get(u["kategorie"], u["kategorie"])
    return (f"{u['domain']}: {kopf} - {u['grund']}. (Heuristik, kein sicheres Urteil. Mit 'erlauben' "
            "durchlassen bzw. 'sperren' wieder von der Erlaubnisliste nehmen.)")


def _erlaubt_pfad(root) -> Path:
    return Path(root) / "data" / "adblocker_erlaubt.json"


def erlaubt_laden(root) -> list[str]:
    """Die Erlaubnisliste (Domains, die nie geblockt werden - "echte Angebote durchlassen")."""
    try:
        d = json.loads(_erlaubt_pfad(root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return _gueltige_domains(d) if isinstance(d, list) else []


def erlaubt_setzen(root, domain: str, an: bool = True) -> list[str]:
    """Eine Domain auf die Erlaubnisliste setzen (an=True) oder entfernen (an=False). Gibt die Liste zurueck."""
    liste = erlaubt_laden(root)
    dom = str(domain or "").strip().lower().rstrip(".")
    if an and dom and dom not in liste:
        liste.append(dom)
    elif not an:
        liste = [x for x in liste if x != dom]
    p = _erlaubt_pfad(root)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(liste, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass
    return liste


def standard_hosts() -> Path:
    if sys.platform == "win32":
        return Path(r"C:\Windows\System32\drivers\etc\hosts")
    return Path("/etc/hosts")


def _gueltige_domains(domains) -> list[str]:
    """Nur echte Domains behalten (gegen Muell/Injection in die hosts-Datei), Duplikate raus, gekappt."""
    gesehen: set[str] = set()
    raus: list[str] = []
    for d in domains or ():
        d = str(d).strip().lower().rstrip(".")
        if d and d not in gesehen and len(d) <= 253 and _DOMAIN.match(d):
            gesehen.add(d)
            raus.append(d)
            if len(raus) >= _MAX_DOMAINS:
                break
    return raus


def _block(domains: list[str]) -> str:
    zeilen = [_MARK_START] + [f"0.0.0.0 {d}" for d in domains] + [_MARK_END]
    return "\n".join(zeilen) + "\n"


def _ohne_block(text: str) -> str:
    """Den Nova-Block aus dem hosts-Text entfernen (falls vorhanden), Rest unveraendert lassen."""
    muster = re.compile(re.escape(_MARK_START) + r".*?" + re.escape(_MARK_END) + r"\n?",
                        re.DOTALL)
    bereinigt = muster.sub("", text)
    return bereinigt.rstrip("\n") + "\n" if bereinigt.strip() else ""


def _zaehle(text: str) -> int:
    m = re.search(re.escape(_MARK_START) + r"(.*?)" + re.escape(_MARK_END), text, re.DOTALL)
    if not m:
        return 0
    return sum(1 for z in m.group(1).splitlines() if z.strip().startswith("0.0.0.0 "))


def status(hosts: Path) -> dict:
    try:
        text = Path(hosts).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return {"aktiv": False, "anzahl": 0, "lesbar": False}
    return {"aktiv": _MARK_START in text, "anzahl": _zaehle(text), "lesbar": True}


def _schreiben(hosts: Path, text: str) -> dict:
    try:
        Path(hosts).write_text(text, encoding="utf-8")
    except PermissionError:
        return {"ok": False, "error": "Der Adblocker braucht Administratorrechte, um die hosts-Datei zu "
                "aendern. Starte Nova als Administrator und versuch es noch einmal."}
    except OSError as exc:
        return {"ok": False, "error": f"Die hosts-Datei liess sich nicht schreiben: {exc}"}
    return {"ok": True}


def einschalten(hosts: Path, domains=None, erlaubt=None) -> dict:
    """Adblocker einschalten: den Nova-Block mit den (gesaeuberten) Domains in die hosts-Datei schreiben.
    erlaubt = Domains, die NIE geblockt werden (Erlaubnisliste - "echte Angebote durchlassen")."""
    hosts = Path(hosts)
    frei = set(_gueltige_domains(erlaubt or ()))
    liste = [d for d in _gueltige_domains(domains if domains is not None else STANDARD_DOMAINS) if d not in frei]
    if not liste:
        return {"ok": False, "error": "Keine gueltigen Domains zum Blocken (alles auf der Erlaubnisliste?)."}
    try:
        alt = hosts.read_text(encoding="utf-8", errors="replace") if hosts.exists() else ""
    except OSError as exc:
        return {"ok": False, "error": f"Die hosts-Datei liess sich nicht lesen: {exc}"}
    basis = _ohne_block(alt)                    # evtl. alten Nova-Block ersetzen, Rest behalten
    bak = hosts.with_name(hosts.name + ".nova-bak")
    if not bak.exists():                        # einmalig den Originalzustand sichern
        try:
            bak.write_text(basis, encoding="utf-8")
        except OSError:
            pass
    neu = (basis.rstrip("\n") + "\n\n" if basis.strip() else "") + _block(liste)
    r = _schreiben(hosts, neu)
    if not r["ok"]:
        return r
    return {"ok": True, "anzahl": len(liste)}


def ausschalten(hosts: Path) -> dict:
    """Adblocker ausschalten: nur den Nova-Block entfernen, den Rest der hosts-Datei unangetastet lassen."""
    hosts = Path(hosts)
    try:
        alt = hosts.read_text(encoding="utf-8", errors="replace") if hosts.exists() else ""
    except OSError as exc:
        return {"ok": False, "error": f"Die hosts-Datei liess sich nicht lesen: {exc}"}
    if _MARK_START not in alt:
        return {"ok": True, "anzahl": 0, "hinweis": "Der Adblocker war nicht aktiv."}
    r = _schreiben(hosts, _ohne_block(alt))
    return r if not r["ok"] else {"ok": True, "anzahl": 0}


def aktualisieren(hosts: Path, http=None, quelle: str | None = None, erlaubt=None) -> dict:
    """Eine groessere Blockliste aus einer bekannten Quelle holen (hosts-Format), saeubern und einschalten.
    Standardquelle deckt Werbung UND Betrug/Phishing/Malware ab. http(url)->bytes ist fuer Tests
    ersetzbar; erlaubt = Erlaubnisliste. Faellt bei Problemen auf die Standard-Liste zurueck."""
    url = quelle or ("https://raw.githubusercontent.com/StevenBlack/hosts/master/alternates/"
                     "fakenews-gambling/hosts")
    roh = ""
    try:
        if http is not None:
            roh = http(url)
        else:
            import urllib.request
            with urllib.request.urlopen(url, timeout=30) as r:
                roh = r.read()
        if isinstance(roh, bytes):
            roh = roh.decode("utf-8", "replace")
    except Exception:  # noqa: BLE001 - offline o.ae.: Standard-Liste nutzen
        return einschalten(hosts, STANDARD_DOMAINS, erlaubt) | {"quelle": "standard"}
    domains = []
    for zeile in roh.splitlines():
        z = zeile.split("#", 1)[0].strip()
        if not z:
            continue
        teile = z.split()
        if len(teile) >= 2 and teile[0] in ("0.0.0.0", "127.0.0.1"):
            domains.append(teile[1])
    if not domains:
        return einschalten(hosts, STANDARD_DOMAINS, erlaubt) | {"quelle": "standard"}
    return einschalten(hosts, domains, erlaubt) | {"quelle": url}
