"""Text fuers Vorlesen aufbereiten (Deutsch): Zahlen, Uhrzeiten, Datumsangaben, Einheiten, Abkuerzungen und
Zeichen werden zu Woertern - "Am 11.12.2026 um 14:30 kostet es 3,5 % mehr" -> "Am elften zwoelften
zweitausendsechsundzwanzig um vierzehn Uhr dreissig kostet es drei Komma fuenf Prozent mehr".

Teil von Novas eigener Sprach-Engine (nova_aussprache.py). Reine Logik, keine Abhaengigkeiten.
Hinweis: Python-Quelltext nur ASCII - Umlaute stehen hier als \\u-Escapes.
"""
from __future__ import annotations

import re

AE, OE, UE, SZ = "\u00e4", "\u00f6", "\u00fc", "\u00df"

_EINER = ["null", "eins", "zwei", "drei", "vier", "f" + UE + "nf", "sechs", "sieben", "acht", "neun", "zehn",
          "elf", "zw" + OE + "lf", "dreizehn", "vierzehn", "f" + UE + "nfzehn", "sechzehn", "siebzehn",
          "achtzehn", "neunzehn"]
_ZEHNER = ["", "", "zwanzig", "drei" + SZ + "ig", "vierzig", "f" + UE + "nfzig", "sechzig", "siebzig",
           "achtzig", "neunzig"]
_GROSS = [(10 ** 12, "Billion", "Billionen"), (10 ** 9, "Milliarde", "Milliarden"),
          (10 ** 6, "Million", "Millionen")]


def _unter_hundert(n: int, ende: bool) -> str:
    if n < 20:
        if n == 1:
            return "eins" if ende else "ein"
        return _EINER[n]
    zehner, einer = divmod(n, 10)
    if einer == 0:
        return _ZEHNER[zehner]
    return ("ein" if einer == 1 else _EINER[einer]) + "und" + _ZEHNER[zehner]


def _unter_tausend(n: int, ende: bool = True) -> str:
    hunderter, rest = divmod(n, 100)
    teil = ""
    if hunderter:
        teil = ("ein" if hunderter == 1 else _EINER[hunderter]) + "hundert"
    if rest:
        teil += _unter_hundert(rest, ende)
    return teil


def zahl(n: int) -> str:
    """Ganze Zahl -> deutsches Zahlwort (bis unter 10^15; groesser: Ziffer fuer Ziffer)."""
    if n < 0:
        return "minus " + zahl(-n)
    if n == 0:
        return "null"
    if n >= 10 ** 15:
        return " ".join(_EINER[int(z)] for z in str(n))
    teile = []
    for wert, eins, viele in _GROSS:
        anzahl, n = divmod(n, wert)
        if anzahl:
            teile.append(("eine" if anzahl == 1 else zahl(anzahl)) + " " + (eins if anzahl == 1 else viele))
    tausender, n = divmod(n, 1000)
    wort = ""
    if tausender:
        wort = ("ein" if tausender == 1 else _unter_tausend(tausender, ende=False)) + "tausend"
    if n:
        wort += _unter_tausend(n)
    if wort:
        teile.append(wort)
    return " ".join(teile)


def jahr(n: int) -> str:
    """1100-1999 als 'neunzehnhundertneunundneunzig', sonst wie zahl()."""
    if 1100 <= n <= 1999:
        hundert, rest = divmod(n, 100)
        return _EINER[hundert] + "hundert" + (_unter_hundert(rest, True) if rest else "")
    return zahl(n)


def ordnungszahl(n: int, endung: str = "e") -> str:
    """3 -> 'dritte' (endung 'en' -> 'dritten')."""
    besondere = {1: "erst", 3: "dritt", 7: "siebt", 8: "acht"}
    if n in besondere:
        stamm = besondere[n]
    elif n < 20:
        stamm = zahl(n) + "t"
    else:
        stamm = zahl(n) + "st"
    return stamm + endung


def _ziffern(s: str) -> str:
    return " ".join(_EINER[int(z)] for z in s)


