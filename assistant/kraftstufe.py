"""Werkzeug-Budget und Kraftstufe (Auftrag 7, Punkt 1 - Hauptwunsch).

Reine Logik ohne Seiteneffekte, damit leicht testbar und von ueberall nutzbar:

* Werkzeug-Budget = harte Obergrenze, wie viele EINZELNE Werkzeugaufrufe die KI in EINER
  Antwort (normaler Chat) hoechstens machen darf, bevor sie anhaelt und fragt, ob sie
  weitermachen soll. Standard 6, sinnvoll 1..20, 0 = unbegrenzt. Gilt fuer JEDES Gehirn,
  weil die Durchsetzung in der gemeinsamen Provider-Schleife sitzt.
* Kraftstufe = Sammelprofil. Es setzt das Budget UND steuert zusaetzlich ueber einen
  System-Prompt-Block, wie knapp bzw. gruendlich die KI arbeitet (Denk-Tiefe/Antwortlaenge).
  Drei Stufen: Sparflamme (3), Normalbetrieb (6), Volle Kraft (15).

Hinweis: Der Prompt-Block aendert nur das WIE (knapp/gruendlich). Die harte Grenze ist das
Budget - die greift bei jedem Gehirn gleich, egal was im Prompt steht.
"""
from __future__ import annotations

BUDGET_MIN = 1
BUDGET_MAX = 20
BUDGET_STANDARD = 6

STANDARD = "normal"

# Kurzer Hinweis, der als Werkzeug-Ergebnis zurueckkommt, wenn ein Aufruf das Budget
# gesprengt haette und deshalb NICHT ausgefuehrt wurde (die API braucht trotzdem eine Antwort
# auf jeden angefragten Aufruf).
BUDGET_SKIP = "Werkzeug-Budget erreicht - dieser Aufruf wurde nicht mehr ausgefuehrt."

_SPARFLAMME_PROMPT = (
    "=== KRAFTSTUFE: SPARFLAMME ===\n"
    "Arbeite betont sparsam. Nimm den kuerzesten Weg, nutze moeglichst wenige Werkzeuge, denke "
    "knapp statt ausfuehrlich und halte die Antwort kurz und auf den Punkt. Lies nur, was du "
    "wirklich brauchst, und verzichte auf ausschweifende Erklaerungen.\n\n"
)
_VOLLE_KRAFT_PROMPT = (
    "=== KRAFTSTUFE: VOLLE KRAFT ===\n"
    "Du darfst dir Zeit und Raum nehmen: gruendlich nachdenken, ruhig mehrere Werkzeuge "
    "einsetzen, Dinge sorgfaeltig pruefen und eine ausfuehrliche, vollstaendige Antwort geben. "
    "Vollstaendigkeit und Qualitaet gehen hier vor Knappheit.\n\n"
)

# Reihenfolge = Anzeige-Reihenfolge (sparsam -> stark).
STUFEN: dict[str, dict] = {
    "sparflamme": {
        "label": "Sparflamme",
        "budget": 3,
        "beschreibung": "Wenig Werkzeuge, knappe Antworten - spart Token und Zeit.",
        "prompt": _SPARFLAMME_PROMPT,
    },
    "normal": {
        "label": "Normalbetrieb",
        "budget": BUDGET_STANDARD,
        "beschreibung": "Ausgewogen - der Standard.",
        "prompt": "",
    },
    "volle_kraft": {
        "label": "Volle Kraft",
        "budget": 15,
        "beschreibung": "Viele Werkzeuge erlaubt, gruendlich und ausfuehrlich.",
        "prompt": _VOLLE_KRAFT_PROMPT,
    },
}

_ALIASE = {
    "spar": "sparflamme", "sparsam": "sparflamme",
    "normalbetrieb": "normal", "mittel": "normal", "standard": "normal",
    "voll": "volle_kraft", "vollekraft": "volle_kraft", "vollkraft": "volle_kraft",
    "maximal": "volle_kraft",
}


def normalisiere_stufe(stufe) -> str:
    """Freundlich auf eine bekannte Stufe abbilden; unbekannt -> Standard (normal)."""
    s = str(stufe or "").strip().lower().replace(" ", "_").replace("-", "_")
    s = _ALIASE.get(s, s)
    return s if s in STUFEN else STANDARD


def budget_klemmen(n) -> int:
    """Budget auf einen gueltigen Wert bringen: 0 = unbegrenzt, sonst 1..20."""
    try:
        n = int(n)
    except (TypeError, ValueError):
        return BUDGET_STANDARD
    if n <= 0:
        return 0
    return max(BUDGET_MIN, min(BUDGET_MAX, n))


def budget_fuer_stufe(stufe) -> int:
    return int(STUFEN[normalisiere_stufe(stufe)]["budget"])


def label(stufe) -> str:
    return STUFEN[normalisiere_stufe(stufe)]["label"]


def stufe_fuer_budget(n) -> str | None:
    """Welche Stufe hat genau dieses Budget? (sonst None = benutzerdefiniert)"""
    for key, data in STUFEN.items():
        if data["budget"] == n:
            return key
    return None


def prompt_block(stufe) -> str:
    """System-Prompt-Zusatz fuer die Stufe (normal = leer)."""
    return STUFEN[normalisiere_stufe(stufe)]["prompt"]


def anzeige(benutzt: int, budget: int) -> str:
    """Kleine Skala fuer die Statuszeile, z.B. 'Werkzeuge 2/6' (0 = unbegrenzt: 'Werkzeuge 2')."""
    if budget and int(budget) > 0:
        return f"Werkzeuge {int(benutzt)}/{int(budget)}"
    return f"Werkzeuge {int(benutzt)}"


def budget_satz(budget: int) -> str:
    """Der klare Satz, mit dem Nova am Budget anhaelt (statt stumm weiterzumachen)."""
    return (f"Werkzeug-Budget erreicht ({int(budget)}/{int(budget)}) - soll ich weitermachen? "
            "Schreib einfach 'weiter', dann bleibe ich mit weiteren Schritten dran.")
