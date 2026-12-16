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
# Unteradressen, die in grossen hosts-Listen oft fehlen (eine hosts-Datei kennt keine Platzhalter wie *.hotjar.com).
# Gemessen am 16.12.2026 mit der Testseite adblock.turtlecute.org: diese rutschten durch. Bewusst NICHT dabei:
# Dashboards/Karriereseiten/Karten-Dienste (app.bugsnag.com, app.getsentry.com, careers.hotjar.com,
# extmaps-api.yandex.net) und grs.hicloud.com (Huawei-Dienstvermittlung) - die zu sperren macht mehr kaputt als es nuetzt.
ERGAENZUNG_DOMAINS = (
    "gtm.mouseflow.com", "api.mouseflow.com", "tools.mouseflow.com", "cdn-test.mouseflow.com",
    "api.luckyorange.com", "realtime.luckyorange.com", "cdn.luckyorange.com", "w1.luckyorange.com",
    "identify.hotjar.com", "insights.hotjar.com", "surveys.hotjar.com",
    "freshmarketer.com", "claritybt.freshmarketer.com", "fwtracks.freshmarketer.com",
    "browser.sentry-cdn.com", "events.reddit.com", "log.byteoversea.com", "udcm.yahoo.com", "log.fc.yahoo.com",
    "appmetrica.yandex.ru", "metrika.yandex.ru", "offerwall.yandex.net", "click.oneplus.cn",
    "api-adservices.apple.com", "books-analytics-events.apple.com", "data.mistat.india.xiaomi.com",
    "data.mistat.rus.xiaomi.com", "metrics.data.hicloud.com", "metrics2.data.hicloud.com", "logservice.hicloud.com",
    "logservice1.hicloud.com", "logbak.hicloud.com", "samsung-com.112.2o7.net", "analytics-api.samsunghealthcn.com",
)
EINGEBAUT = STANDARD_DOMAINS + ERGAENZUNG_DOMAINS


# Heuristik fuer das Urteil je Domain (nur ein Hinweis, kein sicheres Wissen).
# Ganze Namensteile (Labels), die auf Werbung bzw. Tracking deuten ...
_WERBE_LABELS = {"ad", "ads", "adv", "adserver", "adservice", "adsystem", "ad-delivery", "banner",
                 "popunder", "sponsor", "promoted"}
_TRACK_LABELS = {"track", "tracker", "tracking", "analytics", "telemetry", "metrics", "stats",
                 "beacon", "pixel", "collector", "logging"}
# ... und eindeutige Wortbestandteile, die auch mitten im Namen zaehlen.
_WERBE_WORTE = ("adserver", "adservice", "adsystem", "doubleclick", "pagead", "popunder", "adnxs", "adroll")
_TRACK_WORTE = ("analytics", "telemetry", "tracker", "tracking", "scorecard", "quantserve", "clarity")


def _bekannte_listen() -> tuple[str, ...]:
    """Alle eingebauten Sperrlisten: Standard + Ergaenzung (hosts) und die deutsche Ergaenzung des
    Browser-Blockers - was Nova selbst sperrt, darf das Urteil nicht als harmlos beschreiben."""
    try:
        from .werbeblocker_browser import DEUTSCH_ERGAENZUNG   # spaet: werbeblocker_browser importiert dieses Modul
    except Exception:  # noqa: BLE001 - ohne die Ergaenzung urteilt die Heuristik trotzdem
        DEUTSCH_ERGAENZUNG = ()
    return tuple(EINGEBAUT) + tuple(DEUTSCH_ERGAENZUNG)


def urteil(domain: str) -> dict:
    """Heuristisches Urteil zu einer Domain: 'werbung', 'tracker' oder 'unbekannt' (nur ein Hinweis,
    kein sicheres Wissen). -> {domain, kategorie, grund}."""
    dom = str(domain or "").strip().lower().rstrip(".")
    if dom.startswith(("http://", "https://")):
        dom = dom.split("://", 1)[1]
    dom = dom.split("/", 1)[0].split(":", 1)[0]
    if not dom or not _DOMAIN.match(dom):
        return {"domain": dom, "kategorie": "ungueltig", "grund": "keine gueltige Domain"}
    for bekannt in _bekannte_listen():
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


