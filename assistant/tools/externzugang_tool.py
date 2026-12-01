"""Werkzeug: Zugaenge verwalten, mit denen EXTERNE Apps Nova benutzen duerfen (Roadmap AC, Stufe 1)."""
from __future__ import annotations

from ..permissions import Risk
from .base import Tool, ToolContext


class ExternZugangTool(Tool):
    name = "extern_zugang"
    description = (
        "Verwaltet Zugaenge, mit denen EXTERNE Apps (z.B. opencode) Nova benutzen duerfen - Stufe 1: nur "
        "Scope 'fragen' (read-only, Nova beantwortet eine Aufgabe; KEINE PC-Steuerung). aktion: 'erstellen' "
        "(name=App-Name), 'liste', 'widerrufen' (name=App-Name). Der erzeugte Schluessel wird EINMAL "
        "zurueckgegeben und gehoert in die externe App. Nur lokal (127.0.0.1), Webseiten sind ausgeschlossen."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string", "description": "erstellen | liste | widerrufen"},
            "name": {"type": "string", "description": "App-Name (bei erstellen/widerrufen)"},
        },
        "required": ["aktion"],
    }

    def run(self, ctx: ToolContext, aktion: str = "liste", name: str = "") -> str:
        from .. import externzugang

        root = getattr(ctx.extra.get("config"), "project_root", None)
        if root is None:
            return "Kein Projektordner - Zugaenge nicht verfuegbar."
        aktion = (aktion or "liste").strip().lower()
        if aktion == "liste":
            z = externzugang.liste(root)
            if not z:
                return "Noch keine Fremd-App-Zugaenge."
            return "Fremd-App-Zugaenge:\n" + "\n".join(
                f"- {e['name']}  [{', '.join(e['scopes'])}]  {e['token_kurz']}" for e in z)
        ctx.permissions.require(Risk.DANGEROUS, f"Fremd-App-Zugang: {aktion} {name}".strip())
        if aktion == "erstellen":
            if not (name or "").strip():
                return "Bitte einen App-Namen angeben (name=...)."
            r = externzugang.erzeugen(root, name, "fragen")   # Stufe 1: nur read-only
            return (f"Zugang fuer '{r['name']}' erstellt (Scope: {', '.join(r['scopes'])}).\n"
                    f"Schluessel (EINMALIG - in die App eintragen): {r['token']}\n"
                    "Die App ruft damit auf: POST http://127.0.0.1:<port>/api/extern, Header "
                    "'X-Nova-App-Key: <schluessel>', Body {\"aufgabe\": \"...\"}. Antwort: {\"ok\":true,\"antwort\":...}.")
        if aktion == "widerrufen":
            n = externzugang.widerrufen(root, name)
            return f"{n} Zugang widerrufen." if n else "Kein Zugang mit diesem Namen gefunden."
        return "Unbekannte Aktion. Moeglich: erstellen, liste, widerrufen."


def register(registry) -> None:
    registry.register(ExternZugangTool())
