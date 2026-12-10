"""Werkzeug: PC-weiter Adblocker ueber die hosts-Datei (an/aus/status/aktualisieren)."""
from __future__ import annotations

from ..permissions import Risk
from .base import Tool, ToolContext


class AdblockerTool(Tool):
    name = "adblocker"
    description = (
        "PC-WEITER Adblocker ueber die hosts-Datei: an/aus/status, groessere Liste laden, und einzelne "
        "Domains erlauben (echte Angebote durchlassen) bzw. wieder sperren. aktion: 'status', 'an' "
        "(Werbe-/Tracker-Domains systemweit blocken), 'aus', 'aktualisieren' (groessere Liste inkl. "
        "Betrug/Phishing), 'erlauben' (wert=Domain -> nie blocken), 'sperren' (wert=Domain -> von der "
        "Erlaubnisliste nehmen), 'pruefen' (wert=Domain -> heuristisches Urteil: Werbung/Tracker/unauffaellig, "
        "nur ein Hinweis). Wirkt fuer ALLE Programme, braucht Administratorrechte zum Aendern. "
        "Blockt KEINE Werbung, die von derselben Domain wie der Inhalt kommt (z.B. YouTube)."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string",
                       "description": "status | an | aus | aktualisieren | erlauben | sperren | pruefen"},
            "wert": {"type": "string", "description": "bei erlauben/sperren: die Domain, z.B. shop.example"},
        },
        "required": ["aktion"],
    }

    def run(self, ctx: ToolContext, aktion: str = "status", wert: str = "") -> str:
        from .. import adblocker

        hosts = adblocker.standard_hosts()
        config = ctx.extra.get("config")
        root = getattr(config, "project_root", None)
        erlaubt = adblocker.erlaubt_laden(root) if root else []
        aktion = (aktion or "status").strip().lower()
        if aktion == "status":
            s = adblocker.status(hosts)
            if not s.get("lesbar"):
                return "Die hosts-Datei ist nicht lesbar (Pfad/Rechte?)."
            frei = f" Erlaubt (durchgelassen): {', '.join(erlaubt)}." if erlaubt else ""
            return ((f"Adblocker ist AN - {s['anzahl']} Domains werden systemweit geblockt.{frei}")
                    if s["aktiv"] else f"Adblocker ist aus.{frei}")
        if aktion in ("pruefen", "urteil", "pruefe"):
            if not (wert or "").strip():
                return "Bitte eine Domain angeben (wert), z.B. ads.example."
            return adblocker.urteil_text(wert)
        if aktion in ("erlauben", "sperren"):
            if root is None:
                return "Kein Projektordner - Erlaubnisliste nicht verfuegbar."
            if not (wert or "").strip():
                return "Bitte eine Domain angeben (wert), z.B. shop.example."
            erlaubt = adblocker.erlaubt_setzen(root, wert, an=(aktion == "erlauben"))
            # Wenn der Adblocker aktiv ist, gleich neu anwenden, damit die Aenderung sofort greift - mit der
            # GERADE aktiven Liste (eine geladene grosse Liste bleibt gross, Erlaubtes kommt beim Sperren zurueck).
            if adblocker.status(hosts).get("aktiv"):
                ctx.permissions.require(Risk.DANGEROUS, f"Adblocker-Erlaubnisliste anwenden ({aktion} {wert})")
                adblocker.neu_anwenden(hosts, erlaubt)
                _geaendert(ctx)
            tat = "durchgelassen" if aktion == "erlauben" else "wieder gesperrt"
            return f"'{wert.strip().lower()}' wird jetzt {tat}. Erlaubnisliste: {', '.join(erlaubt) or '(leer)'}."
        if aktion not in ("an", "aus", "aktualisieren"):
            return "Unbekannte Aktion. Moeglich: status, an, aus, aktualisieren, erlauben, sperren."
        ctx.permissions.require(Risk.DANGEROUS, f"PC-weiten Adblocker: {aktion} (aendert die System-hosts-Datei)")
        if aktion == "aus":
            r = adblocker.ausschalten(hosts)
            if not r.get("ok"):
                return r.get("error", "Ging nicht.")
            _geaendert(ctx)
            return "Adblocker ausgeschaltet - der hosts-Block wurde entfernt."
        eigene = adblocker.gesperrt_laden(root) if root else []   # selbst geblockte Domains (Reiter)
        r = (adblocker.aktualisieren(hosts, erlaubt=erlaubt, dazu=eigene) if aktion == "aktualisieren"
             else adblocker.einschalten(hosts, erlaubt=erlaubt, dazu=eigene))
        if not r.get("ok"):
            return r.get("error", "Ging nicht.")
        _geaendert(ctx)
        return (f"Adblocker aktiv - {r.get('anzahl', 0)} Domains werden systemweit geblockt. "
                "(Laufende Browser ggf. neu starten, damit es ueberall greift.)")


def _geaendert(ctx: ToolContext) -> None:
    """Der Reiter "Adblocker" (falls offen) zeigt den neuen Stand gleich an."""
    fn = ctx.extra.get("adblocker_geaendert")
    if callable(fn):
        try:
            fn()
        except Exception:  # noqa: BLE001
            pass


def register(registry) -> None:
    registry.register(AdblockerTool())
