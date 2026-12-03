"""Kontoloser Modus (assistant/kontolos.py): Uebersicht ueber den anmeldefreien Betrieb.
Ollama-Status wird ausgetauscht, damit die Tests ohne lokales Ollama laufen."""
from assistant import kontolos, ollama
from assistant.config import load_config


def _cfg(tmp_path, provider="claude", bild="auto"):
    cfg = load_config(tmp_path)
    cfg.provider.aktiv = provider
    cfg.bilder.anbieter = bild
    return cfg


def _ollama_status(monkeypatch, **felder):
    basis = {"laeuft": True, "modell_da": True, "modell": "qwen3.5:4b",
             "modelle": [{"name": "qwen3.5:4b"}], "installiert": True, "fehler": "",
             "download": ollama.DOWNLOAD_SEITE}
    basis.update(felder)
    monkeypatch.setattr(ollama, "status", lambda config, http=None: basis)


def _kein_cloudflare(monkeypatch):
    monkeypatch.setattr("assistant.bildgenerator.cloudflare_eingerichtet", lambda c: False)


def test_bereit_wenn_ollama_laeuft(tmp_path, monkeypatch):
    _ollama_status(monkeypatch)
    _kein_cloudflare(monkeypatch)
    u = kontolos.uebersicht(_cfg(tmp_path, provider="ollama"))
    assert u["bereit"] is True and u["teile"]["gehirn"]["bereit"] and not u["schritte"]
    assert u["aktiv_kostenlos"] is True


def test_ollama_nicht_installiert_gibt_schritte(tmp_path, monkeypatch):
    _ollama_status(monkeypatch, laeuft=False, modell_da=False, modell="", modelle=[], installiert=False)
    _kein_cloudflare(monkeypatch)
    u = kontolos.uebersicht(_cfg(tmp_path))
    assert u["bereit"] is False
    assert any("installieren" in s for s in u["schritte"])
    # Bilder + Mail sind trotzdem schon anmeldefrei
    assert u["teile"]["bilder"]["bereit"] and u["teile"]["mail"]["bereit"]


def test_laeuft_ohne_modell_schlaegt_vorhandenes_vor(tmp_path, monkeypatch):
    _ollama_status(monkeypatch, modell_da=False, modell="fehlt", modelle=[{"name": "llama3.2:3b"}])
    _kein_cloudflare(monkeypatch)
    u = kontolos.uebersicht(_cfg(tmp_path))
    assert any("/modell ollama llama3.2:3b" in s for s in u["schritte"])


def test_laeuft_ohne_modell_ohne_vorhandene_laedt(tmp_path, monkeypatch):
    _ollama_status(monkeypatch, modell_da=False, modell="fehlt", modelle=[])
    _kein_cloudflare(monkeypatch)
    u = kontolos.uebersicht(_cfg(tmp_path))
    assert any("/ollama laden" in s for s in u["schritte"])


def test_bilder_cloudflare_braucht_konto(tmp_path, monkeypatch):
    _ollama_status(monkeypatch)
    monkeypatch.setattr("assistant.bildgenerator.cloudflare_eingerichtet", lambda c: True)
    u = kontolos.uebersicht(_cfg(tmp_path, provider="ollama", bild="cloudflare"))
    assert u["teile"]["bilder"]["bereit"] is False and u["bereit"] is False
    assert any("horde" in s.lower() for s in u["schritte"])


def test_auto_ohne_cloudflare_ist_kontolos(tmp_path, monkeypatch):
    _ollama_status(monkeypatch)
    _kein_cloudflare(monkeypatch)
    u = kontolos.uebersicht(_cfg(tmp_path, provider="ollama", bild="auto"))
    assert u["teile"]["bilder"]["bereit"] is True


def test_text_nennt_aktives_gehirn_wenn_nicht_kostenlos(tmp_path, monkeypatch):
    _ollama_status(monkeypatch)
    _kein_cloudflare(monkeypatch)
    t = kontolos.text(_cfg(tmp_path, provider="claude"))
    assert "ollama" in t.lower() and "Schluessel" in t


def test_mail_immer_anmeldefrei(tmp_path, monkeypatch):
    _ollama_status(monkeypatch)
    _kein_cloudflare(monkeypatch)
    u = kontolos.uebersicht(_cfg(tmp_path))
    assert u["teile"]["mail"]["bereit"] is True and not u["teile"]["mail"]["schritte"]


def test_controller_endpoint(tmp_path, monkeypatch):
    _ollama_status(monkeypatch)
    _kein_cloudflare(monkeypatch)
    from assistant.app.controller import AppController
    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    ctl = AppController(cfg, lambda *_: None)
    r = ctl.kontolos_info()
    assert r["ok"] is True and "text" in r and r["teile"]["gehirn"]["bereit"] is True
