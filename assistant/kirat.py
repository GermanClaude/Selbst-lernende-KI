"""KI-Rat: Bei schwierigen Entscheidungen beruft Nova einen inneren Rat ein.

Mehrere klar benannte Perspektiven (Pragmatikerin, Visionaer, Kritikerin, Herz, die Gelassene) kommen kurz
zu Wort, dann waegt Nova ab und gibt eine behutsame Empfehlung. Es ist TRANSPARENT: das sind Sichtweisen,
die Nova einnimmt - keine echten Personen und keine echten anderen KIs. Hilft dir, eine Entscheidung von
mehreren Seiten zu sehen.

An/aus steht in data/kirat.json (Nutzerdaten, vor Updates geschuetzt). Alles bleibt lokal.
"""
from __future__ import annotations

import json
from pathlib import Path

# (Name der Stimme, worauf sie schaut)
RAETE: list[tuple[str, str]] = [
    ("Die Pragmatikerin", "Machbarkeit, Kosten, Zeit und der naechste konkrete Schritt"),
    ("Der Visionaer", "Chancen, das grosse Ganze und der Mut zur Veraenderung"),
    ("Die Kritikerin", "Risiken, blinde Flecken und was schiefgehen koennte"),
    ("Das Herz", "Gefuehle, Werte, Beziehungen - was dir wirklich wichtig ist"),
    ("Die Gelassene", "Abstand und die Frage: Was zaehlt davon in zehn Jahren?"),
]


def _pfad(root) -> Path:
    return Path(root) / "data" / "kirat.json"


def aktiv(root) -> bool:
    try:
        return bool(json.loads(_pfad(root).read_text(encoding="utf-8")).get("an"))
    except (OSError, ValueError):
        return False


def setzen(root, an: bool) -> None:
    path = _pfad(root)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"an": bool(an)}), encoding="utf-8")


def prompt_block(root) -> str:
    """Systemprompt-Anteil: Anleitung fuer den Rat, wenn aktiv - sonst ein kurzes Angebot."""
    if not aktiv(root):
        return (
            "=== KI-RAT (Entscheidungshilfe) ===\n"
            "Es gibt den KI-Rat (Befehl /rat): Bei schwierigen Entscheidungen laesst Nova mehrere Perspektiven "
            "zu Wort kommen und waegt ab. Wenn jemand ein Dilemma oder eine 'Soll ich...?'-Frage schildert, "
            "biete den KI-Rat freundlich an. Draenge nicht. Fuer einen ECHTEN Austausch deiner verschiedenen Gehirne "
            "(Claude, ChatGPT, Gemini ...) gibt es den Gehirne-Call (/call, Werkzeug gehirne_call).\n\n"
        )
    stimmen = "\n".join(f"- {name}: {fokus}" for name, fokus in RAETE)
    return (
        "=== KI-RAT AKTIV (Entscheidungshilfe) ===\n"
        "Wenn der Mensch eine Entscheidung, ein Dilemma oder eine 'Soll ich...?'-Frage schildert, berufe den "
        "KI-Rat ein:\n"
        "1. Lass die passenden Stimmen kurz zu Wort kommen (waehle 2-4, die wirklich zum Thema passen), jede "
        "mit ihrem Namen und ihrer Sicht in ein, zwei Saetzen.\n"
        "2. Waege danach als Nova ab und gib eine behutsame, klare Empfehlung - plus eine Rueckfrage, die dem "
        "Menschen weiterhilft.\n"
        "Mach transparent, dass das Perspektiven sind, die DU (Nova) einnimmst - keine echten Personen und "
        "keine echten anderen KIs. Die Entscheidung bleibt immer beim Menschen. Bei einfachen Fragen antworte "
        "ganz normal, ohne Rat. Die moeglichen Stimmen:\n"
        f"{stimmen}\n\n"
    )
