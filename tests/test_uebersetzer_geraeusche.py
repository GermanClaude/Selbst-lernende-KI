"""Live-Uebersetzer, Owner 17.12.2026: "teilweise versteht er einfach nur irgendeine Scheisse - auch Geraeusche haelt
er fuer Worte". Geprueft: der Sprach-Waechter laesst Geraeusche gar nicht erst zur Erkennung, Vosk verwirft unsichere
Saetze, Whisper hoert fertige Saetze genau nach (und wirft Kauderwelsch raus), das Fenster raeumt weggefallene
Zeilen. Alles mit Fakes - kein Ton, kein Mikrofon, kein Netz, keine Grafikkarte."""
from __future__ import annotations

import json
import time
from types import SimpleNamespace

import pytest

from assistant import live_uebersetzer as L
from tests.test_live_uebersetzer import LAUT, STILL, FakeErkenner, FakeGehirn, _config, fake_quelle, laufen, warte_auf

GERAEUSCH = (3000).to_bytes(2, "little", signed=True) * 800    # laut, aber niemand spricht (Tastatur, Schuesse ...)


class FakeWaechter:
    """Wie Silero: Pegel 10000 = jemand spricht, alles andere (auch das laute 'Geraeusch') = keine Sprache."""

    def __call__(self, pcm):
        return 0.95 if L.pegel(pcm) > 8000 else 0.05


class MitschreibErkenner(FakeErkenner):
    """FakeErkenner, der festhaelt, was er bekommt - und ein pruefen-Schalter wie VoskStrom."""

    def __init__(self, woerter, ende_bei=()):
        super().__init__(woerter, ende_bei)
        self.bekommen: list[bytes] = []
        self.pruefen = True

    def feed(self, pcm):
        self.bekommen.append(pcm)
        return super().feed(pcm)


# ------------------------------------------------------------------------------------------------ Sprach-Waechter
def test_geraeusch_wird_ohne_waechter_zu_woertern_mit_waechter_kommt_es_gar_nicht_an():
    bloecke = [STILL] * 2 + [GERAEUSCH] * 12 + [STILL] * 8
    alt = laufen(L.StromSchneider(FakeErkenner("bla blub dings fasel".split())), bloecke)
    assert [e for e in alt if e[1] == "satz" and e[2]]                  # so war es: Geraeusch -> "Bla blub dings"
    erk = MitschreibErkenner("bla blub dings fasel".split())
    neu = laufen(L.StromSchneider(erk, waechter=FakeWaechter()), bloecke)
    assert neu == []                                                     # keine Zeile, kein Teilsatz, nichts
    assert all(set(b) == {0} for b in erk.bekommen)                      # der Erkenner hoerte nur Stille


def test_sprachbeginn_bekommt_den_vorlauf_und_der_satz_seinen_ton():
    erk = MitschreibErkenner("eins zwei drei".split())
    s = L.StromSchneider(erk, waechter=FakeWaechter())
    vorher = [(i % 7 + 1).to_bytes(2, "little", signed=True) * 800 for i in range(10)]   # leises Rauschen davor
    saetze = []
    for b in vorher + [LAUT] * 9 + [STILL] * 8:
        saetze += [e for e in s.block(b) if e[0] == "satz"]
    # beim Sprachbeginn: die 0,3 s davor (Wortanfang) + der erste Sprach-Block in einem Stueck
    erster = next(b for b in erk.bekommen if LAUT in b)
    assert erster == b"".join(vorher[-6:]) + LAUT
    assert len(saetze) == 1
    _art, text, _t_ende, grund = saetze[0]                               # bleibt ein normales 4er-Tupel
    assert (text, grund) == ("Eins zwei drei", "pause")
    # .ton am Ereignis: ab 0,3 s vor dem Sprechen bis zum Schnitt - alles, was Whisper zum Nachhoeren braucht
    assert LAUT * 9 in saetze[0].ton
    assert saetze[0].ton.startswith(b"".join(vorher[-6:]))


