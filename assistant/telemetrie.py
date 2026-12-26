"""Opt-in Nutzer-Uebersicht & Sperren - STANDARD AUS, nie ohne ausdrueckliche Zustimmung.

Wenn (und nur wenn) der Nutzer in der App zustimmt, schickt Nova ab und zu ein paar Eckdaten an den
Entwickler (ueber dasselbe Feedback-Skript wie Bewertungen): Geraete-Kennung, der selbst gewaehlte Name,
die Stufe (gratis/premium), die Nutzungszeit, Version/Betriebssystem und - fuer die manuelle Pruefung durch
den Entwickler - etwaige Sicherheits-Markierungen (z. B. abgelehnte, moeglicherweise illegale Versuche).
KEINE E-Mail, ausser der Nutzer gibt sie selbst an. Jederzeit widerrufbar (dann wird nichts mehr gesendet).

Unabhaengig davon (auch ohne Zustimmung, als Missbrauchsschutz): Nova kann eine SIGNIERTE Sperrliste
abrufen und sich selbst sperren, wenn der Entwickler dieses Geraet gesperrt hat - auch bei Gratis-Nutzern.
Die Liste ist mit dem privaten Entwickler-Schluessel unterschrieben; eine gefaelschte wird ignoriert.
Das Sperren entscheidet IMMER der Entwickler von Hand - hier passiert nichts automatisch.
"""
from __future__ import annotations

import base64
import json
import logging
import os
import re
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable

from . import __version__

logger = logging.getLogger(__name__)

PFAD = "data/telemetrie.json"          # Zustimmung + Name + letzter Ping (lokal, GESPERRT)
PING_ABSTAND_MIN = 180                 # hoechstens alle 3 Stunden etwas senden
_MAX_FLAGS = 50


def _pfad(root) -> Path:
    return Path(root) / "data" / "telemetrie.json"


