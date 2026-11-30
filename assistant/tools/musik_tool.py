"""Werkzeug: Nova komponiert ein kurzes, abspielbares Musikstueck als MIDI-Datei (lokal, kostenlos)."""
from __future__ import annotations

from pathlib import Path

from .base import Tool, ToolContext


class MusikKomponierenTool(Tool):
    name = "musik_komponieren"
    description = (
        "Komponiert ein kurzes, ABSPIELBARES Musikstueck und speichert es als MIDI-Datei (.mid) im "
        "Arbeitsordner (musik/...). Kostenlos und offline - kein Dienst noetig. Gib die Melodie in "
        "einfacher Notenschrift an: je Ton 'Note/Dauer', Dauer in Vierteln (1 = Viertel, 2 = Halbe, "
        "0.5 = Achtel). Mehrere Toene gleichzeitig (Akkord) mit '+': 'C4+E4+G4/2'. Pause: 'R/1'. Noten als "
        "Buchstabe+Oktave: C4 ist das mittlere C, Vorzeichen mit # oder b (z.B. F#4, Eb5). Beispiel noten: "
        "'C4/1 E4/1 G4/1 C5/1 G4/2 E4/2 C4/2'. tempo in BPM (Standard 120). Nutze das, wenn dein Mensch ein "
        "Musikstueck, eine Melodie oder ein Lied als Datei moechte: komponiere ein VOLLSTAENDIGES kleines "
        "Stueck mit Anfang, Mitte und Schluss, passend zu Stimmung, Stil und Wunsch."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "noten": {"type": "string",
                      "description": "Notenschrift, z.B. 'C4/1 E4/1 G4/2 R/1 C4+E4+G4/2' (Ton/Dauer-in-Vierteln)"},
            "titel": {"type": "string", "description": "Titel des Stuecks (wird der Dateiname)"},
            "tempo": {"type": "integer", "description": "Tempo in BPM, Standard 120"},
        },
        "required": ["noten"],
    }

    def run(self, ctx: ToolContext, noten: str, titel: str = "", tempo: int = 120) -> str:
        from .. import musik

        ordner = getattr(ctx.permissions, "workspace_root", None)
        if not ordner:
            return "Es gibt gerade keinen Arbeitsordner, in den ich das Stueck legen koennte."
        try:
            pfad = musik.komponieren(ordner, noten or "", tempo=tempo or 120, titel=titel or "")
        except Exception as exc:  # noqa: BLE001
            return f"Das Komponieren ging schief: {exc}"
        if pfad is None:
            return ("In der Notenschrift waren keine erkennbaren Noten. Format je Ton: 'Note/Dauer', z.B. "
                    "'C4/1 E4/1 G4/2' (C4 = mittleres C, Dauer in Vierteln, Akkord mit +, Pause mit R).")
        anzahl = len(musik.noten_parsen(noten))
        return (f"Fertig - ein Musikstueck mit {anzahl} Noten als MIDI gespeichert: musik/{Path(pfad).name}. "
                "Abspielbar mit jedem Media-Player oder Musikprogramm (oder in eine echte Aufnahme umwandeln).")


def register(registry) -> None:
    registry.register(MusikKomponierenTool())
