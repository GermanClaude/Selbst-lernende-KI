"""Gehirne-Call: mehrere Gehirne reden reihum, hoeren sich (Verlauf im Prompt), der Mensch redet dazwischen,
stiller Modus zeigt nichts, Ausfall eines Gehirns sprengt den Call nicht. Alles ohne Netz (Skript-Gehirne)."""
from __future__ import annotations

import threading
import time
from types import SimpleNamespace

import pytest

from assistant import gehirne_call as G


class _Gehirn:
    def __init__(self, name, log, fehler=False, leer=False):
        self.name = name
        self.log = log
        self.fehler = fehler
        self.leer = leer
        self.usage = {"in": 1}

    def schnell_schreiben(self, system, prompt, on_text=None, max_tokens=1500):
        self.log.append((self.name, system, prompt))
        if self.fehler:
            raise RuntimeError("kaputt")
        if self.leer:
            return ""
        if "moderiert" in system:
            return f"**Fazit** von {self.name}: wir sind uns einig."
        text = f"{self.name}: Ich finde, wir sollten es so machen. - Punkt eins."
        if on_text:
            for teil in text.split(" "):
                on_text(teil + " ")
        return text


def _fabrik(log, fehler=(), leer=()):
    def bau(config, system, registry, ctx, client=None, provider_name=None):
        return _Gehirn(provider_name, log, fehler=provider_name in fehler, leer=provider_name in leer)
    return bau


def _config():
    return SimpleNamespace(active_provider="claude", voice=SimpleNamespace(stimme_name="", stimme_motor="eigen"))


def test_reihum_mit_verlauf_und_fazit(tmp_path):
    log = []
    call = G.GehirneCall(_config(), "Wie heisst das neue Projekt?", ["claude", "gemini", "deepseek"],
                         modus="still", runden=2, fabrik=_fabrik(log), ablage=tmp_path / "calls")
    call.starten(im_thread=False)
    reden = [b for b in call.beitraege if b.art == "rede"]
    assert [b.von for b in reden] == ["claude", "gemini", "deepseek"] * 2
    # jeder hoert die anderen: der zweite Sprecher bekommt den ersten Beitrag mit
    zweiter = [p for n, s, p in log if n == "gemini"][0]
    assert "Claude: Ich finde" in zweiter
    # bereinigt: kein Namens-Vorspann, kein Markdown-Strich
    assert not reden[0].text.lower().startswith("claude:")
    assert call.fazit.startswith("Fazit von claude") or "einig" in call.fazit
    assert call.beendet and not call.laeuft
    assert list((tmp_path / "calls").glob("*.json"))


def test_still_zeigt_nur_wer_spricht():
    call = G.GehirneCall(_config(), "x", ["claude", "gemini"], modus="still", runden=1, fabrik=_fabrik([]))
    call.starten(im_thread=False)
    z = call.zustand()
    reden = [b for b in z["beitraege"] if b["art"] == "rede"]
    assert reden and all(b["text"] == "" for b in reden)
    assert z["fazit"]          # das Ergebnis gibt es trotzdem


def test_ausfall_eines_gehirns_sprengt_den_call_nicht():
    call = G.GehirneCall(_config(), "x", ["claude", "gemini", "openai"], modus="still", runden=2,
                         fabrik=_fabrik([], fehler={"gemini"}))
    call.starten(im_thread=False)
    g = call.teilnehmer_von("gemini")
    assert g.fehler and not g.dabei
    assert any(b.art == "fehler" and "Gemini" in b.text for b in call.beitraege)
    # gemini spricht nur einmal (der Versuch), danach nicht mehr
    assert sum(1 for b in call.beitraege if b.von == "gemini") == 1
    assert sum(1 for b in call.beitraege if b.art == "rede" and b.von == "claude") == 2


def test_leere_antwort_zaehlt_als_ausfall():
    call = G.GehirneCall(_config(), "x", ["claude", "deepseek"], modus="still", runden=1,
                         fabrik=_fabrik([], leer={"deepseek"}))
    call.starten(im_thread=False)
    assert "keine Antwort" in call.teilnehmer_von("deepseek").fehler


