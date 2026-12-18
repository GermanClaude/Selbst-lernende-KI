"""Nova-Briefkasten (assistant/briefkasten.py) + Familien-Verbindung ueber den EIGENEN Briefkasten (Owner-Wunsch
18.12.2026: kein fremder Dienst). Alles auf 127.0.0.1 bzw. im Speicher."""
from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request

import pytest

from assistant import briefkasten as B
from assistant import familie as F


class Uhr:
    def __init__(self, t: float = 1_800_000_000.0):
        self.t = t

    def __call__(self) -> float:
        return self.t


# ----------------------------------------------------------------------------------------------- Adressen
def test_briefkasten_adressen_und_kurzform():
    assert F.briefkasten_adresse("nova-ab12") == "https://nova-ab12.onrender.com/briefkasten"
    assert F.briefkasten_adresse("Mein-Server.de") == "https://mein-server.de/briefkasten"
    assert F.briefkasten_adresse("https://mein-server.de/") == "https://mein-server.de/briefkasten"
    assert F.briefkasten_adresse("https://mein-server.de/eigener/pfad") == "https://mein-server.de/eigener/pfad"
    assert F.briefkasten_adresse("ntfy.sh") == F.briefkasten_adresse("https://ntfy.sh") == F.NTFY
    assert F.briefkasten_adresse("") == ""
    for falsch in ("http://boese.de", "nicht gueltig!", "a..b"):
        with pytest.raises(ValueError):
            F.briefkasten_adresse(falsch)
    for kurz in ("nova-ab12", "mein-server.de", "ntfy.sh"):
        assert F.briefkasten_kurz(F.briefkasten_adresse(kurz)) == kurz
    assert F.einladung_lesen("4821-3307-9516 @ nova-ab12") == ("4821", "33079516",
                                                              "https://nova-ab12.onrender.com/briefkasten")
    assert F.einladung_lesen(" 4821 3307 9516 ") == ("4821", "33079516", "")


# ----------------------------------------------------------------------------------------------- Server-Teil
def test_briefkasten_einwerfen_abholen_seit():
    uhr = Uhr()
    k = B.Briefkasten(uhr=uhr)
    a = k.einwerfen("nova-p-abc", "eins", "1.2.3.4")
    uhr.t += 10
    k.einwerfen("nova-p-abc", "zwei", "1.2.3.4")
    assert [m["message"] for m in k.abholen("nova-p-abc", 0)] == ["eins", "zwei"]
    assert [m["message"] for m in k.abholen("nova-p-abc", a["time"] + 1)] == ["zwei"]
    zeilen = [json.loads(z) for z in k.json_zeilen("nova-p-abc", 0).decode().splitlines()]
    assert zeilen[0]["event"] == "message" and zeilen[0]["topic"] == "nova-p-abc" and zeilen[0]["id"]
    assert k.abholen("nova-p-leer", 0) == []


def test_briefkasten_nimmt_nur_nova_themen_und_kleine_pakete():
    k = B.Briefkasten(uhr=Uhr())
    for thema in ("spam", "nova-", "nova-x/../y", "NOVA-p-abc", "nova-" + "a" * 60):
        with pytest.raises(ValueError):
            k.einwerfen(thema, "x")
    with pytest.raises(ValueError):
        k.einwerfen("nova-p-abc", "x" * (B.MAX_BYTES + 1))
    with pytest.raises(ValueError):
        k.einwerfen("nova-p-abc", "")


def test_briefkasten_bremst_und_begrenzt():
    uhr = Uhr()
    k = B.Briefkasten(uhr=uhr)
    for _ in range(B.EINWURF_PRO_MIN):
        k.einwerfen("nova-p-abc", "x", "9.9.9.9")
    with pytest.raises(B.Voll):
        k.einwerfen("nova-p-abc", "x", "9.9.9.9")
    k.einwerfen("nova-p-abc", "andere Adresse geht", "8.8.8.8")
    uhr.t += 61
    k.einwerfen("nova-p-abc", "nach einer Minute wieder", "9.9.9.9")
    for i in range(B.MAX_JE_THEMA + 20):
        uhr.t += 1
        k.einwerfen("nova-p-voll", str(i), f"10.0.{i // 50}.1")
    liste = k.abholen("nova-p-voll", 0)
    assert len(liste) == B.MAX_JE_THEMA and liste[-1]["message"] == str(B.MAX_JE_THEMA + 19)


def test_briefkasten_vergisst_nach_sieben_tagen_und_ueberlebt_neustart(tmp_path):
    uhr = Uhr()
    k = B.Briefkasten(tmp_path, uhr=uhr)
    k.einwerfen("nova-p-alt", "alt")
    uhr.t += 3600
    k.einwerfen("nova-p-neu", "neu")
    k.speichern()
    k2 = B.Briefkasten(tmp_path, uhr=uhr)
    assert [m["message"] for m in k2.abholen("nova-p-neu", 0)] == ["neu"]
    uhr.t += B.HALTBAR_S - 1800
    assert k2.abholen("nova-p-alt", 0) == [] and k2.abholen("nova-p-neu", 0)
    k2.einwerfen("nova-p-neu", "raeumt auf")
    assert k2.zahlen()["themen"] == 1


