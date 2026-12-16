"""Werkzeug 'abfrage_plan' (NUR Owner): den Abfrage-Plan der Nutzeruebersicht auf Zuruf ansehen und aendern.

Aendern geht nur mit Owner-Stufe, frischer Generator-Freigabe (/owner-generator-passwort) und einem zugelassenen
Gehirn (Claude, ChatGPT, Gemini, DeepSeek) - siehe assistant/owner_generator.py. Inhaltlich nur Eintraege aus dem
festen Katalog (assistant/abfrageplan.KATALOG) und freiwillige Fragen: keine Befehle, keine neuen Datenarten."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from ..permissions import Risk
from .base import Tool, ToolContext


def _root(ctx: ToolContext) -> Path:
    return Path(getattr(ctx.extra.get("config"), "project_root", None) or ctx.extra.get("app_root") or ".")


def _gehirne(ctx: ToolContext) -> list[str]:
    """Alle Gehirne, die gerade im Spiel sind: das antwortende und das eingestellte - beide muessen zugelassen sein."""
    namen = []
    fn = ctx.extra.get("gehirn_aktuell")
    if callable(fn):
        try:
            namen.append(str(fn() or ""))
        except Exception:  # noqa: BLE001
            namen.append("")
    cfg = ctx.extra.get("config")
    namen.append(str(getattr(cfg, "active_provider", "") or ""))
    return namen


class AbfragePlanTool(Tool):
    name = "abfrage_plan"
    description = (
        "NUR fuer den Owner: den Abfrage-Plan der Nutzeruebersicht ansehen oder aendern - welche Zusatz-Angaben "
        "(fester Katalog) alle Novas mitschicken und welche freiwilligen Fragen sie ihren Nutzern stellen. aktion "
        "'zeigen' | 'aendern' (katalog_an/katalog_aus: Katalog-Namen, frage_neu: {text, auswahl}, frage_weg: id). "
        "Aendern braucht die Generator-Freigabe (/owner-generator-passwort - das tippt der Owner selbst, nie du) und "
        "ein zugelassenes Gehirn. Es gibt keine Befehle oder neuen Datenarten - nur den Katalog.")
    input_schema = {
        "type": "object",
        "properties": {
            "aktion": {"type": "string", "enum": ["zeigen", "aendern"]},
            "katalog_an": {"type": "array", "items": {"type": "string"}},
            "katalog_aus": {"type": "array", "items": {"type": "string"}},
            "frage_neu": {"type": "object", "properties": {"text": {"type": "string"},
                                                           "auswahl": {"type": "array", "items": {"type": "string"}}},
                          "required": ["text"], "additionalProperties": False},
            "frage_weg": {"type": "string"},
        },
        "required": ["aktion"],
    }

    def spec(self) -> dict[str, Any]:
        s = super().spec()
        s.pop("strict", None)
        return s

    def run(self, ctx: ToolContext, aktion: str = "zeigen", katalog_an=None, katalog_aus=None, frage_neu=None,
            frage_weg: str = "") -> str:
        from .. import abfrageplan as AP
        from .. import feedback
        from .. import owner_generator as OG
        from .. import premium
        from .. import telemetrie as T

        root = _root(ctx)
        try:
            ist_owner = premium.stufe(root) == "owner"
        except Exception:  # noqa: BLE001
            ist_owner = False
        if not ist_owner:
            return "Das ist nur fuer den Owner."
        stand = T._laden(root)
        aktuell = stand.get("eigener_plan") or stand.get("abfrageplan") or {"katalog": [], "fragen": []}
        if aktion == "zeigen":
            zeilen = ["Katalog (an = wird mitgeschickt):"]
            for k, (beschr, _fn) in AP.KATALOG.items():
                zeilen.append(f"- {k}: {'AN' if k in aktuell.get('katalog', []) else 'aus'} - {beschr}")
            zeilen.append("Freiwillige Fragen: " + ("; ".join(f"{f['id']}: {f['text']}" for f in aktuell.get("fragen", []))
                                                  or "keine"))
            zeilen.append("Aendern: Generator-Freigabe noetig (" + ("erteilt" if OG.entsperrt() else
                          "der Owner tippt /owner-generator-passwort") + ").")
            return "\n".join(zeilen)
        for gehirn in _gehirne(ctx):
            try:
                OG.freigabe_pruefen(root, gehirn)
            except OG.FreigabeFehler as exc:
                return f"Nicht erlaubt: {exc}"
        unbekannt = [k for k in (katalog_an or []) if k not in AP.KATALOG]
        if unbekannt:
            return ("Diese Angaben gibt es im Katalog nicht: " + ", ".join(unbekannt) + ". Moeglich: "
                    + ", ".join(AP.KATALOG) + ". Neue Arten von Angaben kommen nur per Nova-Update dazu.")
        katalog = (set(aktuell.get("katalog") or []) | set(katalog_an or [])) - set(katalog_aus or [])
        fragen = [f for f in (aktuell.get("fragen") or []) if f.get("id") != frage_weg]
        if isinstance(frage_neu, dict) and str(frage_neu.get("text") or "").strip():
            fragen.append(frage_neu)
        plan = OG.plan_bauen(sorted(katalog), fragen)
        ctx.permissions.require(Risk.DANGEROUS, "Abfrage-Plan an ALLE Novas verteilen - Angaben: "
                                + (", ".join(plan["katalog"]) or "keine") + "; Fragen: "
                                + ("; ".join(f["text"] for f in plan["fragen"]) or "keine"))
        try:
            text = OG.plan_text(plan)
            url = feedback.ziel_url(ctx.extra.get("config"))
            if not url:
                return "Es ist kein Feedback-Skript eingerichtet - ueber das wird der Plan verteilt."
            OG.rundruf_senden(url, text)
        except (OSError, ValueError) as exc:
            return f"Verteilen ging nicht: {exc}"
        stand = T._laden(root)
        stand["eigener_plan"] = plan
        gueltig = AP.plan_aus_text(text)
        if gueltig:
            stand["abfrageplan"] = gueltig
        T._speichern(root, stand)
        return ("Verteilt. Alle Novas holen den neuen Plan innerhalb von ~6 Stunden. Angaben: "
                + (", ".join(plan["katalog"]) or "keine") + ". Fragen: "
                + ("; ".join(f["text"] for f in plan["fragen"]) or "keine") + ".")


def register(registry) -> None:
    registry.register(AbfragePlanTool())