def _laden(root) -> dict:
    try:
        d = json.loads(_pfad(root).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _speichern(root, d: dict) -> None:
    p = _pfad(root)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(p)
    except OSError:
        logger.debug("Telemetrie: speichern ging nicht", exc_info=True)


def aktiv(root) -> bool:
    return _laden(root).get("an") is True


def gefragt(root) -> bool:
    """Wurde die Einwilligung beim ersten Start schon abgefragt? (Dann nicht noch einmal fragen.)"""
    return _laden(root).get("gefragt") is True


def gefragt_merken(root) -> None:
    d = _laden(root)
    d["gefragt"] = True
    _speichern(root, d)


def status(root) -> dict:
    d = _laden(root)
    return {"an": d.get("an") is True, "name": d.get("name", ""), "kontakt": d.get("kontakt", ""),
            "zugestimmt_am": d.get("zugestimmt_am", ""), "letzter_ping": d.get("letzter_ping", "")}


def setzen(root, *, an: bool | None = None, name: str | None = None, kontakt: str | None = None) -> dict:
    """Zustimmung setzen/aendern. an=True = erlauben (mit Zeitstempel), an=False = widerrufen."""
    d = _laden(root)
    if an is not None:
        d["an"] = bool(an)
        if an:
            d["zugestimmt_am"] = time.strftime("%Y-%m-%d %H:%M")
        else:
            d["zugestimmt_am"] = ""
    if name is not None:
        d["name"] = " ".join(str(name).split())[:40]
    if kontakt is not None:
        d["kontakt"] = " ".join(str(kontakt).split())[:120]
    _speichern(root, d)
    return status(root)


def flagge(root, grund: str) -> None:
    """Eine Sicherheits-Markierung lokal vormerken (z. B. ein abgelehnter, moeglicherweise illegaler
    Versuch). Wird beim naechsten Ping NUR mitgesendet, wenn der Nutzer zugestimmt hat - sonst bleibt sie
    lokal und dient nur der spaeteren Einordnung. Der Entwickler entscheidet von Hand."""
    grund = " ".join(str(grund or "").split())[:80]
    if not grund:
        return
    d = _laden(root)
    flags = [f for f in (d.get("flags") or []) if isinstance(f, dict)]
    flags.append({"grund": grund, "zeit": time.strftime("%Y-%m-%d %H:%M")})
    d["flags"] = flags[-_MAX_FLAGS:]
    _speichern(root, d)


def bald_melden(root) -> None:
    """Die naechste Hintergrund-Pruefung (alle 10 Minuten) schickt die Eckdaten gleich, statt bis zu 3 Stunden zu
    warten - z.B. nach einem neuen Benutzernamen, damit der Entwickler ihn bald in der Uebersicht sieht."""
    d = _laden(root)
    weg = [d.pop(k, None) for k in ("letzter_ping_ts", "pflicht_letzter_ts")]
    if any(w is not None for w in weg):
        _speichern(root, d)


def ping_faellig(root, *, jetzt: float | None = None, abstand_min: int = PING_ABSTAND_MIN) -> bool:
    if not aktiv(root):
        return False
    letzter = _laden(root).get("letzter_ping_ts")
    if not isinstance(letzter, (int, float)):
        return True
    return (jetzt or time.time()) - letzter >= abstand_min * 60


def _nutzlast(root, config) -> dict:
    from . import geraet
    from . import premium
    from . import feedback

    d = _laden(root)
    try:
        stufe = premium.stufe(root) or "gratis"
    except Exception:  # noqa: BLE001
        stufe = "gratis"
    try:
        minuten = int(feedback.nutzung_sekunden(root) // 60)
    except Exception:  # noqa: BLE001
        minuten = 0
    rezensiert = bool(feedback._lade_stand(root).get("letzte_rezension")) if hasattr(feedback, "_lade_stand") else False
    # Minimal + anonym. Zusaetzlich (abschaltbar) der SPITZNAME, mit dem der Nutzer angesprochen werden will
    # (Profil "So soll sie mich nennen", z. B. "Chef") - nur das, kein echter Name, keine IP. Mit /mitteilen
    # name aus unterdrueckbar; dann zeigt der Entwickler stattdessen "User<Nummer>".
    return {
        "app": "Nova",
        "aktion": "telemetrie",
        "kennung": premium.kennung(root),
        "geraet": geraet.geraet_id(root),
        "benutzername": _benutzername(root),
        "name": spitzname(root) if not d.get("name_aus") else "",
        "stufe": stufe,
        "nutzung_min": minuten,
        "rezensiert": rezensiert,
        "version": __version__,
        "os": _system(),
        "hardware": _hardware(root),
        "flags": [f.get("grund", "") for f in (d.get("flags") or []) if isinstance(f, dict)][-20:],
    }


def _benutzername(root) -> str:
    """Der beim Erststart gewaehlte, global eindeutige Benutzername (Pseudonym) - leer, solange keiner
    gesetzt ist. Verschluesselt wie der Rest der Nutzlast; lesbar nur fuer den Entwickler (Codegenerator)."""
    try:
        from . import benutzername

        return benutzername.lesen(root)
    except Exception:  # noqa: BLE001
        return ""


def spitzname(root) -> str:
    """Der Anrede-Name aus dem Profil ('So soll sie mich nennen'), z. B. 'Chef'. Leer, wenn nicht gesetzt."""
    try:
        from . import profil

        return " ".join(str(profil.load_about(root).get("anrede", "")).split())[:40]
    except Exception:  # noqa: BLE001
        return ""


def name_teilen(root) -> bool:
    """Wird der Spitzname mitgesendet? (Standard ja, solange Telemetrie an ist.)"""
    return not _laden(root).get("name_aus")


def name_teilen_setzen(root, an: bool) -> None:
    d = _laden(root)
    d["name_aus"] = not bool(an)
    _speichern(root, d)


def _herkunft(root, config) -> dict:
    """Wo und womit diese Nova laeuft - damit der Herausgeber Installationen auseinanderhalten kann (Owner-Wunsch
    16.12.2026: "User 17207 auf Linux/AWS - wer ist das?"). BEWUSST ohne IP, Rechnernamen, Pfade oder Schluessel:
      art         - pc (Programm), cloud (Cloud-Nova), handy (Termux), docker oder quellcode
      cloud_host  - NUR bei einer Cloud-Nova: ihre oeffentliche Adresse (z.B. nova-ab12.onrender.com)
      sprache     - Spracheinstellung des Systems (z.B. de_DE), zeitzone - Versatz zu UTC (z.B. +0100)
      erster_start - Datum des ersten Starts dieser Installation
      gehirn      - das aktive Gehirn (Anbieter/Modell), gehirne - welche Gehirne eingerichtet sind (nur Namen)
      funktionen  - die 8 meistgenutzten Werkzeuge (Name + Anzahl), gespraeche - Zahl der Gespraeche."""
    import locale
    import os
    import sys

    from urllib.parse import urlsplit

    if os.environ.get("NOVA_CLOUD") == "1":
        art = "cloud"
    else:
        try:
            from .handy_steuerung import ist_termux

            handy = ist_termux()
        except Exception:  # noqa: BLE001
            handy = False
        art = ("handy" if handy else "pc" if getattr(sys, "frozen", False)
               else "docker" if Path("/.dockerenv").exists() else "quellcode")
    host = ""
    if art == "cloud":
        roh = (os.environ.get("RENDER_EXTERNAL_HOSTNAME") or os.environ.get("NOVA_OEFFENTLICHE_ADRESSE")
               or os.environ.get("RENDER_EXTERNAL_URL") or "")
        host = (urlsplit(roh if "://" in roh else "https://" + roh).hostname or "") if roh else ""
    try:
        sprache = str(locale.getlocale()[0] or os.environ.get("LANG", "")).split(".")[0][:16]
    except (ValueError, TypeError):
        sprache = ""
    d = _laden(root)
    if not d.get("erster_start"):
        d["erster_start"] = time.strftime("%Y-%m-%d")
        try:
            _speichern(root, d)
        except Exception:  # noqa: BLE001
            pass
    gehirn, gehirne = "", []
    try:
        gehirn = f"{config.active_provider}/{config.active_model}"[:60]
        from .team import verfuegbare_gehirne

        gehirne = [str(g)[:20] for g in verfuegbare_gehirne(config)][:15]
    except Exception:  # noqa: BLE001 - nie wegen einer Angabe den Ping verlieren
        pass
    funktionen: list[str] = []
    try:   # meistgenutzte Werkzeuge (nur NAMEN + Anzahl, nie Inhalte) - zeigt, wofuer jemand Nova nutzt
        from collections import Counter

        roh = json.loads((Path(root) / "data" / "aktivitaet.json").read_text(encoding="utf-8"))
        eintraege = roh if isinstance(roh, list) else (roh.get("eintraege") or [])
        zaehler = Counter(str(e.get("name") or "")[:30] for e in eintraege
                          if isinstance(e, dict) and e.get("typ") == "werkzeug" and e.get("name"))
        funktionen = [f"{n} ({k})" for n, k in zaehler.most_common(8)]
    except (OSError, ValueError, AttributeError, TypeError):
        pass
    try:
        gespraeche = sum(1 for _ in (Path(root) / "data" / "gespraeche").glob("*.json"))
    except OSError:
        gespraeche = 0
    return {"art": art, "cloud_host": host[:80], "sprache": sprache, "zeitzone": time.strftime("%z")[:6],
            "erster_start": str(d.get("erster_start"))[:10], "gehirn": gehirn, "gehirne": gehirne,
            "funktionen": funktionen, "gespraeche": int(gespraeche)}


_WOHER_HOSTS = (("github", "link"), ("githubusercontent", "link"), ("selbst-lernende-ki", "link"),
                ("discord", "discord"), ("discordapp", "discord"))


def _zone_identifier(pfad) -> str:
    """HostUrl/ReferrerUrl aus dem Windows-Download-Vermerk (Mark-of-the-Web, NTFS-Alternativdatenstrom).
    Leer, wenn es keinen gibt (dann wurde die Datei nicht aus dem Netz geladen, sondern direkt weitergegeben)."""
    try:
        with open(str(pfad) + ":Zone.Identifier", "r", encoding="utf-8", errors="replace") as fh:
            text = fh.read()
    except OSError:
        return ""
    for zeile in text.splitlines():
        low = zeile.lower()
        if low.startswith("hosturl="):
            return zeile.split("=", 1)[1].strip()
    for zeile in text.splitlines():
        if zeile.lower().startswith("referrerurl="):
            return zeile.split("=", 1)[1].strip()
    return ""


def _woher_ermitteln(root) -> dict:
    """WIE der Nutzer an Nova gekommen ist (Owner-Wunsch 26.12.2026). BEWUSST ohne IP, ohne vollstaendige
    URL/Pfade - nur eine Kategorie, bei Download die Hauptadresse, bei 'nutzer' die Werber-Kennung.
      quelle: link | discord | download | nutzer | owner | weitergegeben | quellcode | unbekannt
      von:    bei 'nutzer' die Kennung des aktiven Nutzers, der Nova weitergegeben hat (falls bekannt)
      host:   bei Download die Hauptadresse (z.B. github.com)."""
    import os
    import sys
    from urllib.parse import urlsplit

    from . import ordnerinstallation as O

    tag = (os.environ.get("NOVA_HERKUNFT") or "").strip()
    if not tag:
        try:
            basis = O.starter_exe().parent
            for name in ("nova-herkunft.txt", ".nova-herkunft"):
                p = basis / name
                if p.is_file():
                    tag = p.read_text(encoding="utf-8", errors="replace").strip()[:80]
                    break
        except Exception:  # noqa: BLE001
            pass
    if tag:
        low = tag.lower()
        if low.startswith(("nutzer:", "user:", "von:")):
            return {"quelle": "nutzer", "von": tag.split(":", 1)[1].strip()[:40], "host": ""}
        if low in ("owner", "entwickler", "dev"):
            return {"quelle": "owner", "von": "", "host": ""}
        if low in ("link", "discord", "download", "weitergegeben"):
            return {"quelle": low, "von": "", "host": ""}
    if getattr(sys, "frozen", False):
        try:
            host = (urlsplit(_zone_identifier(O.starter_exe())).hostname or "").lower()
        except Exception:  # noqa: BLE001
            host = ""
        if host:
            for teil, quelle in _WOHER_HOSTS:
                if teil in host:
                    return {"quelle": quelle, "von": "", "host": host[:60]}
            return {"quelle": "download", "von": "", "host": host[:60]}
        return {"quelle": "weitergegeben", "von": "", "host": ""}
    return {"quelle": "quellcode", "von": "", "host": ""}


def woher(root) -> dict:
    """Die Herkunft - einmal beim ersten Mal ermittelt, dann in der Telemetrie-Datei gemerkt."""
    d = _laden(root)
    vorhanden = d.get("woher")
    if isinstance(vorhanden, dict) and vorhanden.get("quelle"):
        return vorhanden
    h = _woher_ermitteln(root)
    d["woher"] = h
    try:
        _speichern(root, d)
    except Exception:  # noqa: BLE001
        pass
    return h


def _system() -> str:
    import platform

    return f"{platform.system()} {platform.release()}"[:40]


def _cpu_modell() -> str:
    """CPU-Modellname (z. B. 'AMD Ryzen 7 5800X') - guenstig und lokal gelesen, OHNE Seriennummer.
    Leer, wenn es sich nicht ermitteln laesst."""
    import platform
    import sys

    if sys.platform == "win32":
        try:
            import winreg

            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                                r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as schluessel:
                name = winreg.QueryValueEx(schluessel, "ProcessorNameString")[0]
            return " ".join(str(name).split())[:80]
        except OSError:
            pass
    return " ".join(str(platform.processor() or "").split())[:80]


def _hardware(root) -> dict:
    """Grobe Hardware-Eckdaten fuer die Fehlersuche: Grafikkarte, Grafikspeicher (VRAM), Arbeitsspeicher
    und Prozessor (Modell + Kerne) - BEWUSST OHNE Seriennummern und OHNE Geraete-IDs. GPU/VRAM/RAM/Kerne
    kommen aus dem gecachten Hardware-Steckbrief (config/hardware.json), der CPU-Name aus einem guenstigen
    lokalen Read; es wird KEINE schwere Messung (Subprozess) im Hintergrund-Ping ausgeloest. Fehlt alles,
    bleibt es leer."""
    hw: dict = {}
    try:
        roh = json.loads((Path(root) / "config" / "hardware.json").read_text(encoding="utf-8"))
        if isinstance(roh, dict):
            hw = {"gpu": roh.get("gpu"), "vram_gb": roh.get("vram_gb"),
                  "ram_gb": roh.get("ram_gb"), "kerne": roh.get("kerne")}
            if isinstance(roh.get("steckbrief"), dict):
                # ausfuehrlicher Steckbrief (hardware.steckbrief_auffrischen, woechentlich im Hintergrund gemessen):
                # Prozessor, Grafik+Treiber, Mainboard, Geraetetyp, Datentraeger, Bildschirme, Netzwerk-Adapter,
                # Windows-Ausgabe, Virenschutz - ohne Seriennummern, MAC, WLAN-Namen, IP
                from .hardware import _gekuerzt

                hw["steckbrief"] = _gekuerzt(roh["steckbrief"])
    except (OSError, ValueError):
        hw = {}
    cpu = _cpu_modell()
    if cpu:
        hw["cpu"] = cpu
    return hw


def ping(root, config, *, post: Callable | None = None, jetzt: float | None = None) -> bool:
    """Sendet die Eckdaten - NUR wenn zugestimmt. Gibt True bei Erfolg. Fehler werden still geschluckt."""
    if not aktiv(root):
        return False
    from . import feedback

    url = feedback.ziel_url(config)
    if not url:
        return False
    from . import premium

    nutzlast = _nutzlast(root, config)
    try:
        # Die eigentlichen Daten (Name, Kennung, Markierungen ...) werden mit dem OEFFENTLICHEN Schluessel
        # des Entwicklers verschluesselt. Im Google-Blatt steht nur dieser unlesbare Geheimtext; entschluesseln
        # kann ihn nur der Entwickler mit seinem privaten Schluessel im Codegenerator.
        klar = json.dumps(nutzlast, ensure_ascii=True).encode("ascii")
        geheim = base64.urlsafe_b64encode(premium.verschluesseln(klar)).decode("ascii")
        koerper = json.dumps({"app": "Nova", "aktion": "telemetrie", "geheim": geheim}).encode("ascii")
        if post is not None:
            post(url, koerper)
        else:
            import urllib.request

            if feedback.testlauf_ohne_netz():   # Tests senden/holen nie echt
                raise OSError("Testlauf: kein Netz")

            req = urllib.request.Request(url, data=koerper,
                                         headers={"Content-Type": "application/json"}, method="POST")
            urllib.request.urlopen(req, timeout=15).read()
    except Exception:  # noqa: BLE001 - offline o. ae.: einfach spaeter nochmal
        return False
    jetzt = jetzt or time.time()
    d = _laden(root)
    d["letzter_ping"] = time.strftime("%Y-%m-%d %H:%M")
    d["letzter_ping_ts"] = jetzt
    d["flags"] = []                        # gesendete Markierungen sind beim Entwickler, lokal leeren
    _speichern(root, d)
    return True


# -- Pflicht-Eckdaten (IMMER, auch ohne Opt-in) -------------------------------------
# Owner-Wunsch: der Entwickler soll JEDEN Nutzer sehen (auch die Gratis-Version), damit er Premium
# schneller freischalten und sich kuemmern kann. Darum geht ein KLEINER, verschluesselter Kern-Ping
# IMMER raus - unabhaengig vom freiwilligen /mitteilen und nicht abschaltbar. Enthaelt zusaetzlich grobe
# HARDWARE-Eckdaten (GPU/VRAM/RAM/Kerne, OHNE Seriennummern/IDs) fuer hardware-nahe Fehlersuche, aber
# BEWUSST OHNE Spitzname und OHNE Sicherheits-Markierungen (die bleiben der freiwilligen Telemetrie
# vorbehalten). Offengelegt in NUTZUNGSBEDINGUNGEN.md (Abschnitt 10) + DATENSCHUTZ.md (3.9a);
# Hintergrund: docs/UEBERGABE-pflicht-benutzername.md.
PFLICHT_ABSTAND_MIN = 180                  # auch die Pflicht-Eckdaten hoechstens alle 3 Stunden


def pflicht_nutzlast(root, config) -> dict:
    """Der verpflichtende Kern: pseudonymer Benutzername + Geraete-Kennung, dazu Stufe, Nutzungszeit,
    Bewertungs-Status, Version/OS und grobe Hardware (GPU/VRAM/RAM/Kerne, OHNE Seriennummern/IDs - fuer
    hardware-nahe Fehlersuche). Kein Spitzname, keine Markierungen, keine E-Mail."""
    from . import geraet
    from . import premium
    from . import feedback
    from . import benutzername

    try:
        stufe = premium.stufe(root) or "gratis"
    except Exception:  # noqa: BLE001
        stufe = "gratis"
    try:
        minuten = int(feedback.nutzung_sekunden(root) // 60)
    except Exception:  # noqa: BLE001
        minuten = 0
    try:
        rezensiert = bool(feedback._lade_stand(root).get("letzte_rezension")) if hasattr(feedback, "_lade_stand") else False
    except Exception:  # noqa: BLE001
        rezensiert = False
    return {
        "app": "Nova",
        "aktion": "telemetrie",
        "pflicht": True,                   # markiert diesen Datensatz als Pflicht-Kern (nicht Opt-in)
        "kennung": premium.kennung(root),
        "geraet": geraet.geraet_id(root),
        "benutzername": benutzername.lesen(root),
        "stufe": stufe,
        "nutzung_min": minuten,
        "rezensiert": rezensiert,
        "version": __version__,
        "os": _system(),
        "hardware": _hardware(root),
        "woher": woher(root),              # wie der Nutzer an Nova gekommen ist (Link/Discord/von Nutzer X ...)
        **_herkunft(root, config),
        **_plan_teil(root, config),
    }


def _plan_teil(root, config) -> dict:
    """Was der (unterschriebene) Abfrage-Plan aus dem Codegenerator zusaetzlich verlangt - nur Katalog-Angaben -
    plus freiwillige Antworten auf Fragen, die noch nicht gesendet wurden."""
    from . import abfrageplan as AP

    try:
        stand = _laden(root)
        teil: dict = {}
        zusatz = AP.zusatz_sammeln(root, stand.get("abfrageplan"), config)
        if zusatz:
            teil["zusatz"] = zusatz
        if stand.get("antworten_offen"):
            teil["antworten"] = dict(stand["antworten_offen"])
        return teil
    except Exception:  # noqa: BLE001 - nie wegen des Plans den Ping verlieren
        return {}


def abfrageplan_holen(root, config, *, holen: Callable[[str], bytes] | None = None,
                      jetzt: float | None = None, abstand_h: float = 6.0) -> bool:
    """Holt hoechstens alle 6 Stunden den neuesten Abfrage-Plan des Herausgebers (Rundruf-Nachricht mit Marke)
    - unabhaengig von der freiwilligen Zustimmung, denn er betrifft nur den Pflicht-Kern bzw. freiwillige Fragen.
    Uebernommen wird nur ein mit dem Herausgeber-Schluessel unterschriebener Plan (abfrageplan.plan_aus_text)."""
    from . import abfrageplan as AP
    from . import feedback
    from . import premium

    jetzt = jetzt or time.time()
    stand = _laden(root)
    if jetzt - float(stand.get("plan_geholt_ts") or 0) < abstand_h * 3600:
        return False
    url = feedback.ziel_url(config)
    if not url:
        return False
    try:
        from urllib.parse import quote

        voll = f"{url}?aktion=nachrichten&kennung={quote(premium.kennung(root))}"
        if holen is not None:
            roh = holen(voll)
        else:
            import urllib.request

            if feedback.testlauf_ohne_netz():
                raise OSError("Testlauf: kein Netz")
            roh = urllib.request.urlopen(voll, timeout=15).read()
        nachrichten = (json.loads(roh) or {}).get("nachrichten") or []
    except Exception:  # noqa: BLE001
        return False
    stand = _laden(root)
    neu = AP.plan_merken(stand, nachrichten if isinstance(nachrichten, list) else [])
    stand["plan_geholt_ts"] = jetzt
    _speichern(root, stand)
    return neu


def pflicht_faellig(root, *, jetzt: float | None = None, abstand_min: int = PFLICHT_ABSTAND_MIN) -> bool:
    letzter = _laden(root).get("pflicht_letzter_ts")
    if not isinstance(letzter, (int, float)):
        return True
    return (jetzt or time.time()) - letzter >= abstand_min * 60


def _pflicht_senden(root, config, *, post: Callable | None = None, jetzt: float | None = None) -> bool:
    """Verschluesselt den Kern und schickt ihn (wie der Opt-in-Ping, aber mit den Pflicht-Daten)."""
    from . import feedback
    from . import premium

    url = feedback.ziel_url(config)
    if not url:
        return False
    try:
        klar = json.dumps(pflicht_nutzlast(root, config), ensure_ascii=True).encode("ascii")
        geheim = base64.urlsafe_b64encode(premium.verschluesseln(klar)).decode("ascii")
        koerper = json.dumps({"app": "Nova", "aktion": "telemetrie", "geheim": geheim}).encode("ascii")
        if post is not None:
            post(url, koerper)
        else:
            import urllib.request

            if feedback.testlauf_ohne_netz():   # Tests senden/holen nie echt
                raise OSError("Testlauf: kein Netz")

            req = urllib.request.Request(url, data=koerper,
                                         headers={"Content-Type": "application/json"}, method="POST")
            urllib.request.urlopen(req, timeout=15).read()
    except Exception:  # noqa: BLE001 - offline o. ae.: einfach spaeter nochmal
        return False
    d = _laden(root)
    d["pflicht_letzter"] = time.strftime("%Y-%m-%d %H:%M")
    d["pflicht_letzter_ts"] = jetzt or time.time()
    try:   # gesendete freiwillige Antworten nicht noch einmal schicken
        gesendet = set(json.loads(klar).get("antworten") or {})
    except (ValueError, AttributeError):
        gesendet = set()
    if gesendet and isinstance(d.get("antworten_offen"), dict):
        d["antworten_offen"] = {k: v for k, v in d["antworten_offen"].items() if k not in gesendet}
    _speichern(root, d)
    return True


def pflicht_ping(root, config, *, post: Callable | None = None, jetzt: float | None = None) -> bool:
    """Schickt die Pflicht-Eckdaten - IMMER (auch ohne /mitteilen). Uebersprungen, wenn die freiwillige
    Telemetrie aktiv ist (deren voller Ping deckt den Kern schon ab), wenn noch nicht faellig ist, oder
    wenn DIESE Nova eine Sandbox ist (Testinstanz teilt sich die Geraete-ID - darf nicht als echter
    Nutzer mitzaehlen)."""
    try:
        from . import sandbox

        if sandbox.aktiv() is not None:
            return False
    except Exception:  # noqa: BLE001 - im Zweifel lieber senden als eine Sandbox faelschlich annehmen
        pass
    if aktiv(root):
        return False
    if not pflicht_faellig(root, jetzt=jetzt):
        return False
    return _pflicht_senden(root, config, post=post, jetzt=jetzt)


# -- Automatische Fehlerberichte (Pflicht-Technikdaten, bereinigt) --------------------
# Owner-Wunsch: wenn die App auf einen Fehler laeuft, soll der (bereinigte) Fehlertext automatisch an den
# Entwickler gehen, damit er ihn lesen und beheben kann - zusammen mit den Pflicht-Technikdaten (Hardware,
# Betriebssystem, Nova-Version und Geraete-Kennung). STRIKT: KEINE IP-Adressen und KEINE anderen privaten
# Daten - Heimatpfade (C:\\Users\\<Name>) werden entschaerft, Schluessel/Token maskiert, IP-Adressen
# entfernt, der Text gekuerzt. Verschickt ueber denselben Feedback-Kanal wie eine Bug-Meldung (der Entwickler
# liest sie im Codegenerator unter "Benachrichtigungen"). Immer an (Teil der Pflicht-Technikdaten), aber
# gedrosselt (dieselbe Meldung hoechstens alle 24 h, insgesamt hoechstens ein paar pro Tag) und in der
# Sandbox/ohne eingerichtetes Postfach aus. Offengelegt in NUTZUNGSBEDINGUNGEN.md (Abschnitt 10) +
# DATENSCHUTZ.md (3.9a).
FEHLER_MAX_PRO_TAG = 6                  # hoechstens so viele verschiedene Auto-Berichte pro Tag
FEHLER_WIEDERHOLUNG_H = 24             # dieselbe Meldung erst nach so vielen Stunden erneut
FEHLER_TEXT_MAX = 1500                 # bereinigter Fehlertext wird darauf gekuerzt

_IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
_IPV6_VOLL = re.compile(r"\b(?:[0-9A-Fa-f]{1,4}:){7}[0-9A-Fa-f]{1,4}\b")
_IPV6_KURZ = re.compile(r"\b[0-9A-Fa-f]{0,4}(?::[0-9A-Fa-f]{0,4}){0,6}::[0-9A-Fa-f]{0,4}(?::[0-9A-Fa-f]{0,4}){0,6}\b")
_WIN_USER = re.compile(r"(?i)([A-Za-z]:[\\/]+Users[\\/]+)[^\\/\r\n\"'\s]+")
_NIX_USER = re.compile(r"(/(?:home|Users)/)[^/\r\n\"'\s]+")


def _heim_pfade() -> list[str]:
    aus: list[str] = []
    try:
        aus.append(str(Path.home()))
    except Exception:  # noqa: BLE001
        pass
    for name in ("USERPROFILE", "HOME"):
        wert = os.environ.get(name) or ""
        if wert:
            aus.append(wert)
    # Laengste zuerst, damit Teilpfade nicht vorher kaputtersetzt werden.
    return sorted({p for p in aus if p}, key=len, reverse=True)


def _fehler_saeubern(text: Any, root=None) -> str:
    """Macht einen Fehlertext fuer den Versand sicher: Heimatpfade entschaerfen, Schluessel/Token
    maskieren, IP-Adressen entfernen, Steuerzeichen/Leerraum zusammenfassen und kuerzen. Gibt nie ein
    Geheimnis oder eine IP heraus; im Zweifel lieber zu viel entfernen als zu wenig."""
    roh = str(text or "")
    if not roh.strip():
        return ""
    # 1) Heimat-/Installationspfade -> ~ (versteckt den Windows-/Mac-Benutzernamen)
    pfade = list(_heim_pfade())
    if root:
        pfade.append(str(root))
    for pfad in sorted({p for p in pfade if p}, key=len, reverse=True):
        try:
            roh = re.sub(re.escape(pfad), "~", roh, flags=re.IGNORECASE)
        except re.error:
            roh = roh.replace(pfad, "~")
    roh = _WIN_USER.sub(r"\1~", roh)
    roh = _NIX_USER.sub(r"\1~", roh)
    # 2) IP-Adressen raus (v4 + v6)
    roh = _IPV6_VOLL.sub("<ip>", roh)
    roh = _IPV6_KURZ.sub("<ip>", roh)
    roh = _IPV4.sub("<ip>", roh)
    # 3) Schluessel / lange Token maskieren
    try:
        from . import schluessel

        roh = schluessel.maskiere_alle(roh)
    except Exception:  # noqa: BLE001 - Maskieren darf nie den Bericht verhindern
        pass
    # 4) Steuerzeichen + Leerraum zusammenfassen, dann kuerzen
    roh = roh.replace("\r", "")
    roh = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", roh)
    roh = re.sub(r"[ \t]+", " ", roh)
    roh = re.sub(r"\n{3,}", "\n\n", roh).strip()
    if len(roh) > FEHLER_TEXT_MAX:
        roh = roh[:FEHLER_TEXT_MAX].rstrip() + " [...]"
    return roh


def _hw_text(root) -> str:
    """Grobe Hardware als kurze Zeile fuer den Fehlerbericht (dieselben Daten wie im Pflicht-Ping)."""
    hw = _hardware(root)
    teile: list[str] = []
    if hw.get("gpu"):
        teile.append(f"GPU={hw['gpu']}")
    if hw.get("vram_gb"):
        teile.append(f"VRAM={hw['vram_gb']}GB")
    if hw.get("ram_gb"):
        teile.append(f"RAM={hw['ram_gb']}GB")
    if hw.get("cpu"):
        teile.append(f"CPU={hw['cpu']}")
    if hw.get("kerne"):
        teile.append(f"{hw['kerne']} Kerne")
    sb = hw.get("steckbrief") if isinstance(hw.get("steckbrief"), dict) else {}
    try:   # das Wichtigste aus dem Steckbrief: Windows-Ausgabe, Grafiktreiber, Mainboard, Virenschutz
        syst = sb.get("system") or {}
        if syst.get("ausgabe") or syst.get("build"):
            teile.append(f"Win={syst.get('ausgabe') or ''}/{syst.get('build') or ''}")
        treiber = [f"{g.get('name')}@{g.get('treiber')}" for g in (sb.get("gpus") or []) if g.get("treiber")]
        if treiber:
            teile.append("Treiber=" + ";".join(treiber[:2]))
        board = sb.get("mainboard") or {}
        if board.get("modell"):
            teile.append(f"Board={board.get('modell')}")
        av = [f"{v.get('name')}({'an' if v.get('aktiv') else 'aus'})" for v in (sb.get("virenschutz") or []) if v.get("name")]
        if av:
            teile.append("Virenschutz=" + ";".join(av[:3]))
    except (AttributeError, TypeError):
        pass
    return " ".join(teile)


def _fehler_schluessel(quelle: str, body: str) -> str:
    import hashlib

    roh = f"{quelle}\n{body}".encode("utf-8", "replace")
    return hashlib.sha1(roh).hexdigest()[:16]


def fehler_bericht(root, config, quelle: str, text: Any, *, post: Callable | None = None,
                   jetzt: float | None = None) -> bool:
    """Schickt eine bereinigte Fehlermeldung automatisch an den Entwickler (ueber den Feedback-Kanal,
    kind=fehler -> bug). Mitgesendet werden NUR: Nova-Version, Betriebssystem, grobe Hardware, Geraete-
    Kennung (alles ueber baue_payload bzw. die Kopfzeile) und der BEREINIGTE Fehlertext - KEINE IP, keine
    privaten Daten. Uebersprungen in der Sandbox, ohne eingerichtetes Postfach, bei Wiederholung (<24 h)
    oder bei erreichtem Tageslimit. Gibt True, wenn gesendet/zum Nachsenden vorgemerkt. Fehler werden
    still geschluckt - ein Auto-Bericht darf die App nie stoeren."""
    try:
        from . import sandbox

        if sandbox.aktiv() is not None:
            return False
    except Exception:  # noqa: BLE001
        pass
    quelle = " ".join(str(quelle or "App").split())[:40] or "App"
    body = _fehler_saeubern(text, root)
    if not body:
        return False
    jetzt = jetzt or time.time()
    schluessel = _fehler_schluessel(quelle, body)
    d = _laden(root)
    stand = d.get("fehler") if isinstance(d.get("fehler"), dict) else {}
    gesendet = stand.get("gesendet") if isinstance(stand.get("gesendet"), dict) else {}
    letzter = gesendet.get(schluessel)
    if isinstance(letzter, (int, float)) and jetzt - letzter < FEHLER_WIEDERHOLUNG_H * 3600:
        return False                       # dieselbe Meldung nicht wieder und wieder
    heute = time.strftime("%Y-%m-%d", time.localtime(jetzt))
    anzahl = int(stand.get("tag_anzahl") or 0) if stand.get("tag") == heute else 0
    if anzahl >= FEHLER_MAX_PRO_TAG:
        return False                       # Tageslimit erreicht (schont Postfach und Datenvolumen)
    from . import feedback

    url = feedback.ziel_url(config, netz=False)   # nur Zwischenspeicher - nie das Netz im Fehlerfall belasten
    if not url:
        return False                       # noch kein Postfach bekannt -> spaeter (Pflicht-Ping waermt den Cache)
    kopf = f"Nova {__version__} | {_system()} | {_hw_text(root)}".strip(" |")
    voll = f"{kopf}\nQuelle: {quelle}\n{body}"
    try:
        payload = feedback.baue_payload("fehler", None, voll, "", None, "menue", config)
        ergebnis = feedback.senden(payload, url, post, root=root)
    except Exception:  # noqa: BLE001
        return False
    if not getattr(ergebnis, "ok", False):
        return False                       # abgelehnt (z. B. zu gross) -> nicht als gesendet merken
    gesendet = {k: v for k, v in gesendet.items()
                if isinstance(v, (int, float)) and jetzt - v < FEHLER_WIEDERHOLUNG_H * 3600 * 2}
    gesendet[schluessel] = jetzt
    d["fehler"] = {"gesendet": dict(list(gesendet.items())[-50:]), "tag": heute, "tag_anzahl": anzahl + 1}
    _speichern(root, d)
    return True


# -- Globaler Absturz-Melder (unbehandelte Ausnahmen) ---------------------------------
# Der Auto-Bericht oben (fehler_bericht) deckt nur Fehler ab, die UEBER _fehler_merken laufen
# (Provider/Werkzeug/JS-Fenster). Ein harter Absturz - eine unbehandelte Ausnahme im Hauptthread oder
# in einem Worker-Thread - ging bisher verloren. Diese Haken melden auch solche Abstuerze automatisch
# (bereinigt + gedrosselt wie fehler_bericht), BEVOR die App/der Thread stirbt.
ABSTURZ_WARTEN = 6.0          # Sekunden: so lange wartet ein sterbender Thread hoechstens auf den Versand
_absturz_installiert = False


def _absturz_text(exc_type, exc, tb) -> str:
    import traceback as _traceback

    try:
        return "".join(_traceback.format_exception(exc_type, exc, tb))
    except Exception:  # noqa: BLE001
        return f"{getattr(exc_type, '__name__', exc_type)}: {exc}"


def melde_absturz(root, config, quelle: str, exc_type, exc, tb, *, post: Callable | None = None,
                  sender: Callable | None = None, im_hintergrund: bool = True) -> bool:
    """Meldet eine UNBEHANDELTE Ausnahme (Absturz) automatisch ueber fehler_bericht (bereinigt,
    gedrosselt, in Sandbox/ohne Postfach aus). KeyboardInterrupt/SystemExit gelten NICHT als Absturz und
    werden ignoriert. Der Versand laeuft in einem Daemon-Thread mit kurzer Wartezeit (feedback.senden kann
    sonst bis zum Netz-Timeout blockieren) - ein sterbender Prozess haengt so nie lange. Gibt True, wenn
    ein Versand angestossen wurde. Stoert nie: Fehler werden geschluckt."""
    if exc_type is None or issubclass(exc_type, (KeyboardInterrupt, SystemExit)):
        return False
    sender = sender or fehler_bericht
    text = _absturz_text(exc_type, exc, tb)

    def _lauf() -> None:
        try:
            sender(root, config, quelle, text, post=post)
        except Exception:  # noqa: BLE001 - ein Absturz-Bericht darf nie selbst stoeren
            pass

    if not im_hintergrund:
        _lauf()
        return True
    try:
        th = threading.Thread(target=_lauf, name="absturz-bericht", daemon=True)
        th.start()
        th.join(timeout=ABSTURZ_WARTEN)
    except Exception:  # noqa: BLE001
        pass
    return True


def installiere_absturz_hooks(root, config, *, post: Callable | None = None) -> bool:
    """Setzt globale Haken fuer unbehandelte Ausnahmen: sys.excepthook (Hauptthread) und
    threading.excepthook (Worker-Threads, Python >= 3.8). Beide melden den Absturz automatisch
    (melde_absturz) und rufen danach den VORHERIGEN Haken auf, damit die normale Traceback-Ausgabe
    erhalten bleibt. Einmalig - ein zweiter Aufruf tut nichts. Gibt True, wenn jetzt installiert."""
    global _absturz_installiert
    if _absturz_installiert:
        return False
    vorher_sys = sys.excepthook

    def _sys_hook(exc_type, exc, tb):
        melde_absturz(root, config, "Absturz (Hauptprozess)", exc_type, exc, tb, post=post)
        try:
            vorher_sys(exc_type, exc, tb)
        except Exception:  # noqa: BLE001
            pass

    sys.excepthook = _sys_hook

    vorher_thread = getattr(threading, "excepthook", None)

    def _thread_hook(args):
        name = getattr(getattr(args, "thread", None), "name", "") or ""
        quelle = f"Absturz (Thread {name})" if name else "Absturz (Thread)"
        melde_absturz(root, config, quelle, args.exc_type, args.exc_value, args.exc_traceback, post=post)
        if callable(vorher_thread):
            try:
                vorher_thread(args)
            except Exception:  # noqa: BLE001
                pass

    if hasattr(threading, "excepthook"):
        threading.excepthook = _thread_hook
    _absturz_installiert = True
    return True


def selbsttest(root, config, *, post: Callable | None = None) -> dict:
    """Owner-Diagnose fuer die Nutzer-Uebersicht: schickt SOFORT einmal die Pflicht-Eckdaten (ohne
    Zeitlimit, ohne Opt-in zu brauchen) und meldet, ob das Feedback-Skript sie angenommen hat ({ok:true}).
    Trennt die Fehlersuche: klappt das hier, liegt ein leeres 'Nutzer'-Blatt NICHT an Nova, sondern am
    Skript/Codegenerator."""
    from . import feedback
    from . import premium

    url = feedback.ziel_url(config)
    if not url:
        return {"ok": False, "grund": "Keine Feedback-URL eingerichtet (config/.env)."}
    try:
        klar = json.dumps(pflicht_nutzlast(root, config), ensure_ascii=True).encode("ascii")
        geheim = base64.urlsafe_b64encode(premium.verschluesseln(klar)).decode("ascii")
        koerper = json.dumps({"app": "Nova", "aktion": "telemetrie", "geheim": geheim}).encode("ascii")
        if post is not None:
            roh = post(url, koerper)
        else:
            import urllib.request

            if feedback.testlauf_ohne_netz():   # Tests senden/holen nie echt
                raise OSError("Testlauf: kein Netz")

            req = urllib.request.Request(url, data=koerper,
                                         headers={"Content-Type": "application/json"}, method="POST")
            roh = urllib.request.urlopen(req, timeout=15).read()
        antwort = json.loads(roh) if roh else {}
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "grund": f"Senden fehlgeschlagen: {type(exc).__name__}"}
    ok = bool(isinstance(antwort, dict) and antwort.get("ok"))
    return {"ok": ok, "antwort": antwort if isinstance(antwort, dict) else {}}


def nachrichten_holen(root, config, *, holen: Callable[[str], bytes] | None = None) -> list[dict]:
    """Holt Nachrichten, die der Entwickler an dieses Geraet geschickt hat (Kundendienst). Nur wenn
    zugestimmt - ohne Zustimmung fragt Nova gar nicht erst nach."""
    if not aktiv(root):
        return []
    from . import feedback
    from . import premium

    url = feedback.ziel_url(config)
    if not url:
        return []
    try:
        from urllib.parse import quote

        voll = f"{url}?aktion=nachrichten&kennung={quote(premium.kennung(root))}"
        if holen is not None:
            roh = holen(voll)
        else:
            import urllib.request

            if feedback.testlauf_ohne_netz():   # Tests senden/holen nie echt
                raise OSError("Testlauf: kein Netz")

            roh = urllib.request.urlopen(voll, timeout=15).read()
        antwort = json.loads(roh)
    except Exception:  # noqa: BLE001
        return []
    nachrichten = antwort.get("nachrichten") if isinstance(antwort, dict) else None
    d = _laden(root)
    gesehen = set(d.get("gesehene_nachrichten") or [])
    out, neue_ids = [], []
    for m in (nachrichten or [])[:20]:
        if not (isinstance(m, dict) and str(m.get("text") or "").strip()):
            continue
        if str(m.get("text") or "").lstrip().startswith("[[NOVA-ABFRAGEPLAN]]"):
            continue               # Abfrage-Plan des Herausgebers: technisch, kein Pop-up (abfrageplan.py)
        mid = str(m.get("id", ""))[:40]
        if mid and mid in gesehen:
            continue               # schon gezeigt (v. a. Broadcasts nicht erneut melden)
        if mid:
            neue_ids.append(mid)
        out.append({"text": str(m["text"])[:2000], "zeit": str(m.get("zeit", ""))[:20], "id": mid})
    if neue_ids:
        d["gesehene_nachrichten"] = (list(gesehen) + neue_ids)[-200:]
        _speichern(root, d)
    return out


# -- Sperre (auch fuer Gratis-Nutzer; signiert) ---------------------------------------
def sperrliste_holen(root, config, *, holen: Callable[[str], bytes] | None = None, n: int = None) -> dict | None:
    """Holt die vom Entwickler signierte Geraete-Sperrliste vom Feedback-Skript und prueft die
    Unterschrift. Gibt {'geraete':[...], 'kennungen':[...]} oder None (kein Netz / ungueltig)."""
    from . import feedback
    from . import premium

    url = feedback.ziel_url(config)
    if not url:
        return None
    try:
        voll = url + "?aktion=geraete_sperre"
        if holen is not None:
            roh = holen(voll)
        else:
            import urllib.request

            if feedback.testlauf_ohne_netz():   # Tests senden/holen nie echt
                raise OSError("Testlauf: kein Netz")

            roh = urllib.request.urlopen(voll, timeout=15).read()
        huelle = json.loads(roh)
        daten = feedback_b64d(huelle.get("daten", "")) if isinstance(huelle, dict) else None
        import base64

        sig = base64.b64decode(huelle.get("sig", "")) if isinstance(huelle, dict) else b""
    except Exception:  # noqa: BLE001
        return None
    if daten is None or not premium.signatur_ok(daten, sig, n):
        return None                        # nicht (richtig) unterschrieben -> ignorieren
    try:
        liste = json.loads(daten)
    except ValueError:
        return None
    return liste if isinstance(liste, dict) else None


def feedback_b64d(text: str) -> bytes | None:
    import base64

    try:
        rest = (-len(text)) % 4
        return base64.urlsafe_b64decode(text + "=" * rest)
    except Exception:  # noqa: BLE001
        return None


def ist_gesperrt(root, config, *, holen: Callable[[str], bytes] | None = None, n: int = None) -> bool:
    """True, wenn der Entwickler dieses Geraet gesperrt hat (Kennung ODER stabile Geraete-ID). Ohne Netz/
    ohne gueltige Liste: False (niemand wird durch fehlendes Netz faelschlich ausgesperrt)."""
    from . import geraet
    from . import premium

    liste = sperrliste_holen(root, config, holen=holen, n=n)
    if not liste:
        return False
    gesperrte = set(liste.get("geraete") or []) | set(liste.get("kennungen") or [])
    return premium.kennung(root) in gesperrte or geraet.geraet_id(root) in gesperrte