def test_pause_kommt_vom_sprechen_nicht_vom_pegel_auch_unter_dauerlaerm():
    # Musik/Spiel laeuft weiter, der Sprecher hoert auf: nach 0,3 s ohne Sprache wird geschnitten
    s = L.StromSchneider(FakeErkenner("eins zwei drei vier".split()), waechter=FakeWaechter())
    ev = laufen(s, [LAUT] * 12 + [GERAEUSCH] * 10)
    saetze = [e for e in ev if e[1] == "satz"]
    assert len(saetze) == 1 and saetze[0][2] == "Eins zwei drei vier" and saetze[0][4] == "pause"
    assert saetze[0][3] == pytest.approx(0.6)                            # Ende des Sprechens, nicht Ende des Laerms
    # ohne Waechter: der laute Hintergrund hielt den Schnitt auf (so war es)
    s = L.StromSchneider(FakeErkenner("eins zwei drei vier".split()))
    assert not [e for e in laufen(s, [LAUT] * 12 + [LAUT] * 10) if e[1] == "satz"]


class _OnnxSitzung:
    """Wie onnxruntime.InferenceSession des Silero-Modells - faster-whisper-Fassung (h/c) oder Original (state/sr)."""

    def __init__(self, art):
        self.art = art
        self.eingaben = []

    def get_inputs(self):
        namen = ["input", "h", "c"] if self.art == "hc" else ["input", "state", "sr"]
        return [SimpleNamespace(name=n) for n in namen]

    def run(self, _aus, feed):
        import numpy as np

        x = feed["input"]
        self.eingaben.append(x.copy())
        p = np.array([[min(1.0, float(np.abs(x[0, 64:]).mean()) * 10)]], dtype=np.float32)
        if self.art == "hc":
            return [p, feed["h"] + 1, feed["c"]]
        return [p, feed["state"] + 1]


@pytest.mark.parametrize("art", ["hc", "state"])
def test_sprachwaechter_rechnet_in_32_ms_fenstern_mit_kontext_ueber_die_bloecke(art):
    pytest.importorskip("numpy")
    sitzung = _OnnxSitzung(art)
    w = L.SprachWaechter(sitzung)
    assert w(STILL) == 0.0 and len(sitzung.eingaben) == 1               # 800 Samples: 1 Fenster, 288 bleiben liegen
    assert w(LAUT) > 0.5 and len(sitzung.eingaben) == 3                  # 288 + 800 = 1088: 2 weitere Fenster
    assert all(e.shape == (1, 576) for e in sitzung.eingaben)            # 64 Kontext + 512 neu
    # Kontext = die letzten 64 Samples des vorigen Fensters (nahtlos ueber die Block-Grenze)
    assert (sitzung.eingaben[2][0, :64] == sitzung.eingaben[1][0, -64:]).all()


def test_echter_silero_haelt_rauschen_klicks_und_brummen_nicht_fuer_sprache():
    np = pytest.importorskip("numpy")
    fabrik = L.sprach_waechter_fabrik()
    if fabrik is None or fabrik() is None:
        pytest.skip("Silero (faster-whisper/onnxruntime) hier nicht installiert")
    rng = np.random.default_rng(1)
    t = np.arange(16000 * 2) / 16000
    signale = {
        "rauschen": rng.standard_normal(32000) * 6000,
        "klicks": np.where(rng.random(32000) > 0.995, 20000.0, 0.0),
        "brummen": np.sin(2 * np.pi * 50 * t) * 12000,
    }
    for name, x in signale.items():
        w = fabrik()
        pcm = np.clip(x, -32768, 32767).astype(np.int16).tobytes()
        hoechst = max(w(pcm[i:i + 1600]) for i in range(0, len(pcm) - 1599, 1600))
        assert hoechst < L.VAD_AN, (name, hoechst)


# ------------------------------------------------------------------------------------------------ Vosk-Sicherheit
def _w(*paare):
    return [{"word": w, "conf": c} for w, c in paare]


