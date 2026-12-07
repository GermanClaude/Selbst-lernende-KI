"""Werkzeug 'koeder': Koeder-Modus (Canarytoken) an/aus/status.

Legt eine verlockend benannte Koeder-Datei auf den Desktop. Oeffnet jemand sie, meldet Nova das
(Datum, Uhrzeit, IP des oeffnenden Geraets, Browser-Kennung) und schickt - falls eingerichtet -
eine Alarm-Mail an den Nutzer. Nur melden, es wird niemandem etwas angetan.
"""
from __future__ import annotations

from ..permissions import Risk
from .base import Tool, ToolContext


class KoederTool(Tool):
    name = "koeder"
    description = (
        "Koeder-Modus (Canarytoken, Einbruchsmelder fuer Dateien) steuern. Legt eine verlockend benannte "
        "Koeder-Datei auf den Desktop; wird sie geOEFFNET, meldet Nova Datum, Uhrzeit, IP des oeffnenden "
        "Geraets und Browser-Kennung und schickt - falls eine Alarm-Mail eingerichtet ist - eine Warnung. "
        "aktion: 'an' (aktivieren; optional email = wohin die Warnung geht, konto_id = welches Postfach "
        "verschickt, name = Dateiname, port), 'aus' (Koeder + Horchdienst abschalten, Datei loeschen), "
        "'status'. NUR melden - es wird niemandem geschadet, und es wird nie automatisch irgendetwas bezahlt "
        "oder geloescht ausser der Koeder-Datei selbst."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string", "enum": ["an", "aus", "status"]},
            "email": {"type": "string", "description": "an: Adresse, an die die Alarm-Mail gehen soll"},
            "konto_id": {"type": "string", "description": "an: ID des Postfachs, das die Alarm-Mail verschickt"},
            "name": {"type": "string", "description": "an: Dateiname des Koeders (Standard Passwoerter-privat.html)"},
            "port": {"type": "integer", "description": "an: Port des Horchdienstes (Standard 8787)"},
        },
        "required": ["aktion"],
    }

    def run(self, ctx: ToolContext, aktion: str = "status", email: str = "", konto_id: str = "",
            name: str = "", port: int = 0) -> str:
        from .. import canary

        root = getattr(ctx.extra.get("config"), "project_root", None) or ctx.extra.get("app_root")
        if root is None:
            return "Mir fehlt der Projektordner - der Koeder-Modus geht hier gerade nicht."
        aktion = (aktion or "status").strip().lower()

        if aktion in ("status", "zustand"):
            s = canary.status(root)
            if not s["aktiv"]:
                return "Koeder-Modus ist AUS. Mit aktion='an' lege ich eine Koeder-Datei auf den Desktop."
            zeilen = [f"Koeder-Modus ist AN. Datei: {s.get('datei') or s.get('name')}",
                      f"Alarm-Mail: {s['email'] or 'nicht eingerichtet'}",
                      f"Horchdienst laeuft: {'ja' if s['listener_laeuft'] else 'nein'}",
                      f"Bisherige Treffer: {s['treffer']}"]
            if s.get("letzter_treffer"):
                lt = s["letzter_treffer"]
                zeilen.append(f"Letzter Treffer: {lt.get('zeit')} von IP {lt.get('ip')}")
            return "\n".join(zeilen)

        if aktion in ("aus", "stop", "deaktivieren", "abschalten", "ein_aus"):
            r = canary.deaktivieren(root)
            geloescht = " Koeder-Datei geloescht." if r.get("datei_geloescht") else ""
            return f"Koeder-Modus AUS.{geloescht}"

        if aktion in ("an", "ein", "aktivieren", "start"):
            email = (email or "").strip()
            konto_id = (konto_id or "").strip()
            if email and not konto_id:
                from .. import mailclient

                konten = mailclient.konten_laden(root)
                if len(konten) == 1:
                    konto_id = konten[0].get("id", "")
                elif len(konten) > 1:
                    liste = "; ".join(f"{k.get('id')} = {k.get('email')}" for k in konten)
                    return ("Welches Postfach soll die Alarm-Mail verschicken? Bitte konto_id angeben. "
                            f"Vorhandene Postfaecher: {liste}")
            hinweis = ""
            if email and not konto_id:
                hinweis = (" Hinweis: Noch kein Postfach eingerichtet - ich protokolliere die Treffer, kann "
                           "aber noch keine Alarm-Mail senden. Richte zuerst ein Mail-Konto ein.")
            elif not email:
                hinweis = (" Hinweis: Keine Alarm-Mail angegeben - ich protokolliere Treffer nur. Gib email "
                           "(und ggf. konto_id) an, damit ich dich per Mail warne.")
            ctx.permissions.require(Risk.MODERATE,
                                    "Koeder-Datei auf den Desktop legen und einen kleinen Horchdienst starten")
            r = canary.aktivieren(root, email=email, konto_id=konto_id, name=(name or None),
                                  port=int(port or canary.STANDARD_PORT))
            if not r.get("ok"):
                return r.get("error", "Konnte den Koeder-Modus nicht einschalten.")
            return (f"Koeder-Modus AN. Koeder-Datei liegt auf dem Desktop: {r['datei']}. "
                    f"Horchdienst {('laeuft' if r.get('listener') else 'konnte den Port nicht belegen')} "
                    f"(Port {r.get('port')}). Wird die Datei geoeffnet, melde ich Datum, Uhrzeit, IP und "
                    f"Browser-Kennung" + (f" an {email}." if email else ".") + hinweis)

        return "Unbekannte Aktion. Moeglich: an, aus, status."


def register(registry) -> None:
    registry.register(KoederTool())
