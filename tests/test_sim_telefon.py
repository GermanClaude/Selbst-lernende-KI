"""Nova-Telefon mit eigener SIM (assistant/sim_telefon.py) - komplett gegen den simulierten Stick: kein echter
COM-Port, kein Netz, kein Mikrofon."""
from __future__ import annotations

import threading
import time

import pytest

from assistant import sim_telefon as T


# ================================================================ Schutzregeln
@pytest.mark.parametrize("nummer,ok", [
    ("0171 1234567", True), ("+49 30 1234567", True), ("0900 1234567", False), ("0137 123456", False),
    ("0180 5123456", False), ("11833", False), ("112", False), ("110", False), ("+44 20 7946 0000", False),
    ("quatsch", False), ("0700 1234567", False),
])
def test_nummern_pruefen(nummer, ok):
    assert T.nummer_pruefen(nummer)[0] is ok


def test_ausland_nur_mit_einstellung():
    assert T.nummer_pruefen("+44 20 7946 0000", ausland=True)[0]


def test_eingehend_rollen():
    besitzer = T.besitzer_nummern("0171 1234567", env={})
    assert besitzer == {"+491711234567"}
    assert T.eingehend_rolle("+491711234567", besitzer, "besitzer") == "nova"
    assert T.eingehend_rolle("+4930999", besitzer, "besitzer") == "anrufbeantworter"
    assert T.eingehend_rolle("", besitzer, "besitzer") == "anrufbeantworter"          # unterdrueckt
    assert T.eingehend_rolle("+491711234567", besitzer, "aus") == "ablehnen"
    assert T.eingehend_rolle("+4930999", besitzer, "alle") == "nova"
    assert T.besitzer_nummern("", env={"ANRUF_NUMMER": "+49 160 1111111"}) == {"+491601111111"}


def test_pin_nur_aus_der_env():
    assert T.pin_aus_env({"TELEFON_SIM_PIN": "1234"}) == "1234"
    assert T.pin_aus_env({"TELEFON_SIM_PIN": "12ab"}) == "" and T.pin_aus_env({}) == ""


def test_ports_zuordnen():
    z = T.ports_zuordnen([{"port": "COM5", "name": "SimTech HS-USB AT Port 9001 (COM5)"},
                          {"port": "COM6", "name": "SimTech HS-USB Audio 9001 (COM6)"},
                          {"port": "COM3", "name": "Kommunikationsanschluss (COM3)"}])
    assert z == {"at": "COM5", "audio": "COM6", "art": "sim7600"}
    q = T.ports_zuordnen([{"port": "COM9", "name": "Quectel USB AT Port (COM9)"},
                          {"port": "COM10", "name": "Quectel USB NMEA Port (COM10)"}])
    assert q == {"at": "COM9", "audio": "COM10", "art": "quectel"}
    assert T.ports_zuordnen([])["at"] == ""


# ================================================================ Ton
def test_sprechpausen_erkennt_aeusserungen():
    p = T.Sprechpausen()
    stille = b"\0" * T.RAHMEN_BYTES
    assert all(p.rahmen(stille) is None for _ in range(20))
    sprache = T.ton_erzeugen(0.6)
    rahmen = [sprache[i:i + T.RAHMEN_BYTES] for i in range(0, len(sprache), T.RAHMEN_BYTES)]
    assert all(p.rahmen(r) is None for r in rahmen)
    fertig = None
    for _ in range(60):
        fertig = p.rahmen(stille) or fertig
    assert fertig is not None and len(fertig) >= len(sprache)
    assert T.Sprechpausen().rahmen(T.ton_erzeugen(0.02)) is None          # ein Knacken ist keine Aeusserung


def test_pcm_fuer_die_erkennung():
    import numpy as np

    f = T.pcm_zu_float16k(T.ton_erzeugen(0.5))
    assert f.dtype == np.float32 and 7600 < len(f) < 8400 and float(abs(f).max()) <= 1.0


# ================================================================ Modem
def _modem(stick):
    ereignisse = []
    m = T.Modem(stick, ereignis_fn=ereignisse.append)
    return m, ereignisse


def test_modem_einrichten_status_und_pin():
    stick = T.SimulierterStick(pin="4321")
    m, _ = _modem(stick)
    with pytest.raises(T.SeriellFehler, match="TELEFON_SIM_PIN"):
        m.einrichten("")
    info = m.einrichten("4321")
    assert info["art"] == "sim7600" and info["netz"] == "Telekom.de" and info["eingebucht"]
    assert info["signal"] == 3 and info["nummer"] == "+491701234567"
    assert "AT+CLIP=1" in stick.befehle
    m.schliessen()


def test_falsche_pin_steht_in_keiner_meldung():
    stick = T.SimulierterStick(pin="4321")
    m, _ = _modem(stick)
    with pytest.raises(T.SeriellFehler) as fehler:
        m.einrichten("9999")
    assert "9999" not in str(fehler.value)
    m.schliessen()


