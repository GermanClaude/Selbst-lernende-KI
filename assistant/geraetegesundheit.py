"""Geraete-/Hardware-Gesundheit aus einer Messung beurteilen (rein, testbar).

Nimmt die Werte von systemstatus.messen() (cpu %, ram %, akku %, am_netz, laufzeit_h) und sagt in
Klartext, ob alles gesund ist oder etwas gegengesteuert werden sollte. Der 'Geraetemanager'-Gedanke:
Ueberlastung erkennen und Tipps geben - aber NUR melden, nie selbst eingreifen (keine automatischen
Optimierungen; das entscheidet der Mensch). Ohne Umlaute im Quelltext (ae/oe/ue)."""
from __future__ import annotations

GUT, ACHTUNG, KRITISCH = "gut", "achtung", "kritisch"
_RANG = {GUT: 0, ACHTUNG: 1, KRITISCH: 2}

# Schwellen (Prozent bzw. Stunden) - bewusst konservativ, damit es nicht staendig warnt.
CPU_ACHTUNG, CPU_KRITISCH = 85.0, 97.0
RAM_ACHTUNG, RAM_KRITISCH = 85.0, 95.0
AKKU_NIEDRIG, AKKU_KRITISCH = 20, 8
LAUFZEIT_LANG_H = 24 * 7     # eine Woche Dauerbetrieb -> Neustart-Tipp


def _zahl(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def urteil(messung: dict) -> dict:
    """{stufe, warnungen, tipps, text} zu einer Messung. Fehlende Werte (None) werden uebersprungen."""
    m = messung or {}
    warnungen: list[str] = []
    tipps: list[str] = []
    stufe = GUT

    def hoch(neu: str) -> None:
        nonlocal stufe
        if _RANG[neu] > _RANG[stufe]:
            stufe = neu

    cpu = _zahl(m.get("cpu"))
    if cpu is not None:
        if cpu >= CPU_KRITISCH:
            warnungen.append(f"CPU dauerhaft am Anschlag ({cpu:.0f} Prozent).")
            tipps.append("Schau im Task-Manager, welches Programm die CPU frisst - notfalls beenden.")
            hoch(KRITISCH)
        elif cpu >= CPU_ACHTUNG:
            warnungen.append(f"CPU stark ausgelastet ({cpu:.0f} Prozent).")
            hoch(ACHTUNG)

    ram = _zahl(m.get("ram"))
    if ram is not None:
        if ram >= RAM_KRITISCH:
            warnungen.append(f"Arbeitsspeicher fast voll ({ram:.0f} Prozent).")
            tipps.append("Schliess ein paar Programme oder Browser-Tabs - sonst wird der PC langsam.")
            hoch(KRITISCH)
        elif ram >= RAM_ACHTUNG:
            warnungen.append(f"Arbeitsspeicher wird knapp ({ram:.0f} Prozent).")
            hoch(ACHTUNG)

    akku = _zahl(m.get("akku"))
    am_netz = m.get("am_netz")
    if akku is not None:
        if am_netz is False and akku <= AKKU_KRITISCH:
            warnungen.append(f"Akku sehr niedrig ({akku:.0f} Prozent) und nicht am Netz.")
            tipps.append("Ladegeraet anstecken.")
            hoch(KRITISCH)
        elif am_netz is False and akku <= AKKU_NIEDRIG:
            warnungen.append(f"Akku niedrig ({akku:.0f} Prozent).")
            hoch(ACHTUNG)
        elif am_netz is True and akku >= 100:
            tipps.append("Akku ist voll und haengt noch am Netz - Ladegeraet ziehen schont den Akku.")

    laufzeit = _zahl(m.get("laufzeit_h"))
    if laufzeit is not None and laufzeit >= LAUFZEIT_LANG_H:
        tipps.append(f"Der PC laeuft seit ueber {int(laufzeit // 24)} Tagen - ein Neustart tut ihm gut.")

    if stufe == GUT and not warnungen:
        text = "Alles im gruenen Bereich - keine Ueberlastung."
    else:
        text = {ACHTUNG: "Ein paar Dinge im Auge behalten:",
                KRITISCH: "Achtung - bitte gegensteuern:"}[stufe] + " " + " ".join(warnungen)
    if tipps:
        text += " Tipp: " + " ".join(tipps)
    return {"stufe": stufe, "warnungen": warnungen, "tipps": tipps, "text": text}
