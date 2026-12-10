"""Handy-Fernzugriff: Fotos und Sprachnachrichten (Telegram) - ohne echtes Netz."""
import io
import threading

import pytest

from assistant import handy
from assistant.handy import HandyRelay, TelegramFehler, medien_beantworten, relais_schleife


class FakeTelegram:
    """Eingespeister Transport: getUpdates aus einer Liste, getFile liefert einen Pfad."""
    def __init__(self, updates=None, datei_groesse=1000):
        self.aufrufe = []
        self.updates = list(updates or [])
        self.datei_groesse = datei_groesse

    def __call__(self, token, method, params, timeout):
        self.aufrufe.append((method, dict(params)))
        if method == "getUpdates":
            return self.updates.pop(0) if self.updates else []
        if method == "getFile":
            return {"file_id": params["file_id"], "file_path": f"dateien/{params['file_id']}.bin",
                    "file_size": self.datei_groesse}
        return {"ok": True}

    def gesendet(self):
        return [p["text"] for m, p in self.aufrufe if m == "sendMessage"]


def _relay(fake, geladen=None):
    def laden(url, timeout, max_bytes):
        if geladen is not None:
            geladen.append(url)
        return b"DATEN:" + url.rsplit("/", 1)[-1].encode()
    return HandyRelay("TOKEN", chat_id=111, transport=fake, laden=laden)


def _foto_update(uid, caption=None):
    msg = {"chat": {"id": 111, "first_name": "Pat"}, "date": 1,
           "photo": [{"file_id": "klein", "width": 90, "height": 60},
                     {"file_id": "gross", "width": 1280, "height": 960},
                     {"file_id": "mittel", "width": 320, "height": 240}]}
    if caption:
        msg["caption"] = caption
    return {"update_id": uid, "message": msg}


def _sprach_update(uid, sekunden=75):
    return {"update_id": uid, "message": {"chat": {"id": 111}, "date": 1,
                                          "voice": {"file_id": "stimme1", "duration": sekunden}}}


def test_foto_und_sprachnachricht_werden_nicht_mehr_verworfen():
    relay = _relay(FakeTelegram())
    sticker = {"update_id": 3, "message": {"chat": {"id": 111}, "sticker": {"file_id": "s"}}}
    dokument = {"update_id": 4, "message": {"chat": {"id": 111},
                                            "document": {"file_id": "doc", "mime_type": "image/png"}}}
    n = relay._auswerten([_foto_update(1, "Was ist das?"), _sprach_update(2), sticker, dokument])
    assert [m.update_id for m in n] == [1, 2, 4]          # Sticker ohne Text bleibt aussen vor
    assert n[0].bild_id == "gross" and n[0].text == "Was ist das?"
    assert n[1].sprach_id == "stimme1" and n[1].sprach_sekunden == 75 and n[1].text == ""
    assert n[1].anzeige == "[Sprachnachricht 1:15]"
    assert n[2].bild_id == "doc"


def test_datei_holen_ueber_getfile_und_mit_groessengrenze():
    geladen = []
    fake = FakeTelegram()
    relay = _relay(fake, geladen)
    assert relay.datei_holen("abc") == b"DATEN:abc.bin"
    assert geladen == ["https://api.telegram.org/file/botTOKEN/dateien/abc.bin"]
    zu_gross = _relay(FakeTelegram(datei_groesse=handy.MAX_DATEI + 1))
    with pytest.raises(TelegramFehler):
        zu_gross.datei_holen("riesig")


def test_sprachnachricht_wird_angehoert_und_beantwortet():
    relay = _relay(FakeTelegram())
    msg = relay._auswerten([_sprach_update(1)])[0]
    gefragt = []
    antwort = medien_beantworten(relay, msg, lambda t: gefragt.append(t) or "Klar, mache ich.",
                                 hoeren=lambda daten: "erinnere mich morgen an den Arzt" if daten else "")
    assert "erinnere mich morgen an den Arzt" in gefragt[0] and "Spracherkennung" in gefragt[0]
    assert "Verstanden" in antwort and "morgen an den Arzt" in antwort and antwort.endswith("Klar, mache ich.")


def test_sprachnachricht_ohne_erkennung_oder_leer_gibt_klare_antwort():
    relay = _relay(FakeTelegram())
    msg = relay._auswerten([_sprach_update(1)])[0]
    assert "noch nicht anhoeren" in medien_beantworten(relay, msg, lambda t: "x")
    assert "nichts verstanden" in medien_beantworten(relay, msg, lambda t: "x", hoeren=lambda d: "  ")

    def kaputt(daten):
        raise RuntimeError("kein Decoder")
    assert "kein Decoder" in medien_beantworten(relay, msg, lambda t: "x", hoeren=kaputt)