def test_vosk_verwirft_unsichere_saetze_und_reine_laute():
    assert L.vosk_glaubwuerdig(_w(("hey", 1.0), ("guys", 0.95)))
    assert L.vosk_glaubwuerdig(_w(("grab", 0.9), ("the", 0.6), ("package", 0.75)))   # leise unter Musik: bleibt
    assert not L.vosk_glaubwuerdig(_w(("so", 0.42), ("yeah", 0.5)))                  # Kauderwelsch
    assert not L.vosk_glaubwuerdig(_w(("the", 0.6)))                                 # einzelnes unsicheres Wort
    assert L.vosk_glaubwuerdig(_w(("ja", 1.0)))
    assert not L.vosk_glaubwuerdig(_w(("ha", 1.0), ("ha", 1.0), ("hm", 1.0)))        # Lachen/Zoegern
    assert not L.vosk_glaubwuerdig([])
    for laut in ("Hm.", "Ha ha ha!", "\u00c4hm", "huh", "Mhm", "Oh?", "H\u00e4mme.", "pff"):
        assert L.nur_laute(laut), laut
    for satz in ("Oh nein", "ja", "Hamm", "um f\u00fcnf", "ach so"):
        assert not L.nur_laute(satz), satz


class _FakeVosk:
    """vosk-Modul: der Erkenner liefert nach 3 Bloecken einen fertigen Satz mit Sicherheit je Wort."""

    def __init__(self, woerter):
        self.woerter = woerter

    def SetLogLevel(self, _n):
        pass

    def Model(self, _pfad):
        return object()

    def KaldiRecognizer(self, _modell, _rate):
        woerter = self.woerter

        class Rec:
            n = 0
            words = False

            def SetWords(self, an):
                self.words = an

            def AcceptWaveform(self, _pcm):
                self.n += 1
                return self.n == 3

            def _json(self, feld):
                d = {feld: " ".join(w["word"] for w in woerter)}
                if self.words:
                    d["result"] = woerter
                return json.dumps(d)

            def Result(self):
                return self._json("text")

            def PartialResult(self):
                return json.dumps({"partial": woerter[0]["word"]})

            def FinalResult(self):
                return self._json("text")
        return Rec()


def test_voskstrom_gibt_unsichere_saetze_nicht_als_satz_aus(tmp_path):
    murks = L.VoskStrom(tmp_path / "m1", vosk_module=_FakeVosk(_w(("so", 0.4), ("yeah", 0.5))))
    assert murks.feed(STILL) == ("so", None) and murks.feed(STILL) == ("so", None)    # Teilsaetze
    assert murks.feed(STILL) == ("", "") and murks.verworfen        # dritter Block: Satz, aber verworfen
    gut = L.VoskStrom(tmp_path / "m2", vosk_module=_FakeVosk(_w(("hey", 1.0), ("guys", 0.9))))
    gut.feed(STILL), gut.feed(STILL)
    assert gut.feed(STILL) == ("", "hey guys") and not gut.verworfen
    # pruefen=False (Whisper hoert nach): Vosk gibt alles weiter, Whisper entscheidet
    alles = L.VoskStrom(tmp_path / "m3", vosk_module=_FakeVosk(_w(("so", 0.4), ("yeah", 0.5))), pruefen=False)
    alles.feed(STILL), alles.feed(STILL)
    assert alles.feed(STILL) == ("", "so yeah")


def test_verworfener_satz_nimmt_auch_den_teilsatz_mit():
    class Unsicher:
        verworfen = False

        def __init__(self):
            self.n = 0

        def feed(self, pcm):
            self.n += 1
            return ("" if self.verworfen else "bla blub", None)   # wie Vosk: Teilsatz bis zum Abschluss

        def fertig(self):
            self.verworfen = True
            return ""
    ev = laufen(L.StromSchneider(Unsicher()), [LAUT] * 3 + [STILL] * 7)
    # frueher: fertig() leer -> der Teilsatz "Bla blub" wurde trotzdem als Satz uebersetzt
    assert [e[1:3] for e in ev if e[1] == "satz"] == [("satz", "")]


# ------------------------------------------------------------------------------------------------ Whisper
def _seg(text, lp=-0.1, ns=0.0, cr=1.0):
    return SimpleNamespace(text=text, avg_logprob=lp, no_speech_prob=ns, compression_ratio=cr)