def test_mensch_redet_dazwischen_und_angesprochener_zieht_vor():
    log = []
    gate = threading.Event()

    def bau(config, system, registry, ctx, client=None, provider_name=None):
        g = _Gehirn(provider_name, log)
        orig = g.schnell_schreiben

        def langsam(system, prompt, on_text=None, max_tokens=1500):
            if provider_name == "claude" and not gate.is_set():
                gate.wait(2)
            return orig(system, prompt, on_text, max_tokens)
        g.schnell_schreiben = langsam
        return g

    call = G.GehirneCall(_config(), "Urlaub", ["claude", "gemini", "deepseek"], modus="offen", runden=1,
                         fabrik=bau, ton=False)
    call.starten()
    call.mensch_sagt("DeepSeek, was meinst du zu Spanien?")
    gate.set()
    for _ in range(200):
        if any(b.art == "rede" for b in call.beitraege[2:]) and call.zustand_text == "wartet auf dich":
            break
        time.sleep(0.02)
    reihen = [b.von for b in call.beitraege if b.art in ("rede", "mensch")]
    # nach claude kommt die Frage des Menschen, dann zieht deepseek vor gemini
    i = reihen.index("mensch")
    assert reihen[i + 1] == "deepseek"
    ds_prompt = [p for n, s, p in log if n == "deepseek"][0]
    assert "Du: DeepSeek, was meinst du zu Spanien?" in ds_prompt
    # offen: nach den Runden wartet der Call auf den Menschen, statt zu enden
    assert call.laeuft and not call.beendet
    call.fazit_jetzt()
    call._thread.join(5)
    assert call.beendet and call.fazit


def test_offen_naechste_runde_nach_menschen():
    call = G.GehirneCall(_config(), "x", ["claude", "gemini"], modus="offen", runden=1, fabrik=_fabrik([]),
                         ton=False)
    call.starten()
    for _ in range(200):
        if call.zustand_text == "wartet auf dich":
            break
        time.sleep(0.02)
    vorher = sum(1 for b in call.beitraege if b.art == "rede")
    call.mensch_sagt("Gemini, und was ist mit dem Budget?")
    for _ in range(200):
        if sum(1 for b in call.beitraege if b.art == "rede") >= vorher + 2:
            break
        time.sleep(0.02)
    nach = [b for b in call.beitraege if b.art == "rede"][vorher:]
    assert nach[0].von == "gemini"
    call.auflegen()
    call._thread.join(5)
    assert call.beendet and not call.fazit      # Auflegen = ohne Fazit


def test_auflegen_per_sprache():
    call = G.GehirneCall(_config(), "x", ["claude", "gemini"], modus="offen", runden=1, fabrik=_fabrik([]),
                         ton=False)
    call.mensch_sagt("auflegen")
    call.starten(im_thread=False)
    assert call.beendet


def test_mit_ton_hoechstens_ein_beitrag_auf_vorrat():
    """Mit Ton wartet der Call aufs Vorlesen: ohne 'gehoert' entsteht nur der naechste Beitrag auf Vorrat."""
    jetzt = [0.0]
    call = G.GehirneCall(_config(), "x", ["claude", "gemini", "deepseek"], modus="offen", runden=2,
                         fabrik=_fabrik([]), ton=True, uhr=lambda: jetzt[0])
    call.starten()
    time.sleep(0.4)
    assert sum(1 for b in call.beitraege if b.art == "rede") == 2   # einer laeuft, einer wartet
    erste = [b.nr for b in call.beitraege if b.art == "rede"]
    call.gehoert(erste[0])
    time.sleep(0.4)
    assert sum(1 for b in call.beitraege if b.art == "rede") == 3
    call.ton_setzen(False)       # ohne Ton laeuft es durch
    for _ in range(200):
        if call.zustand_text == "wartet auf dich":
            break
        time.sleep(0.02)
    assert sum(1 for b in call.beitraege if b.art == "rede") == 6
    call.auflegen()
    call._thread.join(5)


def test_zustand_seit_liefert_nur_neues_und_laufende():
    call = G.GehirneCall(_config(), "x", ["claude", "gemini"], modus="still", runden=1, fabrik=_fabrik([]))
    call.starten(im_thread=False)
    alle = call.zustand()["beitraege"]
    letzte = alle[-1]["nr"]
    assert call.zustand(seit=letzte)["beitraege"] == []
    assert len(call.zustand(seit=letzte - 1)["beitraege"]) == 1


