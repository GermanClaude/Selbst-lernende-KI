"""Werkzeug "folgen_pruefen" (Folgenabschaetzung, 18.12.2026): Nova schaetzt riskante System-Eingriffe vorher ein,
prueft VOR einem Neustart, ob Treiber-Reste den Start verhindern wuerden, repariert haengende Filter-Eintraege
gezielt und legt Wiederherstellungspunkte an. Technik: assistant/folgen.py."""
from __future__ import annotations

from ..permissions import Risk
from .base import Tool, ToolContext


class FolgenTool(Tool):
    name = "folgen_pruefen"
    description = (
        "Folgen abschaetzen, BEVOR du etwas am System aenderst. aktion 'einschaetzen' (text = geplanter Befehl oder "
        "Programmname): sagt, ob der Eingriff den Windows-Start gefaehrden kann. 'neustart_pruefen': VOR jedem "
        "Neustart/Herunterfahren nach einer Deinstallation, Treiber- oder Dienst-Aenderung - findet Treiber-Reste, die "
        "den Start verhindern wuerden (nur lesen). 'reparieren': entfernt genau die haengenden Filter-Eintraege, die "
        "neustart_pruefen gefunden hat. 'wiederherstellungspunkt': Windows-Wiederherstellungspunkt anlegen."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string", "enum": ["einschaetzen", "neustart_pruefen", "reparieren",
                                                  "wiederherstellungspunkt"]},
            "text": {"type": "string", "description": "Bei 'einschaetzen': der geplante Befehl oder Programmname"},
        },
        "required": ["aktion"],
    }

    def run(self, ctx: ToolContext, aktion: str, text: str = "") -> str:
        from .. import folgen as F

        reg = ctx.extra.get("folgen_registry")
        datei_da = ctx.extra.get("folgen_datei_da")
        if aktion == "einschaetzen":
            ctx.permissions.require(Risk.SAFE, "Folgen eines Eingriffs einschaetzen")
            if not str(text or "").strip():
                return "Bitte text angeben (geplanter Befehl oder Programmname)."
            folge = F.befehl_einschaetzen(text) or F.programm_einschaetzen(text)
            if folge is None:
                return ("Keine besonderen Folgen fuer den Windows-Start erkannt. Trotzdem: sag deinem Menschen vorher "
                        "kurz, was du tust.")
            if folge.art == "neustart":
                return "Das ist ein Neustart/Herunterfahren - vorher aktion 'neustart_pruefen'."
            return (f"{folge.titel}: {folge.warnung}\nSag das deinem Menschen VORHER in einfachen Worten "
                    "(was schlimmstenfalls passiert, wie du vorsorgst) und warte auf sein Ja.")
        if aktion == "neustart_pruefen":
            ctx.permissions.require(Risk.SAFE, "Neustart-Check (Registry nur lesen)")
            return F.befunde_text(F.neustart_pruefen(reg=reg, datei_da=datei_da))
        if aktion == "reparieren":
            befunde = [b for b in F.neustart_pruefen(reg=reg, datei_da=datei_da) if b.get("art") == "filter"]
            if not befunde:
                return "Es gibt keine haengenden Filter-Eintraege - nichts zu reparieren."
            ergebnisse = []
            for b in befunde:
                ctx.permissions.require(
                    Risk.DANGEROUS,
                    f"Haengenden Filter-Eintrag \u201e{b['name']}\u201c entfernen (nur diesen; der Rest der Liste "
                    f"bleibt). Grund: {b['text']}")
                try:
                    ergebnisse.append(F.filter_entfernen(b, reg=reg))
                except PermissionError:
                    ergebnisse.append(f"\u201e{b['name']}\u201c: Dafuer braucht Nova Administratorrechte (Nova als "
                                      "Administrator starten).")
                except OSError as exc:
                    ergebnisse.append(f"\u201e{b['name']}\u201c: ging nicht ({exc}).")
            rest = F.blockierend(F.neustart_pruefen(reg=reg, datei_da=datei_da))
            ergebnisse.append("Neustart-Check danach: " + ("alles in Ordnung." if not rest else F.befunde_text(rest)))
            return "\n".join(ergebnisse)
        if aktion == "wiederherstellungspunkt":
            ctx.permissions.require(Risk.MODERATE, "Windows-Wiederherstellungspunkt anlegen")
            anlegen = ctx.extra.get("folgen_punkt")
            if anlegen is None:
                from ..feedback import testlauf_ohne_netz

                if testlauf_ohne_netz():
                    return "Im Testlauf wird kein echter Wiederherstellungspunkt angelegt."
                anlegen = F.wiederherstellungspunkt
            ok, meldung = anlegen(str(text or "von Hand"))
            return meldung
        return "Unbekannte Aktion."


def register(registry) -> None:
    registry.register(FolgenTool())
