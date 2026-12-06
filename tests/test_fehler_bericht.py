"""Automatische, bereinigte Fehlerberichte an den Entwickler (telemetrie.fehler_bericht).

Mitgesendet werden NUR: bereinigter Fehlertext + grobe Hardware/OS/Version/Geraete-Kennung.
KEINE IP-Adressen, keine Heimatpfade mit Benutzernamen, keine Schluessel/Token, keine Gespraechsinhalte.
"""
import json
import types
from pathlib import Path

from assistant import feedback
from assistant import telemetrie as T

URL = "https://script.google.com/macros/s/AKfycbTestDeployment_123-abc/exec"


def _cfg(root):
    return types.SimpleNamespace(project_root=Path(root), active_provider="claude", active_model="x")


class Antwort:
    def __init__(self, status=200, text='{"ok": true}'):
        self.status_code = status
        self.text = text

    def close(self):
        pass


class FakePost:
    """Gibt immer eine OK-Antwort zurueck und merkt sich die Aufrufe (Feedback-Post-Signatur)."""
    def __init__(self):
        self.calls = []

    def __call__(self, url, **kwargs):
        self.calls.append((url, kwargs))
        return Antwort()


def _payload(post):
    return json.loads(post.calls[-1][1]["data"])


# -- Bereinigung --------------------------------------------------------------------
def test_saeubern_entfernt_heimpfad_ip_und_token():
    heim = str(Path.home())
    token = "abcDEF0123456789abcDEF0123456789abcDEF0123"   # > 32 Zeichen -> wird maskiert
    text = f"Oeffnen fehlgeschlagen: {heim}\\geheim.txt bei 192.168.0.42:443 Token={token}"
    sauber = T._fehler_saeubern(text, Path.home())
    assert heim not in sauber                 # Heimatpfad (Benutzername) weg
    assert "192.168.0.42" not in sauber       # IP-Adresse weg
    assert "<ip>" in sauber
    assert token not in sauber                # langes Token maskiert


def test_saeubern_versteckt_fremden_windows_benutzer():
    sauber = T._fehler_saeubern(r"Datei C:\Users\alice\Desktop\x.txt fehlt", None)
    assert "alice" not in sauber
    assert r"C:\Users\~" in sauber


def test_saeubern_entfernt_ipv6():
    sauber = T._fehler_saeubern("Verbindung zu 2001:0db8:85a3:0000:0000:8a2e:0370:7334 fehlgeschlagen", None)
    assert "2001:0db8" not in sauber and "<ip>" in sauber


def test_saeubern_laesst_zeitstempel_in_ruhe():
    # Eine Uhrzeit (12:34:56) darf nicht faelschlich als IPv6 entfernt werden.
    sauber = T._fehler_saeubern("Abbruch um 12:34:56 Uhr", None)
    assert "12:34:56" in sauber


def test_saeubern_kuerzt_lange_texte():
    sauber = T._fehler_saeubern("Zeile mit einem Fehler. " * 400, None)   # viele Woerter, kein Riesen-Token
    assert len(sauber) <= T.FEHLER_TEXT_MAX + 8
    assert sauber.endswith("[...]")


def test_saeubern_leer_bleibt_leer():
    assert T._fehler_saeubern("   \n  ", None) == ""


# -- Senden -------------------------------------------------------------------------
def test_bericht_sendet_mit_kerndaten(tmp_path, monkeypatch):
    monkeypatch.setattr(feedback, "ziel_url", lambda cfg, **k: URL)
    post = FakePost()
    assert T.fehler_bericht(tmp_path, _cfg(tmp_path), "App", "Boom in modul X", post=post) is True
    assert len(post.calls) == 1
    p = _payload(post)
    assert p["kind"] == "bug"                 # Fehler -> Bug-Kanal (lesbar unter Benachrichtigungen)
    assert "Quelle: App" in p["text"] and "Boom in modul X" in p["text"]
    assert f"Nova {T.__version__}" in p["text"]   # Version in der Kopfzeile (dynamisch - bricht nicht beim Versionssprung)
    assert p["install"]                       # Geraete-Kennung dabei
    assert p["version"] and p["os"]


def test_bericht_ohne_postfach_sendet_nicht(tmp_path, monkeypatch):
    monkeypatch.setattr(feedback, "ziel_url", lambda cfg, **k: "")
    post = FakePost()
    assert T.fehler_bericht(tmp_path, _cfg(tmp_path), "App", "Boom", post=post) is False
    assert not post.calls


def test_bericht_dieselbe_meldung_nur_einmal(tmp_path, monkeypatch):
    monkeypatch.setattr(feedback, "ziel_url", lambda cfg, **k: URL)
    post, cfg = FakePost(), _cfg(tmp_path)
    assert T.fehler_bericht(tmp_path, cfg, "App", "Gleicher Fehler", post=post, jetzt=1000.0) is True
    assert T.fehler_bericht(tmp_path, cfg, "App", "Gleicher Fehler", post=post, jetzt=2000.0) is False
    assert len(post.calls) == 1               # das zweite Mal gar nicht erst gesendet


def test_bericht_tageslimit(tmp_path, monkeypatch):
    monkeypatch.setattr(feedback, "ziel_url", lambda cfg, **k: URL)
    post, cfg = FakePost(), _cfg(tmp_path)
    for i in range(T.FEHLER_MAX_PRO_TAG):
        assert T.fehler_bericht(tmp_path, cfg, "App", f"Fehler Nr {i}", post=post, jetzt=1000.0) is True
    assert T.fehler_bericht(tmp_path, cfg, "App", "Noch einer", post=post, jetzt=1000.0) is False


def test_bericht_in_sandbox_aus(tmp_path, monkeypatch):
    monkeypatch.setattr(feedback, "ziel_url", lambda cfg, **k: URL)
    from assistant import sandbox

    monkeypatch.setattr(sandbox, "aktiv", lambda: "test")
    post = FakePost()
    assert T.fehler_bericht(tmp_path, _cfg(tmp_path), "App", "Boom", post=post) is False
    assert not post.calls


def test_bericht_unterdrueckt_nicht_die_feedback_nachfrage(tmp_path, monkeypatch):
    # Ein Auto-Bericht darf NICHT als "Feedback gegeben" zaehlen (sonst bleibt die Feedback-Nachfrage aus).
    monkeypatch.setattr(feedback, "ziel_url", lambda cfg, **k: URL)
    gerufen = []
    monkeypatch.setattr(feedback, "gesendet", lambda *a, **k: gerufen.append(1))
    post = FakePost()
    T.fehler_bericht(tmp_path, _cfg(tmp_path), "App", "Boom", post=post)
    assert not gerufen
