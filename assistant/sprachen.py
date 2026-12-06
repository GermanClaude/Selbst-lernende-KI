"""Oberflaechen-Sprache: Nova laesst sich auf eine von 50 Weltsprachen umstellen.

Grundsaetze (Owner-Wunsch 05.12.2026):
- Standard ist ENGLISCH. Wer nichts einstellt, bekommt Englisch.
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
from pathlib import Path

logger = logging.getLogger(__name__)

STANDARD = "en"     # Standard-Oberflaechensprache (Owner-Wunsch)
QUELLE = "de"       # Sprache der Schluessel/Quelltexte im Code

# Notfall-Liste, falls sich sprachen.json nicht lesen laesst - damit nie etwas abstuerzt.
_NOTFALL = [{"code": "en", "nativ": "English", "de": "Englisch", "en": "English"},
            {"code": "de", "nativ": "Deutsch", "de": "Deutsch", "en": "German"}]

_sprachen_cache: list[dict] | None = None
_katalog_cache: dict[str, dict] = {}
_aufgeloest_cache: dict[str, dict] = {}   # fertig aufgeloeste UI-Kataloge je Sprachcode (fuer katalog_fuer)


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


# -- Aufloesung der aktuellen Sprache -----------------------------------------------
def aktuelle_sprache(config) -> str:
    """Der Code der eingestellten Oberflaechensprache; STANDARD (en), wenn nichts/Unbekanntes gesetzt ist.
    In einer Sandbox ist die Einstellung beim Start auf die der echten Nova gepinnt - derselbe Weg."""
    code = ""
    try:
        code = (getattr(getattr(config, "oberflaeche", None), "sprache", "") or "").strip().lower()
    except Exception:  # noqa: BLE001
        code = ""
    return code if ist_bekannt(code) else STANDARD


# -- Katalog + Uebersetzen ----------------------------------------------------------
def _katalog(code: str) -> dict:
    code = (code or "").strip().lower()
    if code in _katalog_cache:
        return _katalog_cache[code]
    daten: dict = {}
    try:
        roh = json.loads((_locales_dir() / f"{code}.json").read_text(encoding="utf-8"))
        if isinstance(roh, dict):
            daten = {str(k): str(v) for k, v in roh.items() if isinstance(v, (str, int, float))}
    except (OSError, ValueError):
        daten = {}
    _katalog_cache[code] = daten
    return daten


def cache_leeren() -> None:
    """Nach dem Umstellen der Sprache / beim Testen: Katalog-Cache verwerfen."""
    _katalog_cache.clear()
    _aufgeloest_cache.clear()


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
