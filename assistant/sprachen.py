"""Oberflaechen-Sprache: Nova laesst sich auf eine von 50 Weltsprachen umstellen.

Grundsaetze (Owner-Wunsch 05.12.2026, Standard geaendert 09.12.2026):
- Standard ist "auto" = die ANZEIGESPRACHE VON WINDOWS (bzw. LANG/LC_* auf Linux). Wer nichts einstellt,
  bekommt also seine eigene Sprache; ist sie keine der 50 Sprachen oder nicht erkennbar, gilt ENGLISCH.
  Ein ausdruecklich gewaehlter Code (auch "en") bleibt immer, wie er ist.
- Eine Sandbox-Nova (`sandbox.py`) erbt die Sprache der echten Nova, von der aus sie gestartet wurde -
  nicht Englisch. Das ergibt sich von selbst: die Sandbox kopiert die settings.toml der echten Nova, und
  die Sprache steht dort ([oberflaeche] sprache). `sandbox.starten` pinnt sie zusaetzlich ausdruecklich.

Technik - bewusst schlicht und offline:
- Die Liste der 50 Sprachen steht als DATEN in locales/sprachen.json (Code, nativer Name, dt./engl. Name,
  rtl?). So bleibt dieser Python-Code ohne Umlaute/Sonderzeichen (CLAUDE.md), die Namen sind trotzdem echt.
- Uebersetzungen liegen je Sprache in locales/<code>.json als {Quelltext -> Uebersetzung}. SCHLUESSEL ist
  der deutsche Quelltext (QUELLE = 'de'); so bleibt alles lesbar und noch nicht uebersetzte Stellen zeigen
  einfach den deutschen Originaltext statt eines kryptischen Platzhalters.
- `t(schluessel, code)` loest auf: gewaehlte Sprache -> Englisch -> deutscher Quelltext. Fuer Deutsch selbst
  wird NIE auf Englisch ausgewichen (der Schluessel IST schon deutsch).
"""
from __future__ import annotations

import json
import logging
import os
import sys
from pathlib import Path

logger = logging.getLogger(__name__)

STANDARD = "en"     # Rueckfall-Sprache, wenn die Systemsprache unbekannt/nicht erkennbar ist
AUTO = "auto"       # Einstellungswert: wie das Betriebssystem (Windows-Anzeigesprache)
QUELLE = "de"       # Sprache der Schluessel/Quelltexte im Code

# Notfall-Liste, falls sich sprachen.json nicht lesen laesst - damit nie etwas abstuerzt.
_NOTFALL = [{"code": "en", "nativ": "English", "de": "Englisch", "en": "English"},
            {"code": "de", "nativ": "Deutsch", "de": "Deutsch", "en": "German"}]

_sprachen_cache: list[dict] | None = None
_katalog_cache: dict[str, dict] = {}
_aufgeloest_cache: dict[str, dict] = {}   # fertig aufgeloeste UI-Kataloge je Sprachcode (fuer katalog_fuer)
# Beschreibbarer Ort fuer SELBST erzeugte Uebersetzungen (data/locales). Im gebauten .exe sind die
# mitgelieferten locales/ schreibgeschuetzt; hier Gespeichertes ueberlagert sie und ueberlebt Updates
# (data/ wird nie angefasst). None = kein Benutzerordner gesetzt (Quellcode-Installationen/Tests).
_benutzer_dir: Path | None = None


def _locales_dir() -> Path:
    return Path(__file__).resolve().parent / "locales"


# -- Sprachliste --------------------------------------------------------------------
def sprachen() -> list[dict]:
    """Die 50 Sprachen (Reihenfolge wie in der Datei: nach Sprecherzahl, Englisch zuerst)."""
    global _sprachen_cache
    if _sprachen_cache is None:
        try:
            roh = json.loads((_locales_dir() / "sprachen.json").read_text(encoding="utf-8"))
            _sprachen_cache = [e for e in roh if isinstance(e, dict) and e.get("code")]
        except (OSError, ValueError):
            logger.warning("sprachen.json nicht lesbar - Notfall-Liste (en/de)", exc_info=True)
            _sprachen_cache = list(_NOTFALL)
    return _sprachen_cache


def codes() -> list[str]:
    return [e["code"] for e in sprachen()]


def _info(code: str) -> dict | None:
    code = (code or "").strip().lower()
    return next((e for e in sprachen() if e.get("code") == code), None)