def test_bereinigen_gesprochene_sprache():
    t = G.bereinigen("Gemini: **Ja!** Hier:\n- erstens\n- zweitens\n```py\nx=1\n```", "Gemini")
    assert t.startswith("Ja!") and "*" not in t and "```" not in t and "- " not in t
    lang = "Satz. " * 400
    assert len(G.bereinigen(lang)) <= G.MAX_ZEICHEN_BEITRAG + 2


def test_angesprochen_erkennt_namen_und_schluessel():
    call = G.GehirneCall(_config(), "x", ["claude", "openai", "gemini"], fabrik=_fabrik([]))
    assert G.angesprochen("Und du, ChatGPT?", call.teilnehmer).gehirn == "openai"
    assert G.angesprochen("gemini sag mal", call.teilnehmer).gehirn == "gemini"
    assert G.angesprochen("Was meint ihr alle?", call.teilnehmer) is None
    # erstes genanntes zaehlt
    assert G.angesprochen("Claude und Gemini, ...", call.teilnehmer).gehirn == "claude"


def test_zentrale_braucht_zwei_gehirne_und_nur_einen_call():
    cfg = SimpleNamespace(active_provider="claude", anthropic_api_key="", deepseek_api_key="", gemini_api_key="",
                          openai_api_key="", voice=SimpleNamespace(stimme_name="", stimme_motor="eigen"))
    z = G.CallZentrale(lambda: cfg, fabrik=_fabrik([]))
    r = z.aktion({"aktion": "starten", "thema": "x"})
    assert not r["ok"] and "zwei Gehirne" in r["error"]
    r = z.aktion({"aktion": "starten", "thema": "x", "gehirne": ["claude", "gemini"], "modus": "offen",
                  "ton": False, "runden": 1})
    assert r["ok"]
    r2 = z.aktion({"aktion": "starten", "thema": "y", "gehirne": ["claude", "gemini"]})
    assert not r2["ok"] and "schon ein Call" in r2["error"]
    assert z.aktion({"aktion": "sagen", "text": "Hallo"})["ok"]
    assert z.aktion({"aktion": "auflegen"})["ok"]
    z.warten(timeout=5)
    assert z.aktuell.beendet
    assert not z.aktion({"aktion": "quatsch", "id": z.aktuell.id})["ok"]


def test_ton_wav_stimmlage_ueber_abspielrate():
    call = G.GehirneCall(_config(), "x", ["claude", "gemini"], modus="offen", runden=1, fabrik=_fabrik([]),
                         ton=False)
    call.mensch_sagt("auflegen")      # nichts reden lassen - wir legen Beitraege selbst an
    b = call._neu("gemini", "Gemini", "Hallo zusammen.", "rede")

    class Motor:
        STIMMEN = {"kerstin": {}}

        def stimm_name(self, n):
            return "kerstin"

        def motor_art(self, a):
            return "eigen"

        def bereit(self, n, a=None):
            return True

        def sprechen_wav(self, text, name, tempo, art=None):
            return b"WAV"

        def wav_lesen(self, roh):
            return b"\x00\x00" * 10, 22050

        def wav_bauen(self, pcm, rate):
            return f"rate={rate}".encode()

    wav = G.ton_wav(call, b.nr, motor=Motor())
    assert wav == f"rate={int(22050 * call.teilnehmer_von('gemini').ton)}".encode()
    assert G.ton_wav(call, 999, motor=Motor()) is None


def test_zuletzt_liest_gespeicherte_calls(tmp_path):
    call = G.GehirneCall(_config(), "Logo", ["claude", "gemini"], modus="still", runden=1, fabrik=_fabrik([]),
                         ablage=tmp_path / "data" / "gehirne_calls")
    call.starten(im_thread=False)
    z = G.zuletzt(tmp_path)
    assert z and z[0]["thema"] == "Logo" and z[0]["fazit"]


@pytest.mark.parametrize("modus", ["offen", "still", "quatsch"])
def test_modus_und_runden_grenzen(modus):
    call = G.GehirneCall(_config(), "", ["claude", "claude", "gemini"], modus=modus, runden=99, fabrik=_fabrik([]))
    assert call.modus in G.MODI
    assert call.runden == G.MAX_RUNDEN
    assert [t.gehirn for t in call.teilnehmer] == ["claude", "gemini"]   # keine Doppel
    assert call.thema == "Freies Brainstorming"


