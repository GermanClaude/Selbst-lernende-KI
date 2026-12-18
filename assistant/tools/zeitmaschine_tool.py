"""Werkzeug 'zeitmaschine': Nova merkt sich, was sich am PC geaendert hat, und macht es auf Wunsch rueckgaengig.

Logik in assistant/zeitmaschine.py. Hier nur: Rechte-Rueckfragen und Texte fuer die KI.
- Lesen (zeitpunkt, liste, vergleichen, dateien): Risk.SAFE.
- Datei zuruecksetzen: gleiche Sandbox wie die Datei-Werkzeuge (resolve_path + check_path_write) + Risk.MODERATE.
- Autostart-Eintrag entfernen: Risk.MODERATE; wieder EINTRAGEN: wie jeder neue Autostart ueber confirm_always
  (fragt auch bei auto_confirm, im AFK nie erlaubt).
- Programm: nur das Deinstallationsprogramm des Herstellers sichtbar starten - Risk.DANGEROUS, zerstoerend.

Einspeisbar ueber ctx.extra (Tests): "zeitmaschine_leser" (callable -> Zustand), "zeitmaschine_schreiber"
(Objekt mit reg_setzen/reg_entfernen/ordner_anlegen/ordner_entfernen), "zeitmaschine_starter" (callable(befehl)).
"""
from __future__ import annotations

from pathlib import Path

from ..permissions import PermissionError_, Risk
from .base import Tool, ToolContext


def _root(ctx: ToolContext):
    return (ctx.extra or {}).get("app_root") or getattr(ctx.permissions, "app_root", None)


def _einspeisung(ctx: ToolContext, name: str):
    return (ctx.extra or {}).get(name)


