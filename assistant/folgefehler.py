"""Folgefehler-Kontrolle: nach einer Reparatur auch nach Folgefehlern schauen.

Reine Logik ohne Seiteneffekte (wie assistant/kraftstufe.py), damit leicht testbar und von
ueberall nutzbar. Steuert NUR ueber einen System-Prompt-Block, WIE Nova nach dem Beheben eines
Problems weitermacht - ob sie aktiv prueft, ob daraus Folgefehler entstanden sind (z.B. laesst
sich ein Programm nicht nur ueber einen, sondern ueber alle ueblichen Wege oeffnen?), statt
einfach "erledigt" zu melden.

Owner-Wunsch (04.12.2026): eine Reparatur soll zu Ende gedacht werden, nicht nur der eine
gemeldete Punkt. Umschaltbar, und an die Berechtigungen gekoppelt:

Vier Einstellungen:
* auto    - Standard: richtet sich nach "alles erlauben" (Vollzugriff). Mit Vollzugriff
            arbeitet Nova wie "immer" (macht es von selbst), sonst wie "fragen" (kurze Rueckfrage).
* immer   - Nova prueft Folgefehler immer automatisch und behebt sie gleich mit.
* fragen  - Nova kommt mit einer kurzen Zwischenfrage, bevor sie nach Folgefehlern schaut.
* aus     - keine zusaetzliche Folgefehler-Kontrolle (auch nicht bei Vollzugriff).
"""
from __future__ import annotations

STANDARD = "auto"

_IMMER_PROMPT = (
    "=== FOLGEFEHLER-KONTROLLE: IMMER ===\n"
    "Wenn du ein Problem behoben oder etwas repariert hast, denk die Reparatur zu Ende: pruefe AKTIV, "
    "ob dadurch Folgefehler entstehen oder verwandte Dinge noch kaputt sind, BEVOR du 'erledigt' "
    "meldest. Probiere die Sache auf allen ueblichen Wegen aus, nicht nur auf dem einen gemeldeten - "
    "z.B. laesst sich ein Programm nicht nur ueber einen Weg, sondern auch ueber Taskleiste, Startmenue "
    "und Desktop-Symbol oeffnen? Entsteht dabei ein neuer oder verwandter Fehler, behebe auch den "
    "gleich mit und berichte am Ende kurz, was du zusaetzlich geprueft und gefunden hast.\n\n"
)
_FRAGEN_PROMPT = (
    "=== FOLGEFEHLER-KONTROLLE: NACHFRAGEN ===\n"
    "Wenn du ein Problem behoben oder etwas repariert hast, denk an moegliche Folgefehler: stell eine "
    "kurze Zwischenfrage, ob du auch nach Folgefehlern schauen und sie beheben sollst (z.B. ob das "
    "Programm nicht nur auf dem einen gemeldeten Weg, sondern auch ueber Taskleiste, Startmenue und "
    "Desktop-Symbol sauber startet). Erst wenn dein Mensch zustimmt, pruefst und behebst du die "
    "Folgefehler. Ohne Zustimmung meldest du die eigentliche Reparatur als erledigt und nennst die "
    "moegliche Folgepruefung nur als kurzes Angebot.\n\n"
)

# Reihenfolge = Anzeige-Reihenfolge.
MODI: dict[str, dict] = {
    "auto": {
        "label": "Automatisch (nach 'alles erlauben')",
        "beschreibung": "Mit Vollzugriff wie 'immer', sonst wie 'fragen' - der Standard.",
        "prompt": "",  # wird nie direkt benutzt - 'auto' wird ueber effektiv() aufgeloest
    },
    "immer": {
        "label": "Immer",
        "beschreibung": "Prueft nach einer Reparatur immer selbst auf Folgefehler und behebt sie gleich.",
        "prompt": _IMMER_PROMPT,
    },
    "fragen": {
        "label": "Jedes Mal fragen",
        "beschreibung": "Fragt nach einer Reparatur kurz nach, ob sie auf Folgefehler schauen soll.",
        "prompt": _FRAGEN_PROMPT,
    },
    "aus": {
        "label": "Aus",
        "beschreibung": "Keine zusaetzliche Folgefehler-Kontrolle.",
        "prompt": "",
    },
}

_ALIASE = {
    "automatisch": "auto", "standard": "auto", "default": "auto",
    "an": "immer", "immer_an": "immer", "always": "immer", "ein": "immer",
    "nachfragen": "fragen", "rueckfrage": "fragen", "frage": "fragen", "ask": "fragen",
    "off": "aus", "nie": "aus", "deaktiviert": "aus",
}


def normalisiere(wert) -> str:
    """Freundlich auf eine bekannte Einstellung abbilden; unbekannt -> Standard (auto)."""
    s = str(wert or "").strip().lower().replace(" ", "_").replace("-", "_")
    s = _ALIASE.get(s, s)
    return s if s in MODI else STANDARD


def effektiv(wert, vollzugriff: bool = False) -> str:
    """Was tatsaechlich gilt: 'auto' richtet sich nach Vollzugriff (-> immer / fragen),
    die anderen Werte bleiben, wie sie sind. Ergebnis ist nie 'auto'."""
    modus = normalisiere(wert)
    if modus == "auto":
        return "immer" if vollzugriff else "fragen"
    return modus


def label(wert) -> str:
    return MODI[normalisiere(wert)]["label"]


def prompt_block(wert, vollzugriff: bool = False) -> str:
    """System-Prompt-Zusatz fuer die effektive Einstellung ('aus' und der leere Fall = leer)."""
    return MODI[effektiv(wert, vollzugriff)]["prompt"]
