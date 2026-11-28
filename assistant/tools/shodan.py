"""Shodan-Werkzeug: in Shodan nach ins Internet gestellten Geraeten/Diensten suchen.

Seriöse Sicherheits-/OSINT-Suche (nur lesen). Braucht den Shodan-API-Schluessel des Nutzers
(Umgebung SHODAN_API_KEY, gesetzt ueber /shodan schluessel <KEY>)."""
from __future__ import annotations

import os

from .. import shodan as shodan_mod
from ..permissions import Risk
from .base import Tool, ToolContext

_FEHLT = ("Fuer die Shodan-Suche fehlt noch der Schluessel. Der Mensch kann ihn setzen mit "
          "'/shodan schluessel <KEY>' (kostenloses Konto auf shodan.io). Dann klappt die Suche.")


class ShodanTool(Tool):
    name = "shodan_suche"
    description = (
        "Durchsucht Shodan.io nach ins Internet gestellten Geraeten/Diensten (IPs, offene Ports, Produkte, "
        "Organisation, Ort). Seriöses Sicherheits-/OSINT-Werkzeug - z.B. um zu sehen, was vom eigenen Netz "
        "oeffentlich erreichbar ist. Es wird nur gelesen; nichts wird angegriffen. Beispiel-Anfragen: "
        "'apache country:DE', 'webcam', 'port:22 org:\"...\"'. Die Anfrage geht an Shodan."
    )
    input_schema = {
        "type": "object",
        "properties": {
            "anfrage": {"type": "string", "description": "Shodan-Suchbegriff/Filter"},
            "anzahl": {"type": "integer", "description": "Anzahl Treffer (Standard 5, max 20)"},
        },
        "required": ["anfrage"],
    }

    def run(self, ctx: ToolContext, anfrage: str, anzahl: int = 5) -> str:
        key = (os.environ.get("SHODAN_API_KEY") or "").strip()
        if not key:
            return _FEHLT
        ctx.permissions.require(Risk.SAFE, f"Shodan-Suche: {anfrage}")
        try:
            ergebnis = shodan_mod.suchen(anfrage, key, anzahl=anzahl)
        except shodan_mod.ShodanFehler as exc:
            return f"Shodan-Suche ging nicht: {exc}"
        return shodan_mod.suche_text(anfrage, ergebnis)


class ShodanHostTool(Tool):
    name = "shodan_host"
    description = (
        "Fragt Shodan.io, was ueber eine bestimmte IP-Adresse oeffentlich bekannt ist (offene Ports, "
        "Organisation, Ort, Dienste). Nur lesen. Braucht den Shodan-Schluessel des Nutzers."
    )
    input_schema = {
        "type": "object",
        "properties": {"ip": {"type": "string", "description": "IP-Adresse"}},
        "required": ["ip"],
    }

    def run(self, ctx: ToolContext, ip: str) -> str:
        key = (os.environ.get("SHODAN_API_KEY") or "").strip()
        if not key:
            return _FEHLT
        ctx.permissions.require(Risk.SAFE, f"Shodan-Abfrage zu IP {ip}")
        try:
            d = shodan_mod.host(ip, key)
        except shodan_mod.ShodanFehler as exc:
            return f"Shodan-Abfrage ging nicht: {exc}"
        ports = ", ".join(str(p) for p in d["ports"]) or "keine bekannt"
        teile = [f"Shodan zu {d['ip']}:", f"  Offene Ports: {ports}"]
        if d["org"]:
            teile.append(f"  Organisation: {d['org']}")
        if d["ort"]:
            teile.append(f"  Ort: {d['ort']}")
        if d["hostnames"]:
            teile.append(f"  Namen: {', '.join(d['hostnames'][:5])}")
        return "\n".join(teile)


def register(registry) -> None:
    registry.register(ShodanTool())
    registry.register(ShodanHostTool())