def test_ohne_fenster_wartet_der_call_nicht_aufs_vorlesen():
    jetzt = [0.0]
    call = G.GehirneCall(_config(), "x", ["claude", "gemini", "deepseek"], modus="offen", runden=1,
                         fabrik=_fabrik([]), ton=True, uhr=lambda: jetzt[0])
    call.starten()
    time.sleep(0.3)
    assert sum(1 for b in call.beitraege if b.art == "rede") == 2
    jetzt[0] = G.OHNE_FENSTER_S + 1          # das Fenster fragt nicht mehr nach
    for _ in range(200):
        if call.zustand_text == "wartet auf dich":
            break
        time.sleep(0.02)
    assert sum(1 for b in call.beitraege if b.art == "rede") == 3
    call.auflegen()
    call._thread.join(5)


# ---------------------------------------------------------------- Nachtrag 17.12.: Namen, Tagesordnung, Protokoll,
# ---------------------------------------------------------------- Dazwischenreden, satzweise Stimme

def test_eigene_namen_im_prompt_und_beim_ansprechen():
    log = []
    call = G.GehirneCall(_config(), "x", ["claude", "gemini", "deepseek"], modus="offen", runden=1,
                         fabrik=_fabrik(log), ton=False, namen={"gemini": "Lina", "claude": "Max!!"})
    assert [t.name for t in call.teilnehmer] == ["Max", "Lina", "DeepSeek"]
    assert call.teilnehmer_von("gemini").anbieter == "Gemini"
    call.starten()
    for _ in range(200):
        if call.zustand_text == "wartet auf dich":
            break
        time.sleep(0.02)
    sys_gemini = [s for n, s, p in log if n == "gemini"][0]
    assert "Du bist Lina (eigentlich Gemini" in sys_gemini and "Max" in sys_gemini
    vorher = len(call.beitraege)
    call.mensch_sagt("Lina, was denkst du?")
    for _ in range(200):
        if any(b.art == "rede" for b in call.beitraege[vorher:]):
            break
        time.sleep(0.02)
    assert [b.von for b in call.beitraege[vorher:] if b.art == "rede"][0] == "gemini"
    # umbenennen waehrend des Calls - doppelte Namen gehen nicht
    assert not call.umbenennen("deepseek", "lina")["ok"]
    assert call.umbenennen("deepseek", "Kai")["name"] == "Kai"
    assert any("heisst ab jetzt Kai" in b.text for b in call.beitraege)
    assert G.angesprochen("kai bitte", call.teilnehmer).gehirn == "deepseek"
    assert G.angesprochen("und DeepSeek?", call.teilnehmer).gehirn == "deepseek"    # Anbieter-Name geht auch
    call.auflegen()
    call._thread.join(5)


def test_tagesordnung_mit_protokoll_je_punkt():
    log = []

    def bau(config, system, registry, ctx, client=None, provider_name=None):
        g = _Gehirn(provider_name, log)
        orig = g.schnell_schreiben

        def antwort(system, prompt, on_text=None, max_tokens=1500):
            if "Protokoll eines Calls" in system:
                return ('{"ergebnis": "passt", "abmachungen": ["Logo wird blau"], "aufgaben": ["Claude: Entwurf"], '
                        '"offen": ["Budget?"]}')
            return orig(system, prompt, on_text, max_tokens)
        g.schnell_schreiben = antwort
        return g

    call = G.GehirneCall(_config(), "Projekt", ["claude", "gemini"], modus="still", runden=1, fabrik=bau,
                         punkte=["Logo", "  ", "Zeitplan"])
    assert call.punkte == ["Logo", "Zeitplan"]
    call.starten(im_thread=False)
    assert any("Punkt 1 von 2: Logo" in b.text for b in call.beitraege)
    assert any("Punkt 2 von 2: Zeitplan" in b.text for b in call.beitraege)
    sys_punkt = [s for n, s, p in log if "Tagesordnungspunkt 2 von 2: Zeitplan" in s]
    assert sys_punkt
    arten = [p["art"] for p in call.protokoll]
    assert arten.count("ergebnis") == 2 and "aufgabe" in arten and "offen" in arten
    assert sum(1 for p in call.protokoll if p["text"] == "Logo wird blau") == 1     # keine Doppel
    assert "Abmachung: Logo wird blau" in call.protokoll_text()
    assert "Protokoll:" in call.mitschrift() and call.fazit


