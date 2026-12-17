"""Werkzeug "nova_netz": Nova sieht ihre gekoppelten Novas (andere PCs, USB-Stick, Server), gleicht das Gedaechtnis
ab und gibt ihnen Auftraege - z.B. "Lass die Nova im Wohnzimmer das Video rendern". Koppeln selbst macht nur der
Mensch (Code eintippen im Fenster "Nova-Netz")."""
from __future__ import annotations

from ..permissions import Risk
from .base import Tool, ToolContext


class NovaNetzTool(Tool):
    name = "nova_netz"
    description = (
        "Deine anderen Novas im Heimnetz (gekoppelte PCs, USB-Stick-Nova, Server): aktion 'liste' zeigt sie, "
        "'auftrag' schickt einer davon (ziel = Name) einen Auftrag in Klartext und gibt ihre Antwort zurueck, "
        "'abgleichen' tauscht sofort Gedaechtnis + Auftragsliste. Neu koppeln kann nur dein Mensch im Fenster 'Nova-Netz'."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string", "enum": ["liste", "auftrag", "abgleichen"]},
            "ziel": {"type": "string", "description": "Name der anderen Nova (wie in 'liste')"},
            "text": {"type": "string", "description": "Der Auftrag fuer die andere Nova"},
        },
        "required": ["aktion"],
    }

    def run(self, ctx: ToolContext, aktion: str, ziel: str = "", text: str = "") -> str:
        api_fn = ctx.extra.get("netz_api")
        ctl = api_fn() if callable(api_fn) else None
        if ctl is None:
            return "Das Nova-Netz ist hier nicht verfuegbar."
        netz = ctl.netz
        if aktion == "liste":
            z = netz.zustand()
            if not z["partner"]:
                return ("Noch keine Nova gekoppelt. Dein Mensch oeffnet 'Nova-Netz' in der Seitenleiste, schaltet "
                        "'Im WLAN sichtbar' auf beiden Geraeten ein und koppelt per Code.")
            zeilen = []
            for g in z["geraete"]:
                if g["gekoppelt"]:
                    zeilen.append(f"- {g['name']} ({g['art']}){' - gerade nicht im Netz' if g.get('offline') else ''}")
            return "Gekoppelte Novas:\n" + "\n".join(zeilen)
        name = str(ziel or "").strip().lower()
        treffer = [p for p in netz.zustand()["partner"] if p["name"].lower() == name] or \
                  [p for p in netz.zustand()["partner"] if name and name in p["name"].lower()]
        if not treffer:
            return f"Keine gekoppelte Nova namens \u201e{ziel}\u201c. Erst aktion 'liste'."
        pid = treffer[0]["id"]
        try:
            if aktion == "abgleichen":
                ctx.permissions.require(Risk.SAFE, f"Gedaechtnis mit {treffer[0]['name']} abgleichen")
                r = netz.abgleichen(pid)
                return "Abgleich aus (fuer diese Nova abgeschaltet)." if r.get("aus") else f"Abgeglichen: {r.get('ergebnis')}"
            if not str(text or "").strip():
                return "Bitte text angeben (was die andere Nova tun soll)."
            ctx.permissions.require(Risk.MODERATE, f"Auftrag an Nova \u201e{treffer[0]['name']}\u201c: {text[:120]}")
            antwort = netz.auftrag_senden(pid, text, timeout=60)
            return f"{treffer[0]['name']} antwortet: {antwort}"
        except ValueError as exc:
            return f"Ging nicht: {exc}"


def register(registry) -> None:
    registry.register(NovaNetzTool())
