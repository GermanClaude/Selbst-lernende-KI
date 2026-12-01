"""Tests fuer das Aktivitaets-Protokoll (assistant/aktivitaet.py)."""
from __future__ import annotations

import time

from assistant import aktivitaet


def test_erfassen_und_lesen_roundtrip(tmp_path):
    aktivitaet.erfassen(tmp_path, "nachricht", "Hallo Welt")
    aktivitaet.erfassen(tmp_path, "werkzeug", "liest datei", name="datei_lesen")
    eintraege = aktivitaet.lesen(tmp_path)
    assert len(eintraege) == 2
    # neueste zuerst
    assert eintraege[0]["typ"] == "werkzeug"
    assert eintraege[0]["name"] == "datei_lesen"
    assert eintraege[0]["text"] == "liest datei"
    assert eintraege[1]["typ"] == "nachricht"
    assert eintraege[1]["text"] == "Hallo Welt"
    assert all(isinstance(e["t"], int) for e in eintraege)


def test_typ_filter(tmp_path):
    aktivitaet.erfassen(tmp_path, "nachricht", "a")
    aktivitaet.erfassen(tmp_path, "werkzeug", "b")
    aktivitaet.erfassen(tmp_path, "hinweis", "c")
    nur_wz = aktivitaet.lesen(tmp_path, typen=["werkzeug"])
    assert [e["typ"] for e in nur_wz] == ["werkzeug"]
    zwei = aktivitaet.lesen(tmp_path, typen=["werkzeug", "hinweis"])
    assert sorted(e["typ"] for e in zwei) == ["hinweis", "werkzeug"]
    # leere Typenliste = kein Filter (alle Eintraege); die leere Auswahl behandelt die Oberflaeche
    assert len(aktivitaet.lesen(tmp_path, typen=[])) == 3


def test_seit_filter(tmp_path):
    jetzt = int(time.time())
    aktivitaet.erfassen(tmp_path, "hinweis", "alt")
    # den gerade geschriebenen Eintrag kuenstlich in die Vergangenheit setzen
    daten = aktivitaet._laden(tmp_path)
    daten[0]["t"] = jetzt - 10000
    aktivitaet._speichern(tmp_path, daten)
    aktivitaet.erfassen(tmp_path, "hinweis", "neu")
    neuere = aktivitaet.lesen(tmp_path, seit=jetzt - 100)
    assert [e["text"] for e in neuere] == ["neu"]
    alle = aktivitaet.lesen(tmp_path, seit=None)
    assert len(alle) == 2


def test_limit(tmp_path):
    for i in range(20):
        aktivitaet.erfassen(tmp_path, "hinweis", f"n{i}")
    assert len(aktivitaet.lesen(tmp_path, limit=5)) == 5


def test_kappen_bei_max(tmp_path, monkeypatch):
    monkeypatch.setattr(aktivitaet, "_MAX", 10)
    for i in range(25):
        aktivitaet.erfassen(tmp_path, "hinweis", f"n{i}")
    eintraege = aktivitaet.lesen(tmp_path, limit=1000)
    assert len(eintraege) == 10
    # die aeltesten flogen raus -> der neueste ist n24
    assert eintraege[0]["text"] == "n24"
    assert eintraege[-1]["text"] == "n15"


def test_text_wird_gekuerzt(tmp_path):
    # realistischer langer Text (mit Leerzeichen, also keine 32-Zeichen-Token -> keine Maskierung),
    # damit wirklich die Laengenkuerzung geprueft wird
    aktivitaet.erfassen(tmp_path, "nachricht", "wort " * 300)
    e = aktivitaet.lesen(tmp_path)[0]
    assert len(e["text"]) <= aktivitaet._MAX_TEXT
    assert e["text"].endswith("…")


def test_leere_eintraege_werden_ignoriert(tmp_path):
    aktivitaet.erfassen(tmp_path, "nachricht", "   ")
    aktivitaet.erfassen(tmp_path, "nachricht", "")
    assert aktivitaet.lesen(tmp_path) == []


def test_root_none_ist_sicher(tmp_path):
    aktivitaet.erfassen(None, "nachricht", "nichts")   # darf nicht krachen
    assert aktivitaet.lesen(None) == []


def test_schluessel_wird_in_der_speicherschicht_maskiert(tmp_path):
    """Verteidigung in der Tiefe: egal welcher Aufrufer - ein ganzer API-Schluessel landet nie
    im Protokoll, auch nicht ueber Werkzeug-Details oder den Namen."""
    key = "sk-" + "b" * 40
    aktivitaet.erfassen(tmp_path, "werkzeug", "ruft an mit " + key, name=key)
    e = aktivitaet.lesen(tmp_path)[0]
    assert key not in e["text"] and key not in e.get("name", "")
    assert "sk-" in e["text"]        # die gekuerzte Form bleibt sichtbar
    assert "…" in e["text"]     # … als Zeichen der Kuerzung


def test_auch_praefixlose_geheimnisse_maskiert(tmp_path):
    """Breitere Maskierung: auch ein praefixloses langes Geheimnis (z.B. Shodan 32-Hex) landet
    nie vollstaendig im Protokoll."""
    shodan = "a1b2c3d4e5f60718293a4b5c6d7e8f90"   # 32 Hex, kein Prefix
    aktivitaet.erfassen(tmp_path, "nachricht", "mein shodan key: " + shodan)
    e = aktivitaet.lesen(tmp_path)[0]
    assert shodan not in e["text"]
    assert "…" in e["text"]


def test_atomar_kein_temp_rest(tmp_path):
    aktivitaet.erfassen(tmp_path, "hinweis", "a")
    aktivitaet.erfassen(tmp_path, "hinweis", "b")
    # nach atomarem Schreiben bleibt keine .tmp-Datei liegen, und die Daten stimmen
    reste = list((tmp_path / "data").glob("aktivitaet.json*"))
    assert [p.name for p in reste] == ["aktivitaet.json"]
    assert [e["text"] for e in aktivitaet.lesen(tmp_path)] == ["b", "a"]


def test_leeren(tmp_path):
    aktivitaet.erfassen(tmp_path, "nachricht", "a")
    aktivitaet.erfassen(tmp_path, "nachricht", "b")
    assert len(aktivitaet.lesen(tmp_path)) == 2
    aktivitaet.leeren(tmp_path)
    assert aktivitaet.lesen(tmp_path) == []


def test_kaputte_datei_gibt_leere_liste(tmp_path):
    p = aktivitaet._pfad(tmp_path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text("{kaputt", encoding="utf-8")
    assert aktivitaet.lesen(tmp_path) == []
    # danach laesst sich wieder normal erfassen
    aktivitaet.erfassen(tmp_path, "hinweis", "wieder da")
    assert aktivitaet.lesen(tmp_path)[0]["text"] == "wieder da"
