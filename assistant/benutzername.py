"""Pseudonymer, global eindeutiger Benutzername fuer die Nutzer-Uebersicht.

Beim ersten Start waehlt der Nutzer einen frei erfundenen Namen (KEIN Klarname) - nur damit der
Entwickler seine Nutzer auseinanderhalten, ihnen Premium schneller freischalten und sich um sie
kuemmern kann. Der Name wird zusammen mit der stabilen Geraete-Kennung (siehe geraet.py) an den
Entwickler gemeldet (ueber dieselbe verschluesselte Telemetrie wie sonst).

Dieses Modul ist REINE LOGIK und Netzzugriff ist einspeisbar (fuer Tests):
  * normalisieren / gueltig       - Form pruefen (Laenge, erlaubte Zeichen), hoeflich auf Deutsch.
  * lesen / setzen / vorhanden    - lokal in data/benutzername.json (ueberlebt Updates NICHT das
                                    Loeschen des Datenordners; die Geraete-ID schon).
  * frei_pruefen                  - fragt den Server (Feedback-Skript), ob der Name noch frei ist.
                                    Antwortet der Server nicht (noch nicht ausgerollt / offline),
                                    gilt der Name als 'unbekannt' -> die App laesst ihn zu, statt den
                                    Erststart zu blockieren.
  * waehlen                       - Form pruefen + Freiheit pruefen + lokal speichern, in einem Schritt.

Die eigentliche GLOBALE Eindeutigkeit entscheidet der Server (eine Namensliste im Feedback-Skript);
dieses Modul bereitet alles dafuer vor und degradiert freundlich, solange der Server-Teil fehlt.
"""
from __future__ import annotations

import hashlib
import json
import logging
import re
import time
from pathlib import Path
from typing import Callable

logger = logging.getLogger(__name__)

PFAD = "data/benutzername.json"
MIN_LAENGE = 3
MAX_LAENGE = 24

# Erlaubt: Buchstaben (inkl. deutscher Umlaute), Ziffern und . _ -   (keine Leerzeichen, kein @, keine
# Klarnamen-Trennung durch Leerzeichen - es ist ein Spitzname/Handle, kein Vor- und Nachname).
_ERLAUBT = re.compile(r"^[0-9A-Za-zÀ-ɏ._-]+$")

# Freundliche Meldungen (Python-Code: ohne Umlaute; die App-Oberflaeche zeigt die Umlaut-Fassung).
MELDUNG_VERGEBEN = "Den Benutzernamen gibt es schon, bitte waehle einen anderen."
MELDUNG_LEER = "Bitte gib einen Benutzernamen ein."
MELDUNG_KURZ = f"Der Benutzername ist zu kurz (mindestens {MIN_LAENGE} Zeichen)."
MELDUNG_LANG = f"Der Benutzername ist zu lang (hoechstens {MAX_LAENGE} Zeichen)."
MELDUNG_ZEICHEN = ("Erlaubt sind Buchstaben, Ziffern und . _ - (keine Leerzeichen). "
                   "Bitte waehle einen Fantasienamen, keinen Klarnamen.")


# -- Form ---------------------------------------------------------------------------
def normalisieren(name) -> str:
    """Rand-Leerzeichen entfernen, innere Leerraeume zu nichts (Handle ohne Leerzeichen)."""
    return "".join(str(name if name is not None else "").split())


def gueltig(name) -> tuple[bool, str]:
    """(True, '') wenn die FORM stimmt, sonst (False, <freundliche Meldung>). Prueft NICHT die Freiheit."""
    roh = normalisieren(name)
    if not roh:
        return False, MELDUNG_LEER
    if len(roh) < MIN_LAENGE:
        return False, MELDUNG_KURZ
    if len(roh) > MAX_LAENGE:
        return False, MELDUNG_LANG
    if not _ERLAUBT.match(roh):
        return False, MELDUNG_ZEICHEN
    return True, ""


def schluessel(name) -> str:
    """Vergleichsform fuer Eindeutigkeit (Gross/Klein egal) - 'Nova' und 'nova' sind derselbe Name."""
    return normalisieren(name).casefold()


def namens_hash(name) -> str:
    """Datenschutz: zum Pruefen der Eindeutigkeit verlaesst nur ein HASH des Namens das Geraet, nie der
    lesbare Name. Der Server (Google) sieht so nur Hashes und kann die Namensliste nicht lesen; den
    lesbaren Namen bekommt allein der Entwickler aus der verschluesselten Telemetrie (Codegenerator)."""
    k = schluessel(name)
    if not k:
        return ""
    return hashlib.sha256(("nova-name|" + k).encode("utf-8")).hexdigest()


# -- Lokaler Speicher ---------------------------------------------------------------
def _pfad(root) -> Path:
    return Path(root) / "data" / "benutzername.json"