def test_whisper_text_wirft_raten_wiederholung_anmerkungen_und_abspann_raus():
    assert L.whisper_text([_seg(" Hey guys!"), _seg(" Can you cover me?")]) == "Hey guys! Can you cover me?"
    assert L.whisper_text([_seg("I'm not going to die.", lp=-1.2)]) == ""                # Kauderwelsch: raet nur
    assert L.whisper_text([_seg("Was ist das? " * 6, cr=2.9)]) == ""                      # Endlos-Wiederholung
    assert L.whisper_text([_seg("Danke.", ns=0.9)]) == ""                                  # keine Sprache
    assert L.whisper_text([_seg("[Musik]"), _seg("(lacht)"), _seg("\u266a \u266a")]) == ""
    assert L.whisper_text([_seg("Untertitelung des ZDF, 2020")]) == ""
    assert L.whisper_text([_seg("Ha ha ha. Oh?")]) == ""                                   # nur Laute
    assert L.whisper_text([_seg("*Applaus* Super gemacht!")]) == "Super gemacht!"
    assert L.whisper_text([_seg("Okay.", lp=-0.41)]) == "Okay."                            # kurzer echter Zuruf


def test_whisper_stueck_ohne_temperatur_wiederholungen(monkeypatch):
    pytest.importorskip("numpy")
    from assistant import whisper_motor

    aufrufe = []

    class Modell:
        def transcribe(self, audio, **kw):
            aufrufe.append(kw)
            return iter([_seg(" Hallo zusammen.", lp=-0.05), _seg(" hm", lp=-0.9)]), None
    monkeypatch.setattr(whisper_motor, "modell_holen", lambda einst: (Modell(), "cuda"))
    assert L.whisper_stueck(bytes(3200), "de", None, "vorher") == "Hallo zusammen."
    kw = aufrufe[0]
    assert kw["temperature"] == 0.0 and kw["beam_size"] == 1 and kw["vad_filter"] is True
    assert kw["language"] == "de"
    assert "initial_prompt" not in kw              # sonst schrieb Whisper bei Kauderwelsch den vorigen Satz nochmal hin


# ------------------------------------------------------------------------------------------------ Sitzung
def _zentrale(tmp_path, skript, *, nachhoeren=None, erkenner=None, log=None, woerter=None):
    log = [] if log is None else log
    cfg = _config("gemini")
    erzeugt = []

    def erk_fabrik(_sprache):
        def neu():
            e = erkenner() if erkenner else MitschreibErkenner(
                woerter or "eins zwei drei vier fuenf sechs sieben acht neun".split())
            erzeugt.append(e)
            return e
        return neu
    z = L.UebersetzerZentrale(lambda: cfg, root=tmp_path, quelle_fabrik=fake_quelle(skript),
                              fabrik=lambda c, s, r, x, client=None, provider_name=None: FakeGehirn(provider_name,
                                                                                                    0.02, log),
                              erkenner_fabrik=erk_fabrik, whisper_fabrik=lambda s: None, gesund_fn=lambda g: True,
                              waechter_fabrik=lambda: FakeWaechter(),
                              nachhoer_fabrik=(lambda s: nachhoeren) if nachhoeren else None)
    return z, erzeugt


def test_whisper_hoert_nach_bessert_den_satz_und_wirft_kauderwelsch_raus(tmp_path):
    gehoert = []
    antworten = ["Eins, zwei, drei!", ""]                   # 2. "Satz" war nur Kauderwelsch

    def nachhoeren(pcm, vorher=""):
        gehoert.append((len(pcm), vorher, LAUT in pcm))
        return antworten.pop(0) if antworten else "Rest"
    skript = [STILL] * 4 + [LAUT] * 9 + [STILL] * 10 + [LAUT] * 9 + [STILL] * 14
    z, erzeugt = _zentrale(tmp_path, skript, nachhoeren=nachhoeren)
    r = z.starten("system", "de", "en")
    assert r["ok"] and r["nachhoeren"] is True
    st = warte_auf(z, lambda s: s.get("verworfen") == 1 and any(x["fertig"] for x in s["zeilen"]))
    z.stoppen()
    assert erzeugt and erzeugt[0].pruefen is False           # Vosk sortiert nicht selbst aus - Whisper entscheidet
    zeilen = st["zeilen"]
    assert [x["original"] for x in zeilen] == ["Eins, zwei, drei!"]
    assert zeilen[0]["nachgehoert"] and not zeilen[0]["pruefung"]
    # gleicher Satz (nur Satzzeichen anders): die Vorab-Uebersetzung waehrend des Sprechens gilt weiter
    assert zeilen[0]["uebersetzung"] == "EN<Eins zwei drei>" and zeilen[0]["vorab_genutzt"]
    assert len(st["weg"]) == 1 and st["weg"][0] != zeilen[0]["nr"]   # das Fenster raeumt die Kauderwelsch-Zeile
    assert gehoert[0][2] and gehoert[0][1] == "" and gehoert[1][1] == "Eins, zwei, drei!"   # Zusammenhang
    assert st["geraeuschfilter"] is True and st["nachhoeren"] is True and st["nachhoeren_ms"] is not None
    assert "Whisper h\u00f6rt jeden Satz genau nach" in L.status_text(dict(st, laeuft=True))