class ZeitmaschineTool(Tool):
    name = "zeitmaschine"
    description = (
        "Zeitmaschine fuer den PC: merkt sich, was sich geaendert hat (installierte Programme, Autostart, "
        "Einstellungen wie Standard-Browser/Energieplan/Proxy/hosts-Datei und Dateien, die DU geaendert hast) und "
        "macht es auf Wunsch rueckgaengig. aktion: 'zeitpunkt' (jetzt einen Zeitpunkt merken - passiert auch "
        "automatisch 1x am Tag; notiz optional), 'liste' (gespeicherte Zeitpunkte), 'vergleichen' (was ist seit "
        "'zeitpunkt' neu/weg/anders - Standard: seit dem neuesten bis jetzt; 'bis' = anderer Zeitpunkt), "
        "'dateien' (deine Dateiaenderungen mit nr; optional seit 'zeitpunkt' oder nur fuer 'pfad'), "
        "'rueckgaengig' mit art: 'datei' (nr aus 'dateien' oder pfad -> Stand VOR der Aenderung; der jetzige "
        "Stand wird vorher gesichert, also auch umkehrbar), 'autostart' (name -> Eintrag auf den Stand von "
        "'zeitpunkt' bringen: entfernen oder wiederherstellen; oder nr eines Zeitmaschinen-Schritts umkehren), "
        "'programm' (name eines seit 'zeitpunkt' NEU installierten Programms: startet NUR das "
        "Deinstallationsprogramm des Herstellers sichtbar - nie still; klick dich dort NICHT selbst durch). "
        "zeitpunkt = id aus 'liste', 'erster', 'gestern', ein Datum (17.12.2026) oder leer = neuester."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string", "enum": ["zeitpunkt", "liste", "vergleichen", "dateien", "rueckgaengig"]},
            "art": {"type": "string", "enum": ["datei", "autostart", "programm"],
                    "description": "Nur bei 'rueckgaengig': was zurueckgenommen wird."},
            "zeitpunkt": {"type": "string",
                          "description": "id aus 'liste', 'erster', 'gestern', Datum - leer = neuester."},
            "bis": {"type": "string", "description": "Nur 'vergleichen': Ende des Vergleichs (leer = jetzt)."},
            "nr": {"type": "integer", "description": "Nummer aus 'dateien' bzw. eines Zeitmaschinen-Schritts."},
            "name": {"type": "string", "description": "Autostart-Eintrag bzw. Programm."},
            "pfad": {"type": "string", "description": "Datei (fuer 'dateien' bzw. 'rueckgaengig' art=datei)."},
            "notiz": {"type": "string", "description": "Nur 'zeitpunkt': kurze Notiz, z.B. 'vor dem Treiber-Update'."},
        },
        "required": ["aktion"],
    }

    def run(self, ctx: ToolContext, aktion: str, art: str = "", zeitpunkt: str = "", bis: str = "", nr: int = 0,
            name: str = "", pfad: str = "", notiz: str = "") -> str:
        from .. import zeitmaschine as Z

        root = _root(ctx)
        if root is None:
            return "Die Zeitmaschine ist hier gerade nicht verfuegbar (kein Datenordner)."
        leser = _einspeisung(ctx, "zeitmaschine_leser")
        leser = leser if callable(leser) else None
        aktion = str(aktion or "").strip().lower()
        try:
            nr = int(nr or 0)
        except (TypeError, ValueError):
            return "nr muss eine Zahl sein."
        try:
            if aktion == "zeitpunkt":
                ctx.permissions.require(Risk.SAFE, "Zeitmaschine: Programme, Autostart und Einstellungen lesen und "
                                                   "als Zeitpunkt merken")
                return Z.zeitpunkt_text(Z.zeitpunkt_anlegen(root, leser, notiz=notiz))
            if aktion == "liste":
                ctx.permissions.require(Risk.SAFE, "Zeitmaschine: gespeicherte Zeitpunkte zeigen")
                return Z.liste_text(root)
            if aktion == "vergleichen":
                ctx.permissions.require(Risk.SAFE, "Zeitmaschine: Aenderungen am PC vergleichen (nur lesen)")
                return Z.bericht(root, von=zeitpunkt, bis=bis, leser=leser)
            if aktion == "dateien":
                ctx.permissions.require(Risk.SAFE, "Zeitmaschine: Dateiaenderungen durch Nova zeigen")
                ziel = str(ctx.permissions.resolve_path(pfad)) if str(pfad or "").strip() else ""
                return Z.dateien_text(root, seit=zeitpunkt, pfad=ziel)
            if aktion == "rueckgaengig":
                art = str(art or "").strip().lower()
                if art == "datei":
                    return self._datei(ctx, Z, root, nr, pfad)
                if art == "autostart":
                    return self._autostart(ctx, Z, root, name, zeitpunkt, nr, leser)
                if art == "programm":
                    return self._programm(ctx, Z, root, name, zeitpunkt, leser)
                return "Was soll rueckgaengig gemacht werden? art = 'datei', 'autostart' oder 'programm'."
        except Z.ZeitmaschineFehler as exc:
            return str(exc)
        return "Unbekannte Aktion. Moeglich: zeitpunkt, liste, vergleichen, dateien, rueckgaengig."

    # -- Datei ---------------------------------------------------------------------------------------------
    @staticmethod
    def _datei(ctx: ToolContext, Z, root, nr: int, pfad: str) -> str:
        if not nr and not str(pfad or "").strip():
            return "Welche Datei? Gib 'nr' (aus aktion='dateien') oder 'pfad' an."
        such_pfad = str(ctx.permissions.resolve_path(pfad)) if not nr else ""
        e = Z.datei_eintrag_finden(root, nr=nr or None, pfad=such_pfad)
        if e is None:
            return ("Dazu hat die Zeitmaschine keinen Eintrag. aktion='dateien' zeigt alle Aenderungen mit nr.")
        # Gleiche Sandbox wie datei_schreiben: was Nova dort nicht duerfte, setzt sie auch hier nicht zurueck.
        ziel = ctx.permissions.resolve_path(str(e.get("pfad") or ""))
        pruefen = getattr(ctx.permissions, "check_path_write", None)
        if callable(pruefen):
            entscheidung = pruefen(Path(ziel))
            if not getattr(entscheidung, "allowed", False):
                return f"Nicht ausgefuehrt: {getattr(entscheidung, 'reason', '')}"
        was = ("wieder entfernen (Nova hatte sie neu angelegt)" if e.get("art") == "neu" and not e.get("sicherung")
               else f"auf den Stand vor Aenderung #{e['nr']} ({Z._zeit_text(e['zeit'])}) zuruecksetzen")
        ctx.permissions.require(Risk.MODERATE, f"Zeitmaschine: Datei {ziel} {was} (der jetzige Stand wird vorher "
                                               "gesichert)")
        r = Z.datei_wiederherstellen(root, e["nr"])
        return r["text"] if r.get("ok") else r["error"]

    # -- Autostart -----------------------------------------------------------------------------------------
    @staticmethod
    def _autostart(ctx: ToolContext, Z, root, name: str, zeitpunkt: str, nr: int, leser) -> str:
        plan = Z.autostart_plan(root, name=name, zeitpunkt=zeitpunkt, nr=nr or None, leser=leser)
        if not plan.get("ok"):
            return plan["error"]
        if plan.get("unveraendert"):
            return plan["text"]
        beschreibung = f"Zeitmaschine: {plan['text']}"
        if plan.get("ziel") is None:
            ctx.permissions.require(Risk.MODERATE, beschreibung)
        else:
            # Etwas (wieder) in den Autostart eintragen = wie jeder neue Autostart: immer nachfragen.
            befehl = str((plan.get("ziel") or {}).get("befehl") or "")
            beschreibung += f"\n    Startet dann automatisch: {befehl[:300]}"
            immer = getattr(ctx.permissions, "confirm_always", None)
            if callable(immer):
                entscheidung = immer(beschreibung)
                if not getattr(entscheidung, "allowed", False):
                    raise PermissionError_(getattr(entscheidung, "reason", "") or "Vom Nutzer abgelehnt.")
            else:
                ctx.permissions.require(Risk.MODERATE, beschreibung)
        r = Z.autostart_anwenden(root, plan, _einspeisung(ctx, "zeitmaschine_schreiber"))
        return r["text"] if r.get("ok") else r["error"]

    # -- Programm ------------------------------------------------------------------------------------------
    @staticmethod
    def _programm(ctx: ToolContext, Z, root, name: str, zeitpunkt: str, leser) -> str:
        plan = Z.programm_plan(root, name, zeitpunkt=zeitpunkt, leser=leser)
        if not plan.get("ok"):
            return plan["error"]
        p = plan["programm"]
        beschreibung = (f"Zeitmaschine: Deinstallationsprogramm von '{p.get('name')}' starten (sichtbar - du "
                        f"entscheidest in seinem Fenster)\n    Befehl: {str(plan['befehl'])[:300]}")
        # Folgenabschaetzung: Sicherheitssoftware/Programme mit System-Treibern -> Klartext-Warnung (auch im
        # Modus "alles"), Wiederherstellungspunkt vorher, Hinweis auf den Neustart-Check.
        from ..folgen import programm_einschaetzen, vorsorge

        folge = programm_einschaetzen(str(p.get("name") or ""))
        freigabe = getattr(ctx.permissions, "folgen_freigabe", None)
        entscheidung = freigabe(folge, beschreibung) if folge is not None and callable(freigabe) else None
        if entscheidung is None:
            ctx.permissions.require(Risk.DANGEROUS, beschreibung, zerstoerend=True)
        elif not entscheidung.allowed:
            raise PermissionError_(entscheidung.reason)
        notiz = vorsorge(folge.titel) if entscheidung is not None and folge.vorsorge else ""
        starter = _einspeisung(ctx, "zeitmaschine_starter")
        r = Z.deinstallation_starten(root, plan, starter if callable(starter) else None)
        text = r["text"] if r.get("ok") else r["error"]
        if folge is not None and r.get("ok"):
            text += ("\nWICHTIG (Folgenabschaetzung): Erst neu starten, wenn das Deinstallationsprogramm ganz fertig "
                     "ist - vorher pruefe ich mit folgen_pruefen (neustart_pruefen), ob Reste den Start verhindern "
                     "wuerden. Nichts von Hand nachloeschen.")
        return "\n".join(x for x in (notiz, text) if x)


def register(registry) -> None:
    registry.register(ZeitmaschineTool())
