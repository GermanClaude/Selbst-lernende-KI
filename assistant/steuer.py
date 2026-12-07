"""Umsatzsteuer/MwSt fuer viele Laender ausrechnen (Richtwerte - ohne Gewaehr).

Rein und testbar: nur Rechnen, kein Datei-/Netzzugriff. Nova kann damit brutto<->netto umrechnen
oder einfach den Satz eines Landes nennen - z.B. fuer die geplante Verkaufs-/Website-Seite.

WICHTIG: Die Saetze sind Richtwerte (Stand 2026) und koennen sich aendern; fuer eine echte Rechnung
gilt der amtliche Satz. Die USA haben KEINE bundesweite Mehrwertsteuer (Sales Tax je Bundesstaat) -
darum dort Standard 0 mit Hinweis. Alles ohne Umlaute im Quelltext (ae/oe/ue)."""
from __future__ import annotations

# code -> {name, standard, ermaessigt (oder None), hinweis (optional)}. Prozentwerte.
_SAETZE: dict[str, dict] = {
    "DE": {"name": "Deutschland", "standard": 19.0, "ermaessigt": 7.0},
    "AT": {"name": "Oesterreich", "standard": 20.0, "ermaessigt": 10.0},
    "CH": {"name": "Schweiz", "standard": 8.1, "ermaessigt": 2.6},
    "FR": {"name": "Frankreich", "standard": 20.0, "ermaessigt": 5.5},
    "IT": {"name": "Italien", "standard": 22.0, "ermaessigt": 10.0},
    "ES": {"name": "Spanien", "standard": 21.0, "ermaessigt": 10.0},
    "NL": {"name": "Niederlande", "standard": 21.0, "ermaessigt": 9.0},
    "BE": {"name": "Belgien", "standard": 21.0, "ermaessigt": 6.0},
    "LU": {"name": "Luxemburg", "standard": 17.0, "ermaessigt": 8.0},
    "PT": {"name": "Portugal", "standard": 23.0, "ermaessigt": 6.0},
    "IE": {"name": "Irland", "standard": 23.0, "ermaessigt": 13.5},
    "DK": {"name": "Daenemark", "standard": 25.0, "ermaessigt": None},
    "SE": {"name": "Schweden", "standard": 25.0, "ermaessigt": 12.0},
    "FI": {"name": "Finnland", "standard": 25.5, "ermaessigt": 14.0},
    "NO": {"name": "Norwegen", "standard": 25.0, "ermaessigt": 15.0},
    "PL": {"name": "Polen", "standard": 23.0, "ermaessigt": 8.0},
    "CZ": {"name": "Tschechien", "standard": 21.0, "ermaessigt": 12.0},
    "SK": {"name": "Slowakei", "standard": 23.0, "ermaessigt": 10.0},
    "HU": {"name": "Ungarn", "standard": 27.0, "ermaessigt": 5.0},
    "RO": {"name": "Rumaenien", "standard": 19.0, "ermaessigt": 9.0},
    "GR": {"name": "Griechenland", "standard": 24.0, "ermaessigt": 13.0},
    "GB": {"name": "Vereinigtes Koenigreich", "standard": 20.0, "ermaessigt": 5.0},
    "US": {"name": "USA", "standard": 0.0, "ermaessigt": None,
           "hinweis": "keine bundesweite MwSt - Sales Tax je Bundesstaat (0-ca. 10 Prozent)"},
    "CA": {"name": "Kanada", "standard": 5.0, "ermaessigt": None,
           "hinweis": "5 Prozent GST des Bundes; je Provinz kommt PST/HST dazu"},
    "AU": {"name": "Australien", "standard": 10.0, "ermaessigt": None},
    "JP": {"name": "Japan", "standard": 10.0, "ermaessigt": 8.0},
}

# Namen/Aliasse (klein, ASCII) -> Code. Deutsch + Englisch + gaengige Kurzformen.
_ALIAS: dict[str, str] = {}
for _code, _d in _SAETZE.items():
    _ALIAS[_code.lower()] = _code
    _ALIAS[_d["name"].lower()] = _code
