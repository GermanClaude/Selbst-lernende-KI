"""Unterbrochene Aufgabe merken - und nach einem Update-Neustart (oder Absturz) das Weitermachen ANBIETEN.

Ablauf:
- Beginnt in der Haupt-Spur eine echte Aufgabe (kein /Befehl), legt ``beginnen`` eine kleine Marke ab:
  ``data/laufende_aufgabe.json`` mit Zeit, Version und dem Auftrag (gekuerzt).
- Endet die Aufgabe normal, loescht ``beenden`` die Marke wieder. Schliesst der Mensch das Fenster selbst,
  ebenfalls (das war gewollt - kein Angebot beim naechsten Start).
- Startet Nova fuer ein Update neu (oder stuerzt ab, Strom weg ...), bleibt die Marke liegen. Beim naechsten
  Start holt ``abholen`` sie (einmalig) ab. Die App zeigt dann eine Karte mit Knopf "Weitermachen" - erst der
  Klick schickt den Auftrag als normale Chat-Nachricht. Von selbst laeuft NICHTS weiter.

Reine Dateilogik, kein Netz. Fehler beim Schreiben/Lesen duerfen eine Aufgabe nie stoeren.
"""
from __future__ import annotations

import json
import threading
import time
from pathlib import Path

DATEI = "laufende_aufgabe.json"
MAX_AUFTRAG = 1000              # so viel vom Auftrag merken (der volle Verlauf ist ohnehin gesichert)
MAX_ALTER_S = 7 * 24 * 3600     # aeltere Marken nicht mehr anbieten (wer weiss noch, worum es ging)
# So endet jede Nachricht aus dem Sprachmodus (ui/cli.JARVIS_HINT). Gesprochenes ist Unterhaltung: Nach einem
# Neustart ist das Gespraech vorbei - eine Karte "Weitermachen" zu "Nova, wie geht's dir" verwirrt nur. Beim
# Owner (15.12.2026) schickte der Knopf den Satz samt "Schau zuerst nach, was erledigt ist" ins normale Chat-
# Gehirn - das antwortete erst nach Shell-Befehlen und Dateien. Wer im Sprachmodus etwas Grosses angestossen
# hat, sagt es nach dem Neustart einfach nochmal.
SPRACHMODUS = "[Sprachmodus:"


# Prozessweit: "gleich startet Nova fuer ein Update neu". Gesetzt von der Spur, die den Neustart ausloest
# (das kann eine Neben-Spur sein) - gelesen von der Haupt-Spur, deren Aufgabe dabei abbricht.
_NEUSTART = threading.Event()


def neustart_markieren(an: bool = True) -> None:
    if an:
        _NEUSTART.set()
    else:
        _NEUSTART.clear()


def neustart_laeuft() -> bool:
    return _NEUSTART.is_set()


def _pfad(root) -> Path:
    return Path(root) / "data" / DATEI


def beginnen(root, auftrag: str, version: str = "", gespraech: str | None = None) -> None:
    """Marke "Aufgabe laeuft" setzen. Leerer Auftrag oder Gesprochenes im Sprachmodus -> nichts."""
    text = " ".join(str(auftrag or "").split())
    if not text or SPRACHMODUS in text:
        return
    daten = {"zeit": time.time(), "version": str(version or ""), "gespraech": gespraech or "",
             "auftrag": text[:MAX_AUFTRAG] + ("..." if len(text) > MAX_AUFTRAG else "")}
    try:
        pfad = _pfad(root)
        pfad.parent.mkdir(parents=True, exist_ok=True)
        pfad.write_text(json.dumps(daten, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass


def beenden(root) -> None:
    """Aufgabe ist normal fertig (oder bewusst beendet) - Marke weg."""
    try:
        _pfad(root).unlink(missing_ok=True)
    except OSError:
        pass


def laeuft(root) -> bool:
    return _pfad(root).exists()


def abholen(root, version_jetzt: str = "", jetzt: float | None = None) -> dict | None:
    """Liegt eine Marke vom letzten Lauf? Dann einmalig zurueckgeben (und loeschen).

    Rueckgabe: {"auftrag", "zeit", "grund": "update"|"neustart", "version_alt", "gespraech"} oder None.
    "update" heisst: die Version hat sich seitdem geaendert - ein Update hat die Aufgabe unterbrochen.
    """
    pfad = _pfad(root)
    try:
        daten = json.loads(pfad.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        if pfad.exists():
            beenden(root)          # kaputte Marke: wegraeumen, nichts anbieten
        return None
    beenden(root)
    if not isinstance(daten, dict):
        return None
    auftrag = str(daten.get("auftrag") or "").strip()
    if SPRACHMODUS in auftrag:
        return None                # Marke einer aelteren Version aus dem Sprachmodus: nicht anbieten
    try:
        zeit = float(daten.get("zeit") or 0)
    except (TypeError, ValueError):
        zeit = 0.0
    jetzt = time.time() if jetzt is None else jetzt
    if not auftrag or not zeit or jetzt - zeit > MAX_ALTER_S or zeit > jetzt + 60:
        return None
    alt = str(daten.get("version") or "")
    grund = "update" if alt and version_jetzt and alt != str(version_jetzt) else "neustart"
    return {"auftrag": auftrag, "zeit": zeit, "grund": grund, "version_alt": alt,
            "gespraech": str(daten.get("gespraech") or "")}


def nachricht(info: dict, text_fn=None) -> str:
    """Der Text, den der Knopf "Weitermachen" als normale Chat-Nachricht schickt. text_fn (z.B. schoen)
    wird nur auf die festen Teile angewandt - der Auftrag bleibt Wort fuer Wort, wie der Mensch ihn schrieb."""
    f = text_fn or (lambda t: t)
    wodurch = "das Update" if info.get("grund") == "update" else "einen Neustart"
    return (f(f"Du wurdest vorhin durch {wodurch} mitten in einer Aufgabe unterbrochen. Bitte mach da weiter, "
              "wo du aufgehoert hast. Der Auftrag war:") + f" \"{info.get('auftrag', '')}\" "
            + f("Schau zuerst nach, was davon schon erledigt ist, und mach nichts doppelt."))


def kartentext(info: dict) -> str:
    """Hinweis-Karte beim Start (ASCII; die App macht daraus echte Umlaute)."""
    wodurch = ("Ein Update hat mich" if info.get("grund") == "update"
               else "Ein Neustart hat mich")
    kurz = info.get("auftrag", "")
    if len(kurz) > 160:
        kurz = kurz[:160].rstrip() + " ..."
    return (f"\u23ef {wodurch} mitten in einer Aufgabe unterbrochen: \u201e{kurz}\u201c. Soll ich da "
            "weitermachen? Dann klick auf \u201eWeitermachen\u201c \u2013 von selbst mache ich nichts.")
