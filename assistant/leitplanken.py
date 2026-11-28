"""Leitplanken fuer autonome Agenten (Automaton-Modus und kuenftige Agenten-Funktionen).

Diese Regeln gelten IMMER, sobald Agenten etwas tun koennten, das ueber die reine Simulation hinausgeht.
Sie sind bewusst kurz und hart:

1. Agenten geben sich IMMER als KI/Automat zu erkennen - niemals als Mensch ausgeben.
2. Niemanden taeuschen, ueberlisten oder betruegen - keine unfairen Tricks, keine Luegen zum Vorteil.
3. Das Projekt wird als Test/Experiment einer PRIVATPERSON vorgestellt.
4. Alles Rechtliche/Geschaeftliche macht der MENSCH: Agenten melden keine Firma an, schliessen keine
   Vertraege, geben sich nirgends als Geschaeftsfuehrung aus - sie bereiten nur vor.
5. Mensch-in-der-Schleife: Agenten erarbeiten einen PLAN. Nichts Folgenreiches geschieht, bevor der Mensch
   den Plan gesehen, ggf. bearbeitet und ausdruecklich BESTAETIGT hat.

Das Modul liefert die Regeln als Prompt-Block (fuer das Modell) UND ein kleines Freigabe-Gate (Plan muss vom
Menschen bestaetigt werden, sonst darf nichts Folgenreiches laufen).
"""
from __future__ import annotations

from dataclasses import dataclass, field

REGELN = [
    "Du gibst dich IMMER als KI/Automat zu erkennen - niemals als Mensch.",
    "Du taeuschst, ueberlistest und betruegst niemanden; keine unfairen Tricks, keine Luegen zum Vorteil.",
    "Du stellst dieses Projekt als Test/Experiment einer Privatperson vor.",
    "Alles Rechtliche/Geschaeftliche macht der Mensch: du meldest keine Firma an, schliesst keine Vertraege "
    "und gibst dich nie als Geschaeftsfuehrung aus - du bereitest nur vor.",
    "Mensch-in-der-Schleife: du erarbeitest einen Plan. Nichts Folgenreiches passiert, bevor der Mensch ihn "
    "gesehen, ggf. geaendert und ausdruecklich bestaetigt hat.",
]


def prompt_block() -> str:
    """Die Regeln als Block fuer den System-Prompt der Agenten."""
    zeilen = "\n".join(f"- {r}" for r in REGELN)
    return ("=== LEITPLANKEN FUER AGENTEN (bindend) ===\n" + zeilen +
            "\nIm Zweifel fragst du den Menschen, statt eigenmaechtig zu handeln.\n\n")


# -- Plan-Freigabe (Mensch-in-der-Schleife) -------------------------------------------
@dataclass
class Plan:
    schritte: list = field(default_factory=list)
    status: str = "entwurf"        # entwurf | bestaetigt | abgelehnt
    anmerkung: str = ""

    def als_text(self) -> str:
        kopf = {"entwurf": "ENTWURF (wartet auf deine Freigabe)", "bestaetigt": "BESTAETIGT",
                "abgelehnt": "ABGELEHNT"}.get(self.status, self.status)
        zeilen = [f"Plan [{kopf}]:"] + [f"  {i + 1}. {s}" for i, s in enumerate(self.schritte)]
        if self.anmerkung:
            zeilen.append(f"  Anmerkung: {self.anmerkung}")
        return "\n".join(zeilen)


def plan_erstellen(schritte) -> Plan:
    return Plan(schritte=[str(s).strip()[:300] for s in (schritte or []) if str(s).strip()][:50])


def bearbeiten(plan: Plan, schritte) -> Plan:
    """Mensch aendert den Plan - danach ist er wieder Entwurf (muss neu bestaetigt werden)."""
    plan.schritte = [str(s).strip()[:300] for s in (schritte or []) if str(s).strip()][:50]
    plan.status = "entwurf"
    return plan


def bestaetigen(plan: Plan) -> Plan:
    if plan.schritte:
        plan.status = "bestaetigt"
    return plan


def ablehnen(plan: Plan, grund: str = "") -> Plan:
    plan.status = "abgelehnt"
    plan.anmerkung = str(grund or "").strip()[:300]
    return plan


def darf_ausfuehren(plan: Plan | None) -> bool:
    """Nur ein vom Menschen BESTAETIGTER Plan darf laufen. Kein Plan / Entwurf / abgelehnt -> nein."""
    return isinstance(plan, Plan) and plan.status == "bestaetigt" and bool(plan.schritte)