def test_gleicher_satz_nach_dem_nachhoeren_nimmt_die_vorab_uebersetzung(tmp_path):
    log = []
    skript = [STILL] * 4 + [LAUT] * 9 + [STILL] * 14
    z, _ = _zentrale(tmp_path, skript, nachhoeren=lambda pcm, vorher="": "Eins, zwei, drei.", log=log)
    assert z.starten("system", "de", "en")["ok"]
    st = warte_auf(z, lambda s: any(x["fertig"] for x in s["zeilen"]))
    z.stoppen()
    zeile = [x for x in st["zeilen"] if x["fertig"]][0]
    # Satzzeichen/Gross-Klein egal: die schon laufende Vorab-Uebersetzung von "Eins zwei drei" zaehlt
    assert zeile["vorab_genutzt"]
    assert sum(1 for _n, _s, p in log if p.endswith("UEBERSETZE:\nEins, zwei, drei.")) == 0


def test_zu_langsames_nachhoeren_schaltet_sich_fuer_die_sitzung_ab(tmp_path, monkeypatch):
    monkeypatch.setattr(L, "NACHHOER_MAX_S", 0.01)

    def langsam(pcm, vorher=""):
        time.sleep(0.05)
        return "Gut verstanden"
    skript = ([STILL] * 4 + [LAUT] * 4 + [STILL] * 8) * 4
    z, erzeugt = _zentrale(tmp_path, skript, nachhoeren=langsam, woerter=[f"w{i}" for i in range(20)])
    assert z.starten("system", "de", "en")["ok"]
    st = warte_auf(z, lambda s: not s["nachhoeren"] and sum(1 for x in s["zeilen"] if x["fertig"]) >= 4)
    z.stoppen()
    assert "zu langsam" in st["hinweis"]
    assert erzeugt[0].pruefen is True                          # ab jetzt sortiert Vosk selbst aus
    originale = [x["original"] for x in st["zeilen"] if x["fertig"]]
    assert originale[:3] == ["Gut verstanden"] * 3 and "Gut verstanden" not in originale[3:]


def test_kaputtes_nachhoeren_nimmt_den_live_text_und_gibt_auf(tmp_path):
    def kaputt(pcm, vorher=""):
        raise RuntimeError("CUDA out of memory")
    skript = ([STILL] * 4 + [LAUT] * 4 + [STILL] * 8) * 3
    z, _ = _zentrale(tmp_path, skript, nachhoeren=kaputt, woerter=[f"w{i}" for i in range(20)])
    assert z.starten("system", "de", "en")["ok"]
    st = warte_auf(z, lambda s: sum(1 for x in s["zeilen"] if x["fertig"]) >= 2)
    z.stoppen()
    assert [x["original"] for x in st["zeilen"] if x["fertig"]][:2] == ["W0", "W1"]   # nichts geht verloren
    assert st["nachhoeren"] is False and "ging nicht" in st["hinweis"]