def test_briefkasten_nur_in_der_cloud(monkeypatch):
    monkeypatch.setenv("NOVA_BRIEFKASTEN", "0")
    assert not B.aktiv()
    monkeypatch.setenv("NOVA_BRIEFKASTEN", "1")
    assert B.aktiv()
    monkeypatch.delenv("NOVA_BRIEFKASTEN")
    monkeypatch.delenv("NOVA_CLOUD", raising=False)
    monkeypatch.delenv("RENDER", raising=False)
    assert not B.aktiv()                 # am PC (kein Cloud-Modus) gibt es keinen Briefkasten


# ----------------------------------------------------------------------------------------------- Familie
def _nova(tmp_path, name, kasten, uhr, server="", **kw):
    ereignisse = []
    f = F.Familie(tmp_path / name, name_fn=lambda: name, version="1.198.0", briefkasten=kasten, uhr=uhr,
                  server=server, ereignis=ereignisse.append, **kw)
    return f, ereignisse


def _runden(*novas, n=4):
    for _ in range(n):
        for x in novas:
            x.runde(alles=True)


def test_ohne_briefkasten_keine_einladung_aber_beitreten_uebernimmt_ihn(tmp_path):
    uhr = Uhr()
    kasten = F.SpeicherBriefkasten(uhr)
    papa, _ = _nova(tmp_path, "Papa", kasten, uhr, server="https://nova-ab12.onrender.com/briefkasten")
    oma, ev = _nova(tmp_path, "Oma", kasten, uhr)
    with pytest.raises(ValueError, match="kein Briefkasten"):
        oma.einladen()
    r = papa.einladen()
    assert r["einladung"] == r["code"] + " @ nova-ab12"
    with pytest.raises(ValueError, match="Briefkasten"):
        oma.beitreten(r["code"])                       # ohne "@ ..." weiss Oma nicht, wohin
    oma.beitreten(r["einladung"])
    _runden(papa, oma)
    assert [k["name"] for k in oma.zustand()["kontakte"]] == ["Papa"]
    assert oma.server == papa.server and oma.zustand()["briefkasten"] == "nova-ab12"
    assert papa._z["kontakte"][oma.id]["server"] == papa.server
    papa.nachricht_senden(papa.finden("Oma"), "Hallo Oma")
    _runden(papa, oma)
    assert [e["text"] for e in ev if e["art"] == "nachricht"] == ["Hallo Oma"]
    oma2, _ = _nova(tmp_path, "Oma", kasten, uhr)     # nach einem Neustart bleibt der uebernommene Briefkasten
    assert oma2.server == papa.server


def test_briefkasten_umzug_sagt_es_den_kontakten(tmp_path):
    """Papa wechselt den Briefkasten: Oma erfaehrt es per hallo; was sie vorher noch an den alten schickt, kommt an."""
    uhr = Uhr()
    kasten = F.SpeicherBriefkasten(uhr)
    alt, neu = "https://alt.test/briefkasten", "https://neu.test/briefkasten"
    papa, ev_papa = _nova(tmp_path, "Papa", kasten, uhr, server=alt)
    oma, _ = _nova(tmp_path, "Oma", kasten, uhr, server=alt)
    oma.beitreten(papa.einladen()["code"])
    _runden(papa, oma)
    papa.starten()
    papa.stoppen()

    class Getrennt:                                   # zwei getrennte Briefkaesten statt einem
        def __init__(self):
            self.k = {alt: F.SpeicherBriefkasten(uhr), neu: F.SpeicherBriefkasten(uhr)}

    g = Getrennt()
    for x in (papa, oma):
        x._fest = None
        x._kaesten = dict(g.k)
    oma.nachricht_senden(oma.finden("Papa"), "an den alten")
    oma.runde(alles=True)                             # landet im alten Briefkasten
    papa.briefkasten_setzen(neu)
    assert papa.server == neu
    _runden(papa, oma)
    assert oma._z["kontakte"][papa.id]["server"] == neu
    oma.nachricht_senden(oma.finden("Papa"), "an den neuen")
    _runden(oma, papa)
    assert [e["text"] for e in ev_papa if e["art"] == "nachricht"] == ["an den alten", "an den neuen"]
    assert g.k[neu].themen.get(papa._z["ich"]["postfach"])
    assert any(t[0] == "postfach" and t[3] == alt for t in papa._themen(uhr(), True))
    uhr.t += F.ALT_LESEN_S + 10
    with papa._lock:
        papa._aufraeumen(uhr())
    assert all(t[3] != alt for t in papa._themen(uhr(), True))


