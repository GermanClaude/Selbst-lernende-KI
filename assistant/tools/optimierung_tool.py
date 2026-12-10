"""Werkzeug 'pc_optimieren' (Geraetemanager): Vorschlaege zeigen und - NUR nach Rueckfrage - anwenden.

Autostart-Programme aus/an (umkehrbar, wie im Task-Manager), Energieplan wechseln (umkehrbar), alte
temporaere Dateien loeschen (NICHT umkehrbar, eigene Rueckfrage als Loeschen). Alles landet im Verlauf;
umkehrbare Schritte lassen sich mit 'rueckgaengig' zuruecknehmen. Logik: assistant/optimierung.py.
"""
from __future__ import annotations

from ..permissions import Risk
from .base import Tool, ToolContext


def _root(ctx: ToolContext):
    return getattr(ctx.extra.get("config"), "project_root", None) or ctx.extra.get("app_root")


def _system(ctx: ToolContext):
    fabrik = ctx.extra.get("optimierung_system")
    if callable(fabrik):
        return fabrik()
    from .. import optimierung
    return optimierung.System()


class PcOptimierenTool(Tool):
    name = "pc_optimieren"
    description = (
        "Geraetemanager: den PC gezielt optimieren - erst zeigen, dann NUR nach Zustimmung anwenden. aktion: "
        "'vorschlaege' (Autostarts mit Einordnung verzichtbar/wichtig/unbekannt, Energieplaene, sinnvolle "
        "Schritte - aendert nichts), 'autostart_aus' / 'autostart_an' (name = Programm aus der Liste; "
        "umkehrbar), 'energieplan' (name = Plan, z.B. 'Ausbalanciert'; umkehrbar), 'temp_pruefen' (wie viel "
        "alter Kram im TEMP-Ordner liegt), 'temp_aufraeumen' (loescht Dateien aelter als 7 Tage - NICHT "
        "umkehrbar), 'verlauf' (was geaendert wurde), 'rueckgaengig' (id aus dem Verlauf). Sicherheits-, "
        "Treiber- und Sync-Programme ('wichtig') nicht abschalten."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string",
                       "enum": ["vorschlaege", "autostart_aus", "autostart_an", "energieplan", "temp_pruefen",
                                "temp_aufraeumen", "verlauf", "rueckgaengig"]},
            "name": {"type": "string", "description": "Autostart-Programm bzw. Energieplan (Name aus 'vorschlaege')."},
            "id": {"type": "string", "description": "Bei 'rueckgaengig': die id aus dem Verlauf."},
        },
        "required": ["aktion"],
    }

    def run(self, ctx: ToolContext, aktion: str = "vorschlaege", name: str = "", id: str = "") -> str:  # noqa: A002
        from .. import optimierung as O

        root = _root(ctx)
        if not root:
            return "Kein Datenordner verfuegbar - Optimierungen gehen hier nicht."
        sysm = _system(ctx)
        aktion = (aktion or "vorschlaege").strip().lower()

        if aktion == "vorschlaege":
            from ..systemstatus import messen
            try:
                m = messen()
            except Exception:  # noqa: BLE001
                m = {}
            autos = sysm.autostarts()
            energie = sysm.energieplaene()
            zeilen = [f"- {a['name']} [{'an' if a['an'] else 'aus'}, {a['einordnung']}"
                      + (", alle Benutzer/Adminrechte" if a.get("alle_benutzer") else "") + "]" for a in autos]
            plaene = ", ".join(p["name"] + (" (aktiv)" if p["guid"] == energie.get("aktiv") else "")
                               for p in energie.get("plaene") or [])
            vor = O.vorschlaege(m, autos, energie)
            v = "\n".join(f"- {x['titel']}: {x['grund']}" for x in vor) or "- nichts Dringendes"
            return ("Autostart:\n" + ("\n".join(zeilen) or "- (keine Eintraege gefunden)")
                    + f"\nEnergieplaene: {plaene or 'nicht lesbar'}\nVorschlaege:\n{v}\n"
                    "Frag deinen Menschen, bevor du etwas anwendest.")

        if aktion in ("autostart_aus", "autostart_an"):
            an = aktion == "autostart_an"
            ziel = (name or "").strip().lower()
            treffer = [a for a in sysm.autostarts() if a["name"].lower() == ziel] or \
                      [a for a in sysm.autostarts() if ziel and ziel in a["name"].lower()]
            if len(treffer) != 1:
                return ("Kein eindeutiger Autostart-Eintrag zu diesem Namen - schau mit aktion='vorschlaege' "
                        "nach dem genauen Namen.")
            a = treffer[0]
            ctx.permissions.require(Risk.MODERATE, f"Autostart '{a['name']}' {'einschalten' if an else 'ausschalten'} "
                                                   "(umkehrbar)")
            r = O.autostart_setzen(root, sysm, a["id"], an)
            if not r.get("ok"):
                return r["error"]
            if r.get("unveraendert"):
                return f"'{a['name']}' ist schon {'an' if an else 'aus'}."
            return f"{r['eintrag']['text']}. Rueckgaengig mit aktion='rueckgaengig', id='{r['eintrag']['id']}'."

        if aktion == "energieplan":
            stand = sysm.energieplaene()
            ziel = (name or "").strip().lower()
            plan = next((p for p in stand.get("plaene") or [] if p["name"].lower() == ziel or p["guid"] == ziel), None) \
                or next((p for p in stand.get("plaene") or [] if ziel and ziel in p["name"].lower()), None)
            if plan is None:
                return "Diesen Energieplan gibt es nicht - aktion='vorschlaege' zeigt die vorhandenen."
            ctx.permissions.require(Risk.MODERATE, f"Energieplan auf '{plan['name']}' umstellen (umkehrbar)")
            r = O.energieplan_setzen(root, sysm, plan["guid"])
            if not r.get("ok"):
                return r["error"]
            if r.get("unveraendert"):
                return f"'{plan['name']}' ist schon aktiv."
            return f"{r['eintrag']['text']}. Rueckgaengig mit aktion='rueckgaengig', id='{r['eintrag']['id']}'."

        if aktion == "temp_pruefen":
            v = O.temp_vorschau(sysm.temp_ordner())
            if not v.get("ok"):
                return v["error"]
            return (f"Im TEMP-Ordner liegen {v['anzahl']} Dateien aelter als {v['min_alter_tage']} Tage "
                    f"({O._mb(v['bytes'])}). Loeschen ist NICHT umkehrbar - erst fragen.")  # noqa: SLF001

        if aktion == "temp_aufraeumen":
            v = O.temp_vorschau(sysm.temp_ordner())
            if not v.get("ok"):
                return v["error"]
            ctx.permissions.require(Risk.DANGEROUS, f"{v['anzahl']} alte temporaere Dateien loeschen "
                                                    f"({O._mb(v['bytes'])}, nicht umkehrbar)", zerstoerend=True)  # noqa: SLF001
            r = O.temp_aufraeumen(root, sysm.temp_ordner())
            if not r.get("ok"):
                return r["error"]
            rest = f" {r['belegt']} waren gerade in Benutzung und bleiben liegen." if r.get("belegt") else ""
            return f"{r['eintrag']['text']}.{rest}"

        if aktion == "verlauf":
            alle = O.verlauf(root)[-15:]
            if not alle:
                return "Noch nichts optimiert."
            return "Verlauf (neueste zuletzt):\n" + "\n".join(
                f"- id {e['id']}: {e.get('text')}" + (" [rueckgaengig gemacht]" if e.get("rueckgaengig") else
                                                    "" if e.get("umkehrbar") else " [nicht umkehrbar]")
                for e in alle)

        if aktion == "rueckgaengig":
            ctx.permissions.require(Risk.MODERATE, f"Optimierung {id} rueckgaengig machen")
            r = O.rueckgaengig(root, sysm, (id or "").strip())
            return f"Rueckgaengig gemacht: {r['eintrag']['text']}." if r.get("ok") else r["error"]

        return "Unbekannte aktion."


def register(registry) -> None:
    registry.register(PcOptimierenTool())
