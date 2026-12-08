"""X-Forwarded-For ist eine Behauptung: nur vertrauenswuerdigen Quellen glauben.

Ohne diese Pruefung liesse sich die Sperre (SPERRE_VERSUCHE falsche Schluessel) umgehen, indem jede
Anfrage einen anderen erfundenen X-Forwarded-For-Kopf mitschickt - oder ein Unschuldiger gesperrt werden,
indem man dessen Adresse eintraegt.
"""
import http.client

import pytest

from assistant.app.server import AppServer

TOKEN = "proxy-test-schluessel-abcdefghijklmnop"


class FakeCtl:
    def state(self):
        return {"ok": True}

    def custom_css(self):
        return ""


@pytest.fixture
def cloud(monkeypatch):
    monkeypatch.delenv("NOVA_TRUSTED_PROXIES", raising=False)
    s = AppServer(lambda b: FakeCtl(), port=0, token=TOKEN, hosts={"nova.example.com"})
    s.start()
    yield s
    s.stop()


def _get(server, pfad, kopf=None):
    c = http.client.HTTPConnection("127.0.0.1", server.port, timeout=5)
    c.request("GET", pfad, headers={"Host": "nova.example.com", **(kopf or {})})
    r = c.getresponse()
    return r.status, r.read()


def test_absender_wird_im_handler_benutzt(cloud):
    # Gegenprobe am echten Weg: der Handler fragt die gemeinsame Regel (nicht eine eigene Kopie).
    import inspect

    from assistant.app.server import AppServer as _S

    quelle = inspect.getsource(_S._handler_class)
    assert "_absender_fuer_sperre" in quelle   # Handler nutzt die gemeinsame Sperr-Regel, keine eigene Kopie


# -- Absender-Bestimmung --------------------------------------------------------------
def test_gefaelschter_kopf_wird_ignoriert(cloud):
    # Ohne vertrauenswuerdigen Proxy zaehlt die echte TCP-Adresse, nicht der Kopf.
    assert cloud._proxy_vertrauenswuerdig("127.0.0.1") is True      # Loopback: lokaler Proxy
    assert cloud._proxy_vertrauenswuerdig("203.0.113.9") is False   # fremder Rechner
    assert cloud._proxy_vertrauenswuerdig("boese") is False         # kaputte Angabe


def test_loopback_ist_standardmaessig_vertrauenswuerdig(cloud):
    assert cloud._proxy_vertrauenswuerdig("::1") is True
    assert cloud._proxy_vertrauenswuerdig("127.0.0.5") is True


def test_eigene_proxy_netze_aus_der_umgebung(monkeypatch):
    monkeypatch.setenv("NOVA_TRUSTED_PROXIES", "10.0.0.0/8, 172.16.0.0/12, quatsch")
    s = AppServer(lambda b: FakeCtl(), port=0, token=TOKEN, hosts={"nova.example.com"})
    assert s._proxy_vertrauenswuerdig("10.1.2.3") is True
    assert s._proxy_vertrauenswuerdig("172.20.0.1") is True
    assert s._proxy_vertrauenswuerdig("8.8.8.8") is False
    assert s._proxy_vertrauenswuerdig("127.0.0.1") is True          # Loopback bleibt immer drin


def test_stern_vertraut_jedem(monkeypatch):
    monkeypatch.setenv("NOVA_TRUSTED_PROXIES", "*")
    s = AppServer(lambda b: FakeCtl(), port=0, token=TOKEN, hosts={"nova.example.com"})
    assert s._proxy_vertrauenswuerdig("8.8.8.8") is True


# -- Sperre laesst sich nicht mehr mit erfundenen Koepfen umgehen ----------------------
def test_sperre_nicht_durch_wechselnde_koepfe_umgehbar(cloud):
    for i in range(AppServer.SPERRE_VERSUCHE):
        status, _ = _get(cloud, f"/api/state?t=falsch{i:030d}",
                         kopf={"X-Forwarded-For": f"198.51.100.{i}"})
        assert status == 403
    # Trotz neuem erfundenem Kopf: gesperrt (die echte Adresse zaehlt).
    assert _get(cloud, "/api/state?t=" + TOKEN, kopf={"X-Forwarded-For": "198.51.100.99"})[0] == 403


def test_unschuldiger_wird_nicht_gesperrt(cloud):
    # Jemand traegt die Adresse eines Unschuldigen ein - der darf davon nichts merken.
    for i in range(AppServer.SPERRE_VERSUCHE + 2):
        _get(cloud, f"/api/state?t=falsch{i:030d}", kopf={"X-Forwarded-For": "203.0.113.77"})
    assert not cloud.gesperrt("203.0.113.77")
    assert cloud.gesperrt("127.0.0.1")


def test_proxy_kette_wird_von_hinten_gelesen(cloud):
    # Echter Proxy-Betrieb: der Proxy haengt die echte Adresse hinten an, davor steht der Client-Kopf.
    # -> Absender ist die echte Adresse, nicht der erfundene erste Eintrag.
    assert cloud._absender_aus_kopf("203.0.113.5, 198.51.100.7", "127.0.0.1") == "198.51.100.7"
    # Nur Proxies in der Kette: der erste Eintrag ist der Absender davor.
    assert cloud._absender_aus_kopf("127.0.0.1, 127.0.0.2", "127.0.0.1") == "127.0.0.1"
    # Kein Kopf: die TCP-Adresse.
    assert cloud._absender_aus_kopf("", "127.0.0.1") == "127.0.0.1"
    # Nicht vertrauenswuerdige Quelle: Kopf komplett egal.
    assert cloud._absender_aus_kopf("1.2.3.4", "203.0.113.9") == "203.0.113.9"
