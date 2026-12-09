"""Kostenloser Tagesbrief: Uhrzeit, Wochentag/Datum, kurzes Wetter und eigene Tagesregeln.

Alles aus freien Quellen - keine Kosten, kein Schluessel:
- Zeit/Datum: die Uhr des PCs (`datetime`).
- Wetter: Open-Meteo (ohne Schluessel), ueber die vorhandenen Helfer in `tools.helfer`.
- Tagesregeln: eigene, lokal gespeicherte Zeilen.

Die eigentliche Logik (`zusammenstellen`, `begruessung`, `regeln_liste`) ist rein und testbar;
nur `wetter_zeile` greift aufs Netz zu und faellt bei Problemen still auf `None` zurueck.
"""
from __future__ import annotations

import re
import urllib.parse
from datetime import datetime

from .tools.helfer import _WMO, _json_holen

_WOCHENTAGE = ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
_MONATE = ["Januar", "Februar", "Maerz", "April", "Mai", "Juni", "Juli", "August", "September",
           "Oktober", "November", "Dezember"]


def begruessung(stunde: int) -> str:
    """Tageszeit-Gruss nach der Stunde (0-23)."""
    if 5 <= stunde < 11:
        return "Guten Morgen"
    if 11 <= stunde < 18:
        return "Guten Tag"
    if 18 <= stunde < 23:
        return "Guten Abend"
    return "Gute Nacht"


_TAGESZEIT_GRUSS = re.compile(r"\b(guten\s+morgen|guten\s+tag|guten\s+abend|gute\s+nacht)\b", re.IGNORECASE)


def gruss_korrigieren(text: str, stunde: int) -> str:
    """Netz unter vom Modell geschriebenen Meldungen (Autostart-Gruss, Proaktiv): ein Tageszeit-Gruss, der
    nicht zur Uhrzeit passt ("Guten Morgen" um 16 Uhr), wird durch den richtigen ersetzt - auch wenn ein
    schwaches Modell die Uhrzeit im Hinweis ueberliest. Gross-/Kleinschreibung des Anfangs bleibt."""
    if not text:
        return text
    richtig = begruessung(stunde)

    def tauschen(m: re.Match) -> str:
        alt = m.group(0)
        if " ".join(alt.lower().split()) == richtig.lower():
            return alt
        return richtig if alt[0].isupper() else richtig[0].lower() + richtig[1:]

    return _TAGESZEIT_GRUSS.sub(tauschen, text)


def regeln_liste(regeln: str) -> list[str]:
    """Aus dem gespeicherten Text (eine Regel je Zeile) eine saubere Liste machen."""
    return [z.strip() for z in (regeln or "").replace("\r", "\n").split("\n") if z.strip()][:30]


def wetter_zeile(ort: str, holen=None) -> str | None:
    """Kurzes aktuelles Wetter fuer den Ort (eine Zeile) oder None, wenn nichts geht.

    Nutzt Open-Meteo ohne Schluessel. `holen` ist nur fuer Tests da (ersetzt den Netzzugriff).
    """
    ort = " ".join((ort or "").split())[:80]
    if not ort:
        return None
    try:
        geo = _json_holen("https://geocoding-api.open-meteo.com/v1/search?" + urllib.parse.urlencode(
            {"name": ort, "count": 1, "language": "de", "format": "json"}), holen)
        treffer = (geo.get("results") or [None])[0]
        if not treffer:
            return None
        w = _json_holen("https://api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode({
            "latitude": treffer["latitude"], "longitude": treffer["longitude"], "timezone": "auto",
            "forecast_days": 1, "current": "temperature_2m,apparent_temperature,weather_code",
            "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max"}), holen)
        c = w.get("current") or {}
        d = w.get("daily") or {}
        name = treffer.get("name") or ort
        teile = [f"{name}: {c.get('temperature_2m')} °C",
                 _WMO.get(c.get("weather_code"), "")]
        try:
            teile.append(f"heute {d['temperature_2m_min'][0]}-{d['temperature_2m_max'][0]} °C")
        except (KeyError, IndexError, TypeError):
            pass
        try:
            regen = d["precipitation_probability_max"][0]
            if regen is not None:
                teile.append(f"Regen {regen} %")
        except (KeyError, IndexError, TypeError):
            pass
        return ", ".join(t for t in teile if t)
    except Exception:  # noqa: BLE001 - kein Netz / Dienst weg: Brief laeuft ohne Wetter weiter
        return None


def zusammenstellen(jetzt: datetime, ort: str = "", regeln: str = "", *,
                    mit_wetter: bool = True, holen=None) -> dict:
    """Baut den Tagesbrief als strukturierte Daten (fuer Panel, Chat, Vorlesen)."""
    tag = _WOCHENTAGE[jetzt.weekday()]
    datum = f"{jetzt.day}. {_MONATE[jetzt.month - 1]} {jetzt.year}"
    wetter = wetter_zeile(ort, holen) if (mit_wetter and ort) else None
    return {
        "gruss": begruessung(jetzt.hour),
        "zeit": jetzt.strftime("%H:%M"),
        "wochentag": tag,
        "datum": datum,
        "ort": ort or "",
        "wetter": wetter,
        "regeln": regeln_liste(regeln),
    }


def als_text(brief: dict) -> str:
    """Den Brief als vorlesbaren Fliesstext (Chat/Stimme)."""
    zeilen = [f"{brief['gruss']}! Es ist {brief['zeit']} Uhr am {brief['wochentag']}, {brief['datum']}."]
    if brief.get("wetter"):
        zeilen.append(f"Wetter: {brief['wetter']}.")
    regeln = brief.get("regeln") or []
    if regeln:
        zeilen.append("Heute:")
        zeilen.extend(f"  - {r}" for r in regeln)
    return "\n".join(zeilen)