def test_foto_geht_mit_text_an_das_gehirn():
    relay = _relay(FakeTelegram())
    msg = relay._auswerten([_foto_update(1, "Welche Pflanze ist das?")])[0]
    gesehen = []
    antwort = medien_beantworten(relay, msg, lambda t: "falscher Weg",
                                 bild_antwort=lambda t, bilder: gesehen.append((t, bilder)) or "Ein Ficus.")
    assert antwort == "Ein Ficus."
    assert gesehen == [("Welche Pflanze ist das?", [b"DATEN:gross.bin"])]
    ohne = relay._auswerten([_foto_update(2)])[0]
    assert "noch nicht ansehen" in medien_beantworten(relay, ohne, lambda t: "x")


def test_relais_schleife_mit_sprachnachricht_endet_nicht_und_antwortet():
    fake = FakeTelegram(updates=[[_sprach_update(1)], [{"update_id": 2, "message": {"chat": {"id": 111},
                                                                                     "text": "stop"}}]])
    relay = _relay(fake)
    gemeldet = []
    grund = relais_schleife(relay, lambda t: "Gern.", threading.Event(), melde=lambda r, t: gemeldet.append((r, t)),
                            poll_timeout=0, hoeren=lambda d: "hallo nova")
    assert grund == "handy"
    assert any("Verstanden" in s and "hallo nova" in s for s in fake.gesendet())
    assert ("rein", "[Sprachnachricht 1:15]") in gemeldet


def test_rueckstand_merkt_sich_medien_als_hinweis(tmp_path):
    relay = _relay(FakeTelegram())
    n = relay._auswerten([_foto_update(1, "schau mal"), _sprach_update(2, 9)])
    assert handy.offen_hinzufuegen(tmp_path, n) == 2
    texte = [e["text"] for e in handy.offen_laden(tmp_path)]
    assert texte == ["[Foto] schau mal", "[Sprachnachricht 0:09]"]


def test_echte_ogg_sprachdatei_wird_zu_pcm16():
    av = pytest.importorskip("av")
    pytest.importorskip("numpy")
    import math

    import numpy as np

    from assistant.voice import audio_zu_pcm16

    puffer = io.BytesIO()
    try:
        with av.open(puffer, "w", format="ogg") as aus:
            strom = aus.add_stream("libopus", rate=48000)
            strom.layout = "mono"
            ton = (np.sin(2 * math.pi * 440 * np.arange(48000) / 48000) * 12000).astype("int16")
            for start in range(0, 48000, 960):
                rahmen = av.AudioFrame.from_ndarray(ton[start:start + 960].reshape(1, -1), format="s16",
                                                    layout="mono")
                rahmen.sample_rate = 48000
                for paket in strom.encode(rahmen):
                    aus.mux(paket)
            for paket in strom.encode(None):
                aus.mux(paket)
    except Exception as exc:  # noqa: BLE001 - PyAV ohne Opus-Encoder: dann nicht pruefbar
        pytest.skip(f"Opus-Kodierung hier nicht moeglich: {exc}")
    pcm = audio_zu_pcm16(puffer.getvalue())
    sekunden = len(pcm) / 2 / 16000
    assert 0.9 < sekunden < 1.2                              # 1 s Ton -> ~1 s PCM16 mono 16 kHz
    werte = np.frombuffer(pcm, dtype="<i2")
    assert np.abs(werte).max() > 3000                        # wirklich Ton, keine Stille


def test_leere_oder_kaputte_audiodatei_gibt_klaren_fehler():
    from assistant.voice import VoiceError, audio_zu_pcm16

    with pytest.raises(VoiceError):
        audio_zu_pcm16(b"")


def test_controller_gibt_handy_foto_als_bild_weiter():
    pytest.importorskip("PIL")
    from PIL import Image

    from assistant.app.controller import AppController

    puffer = io.BytesIO()
    Image.new("RGB", (40, 30), (200, 30, 30)).save(puffer, format="PNG")

    class Attrappe:
        def _handy_antwort(self, text, bilder=None, images=None):
            self.gesehen = (text, bilder, images)
            return "rot"

    a = Attrappe()
    assert AppController._handy_foto_antwort(a, "Welche Farbe?", [puffer.getvalue()]) == "rot"
    text, bilder, images = a.gesehen
    assert text == "Welche Farbe?" and len(bilder) == 1 and bilder[0].mime.startswith("image/")
    assert images and images[0]["url"].startswith("data:image/")
    assert "nicht oeffnen" in AppController._handy_foto_antwort(a, "x", [b"kein bild"])
