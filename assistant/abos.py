"""Abo-Ueberblick + Abo-Beratung: laufende Abonnements verwalten, Kosten zusammenrechnen, an Verlaengerungen und
Kuendigungsfristen erinnern, Abos erkennen (Vorschlaege!) und vor einem Abschluss beraten.

- Verwaltung in <root>/data/abos.json: name, anbieter, preis, waehrung, intervall (monat/jahr/woche), beginn,
  naechste_verlaengerung, kuendigungsfrist_tage, quelle, notiz.
- Summen pro Monat und Jahr (je Waehrung, ohne Wechselkurse), "bald faellig" (Verlaengerung bzw. Ende der
  Kuendigungsfrist in den naechsten X Tagen).
- Erkennen: (1) installierte Programme/Store-Apps (unter Windows NUR LESEND aus der Registry; die Liste ist
  einspeisbar), (2) Mail-Betreffs/-Texte (Rechnung, "Ihr Abonnement", Verlaengerung -> Betrag + Intervall + Datum),
  (3) manuell. Erkanntes ist immer nur ein VORSCHLAG - der Mensch bestaetigt, erst dann wird eingetragen.
- Beratung (beraten): Checkliste fuer Deutschland/EU in einfacher Sprache (Widerruf, Kuendigungsbutton,
  monatlich kuendbar nach Mindestlaufzeit, Probe-Abo-Falle), Preis umgerechnet, Vor-/Nachteile, guenstigere
  Alternativen je Kategorie. Ohne Gewaehr, keine Rechtsberatung.

Kein Netz, keine Zahlungen, nichts wird gekuendigt oder abgeschlossen.
"""
from __future__ import annotations

import json
import os
import re
import threading
from datetime import date, datetime, timedelta
from pathlib import Path

INTERVALLE = ("monat", "jahr", "woche")
_DATEI = "abos.json"
_SPERRE = threading.RLock()

_UMLAUT = {"\u00e4": "ae", "\u00f6": "oe", "\u00fc": "ue", "\u00df": "ss"}


def _norm(text) -> str:
    s = str(text or "").lower()
    for k, v in _UMLAUT.items():
        s = s.replace(k, v)
    return re.sub(r"\s+", " ", s.replace("\u00a0", " ")).strip()


def _heute() -> date:
    """Heutiges Datum - eigene Funktion, damit Tests es setzen koennen."""
    return date.today()


# ================================================================== Bekannte Abo-Dienste
# muster: auf Programmnamen UND Mail-Texte (normalisiert). programm: eigenes Muster nur fuer Programmnamen (None =
# aus Programmen nicht erkennbar). sicherheit_programm: wie sicher ein installiertes Programm ein bezahltes Abo
# bedeutet (hoch/mittel/gering). ausschluss: Programmnamen, die NICHT gemeint sind (z.B. kostenlose Reader).
DIENSTE: list[dict] = [
    {"name": "Netflix", "kategorie": "video", "muster": r"netflix"},
    {"name": "Spotify", "kategorie": "musik", "muster": r"spotify"},
    {"name": "Disney+", "kategorie": "video", "muster": r"disney\s*(\+|plus)|disneyplus|disney\.37853"},
    {"name": "Amazon Prime", "kategorie": "video",
     "muster": r"amazon prime|prime[- ]?video|prime[- ]?mitgliedschaft|primevideo|amazonvideo"},
    {"name": "Adobe Creative Cloud", "kategorie": "kreativ", "sicherheit_programm": "hoch",
     "muster": r"creative cloud|adobe (photoshop|premiere|illustrator|after effects|lightroom|indesign|audition)",
     "ausschluss": r"elements|reader"},
    {"name": "Microsoft 365", "kategorie": "office", "sicherheit_programm": "hoch",
     "muster": r"microsoft 365|office 365", "ausschluss": r"officehub"},
    {"name": "Xbox Game Pass", "kategorie": "spiele", "muster": r"game ?pass", "programm": None},
    {"name": "PlayStation Plus", "kategorie": "spiele", "muster": r"playstation ?plus|ps ?plus\b",
     "sicherheit_programm": "gering"},
    {"name": "YouTube Premium", "kategorie": "video", "muster": r"youtube (music )?premium", "programm": None},
    {"name": "Apple Music", "kategorie": "musik", "muster": r"apple music|applemusicwin",
     "sicherheit_programm": "gering"},
    {"name": "Apple TV+", "kategorie": "video", "muster": r"apple ?tv\s*\+|apple tv plus|appletv",
     "sicherheit_programm": "gering"},
    {"name": "Apple One", "kategorie": "cloud", "muster": r"apple one\b", "programm": None},
    {"name": "iCloud+", "kategorie": "cloud", "muster": r"icloud", "sicherheit_programm": "gering"},
    {"name": "DAZN", "kategorie": "sport", "muster": r"\bdazn\b", "sicherheit_programm": "hoch"},
    {"name": "Sky / WOW", "kategorie": "video", "sicherheit_programm": "hoch",
     "muster": r"\bsky (go|ticket|q|stream|deutschland|x)\b|\bwow\b ?(tv|abo|premium|filme|serien|live-?sport)|"
               r"wowtv|skyticket"},
    {"name": "Audible", "kategorie": "hoerbuch", "muster": r"audible"},
    {"name": "Dropbox", "kategorie": "cloud", "muster": r"dropbox", "sicherheit_programm": "gering"},
    {"name": "Google One", "kategorie": "cloud", "muster": r"google one|google ai (pro|premium|ultra)|gemini advanced",
     "programm": r"google one"},
    {"name": "ChatGPT Plus", "kategorie": "ki", "muster": r"chatgpt (plus|pro|team)|openai.{0,40}(plus|abonnement|"
     r"subscription|rechnung|receipt|invoice)", "programm": r"chatgpt", "sicherheit_programm": "gering"},
    {"name": "Claude Pro", "kategorie": "ki", "muster": r"claude (pro|max|team)|anthropic",
     "programm": r"^claude$|anthropic", "sicherheit_programm": "gering"},
    {"name": "NordVPN", "kategorie": "vpn", "muster": r"nordvpn|nord ?security", "sicherheit_programm": "hoch"},
    {"name": "ExpressVPN", "kategorie": "vpn", "muster": r"expressvpn", "sicherheit_programm": "hoch"},
    {"name": "Surfshark", "kategorie": "vpn", "muster": r"surfshark", "sicherheit_programm": "hoch"},
    {"name": "CyberGhost", "kategorie": "vpn", "muster": r"cyberghost", "sicherheit_programm": "hoch"},
    {"name": "Proton", "kategorie": "vpn", "muster": r"proton ?(vpn|mail|pass|drive|unlimited)",
     "sicherheit_programm": "gering"},
    {"name": "Paramount+", "kategorie": "video", "muster": r"paramount\s*(\+|plus)"},
    {"name": "RTL+", "kategorie": "video", "muster": r"rtl\s*(\+|plus)\b"},
    {"name": "Joyn PLUS+", "kategorie": "video", "muster": r"joyn ?plus"},
    {"name": "MagentaTV", "kategorie": "video", "muster": r"magenta ?tv"},
    {"name": "Crunchyroll", "kategorie": "video", "muster": r"crunchyroll"},
    {"name": "Deezer", "kategorie": "musik", "muster": r"deezer"},
    {"name": "Tidal", "kategorie": "musik", "muster": r"\btidal\b"},
    {"name": "Amazon Music Unlimited", "kategorie": "musik", "muster": r"amazon music unlimited", "programm": None},
    {"name": "Kindle Unlimited", "kategorie": "hoerbuch", "muster": r"kindle unlimited", "programm": None},
    {"name": "Storytel", "kategorie": "hoerbuch", "muster": r"storytel"},
    {"name": "BookBeat", "kategorie": "hoerbuch", "muster": r"bookbeat"},
    {"name": "EA Play", "kategorie": "spiele", "muster": r"\bea play\b"},
    {"name": "Ubisoft+", "kategorie": "spiele", "muster": r"ubisoft\s*(\+|plus)"},
    {"name": "Nintendo Switch Online", "kategorie": "spiele", "muster": r"nintendo switch online", "programm": None},
    {"name": "Norton", "kategorie": "virenschutz", "muster": r"\bnorton\b", "sicherheit_programm": "mittel"},
    {"name": "McAfee", "kategorie": "virenschutz", "muster": r"mcafee", "sicherheit_programm": "mittel"},
    {"name": "Kaspersky", "kategorie": "virenschutz", "muster": r"kaspersky", "sicherheit_programm": "mittel"},
    {"name": "Bitdefender", "kategorie": "virenschutz", "muster": r"bitdefender", "sicherheit_programm": "mittel"},
    {"name": "1Password", "kategorie": "passwort", "muster": r"1password", "sicherheit_programm": "hoch"},
    {"name": "LastPass", "kategorie": "passwort", "muster": r"lastpass", "sicherheit_programm": "gering"},
    {"name": "Canva Pro", "kategorie": "kreativ", "muster": r"canva (pro|teams)", "programm": r"\bcanva\b",
     "sicherheit_programm": "gering"},
    {"name": "Duolingo Super", "kategorie": "lernen", "muster": r"duolingo (super|plus|max)", "programm": None},
    {"name": "GitHub Copilot", "kategorie": "ki", "muster": r"github copilot|copilot pro", "programm": None},
    {"name": "Perplexity Pro", "kategorie": "ki", "muster": r"perplexity (pro|max)", "programm": r"perplexity",
     "sicherheit_programm": "gering"},
    {"name": "Midjourney", "kategorie": "ki", "muster": r"midjourney", "programm": None},
    {"name": "LinkedIn Premium", "kategorie": "sonstiges", "muster": r"linkedin premium", "programm": None},
    {"name": "Readly", "kategorie": "lesen", "muster": r"readly"},
    {"name": "Zoom", "kategorie": "office", "muster": r"zoom (pro|workplace|one|business)", "programm": None},
    {"name": "Evernote", "kategorie": "office", "muster": r"evernote", "sicherheit_programm": "gering"},
]
for _d in DIENSTE:
    _d["_re"] = re.compile(_d["muster"], re.IGNORECASE)
    prog = _d.get("programm", _d["muster"])
    _d["_re_prog"] = re.compile(prog, re.IGNORECASE) if prog else None
    _d["_re_aus"] = re.compile(_d["ausschluss"], re.IGNORECASE) if _d.get("ausschluss") else None