# Abkuerzungen (klein geschrieben, mit Punkt) -> ausgeschrieben
_ABKUERZUNGEN = {
    "z. b.": "zum Beispiel", "z.b.": "zum Beispiel", "u. a.": "unter anderem", "u.a.": "unter anderem",
    "d. h.": "das hei" + SZ + "t", "d.h.": "das hei" + SZ + "t", "usw.": "und so weiter", "bzw.": "beziehungsweise",
    "ca.": "circa", "evtl.": "eventuell", "ggf.": "gegebenenfalls", "inkl.": "inklusive", "exkl.": "exklusive",
    "nr.": "Nummer", "dr.": "Doktor", "prof.": "Professor", "hr.": "Herr", "fr.": "Frau", "str.": "Stra" + SZ + "e",
    "tel.": "Telefon", "vgl.": "vergleiche", "bspw.": "beispielsweise", "max.": "maximal", "min.": "mindestens",
    "mind.": "mindestens", "zzgl.": "zuz" + UE + "glich", "etc.": "et cetera", "o.k.": "okay",
    "mrd.": "Milliarden", "mio.": "Millionen", "tsd.": "tausend", "jh.": "Jahrhundert",
}
_EINHEITEN = [
    ("km/h", "Kilometer pro Stunde"), ("m/s", "Meter pro Sekunde"), ("\u00b0c", "Grad Celsius"),
    ("\u00b0", "Grad"), ("%", "Prozent"), ("\u20ac", "Euro"), ("$", "Dollar"), ("\u00a3", "Pfund"),
    ("kwh", "Kilowattstunden"), ("mb", "Megabyte"), ("gb", "Gigabyte"), ("tb", "Terabyte"), ("kb", "Kilobyte"),
    ("ghz", "Gigahertz"), ("mhz", "Megahertz"), ("khz", "Kilohertz"), ("hz", "Hertz"), ("km", "Kilometer"),
    ("cm", "Zentimeter"), ("mm", "Millimeter"), ("kg", "Kilogramm"), ("mg", "Milligramm"), ("ms", "Millisekunden"),
    ("min", "Minuten"), ("std", "Stunden"), ("sek", "Sekunden"), ("kw", "Kilowatt"), ("w", "Watt"), ("v", "Volt"),
    ("m", "Meter"), ("g", "Gramm"), ("l", "Liter"), ("h", "Stunden"), ("s", "Sekunden"),
]
_ZEICHEN = {"\u00a7": " Paragraf ", "&": " und ", "+": " plus ", "=": " gleich ", "@": " at ", "\u2192": " ", "#": " ", "*": " ",
            "_": " ", "~": " ungef" + AE + "hr ", "\u00d7": " mal ", "/": " ", "\\": " ", "|": " ",
            "<": " kleiner als ", ">": " gr" + OE + SZ + "er als ", "\u2026": ".", "\u2013": ", ", "\u2014": ", "}

_MONATE = ("januar", "februar", "m" + AE + "rz", "april", "mai", "juni", "juli", "august", "september",
           "oktober", "november", "dezember")
_RE_DATUM = re.compile(r"\b(\d{1,2})\.(\d{1,2})\.(\d{2,4})\b")
_RE_DATUM_KURZ = re.compile(r"\b(\d{1,2})\.(\d{1,2})\.(?=\s|$)")
_RE_ZEIT = re.compile(r"\b(\d{1,2}):(\d{2})(?::(\d{2}))?\b")
_RE_TAUSEND = re.compile(r"\b\d{1,3}(?:\.\d{3})+(?:,\d+)?\b")
_RE_DEZIMAL = re.compile(r"\b(\d+),(\d+)\b")
_RE_PUNKT_DEZIMAL = re.compile(r"\b(\d+)\.(\d+)\b")
_RE_ORDINAL_MONAT = re.compile(r"\b(\d{1,2})\.(?=\s+(?:" + "|".join(_MONATE) + r")\b)", re.IGNORECASE)
_RE_ORDINAL = re.compile(r"\b(\d{1,3})\.(?=\s+[a-z" + AE + OE + UE + r"])")
_RE_ZAHL = re.compile(r"\d+")
_RE_EINHEIT = re.compile(r"(\d)\s*(" + "|".join(re.escape(e) for e, _ in _EINHEITEN) + r")(?![A-Za-z])",
                         re.IGNORECASE)
_RE_VERSION = re.compile(r"\b([vV]?)(\d+)\.(\d+)\.(\d+)\b")
_RE_LISTE = re.compile(r"(?m)^\s*\d{1,3}[.)]\s+")
_RE_MINUS = re.compile(r"(?<![\w\d])-(?=\d)")
_RE_EIN = re.compile(r"(?<![\d.,])\b1\s+(?=[A-Z" + AE.upper() + OE.upper() + UE.upper() + r"])")
_RE_ORDINAL_NOMEN = re.compile(
    r"(?i)\b(der|die|das|dem|den|des|am|im|zum|zur|vom|beim|ab|bis|jeden|jede|jedes)\s+(\d{1,3})\.\s+(?=[A-Z"
    + AE.upper() + OE.upper() + UE.upper() + r"])")