def test_abmachungen_vom_menschen_und_von_den_gehirnen():
    def bau(config, system, registry, ctx, client=None, provider_name=None):
        g = _Gehirn(provider_name, [])
        g.schnell_schreiben = lambda s, p, on_text=None, max_tokens=0: (
            "Gute Idee. Abmachung: Wir starten am Montag. Dann sehen wir weiter.")
        return g

    call = G.GehirneCall(_config(), "x", ["claude", "gemini"], modus="offen", runden=1, fabrik=bau, ton=False)
    r = call.mensch_sagt("Halte fest: Budget hoechstens 500 Euro")
    assert r["festgehalten"]
    call.starten()
    for _ in range(200):
        if call.zustand_text == "wartet auf dich":
            break
        time.sleep(0.02)
    texte = [p["text"] for p in call.protokoll]
    assert "Budget hoechstens 500 Euro" in texte and "Wir starten am Montag" in texte
    assert [p["von"] for p in call.protokoll][:2] == ["Du", "Claude"]
    assert call.festhalten("Logo blau", art="aufgabe")["ok"]
    pid = call.protokoll[-1]["id"]
    assert call.protokoll_entfernen(pid)["ok"] and all(p["id"] != pid for p in call.protokoll)
    assert not call.festhalten("x")["ok"]
    call.auflegen()
    call._thread.join(5)


def test_dazwischenreden_bricht_sofort_ab_und_wartet_auf_die_worte():
    """'redet' (Stimme erkannt) bricht den laufenden Beitrag ab, ohne auf das Ende der Antwort zu warten."""
    gate = threading.Event()
    gestartet = threading.Event()
    log = []

    def bau(config, system, registry, ctx, client=None, provider_name=None):
        g = _Gehirn(provider_name, log)
        orig = g.schnell_schreiben

        def langsam(system, prompt, on_text=None, max_tokens=1500):
            if provider_name == "claude" and not gate.is_set():
                if on_text:
                    on_text("Also ich denke ")
                gestartet.set()
                gate.wait(5)            # ein langsames Gehirn
            return orig(system, prompt, on_text, max_tokens)
        g.schnell_schreiben = langsam
        return g

    call = G.GehirneCall(_config(), "x", ["claude", "gemini"], modus="offen", runden=1, fabrik=bau, ton=False)
    call.starten()
    assert gestartet.wait(3)
    t0 = time.monotonic()
    call.mensch_redet()
    for _ in range(100):
        if call.beitraege and call.beitraege[-1].art == "unterbrochen":
            break
        time.sleep(0.01)
    assert time.monotonic() - t0 < 0.5                  # sofort, nicht erst nach dem langsamen Gehirn
    b = call.beitraege[-1]
    assert b.art == "unterbrochen" and b.text.startswith("Also ich denke")
    time.sleep(0.3)
    # waehrend der Mensch redet, faengt niemand an
    assert not any(x.art == "rede" and x.von == "gemini" for x in call.beitraege)
    call.mensch_sagt("Claude, sag du zuerst")
    gate.set()
    for _ in range(200):
        reden = [x for x in call.beitraege if x.art == "rede"]
        if len(reden) >= 2:
            break
        time.sleep(0.02)
    nach = [x.von for x in call.beitraege if x.art in ("rede", "mensch")]
    assert nach[0] == "mensch" and nach[1] == "claude"      # unterbrochener, angesprochener Sprecher kommt dran
    assert "(wurde unterbrochen): Also ich denke" in G.verlauf_text(call.beitraege)
    call.auflegen()
    call._thread.join(5)


