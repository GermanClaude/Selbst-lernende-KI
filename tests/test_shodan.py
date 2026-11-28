"""Shodan.io: Suche/Host ueber die API (ohne Netz, Transport eingespeist) und das Nova-Werkzeug."""
import json

import pytest

from assistant import shodan as S
from assistant.config import PermissionSettings
from assistant.permissions import PermissionManager
from assistant.tools import ToolContext
from assistant.tools.shodan import ShodanTool

SUCHE = {
    "total": 2,
    "matches": [
        {"ip_str": "203.0.113.7", "port": 80, "org": "Example GmbH", "product": "Apache",
         "hostnames": ["web.example.de"], "location": {"city": "Berlin", "country_name": "Germany"},
         "data": "HTTP/1.1 200 OK\nServer: Apache"},
        {"ip_str": "203.0.113.8", "port": 22, "org": "Example GmbH", "data": "SSH-2.0-OpenSSH"},
    ],
}
HOST = {"ip_str": "203.0.113.7", "org": "Example GmbH", "os": "Linux",
        "ports": [443, 80, 22], "hostnames": ["web.example.de"],
        "location": {"city": "Berlin", "country_name": "Germany"}}


def _http(antwort):
    return lambda url: json.dumps(antwort).encode("utf-8")


def test_suchen_liest_treffer():
    erg = S.suchen("apache country:DE", "k", anzahl=5, http=_http(SUCHE))
    assert erg["total"] == 2 and len(erg["treffer"]) == 2
    t = erg["treffer"][0]
    assert t["ip"] == "203.0.113.7" and t["port"] == 80 and t["produkt"] == "Apache"
    assert t["ort"] == "Berlin, Germany" and t["hostnames"] == ["web.example.de"]


def test_suchen_begrenzt_anzahl():
    erg = S.suchen("x", "k", anzahl=1, http=_http(SUCHE))
    assert len(erg["treffer"]) == 1


def test_host_liest_ports_sortiert():
    d = S.host("203.0.113.7", "k", http=_http(HOST))
    assert d["ports"] == [22, 80, 443] and d["org"] == "Example GmbH" and d["ort"] == "Berlin, Germany"


def test_fehler_payload_wird_ausnahme():
    with pytest.raises(S.ShodanFehler):
        S.suchen("x", "k", http=_http({"error": "Invalid API key"}))


def test_leere_anfrage_wird_abgelehnt():
    with pytest.raises(S.ShodanFehler):
        S.suchen("   ", "k", http=_http(SUCHE))


def test_suche_text_formatiert():
    txt = S.suche_text("apache", S.suchen("apache", "k", http=_http(SUCHE)))
    assert "203.0.113.7:80" in txt and "Apache" in txt and "2 Treffer" in txt


def _ctx(tmp_path):
    pm = PermissionManager(PermissionSettings(safe_mode=False, auto_confirm=True), tmp_path, confirm_fn=lambda m, r: True)
    return ToolContext(permissions=pm, extra={})


def test_werkzeug_ohne_schluessel_bittet_um_schluessel(tmp_path, monkeypatch):
    monkeypatch.delenv("SHODAN_API_KEY", raising=False)
    out = ShodanTool().run(_ctx(tmp_path), anfrage="webcam")
    assert "schluessel" in out.lower() and "/shodan schluessel" in out


def test_werkzeug_sucht_mit_schluessel(tmp_path, monkeypatch):
    monkeypatch.setenv("SHODAN_API_KEY", "k-123")
    gesehen = {}

    def fake_suchen(anfrage, key, anzahl=5):
        gesehen["key"] = key
        return {"total": 1, "treffer": [{"ip": "1.2.3.4", "port": 80, "produkt": "Nginx",
                                         "org": "", "ort": "", "hostnames": []}]}

    monkeypatch.setattr(S, "suchen", fake_suchen)
    out = ShodanTool().run(_ctx(tmp_path), anfrage="nginx")
    assert "1.2.3.4:80" in out and "Nginx" in out and gesehen["key"] == "k-123"