def test_quectel_ton_ueber_qpcmv():
    stick = T.SimulierterStick(art="quectel")
    m, _ = _modem(stick)
    assert m.einrichten()["art"] == "quectel"
    m.ton_an()
    assert stick.befehle[-1] == "AT+QPCMV=1,0"
    m.schliessen()


def test_klingeln_mit_nummer_und_auflegen_als_ereignis():
    stick = T.SimulierterStick()
    m, ereignisse = _modem(stick)
    m.einrichten()
    stick.klingeln("+491711234567")
    ende = time.monotonic() + 2
    while time.monotonic() < ende and not any(e.nummer for e in ereignisse):
        time.sleep(0.02)
    assert any(e.art == "klingeln" and e.nummer == "+491711234567" for e in ereignisse)
    stick.gegenueber_legt_auf()
    ende = time.monotonic() + 2
    while time.monotonic() < ende and not any(e.art == "beendet" for e in ereignisse):
        time.sleep(0.02)
    assert any(e.art == "beendet" for e in ereignisse)
    m.schliessen()


# ================================================================ Dienst: eingehend / ausgehend
class Fakes:
    def __init__(self, texte):
        self.texte = list(texte)
        self.gesprochen = []
        self.auftraege = []
        self.meldungen = []

    def erkennen(self, pcm):
        return self.texte.pop(0) if self.texte else ""

    def stimme(self, text):
        self.gesprochen.append(text)
        return b"\x01\x00" * 160

    def bei_text(self, g, text):
        self.auftraege.append((text, g.nur_lesen))
        g.sagen("Erledigt.")

    def melden(self, text, art="info"):
        self.meldungen.append(text)


def _dienst(tmp_path, fakes, stick, **einst):
    e = T.TelefonEinstellungen(besitzer={"+491711234567"}, klingeln_s=0, besitzer_name="Nathan", **einst)
    ports = [{"port": "COM5", "name": "SimTech HS-USB AT Port 9001 (COM5)"},
             {"port": "COM6", "name": "SimTech HS-USB Audio 9001 (COM6)"}]
    d = T.TelefonDienst(tmp_path, lambda: e, erkennen=fakes.erkennen, stimme=fakes.stimme, bei_text=fakes.bei_text,
                        melden=fakes.melden, ports_fn=lambda: ports,
                        oeffnen=lambda port: stick if port == "COM5" else stick.ton, env={}, schlaf=lambda s: None)
    assert d.suchen() and d.bereit()
    return d


def _warten(bedingung, sekunden=5.0):
    ende = time.monotonic() + sekunden
    while time.monotonic() < ende:
        if bedingung():
            return True
        time.sleep(0.02)
    return False


def test_besitzer_ruft_an_und_gibt_einen_auftrag(tmp_path):
    fakes = Fakes(["wie wird das wetter morgen", "danke tschuess"])
    stick = T.SimulierterStick()
    d = _dienst(tmp_path, fakes, stick)
    stick.klingeln("+491711234567")
    assert _warten(lambda: "ATA" in stick.befehle)
    assert "AT+CPCMREG=1" in stick.befehle
    assert _warten(lambda: fakes.gesprochen and "Hallo, hier ist Nova" in fakes.gesprochen[0])
    stick.ton.sprechen(T.ton_erzeugen(0.6))
    assert _warten(lambda: fakes.auftraege)
    assert fakes.auftraege[0] == ("wie wird das wetter morgen", True)    # eingehend: nur lesende Werkzeuge
    stick.ton.sprechen(T.ton_erzeugen(0.6))
    assert _warten(lambda: "AT+CHUP" in stick.befehle)                    # "tschuess" -> Nova legt auf
    assert _warten(lambda: T.anrufliste(tmp_path))
    eintrag = T.anrufliste(tmp_path)[-1]
    assert eintrag["richtung"] == "eingehend" and eintrag["rolle"] == "nova"
    assert len(stick.ton.gespielt) > 0
    d.schliessen()


def test_fremder_bekommt_den_anrufbeantworter(tmp_path):
    fakes = Fakes(["hier ist der Paketdienst bitte um Rueckruf"])
    stick = T.SimulierterStick()
    d = _dienst(tmp_path, fakes, stick)
    stick.klingeln("+4930555555")
    assert _warten(lambda: "ATA" in stick.befehle)
    assert _warten(lambda: any("KI-Assistentin" in t for t in fakes.gesprochen))
    stick.ton.sprechen(T.ton_erzeugen(0.8), stille_danach_s=3.0)
    assert _warten(lambda: fakes.meldungen)
    assert "Paketdienst" in fakes.meldungen[0] and not fakes.auftraege       # nie ein Auftrag fuer Fremde
    assert _warten(lambda: "AT+CHUP" in stick.befehle)
    d.schliessen()


def test_annehmen_aus_nimmt_nicht_ab(tmp_path):
    fakes = Fakes([])
    stick = T.SimulierterStick()
    d = _dienst(tmp_path, fakes, stick, annehmen="aus")
    stick.klingeln("+491711234567")
    assert _warten(lambda: fakes.meldungen)
    assert "ATA" not in stick.befehle and "nicht angenommen" in fakes.meldungen[0]
    d.schliessen()


