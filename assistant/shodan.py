"""Shodan.io: Suchmaschine fuer ins Internet gestellte Geraete und Dienste.

Seriöses Sicherheits-/OSINT-Werkzeug - z.B. um zu sehen, was vom eigenen Netz oeffentlich erreichbar ist,
oder um offene Dienste zu einem Stichwort/einer IP zu finden. Es wird NUR gelesen (oeffentlich sichtbare
Daten), nichts angegriffen und nichts veraendert. Der Nutzer bringt seinen eigenen Shodan-API-Schluessel
mit (kostenloses Konto moeglich). Die Suchanfrage geht an Shodan - also keine privaten Daten hineinschreiben.
"""
from __future__ import annotations

import json
from urllib.parse import quote

API_BASIS = "https://api.shodan.io"
MAX_TREFFER = 20


class ShodanFehler(Exception):
    pass


def _hol(url: str, http=None) -> dict:
    """GET auf Shodan, JSON zurueck. 'http' (url -> bytes) ist fuer Tests einspeisbar."""
    if http is not None:
        roh = http(url)
    else:
        import urllib.error
        import urllib.request

        try:
            with urllib.request.urlopen(url, timeout=25) as resp:
                roh = resp.read()
        except urllib.error.HTTPError as exc:
            roh = exc.read()
        except Exception as exc:  # noqa: BLE001
            raise ShodanFehler(f"Shodan nicht erreichbar: {exc}") from exc
    try:
        daten = json.loads(roh.decode("utf-8") if isinstance(roh, bytes) else roh)
    except (ValueError, AttributeError) as exc:
        raise ShodanFehler("Shodan-Antwort unlesbar.") from exc
    if isinstance(daten, dict) and daten.get("error"):
        raise ShodanFehler(str(daten["error"]))
    return daten


def _ort(d: dict) -> str:
    loc = d.get("location") or d
    teile = [t for t in (loc.get("city"), loc.get("country_name") or loc.get("country_code")) if t]
    return ", ".join(teile)


def suchen(query: str, key: str, anzahl: int = 5, http=None) -> dict:
    """Shodan-Suche nach einem Stichwort/Filter. Gibt {'total', 'treffer':[...]} zurueck."""
    query = (query or "").strip()
    if not query:
        raise ShodanFehler("Was soll gesucht werden? z.B. 'apache country:DE' oder 'webcam'.")
    anzahl = max(1, min(MAX_TREFFER, int(anzahl or 5)))
    url = f"{API_BASIS}/shodan/host/search?key={quote(key)}&query={quote(query)}"
    daten = _hol(url, http=http)
    treffer = []
    for m in (daten.get("matches") or [])[:anzahl]:
        treffer.append({
            "ip": m.get("ip_str", ""),
            "port": m.get("port", ""),
            "org": m.get("org") or m.get("isp") or "",
            "produkt": m.get("product") or "",
            "hostnames": m.get("hostnames") or [],
            "ort": _ort(m),
            "daten": " ".join(str(m.get("data", "")).split())[:200],
        })
    return {"total": int(daten.get("total") or 0), "treffer": treffer}


def host(ip: str, key: str, http=None) -> dict:
    """Was weiss Shodan ueber eine IP? Offene Ports, Organisation, Ort, Dienste."""
    ip = (ip or "").strip()
    if not ip:
        raise ShodanFehler("Welche IP-Adresse?")
    url = f"{API_BASIS}/shodan/host/{quote(ip)}?key={quote(key)}"
    d = _hol(url, http=http)
    return {
        "ip": d.get("ip_str", ip),
        "org": d.get("org") or d.get("isp") or "",
        "ort": _ort(d),
        "betriebssystem": d.get("os") or "",
        "ports": sorted(d.get("ports") or []),
        "hostnames": d.get("hostnames") or [],
    }


def konto(key: str, http=None) -> dict:
    """Plan und verbleibende Such-Credits des Schluessels (api-info)."""
    return _hol(f"{API_BASIS}/api-info?key={quote(key)}", http=http)


def suche_text(query: str, ergebnis: dict) -> str:
    """Die Suchtreffer kompakt als Text (fuer Chat/Terminal)."""
    treffer = ergebnis.get("treffer") or []
    if not treffer:
        return f"Keine Shodan-Treffer fuer '{query}'."
    zeilen = [f"Shodan: {ergebnis.get('total', 0)} Treffer fuer '{query}' (zeige {len(treffer)}):", ""]
    for i, t in enumerate(treffer, 1):
        kopf = f"{i}. {t['ip']}:{t['port']}"
        rest = " · ".join(x for x in (t.get("produkt"), t.get("org"), t.get("ort")) if x)
        zeilen.append(kopf + (f"  {rest}" if rest else ""))
        if t.get("hostnames"):
            zeilen.append(f"   Namen: {', '.join(t['hostnames'][:3])}")
    return "\n".join(zeilen)