def test_verbindungen_aus_297_laufen_ueber_ntfy_weiter(tmp_path):
    uhr = Uhr()
    f, _ = _nova(tmp_path, "Alt", F.SpeicherBriefkasten(uhr), uhr)
    with f._lock:
        f._z["kontakte"]["c1"] = {"name": "Mama", "postfach": "nova-p-x", "server": F.NTFY, "schluessel": "00" * 32}
        f._z["ich"].pop("server_gemeldet", None)
        f._z["ich"].pop("briefkasten", None)
        f._speichern()
    f2, _ = _nova(tmp_path, "Alt", F.SpeicherBriefkasten(uhr), uhr)
    assert f2.server == F.NTFY
    f3, _ = _nova(tmp_path, "Alt", F.SpeicherBriefkasten(uhr), uhr, server="https://eigen.test/briefkasten")
    f3.starten()
    f3.stoppen()
    assert any(t[3] == F.NTFY for t in f3._themen(uhr(), True))     # ntfy wird noch 7 Tage mitgelesen


def test_controller_findet_eigene_cloud(tmp_path, monkeypatch):
    from types import SimpleNamespace

    from assistant import premium
    from assistant.app.controller_familie import FamilieMixin

    monkeypatch.delenv("NOVA_BRIEFKASTEN_URL", raising=False)
    monkeypatch.delenv("NOVA_LIZENZSERVER_URL", raising=False)
    m = FamilieMixin.__new__(FamilieMixin)
    m.config = SimpleNamespace(project_root=tmp_path, familie=SimpleNamespace(briefkasten=""))
    assert m._familie_briefkasten() == ""
    premium.lizenzserver_lokal_setzen(tmp_path, "https://nova-ab12.onrender.com")
    assert m._familie_briefkasten() == "https://nova-ab12.onrender.com/briefkasten"
    m.config.familie.briefkasten = "ntfy.sh"
    assert m._familie_briefkasten() == F.NTFY


# ----------------------------------------------------------------------------------------------- echt: Nova-Server
def test_familie_ueber_den_eigenen_briefkasten_einer_nova(tmp_path, monkeypatch):
    """Eine 'Cloud-Nova' (AppServer mit Briefkasten) auf 127.0.0.1 - zwei Familien-Novas reden NUR ueber sie."""
    from assistant.app.controller import AppController
    from assistant.app.server import AppServer
    from assistant.config import load_config

    monkeypatch.setenv("NOVA_BRIEFKASTEN", "1")
    cfg = load_config(tmp_path / "cloud")
    cfg.update.modus = "aus"
    srv = AppServer(lambda broadcast: AppController(cfg, broadcast))
    srv.start()
    try:
        basis = f"http://127.0.0.1:{srv.port}/briefkasten"
        # ohne Nova-Schluessel erreichbar, aber nur fuer nova-Themen
        anfrage = urllib.request.Request(basis + "/nova-p-test", data=b"hallo", method="POST")
        with urllib.request.urlopen(anfrage, timeout=10) as r:
            assert json.loads(r.read())["topic"] == "nova-p-test"
        with urllib.request.urlopen(basis + "/nova-p-test/json?poll=1&since=0", timeout=10) as r:
            assert json.loads(r.read().decode().splitlines()[0])["message"] == "hallo"
        with pytest.raises(urllib.error.HTTPError) as fehler:
            urllib.request.urlopen(urllib.request.Request(basis + "/fremd", data=b"x", method="POST"), timeout=10)
        assert fehler.value.code == 400
        ereignisse = []
        papa = F.Familie(tmp_path / "papa", name_fn=lambda: "Papa", version="1.198.0", server=basis)
        oma = F.Familie(tmp_path / "oma", name_fn=lambda: "Oma", version="1.198.0", ereignis=ereignisse.append)
        einladung = papa.einladen()["einladung"]
        assert einladung.endswith("@ " + basis)
        oma.beitreten(einladung)
        _runden(papa, oma)
        assert [k["name"] for k in oma.zustand()["kontakte"]] == ["Papa"] and oma.server == basis
        papa.erinnerung_senden(papa.finden("Oma"), "2031-01-02 10:00", "Tabletten")
        papa.nachricht_senden(papa.finden("Oma"), "Gr\u00fc\u00dfe")
        _runden(papa, oma)
        assert [e["text"] for e in ereignisse if e["art"] == "nachricht"] == ["Gr\u00fc\u00dfe"]
        assert srv.briefkasten_holen().zahlen()["themen"] >= 2
    finally:
        srv.controller.shutdown()
        srv.stop()


def test_am_pc_kein_briefkasten(tmp_path, monkeypatch):
    from assistant.app.controller import AppController
    from assistant.app.server import AppServer
    from assistant.config import load_config

    monkeypatch.setenv("NOVA_BRIEFKASTEN", "0")
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    srv = AppServer(lambda broadcast: AppController(cfg, broadcast))
    srv.start()
    try:
        with pytest.raises(urllib.error.HTTPError) as fehler:
            urllib.request.urlopen(f"http://127.0.0.1:{srv.port}/briefkasten/nova-p-x/json?poll=1", timeout=10)
        assert fehler.value.code == 404
    finally:
        srv.controller.shutdown()
        srv.stop()