_RE_URL = re.compile(r"https?://\S+|www\.\S+")
_RE_MAIL = re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b")


def _zahl_text(s: str) -> str:
    s = s.replace(".", "")
    if "," in s:
        ganz, nach = s.split(",", 1)
        return zahl(int(ganz)) + " Komma " + _ziffern(nach)
    if len(s) > 1 and s.startswith("0"):
        return _ziffern(s)            # 007, Postleitzahlen mit 0 ...
    return zahl(int(s))


def normalisieren(text: str) -> str:
    """Text -> vorlesbarer Text (nur noch Woerter und Satzzeichen)."""
    t = text or ""
    t = _RE_URL.sub(" Link ", t)
    t = _RE_MAIL.sub(lambda m: m.group(0).replace("@", " at ").replace(".", " Punkt "), t)
    t = re.sub(r"[`*_#>|]+", " ", t)                                 # Markdown-Reste
    t = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", t)
    klein = t.lower()
    for abk, voll in sorted(_ABKUERZUNGEN.items(), key=lambda kv: -len(kv[0])):
        if abk.endswith("."):
            muster = r"(?<![\w])" + re.escape(abk)
        else:
            muster = r"(?<![\w])" + re.escape(abk) + r"(?![\w])"
        if re.search(muster, klein):
            t = re.sub(muster, voll, t, flags=re.IGNORECASE)
            klein = t.lower()
    t = _RE_LISTE.sub("", t)                                         # "1. Datei oeffnen" -> Aufzaehlung
    t = _RE_DATUM.sub(lambda m: f"{ordnungszahl(int(m.group(1)), 'en')} {ordnungszahl(int(m.group(2)), 'en')} "
                                f"{jahr(int(m.group(3)))}", t)
    t = _RE_DATUM_KURZ.sub(lambda m: f"{ordnungszahl(int(m.group(1)), 'en')} "
                                     f"{ordnungszahl(int(m.group(2)), 'en')}", t)

    def zeit(m):
        h, mi = int(m.group(1)), int(m.group(2))
        if h > 24 or mi > 59:
            return m.group(0)
        return zahl(h) + " Uhr" + ("" if mi == 0 else " " + zahl(mi))

    t = _RE_ZEIT.sub(zeit, t)

    def version(m):
        if not m.group(1) and len(m.group(3)) == 3 and len(m.group(4)) == 3:
            return m.group(0)                                        # 1.234.567 = Tausender
        return " Punkt ".join(zahl(int(g)) for g in m.groups()[1:])

    t = _RE_VERSION.sub(version, t)
    t = _RE_ORDINAL_MONAT.sub(lambda m: ordnungszahl(int(m.group(1)), "en"), t)
    t = _RE_ORDINAL_NOMEN.sub(lambda m: m.group(1) + " " + ordnungszahl(
        int(m.group(2)), "en" if m.group(1).lower() in ("am", "im", "zum", "vom", "beim", "dem", "den", "des")
        else "e") + " ", t)
    t = _RE_MINUS.sub("minus ", t)
    t = _RE_EIN.sub("ein ", t)
    t = _RE_ORDINAL.sub(lambda m: ordnungszahl(int(m.group(1))), t)
    einheiten = dict(_EINHEITEN)
    t = _RE_EINHEIT.sub(lambda m: m.group(1) + " " + einheiten[m.group(2).lower()], t)
    t = _RE_TAUSEND.sub(lambda m: _zahl_text(m.group(0)), t)
    t = _RE_DEZIMAL.sub(lambda m: zahl(int(m.group(1))) + " Komma " + _ziffern(m.group(2)), t)
    t = _RE_PUNKT_DEZIMAL.sub(lambda m: zahl(int(m.group(1))) + " Punkt " + _ziffern(m.group(2)), t)
    t = _RE_ZAHL.sub(lambda m: _zahl_text(m.group(0)), t)
    for zeichen, wort in _ZEICHEN.items():
        t = t.replace(zeichen, wort)
    t = re.sub(r"[\"'\u201e\u201c\u201d\u201a\u2018\u2019\u00ab\u00bb()\[\]{}]", " ", t)
    t = re.sub(r"([^\s.,!?;:])[ \t]*\n+", r"\1.\n", t)              # Zeilenende = Satzende
    t = re.sub(r"\s+([,.!?;:])", r"\1", t)
    return re.sub(r"\s+", " ", t).strip()
