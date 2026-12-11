"""Anrufe (Vonage) mit Novas eigener Stimme: der Rueckkanal erzeugt WAV und Vonage holt sie per 'stream'.
Ohne Netz (nur 127.0.0.1), ohne Mikrofon/Lautsprecher, ohne echten Stimm-Motor."""
import urllib.error
import urllib.request
from types import SimpleNamespace

import pytest

from assistant import anruf_gespraech as G
from assistant import anruf_vonage as V
from assistant import nova_stimme as N

BASIS = "https://t.trycloudflare.com"


def _wav(sekunden=0.1, rate=16000):
    return N.wav_bauen(b"\x01\x00" * int(rate * sekunden), rate)


class Stimme:
    def __init__(self, fehler=None):
        self.texte = []
        self.fehler = fehler

    def __call__(self, text):
        self.texte.append(text)
        if self.fehler:
            raise self.fehler
        return _wav()


def _holen(kanal, url):
    pfad = url[len(BASIS):]
    with urllib.request.urlopen(f"http://127.0.0.1:{kanal.port}{pfad}", timeout=5) as r:
        return r.headers.get("Content-Type"), r.read()


@pytest.fixture
def kanal():
    k = V.Rueckkanal("Soll ich loeschen?", oeffentlich=BASIS, stimme=Stimme())
    k.starten()
    yield k
    k.stoppen()


# ---------------------------------------------------------------- welche Stimme?
def test_anruf_stimme_nur_wenn_nova_eingestellt_und_bereit(monkeypatch):
    monkeypatch.setattr(N, "bereit", lambda name="", art=None: True)
    assert V.anruf_stimme(SimpleNamespace(stimme="frei")) is None
    assert V.anruf_stimme(None) is None
    monkeypatch.setattr(N, "bereit", lambda name="", art=None: False)
    assert V.anruf_stimme(SimpleNamespace(stimme="nova", stimme_name="", stimme_tempo=1.0)) is None


def test_anruf_stimme_spricht_mit_16_khz(monkeypatch):
    aufrufe = []
    monkeypatch.setattr(N, "bereit", lambda name="", art=None: True)
    monkeypatch.setattr(N, "sprechen_wav", lambda text, name="", tempo=1.0, rate=None, art=None: (
        aufrufe.append((text, name, tempo, rate, art)), b"WAV")[1])
    f = V.anruf_stimme(SimpleNamespace(stimme="eigene", stimme_name="Thorsten", stimme_tempo=1.25))
    assert f("Hallo") == b"WAV"
    assert aufrufe == [("Hallo", "thorsten", 1.25, V.TON_RATE, "eigen")]
    assert V.anruf_stimme(SimpleNamespace(stimme="lokal", stimme_name="", stimme_tempo="kaputt")) is not None


# ---------------------------------------------------------------- Sprech-Anweisungen
def test_ohne_eigene_stimme_bleibt_alles_wie_bisher():
    k = V.Rueckkanal("x", oeffentlich=BASIS)
    assert k.sprich("Hallo", barge_in=True) == V._sprich("Hallo", barge_in=True)
    assert G.warte_ncco(k) == [V._sprich(G.MOMENT), {
        "action": "talk", "language": "de-DE", "loop": 0, "text": f'<speak><break time="9s"/>{G.NOCH_DA}</speak>'}]
    assert G.warte_ncco() == G.warte_ncco(k)


def test_cloud_kanal_nutzt_ansagestimme():
    """Ueber Novas Cloud-Server (kein eigener Webserver hier) gibt es keine Tonstuecke - also Ansagestimme."""
    stimme = Stimme()
    k = V.Rueckkanal("x", oeffentlich=BASIS, stimme=stimme)
    assert not k.eigene_stimme()
    assert k.sprich("Hallo")["action"] == "talk" and stimme.texte == []


def test_eigene_stimme_als_stream(kanal):
    aktion = kanal.sprich("Hallo, hier ist Nova.", barge_in=True)
    assert aktion["action"] == "stream" and aktion["bargeIn"] is True and aktion["loop"] == 1
    url = aktion["streamUrl"][0]
    assert url.startswith(BASIS + kanal.pfad("ton/")) and url.endswith(".wav")
    art, daten = _holen(kanal, url)
    assert art == "audio/wav" and N.wav_lesen(daten)[1] == 16000
    # derselbe Satz wird nur einmal erzeugt
    assert kanal.sprich("Hallo, hier ist Nova.")["streamUrl"] == [url]
    assert kanal.stimme.texte == ["Hallo, hier ist Nova."]


def test_fremde_tonpfade_gibt_es_nicht(kanal):
    kanal.sprich("Geheim")
    for pfad in ("/vonage/falsch/ton/abc.wav", kanal.pfad("ton/gibtsnicht.wav"), kanal.pfad("antwort"), "/"):
        with pytest.raises(urllib.error.HTTPError) as fehler:
            urllib.request.urlopen(f"http://127.0.0.1:{kanal.port}{pfad}", timeout=5)
        assert fehler.value.code == 404