def wahl_optionen() -> list[dict]:
    """Fuer den Sprach-Picker im Einstellungen-Panel: je Sprache {"wert": code, "label": Anzeige}.
    Reihenfolge wie die Datei (Englisch zuerst). Die Anzeige ist der NATIVE Name (wie bei einem
    Betriebssystem-Sprachpicker) plus der englische Name in Klammern zum Wiedererkennen - fuer Englisch
    selbst nur 'English', ohne Dopplung."""
    aus = []
    for e in sprachen():
        code = e.get("code", "")
        nativ = e.get("nativ") or e.get("en") or code
        engl = e.get("en") or code
        label = nativ if nativ == engl else f"{nativ} ({engl})"
        aus.append({"wert": code, "label": label})
    return aus


def ist_bekannt(code) -> bool:
    return _info(code) is not None


def name_nativ(code) -> str:
    e = _info(code)
    return e.get("nativ", "") if e else ""


def name_de(code) -> str:
    e = _info(code)
    return e.get("de", "") if e else ""


def name_en(code) -> str:
    e = _info(code)
    return e.get("en", "") if e else ""


def ist_rtl(code) -> bool:
    """Schreibt diese Sprache von rechts nach links? (Arabisch, Urdu, Persisch, Paschtu, Hebraeisch)."""
    e = _info(code)
    return bool(e and e.get("rtl"))


# -- Systemsprache (fuer "auto") ----------------------------------------------------
_system_cache: list[str] = []    # einmal ermittelt: [code] ('' = nicht erkannt); Tests setzen ihn fest


def _system_locale_roh() -> str:
    """Rohname der Anzeigesprache des Systems, z.B. 'de-DE' (Windows) oder 'de_DE.UTF-8' (Linux); '' = unbekannt.
    Windows: die ANZEIGESPRACHE (GetUserDefaultUILanguage), nicht das Zahlen-/Datumsformat."""
    if sys.platform == "win32":
        try:
            import ctypes

            k32 = ctypes.windll.kernel32
            puffer = ctypes.create_unicode_buffer(85)
            if k32.LCIDToLocaleName(k32.GetUserDefaultUILanguage(), puffer, 85, 0):
                return puffer.value
        except Exception:  # noqa: BLE001
            pass
    for name in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG"):
        wert = (os.environ.get(name) or "").split(":")[0].strip()
        if wert:
            return wert
    return ""


def code_aus_locale(roh) -> str:
    """'de-DE' / 'de_DE.UTF-8' / 'zh-Hans-CN' / 'yue-HK' -> bekannter Sprachcode; '' wenn keiner passt."""
    s = str(roh or "").strip().lower().split(".")[0].split("@")[0].replace("_", "-")
    if not s or s in ("c", "posix"):
        return ""
    for kandidat in (s, s.split("-")[0]):
        if ist_bekannt(kandidat):
            return kandidat
    return ""


def system_sprache() -> str:
    """Die erkannte Systemsprache als bekannter Code ('' = nicht erkannt/keine der 50). Einmal je Lauf."""
    if not _system_cache:
        try:
            code = code_aus_locale(_system_locale_roh())
        except Exception:  # noqa: BLE001
            code = ""
        _system_cache.append(code)
    return _system_cache[0]


def ist_auto(wert) -> bool:
    return str(wert or "").strip().lower() in ("", AUTO)


# -- Aufloesung der aktuellen Sprache -----------------------------------------------
def aktuelle_sprache(config) -> str:
    """Der Code der Oberflaechensprache. "auto"/leer/fehlend = Systemsprache (Windows), sonst STANDARD (en);
    ein unbekannter Code -> STANDARD. In einer Sandbox ist die Einstellung beim Start auf die der echten
    Nova gepinnt (aufgeloest, also ein fester Code) - derselbe Weg."""
    code = ""
    try:
        code = (getattr(getattr(config, "oberflaeche", None), "sprache", "") or "").strip().lower()
    except Exception:  # noqa: BLE001
        code = ""
    if ist_auto(code):
        return system_sprache() or STANDARD
    return code if ist_bekannt(code) else STANDARD


def auto_label() -> str:
    """Anzeige der Option "auto" im Sprach-Picker - mit der Sprache, die dabei herauskommt."""
    sys_code = system_sprache()
    quelle = "Windows-Sprache" if sys.platform == "win32" else "Systemsprache"
    if sys_code:
        return f"Automatisch - {quelle} ({name_nativ(sys_code) or sys_code})"
    return f"Automatisch - {quelle} nicht erkannt, daher English"


