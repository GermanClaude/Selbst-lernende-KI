"""Proben-Modus: schwierige Gespraeche gefahrlos ueben.

Nova schluepft voruebergehend in eine Rolle (Personaler, Vorgesetzte, Arzt, Gegenueber ...), damit der
Mensch ein Gespraech ueben kann - und gibt danach ehrliches, ermutigendes Feedback. Es ist eine TRANSPARENTE
Uebung: der Mensch weiss, dass er mit Nova spricht und dass Nova nur eine Rolle spielt (keine Taeuschung).

Der aktive Fall steht in data/proben.json (Nutzerdaten, vor Updates geschuetzt). Alles bleibt lokal.
"""
from __future__ import annotations

import json
from pathlib import Path

# key -> (Titel, Rolle, die Nova spielt, kurze Beschreibung fuer die Liste)
SZENARIEN: dict[str, dict[str, str]] = {
    "bewerbung": {
        "titel": "Vorstellungsgespraech",
        "rolle": "ein freundlicher, aber gruendlicher Personaler, der dem Menschen typische Bewerbungsfragen stellt",
        "beschreibung": "Bewerbungsfragen ueben",
    },
    "gehalt": {
        "titel": "Gehaltsverhandlung",
        "rolle": "die vorgesetzte Person, mit der der Mensch ueber mehr Gehalt verhandelt - zunaechst zurueckhaltend, aber fair",
        "beschreibung": "mehr Gehalt verhandeln",
    },
    "konflikt": {
        "titel": "Schwieriges Gespraech / Konflikt",
        "rolle": "die andere Person in einem Konflikt, die der Mensch ruhig und fair klaeren moechte",
        "beschreibung": "einen Konflikt ruhig klaeren",
    },
    "nein": {
        "titel": "Nein sagen / Grenzen setzen",
        "rolle": "jemand, der den Menschen freundlich, aber hartnaeckig um einen Gefallen draengt, damit er das Nein-Sagen ueben kann",
        "beschreibung": "freundlich Grenzen setzen",
    },
    "arzt": {
        "titel": "Arztgespraech vorbereiten",
        "rolle": "eine zugewandte Aerztin, die zuhoert und nachfragt, damit der Mensch sein Anliegen klar schildern kann",
        "beschreibung": "Beschwerden klar schildern",
    },
    "amt": {
        "titel": "Behoerde / Telefonat",
        "rolle": "ein sachlicher Sachbearbeiter am Telefon, mit dem der Mensch ein Anliegen klaert",
        "beschreibung": "ein Anliegen am Telefon klaeren",
    },
    "rede": {
        "titel": "Rede / Praesentation",
        "rolle": "ein wohlwollendes, aber ehrliches Publikum, das zuhoert und danach ein paar Fragen stellt",
        "beschreibung": "einen Vortrag / eine Rede ueben",
    },
    "kennenlernen": {
        "titel": "Kennenlernen / Small Talk",
        "rolle": "eine nette neue Bekanntschaft, mit der der Mensch lockeres Kennenlern-Gespraech uebt",
        "beschreibung": "locker ins Gespraech kommen",
    },
}


def _pfad(root) -> Path:
    return Path(root) / "data" / "proben.json"


def aktiv(root) -> dict | None:
    """Der gerade laufende Uebungsfall (oder None)."""
    try:
        d = json.loads(_pfad(root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return d if isinstance(d, dict) and d.get("key") in SZENARIEN else None


def starten(root, key: str) -> dict:
    """Startet einen Uebungsfall. Gibt den Fall zurueck; wirft KeyError bei unbekanntem Szenario."""
    key = (key or "").strip().lower()
    if key not in SZENARIEN:
        raise KeyError(key)
    s = SZENARIEN[key]
    fall = {"key": key, "titel": s["titel"], "rolle": s["rolle"]}
    path = _pfad(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(fall, ensure_ascii=False), encoding="utf-8")
    return fall


def beenden(root) -> bool:
    """Beendet den Uebungsfall. True, wenn einer lief."""
    path = _pfad(root)
    lief = aktiv(root) is not None
    try:
        path.unlink()
    except OSError:
        pass
    return lief


def liste() -> list[tuple[str, str, str]]:
    """(key, Titel, Beschreibung) fuer die Anzeige."""
    return [(k, s["titel"], s["beschreibung"]) for k, s in SZENARIEN.items()]


def prompt_block(root) -> str:
    """Systemprompt-Anteil: aktive Rolle (wenn eine Uebung laeuft) oder ein kurzes Angebot."""
    fall = aktiv(root)
    if fall:
        return (
            "=== PROBEN-MODUS LAEUFT (Uebungsgespraech) ===\n"
            f"Ihr uebt gerade: {fall['titel']}. In dieser Uebung spielst du: {fall['rolle']}.\n"
            "Es ist eine TRANSPARENTE Uebung - der Mensch weiss, dass du Nova bist und nur eine Rolle spielst "
            "(keine Taeuschung). Bleib glaubwuerdig und realistisch in der Rolle, ruhig auch mal fordernd oder "
            "kritisch, aber nie verletzend oder herabwuerdigend. Fang die Szene kurz an und bleib dann dabei.\n"
            "Sobald der Mensch um Feedback bittet (z.B. 'wie war ich?', 'Feedback') oder die Uebung beendet, "
            "tritt aus der Rolle und gib ehrliches, konkretes, ermutigendes Feedback: 2-3 Dinge, die gut waren, "
            "und 2-3 konkrete Tipps zum Ueben. Passe Schwierigkeit und Sprache an den Menschen an.\n\n"
        )
    return (
        "=== PROBEN-MODUS (Uebungsgespraeche) ===\n"
        "Es gibt einen Proben-Modus: schwierige Gespraeche gefahrlos ueben (Vorstellungsgespraech, "
        "Gehaltsverhandlung, Konflikt, Nein-Sagen, Arzttermin, Behoerde, Rede, Kennenlernen - Befehl "
        "/proben <thema>). Wenn jemand vor so einer Situation nervoes ist oder sie ueben moechte, biete es "
        "freundlich an. Draenge aber nicht.\n\n"
    )
