"""Werkzeug 'oberflaeche_sprache': Nova uebersetzt ihre eigene Bedienoberflaeche SELBST in weitere Sprachen.

Die Oberflaeche kennt 50 Sprachen; mitgeliefert sind nur einige vollstaendig, der Rest faellt auf Englisch
zurueck (assistant/sprachen.py). Mit diesem Werkzeug holt Nova die noch nicht uebersetzten deutschen
Oberflaechen-Texte einer Zielsprache ('fehlend'), uebersetzt sie selbst und gibt sie zurueck ('eintragen').
Das Ergebnis wird lokal gespeichert (data/locales) und ueberlebt Updates. Nur Oberflaechen-Texte -
nichts Heikles, kein Datei- oder Netzzugriff ausser diesen Sprachdateien.
"""
from __future__ import annotations

from .base import Tool, ToolContext


class OberflaecheSpracheTool(Tool):
    name = "oberflaeche_sprache"
    description = (
        "Uebersetzt Novas eigene Bedienoberflaeche in eine der 50 Sprachen (Selbstuebersetzung). "
        "aktion: 'sprachen' (Codes + Fortschritt je Sprache), 'fortschritt' (code: wie viel ist schon "
        "uebersetzt), 'fehlend' (code [,anzahl]: liefert bis zu 'anzahl' noch nicht uebersetzte deutsche "
        "Oberflaechen-Texte - die uebersetzt DU dann), 'eintragen' (code, schluessel[], uebersetzungen[]: "
        "die uebersetzten Texte speichern; beide Listen GLEICH lang und in GLEICHER Reihenfolge - "
        "schluessel = die deutschen Originaltexte aus 'fehlend', uebersetzungen = deine Uebersetzungen; "
        "Platzhalter wie {name} genau uebernehmen). Wiederhole fehlend->eintragen, bis 'offen' 0 ist. "
        "Deutsch (de) und Englisch (en) brauchen nichts."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string", "enum": ["sprachen", "fortschritt", "fehlend", "eintragen"]},
            "code": {"type": "string", "description": "Sprachcode, z.B. 'tr', 'pl', 'ar'"},
            "anzahl": {"type": "integer", "description": "fehlend: wie viele Texte auf einmal (Standard 25, max 60)"},
            "schluessel": {"type": "array", "items": {"type": "string"},
                           "description": "eintragen: die deutschen Originaltexte (aus 'fehlend')"},
            "uebersetzungen": {"type": "array", "items": {"type": "string"},
                               "description": "eintragen: die Uebersetzungen, gleiche Reihenfolge wie schluessel"},
        },
        "required": ["aktion"],
    }

    def run(self, ctx: ToolContext, aktion: str = "", code: str = "", anzahl: int = 25,
            schluessel=None, uebersetzungen=None) -> str:
        from .. import sprachen as S

        if aktion == "sprachen":
            zeilen = []
            for e in S.sprachen():
                f = S.fortschritt(e.get("code", ""))
                zeilen.append(f"- {e.get('code')}: {e.get('en') or e.get('code')} ({f['prozent']}%)")
            return ("Oberflaechen-Sprachen (Code: Name (Fortschritt)). Deutsch/Englisch brauchen nichts:\n"
                    + "\n".join(zeilen))

        code = (code or "").strip().lower()
        if aktion in ("fortschritt", "fehlend", "eintragen") and not S.ist_bekannt(code):
            return f"Unbekannter Sprachcode '{code}'. 'sprachen' zeigt die moeglichen Codes."

        if aktion == "fortschritt":
            f = S.fortschritt(code)
            return (f"{code}: {f['uebersetzt']}/{f['gesamt']} Oberflaechen-Texte uebersetzt "
                    f"({f['prozent']}%), {f['fehlen']} fehlen noch.")

        if aktion == "fehlend":
            try:
                anzahl = max(1, min(int(anzahl or 25), 60))
            except (TypeError, ValueError):
                anzahl = 25
            if code in ("de", "en"):
                return f"'{code}' ist Quelle/Stammliste - da ist nichts zu uebersetzen."
            fehlt = S.fehlende_schluessel(code, grenze=anzahl)
            if not fehlt:
                return f"Fuer {code} ist nichts offen - die Oberflaeche ist vollstaendig uebersetzt."
            offen = len(S.fehlende_schluessel(code))
            return (f"Noch offen fuer {code} ({S.name_en(code) or code}): {offen}. Uebersetze die folgenden "
                    f"{len(fehlt)} deutschen Oberflaechen-Texte und gib sie mit aktion='eintragen', code='{code}' "
                    f"zurueck (schluessel = diese Texte unveraendert, uebersetzungen = deine Uebersetzungen in "
                    f"gleicher Reihenfolge; Platzhalter wie {{name}} genau uebernehmen):\n"
                    + "\n".join(f"{i + 1}. {k}" for i, k in enumerate(fehlt)))

        if aktion == "eintragen":
            schl = [str(s) for s in (schluessel or [])]
            ueb = [str(u) for u in (uebersetzungen or [])]
            if not schl or len(schl) != len(ueb):
                return ("Bitte 'schluessel' und 'uebersetzungen' als zwei gleich lange Listen in gleicher "
                        "Reihenfolge angeben.")
            r = S.eintragen(code, dict(zip(schl, ueb)))
            if not r.get("ok"):
                return r.get("error", "Konnte nicht eintragen.")
            offen = r.get("offen", 0)
            schluss = (" Fertig - die Oberflaeche ist jetzt vollstaendig in dieser Sprache."
                       if not offen else f" Noch {offen} offen - mach mit 'fehlend' weiter.")
            return f"{r['neu']} Uebersetzung(en) fuer {code} gespeichert.{schluss}"

        return "Unbekannte Aktion. Moeglich: sprachen, fortschritt, fehlend, eintragen."


def register(registry) -> None:
    registry.register(OberflaecheSpracheTool())