def _laden(root) -> dict:
    try:
        d = json.loads(_pfad(root).read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def lesen(root) -> str:
    """Der gewaehlte Benutzername (Anzeigeform) oder '' wenn noch keiner gesetzt ist."""
    return normalisieren(_laden(root).get("name", ""))


def vorhanden(root) -> bool:
    return bool(lesen(root))


def setzen(root, name: str) -> str:
    """Speichert den (als gueltig vorausgesetzten) Namen lokal und gibt die Anzeigeform zurueck."""
    anzeige = normalisieren(name)
    d = _laden(root)
    d["name"] = anzeige
    d.setdefault("gewaehlt_am", time.strftime("%Y-%m-%d %H:%M"))
    p = _pfad(root)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        tmp = p.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
        tmp.replace(p)
    except OSError:
        logger.debug("Benutzername: speichern ging nicht", exc_info=True)
    return anzeige


# -- Freiheit beim Server pruefen ---------------------------------------------------
def _antwort_stand(antwort) -> str:
    """Server-Antwort {frei: true/false} -> 'frei' | 'vergeben' | 'unbekannt'."""
    if not isinstance(antwort, dict) or "frei" not in antwort:
        return "unbekannt"
    return "frei" if antwort.get("frei") else "vergeben"


def _geraet_kurz(root) -> str:
    try:
        from . import geraet

        return geraet.geraet_id(root)
    except Exception:  # noqa: BLE001
        return ""


def frei_pruefen(config, name: str, *, holen: Callable[[str], bytes] | None = None) -> str:
    """Schneller Vorab-Check (GET), ob der Name noch frei ist - z. B. waehrend des Tippens.

    Rueckgabe: 'frei' | 'vergeben' | 'unbekannt'. 'unbekannt' bei fehlendem Netz oder solange der
    Server-Teil (aktion=name_frei) noch nicht ausgerollt ist - dann soll der Erststart NICHT blockieren.
    """
    from . import feedback

    url = feedback.ziel_url(config)
    if not url:
        return "unbekannt"
    try:
        voll = f"{url}?aktion=name_frei&nh={namens_hash(name)}"
        if holen is not None:
            roh = holen(voll)
        else:
            import urllib.request

            from .feedback import testlauf_ohne_netz

            if testlauf_ohne_netz():   # Tests reservieren keine echten Namen beim Server
                raise OSError("Testlauf: kein Netz")

            roh = urllib.request.urlopen(voll, timeout=15).read()
        antwort = json.loads(roh)
    except Exception:  # noqa: BLE001 - offline / Server kennt die Aktion (noch) nicht
        return "unbekannt"
    return _antwort_stand(antwort)


def reservieren(root, config, name: str, *, post: Callable[[str, bytes], bytes] | None = None) -> str:
    """Verbindlich (POST): reserviert den Namen beim Server (der sperrt dabei unter einem Lock, damit
    sich zwei nicht denselben Namen sichern). Es verlaesst nur der HASH des Namens plus die Geraete-ID
    das Geraet. Rueckgabe wie frei_pruefen; 'frei' = reserviert, 'vergeben' = schon anderes Geraet."""
    from . import feedback

    url = feedback.ziel_url(config)
    if not url:
        return "unbekannt"
    koerper = json.dumps({"app": "Nova", "aktion": "name_reservieren",
                          "nh": namens_hash(name), "geraet": _geraet_kurz(root)}).encode("ascii")
    try:
        if post is not None:
            roh = post(url, koerper)
        else:
            import urllib.request

            from .feedback import testlauf_ohne_netz

            if testlauf_ohne_netz():   # Tests reservieren keine echten Namen beim Server
                raise OSError("Testlauf: kein Netz")

            req = urllib.request.Request(url, data=koerper,
                                         headers={"Content-Type": "application/json"}, method="POST")
            roh = urllib.request.urlopen(req, timeout=15).read()
        antwort = json.loads(roh) if roh else {}
    except Exception:  # noqa: BLE001 - offline / Aktion (noch) nicht ausgerollt
        return "unbekannt"
    return _antwort_stand(antwort)


def waehlen(root, config, name: str, *,
            pruefer: Callable[[object, str], str] | None = None) -> tuple[bool, str, str]:
    """Erststart-Logik in einem Schritt: Form pruefen -> beim Server reservieren -> lokal speichern.

    Rueckgabe: (ok, meldung, gespeicherter_name). Bei ok=False steht in meldung, was der Nutzer
    aendern soll (z. B. Name schon vergeben). 'unbekannt' (Server nicht erreichbar) gilt als frei,
    damit der Erststart offline nicht haengen bleibt. 'pruefer' ist fuer Tests einspeisbar.
    """
    ok, meldung = gueltig(name)
    if not ok:
        return False, meldung, ""
    stand = (pruefer or (lambda cfg, n: reservieren(root, cfg, n)))(config, name)
    if stand == "vergeben":
        return False, MELDUNG_VERGEBEN, ""
    return True, "", setzen(root, name)