def test_schnellstes_gehirn_antwortet_zuerst():
    tempo = {"claude": 2.5, "gemini": 0.6, "deepseek": 1.4}
    call = G.GehirneCall(_config(), "x", ["claude", "gemini", "deepseek"], modus="offen", runden=1,
                         fabrik=_fabrik([]), ton=False, tempo_quelle=tempo.get)
    assert call._schnellster(call.teilnehmer).gehirn == "gemini"
    call.starten()
    for _ in range(200):
        if call.zustand_text == "wartet auf dich":
            break
        time.sleep(0.02)
    vorher = len(call.beitraege)
    call.mensch_sagt("Was meint ihr?")       # niemand angesprochen -> der Schnellste
    for _ in range(200):
        if any(b.art == "rede" for b in call.beitraege[vorher:]):
            break
        time.sleep(0.02)
    erste = [b.von for b in call.beitraege[vorher:] if b.art == "rede"][0]
    assert erste == call._schnellster(call.teilnehmer).gehirn
    call.auflegen()
    call._thread.join(5)


def test_zentrale_hoeren_vorbereiten_und_aktionen(tmp_path):
    import base64
    import io
    import wave

    puffer = io.BytesIO()
    with wave.open(puffer, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(16000)
        w.writeframes(b"\x00\x01" * 16000)
    wav = base64.b64encode(puffer.getvalue()).decode()
    gehoert, gewaermt = [], []
    cfg = SimpleNamespace(active_provider="claude", voice=SimpleNamespace(stimme_name="", stimme_motor="eigen"))
    z = G.CallZentrale(lambda: cfg, root=tmp_path, fabrik=_fabrik([]),
                       hoeren_fn=lambda pcm: gehoert.append(len(pcm)) or "Gemini, halte fest: Montag",
                       vorwaermen_fn=lambda: gewaermt.append(1), tempo_quelle=lambda g: 0.0)
    r = z.aktion({"aktion": "starten", "thema": "x", "gehirne": ["claude", "gemini"], "ton": False, "runden": 1,
                  "namen": {"claude": "Max"}, "punkte": "Eins\nZwei"})
    assert r["ok"] and r["teilnehmer"][0] == "Max" and gewaermt == [1]
    assert z.zustand()["hoeren"] is True and "nova_stimmen" in z.zustand()
    assert z.aktion({"aktion": "redet"})["ok"]
    h = z.aktion({"aktion": "hoeren", "wav": wav})
    assert h["ok"] and h["text"].startswith("Gemini") and gehoert == [32000]
    assert any(p["text"] == "Montag" for p in z.aktuell.protokoll)    # "halte fest" auch mitten im Satz
    assert not z.aktion({"aktion": "hoeren", "wav": "kaputt!!"})["ok"]
    assert z.aktion({"aktion": "festhalten", "text": "Logo blau", "art": "aufgabe"})["ok"]
    assert z.aktion({"aktion": "umbenennen", "gehirn": "gemini", "name": "Lina"})["name"] == "Lina"
    assert z.aktion({"aktion": "vorbereiten"})["ok"] and gewaermt == [1, 1]
    z.aktion({"aktion": "auflegen"})
    z.warten(timeout=5)
    gespeichert = G.zuletzt(tmp_path)
    assert gespeichert and any(p["text"] == "Logo blau" for p in gespeichert[0]["protokoll"])


def test_ton_wav_nur_saetze_aus_dem_beitrag_und_eigene_stimme():
    call = G.GehirneCall(_config(), "x", ["claude", "gemini"], modus="offen", runden=1, fabrik=_fabrik([]),
                         ton=False)
    b = call._neu("gemini", "Gemini", "Erster Satz. Zweiter Satz", "rede", fertig=False)
    aufrufe = []

    class Motor:
        STIMMEN = {"kerstin": {}, "thorsten": {}}

        def stimm_name(self, n):
            return "kerstin"

        def motor_art(self, a):
            return "eigen"

        def bereit(self, n, a=None):
            return True

        def sprechen_wav(self, text, name, tempo, art=None):
            aufrufe.append((text, name))
            return b"WAV"

        def wav_lesen(self, roh):
            return b"\x00\x00", 22050

        def wav_bauen(self, pcm, rate):
            return f"rate={rate}".encode()

    m = Motor()
    assert G.ton_wav(call, b.nr, motor=m, text="Erster Satz.", stimme="thorsten", ton=1.2) == b"rate=26460"
    assert aufrufe[-1] == ("Erster Satz.", "thorsten")
    assert G.ton_wav(call, b.nr, motor=m, text="Etwas ganz anderes.") is None      # kein fremder Text
    assert G.ton_wav(call, b.nr, motor=m) is None                                  # ganzer Beitrag erst, wenn fertig
    assert G.ton_wav(call, b.nr, motor=m, text="Erster Satz.", stimme="hacker")    # unbekannt -> eingestellte
    assert aufrufe[-1][1] == "kerstin"
    assert G.probe_wav(_config(), "thorsten", 0.9, motor=m) == f"rate={int(22050 * 0.9)}".encode()
    assert aufrufe[-1] == (G.PROBE_TEXT, "thorsten")


def test_name_pruefen():
    assert G.name_pruefen("  Max  ") == "Max"
    assert G.name_pruefen("<script>Bob</script>") == "scriptBobscript"
    assert len(G.name_pruefen("x" * 80)) == G.MAX_NAME
    assert G.name_pruefen("...") == ""


@pytest.mark.parametrize("satz,erwartet", [
    ("Halte fest: Budget 500 Euro", "Budget 500 Euro"),
    ("Gemini, notier, dass wir am Montag starten", "wir am Montag starten"),
    ("Abmachung: Logo wird blau.", "Logo wird blau"),
    ("Okay, ins Protokoll: Kai macht den Entwurf", "Kai macht den Entwurf"),
    ("Was haltet ihr davon?", None),
])
def test_festhalten_erkennung(satz, erwartet):
    call = G.GehirneCall(_config(), "x", ["claude", "gemini"], fabrik=_fabrik([]))
    call.mensch_sagt(satz)
    texte = [p["text"] for p in call.protokoll]
    assert texte == ([erwartet] if erwartet else [])


def test_haengendes_gehirn_wird_uebersprungen_und_faellt_nach_zweimal_raus():
    """Echter Fund 17.12.: Gemini hing 30 min - ein Gehirn ohne erstes Wort darf den Call nie blockieren."""
    uhr = {"t": 0.0}

    class Haenger:
        def __init__(self):
            self.cancel_event = threading.Event()
            self.usage = None

        def schnell_schreiben(self, system, prompt, on_text=None, max_tokens=0):
            self.cancel_event.wait(5)
            raise KeyboardInterrupt()          # wie Abgebrochen

    def bau(config, system, registry, ctx, client=None, provider_name=None):
        return Haenger() if provider_name == "gemini" else _Gehirn(provider_name, [])

    def uhr_fn():
        uhr["t"] += 1.0                        # jede Abfrage "vergeht" eine Sekunde
        return uhr["t"]

    call = G.GehirneCall(_config(), "x", ["claude", "gemini"], modus="still", runden=3, fabrik=bau, uhr=uhr_fn)
    t0 = time.monotonic()
    call.starten(im_thread=False)
    assert time.monotonic() - t0 < 8
    g = call.teilnehmer_von("gemini")
    assert g.fehler == "antwortet gerade zu langsam" and g.langsam == G.MAX_LANGSAM
    texte = [b.text for b in call.beitraege if b.von == "gemini"]
    assert "diesmal \u00fcbersprungen" in texte[0] and "verl\u00e4sst den Call" in texte[1]
    assert sum(1 for b in call.beitraege if b.art == "rede" and b.von == "claude") == 3     # Claude redet weiter
    assert call.fazit


def test_zu_langer_beitrag_wird_am_bisherigen_text_beendet():
    uhr = {"t": 0.0}

    class Plauderer:
        def __init__(self):
            self.cancel_event = threading.Event()
            self.usage = None

        def schnell_schreiben(self, system, prompt, on_text=None, max_tokens=0):
            if "moderiert" in system:
                return "Fazit."
            on_text("Das ist ein sehr langer Gedanke, ")
            self.cancel_event.wait(5)
            raise KeyboardInterrupt()

    def uhr_fn():
        uhr["t"] += 2.0
        return uhr["t"]

    call = G.GehirneCall(_config(), "x", ["claude", "gemini"], modus="still", runden=1,
                         fabrik=lambda *a, **k: Plauderer(), uhr=uhr_fn)
    call.starten(im_thread=False)
    reden = [b for b in call.beitraege if b.art == "rede"]
    assert reden and reden[0].text.startswith("Das ist ein sehr langer Gedanke") and reden[0].text.endswith("\u2026")
    assert all(t.dabei for t in call.teilnehmer)
