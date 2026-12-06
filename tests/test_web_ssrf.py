"""SSRF-Schutz: web_abrufen ruft NIE interne/private Adressen ab - auch nicht, wenn jemand zusieht.

Frueher griff die Netz-Pruefung nur im AFK-Modus. Jetzt ist sie IMMER aktiv (Loopback, private Bereiche,
Link-Local inkl. Cloud-Metadaten 169.254.169.254, CGNAT, reserviert). Oeffentliche http/https-Ziele bleiben
erlaubt.
"""
import sys
import types

import pytest

from assistant.config import load_config
from assistant.permissions import PermissionManager
from assistant.tools import ToolContext, build_registry
from assistant.tools import web


INTERN = (
    "http://127.0.0.1/", "https://localhost/", "http://localhost:8080/admin",
    "http://192.168.0.5/", "https://10.1.2.3/", "http://172.16.5.5/",
    "http://169.254.169.254/latest/meta-data/",          # Cloud-Metadaten (klassisches SSRF-Ziel)
    "http://[::1]/", "https://100.64.0.1/",               # IPv6-Loopback, CGNAT
    "http://0.0.0.0/", "https://fritz.box/", "https://nas.local/", "https://x.intranet/",
    "https://user@example.org/",                          # Benutzerangabe vor @
)


@pytest.mark.parametrize("url", INTERN)
def test_netz_problem_blockt_interne_ziele(url):
    assert web._netz_problem(url) is not None, url


def test_netz_problem_erlaubt_oeffentliche_ip():
    assert web._netz_problem("http://93.184.216.34/") is None       # http zu oeffentlich ist ok
    assert web._netz_problem("https://93.184.216.34/seite") is None


def test_netz_problem_prueft_die_aufgeloeste_adresse(monkeypatch):
    import socket

    # Oeffentlich aussehender Name, der auf eine INTERNE IP zeigt -> gesperrt (DNS-Rebinding-artig).
    monkeypatch.setattr(socket, "getaddrinfo", lambda host, *a, **k: [(2, 1, 6, "", ("192.168.1.10", 80))])
    assert web._netz_problem("http://sieht-oeffentlich-aus.example/") is not None
    # Oeffentlicher Name, oeffentliche IP -> erlaubt.
    monkeypatch.setattr(socket, "getaddrinfo", lambda host, *a, **k: [(2, 1, 6, "", ("93.184.216.34", 80))])
    assert web._netz_problem("http://echt-oeffentlich.example/") is None

    # Nicht aufloesbar -> im Normalbetrieb NICHT gesperrt (der Abruf scheitert ohnehin von selbst).
    def kaputt(*a, **k):
        raise socket.gaierror("x")

    monkeypatch.setattr(socket, "getaddrinfo", kaputt)
    assert web._netz_problem("http://gibt-es-nicht.example/") is None


def _ctx(tmp_path):
    cfg = load_config(tmp_path)
    cfg.permissions.auto_confirm = True
    cfg.permissions.safe_mode = False
    return ToolContext(permissions=PermissionManager(cfg.permissions, tmp_path))


def test_web_abrufen_blockt_intern_auch_wenn_jemand_zusieht(tmp_path, monkeypatch):
    import socket

    fetch = build_registry().get("web_abrufen")
    ctx = _ctx(tmp_path)                                   # NICHT im AFK-Modus
    gerufen = []
    fake = types.SimpleNamespace(get=lambda url, **k: (gerufen.append(url), types.SimpleNamespace(
        status_code=200, headers={}, text="<p>geheim</p>", raise_for_status=lambda: None))[1])
    monkeypatch.setitem(sys.modules, "requests", fake)

    out = fetch.run(ctx, url="http://169.254.169.254/latest/meta-data/")
    assert "internen" in out                               # SSRF-Sperre greift
    # Oeffentlicher Name, der intern aufloest -> auch gesperrt, nie wirklich abgerufen.
    monkeypatch.setattr(socket, "getaddrinfo", lambda host, *a, **k: [(2, 1, 6, "", ("127.0.0.1", 80))])
    assert "internen" in fetch.run(ctx, url="http://sieht-ok-aus.example/")
    assert gerufen == []


def test_web_abrufen_oeffentlich_geht_weiter_normal(tmp_path, monkeypatch):
    import socket

    fetch = build_registry().get("web_abrufen")
    ctx = _ctx(tmp_path)
    monkeypatch.setattr(socket, "getaddrinfo", lambda host, *a, **k: [(2, 1, 6, "", ("93.184.216.34", 80))])
    fake = types.SimpleNamespace(get=lambda url, **k: types.SimpleNamespace(
        status_code=200, headers={}, text="<title>Hallo</title><p>Inhalt</p>", raise_for_status=lambda: None))
    monkeypatch.setitem(sys.modules, "requests", fake)
    out = fetch.run(ctx, url="http://echt-oeffentlich.example/")
    assert "Inhalt" in out


def test_web_abrufen_folgt_keiner_weiterleitung_ins_interne_netz(tmp_path, monkeypatch):
    import socket

    fetch = build_registry().get("web_abrufen")
    ctx = _ctx(tmp_path)
    # Erst oeffentlich (302 -> interner Router), dann darf der zweite Abruf NICHT passieren.
    monkeypatch.setattr(socket, "getaddrinfo", lambda host, *a, **k: [
        (2, 1, 6, "", ("127.0.0.1" if host == "router.example" else "93.184.216.34", 80))])
    gerufen = []

    def get(url, **k):
        gerufen.append(url)
        return types.SimpleNamespace(status_code=302, headers={"Location": "http://router.example/admin"},
                                     text="", raise_for_status=lambda: None)

    monkeypatch.setitem(sys.modules, "requests", types.SimpleNamespace(get=get))
    out = fetch.run(ctx, url="http://start.example/")
    assert "leitet weiter" in out and "internen" in out
    assert gerufen == ["http://start.example/"]            # der interne Folge-Abruf unterbleibt
