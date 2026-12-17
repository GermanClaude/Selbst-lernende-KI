"""Werkzeug 'live_uebersetzer': Nova startet/stoppt den Live-Uebersetzer (assistant/live_uebersetzer.py, Wunschliste 14).

Uebersetzt gesprochene Sprache LIVE (Untertitel nach ~0,5-1 s): was aus Discord/Spiel/Browser kommt (System-Ton) oder
was der Mensch selbst sagt (Mikrofon). Nur auf Wunsch starten - es hoert dann zu. Der Ton bleibt auf dem PC; nur der
erkannte Text geht an ein Gehirn. Gespeichert wird nichts, ausser der Mensch schaltet im Fenster die Mitschrift ein.
"""
from __future__ import annotations

from ..permissions import Risk
from .base import Tool, ToolContext


class LiveUebersetzerTool(Tool):
    name = "live_uebersetzer"
    description = (
        "Live-Uebersetzer fuer Voice-Chat, Spiele, Discord, Videos und Gespraeche: uebersetzt gesprochene Sprache "
        "LIVE als Untertitel (~0,5-1 s Verzoegerung). aktion 'starten' (quelle: 'system' = was der PC abspielt, z.B. "
        "Discord/Spiel/Browser; 'mikrofon' = was dein Mensch sagt; von/nach: Sprachcodes wie en, de, fr, es, it, ru, "
        "ja, zh, ko, tr, pl ...), 'stoppen', 'status' (inkl. gemessener Verzoegerung), 'fenster' (Untertitel-Fenster "
        "zeigen). Nur starten, wenn dein Mensch das will - es hoert dann zu. Der Ton bleibt auf dem PC, nur der "
        "erkannte Text geht an ein Gehirn.")
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string", "enum": ["starten", "stoppen", "status", "fenster"]},
            "quelle": {"type": "string", "enum": ["system", "mikrofon"],
                       "description": "system = Ton vom PC (Discord, Spiel, Browser), mikrofon = eigenes Sprechen"},
            "von": {"type": "string", "description": "Sprache, die gesprochen wird (z.B. en)"},
            "nach": {"type": "string", "description": "Sprache der Untertitel (z.B. de)"},
        },
        "required": ["aktion"],
    }

    def run(self, ctx: ToolContext, aktion: str, quelle: str = "system", von: str = "", nach: str = "") -> str:
        from .. import live_uebersetzer as L

        zentrale = ctx.extra.get("live_uebersetzer")
        if zentrale is None:
            return "Den Live-\u00dcbersetzer gibt es nur in der Nova-App (nicht im Terminal oder in einer Neben-Nova)."
        oeffnen = ctx.extra.get("uebersetzer_fenster")
        if aktion == "status":
            return L.status_text(zentrale.zustand())
        if aktion == "stoppen":
            r = zentrale.stoppen()
            n = r.get("uebersetzt")
            extra = f" ({n} S\u00e4tze \u00fcbersetzt)" if n else ""
            if r.get("mitschrift"):
                extra += f". Mitschrift: {r['mitschrift']}"
            return "Der Live-\u00dcbersetzer ist aus" + extra + "."
        if aktion == "fenster":
            r = oeffnen(True) if callable(oeffnen) else {"fenster": "browser"}
            return ("Das Untertitel-Fenster ist offen." if r.get("fenster") == "nativ"
                    else "Hier geht kein eigenes Fenster auf - dein Mensch oeffnet den \u00dcbersetzer \u00fcber "
                         "/uebersetzer.")
        if aktion != "starten":
            return f"Unbekannte aktion: {aktion}"
        quelle = quelle if quelle in L.QUELLEN else "system"
        wo = "den Ton vom PC" if quelle == "system" else "das Mikrofon"
        ctx.permissions.require(Risk.MODERATE, f"Live-\u00dcbersetzer starten: h\u00f6rt {wo} mit "
                                               f"({von or '?'} -> {nach or '?'}), Text geht an ein Gehirn")
        r = zentrale.starten(quelle, von, nach)
        if not r.get("ok"):
            return r.get("error") or "Der Live-\u00dcbersetzer ging nicht los."
        if callable(oeffnen):
            try:
                oeffnen(True)
            except Exception:  # noqa: BLE001 - Fenster ist nur Anzeige
                pass
        z = zentrale.zustand()
        teile = [f"Live-\u00dcbersetzer l\u00e4uft ({L.sprach_name(z.get('von', ''))} \u2192 "
                 f"{L.sprach_name(z.get('nach', ''))}, Quelle: {'System-Ton' if quelle == 'system' else 'Mikrofon'})."
                 " Die Untertitel stehen im \u00dcbersetzer-Fenster."]
        if r.get("hinweis"):
            teile.append(str(r["hinweis"]))
        return " ".join(teile)


def register(registry) -> None:
    registry.register(LiveUebersetzerTool())
