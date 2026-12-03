"""Registry zusaetzlicher KI-Helfer: lokale KI-Apps und Web-KI-Dienste, die der Nutzer anmeldet.

EHRLICH: Die API-Gehirne (team.py) laufen automatisch parallel. Diese Helfer hier werden NICHT
automatisch ferngesteuert. Nova OEFFNET sie auf Wunsch (App per Datei-Start, Web im Browser); du
bleibst mit deinem EIGENEN Login angemeldet, und das Bedienen laeuft - wenn ueberhaupt - ueber
Novas PC-/Browser-Steuerung. Zugangsdaten fasst Nova nie an. Das ist die ehrliche Grundlage fuer
"alle meine KI-Apps/Seiten"; echtes paralleles Fernsteuern fremder Apps/Dienste ist ein spaeterer
Ausbauschritt.

Gespeichert in data/ki_dienste.json (Nutzerdaten - der Updater fasst sie nicht an).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

ARTEN = ("app", "web")


def _pfad(root) -> Path:
    return Path(root) / "data" / "ki_dienste.json"


def liste(root) -> list[dict]:
    """Alle angemeldeten Helfer als Liste von {art, name, ziel}."""
    try:
        daten = json.loads(_pfad(root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(daten, list):
        return []
    return [e for e in daten if isinstance(e, dict) and e.get("name") and e.get("ziel")]


def _speichern(root, eintraege: list[dict]) -> None:
    p = _pfad(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(eintraege, ensure_ascii=False, indent=2), encoding="utf-8")


def hinzufuegen(root, art: str, name: str, ziel: str) -> list[dict]:
    """Einen Helfer anmelden/aktualisieren. art: 'app' (ziel = Programmpfad) oder 'web' (ziel = URL)."""
    art = (art or "").strip().lower()
    if art not in ARTEN:
        raise ValueError(f"Unbekannte Art '{art}'. Moeglich: {', '.join(ARTEN)} (app = Programm, web = Webseite).")
    name = (name or "").strip()
    ziel = (ziel or "").strip()
    if not name or not ziel:
        raise ValueError("Ich brauche einen Namen und ein Ziel (Programmpfad bei 'app', URL bei 'web').")
    eintraege = [e for e in liste(root) if e.get("name", "").strip().lower() != name.lower()]
    eintraege.append({"art": art, "name": name, "ziel": ziel})
    _speichern(root, eintraege)
    return eintraege


def entfernen(root, name: str) -> list[dict]:
    """Einen Helfer abmelden (nach Name)."""
    name = (name or "").strip().lower()
    eintraege = [e for e in liste(root) if e.get("name", "").strip().lower() != name]
    _speichern(root, eintraege)
    return eintraege


def finde(root, name: str) -> dict | None:
    name = (name or "").strip().lower()
    return next((e for e in liste(root) if e.get("name", "").strip().lower() == name), None)


def oeffne(eintrag: dict) -> None:
    """Einen Helfer oeffnen: Web im Browser, App per Datei-Start (plattformabhaengig)."""
    art = (eintrag.get("art") or "").strip().lower()
    ziel = eintrag.get("ziel", "")
    if art == "web":
        import webbrowser
        webbrowser.open(ziel)
        return
    if sys.platform == "win32":
        os.startfile(ziel)  # noqa: S606 - bewusst: Programm starten
    elif sys.platform == "darwin":
        subprocess.Popen(["open", ziel])
    else:
        subprocess.Popen(["xdg-open", ziel])