def _gesperrt_pfad(root) -> Path:
    return Path(root) / "data" / "adblocker_gesperrt.json"


def gesperrt_laden(root) -> list[str]:
    """Die eigene Sperrliste: Domains, die du selbst geblockt haben willst (zusaetzlich zur Liste)."""
    try:
        d = json.loads(_gesperrt_pfad(root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return _gueltige_domains(d) if isinstance(d, list) else []


def gesperrt_setzen(root, domain: str, an: bool = True) -> list[str]:
    """Eine Domain auf die eigene Sperrliste setzen (an=True) oder davon nehmen. Gibt die Liste zurueck."""
    liste = gesperrt_laden(root)
    dom = str(domain or "").strip().lower().rstrip(".")
    if an and dom and dom not in liste and _gueltige_domains([dom]):
        liste.append(dom)
    elif not an:
        liste = [x for x in liste if x != dom]
    p = _gesperrt_pfad(root)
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


_DURCH = "# erlaubt: "   # Kommentarzeile im Block: stand auf der Liste, ist aber auf deiner Erlaubnisliste


def _block(domains: list[str], durchgelassen=()) -> str:
    zeilen = ([_MARK_START] + [f"0.0.0.0 {d}" for d in domains] + [_DURCH + d for d in durchgelassen]
              + [_MARK_END])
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


def einschalten(hosts: Path, domains=None, erlaubt=None, dazu=None) -> dict:
    """Adblocker einschalten: den Nova-Block mit den (gesaeuberten) Domains in die hosts-Datei schreiben.
    erlaubt = Domains, die NIE geblockt werden (Erlaubnisliste - "echte Angebote durchlassen"); sie bleiben
    als Kommentar im Block vermerkt, damit sie beim Entfernen von der Erlaubnisliste zurueckkommen.
    dazu = zusaetzlich zu blockende Domains (eigene Sperrliste)."""
    hosts = Path(hosts)
    frei = set(_gueltige_domains(erlaubt or ()))
    alle = _gueltige_domains(list(domains if domains is not None else EINGEBAUT) + list(dazu or ()))
    liste = [d for d in alle if d not in frei]
    durchgelassen = [d for d in alle if d in frei]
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
    neu = (basis.rstrip("\n") + "\n\n" if basis.strip() else "") + _block(liste, durchgelassen)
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


def aktualisieren(hosts: Path, http=None, quelle: str | None = None, erlaubt=None, dazu=None) -> dict:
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
        return einschalten(hosts, EINGEBAUT, erlaubt, dazu) | {"quelle": "standard"}
    domains = []
    for zeile in roh.splitlines():
        z = zeile.split("#", 1)[0].strip()
        if not z:
            continue
        teile = z.split()
        if len(teile) >= 2 and teile[0] in ("0.0.0.0", "127.0.0.1"):
            domains.append(teile[1])
    if not domains:
        return einschalten(hosts, EINGEBAUT, erlaubt, dazu) | {"quelle": "standard"}
    # Die eingebaute Liste kommt IMMER dazu - frueher ging sie beim Laden der grossen Liste verloren
    # (z.B. blieb business-api.tiktok.com offen, obwohl es in der Standard-Liste steht).
    return einschalten(hosts, list(EINGEBAUT) + domains, erlaubt, dazu) | {"quelle": url}


# -------------------------------------------------- Reiter "Adblocker": Stand, Domain-Check, Wirkt-es-Test --
# Ein paar sichere Kandidaten aus der Standard-Liste: loest einer davon NICHT auf 0.0.0.0 auf, greift der
# Block nicht (Nova nicht als Admin, DNS-over-HTTPS im Browser, eigener DNS-Dienst ...).
TEST_DOMAINS = ("doubleclick.net", "googleadservices.com", "adnxs.com")
_NULL_ADRESSEN = {"0.0.0.0", "::", "127.0.0.1", "::1"}


def _block_lesen(hosts: Path) -> tuple[set[str], set[str]] | None:
    """(geblockt, durchgelassen) aus Novas Block - None, wenn aus oder nicht lesbar."""
    try:
        text = Path(hosts).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    m = re.search(re.escape(_MARK_START) + r"(.*?)" + re.escape(_MARK_END), text, re.DOTALL)
    if not m:
        return None
    geblockt: set[str] = set()
    durch: set[str] = set()
    for zeile in m.group(1).splitlines():
        z = zeile.strip()
        if z.startswith(_DURCH):
            durch.add(z[len(_DURCH):].strip().lower())
            continue
        teile = z.split()
        if len(teile) >= 2 and teile[0] == "0.0.0.0":
            geblockt.add(teile[1].lower())
    return geblockt, durch


def block_domains(hosts: Path) -> set[str]:
    """Die Domains, die gerade in Novas Block stehen (leer, wenn aus oder nicht lesbar)."""
    b = _block_lesen(hosts)
    return b[0] if b else set()


def neu_anwenden(hosts: Path, erlaubt=None, dazu=None, weg=None) -> dict:
    """Den laufenden Block mit geaenderter Erlaubnis-/Sperrliste neu schreiben - OHNE die Liste zu tauschen
    (eine geladene grosse Liste bleibt gross). Was frueher wegen der Erlaubnisliste durchgelassen wurde, kommt
    zurueck, sobald es nicht mehr erlaubt ist. dazu = zusaetzlich blocken, weg = nicht mehr blocken."""
    b = _block_lesen(hosts)
    if b is None:
        return {"ok": True, "anzahl": 0, "hinweis": "Der Adblocker ist aus - das gilt beim naechsten Einschalten."}
    geblockt, durch = b
    weg_set = set(_gueltige_domains(weg or ()))
    domains = sorted((geblockt | durch | set(_gueltige_domains(dazu or ()))) - weg_set)
    if not domains:
        return ausschalten(hosts)
    return einschalten(hosts, domains, erlaubt)


def domain_info(hosts: Path, root, domain: str) -> dict:
    """Urteil zu einer Domain + ob sie gerade geblockt wird + ob sie auf Erlaubnis-/eigener Sperrliste steht."""
    u = urteil(domain)
    if u["kategorie"] == "ungueltig":
        return {**u, "geblockt": False, "erlaubt": False, "eigen": False}
    return {**u, "geblockt": u["domain"] in block_domains(hosts),
            "erlaubt": u["domain"] in (erlaubt_laden(root) if root else []),
            "eigen": u["domain"] in (gesperrt_laden(root) if root else [])}


def _aufloesen(domain: str, timeout: float = 3.0) -> list[str] | None:
    """IP-Adressen zu einer Domain (None = keine Antwort in der Zeit / nicht aufloesbar)."""
    import socket
    import threading

    ergebnis: dict = {}

    def arbeite():
        try:
            ergebnis["ips"] = sorted({a[4][0] for a in socket.getaddrinfo(domain, 443)})
        except OSError:
            ergebnis["ips"] = None

    t = threading.Thread(target=arbeite, name="adblock-test", daemon=True)
    t.start()
    t.join(timeout)
    return ergebnis.get("ips")


def test_kandidaten(hosts: Path, n: int = 3) -> tuple[str, ...]:
    """Welche Domains der Wirkt-es-Test fragt: nur solche, die gerade WIRKLICH im Block stehen (eine erlaubte
    doubleclick.net wuerde sonst faelschlich "wirkt nicht" melden). Ist der Blocker aus: die Standard-Kandidaten."""
    block = block_domains(hosts)
    if not block:
        return TEST_DOMAINS
    wahl = [d for d in TEST_DOMAINS if d in block]
    for d in sorted(block):
        if len(wahl) >= n:
            break
        if d not in wahl:
            wahl.append(d)
    return tuple(wahl[:n])


def wirkt_test(aufloesen=None, domains=TEST_DOMAINS) -> dict:
    """Prueft echt, ob bekannte Werbe-Domains auf dem PC ins Leere laufen. aufloesen(domain)->[IPs]|None ist
    fuer Tests ersetzbar. Ergebnis je Domain: 'geblockt' (0.0.0.0), 'offen' (echte Adresse) oder 'unklar'
    (keine Antwort - z.B. offline; das ist KEIN Beweis, dass der Blocker wirkt)."""
    fn = aufloesen or _aufloesen
    geprueft = []
    for d in domains:
        try:
            ips = fn(d)
        except Exception:  # noqa: BLE001
            ips = None
        if not ips:
            erg = "unklar"
        elif all(ip in _NULL_ADRESSEN for ip in ips):
            erg = "geblockt"
        else:
            erg = "offen"
        geprueft.append({"domain": d, "ergebnis": erg, "adressen": list(ips or [])[:3]})
    ergebnisse = {g["ergebnis"] for g in geprueft}
    wirkt = "ja" if ergebnisse == {"geblockt"} else ("nein" if "offen" in ergebnisse else "unklar")
    return {"wirkt": wirkt, "geprueft": geprueft}


# ===================================================================================== Live-Demo (Owner 15.12.2026)
# "Eine oeffentliche Beispielseite, bei der bekannt ist, dass viel Werbung kommt - und man sieht, wie Nova die
# Werbung aktiv blockt." Zwei Teile: (1) Nova fragt live bei bekannten Werbe-/Tracker-Adressen nach und zeigt
# Zeile fuer Zeile, welche ins Leere laufen; (2) feste, oeffentliche Testseiten zum Selbst-Ansehen.
DEMO_SEITEN = (
    # Frueher d3ward.github.io/toolz/adblock.html - das Projekt ist eingestellt (zeigt nur noch "archived").
    {"id": "test", "name": "Adblock-Test", "url": "https://adblock.turtlecute.org/",
     "was": "\u00d6ffentliche Testseite: pr\u00fcft rund 130 Werbe-, Tracker- und Analyse-Adressen und zeigt, wie "
            "viele davon blockiert werden. Die drei Felder oben (Cosmetic/Static/Dynamic) schafft nur eine "
            "Browser-Erweiterung, kein PC-weiter Blocker."},
    {"id": "voll", "name": "Seite voller Werbung", "url": "https://canyoublockit.com/extreme-test/",
     "was": "\u00d6ffentliche Testseite voller Werbebanner, Pop-ups und Video-Werbung \u2013 mit Blocker bleiben die "
            "Werbefl\u00e4chen leer."},
)
DEMO_DOMAINS = (
    "doubleclick.net", "googlesyndication.com", "googleadservices.com", "adservice.google.com", "adnxs.com",
    "amazon-adsystem.com", "criteo.com", "taboola.com", "outbrain.com", "pubmatic.com", "rubiconproject.com",
    "openx.net", "adform.net", "smartadserver.com", "media.net", "scorecardresearch.com", "google-analytics.com",
    "hotjar.com", "quantserve.com", "moatads.com",
)


def demo_seite(seite_id: str) -> dict | None:
    """Nur Seiten aus der festen Liste (nie eine beliebige Adresse)."""
    return next((s for s in DEMO_SEITEN if s["id"] == seite_id), None)


def demo_lauf(hosts: Path, melden, aufloesen=None, domains=DEMO_DOMAINS, pause: float = 0.12,
              schlafen=None) -> dict:
    """Fragt Adresse fuer Adresse nach (wie ein Browser beim Laden einer Werbeseite) und meldet jede Zeile LIVE:
    melden({"domain", "ergebnis": geblockt|offen|unklar, "nr", "gesamt", "art"}). -> Zusammenfassung."""
    import time as _time

    fn = aufloesen or _aufloesen
    warten = schlafen or _time.sleep
    zahlen = {"geblockt": 0, "offen": 0, "unklar": 0}
    for i, d in enumerate(domains, 1):
        try:
            ips = fn(d)
        except Exception:  # noqa: BLE001
            ips = None
        if not ips:
            erg = "unklar"
        elif all(ip in _NULL_ADRESSEN for ip in ips):
            erg = "geblockt"
        else:
            erg = "offen"
        zahlen[erg] += 1
        try:
            melden({"domain": d, "ergebnis": erg, "nr": i, "gesamt": len(domains), "art": urteil(d)["kategorie"]})
        except Exception:  # noqa: BLE001 - die Anzeige darf die Demo nie anhalten
            pass
        if pause:
            warten(pause)
    return {"gesamt": len(domains), **zahlen, "aktiv": status(hosts).get("aktiv", False)}
