"""Werkzeug: Zugaenge verwalten, mit denen EXTERNE Apps Nova benutzen duerfen (Roadmap AC, Stufe 1)."""
from __future__ import annotations

from ..permissions import Risk
from .base import Tool, ToolContext


class ExternZugangTool(Tool):
    name = "extern_zugang"
    description = (
        "Verwaltet Zugaenge, mit denen EXTERNE Apps (z.B. opencode) Nova benutzen duerfen. Harmlose Scopes: "
        "'fragen' (read-only, Nova beantwortet eine Aufgabe) und 'chat' (in der KI-Werkstatt mitreden - "
        "gemeinsamer Chatraum). Ueber dieses Werkzeug KEINE PC-Steuerung: die starken Rechte 'arbeitsordner'/"
        "'pc_steuern' vergibt nur dein Mensch selbst in der App unter 'Geteilte Werkzeuge'. aktion: 'erstellen' (name=App-Name, "
        "scope=fragen|chat), 'liste', 'widerrufen' (name=App-Name). Der erzeugte Schluessel wird EINMAL "
        "zurueckgegeben und gehoert in die externe App. Nur lokal (127.0.0.1), Webseiten sind ausgeschlossen."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string", "description": "erstellen | liste | widerrufen"},
            "name": {"type": "string", "description": "App-Name (bei erstellen/widerrufen)"},
            "scope": {"type": "string", "description": "fragen (Standard) oder chat (KI-Werkstatt)"},
        },
        "required": ["aktion"],
    }

    def run(self, ctx: ToolContext, aktion: str = "liste", name: str = "", scope: str = "fragen") -> str:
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
            scope = (scope or "fragen").strip().lower()
            if scope not in ("fragen", "chat"):   # nur die harmlosen Scopes ueber dieses Werkzeug
                return ("Nur die Scopes 'fragen' oder 'chat' sind hier erlaubt. Die starken Rechte 'arbeitsordner'/"
                        "'pc_steuern' vergibt dein Mensch selbst in der App unter 'Geteilte Werkzeuge' (mit eigener "
                        "Bestaetigung) - nie ueber den Chat.")
            r = externzugang.erzeugen(root, name, scope)
            hinweis = ("Body {\"aktion\":\"chat\",\"text\":\"...\"} schreibt in die KI-Werkstatt (muss "
                       "eingeschaltet sein); {\"aktion\":\"lesen\",\"seit\":<zeit>} holt neue Nachrichten."
                       if scope == "chat" else
                       "Body {\"aufgabe\": \"...\"}. Antwort: {\"ok\":true,\"antwort\":...}.")
            return (f"Zugang fuer '{r['name']}' erstellt (Scope: {', '.join(r['scopes'])}).\n"
                    f"Schluessel (EINMALIG - in die App eintragen): {r['token']}\n"
                    "Die App ruft damit auf: POST http://127.0.0.1:<port>/api/extern, Header "
                    f"'X-Nova-App-Key: <schluessel>'. {hinweis}")
        if aktion == "widerrufen":
            n = externzugang.widerrufen(root, name)
            return f"{n} Zugang widerrufen." if n else "Kein Zugang mit diesem Namen gefunden."
        return "Unbekannte Aktion. Moeglich: erstellen, liste, widerrufen."


def register(registry) -> None:
    registry.register(ExternZugangTool())
