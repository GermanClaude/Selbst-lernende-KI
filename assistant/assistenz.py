"""Assistenzmodus (berufstauglich): Novas Profil und Orchestrierung als virtuelle Sekretaerin.

Hier liegt NUR die Konfiguration des Assistenzmodus - rein lokal, nie ins GitHub-Repo oder sonst wohin:

  data/assistenz.json   - Beruf, Aufgaben, Briefing-Wunsch und Verweise auf verknuepfte Dienste.

Wichtig fuer die Privatsphaere:
  * data/ ist updater-geschuetzt (assistant/updater.py, _PROTECTED_DIRS) UND in .gitignore - diese Datei
    wird weder von einem Update angefasst noch jemals committet.
  * Hier stehen KEINE Passwoerter. E-Mail-Zugaenge o. ae. liegen verschluesselt im Zugangs-Tresor
    (assistant/tresor.py, data/tresor.bin, nur mit dem Haupt-Passwort lesbar). Diese Datei merkt sich nur,
    DASS ein Dienst verknuepft ist (Art + Adresse + unter welchem Tresor-Namen), nie das Geheimnis selbst.
  * Der eigentliche Schalter (ob der Assistenzmodus ueberhaupt freigeschaltet ist) sitzt in premium.py
    (assistenz_aktiv) und laesst sich nur mit einem unterschriebenen Code des Entwicklers oeffnen.

Das Briefing und Zeitplaene werden nicht hier ausgefuehrt, sondern ganz normal ueber assistant/zeitplan.py
(eine Quelle der Wahrheit) - der Controller legt dafuer bei Bedarf einen Zeitplan-Eintrag an.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

DATEI = "assistenz.json"
UHRZEIT = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")
KANAELE = ("app", "telegram")
DIENST_ARTEN = ("email", "kalender", "sonstiges")
MAX_TEXT = 4000         # Freitext (Aufgabenbeschreibung)
MAX_KURZ = 200          # kurze Felder (Beruf, Adresse, Hinweis)
MAX_DIENSTE = 20


class AssistenzFehler(ValueError):
    pass


def _pfad(root) -> Path:
    return Path(root) / "data" / DATEI


def standard() -> dict:
    """Leeres Profil (noch nicht eingerichtet)."""
    return {"eingerichtet": False, "beruf": "", "aufgaben": "",
            "briefing": {"an": False, "uhrzeit": "07:30", "kanal": "app"},
            "dienste": [], "stand": 0.0}


def laden(root) -> dict:
    """Profil laden; faellt bei fehlender/kaputter Datei auf das leere Standardprofil zurueck."""
    try:
        d = json.loads(_pfad(root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return standard()
    if not isinstance(d, dict):
        return standard()
    basis = standard()
    basis.update({k: d[k] for k in ("eingerichtet", "beruf", "aufgaben", "stand") if k in d})
    br = d.get("briefing")
    if isinstance(br, dict):
        basis["briefing"] = {"an": bool(br.get("an")),
                             "uhrzeit": br.get("uhrzeit") if UHRZEIT.match(str(br.get("uhrzeit") or "")) else "07:30",
                             "kanal": br.get("kanal") if br.get("kanal") in KANAELE else "app",
                             "eintrag_id": _kurz(br.get("eintrag_id"), 64)}
    dienste = d.get("dienste")
    if isinstance(dienste, list):
        basis["dienste"] = [e for e in dienste if isinstance(e, dict) and e.get("adresse")][:MAX_DIENSTE]
    return basis


def _sichern(root, d: dict, jetzt: float | None = None) -> None:
    """Atomar schreiben (erst tmp, dann umbenennen), damit die Datei nie halb beschrieben zurueckbleibt."""
    import time

    d["stand"] = float(jetzt if jetzt is not None else time.time())
    p = _pfad(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    tmp.replace(p)


def _kurz(text, grenze: int = MAX_KURZ) -> str:
    return str(text or "").strip()[:grenze]


def profil_setzen(root, beruf: str | None = None, aufgaben: str | None = None,
                  jetzt: float | None = None) -> dict:
    """Beruf und/oder Aufgabenbeschreibung setzen. Markiert das Profil als eingerichtet."""
    d = laden(root)
    if beruf is not None:
        d["beruf"] = _kurz(beruf)
    if aufgaben is not None:
        d["aufgaben"] = str(aufgaben or "").strip()[:MAX_TEXT]
    d["eingerichtet"] = True
    _sichern(root, d, jetzt)
    return d


def briefing_setzen(root, an: bool, uhrzeit: str = "07:30", kanal: str = "app",
                    eintrag_id: str = "", jetzt: float | None = None) -> dict:
    """Taegliches Briefing an/aus plus Uhrzeit (HH:MM) und Kanal. Das Ausfuehren uebernimmt der Zeitplan;
    'eintrag_id' verweist auf den dort angelegten Eintrag, damit er beim Aendern ersetzt werden kann."""
    uhrzeit = str(uhrzeit or "").strip()
    if not UHRZEIT.match(uhrzeit):
        raise AssistenzFehler("Bitte eine Uhrzeit wie 07:30 angeben.")
    if kanal not in KANAELE:
        raise AssistenzFehler("Unbekannter Kanal (app oder telegram).")
    d = laden(root)
    d["briefing"] = {"an": bool(an), "uhrzeit": uhrzeit, "kanal": kanal, "eintrag_id": _kurz(eintrag_id, 64)}
    _sichern(root, d, jetzt)
    return d


def dienst_merken(root, art: str, adresse: str, tresor_dienst: str = "", hinweis: str = "",
                  jetzt: float | None = None) -> dict:
    """Einen verknuepften Dienst vermerken (NUR Verweis, kein Geheimnis). 'tresor_dienst' ist der Name, unter
    dem der Zugang im Tresor liegt. Gleiche Art+Adresse wird aktualisiert statt doppelt angelegt."""
    if art not in DIENST_ARTEN:
        raise AssistenzFehler("Unbekannte Dienst-Art.")
    adresse = _kurz(adresse)
    if not adresse:
        raise AssistenzFehler("Bitte eine Adresse angeben (z.B. die E-Mail-Adresse).")
    d = laden(root)
    eintrag = {"art": art, "adresse": adresse,
               "tresor_dienst": _kurz(tresor_dienst), "hinweis": _kurz(hinweis)}
    rest = [e for e in d["dienste"] if not (e.get("art") == art and e.get("adresse") == adresse)]
    if len(rest) >= MAX_DIENSTE:
        raise AssistenzFehler("Zu viele verknuepfte Dienste.")
    d["dienste"] = rest + [eintrag]
    _sichern(root, d, jetzt)
    return d


def dienst_entfernen(root, art: str, adresse: str, jetzt: float | None = None) -> dict:
    """Einen Dienst-Verweis loeschen. Das Geheimnis im Tresor bleibt unberuehrt (dort getrennt verwalten)."""
    d = laden(root)
    adresse = _kurz(adresse)
    d["dienste"] = [e for e in d["dienste"] if not (e.get("art") == art and e.get("adresse") == adresse)]
    _sichern(root, d, jetzt)
    return d


def status(root) -> dict:
    """Kleiner, sicherer Ueberblick fuer die App-Oberflaeche - ohne jedes Geheimnis."""
    d = laden(root)
    return {"eingerichtet": bool(d.get("eingerichtet")),
            "beruf": d.get("beruf") or "",
            "aufgaben": d.get("aufgaben") or "",
            "briefing": d.get("briefing") or {"an": False, "uhrzeit": "07:30", "kanal": "app"},
            "dienste": [{"art": e.get("art"), "adresse": e.get("adresse"),
                         "verknuepft": bool(e.get("tresor_dienst")), "hinweis": e.get("hinweis") or ""}
                        for e in (d.get("dienste") or [])]}
