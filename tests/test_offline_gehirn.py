"""Offline-Gehirn: ohne Internet arbeitet Nova mit dem lokalen Gehirn weiter und wechselt zurueck, sobald das Netz
wieder da ist. Nie echtes Netz: Verbindungen und Dienst-Status sind Fakes."""
from __future__ import annotations

from types import SimpleNamespace

from assistant import gehirnwahl as W
from assistant import offline_gehirn as O
from tests.test_gehirnwahl import _brain


def _verbinden_ok(addr, timeout):
    return SimpleNamespace(close=lambda: None)


def _verbinden_weg(addr, timeout):
    raise OSError("Netzwerk nicht erreichbar")


def test_internet_da_und_merken():
    uhr = [100.0]
    O.vergessen()
    assert O.internet_da(_verbinden_ok, jetzt=lambda: uhr[0]) is True
    # innerhalb von 15 s gemerkt - auch wenn das Netz inzwischen weg ist
    assert O.internet_da(_verbinden_weg, jetzt=lambda: uhr[0] + 5) is True
    uhr[0] += O.CACHE_S + 1
    assert O.internet_da(_verbinden_weg, jetzt=lambda: uhr[0]) is False
    versuche = []
    O.internet_da(lambda a, t: versuche.append(a) or (_ for _ in ()).throw(OSError()), jetzt=lambda: uhr[0] + 99)
    assert len(versuche) == len(O.PRUEF_ZIELE)
    O.vergessen()


def test_internet_da_geht_im_testlauf_nie_ins_netz():
    O.vergessen()
    assert O.internet_da() is True


def test_lokales_gehirn_wahl():
    cfg = SimpleNamespace(project_root=".")
    assert O.lokales_gehirn(cfg, lambda c: {"laeuft": True, "modelle": [{"name": "qwen3"}]}) == "ollama"
    assert O.lokales_gehirn(cfg, lambda c: {"laeuft": True, "modelle": []}, lambda c: True) == "strata"
    assert O.lokales_gehirn(cfg, lambda c: {"laeuft": False}, lambda c: False) is None
    assert O.modell_fuer_ollama(cfg, lambda c: {"modell_da": False, "modelle": [{"name": "gemma"}]}) == "gemma"
    assert O.modell_fuer_ollama(cfg, lambda c: {"modell_da": True, "modell": "qwen3"}) == "qwen3"


def test_einstellung_aus():
    assert O.an(SimpleNamespace(conversation=SimpleNamespace(offline_gehirn="auto")))
    assert not O.an(SimpleNamespace(conversation=SimpleNamespace(offline_gehirn="aus")))


def test_ohne_internet_springt_das_lokale_gehirn_ein_und_zurueck(tmp_path, monkeypatch):
    brain, erst, gebaut, mem, team = _brain(tmp_path, aktiv_fehler=503)
    brain.config.gehirnwahl.aktiv = False          # klappt auch ohne Gehirn-Autopilot
    netz = {"da": False}
    monkeypatch.setattr(O, "internet_da", lambda *a, **k: netz["da"])
    monkeypatch.setattr(O, "lokales_gehirn", lambda cfg, *a: "ollama")
    monkeypatch.setattr(O, "modell_fuer_ollama", lambda cfg, *a: str(cfg.ollama.model))
    gezeigt = []
    antwort = brain.respond("hallo", on_text=gezeigt.append)
    assert antwort == "Antwort von ollama" and brain.provider.name == "ollama"
    assert any("Kein Internet" in g and "offline" in g for g in gezeigt)
    assert brain._offline_von == "deepseek"
    # Netz noch weg: bleibt lokal
    brain.respond("noch was")
    assert brain.provider.name == "ollama"
    # Netz wieder da: zurueck zum gewohnten Gehirn
    netz["da"] = True
    gezeigt.clear()
    brain.respond("und jetzt?", on_text=gezeigt.append)
    assert brain.provider.name == "deepseek" and brain._offline_von is None
    assert any("wieder da" in g for g in gezeigt)
    mem.close()


def test_mit_internet_kein_offline_wechsel(tmp_path, monkeypatch):
    brain, erst, gebaut, mem, team = _brain(tmp_path, aktiv_fehler=503)
    monkeypatch.setattr(team, "verfuegbare_gehirne", lambda cfg: ["deepseek", "gemini"])
    monkeypatch.setattr(O, "internet_da", lambda *a, **k: True)
    antwort = brain.respond("hallo")
    assert antwort == "Antwort von gemini"         # normales Ausweich-Gehirn, nicht lokal
    W._GESUNDHEIT.clear()
    mem.close()


def test_ohne_lokales_gehirn_ehrlicher_hinweis(tmp_path, monkeypatch):
    brain, erst, gebaut, mem, team = _brain(tmp_path, aktiv_fehler=503)
    brain.config.gehirnwahl.aktiv = False
    monkeypatch.setattr(O, "internet_da", lambda *a, **k: False)
    monkeypatch.setattr(O, "lokales_gehirn", lambda cfg, *a: None)
    gezeigt = []
    brain.respond("hallo", on_text=gezeigt.append)
    assert brain.provider is erst and not gebaut
    assert any("kein lokales Gehirn" in g for g in gezeigt)
    mem.close()


def test_offline_aus_in_den_einstellungen(tmp_path, monkeypatch):
    brain, erst, gebaut, mem, team = _brain(tmp_path, aktiv_fehler=503)
    brain.config.gehirnwahl.aktiv = False
    brain.config.conversation.offline_gehirn = "aus"
    monkeypatch.setattr(O, "internet_da", lambda *a, **k: False)
    monkeypatch.setattr(O, "lokales_gehirn", lambda cfg, *a: "ollama")
    brain.respond("hallo")
    assert brain.provider is erst and not gebaut
    mem.close()