def wahl_optionen_mit_auto() -> list[dict]:
    """Sprach-Picker im Einstellungen-Panel: zuerst "Automatisch (wie Windows)", dann die 50 Sprachen."""
    return [{"wert": AUTO, "label": auto_label()}] + wahl_optionen()


# -- Katalog + Uebersetzen ----------------------------------------------------------
def _lade_katalog_datei(pfad: Path) -> dict:
    """Eine <code>.json lesen und zu {str: str} verengen; fehlt/ungueltig -> leeres Dict (nie Absturz)."""
    try:
        roh = json.loads(pfad.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(roh, dict):
        return {}
    return {str(k): str(v) for k, v in roh.items() if isinstance(v, (str, int, float))}


def _katalog(code: str) -> dict:
    code = (code or "").strip().lower()
    if code in _katalog_cache:
        return _katalog_cache[code]
    daten = _lade_katalog_datei(_locales_dir() / f"{code}.json")
    if _benutzer_dir is not None and _benutzer_dir != _locales_dir():
        daten.update(_lade_katalog_datei(_benutzer_dir / f"{code}.json"))   # selbst erzeugte ueberlagern
    _katalog_cache[code] = daten
    return daten


def cache_leeren() -> None:
    """Nach dem Umstellen der Sprache / beim Testen: Katalog-Cache verwerfen."""
    _katalog_cache.clear()
    _aufgeloest_cache.clear()


def benutzer_locales_setzen(pfad) -> None:
    """Beschreibbaren Ordner fuer selbst erzeugte Uebersetzungen setzen (App-Start, Ziel: <root>/data/locales).
    Danach ueberlagern dort gespeicherte Sprachdateien die mitgelieferten. Leert den Cache."""
    global _benutzer_dir
    _benutzer_dir = Path(pfad) if pfad else None
    cache_leeren()


def katalog_fuer(code: str | None = None, config=None) -> dict:
    """Fertig aufgeloester Katalog {deutscher Quelltext -> Text in der Zielsprache} fuer die OBERFLAECHE.

    Die Schluesselmenge ist en.json (die Stammliste aller uebersetzbaren UI-Texte); jeder Schluessel ist
    schon ueber die Rueckfallkette (Ziel -> Englisch -> deutscher Quelltext) aufgeloest. Das reicht die
    Oberflaeche (JS) genau so durch: dort ist `T(schluessel)` nur noch ein Nachschlagen, keine Logik.
    Fuer Deutsch (Quelle) ist der Wert immer der Schluessel selbst."""
    if code is None:
        code = aktuelle_sprache(config) if config is not None else STANDARD
    code = (code or STANDARD).strip().lower()
    if not ist_bekannt(code):
        code = STANDARD
    if code in _aufgeloest_cache:
        return _aufgeloest_cache[code]
    # en.json = Stammliste aller UI-Schluessel; __-Schluessel (z.B. __note__) sind Doku, keine Texte.
    aus = {k: t(k, code=code) for k in _katalog("en").keys() if not k.startswith("__")}
    _aufgeloest_cache[code] = aus
    return aus


def t(schluessel: str, code: str | None = None, config=None, **kwargs) -> str:
    """Den deutschen Quelltext `schluessel` in die Zielsprache uebersetzen.

    code: Zielsprache (sonst aus config, sonst STANDARD). Reihenfolge: Ziel -> Englisch -> Quelltext.
    kwargs werden - wenn vorhanden - per str.format eingesetzt ({name} usw.); schlaegt das fehl, bleibt
    der unformatelierte Text stehen (kein Absturz an einer Uebersetzung)."""
    if code is None:
        code = aktuelle_sprache(config) if config is not None else STANDARD
    code = (code or STANDARD).strip().lower()
    if not ist_bekannt(code):
        code = STANDARD

    text = _katalog(code).get(schluessel)
    if text is None and code != QUELLE:
        text = _katalog("en").get(schluessel)       # Rueckfall Englisch (ausser die Zielsprache ist die Quelle)
    if text is None:
        text = schluessel                            # Rueckfall: der deutsche Quelltext selbst
    if kwargs:
        try:
            text = text.format(**kwargs)
        except (KeyError, IndexError, ValueError):
            pass
    return text


# -- Selbstuebersetzung: fehlende UI-Texte durch Nova ergaenzen lassen ---------------
def _ui_schluessel() -> list[str]:
    """Stammliste aller uebersetzbaren UI-Texte: alle Schluessel aus en.json ausser Doku-Schluesseln (__...)."""
    return [k for k in _katalog("en").keys() if not k.startswith("__")]


def fehlende_schluessel(code: str, grenze: int | None = None) -> list[str]:
    """Deutsche UI-Quelltexte, fuer die es in der Zielsprache noch KEINE (nicht-leere) Uebersetzung gibt.
    Fuer die Quelle (de) und die Stammliste (en) gibt es nichts zu uebersetzen."""
    code = (code or "").strip().lower()
    if code in (QUELLE, "en") or not ist_bekannt(code):
        return []
    vorhanden = _katalog(code)
    fehlt = [k for k in _ui_schluessel() if not (vorhanden.get(k) or "").strip()]
    return fehlt[: grenze] if grenze else fehlt


def fortschritt(code: str) -> dict:
    """{"code", "gesamt", "uebersetzt", "fehlen", "prozent"} fuer eine Zielsprache."""
    code = (code or "").strip().lower()
    gesamt = len(_ui_schluessel())
    if code in (QUELLE, "en") or not ist_bekannt(code):
        return {"code": code, "gesamt": gesamt, "uebersetzt": gesamt, "fehlen": 0, "prozent": 100}
    fehlen = len(fehlende_schluessel(code))
    fertig = max(0, gesamt - fehlen)
    return {"code": code, "gesamt": gesamt, "uebersetzt": fertig, "fehlen": fehlen,
            "prozent": int(round(100 * fertig / gesamt)) if gesamt else 100}


def _schreib_dir() -> Path:
    """Wohin selbst erzeugte Uebersetzungen geschrieben werden (Benutzerordner, sonst der locales-Ordner)."""
    return _benutzer_dir or _locales_dir()


def eintragen(code: str, paare: dict) -> dict:
    """Selbst erzeugte Uebersetzungen {deutscher Quelltext -> Zieltext} fuer eine Sprache speichern.

    Nimmt NUR bekannte UI-Schluessel an (kein Wildwuchs), ergaenzt die bestehende Datei und schreibt in den
    beschreibbaren Ordner (data/locales), damit das Ergebnis den gebauten .exe und Updates uebersteht.
    Gibt {ok, neu (Zahl gespeicherter), offen (noch fehlend)} zurueck."""
    code = (code or "").strip().lower()
    if not ist_bekannt(code):
        return {"ok": False, "error": f"Unbekannte Sprache '{code}'.", "neu": 0}
    if code in (QUELLE, "en"):
        return {"ok": False, "error": "Deutsch (Quelle) und Englisch (Stammliste) brauchen keine Uebersetzung.",
                "neu": 0}
    if not isinstance(paare, dict):
        return {"ok": False, "error": "Erwarte Paare {Quelltext: Uebersetzung}.", "neu": 0}
    erlaubt = set(_ui_schluessel())
    ziel = _schreib_dir() / f"{code}.json"
    bestehend = _lade_katalog_datei(ziel)
    neu = 0
    for schluessel, wert in paare.items():
        schluessel = str(schluessel)
        wert = str(wert or "").strip()
        if schluessel in erlaubt and wert and bestehend.get(schluessel) != wert:
            bestehend[schluessel] = wert
            neu += 1
    if neu:
        try:
            _schreib_dir().mkdir(parents=True, exist_ok=True)
            tmp = ziel.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(bestehend, ensure_ascii=False, indent=2, sort_keys=True), encoding="utf-8")
            tmp.replace(ziel)
        except OSError as exc:
            return {"ok": False, "error": f"Konnte nicht speichern: {exc}", "neu": 0}
        _katalog_cache.pop(code, None)
        _aufgeloest_cache.pop(code, None)
    return {"ok": True, "neu": neu, "offen": len(fehlende_schluessel(code))}


# -- Fuer den System-Prompt (Nova soll in der eingestellten Sprache antworten) -------
def antwort_sprache_block(config) -> str:
    """Prompt-Zeilen, die Nova anweisen, in der eingestellten Oberflaechensprache zu antworten.
    Leer, wenn Deutsch eingestellt ist (die Persona ist ohnehin deutsch)."""
    code = aktuelle_sprache(config)
    if code == QUELLE:
        return ""
    engl = name_en(code) or code
    nativ = name_nativ(code) or engl
    return (f"=== SPRACHE ===\nAntworte dem Menschen auf {engl} ({nativ}), klar und natuerlich. "
            f"Wechsle nur dann in eine andere Sprache, wenn der Mensch dich ausdruecklich darum bittet "
            f"oder selbst durchgehend in einer anderen Sprache schreibt.\n\n")