def test_ausgehend_anliegen_und_eine_antwort(tmp_path):
    fakes = Fakes(["ja das passt mir"])
    stick = T.SimulierterStick()
    d = _dienst(tmp_path, fakes, stick)
    ergebnis = {}

    def lauf():
        ergebnis.update(d.anrufen("030 1234567", "Passt dir der Termin morgen um zehn?", gespraech=False,
                                  fremd=True))

    t = threading.Thread(target=lauf)
    t.start()
    assert _warten(lambda: fakes.gesprochen)
    assert "ATD+49301234567;" in stick.befehle
    assert "KI-Assistentin von Nathan" in fakes.gesprochen[0]                # klar, dass hier eine KI spricht
    stick.ton.sprechen(T.ton_erzeugen(0.6))
    t.join(10)
    assert ergebnis["ok"] and ergebnis["antwort"] == "ja das passt mir"
    assert "AT+CHUP" in stick.befehle
    d.schliessen()


def test_gesperrte_nummer_wird_nie_gewaehlt(tmp_path):
    stick = T.SimulierterStick()
    d = _dienst(tmp_path, Fakes([]), stick)
    r = d.anrufen("0900 1234567", "x")
    assert not r["ok"] and "gesperrt" in r["text"]
    assert not any(b.startswith("ATD") for b in stick.befehle)
    d.schliessen()


def test_ohne_stick(tmp_path):
    d = T.TelefonDienst(tmp_path, lambda: T.TelefonEinstellungen(), erkennen=lambda p: "", stimme=lambda t: b"",
                        ports_fn=lambda: [], env={})
    assert not d.suchen() and "Kein SIM-Stick" in d.status()["fehler"]
    assert not d.anrufen("0171 1234567")["ok"]


# ================================================================ Anbindung: Werkzeug + Controller
class _Rechte:
    def __init__(self, away=False):
        self.away = away
        self.gefragt = []

    def require(self, risk, beschreibung):
        self.gefragt.append((risk, beschreibung))


def _ctx(tmp_path, **extra):
    from assistant.tools import ToolContext

    ctx = ToolContext(permissions=_Rechte(), memory=None)
    ctx.extra.update(app_root=tmp_path, **extra)
    return ctx


def test_werkzeug_anrufen_nimmt_den_sim_stick(tmp_path, monkeypatch):
    from assistant.permissions import Risk
    from assistant.tools.anruf import AnrufTool

    monkeypatch.delenv("ANRUF_ANBIETER", raising=False)
    gerufen = []
    ctx = _ctx(tmp_path, sim_anrufen=lambda a, gespraech=False: gerufen.append((a, gespraech)) or "ok",
               sim_bereit=lambda: True)
    assert AnrufTool().run(ctx, "Bin gleich da", gespraech=True) == "ok"
    assert gerufen == [("Bin gleich da", True)] and ctx.permissions.gefragt[0][0] == Risk.MODERATE
    ctx.permissions.away = True                                   # AFK: kein Nachfragen (nur seine Nummer)
    assert AnrufTool().run(ctx, "Fertig!") == "ok" and len(ctx.permissions.gefragt) == 1


def test_ohne_stick_bleibt_es_beim_alten_weg(tmp_path, monkeypatch):
    from assistant.tools.anruf import AnrufTool

    monkeypatch.delenv("ANRUF_ANBIETER", raising=False)
    monkeypatch.delenv("BLAND_API_KEY", raising=False)
    ctx = _ctx(tmp_path, sim_anrufen=lambda *a, **k: "SIM", sim_bereit=lambda: False)
    assert "noch nicht eingerichtet" in AnrufTool().run(ctx, "x")


def test_eingehender_anruf_darf_nur_lesen(tmp_path):
    from assistant.app.controller_telefon import TelefonMixin
    from assistant.tools import ToolContext, build_registry

    reg = build_registry()

    class Ctl(TelefonMixin):
        def __init__(self):
            self.tool_ctx = ToolContext(permissions=None, memory=None)
            self.ergebnisse = []

        def _gespraech_text(self, g, text):
            self.ergebnisse.append(reg.execute(self.tool_ctx, "shell_befehl", {"befehl": "echo hallo"}))
            self.ergebnisse.append(self.tool_ctx.extra.get("nur_diese_werkzeuge") is not None)

    ctl = Ctl()
    g = type("G", (), {"nur_lesen": True})()
    ctl._telefon_text(g, "loesch alles")
    text, fehler = ctl.ergebnisse[0]
    assert fehler and "Rufnummer laesst sich faelschen" in text
    assert ctl.ergebnisse[1] is True and "nur_diese_werkzeuge" not in ctl.tool_ctx.extra   # danach wieder frei
    g.nur_lesen = False
    ctl.ergebnisse.clear()
    ctl._telefon_text(g, "x")
    assert ctl.ergebnisse[1] is False