def dienst_finden(text) -> dict | None:
    """Welcher bekannte Abo-Dienst steckt in einem Namen/Text? (fuer Kategorie und Erkennung)."""
    t = _norm(text)
    for d in DIENSTE:
        if d["_re"].search(t) and not (d["_re_aus"] and d["_re_aus"].search(t)):
            return d
    return None


# ================================================================== Werte lesen
def intervall_normalisieren(wert) -> str | None:
    t = _norm(wert).strip(" .")
    if not t:
        return None
    if re.fullmatch(r"(pro |je |im |per |/)?(monat|monatlich|mtl|monthly|month|mo|m|monate|30 tage)", t):
        return "monat"
    if re.fullmatch(r"(pro |je |im |per |/)?(jahr|jaehrlich|jahres\w*|year|yearly|annual|annually|j|p\.?a|"
                    r"12 monate|365 tage)", t):
        return "jahr"
    if re.fullmatch(r"(pro |je |per |/)?(woche|woechentlich|weekly|week|w|7 tage)", t):
        return "woche"
    return None


def preis_lesen(wert) -> float | None:
    """12.99 / "12,99 EUR" / "1.299,00" / "9.99$" -> float (None, wenn kein Preis erkennbar)."""
    if wert is None or isinstance(wert, bool):
        return None
    if isinstance(wert, (int, float)):
        return round(float(wert), 2) if wert >= 0 else None
    m = re.search(r"\d[\d.,']*", str(wert))
    if not m:
        return None
    return _zahl(m.group(0))


def _zahl(roh: str) -> float | None:
    z = roh.replace("'", "").strip(".,")
    if "," in z and "." in z:
        if z.rfind(",") > z.rfind("."):
            z = z.replace(".", "").replace(",", ".")
        else:
            z = z.replace(",", "")
    elif "," in z:
        teile = z.split(",")
        z = z.replace(",", ".") if len(teile) == 2 and len(teile[1]) in (1, 2) else z.replace(",", "")
    elif "." in z:
        teile = z.split(".")
        if not (len(teile) == 2 and len(teile[1]) in (1, 2)):
            z = z.replace(".", "")
    try:
        wert = float(z)
    except ValueError:
        return None
    return round(wert, 2) if wert >= 0 else None


_MONATE = {"januar": 1, "jan": 1, "january": 1, "februar": 2, "feb": 2, "february": 2, "maerz": 3, "marz": 3,
           "mrz": 3, "march": 3, "mar": 3, "april": 4, "apr": 4, "mai": 5, "may": 5, "juni": 6, "jun": 6, "june": 6,
           "juli": 7, "jul": 7, "july": 7, "august": 8, "aug": 8, "september": 9, "sep": 9, "sept": 9,
           "oktober": 10, "okt": 10, "october": 10, "oct": 10, "november": 11, "nov": 11, "dezember": 12, "dez": 12,
           "december": 12, "dec": 12}
_MONATSNAMEN = "|".join(sorted(_MONATE, key=len, reverse=True))
_DATUM_ISO = re.compile(r"\b(\d{4})-(\d{1,2})-(\d{1,2})\b")
_DATUM_DE = re.compile(r"\b(\d{1,2})\.(\d{1,2})\.(\d{2,4})?")
_DATUM_DE_TEXT = re.compile(r"\b(\d{1,2})\.?\s+(" + _MONATSNAMEN + r")\.?\s+(\d{4})\b")
_DATUM_EN_TEXT = re.compile(r"\b(" + _MONATSNAMEN + r")\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(\d{4})\b")


def _datum_bauen(j: int, m: int, t: int) -> date | None:
    try:
        return date(j, m, t)
    except ValueError:
        return None


