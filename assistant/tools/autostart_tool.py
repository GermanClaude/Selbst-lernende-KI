"""Werkzeug 'autostart': Nova in den Windows-Autostart aufnehmen oder wieder herausnehmen.

Der Nutzer kann Nova jederzeit bitten, den Autostart an- oder auszuschalten ("starte kuenftig mit
Windows", "starte nicht mehr automatisch", "bist du im Autostart?"). Einschalten richtet einen
automatischen Start ein und wird deshalb bestaetigt (confirm_always: im AFK gesperrt, bei Vollzugriff
ohne Rueckfrage). Ausschalten und Nachsehen sind frei.

Ist der Autostart an, meldet sich Nova beim naechsten Hochfahren von selbst (siehe --autostart in
assistant/__main__.py und die Begruessung im Controller).
"""
from __future__ import annotations

from .base import Tool, ToolContext

_AN = ("an", "ein", "einschalten", "on", "ja", "aktivieren")
_AUS = ("aus", "ab", "ausschalten", "off", "nein", "deaktivieren", "entfernen")


class AutostartTool(Tool):
    name = "autostart"
    description = (
        "Steuert, ob ich automatisch mit Windows starte (beim Hochfahren). Nutze es, wenn dein Mensch "
        "darum bittet - z.B. 'starte kuenftig mit Windows' (aktion 'an'), 'starte nicht mehr automatisch' "
        "(aktion 'aus') oder 'bist du im Autostart?' (aktion 'status'). Einschalten richtet einen "
        "automatischen Start ein und muss ggf. bestaetigt werden; Ausschalten und Nachsehen sind frei. "
        "Ist der Autostart an, melde ich mich beim Hochfahren von selbst beim Nutzer."
    )
    input_schema = {
        "type": "object",
        "properties": {"aktion": {"type": "string", "enum": ["an", "aus", "status"]}},
        "required": ["aktion"],
    }

    def run(self, ctx: ToolContext, aktion: str = "status") -> str:
        from .. import selbststart as S

        aktion = (aktion or "status").strip().lower()
        extra = getattr(ctx, "extra", {}) or {}
        schalten = extra.get("autostart_schalten")   # Controller: schaltet + merkt Erststart-Frage
        status_fn = extra.get("autostart_status")

        if aktion in _AN:
            d = ctx.permissions.confirm_always(
                "Nova in den Windows-Autostart aufnehmen - dann startet sie automatisch mit, "
                "sobald der PC hochfaehrt.")
            if not d.allowed:
                return f"Ich habe den Autostart NICHT eingeschaltet: {d.reason}"
            return schalten(True) if schalten else S.autostart_einschalten()

        if aktion in _AUS:
            return schalten(False) if schalten else S.autostart_ausschalten()

        # status (Standard)
        an = bool(status_fn()) if status_fn else S.ist_autostart_an()
        return ("Ja, der Autostart ist AN - ich starte automatisch mit, wenn du den PC hochfaehrst, "
                "und melde mich dann von selbst." if an
                else "Nein, der Autostart ist AUS - ich starte nicht automatisch mit Windows. "
                     "Sag Bescheid, wenn ich es anschalten soll.")


def register(registry) -> None:
    registry.register(AutostartTool())
