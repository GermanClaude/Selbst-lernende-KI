"""Pseudonymer, global eindeutiger Benutzername - reine Logik, Netzzugriff eingespeist."""
import json

from assistant import benutzername as B


# -- Form ---------------------------------------------------------------------
def test_normalisieren_entfernt_leerraeume():
    assert B.normalisieren("  Nova  ") == "Nova"
    assert B.normalisieren("Mega Nutzer") == "MegaNutzer"     # Handle ohne Leerzeichen
    assert B.normalisieren(None) == ""


def test_gueltig_akzeptiert_fantasienamen():
    for name in ["Nova", "cool_user-1", "Sternen.Reiter", "Jaeger42"]:
        ok, meldung = B.gueltig(name)
        assert ok and meldung == "", name


def test_gueltig_lehnt_leer_kurz_lang_und_falsche_zeichen_ab():
    assert B.gueltig("")[0] is False
    assert B.gueltig("ab")[0] is False                        # zu kurz
    assert B.gueltig("x" * 25)[0] is False                    # zu lang
    ok, meldung = B.gueltig("user@mail")                      # @ ist nicht erlaubt
    assert ok is False and "Buchstaben" in meldung


def test_schluessel_ignoriert_gross_klein():
    assert B.schluessel("Nova") == B.schluessel("nova") == "nova"


def test_namens_hash_ist_gross_klein_unabhaengig_und_hex():
    h = B.namens_hash("Nova")
    assert h == B.namens_hash("NOVA") and len(h) == 64 and all(c in "0123456789abcdef" for c in h)
    assert B.namens_hash("Nova") != B.namens_hash("Anders")
    assert B.namens_hash("") == ""


# -- Lokaler Speicher ---------------------------------------------------------
def test_setzen_lesen_vorhanden(tmp_path):
    assert B.vorhanden(tmp_path) is False
    assert B.lesen(tmp_path) == ""
    gespeichert = B.setzen(tmp_path, "  Sternen.Reiter  ")
    assert gespeichert == "Sternen.Reiter"
    assert B.vorhanden(tmp_path) is True
    assert B.lesen(tmp_path) == "Sternen.Reiter"
    # Datei liegt an der erwarteten Stelle und ist gueltiges JSON mit Zeitstempel
    daten = json.loads((tmp_path / "data" / "benutzername.json").read_text(encoding="utf-8"))
    assert daten["name"] == "Sternen.Reiter" and daten.get("gewaehlt_am")


# -- Freiheit beim Server pruefen ---------------------------------------------
class _Config:
    class feedback:
        skript_url = "https://example.test/skript"


def _config_mit_url(monkeypatch):
    # feedback.ziel_url soll eine URL liefern, ohne echte Konfiguration zu brauchen.
    from assistant import feedback
    monkeypatch.setattr(feedback, "ziel_url", lambda cfg: "https://example.test/skript")


def test_frei_pruefen_frei(monkeypatch):
    _config_mit_url(monkeypatch)
    res = B.frei_pruefen(object(), "Nova", holen=lambda url: json.dumps({"frei": True}).encode())
    assert res == "frei"


def test_frei_pruefen_vergeben_und_hash_in_url(monkeypatch):
    _config_mit_url(monkeypatch)
    gesehen = {}

    def holen(url):
        gesehen["url"] = url
        return json.dumps({"frei": False}).encode()

    assert B.frei_pruefen(object(), "NOVA", holen=holen) == "vergeben"
    # Nur der HASH (gross/klein-unabhaengig) verlaesst das Geraet, nie der lesbare Name.
    assert "aktion=name_frei" in gesehen["url"] and f"nh={B.namens_hash('nova')}" in gesehen["url"]
    assert "name=" not in gesehen["url"]


def test_frei_pruefen_unbekannt_bei_fehler_oder_unerwarteter_antwort(monkeypatch):
    _config_mit_url(monkeypatch)

    def kaputt(url):
        raise OSError("kein Netz")

    assert B.frei_pruefen(object(), "Nova", holen=kaputt) == "unbekannt"
    # Server kennt die Aktion (noch) nicht -> Antwort ohne 'frei' -> unbekannt
    assert B.frei_pruefen(object(), "Nova", holen=lambda url: b"{}") == "unbekannt"


def test_frei_pruefen_ohne_url_ist_unbekannt(monkeypatch):
    from assistant import feedback
    monkeypatch.setattr(feedback, "ziel_url", lambda cfg: "")
    assert B.frei_pruefen(object(), "Nova", holen=lambda url: b'{"frei": true}') == "unbekannt"


# -- reservieren (verbindlich, POST) ------------------------------------------
def _geraet_in_tmp(tmp_path, monkeypatch):
    from assistant import geraet
    monkeypatch.setattr(geraet, "_spiegel_pfade", lambda: [tmp_path / "m.id"])
    geraet._cache.clear()


def test_reservieren_sendet_nur_hash_und_geraet(tmp_path, monkeypatch):
    _config_mit_url(monkeypatch)
    _geraet_in_tmp(tmp_path, monkeypatch)
    gesehen = {}

    def post(url, body):
        gesehen["body"] = json.loads(body)
        return json.dumps({"ok": True, "frei": True}).encode()

    assert B.reservieren(tmp_path, object(), "Nova", post=post) == "frei"
    b = gesehen["body"]
    assert b["app"] == "Nova" and b["aktion"] == "name_reservieren"
    assert b["nh"] == B.namens_hash("Nova") and len(b["geraet"]) == 16
    assert "name" not in b                       # der lesbare Name verlaesst das Geraet nie


def test_reservieren_vergeben_und_unbekannt(tmp_path, monkeypatch):
    _config_mit_url(monkeypatch)
    _geraet_in_tmp(tmp_path, monkeypatch)
    assert B.reservieren(tmp_path, object(), "Nova",
                         post=lambda u, b: json.dumps({"frei": False}).encode()) == "vergeben"

    def kaputt(u, b):
        raise OSError("kein netz")

    assert B.reservieren(tmp_path, object(), "Nova", post=kaputt) == "unbekannt"
    assert B.reservieren(tmp_path, object(), "Nova", post=lambda u, b: b"{}") == "unbekannt"


# -- waehlen (Form + Freiheit + speichern) ------------------------------------
def test_waehlen_erfolg_speichert(tmp_path):
    ok, meldung, name = B.waehlen(tmp_path, object(), "Sternen.Reiter",
                                  pruefer=lambda cfg, n: "frei")
    assert ok and meldung == "" and name == "Sternen.Reiter"
    assert B.lesen(tmp_path) == "Sternen.Reiter"


def test_waehlen_lehnt_vergebenen_namen_ab_und_speichert_nicht(tmp_path):
    ok, meldung, name = B.waehlen(tmp_path, object(), "Nova", pruefer=lambda cfg, n: "vergeben")
    assert ok is False and meldung == B.MELDUNG_VERGEBEN and name == ""
    assert B.vorhanden(tmp_path) is False


def test_waehlen_unbekannt_gilt_als_frei(tmp_path):
    # Server nicht erreichbar -> Erststart darf nicht blockieren.
    ok, _meldung, name = B.waehlen(tmp_path, object(), "Nova", pruefer=lambda cfg, n: "unbekannt")
    assert ok and name == "Nova"


def test_waehlen_lehnt_formfehler_vor_servercheck_ab(tmp_path):
    gerufen = []
    ok, meldung, name = B.waehlen(tmp_path, object(), "ab",
                                  pruefer=lambda cfg, n: gerufen.append(n) or "frei")
    assert ok is False and name == "" and gerufen == []        # kein Servercheck bei Formfehler
