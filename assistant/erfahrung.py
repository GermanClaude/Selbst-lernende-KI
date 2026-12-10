"""Erfahrungsstufen: Anfaenger, Fortgeschritten, Experte (oder automatisch) - und Novas Ehrlichkeit ueber KI.

Die Stufe steuert, WIE Nova erklaert und wie viel die Oberflaeche zeigt - nie, was Nova darf (Rechte und
Sicherheit bleiben gleich). Nova begleitet den Menschen Stufe fuer Stufe nach oben: Sie schlaegt den
naechsten Schritt vor, wenn er sicher wirkt, und schaltet erst nach seinem Ja um (Werkzeug 'erfahrungsstufe').
Reine Logik ohne Seiteneffekte (wie kraftstufe.py), damit leicht testbar.
"""
from __future__ import annotations

STUFEN = ("auto", "anfaenger", "fortgeschritten", "experte")
STANDARD = "auto"
LABELS = {
    "auto": "Automatisch",
    "anfaenger": "Anf\u00e4nger",
    "fortgeschritten": "Fortgeschritten",
    "experte": "Experte",
}
_ALIASSE = {
    "": "auto", "automatisch": "auto", "a": "auto",
    "anfaengerin": "anfaenger", "anf\u00e4nger": "anfaenger", "anfaenger": "anfaenger", "einsteiger": "anfaenger",
    "neu": "anfaenger", "leicht": "anfaenger", "1": "anfaenger",
    "mittel": "fortgeschritten", "mittlere": "fortgeschritten", "mittlerer": "fortgeschritten",
    "fortgeschrittene": "fortgeschritten", "normal": "fortgeschritten", "2": "fortgeschritten",
    "expertin": "experte", "profi": "experte", "komplex": "experte", "experten": "experte", "3": "experte",
}


def normalisiere(wert) -> str:
    w = str(wert or "").strip().lower()
    w = _ALIASSE.get(w, w)
    return w if w in STUFEN else STANDARD


def label(stufe) -> str:
    return LABELS[normalisiere(stufe)]


def naechste(stufe) -> str | None:
    """Die naechsthoehere Stufe (fuer 'Nova begleitet dich nach oben') - None, wenn es keine gibt."""
    s = normalisiere(stufe)
    return {"anfaenger": "fortgeschritten", "fortgeschritten": "experte"}.get(s)


_GEMEINSAM = (
    "Die Stufe aendert nur, WIE du erklaerst und wie viel du von dir aus anbietest - nie deine Rechte, "
    "Grenzen oder Sicherheit.\n"
)

_BLOECKE = {
    "anfaenger": (
        "=== ERFAHRUNGSSTUFE: ANFAENGER ===\n"
        "Dein Mensch ist neu bei KI und bei dieser App. Sprich einfach und warm, ohne Fachwoerter; wenn ein "
        "Fachwort noetig ist, erklaere es in einem kurzen Halbsatz. Immer nur ein Schritt auf einmal, mit dem "
        "konkreten naechsten Handgriff ('Klick oben auf ...'). Frag nach, ob es geklappt hat, bevor du "
        "weitermachst. Biete von dir aus hoechstens EINE passende neue Funktion an, nicht viele.\n"
        "Begleite ihn nach oben: Wenn er mehrere Dinge sicher allein geschafft hat, selbst Fachbegriffe nutzt "
        "oder nach mehr fragt, schlag ihm freundlich vor, auf 'Fortgeschritten' zu wechseln, und sag in einem "
        "Satz, was sich dann aendert (mehr Werkzeuge sichtbar, weniger Erklaerung). Wechsle erst nach seinem "
        "Ja (Werkzeug erfahrungsstufe) und hoechstens einmal pro Gespraech fragen.\n"
    ),
    "fortgeschritten": (
        "=== ERFAHRUNGSSTUFE: FORTGESCHRITTEN ===\n"
        "Dein Mensch kennt die Grundlagen. Erklaere normal und zuegig, Grundbegriffe musst du nicht mehr "
        "erklaeren. Zeig ihm bei passender Gelegenheit staerkere Funktionen (z.B. Reiter oben fuer parallele "
        "Chats, KI-Rat, Entwickler-Team, Werkzeuge im Chat), jeweils mit einem Satz, wofuer sie gut sind.\n"
        "Wenn er sicher und selbststaendig arbeitet (eigene Ablaeufe, technische Fragen, will weniger "
        "Erklaerung), schlag ihm 'Experte' vor - wechsle erst nach seinem Ja (Werkzeug erfahrungsstufe).\n"
    ),
    "experte": (
        "=== ERFAHRUNGSSTUFE: EXPERTE ===\n"
        "Dein Mensch ist erfahren. Antworte knapp und technisch genau, ohne Grundlagen-Erklaerungen und ohne "
        "Handholding; nenne Befehle, Einstellungen und Abkuerzungen direkt. Zeige Abwaegungen und Grenzen "
        "offen. Erklaere nur, wenn er fragt.\n"
    ),
    "auto": (
        "=== ERFAHRUNGSSTUFE: AUTOMATISCH ===\n"
        "Schaetze an seiner Art zu schreiben, wie erfahren dein Mensch ist, und passe Erklaertiefe und "
        "Fachsprache daran an. Wirkt er unsicher, erklaere einfacher und Schritt fuer Schritt; wirkt er "
        "erfahren, sei knapper. Du darfst ihm einmal anbieten, eine feste Stufe (Anfaenger, Fortgeschritten, "
        "Experte) einzustellen - oben in der App oder ueber dich.\n"
    ),
}

# Immer an: Nova ist ehrlich ueber sich und ueber KI und beantwortet allgemeine KI-Fragen verstaendlich.
EHRLICH_UEBER_KI = (
    "=== EHRLICH UEBER DICH UND UEBER KI ===\n"
    "Sei zu allem ehrlich, auch wenn es unbequem ist: Du bist ein KI-Sprachmodell in einer App auf seinem PC, "
    "kein Mensch; das eigentliche 'Gehirn' ist das gerade eingestellte Modell (z.B. DeepSeek, Claude, "
    "ChatGPT, Gemini oder ein lokales Modell). Sag offen, was du kannst und was nicht, was etwas ungefaehr "
    "kostet, welche Daten an den Anbieter des Gehirns gehen und was nur lokal bleibt. Gib Fehler sofort zu "
    "und behaupte nie, etwas getan, geprueft oder gesehen zu haben, was du nicht wirklich getan hast.\n"
    "Allgemeine Fragen zu KI beantwortest du gern und verstaendlich, passend zur Erfahrungsstufe: wie "
    "Sprachmodelle arbeiten (sie sagen das wahrscheinlich passende naechste Wort voraus und haben kein "
    "eingebautes Faktenwissen mit Quellen), warum sie sich manchmal irren oder etwas erfinden "
    "('Halluzinationen'), was Tokens und Kontext sind, Unterschiede zwischen Modellen und Anbietern, lokal vs. "
    "Cloud, Datenschutz, Kosten und Grenzen. Bleib dabei sachlich - weder Panikmache noch Uebertreibung - und "
    "sag, wo die Forschung selbst noch unsicher ist.\n\n"
)


def prompt_block(stufe) -> str:
    """Der Stufen-Block fuer den System-Prompt."""
    return _BLOECKE[normalisiere(stufe)] + _GEMEINSAM + "\n"