def datum_lesen(wert, heute: date | None = None) -> date | None:
    """'2027-01-15', '15.01.2027', '15.01.27', '15.01.' (naechstes Vorkommen), '15. Januar 2027',
    'January 15, 2027' -> date. None, wenn nichts erkennbar."""
    if isinstance(wert, datetime):
        return wert.date()
    if isinstance(wert, date):
        return wert
    t = _norm(wert)
    if not t:
        return None
    m = _DATUM_ISO.search(t)
    if m:
        return _datum_bauen(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    m = _DATUM_DE_TEXT.search(t)
    if m:
        return _datum_bauen(int(m.group(3)), _MONATE[m.group(2)], int(m.group(1)))
    m = _DATUM_EN_TEXT.search(t)
    if m:
        return _datum_bauen(int(m.group(3)), _MONATE[m.group(1)], int(m.group(2)))
    m = _DATUM_DE.search(t)
    if m:
        tag, monat, jahr = int(m.group(1)), int(m.group(2)), m.group(3)
        if jahr:
            j = int(jahr)
            j = j + 2000 if j < 100 else j
            return _datum_bauen(j, monat, tag)
        h = heute or _heute()
        d = _datum_bauen(h.year, monat, tag)
        if d is not None and d < h:
            d = _datum_bauen(h.year + 1, monat, tag)
        return d
    return None


def _plus_monate(d: date, n: int) -> date:
    monat_index = d.month - 1 + n
    jahr, monat = d.year + monat_index // 12, monat_index % 12 + 1
    for tag in (d.day, 30, 29, 28):
        try:
            return date(jahr, monat, min(d.day, tag))
        except ValueError:
            continue
    return date(jahr, monat, 28)


def _plus_intervall(d: date, intervall: str, k: int) -> date:
    if intervall == "jahr":
        return _plus_monate(d, 12 * k)
    if intervall == "woche":
        return d + timedelta(weeks=k)
    return _plus_monate(d, k)


def geld(betrag: float | None, waehrung: str = "EUR") -> str:
    """12.5 -> '12,50 \u20ac' (andere Waehrungen mit Kuerzel)."""
    if betrag is None:
        return "?"
    s = f"{betrag:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"{s} \u20ac" if (waehrung or "EUR").upper() == "EUR" else f"{s} {waehrung.upper()}"


def _datum_text(d: date | None) -> str:
    return d.strftime("%d.%m.%Y") if d else ""


# ================================================================== Speicher
def _pfad(root) -> Path:
    return Path(root) / "data" / _DATEI


def _laden(root) -> list[dict]:
    try:
        daten = json.loads(_pfad(root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    abos = daten.get("abos") if isinstance(daten, dict) else daten
    return [a for a in (abos or []) if isinstance(a, dict) and a.get("name")]


def _speichern(root, abos: list[dict]) -> None:
    p = _pfad(root)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps({"abos": abos}, ensure_ascii=False, indent=1), encoding="utf-8")
    os.replace(tmp, p)


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", _norm(name)).strip("-") or "abo"


def liste(root) -> list[dict]:
    with _SPERRE:
        return _laden(root)


def finden(root, name_oder_id: str) -> dict | None:
    ziel = _norm(name_oder_id)
    for a in liste(root):
        if ziel in (_norm(a.get("name")), str(a.get("id", ""))):
            return a
    return None


def hinzufuegen(root, name: str, anbieter: str = "", preis=None, waehrung: str = "EUR", intervall=None,
                beginn="", naechste_verlaengerung="", kuendigungsfrist_tage=0, quelle: str = "manuell",
                notiz: str = "") -> dict:
    """Abo eintragen - oder ein gleichnamiges aktualisieren (nur die angegebenen Felder).
    Rueckgabe: {ok, abo, neu} bzw. {ok: False, error}."""
    name = re.sub(r"\s+", " ", str(name or "")).strip()[:80]
    if not name:
        return {"ok": False, "error": "Bitte einen Namen f\u00fcr das Abo angeben (z. B. \u201eNetflix\u201c)."}
    iv = intervall_normalisieren(intervall) if intervall not in (None, "") else None
    if intervall not in (None, "") and iv is None:
        return {"ok": False, "error": "Intervall bitte als monat, jahr oder woche angeben."}
    p = preis_lesen(preis) if preis not in (None, "") else None
    if preis not in (None, "") and p is None:
        return {"ok": False, "error": "Den Preis konnte ich nicht lesen (z. B. 12,99)."}
    b = datum_lesen(beginn) if beginn else None
    if beginn and b is None:
        return {"ok": False, "error": "Das Beginn-Datum konnte ich nicht lesen (z. B. 15.01.2026)."}
    nv = datum_lesen(naechste_verlaengerung) if naechste_verlaengerung else None
    if naechste_verlaengerung and nv is None:
        return {"ok": False, "error": "Das Verl\u00e4ngerungs-Datum konnte ich nicht lesen (z. B. 15.01.2027)."}
    try:
        frist = max(0, min(int(kuendigungsfrist_tage or 0), 730))
    except (TypeError, ValueError):
        return {"ok": False, "error": "K\u00fcndigungsfrist bitte in Tagen angeben (z. B. 30)."}
    waehrung = (str(waehrung or "EUR").strip().upper() or "EUR")[:4]
    if waehrung in ("\u20ac", "EURO"):
        waehrung = "EUR"
    elif waehrung == "$":
        waehrung = "USD"
    with _SPERRE:
        abos = _laden(root)
        alt = next((a for a in abos if _norm(a.get("name")) == _norm(name)), None)
        if alt is not None:
            if anbieter:
                alt["anbieter"] = str(anbieter)[:80]
            if p is not None:
                alt["preis"] = p
            if preis not in (None, "") or waehrung != "EUR":
                alt["waehrung"] = waehrung
            if iv:
                alt["intervall"] = iv
            if b:
                alt["beginn"] = b.isoformat()
            if nv:
                alt["naechste_verlaengerung"] = nv.isoformat()
            if kuendigungsfrist_tage not in (None, "", 0):
                alt["kuendigungsfrist_tage"] = frist
            if notiz:
                alt["notiz"] = str(notiz)[:300]
            alt["aktualisiert"] = _heute().isoformat()
            _speichern(root, abos)
            return {"ok": True, "abo": dict(alt), "neu": False}
        vergeben = {a.get("id") for a in abos}
        abo_id, n = _slug(name), 2
        while abo_id in vergeben:
            abo_id, n = f"{_slug(name)}-{n}", n + 1
        d = dienst_finden(name) or dienst_finden(anbieter)
        abo = {"id": abo_id, "name": name, "anbieter": str(anbieter or "")[:80], "preis": p, "waehrung": waehrung,
               "intervall": iv or "monat", "beginn": b.isoformat() if b else "",
               "naechste_verlaengerung": nv.isoformat() if nv else "", "kuendigungsfrist_tage": frist,
               "quelle": str(quelle or "manuell")[:20], "notiz": str(notiz or "")[:300],
               "kategorie": d["kategorie"] if d else "", "angelegt": _heute().isoformat()}
        abos.append(abo)
        _speichern(root, abos)
        return {"ok": True, "abo": dict(abo), "neu": True}


def entfernen(root, name_oder_id: str) -> bool:
    ziel = _norm(name_oder_id)
    with _SPERRE:
        abos = _laden(root)
        rest = [a for a in abos if ziel not in (_norm(a.get("name")), str(a.get("id", "")))]
        if len(rest) == len(abos):
            return False
        _speichern(root, rest)
        return True


# ================================================================== Rechnen
def monatspreis(abo: dict) -> float | None:
    p = preis_lesen(abo.get("preis"))
    if p is None:
        return None
    iv = abo.get("intervall") or "monat"
    if iv == "jahr":
        return round(p / 12, 2)
    if iv == "woche":
        return round(p * 52 / 12, 2)
    return p


def jahrespreis(abo: dict) -> float | None:
    p = preis_lesen(abo.get("preis"))
    if p is None:
        return None
    iv = abo.get("intervall") or "monat"
    if iv == "jahr":
        return p
    if iv == "woche":
        return round(p * 52, 2)
    return round(p * 12, 2)


def summen(abos: list[dict]) -> dict:
    """{'je_waehrung': {'EUR': {'monat', 'jahr', 'anzahl'}}, 'anzahl', 'ohne_preis'} - ohne Wechselkurse."""
    je: dict[str, dict] = {}
    ohne = 0
    for a in abos:
        jp = jahrespreis(a)
        if jp is None:
            ohne += 1
            continue
        w = (a.get("waehrung") or "EUR").upper()
        z = je.setdefault(w, {"monat": 0.0, "jahr": 0.0, "anzahl": 0})
        z["jahr"] = round(z["jahr"] + jp, 2)
        z["monat"] = round(z["jahr"] / 12, 2)
        z["anzahl"] += 1
    return {"je_waehrung": je, "anzahl": len(abos), "ohne_preis": ohne}


def naechster_termin(abo: dict, heute: date | None = None) -> date | None:
    """Naechste Verlaengerung ab heute (heute zaehlt mit). Liegt das gespeicherte Datum in der Vergangenheit, wird
    im Intervall weitergezaehlt - immer vom Ursprungsdatum aus (kein Wandern vom 31. auf den 28.)."""
    h = heute or _heute()
    iv = abo.get("intervall") or "monat"
    anker = datum_lesen(abo.get("naechste_verlaengerung"))
    k = 0
    if anker is None:
        anker = datum_lesen(abo.get("beginn"))
        if anker is None:
            return None
        k = 1
    d = _plus_intervall(anker, iv, k)
    schritte = 0
    while d < h and schritte < 5000:
        k += 1
        schritte += 1
        d = _plus_intervall(anker, iv, k)
    return d


def bald_faellig(root=None, tage: int = 14, heute: date | None = None, abos: list[dict] | None = None) -> list[dict]:
    """Abos, deren Verlaengerung oder Kuendigungsfrist-Ende in den naechsten `tage` Tagen liegt (dringendstes
    zuerst). Je Eintrag: abo, verlaengerung, tage_bis_verlaengerung, kuendigen_bis, tage_bis_kuendigen, hinweis."""
    h = heute or _heute()
    tage = max(0, int(tage or 0))
    eintraege = abos if abos is not None else liste(root)
    aus = []
    for a in eintraege:
        termin = naechster_termin(a, h)
        if termin is None:
            continue
        frist = int(a.get("kuendigungsfrist_tage") or 0)
        kuendigen_bis = termin - timedelta(days=frist) if frist > 0 else None
        bis_termin = (termin - h).days
        bis_kuendigen = (kuendigen_bis - h).days if kuendigen_bis else None
        relevant = bis_termin <= tage or (bis_kuendigen is not None and 0 <= bis_kuendigen <= tage)
        if not relevant:
            continue
        preis = geld(preis_lesen(a.get("preis")), a.get("waehrung") or "EUR") if a.get("preis") is not None else ""
        if bis_termin == 0:
            wann = "heute"
        elif bis_termin == 1:
            wann = "morgen"
        else:
            wann = f"in {bis_termin} Tagen"
        hinweis = f"{a['name']} verl\u00e4ngert sich {wann} (am {_datum_text(termin)})" + (f" f\u00fcr {preis}" if preis else "")
        if bis_kuendigen is not None:
            if bis_kuendigen < 0:
                hinweis += (". Die K\u00fcndigungsfrist f\u00fcr diesen Termin ist schon vorbei \u2013 k\u00fcndigen geht "
                            "dann erst zum n\u00e4chsten Termin.")
            elif bis_kuendigen == 0:
                hinweis += ". Heute ist der letzte Tag zum K\u00fcndigen!"
            else:
                hinweis += f". K\u00fcndigen bis sp\u00e4testens {_datum_text(kuendigen_bis)} (noch {bis_kuendigen} Tage)."
        else:
            hinweis += "."
        offen = bis_kuendigen if (bis_kuendigen is not None and bis_kuendigen >= 0) else None
        dringlich = min(x for x in (bis_termin, offen) if x is not None)
        aus.append({"abo": a, "verlaengerung": termin.isoformat(), "tage_bis_verlaengerung": bis_termin,
                    "kuendigen_bis": kuendigen_bis.isoformat() if kuendigen_bis else "",
                    "tage_bis_kuendigen": bis_kuendigen, "hinweis": hinweis, "_sort": dringlich})
    aus.sort(key=lambda e: e.pop("_sort"))
    return aus


# ================================================================== Erkennen
def installierte_programme(*, auch_im_testlauf: bool = False) -> list[str]:
    """Namen installierter Programme und Store-Apps - unter Windows NUR LESEND aus der Registry (Uninstall-Schluessel
    + Paketnamen der Store-Apps). Sonst und im Testlauf: leere Liste. Nichts wird geaendert oder gestartet."""
    if os.name != "nt":
        return []
    if os.environ.get("NOVA_TESTLAUF") and not auch_im_testlauf:
        return []
    try:
        import winreg
    except ImportError:
        return []
    namen: set[str] = set()
    uninstall = r"Software\Microsoft\Windows\CurrentVersion\Uninstall"
    wurzeln = [(winreg.HKEY_LOCAL_MACHINE, uninstall),
               (winreg.HKEY_LOCAL_MACHINE, r"Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall"),
               (winreg.HKEY_CURRENT_USER, uninstall)]
    for hive, pfad in wurzeln:
        try:
            with winreg.OpenKey(hive, pfad, 0, winreg.KEY_READ) as schluessel:
                for i in range(5000):
                    try:
                        unter = winreg.EnumKey(schluessel, i)
                    except OSError:
                        break
                    try:
                        with winreg.OpenKey(schluessel, unter, 0, winreg.KEY_READ) as k:
                            wert, _typ = winreg.QueryValueEx(k, "DisplayName")
                            if isinstance(wert, str) and wert.strip():
                                namen.add(wert.strip()[:120])
                    except OSError:
                        continue
        except OSError:
            continue
    pakete = (r"Software\Classes\Local Settings\Software\Microsoft\Windows\CurrentVersion\AppModel\Repository"
              r"\Packages")
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, pakete, 0, winreg.KEY_READ) as schluessel:
            for i in range(5000):
                try:
                    unter = winreg.EnumKey(schluessel, i)
                except OSError:
                    break
                namen.add(unter.split("_")[0][:120])      # z.B. "4DF9E0F8.Netflix"
    except OSError:
        pass
    return sorted(namen)


_ABO_WORT = re.compile(r"abonnement|\babo\b|abos\b|mitgliedschaft|membership|subscription|verlaengerung|verlaengert|"
                       r"\brenew|wiederkehrend|recurring|probezeitraum|testzeitraum|testphase|probeabo|probe-abo|"
                       r"free trial|kostenlos testen|premium-?(abo|tarif|plan)|\bplan\b|\btarif\b")
_BELEG_WORT = re.compile(r"rechnung|invoice|receipt|beleg|quittung|zahlungsbestaetigung|zahlung|payment|abgebucht|"
                         r"abbuchung|bestaetigung|confirmation|charged|billing|abrechnung")
_GEKUENDIGT = re.compile(r"(abo|abonnement|mitgliedschaft|vertrag|subscription|membership)\w*\b.{0,40}"
                         r"(gekuendigt|storniert|wurde beendet|cancel+ed|has ended)|kuendigungsbestaetigung|"
                         r"kuendigung (ist )?eingegangen|cancel+ation confirm")
_PROBE = re.compile(r"probe(abo|zeitraum|monat|phase|-abo)|testzeitraum|testphase|gratis-?monat|kostenlos(e|en)? "
                    r"(test|probe)|free trial|trial (period|ends)")
_BETRAG = re.compile(
    r"(?P<w1>\u20ac|eur\b|euro\b|usd\b|us\$|\$|chf\b|\u00a3|gbp\b)\s?(?P<z1>\d{1,5}(?:[.,']\d{3})*(?:[.,]\d{1,2})?)"
    r"|(?P<z2>\d{1,5}(?:[.,']\d{3})*(?:[.,]\d{1,2})?)\s?(?P<w2>\u20ac|eur\b|euro\b|usd\b|\$|chf\b|\u00a3|gbp\b)",
    re.IGNORECASE)
_IV_MONAT = re.compile(r"(pro|je|im|per|/|a)\s?(monat|month|mo\b|mtl)|monatlich|monthly|jeden monat|mtl\.")
_IV_JAHR = re.compile(r"(pro|je|im|per|/)\s?(jahr|year|yr\b)|jaehrlich|yearly|annual|jahresabo|jahresmitgliedschaft|"
                      r"12 monate|12-monats|jahrespreis")
_IV_WOCHE = re.compile(r"(pro|je|per|/)\s?(woche|week|wk\b)|woechentlich|weekly")
_DATUM_ROH = (r"(\d{4}-\d{1,2}-\d{1,2}|\d{1,2}\.\d{1,2}\.(?:\d{2,4})?|\d{1,2}\.?\s+(?:" + _MONATSNAMEN + r")\.?\s+\d{4}|"
              r"(?:" + _MONATSNAMEN + r")\.?\s+\d{1,2}(?:st|nd|rd|th)?,?\s+\d{4})")
_VERLAENGERUNG_DATUM = re.compile(
    r"(verlaengert sich|verlaengerung|naechste (zahlung|abbuchung|abrechnung|rechnung|belastung)|"
    r"wird (am )?\S{0,12} ?(abgebucht|verlaengert|belastet)|renews?( on)?|next (billing|payment|charge)( date)?|"
    r"abrechnungsdatum|endet am|laeuft (bis|ab)|gueltig bis|probezeitraum endet|testzeitraum endet|testphase endet|"
    r"trial ends|bis zum)\D{0,25}" + _DATUM_ROH)
_DATUM_VOR_WORT = re.compile(_DATUM_ROH + r"\D{0,25}(abgebucht|verlaengert|belastet|eingezogen|erneuert)")
_FRIST = re.compile(r"kuendigungsfrist\D{0,25}(\d{1,3})\s*(tag|woche|monat)|(\d{1,3})\s*(tage|wochen|monate?)\s+vor "
                    r"(ablauf|ende|der verlaengerung|verlaengerung)")
_NAME_GENERISCH = re.compile(
    r"(?i:ihr|ihre|dein|deine|your)\s+([A-Z0-9][\w+&.]{1,30}(?:\s[A-Z0-9][\w+&.]{1,20})?)[-\s]"
    r"(?i:abonnement|abo|mitgliedschaft|subscription|membership|premium)\b"
    r"|(?i:abonnement|abo|mitgliedschaft|subscription|membership)\s+(?i:bei|f\u00fcr|fuer|von|for|to|with)\s+"
    r"([A-Z0-9][\w+&.-]{1,30}(?:\s[A-Z0-9][\w+&.-]{1,20})?)")
_WAEHRUNG = {"\u20ac": "EUR", "eur": "EUR", "euro": "EUR", "usd": "USD", "us$": "USD", "$": "USD", "chf": "CHF",
             "\u00a3": "GBP", "gbp": "GBP"}


def _betrag_und_intervall(text_roh: str) -> tuple[float | None, str, str | None]:
    """(preis, waehrung, intervall) aus einem Mail-Text. Bevorzugt den Betrag, neben dem ein Intervall steht."""
    kandidaten = []
    for m in _BETRAG.finditer(text_roh):
        roh_zahl = m.group("z1") or m.group("z2")
        w = _WAEHRUNG.get((m.group("w1") or m.group("w2") or "").lower(), "EUR")
        wert = _zahl(roh_zahl)
        if wert is None or wert <= 0 or wert > 5000:
            continue
        umgebung = _norm(text_roh[max(0, m.start() - 30): m.end() + 30])
        iv = ("monat" if _IV_MONAT.search(umgebung) else "jahr" if _IV_JAHR.search(umgebung)
              else "woche" if _IV_WOCHE.search(umgebung) else None)
        kandidaten.append((wert, w, iv))
    mit_iv = [k for k in kandidaten if k[2]]
    if mit_iv:
        return mit_iv[0]
    norm = _norm(text_roh)
    iv_text = ("monat" if _IV_MONAT.search(norm) else "jahr" if _IV_JAHR.search(norm)
               else "woche" if _IV_WOCHE.search(norm) else None)
    if kandidaten:
        return kandidaten[0][0], kandidaten[0][1], iv_text
    return None, "EUR", iv_text


def _mail_text(eintrag) -> tuple[str, str]:
    """Mail als (text, absender-name) - Eintraege sind Strings oder {betreff, von, text}."""
    if isinstance(eintrag, dict):
        teile = [str(eintrag.get(k) or "") for k in ("betreff", "von", "text")]
        von = str(eintrag.get("von") or "")
        name = re.sub(r"\s*<[^>]*>\s*", "", von).strip().strip('"') if von else ""
        return "\n".join(t for t in teile if t), name
    return str(eintrag or ""), ""


def aus_mail(eintrag, heute: date | None = None) -> dict | None:
    """Ein Abo-Vorschlag aus EINER Mail (oder None). Nur Vorschlag - nichts wird gespeichert."""
    roh, absender_name = _mail_text(eintrag)
    roh = roh[:20000]
    norm = _norm(roh)
    if not norm or _GEKUENDIGT.search(norm):
        return None
    dienst = dienst_finden(roh)
    abo_wort = bool(_ABO_WORT.search(norm))
    beleg = bool(_BELEG_WORT.search(norm))
    preis, waehrung, iv = _betrag_und_intervall(roh)
    name = dienst["name"] if dienst else ""
    if dienst:
        if not (abo_wort or (beleg and (preis is not None or iv))):
            return None                 # nur erwaehnt (z.B. "Neu auf Netflix"), kein Abo-Beleg
    else:
        if not (abo_wort and (preis is not None or iv)):
            return None
        m = _NAME_GENERISCH.search(roh)
        name = (m.group(1) or m.group(2)).strip() if m else absender_name
        name = re.sub(r"\s+", " ", name or "").strip(" -.:")[:60]
        if not name:
            return None
    termin = None
    m = _VERLAENGERUNG_DATUM.search(norm)
    if m:
        termin = datum_lesen(m.group(m.lastindex), heute)
    else:
        m = _DATUM_VOR_WORT.search(norm)
        if m:
            termin = datum_lesen(m.group(1), heute)
    frist = 0
    m = _FRIST.search(norm)
    if m:
        zahl, einheit = (m.group(1), m.group(2)) if m.group(1) else (m.group(3), m.group(4))
        frist = int(zahl) * (7 if einheit.startswith("woche") else 30 if einheit.startswith("monat") else 1)
    probe = bool(_PROBE.search(norm))
    sicher = "hoch" if (dienst and preis is not None and (iv or abo_wort)) else ("mittel" if dienst or preis else "gering")
    hinweise = []
    if probe:
        hinweise.append("Probe-Abo \u2013 l\u00e4uft es aus, wird es oft automatisch kostenpflichtig.")
    return {"name": name, "anbieter": dienst["name"] if dienst else (absender_name or name),
            "kategorie": dienst["kategorie"] if dienst else "", "preis": preis,
            "waehrung": waehrung if preis is not None else "EUR", "intervall": iv,
            "naechste_verlaengerung": termin.isoformat() if termin else "", "kuendigungsfrist_tage": frist,
            "quelle": "mail", "sicherheit": sicher, "probe": probe, "hinweise": hinweise}


def aus_programmen(programme: list[str]) -> list[dict]:
    """Abo-Vorschlaege aus Programm-/App-Namen. Nur Vorschlaege: ein installiertes Programm heisst nicht sicher,
    dass ein bezahltes Abo laeuft."""
    aus: dict[str, dict] = {}
    for prog in programme or []:
        t = _norm(prog)
        for d in DIENSTE:
            rp = d["_re_prog"]
            if rp is None or not rp.search(t) or (d["_re_aus"] and d["_re_aus"].search(t)):
                continue
            if d["name"] in aus:
                break
            aus[d["name"]] = {
                "name": d["name"], "anbieter": d["name"], "kategorie": d["kategorie"], "preis": None,
                "waehrung": "EUR", "intervall": None, "naechste_verlaengerung": "", "kuendigungsfrist_tage": 0,
                "quelle": "programme", "sicherheit": d.get("sicherheit_programm", "mittel"), "probe": False,
                "hinweise": [f"Gefunden als installiertes Programm/App \u201e{str(prog)[:60]}\u201c \u2013 hei\u00dft nicht "
                             "sicher, dass ein bezahltes Abo l\u00e4uft."],
            }
            break
    return list(aus.values())


def erkennen(root=None, *, programme: list[str] | None = None, mails: list | None = None,
             programme_fn=None, heute: date | None = None) -> list[dict]:
    """Abo-VORSCHLAEGE aus Programmen und Mails sammeln (zusammengefuehrt je Dienst). Nichts wird gespeichert -
    der Mensch bestaetigt, dann traegt 'hinzufuegen' ein. programme: fertige Liste; sonst programme_fn() (z.B.
    installierte_programme). Bereits eingetragene Abos sind mit 'schon_eingetragen' markiert."""
    if programme is None and callable(programme_fn):
        try:
            programme = list(programme_fn() or [])
        except Exception:  # noqa: BLE001 - Registry/Fremdfunktion darf das Erkennen nie abbrechen
            programme = []
    vorschlaege: dict[str, dict] = {}
    for v in aus_programmen(programme or []):
        vorschlaege[_norm(v["name"])] = v
    rang = {"gering": 0, "mittel": 1, "hoch": 2}
    for eintrag in (mails or [])[:500]:
        v = aus_mail(eintrag, heute)
        if v is None:
            continue
        key = _norm(v["name"])
        alt = vorschlaege.get(key)
        if alt is None:
            vorschlaege[key] = v
            continue
        # zusammenfuehren: fehlende Angaben ergaenzen, Mail-Angaben schlagen Programm-Angaben
        for feld in ("preis", "intervall", "naechste_verlaengerung", "kuendigungsfrist_tage"):
            if v.get(feld) and not alt.get(feld):
                alt[feld] = v[feld]
                if feld == "preis":
                    alt["waehrung"] = v["waehrung"]
        alt["probe"] = bool(alt.get("probe") or v.get("probe"))
        alt["hinweise"] = list(dict.fromkeys(alt.get("hinweise", []) + v.get("hinweise", [])))
        if alt["quelle"] != v["quelle"]:
            alt["quelle"] = "programme+mail"
        if rang.get(v["sicherheit"], 0) > rang.get(alt["sicherheit"], 0):
            alt["sicherheit"] = v["sicherheit"]
    vorhanden = {_norm(a.get("name")) for a in (liste(root) if root is not None else [])}
    aus = []
    for v in vorschlaege.values():
        v["schon_eingetragen"] = _norm(v["name"]) in vorhanden
        aus.append(v)
    aus.sort(key=lambda v: (v["schon_eingetragen"], -rang.get(v["sicherheit"], 0), v["name"].lower()))
    return aus


# ================================================================== Beratung
_KATEGORIE_ALIAS = {
    "musik": "musik", "music": "musik", "audio": "musik",
    "video": "video", "streaming": "video", "film": "video", "filme": "video", "serien": "video", "tv": "video",
    "cloud": "cloud", "speicher": "cloud", "cloudspeicher": "cloud", "cloud-speicher": "cloud", "backup": "cloud",
    "office": "office", "buero": "office", "textverarbeitung": "office",
    "vpn": "vpn",
    "ki": "ki", "ai": "ki", "chatbot": "ki", "kuenstliche intelligenz": "ki",
    "spiele": "spiele", "gaming": "spiele", "games": "spiele",
    "hoerbuch": "hoerbuch", "hoerbuecher": "hoerbuch", "audiobook": "hoerbuch", "buecher": "hoerbuch",
    "ebooks": "hoerbuch", "lesen": "hoerbuch",
    "sport": "sport",
    "virenschutz": "virenschutz", "antivirus": "virenschutz", "sicherheit": "virenschutz",
    "passwort": "passwort", "passwortmanager": "passwort", "passwort-manager": "passwort",
    "kreativ": "kreativ", "bildbearbeitung": "kreativ", "design": "kreativ", "foto": "kreativ",
}

PREIS_HINWEIS = "Preise \u00e4ndern sich \u2013 vorher pr\u00fcfen"

ALTERNATIVEN: dict[str, list[str]] = {
    "musik": ["Kostenlose Stufe mit Werbung (z. B. Spotify Free)",
              "Familien- oder Duo-Tarif mit anderen im Haushalt teilen",
              "Studenten-Tarif, falls du studierst",
              "Anbieter vergleichen: Apple Music, Amazon Music Unlimited, Deezer, YouTube Music, Tidal",
              "Radio, Podcasts und Mediatheken kosten nichts"],
    "video": ["\u00d6ffentlich-rechtliche Mediatheken (ARD, ZDF, arte) \u2013 kostenlos",
              "G\u00fcnstigere Tarife mit Werbung (bei Netflix, Disney+, Prime Video)",
              "Abo-Hopping: einen Dienst einen Monat buchen, Lieblingsserien schauen, k\u00fcndigen, n\u00e4chster Dienst",
              "Kostenlose Dienste mit Werbung (z. B. Joyn, Pluto TV)",
              "Prime Video ist in Amazon Prime schon enthalten \u2013 nicht doppelt zahlen"],
    "cloud": ["Kostenlose Kontingente nutzen (z. B. Google 15 GB, OneDrive 5 GB, iCloud 5 GB)",
              "Microsoft 365 enth\u00e4lt meist 1 TB OneDrive \u2013 vielleicht zahlst du schon daf\u00fcr",
              "Externe Festplatte oder NAS: einmal kaufen statt jeden Monat zahlen",
              "Familien-Freigabe statt mehrerer Einzel-Abos",
              "Anbieter vergleichen (z. B. pCloud, Proton Drive)"],
    "office": ["LibreOffice \u2013 kostenlos und \u00f6ffnet Word- und Excel-Dateien",
               "Microsoft Office im Browser \u2013 kostenlos, etwas eingeschr\u00e4nkt",
               "Google Docs und Tabellen \u2013 kostenlos",
               "Office einmalig kaufen statt Abo (Home-Version)",
               "Microsoft 365 Family mit bis zu 6 Personen teilen"],
    "vpn": ["Brauchst du es wirklich? Zu Hause meist nicht n\u00f6tig, eher in fremden WLANs",
            "Proton VPN Free \u2013 kostenlos, eingeschr\u00e4nkt",
            "Mehrjahres-Tarife sind pro Monat deutlich g\u00fcnstiger (aber lange Bindung!)",
            "VPN der eigenen FRITZ!Box f\u00fcr den Zugriff aufs Heimnetz \u2013 kostenlos"],
    "ki": ["Kostenlose Stufen von ChatGPT, Claude, Gemini oder Copilot",
           "Bei wenig Nutzung: Bezahlung pro Anfrage \u00fcber die API ist oft g\u00fcnstiger",
           "Lokale Modelle \u00fcber Ollama \u2013 kostenlos auf deinem PC (Nova kann das)",
           "Nur EIN KI-Abo statt mehrerer gleichzeitig"],
    "spiele": ["Nur in Monaten mit viel Spielzeit buchen",
               "Stufen vergleichen \u2013 oft reicht die kleinste",
               "Spiele im Sale kaufen statt dauerhaft abonnieren",
               "Kostenlose Spiele-Aktionen (z. B. im Epic Games Store)"],
    "hoerbuch": ["Onleihe/Stadtbibliothek \u2013 H\u00f6rb\u00fccher und E-Books mit Bibliotheksausweis",
                 "Anbieter vergleichen (Audible, BookBeat, Storytel, Nextory)",
                 "Abo pausieren statt k\u00fcndigen, wenn der Anbieter das anbietet",
                 "Kostenlose H\u00f6rspiele in der ARD Audiothek"],
    "sport": ["Nur f\u00fcr die Saison oder einzelne Monate buchen",
              "Nur das Paket mit der Liga, die du wirklich schaust",
              "Zusammenfassungen kostenlos in Mediatheken (z. B. Sportschau)"],
    "virenschutz": ["Windows hat mit dem Microsoft Defender schon einen guten Virenschutz kostenlos eingebaut",
                    "Vorinstallierte Testversionen (z. B. Norton, McAfee) verl\u00e4ngern sich oft automatisch \u2013 "
                    "rechtzeitig k\u00fcndigen",
                    "Der Preis im ersten Jahr ist oft ein Lockangebot \u2013 den Verl\u00e4ngerungspreis pr\u00fcfen"],
    "passwort": ["Bitwarden \u2013 kostenlose Stufe reicht vielen",
                 "KeePassXC \u2013 kostenlos, lokal auf deinem PC",
                 "Passwort-Manager von Browser oder Betriebssystem"],
    "kreativ": ["Kostenlose Programme: GIMP, Krita, Inkscape, DaVinci Resolve",
                "Nur die eine App abonnieren statt der ganzen Sammlung",
                "Bildungs-Rabatte f\u00fcr Sch\u00fcler, Studierende und Lehrkr\u00e4fte"],
}

_VORTEILE_KAT = {
    "musik": "Werbefrei h\u00f6ren, auch offline",
    "video": "Viele Filme und Serien jederzeit, je nach Tarif ohne Werbung",
    "cloud": "Deine Dateien sind au\u00dfer Haus gesichert und \u00fcberall verf\u00fcgbar",
    "office": "Immer die aktuelle Version, oft mit Cloud-Speicher",
    "vpn": "Mehr Schutz in \u00f6ffentlichen WLANs",
    "ki": "Mehr Nutzung und st\u00e4rkere Modelle als in der kostenlosen Stufe",
    "spiele": "Gro\u00dfe Spiele-Bibliothek zum Ausprobieren",
    "hoerbuch": "Viele H\u00f6rb\u00fccher zum festen Preis",
    "sport": "Live-Spiele ohne Kabelvertrag",
    "virenschutz": "Zusatzfunktionen (z. B. VPN, Passwort-Manager) aus einer Hand",
    "passwort": "Starke, einzigartige Passw\u00f6rter auf allen Ger\u00e4ten",
    "kreativ": "Profi-Werkzeuge mit Updates",
}
_NACHTEILE_KAT = {
    "video": "Die Auswahl wechselt \u2013 Lieblingsserien k\u00f6nnen verschwinden",
    "musik": "Heruntergeladene Musik verschwindet, sobald du k\u00fcndigst",
    "cloud": "Deine Daten liegen bei einer fremden Firma; der Umzug zu einem anderen Anbieter ist m\u00fchsam",
    "ki": "Gro\u00dfe Unterschiede zwischen den Anbietern \u2013 kostenlose Stufen reichen oft",
    "kreativ": "Ohne Abo kommst du an deine Projekte in den Programmen oft nicht mehr heran",
}


def kategorie_normalisieren(kategorie) -> str:
    return _KATEGORIE_ALIAS.get(_norm(kategorie), "")


def beraten(anbieter, preis, intervall, mindestlaufzeit_monate=0, kategorie: str = "", *, waehrung: str = "EUR") -> dict:
    """Abo-Beratung (Deutschland/EU, einfache Sprache). Rueckgabe: {anbieter, kategorie, preis_monat, preis_jahr,
    checkliste [...], vorteile [...], nachteile [...], alternativen [...], hinweis, text}. Ohne Gewaehr, keine
    Rechtsberatung."""
    anbieter = re.sub(r"\s+", " ", str(anbieter or "")).strip()[:80] or "dieses Abo"
    iv = intervall_normalisieren(intervall) or "monat"
    p = preis_lesen(preis)
    try:
        mindest = max(0, min(int(mindestlaufzeit_monate or 0), 120))
    except (TypeError, ValueError):
        mindest = 0
    w = (str(waehrung or "EUR").upper() or "EUR")[:4]
    kat = kategorie_normalisieren(kategorie)
    if not kat:
        d = dienst_finden(anbieter)
        kat = kategorie_normalisieren(d["kategorie"]) if d else ""
    abo = {"preis": p, "intervall": iv}
    pm, pj = monatspreis(abo), jahrespreis(abo)

    checkliste: list[str] = []
    if p is not None:
        checkliste.append(f"Kosten: {geld(pm, w)} pro Monat = {geld(pj, w)} im Jahr (in 3 Jahren: "
                          f"{geld(round(pj * 3, 2), w)}).")
    else:
        checkliste.append("Kosten: Preis unbekannt \u2013 rechne ihn auf Monat und Jahr um, bevor du abschlie\u00dft.")
    checkliste += [
        "Widerruf: Hast du online, per App oder am Telefon abgeschlossen, kannst du in der Regel 14 Tage lang ohne "
        "Grund widerrufen (\u00a7 355 BGB). Bei Streaming und anderen digitalen Diensten kann das Recht fr\u00fcher enden, "
        "wenn du zugestimmt hast, dass es sofort losgeht.",
        "K\u00fcndigungsbutton: Wer Abos im Internet anbietet, muss auf der Webseite einen gut sichtbaren Knopf "
        "\u201eVertr\u00e4ge hier k\u00fcndigen\u201c haben (\u00a7 312k BGB, seit 1. Juli 2022).",
        "Seit 1. M\u00e4rz 2022 abgeschlossene Vertr\u00e4ge d\u00fcrfen sich nach der Mindestlaufzeit nicht mehr "
        "automatisch um ein ganzes Jahr verl\u00e4ngern \u2013 danach sind sie jederzeit mit h\u00f6chstens einem Monat "
        "Frist k\u00fcndbar (\u00a7 309 Nr. 9 BGB).",
    ]
    if mindest > 24:
        checkliste.append(f"Mindestlaufzeit {mindest} Monate: Mehr als 24 Monate Erstlaufzeit sind in den AGB "
                          "gegen\u00fcber Verbrauchern grunds\u00e4tzlich unwirksam (\u00a7 309 Nr. 9 BGB) \u2013 lass das pr\u00fcfen.")
    elif mindest > 0:
        gesamt = f" \u2013 das sind mindestens {geld(round(pm * mindest, 2), w)}" if pm is not None else ""
        checkliste.append(f"Mindestlaufzeit {mindest} Monate: So lange zahlst du auf jeden Fall{gesamt}. Rechne, ob "
                          "du es wirklich so lange nutzt.")
    else:
        checkliste.append("Keine Mindestlaufzeit angegeben \u2013 pr\u00fcf trotzdem im Kleingedruckten, ob du "
                          "monatlich k\u00fcndigen kannst.")
    checkliste += [
        "Probe-Abo-Falle: Kostenlose Testphasen gehen meist automatisch in ein bezahltes Abo \u00fcber. Trag dir das "
        "Ende in den Kalender ein \u2013 oft kannst du sofort k\u00fcndigen und die Testphase trotzdem zu Ende nutzen.",
        "K\u00fcndigen geht per E-Mail oder K\u00fcndigungsbutton \u2013 eine Unterschrift auf Papier darf nicht verlangt "
        "werden (Textform, \u00a7 309 Nr. 13 BGB). Lass dir die K\u00fcndigung best\u00e4tigen und heb die Best\u00e4tigung auf.",
        "Abos aus dem App-Store (Apple, Google) k\u00fcndigst du dort in den Abo-Einstellungen \u2013 nicht beim "
        "Dienst selbst.",
        "Preiserh\u00f6hungen muss der Anbieter ank\u00fcndigen; oft musst du zustimmen oder kannst dann au\u00dferordentlich "
        "k\u00fcndigen \u2013 nicht einfach weiterzahlen.",
    ]
    if iv == "jahr":
        checkliste.append("Jahresabo: Setz dir eine Erinnerung vor der automatischen Verl\u00e4ngerung (Nova kann "
                          "dich mit \u201ebald f\u00e4llig\u201c erinnern).")
    checkliste.append("In anderen EU-L\u00e4ndern gilt das 14-t\u00e4gige Widerrufsrecht ebenfalls (EU-Verbraucherrecht); "
                      "die Paragrafen oben sind deutsches Recht.")

    vorteile, nachteile = [], []
    if kat in _VORTEILE_KAT:
        vorteile.append(_VORTEILE_KAT[kat])
    if iv == "jahr":
        vorteile.append("Meist g\u00fcnstiger pro Monat als monatlich zu zahlen")
        nachteile.append("Das Geld ist f\u00fcr ein Jahr gebunden \u2013 nutzt du es nicht, ist es weg")
    elif iv == "woche":
        nachteile.append("Wochen-Abos sind aufs Jahr gerechnet oft sehr teuer"
                         + (f" ({geld(pj, w)} im Jahr)" if pj is not None else ""))
    else:
        if mindest == 0:
            vorteile.append("Flexibel \u2013 du kannst jeden Monat aufh\u00f6ren")
        nachteile.append("Aufs Jahr gerechnet meist teurer als ein Jahresabo")
    if mindest > 0:
        nachteile.append(f"Bindung \u00fcber {mindest} Monate")
    if kat in _NACHTEILE_KAT:
        nachteile.append(_NACHTEILE_KAT[kat])
    nachteile.append("Kleine Betr\u00e4ge summieren sich \u2013 viele Abos zusammen kosten schnell mehrere Hundert Euro "
                     "im Jahr")

    alternativen = list(ALTERNATIVEN.get(kat, []))
    hinweis = ("Ohne Gew\u00e4hr, keine Rechtsberatung. Im Streitfall hilft die Verbraucherzentrale."
               + (f" Zu den Alternativen: {PREIS_HINWEIS}." if alternativen else ""))
    erg = {"anbieter": anbieter, "kategorie": kat, "preis": p, "waehrung": w, "intervall": iv,
           "mindestlaufzeit_monate": mindest, "preis_monat": pm, "preis_jahr": pj, "checkliste": checkliste,
           "vorteile": vorteile, "nachteile": nachteile, "alternativen": alternativen, "hinweis": hinweis}
    erg["text"] = beratung_text(erg)
    return erg


def beratung_text(b: dict) -> str:
    kopf = f"Abo-Check: {b['anbieter']}"
    if b.get("preis") is not None:
        kopf += f" \u2013 {geld(b['preis'], b.get('waehrung', 'EUR'))} pro {_iv_wort(b['intervall'])}"
    zeilen = [kopf, "", "Checkliste:"]
    zeilen += [f"- {x}" for x in b["checkliste"]]
    if b["vorteile"]:
        zeilen += ["", "Vorteile:"] + [f"+ {x}" for x in b["vorteile"]]
    if b["nachteile"]:
        zeilen += ["", "Nachteile:"] + [f"- {x}" for x in b["nachteile"]]
    if b["alternativen"]:
        zeilen += ["", f"G\u00fcnstigere Alternativen ({PREIS_HINWEIS}):"] + [f"- {x}" for x in b["alternativen"]]
    zeilen += ["", b["hinweis"]]
    return "\n".join(zeilen)


def _iv_wort(iv: str) -> str:
    return {"jahr": "Jahr", "woche": "Woche"}.get(iv, "Monat")


def abo_zeile(a: dict) -> str:
    """Eine Zeile fuer Listen: 'Netflix - 12,99 EUR/Monat (= 155,88 EUR/Jahr), naechste Verlaengerung 15.01.2027'."""
    teile = [a.get("name", "?")]
    if a.get("preis") is not None:
        w = a.get("waehrung") or "EUR"
        iv = a.get("intervall") or "monat"
        teile.append(f"{geld(preis_lesen(a['preis']), w)}/{_iv_wort(iv)}"
                     + (f" (= {geld(jahrespreis(a), w)}/Jahr)" if iv != "jahr" else
                        f" (= {geld(monatspreis(a), w)}/Monat)"))
    else:
        teile.append("Preis unbekannt")
    termin = naechster_termin(a)
    if termin:
        teile.append(f"n\u00e4chste Verl\u00e4ngerung {_datum_text(termin)}")
    if a.get("kuendigungsfrist_tage"):
        teile.append(f"K\u00fcndigungsfrist {a['kuendigungsfrist_tage']} Tage")
    return " \u2013 ".join(teile)
