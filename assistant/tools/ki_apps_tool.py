"""Werkzeug 'ki_apps': andere KI-Apps auf dem PC finden, oeffnen (nebeneinander) und Auftraege geben."""
from __future__ import annotations

import time
import uuid
from pathlib import Path

from .. import ki_apps
from ..permissions import Risk
from .base import Tool, ToolContext


def _root(ctx: ToolContext) -> Path:
    return Path(getattr(ctx.extra.get("config"), "project_root", None) or ctx.extra.get("app_root")
                or getattr(ctx.permissions, "app_root", None) or ".")


def _zeile(a: dict, erlaubt: set) -> str:
    art = "arbeitet selbststaendig mit" if a.get("kopflos") else "nur als Fenster"
    merk = [art]
    if a.get("vermutet"):
        merk.append("vermutlich KI")
    merk.append("ERLAUBT" if a["id"] in erlaubt else "nicht erlaubt")
    return f"- {a['name']} (id {a['id']}): " + ", ".join(merk)


class KiAppsTool(Tool):
    name = "ki_apps"
    description = (
        "Andere KI-Apps auf diesem PC (Claude, OpenCode, FreeBuff, Codex, Gemini CLI, ChatGPT, Cursor ...). "
        "aktion 'liste' = was gefunden/erlaubt ist; 'suchen' = PC nach KI-Apps durchsuchen (nur die Liste lesen, "
        "fragt vorher); 'erlauben' (ids) = festlegen, welche Apps Nova benutzen darf (fragt vorher); 'oeffnen' "
        "(ids leer = alle erlaubten) = starten und gleich gross nebeneinander anordnen; 'fragen' (app, auftrag) = "
        "eine erlaubte App mit Kommandozeilen-Modus bearbeitet einen Teilauftrag in einem eigenen leeren Ordner und "
        "liefert ihr Ergebnis. Fuer Apps ohne Kommandozeilen-Modus: oeffnen und dann mit app_bedienen/tasten "
        "bedienen. Fuer grosse Aufgaben: Entwickler-Team mit 'KI-Apps mitarbeiten lassen'.")
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string", "enum": ["liste", "suchen", "erlauben", "oeffnen", "fragen"]},
            "ids": {"type": "array", "items": {"type": "string"}, "description": "App-ids aus der Liste"},
            "app": {"type": "string", "description": "id der App fuer 'fragen'"},
            "auftrag": {"type": "string", "description": "Teilauftrag fuer 'fragen'"},
            "nebeneinander": {"type": "boolean", "description": "Fenster anordnen (Standard ja)"},
        },
        "required": ["aktion"],
    }

    def run(self, ctx: ToolContext, aktion: str, ids: list | None = None, app: str = "", auftrag: str = "",
            nebeneinander: bool = True) -> str:
        root = _root(ctx)
        if aktion == "suchen":
            ctx.permissions.require(Risk.MODERATE, "Den PC nach KI-Apps durchsuchen (liest nur die Startmenue-Liste "
                                                   "und die Befehle - es wird nichts gestartet)")
            ki_apps.suchen_und_merken(root)
            aktion = "liste"
        if aktion == "erlauben":
            d = ki_apps.laden(root)
            namen = [a["name"] for a in d["gefunden"] if a["id"] in set(ids or [])]
            if not namen:
                return "Keine der ids ist bekannt. Erst 'suchen', dann ids aus der Liste nehmen."
            ctx.permissions.require(Risk.MODERATE, "Nova darf diese KI-Apps oeffnen und benutzen: " + ", ".join(namen))
            ki_apps.erlauben(root, ids)
            aktion = "liste"
        if aktion == "liste":
            d = ki_apps.laden(root)
            if not d["gescannt"]:
                return "Noch nicht gesucht. Mit aktion 'suchen' (fragt vorher) findest du die KI-Apps auf dem PC."
            erlaubt = set(d["erlaubt"])
            if not d["gefunden"]:
                return "Keine KI-Apps gefunden."
            return "KI-Apps auf diesem PC:\n" + "\n".join(_zeile(a, erlaubt) for a in d["gefunden"])
        if aktion == "oeffnen":
            namen = [a["name"] for a in ki_apps.erlaubte(root) if not ids or a["id"] in set(ids)]
            if not namen:
                return "Keine erlaubte App dabei. Erst suchen und erlauben."
            ctx.permissions.require(Risk.MODERATE, "KI-Apps oeffnen und nebeneinander anordnen: " + ", ".join(namen))
            try:
                r = ki_apps.oeffnen(root, ids or None, nebeneinander=nebeneinander)
            except ki_apps.KiAppsFehler as exc:
                return str(exc)
            teile = [f"Geoeffnet: {', '.join(r['geoeffnet']) or '-'}; nebeneinander angeordnet: {r['angeordnet']}."]
            if r["ohne_fenster"]:
                teile.append("Kein Fenster gefunden (noch am Laden?): " + ", ".join(r["ohne_fenster"]))
            if r["fehler"]:
                teile.append("Fehler: " + "; ".join(r["fehler"]))
            return " ".join(teile)
        if aktion == "fragen":
            ziel = next((a for a in ki_apps.erlaubte(root) if a["id"] == str(app or "").strip()), None)
            if ziel is None:
                return "Diese App ist nicht erlaubt (oder unbekannt). Siehe aktion 'liste'."
            if not ziel.get("kopflos"):
                return (f"{ziel['name']} hat keinen Kommandozeilen-Modus. Oeffne sie ('oeffnen') und bediene sie "
                        "mit app_bedienen / tasten.")
            if not str(auftrag or "").strip():
                return "'auftrag' fehlt."
            ctx.permissions.require(Risk.MODERATE, f"{ziel['name']} bekommt einen Auftrag (arbeitet in einem eigenen "
                                                   "leeren Ordner, ohne Novas Schluessel)")
            ordner = root / "data" / "ki_apps" / "arbeit" / time.strftime("%Y%m%d-%H%M%S") / \
                f"{ziel['id']}-{uuid.uuid4().hex[:6]}"
            gehirn = ki_apps.AppGehirn(ziel, ordner, sichtbar=False)
            gehirn.cancel_event = ctx.extra.get("cancel_event")
            try:
                text = gehirn.respond(auftrag)
            except ki_apps.KiAppsFehler as exc:
                return str(exc)
            return f"Antwort von {ziel['name']}:\n{text or '(keine Antwort)'}"
        return "Unbekannte aktion."


def register(registry) -> None:
    registry.register(KiAppsTool())