_ALIAS.update({
    "germany": "DE", "deutschland": "DE", "brd": "DE",
    "austria": "AT", "oesterreich": "AT", "osterreich": "AT",
    "switzerland": "CH", "schweiz": "CH",
    "france": "FR", "italy": "IT", "spain": "ES", "espana": "ES",
    "netherlands": "NL", "holland": "NL", "niederlande": "NL",
    "belgium": "BE", "luxembourg": "LU",
    "portugal": "PT", "ireland": "IE", "irland": "IE",
    "denmark": "DK", "sweden": "SE", "finland": "FI", "norway": "NO",
    "poland": "PL", "czechia": "CZ", "czech republic": "CZ", "tschechien": "CZ",
    "slovakia": "SK", "slowakei": "SK", "hungary": "HU", "ungarn": "HU",
    "romania": "RO", "rumaenien": "RO", "greece": "GR", "griechenland": "GR",
    "uk": "GB", "gb": "GB", "united kingdom": "GB", "great britain": "GB", "england": "GB",
    "usa": "US", "us": "US", "united states": "US", "amerika": "US",
    "canada": "CA", "kanada": "CA", "australia": "AU", "australien": "AU", "japan": "JP",
})


def _code_fuer(land: str) -> str | None:
    """Landangabe (Code oder Name, beliebige Gross-/Kleinschreibung) -> Laender-Code oder None."""
    return _ALIAS.get(" ".join((land or "").split()).lower())


def laender() -> list[dict]:
    """Alle unterstuetzten Laender (Code + Name + Standardsatz), nach Name sortiert."""
    return sorted(
        ({"code": c, "name": d["name"], "standard": d["standard"]} for c, d in _SAETZE.items()),
        key=lambda e: e["name"])


def satz_fuer(land: str, art: str = "standard") -> float | None:
    """MwSt-Satz (Prozent) eines Landes. art='standard' oder 'ermaessigt'. None, wenn unbekannt
    (oder kein ermaessigter Satz hinterlegt ist)."""
    code = _code_fuer(land)
    if not code:
        return None
    d = _SAETZE[code]
    if (art or "standard").lower().startswith("erm"):
        return d.get("ermaessigt")
    return d.get("standard")


def _runde(x: float) -> float:
    return round(x + 1e-9, 2)   # kleiner Zuschlag gegen 0.005-Rundungsfehler


def brutto(netto: float, land: str, art: str = "standard") -> dict:
    """Aus einem Nettobetrag den Bruttobetrag + MwSt berechnen.
    Gibt {ok, land, code, satz, netto, mwst, brutto[, hinweis]} oder {ok: False, error}."""
    code = _code_fuer(land)
    if not code:
        return {"ok": False, "error": f"Land unbekannt: '{land}'. 'laender' zeigt die unterstuetzten."}
    satz = satz_fuer(code, art)
    if satz is None:
        return {"ok": False, "error": f"Fuer {_SAETZE[code]['name']} ist kein '{art}'-Satz hinterlegt."}
    try:
        netto = float(netto)
    except (TypeError, ValueError):
        return {"ok": False, "error": "Nettobetrag ist keine Zahl."}
    mwst = _runde(netto * satz / 100.0)
    erg = {"ok": True, "land": _SAETZE[code]["name"], "code": code, "satz": satz,
           "netto": _runde(netto), "mwst": mwst, "brutto": _runde(netto + mwst)}
    if _SAETZE[code].get("hinweis"):
        erg["hinweis"] = _SAETZE[code]["hinweis"]
    return erg


def netto_aus_brutto(brutto_betrag: float, land: str, art: str = "standard") -> dict:
    """Aus einem Bruttobetrag den Nettobetrag + enthaltene MwSt herausrechnen.
    Gibt {ok, land, code, satz, brutto, mwst, netto[, hinweis]} oder {ok: False, error}."""
    code = _code_fuer(land)
    if not code:
        return {"ok": False, "error": f"Land unbekannt: '{land}'. 'laender' zeigt die unterstuetzten."}
    satz = satz_fuer(code, art)
    if satz is None:
        return {"ok": False, "error": f"Fuer {_SAETZE[code]['name']} ist kein '{art}'-Satz hinterlegt."}
    try:
        brutto_betrag = float(brutto_betrag)
    except (TypeError, ValueError):
        return {"ok": False, "error": "Bruttobetrag ist keine Zahl."}
    netto = _runde(brutto_betrag / (1.0 + satz / 100.0)) if satz else _runde(brutto_betrag)
    mwst = _runde(brutto_betrag - netto)
    erg = {"ok": True, "land": _SAETZE[code]["name"], "code": code, "satz": satz,
           "brutto": _runde(brutto_betrag), "mwst": mwst, "netto": netto}
    if _SAETZE[code].get("hinweis"):
        erg["hinweis"] = _SAETZE[code]["hinweis"]
    return erg
