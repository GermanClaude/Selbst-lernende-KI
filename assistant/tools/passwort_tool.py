"""Werkzeug 'passwort': die Staerke eines Passworts pruefen oder ein starkes Passwort erzeugen.

'erzeugen' nutzt kryptografisch sicheren Zufall (secrets). Das Werkzeug traegt NICHTS irgendwo ein -
es zeigt nur die Einschaetzung bzw. das neue Passwort; speichern (Tresor) und benutzen tust du selbst.
Die Staerke-Einschaetzung ist eine Heuristik, KEINE Garantie.
"""
from __future__ import annotations

from .base import Tool, ToolContext

_STUFE = {"schwach": "SCHWACH", "mittel": "mittel", "stark": "stark", "sehr_stark": "sehr stark"}


class PasswortTool(Tool):
    name = "passwort"
    description = (
        "Passwort-Hilfe. aktion 'pruefen': schaetzt die Staerke eines Passworts ('passwort') ein "
        "(schwach/mittel/stark/sehr stark + Gruende/Tipps) - Heuristik, keine Garantie. aktion 'erzeugen': "
        "erzeugt ein starkes Passwort mit sicherem Zufall (Optionen: 'laenge' Standard 20, 'sonderzeichen', "
        "'zahlen', 'grossbuchstaben', 'anzahl'). Das Werkzeug traegt nichts irgendwo ein und loggt sich "
        "nirgends an - es zeigt nur die Einschaetzung bzw. das neue Passwort; speichern (Tresor) tust du selbst."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string", "enum": ["pruefen", "erzeugen"]},
            "passwort": {"type": "string", "description": "Bei 'pruefen': das einzuschaetzende Passwort."},
            "laenge": {"type": "integer", "description": "Bei 'erzeugen': Laenge (Standard 20, 8-128)."},
            "sonderzeichen": {"type": "boolean", "description": "Bei 'erzeugen': Sonderzeichen? Standard ja."},
            "zahlen": {"type": "boolean", "description": "Bei 'erzeugen': Zahlen? Standard ja."},
            "grossbuchstaben": {"type": "boolean", "description": "Bei 'erzeugen': Grossbuchstaben? Standard ja."},
            "anzahl": {"type": "integer", "description": "Bei 'erzeugen': wie viele Vorschlaege (Standard 1, max 10)."},
        },
        "required": ["aktion"],
    }

    def run(self, ctx: ToolContext, aktion: str, passwort: str = "", laenge: int = 20,
            sonderzeichen: bool = True, zahlen: bool = True, grossbuchstaben: bool = True,
            anzahl: int = 1) -> str:
        from .. import passwort as P

        if aktion == "pruefen":
            if not (passwort or "").strip():
                return "Bitte das zu pruefende Passwort als 'passwort' angeben."
            e = P.staerke(passwort)
            zeilen = [f"Staerke: {_STUFE.get(e['stufe'], e['stufe'])} "
                      f"({e['score']}/100, ~{e['bits']} Bit Entropie)"]
            zeilen += [f"- {g}" for g in e["gruende"]]
            if e["tipps"]:
                zeilen.append("Tipps:")
                zeilen += [f"- {t}" for t in e["tipps"]]
            return "\n".join(zeilen)

        if aktion == "erzeugen":
            pws = P.erzeugen(laenge=laenge, sonderzeichen=sonderzeichen, zahlen=zahlen,
                             grossbuchstaben=grossbuchstaben, anzahl=anzahl)
            e = P.staerke(pws[0])
            kopf = (f"Erzeugt (kryptografisch sicherer Zufall), {_STUFE.get(e['stufe'], e['stufe'])} "
                    f"({e['score']}/100, ~{e['bits']} Bit):")
            return (f"{kopf}\n" + "\n".join(pws)
                    + "\n\nSpeichere es sicher (Tresor: /zugang), nutze es nur fuer EIN Konto und "
                      "gib es nicht im Chat weiter.")

        return "Unbekannte Aktion (pruefen, erzeugen)."


def register(registry) -> None:
    registry.register(PasswortTool())