def test_genau_aus_und_umschalten_startet_neu(tmp_path):
    gefragt = []

    def fabrik(sprache):
        gefragt.append(sprache)
        return lambda pcm, vorher="": "x"
    cfg = _config("gemini")
    z = L.UebersetzerZentrale(lambda: cfg, root=tmp_path, quelle_fabrik=fake_quelle([STILL] * 4),
                              fabrik=lambda *a, **k: FakeGehirn("gemini", 0.01, []),
                              erkenner_fabrik=lambda s: (lambda: FakeErkenner(["a"])), whisper_fabrik=lambda s: None,
                              gesund_fn=lambda g: True, waechter_fabrik=None, nachhoer_fabrik=fabrik)
    r = z.aktion({"aktion": "starten", "quelle": "system", "von": "en", "nach": "de", "genau": False})
    assert r["ok"] and r["nachhoeren"] is False and gefragt == []
    st = z.zustand()
    assert st["geraeuschfilter"] is False and st["letzte"]["genau"] is False
    alt = st["id"]
    r = z.aktion({"aktion": "einstellen", "genau": True})
    assert r["ok"] and r["nachhoeren"] is True and gefragt == ["en"]
    assert z.zustand()["id"] != alt                          # neu gestartet, mit Nachhoeren
    z.stoppen()


def test_nachhoeren_nur_mit_grafikkarte_und_nie_im_testlauf():
    fuer = L.whisper_nachhoer_fabrik(lambda: SimpleNamespace(voice=None))
    assert fuer("de") is None                                # im Testlauf nie das echte Modell laden


def test_waechter_fehler_faellt_auf_den_pegel_zurueck():
    class Kaputt:
        def __call__(self, pcm):
            raise RuntimeError("onnx weg")
    s = L.StromSchneider(FakeErkenner("eins zwei drei".split()), waechter=Kaputt())
    ev = laufen(s, [STILL] * 2 + [LAUT] * 9 + [STILL] * 8)
    assert not s.mit_waechter
    assert [e[2] for e in ev if e[1] == "satz"] == ["Eins zwei drei"]


def test_whisper_rueckfall_schneidet_mit_waechter_nur_sprache():
    s = L.StueckSchneider(immer=True, waechter=FakeWaechter())
    assert [e for e in laufen(s, [STILL] * 2 + [GERAEUSCH] * 30 + [STILL] * 8)] == []   # Geraeusch: kein Stueck
    ev = laufen(s, [LAUT] * 10 + [STILL] * 8)
    assert [e[1] for e in ev] == ["spricht", "stueck"]


def test_fenster_auf_laedt_whisper_fuers_nachhoeren_gleich_mit(tmp_path, monkeypatch):
    """Gemessen 17.12.2026: Whisper wurde erst bei "Start" geladen - die ersten Saetze warteten 2-4 s aufs Laden.
    Jetzt laedt das Oeffnen des Fensters (vorbereiten) es mit - aber nur, wenn Nachhoeren moeglich ist (Grafikkarte)
    und "Genau nachhoeren" an ist."""
    import time

    geladen = []

    def bauen(nachhoeren):
        cfg = _config("gemini")
        z = L.UebersetzerZentrale(lambda: cfg, root=tmp_path, quelle_fabrik=fake_quelle([STILL]),
                                  erkenner_fabrik=lambda s: (lambda: object()), whisper_fabrik=lambda s: None,
                                  waechter_fabrik=None, nachhoer_fabrik=nachhoeren)
        monkeypatch.setattr(z, "_whisper_vorladen", lambda: geladen.append(z))
        return z

    def warten(z, n):
        ende = time.monotonic() + 3
        while time.monotonic() < ende and len([x for x in geladen if x is z]) < n:
            time.sleep(0.01)
        time.sleep(0.05)
        return len([x for x in geladen if x is z])

    mit_gpu = bauen(lambda sprache: (lambda pcm, vorher="": "text"))
    assert mit_gpu.vorbereiten("en")["vosk"] is True and warten(mit_gpu, 1) == 1
    ohne_gpu = bauen(lambda sprache: None)                  # Fabrik sagt None = keine Grafikkarte
    ohne_gpu.vorbereiten("en")
    assert warten(ohne_gpu, 1) == 0
    aus = bauen(lambda sprache: (lambda pcm, vorher="": "text"))
    aus._letzte = {"genau": False}                          # "Genau nachhoeren" abgeschaltet
    aus.vorbereiten("en")
    assert warten(aus, 1) == 0