def test_kaputte_stimme_faellt_auf_ansage_zurueck():
    stimme = Stimme(fehler=N.MotorFehler("Motor startet nicht"))
    k = V.Rueckkanal("x", oeffentlich=BASIS, stimme=stimme)
    k.starten()
    try:
        assert k.sprich("Eins") == V._sprich("Eins")
        assert k.sprich("Zwei") == V._sprich("Zwei")
        assert stimme.texte == ["Eins"]          # nach der ersten Panne nicht bei jedem Satz neu warten
    finally:
        k.stoppen()


def test_warten_mit_pause_und_endlosschleife(kanal):
    moment, noch_da = G.warte_ncco(kanal)
    assert moment["action"] == "stream" and noch_da["action"] == "stream" and noch_da["loop"] == 0
    _art, daten = _holen(kanal, noch_da["streamUrl"][0])
    pcm, rate = N.wav_lesen(daten)
    assert len(pcm) / 2 / rate == pytest.approx(9.1, abs=0.01)     # 9 s Stille + 0,1 s Sprache
    assert pcm[:2] == b"\x00\x00" and pcm[-2:] == b"\x01\x00"


def test_alte_toene_werden_aufgeraeumt(kanal):
    erste = kanal.sprich("Satz 0")["streamUrl"][0]
    for i in range(1, V._TON_MAX + 5):
        kanal.sprich(f"Satz {i}")
    assert len(kanal._toene) == V._TON_MAX
    assert kanal.ton(erste[len(BASIS):]) is None
    assert ("Satz 0", 0.0) not in kanal._ton_namen


def test_antwort_mit_eigener_stimme(kanal):
    ncco = kanal.antwort_ncco({"speech": {"results": [{"text": "ja"}]}})
    assert ncco[0]["action"] == "stream" and kanal.stimme.texte == [V.DANKE]


def test_ncco_bauen_mit_eigener_stimme(kanal):
    ncco = V.ncco_bauen("Soll ich loeschen?", "Nova", kanal.url("antwort"), sprich=kanal.sprich)
    assert [a["action"] for a in ncco] == ["stream", "input"]
    assert ncco[0]["bargeIn"] is True and "Soll ich loeschen?" in kanal.stimme.texte[0]
    ansage = V.ncco_bauen("Fertig.", "Nova", sprich=kanal.sprich)
    assert [a["action"] for a in ansage] == ["stream"]


def test_vorsprechen_erzeugt_feste_saetze_im_hintergrund(kanal):
    kanal.vorsprechen(G.FESTE_SAETZE)
    import time

    ende = time.time() + 5
    while len(kanal._toene) < len(G.FESTE_SAETZE) and time.time() < ende:
        time.sleep(0.01)
    assert len(kanal._toene) == len(G.FESTE_SAETZE)
    vorher = list(kanal.stimme.texte)
    G.warte_ncco(kanal)                             # schon fertig -> nichts neu erzeugen
    assert kanal.stimme.texte == vorher


# ---------------------------------------------------------------- Gespraech
class FakeVonage:
    def __init__(self):
        self.anrufe = []
        self.uebergaben = []

    def anrufen(self, nummer, ncco, minuten, event_url):
        self.anrufe.append(ncco)
        return "call-1"

    def uebergeben(self, call_id, ncco):
        self.uebergaben.append(ncco)


def test_gespraech_mit_eigener_stimme(monkeypatch):
    def oeffnen(frage, root=None, fabrik=None):
        k = fabrik(frage, oeffentlich=BASIS)
        k.starten()
        return k

    monkeypatch.setattr(V, "rueckkanal_oeffnen", oeffnen)
    vonage = FakeVonage()
    stimme = Stimme()
    g = G.starten(vonage, "4917612345678", "Wie geht's?", "Nova", 10, lambda *_a: None, stimme=stimme)
    try:
        assert [a["action"] for a in vonage.anrufe[0]] == ["stream", "input"]
        g.sagen("Erledigt, die Datei liegt auf dem Desktop.")
        assert vonage.uebergaben[0][0]["action"] == "stream"
        assert "Erledigt, die Datei liegt auf dem Desktop." in stimme.texte
    finally:
        g.stoppen()


def test_gespraech_ohne_stimme_wie_bisher(monkeypatch):
    def oeffnen(frage, root=None, fabrik=None):
        k = fabrik(frage, oeffentlich=BASIS)
        k.starten()
        return k

    monkeypatch.setattr(V, "rueckkanal_oeffnen", oeffnen)
    vonage = FakeVonage()
    g = G.starten(vonage, "4917612345678", "Wie geht's?", "Nova", 10, lambda *_a: None)
    try:
        assert [a["action"] for a in vonage.anrufe[0]] == ["talk", "input"]
    finally:
        g.stoppen()
