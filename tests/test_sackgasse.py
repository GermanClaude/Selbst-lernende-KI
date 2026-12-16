"""Sackgassen-Erkennung - die einzige Werkzeug-Bremse (ohne Zahlengrenze).

Grundsatz: Werkzeuge sind unbegrenzt. Nur wenn sich DERSELBE Aufruf (gleicher Name + gleiche
Parameter) mit DEMSELBEN Ergebnis im Kreis dreht, kommt ein Hinweis - der Lauf wird NIE gestoppt.
"""
import pytest

from assistant.sackgasse import Sackgasse, signatur, ergebnis_marke, WIEDERHOLUNGEN, ist_warten


def test_erst_ab_der_schwelle_ein_hinweis():
    s = Sackgasse(schwelle=3)
    assert s.beobachte("lese_datei", {"pfad": "a.txt"}, "Fehler X") is None   # 1
    assert s.beobachte("lese_datei", {"pfad": "a.txt"}, "Fehler X") is None   # 2
    hinweis = s.beobachte("lese_datei", {"pfad": "a.txt"}, "Fehler X")        # 3 -> Sackgasse
    assert hinweis is not None
    low = hinweis.lower()
    assert "sackgasse" in low and "wechsle den ansatz" in low
    assert s.notizen                                   # als Notiz vermerkt


def test_viele_verschiedene_aufrufe_bremsen_nie():
    s = Sackgasse(schwelle=3)
    for i in range(50):
        assert s.beobachte("lese_datei", {"pfad": f"datei_{i}.txt"}, "Inhalt") is None
    assert not s.notizen                               # verschiedene Parameter = keine Sackgasse


def test_gleicher_aufruf_aber_anderes_ergebnis_zaehlt_getrennt():
    s = Sackgasse(schwelle=3)
    # Gleiche Parameter, aber jedes Mal ein anderes Ergebnis -> kein Im-Kreis-Drehen.
    assert s.beobachte("status", {}, "A") is None
    assert s.beobachte("status", {}, "B") is None
    assert s.beobachte("status", {}, "C") is None
    assert not s.notizen


def test_abschaltbar():
    s = Sackgasse(aktiv=False, schwelle=2)
    for _ in range(10):
        assert s.beobachte("x", {}, "immer gleich") is None
    assert not s.notizen


def test_signatur_ist_parameter_reihenfolge_egal():
    assert signatur("t", {"a": 1, "b": 2}) == signatur("t", {"b": 2, "a": 1})
    assert signatur("t", {"a": 1}) != signatur("t", {"a": 2})
    assert signatur("t", {}) != signatur("u", {})


def test_ergebnis_marke_unterscheidet_inhalte():
    assert ergebnis_marke("gleich") == ergebnis_marke("gleich")
    assert ergebnis_marke("fehler A") != ergebnis_marke("fehler B")


def test_standard_schwelle_ist_klein_aber_nicht_eins():
    assert WIEDERHOLUNGEN >= 2            # ein einzelner Wiederholer ist noch keine Sackgasse
    assert Sackgasse(schwelle=1).schwelle >= 2   # wird auf mindestens 2 angehoben


def test_standard_stupst_schon_beim_zweiten_mal():
    # Master-Wunsch 05.12.2026: "niemals in einem Loop gefangen" - spaetestens beim 2. Mal gegensteuern.
    assert WIEDERHOLUNGEN == 2
    s = Sackgasse()                                        # Standard-Schwelle
    assert s.beobachte("werkzeug", {"x": 1}, "gleich") is None   # 1. Mal
    hinweis = s.beobachte("werkzeug", {"x": 1}, "gleich")        # 2. Mal -> Sackgasse
    assert hinweis is not None
    assert "sackgasse" in hinweis.lower()


def test_hinweis_nennt_konkrete_ausweichwege():
    s = Sackgasse()
    s.beobachte("w", {}, "gleich")
    hinweis = s.beobachte("w", {}, "gleich")
    low = hinweis.lower()
    assert "wechsle den ansatz" in low
    assert "anderes werkzeug" in low
    assert "agenten-fenster" in low          # Ausbruch per Dirigent / mehrere Agenten
    assert "anderes programm" in low


def test_wortlaut_wird_ab_dem_dritten_mal_eindringlicher():
    s = Sackgasse()
    s.beobachte("w", {}, "gleich")                         # 1. Mal (noch kein Hinweis)
    zweites = s.beobachte("w", {}, "gleich")               # 2. Mal
    drittes = s.beobachte("w", {}, "gleich")               # 3. Mal
    assert "im kreis" in zweites.lower()
    assert "offensichtlich nicht" in drittes.lower()


# -- Review: Warte-Ausnahme nur fuer echte Warte-Befehle ----------------------------------------
def _gesperrt_nach(name, args, runden=12):
    s = Sackgasse()
    for _ in range(runden):
        if s.sperre_pruefen(name, args):
            return True
        s.beobachte(name, args, "Fehler: Zugriff verweigert")
    return False


@pytest.mark.parametrize("name,args", [
    ("datei_schreiben", {"pfad": "brief.txt", "inhalt": "Ich kann kaum warten, dich zu sehen."}),
    ("web_abrufen", {"url": "https://example.org/sleep"}),
    ("datei_schreiben", {"pfad": "x.ps1", "inhalt": "Start-Sleep 5"}),          # nur Text, kein Befehl
    ("shell_befehl", {"befehl": "echo bitte warten"}),
    ("shell_befehl", {"befehl": "curl https://example.org/sleep"}),
    ("anrufen", {"anliegen": "Termin bestaetigen", "warten": True}),
])
def test_freier_text_mit_warte_wort_zaehlt_als_kreis(name, args):
    # Der Warte-Ausdruck wurde ueber das GANZE Argument-JSON gesucht - ein Brief mit "warten" oder eine Adresse
    # mit "/sleep" schaltete so den Kreis-Schutz aus.
    assert not ist_warten(name, args)
    assert _gesperrt_nach(name, args)


@pytest.mark.parametrize("name,args", [
    ("shell_befehl", {"befehl": "Start-Sleep 10; Get-Process steam"}),
    ("shell_befehl", {"befehl": "timeout /t 5 && type log.txt"}),
    ("shell_befehl", {"befehl": "ping -n 6 127.0.0.1 > nul"}),
    ("shell_befehl", {"befehl": "Get-Process setup | Wait-Process"}),
    ("shell_befehl", {"befehl": "while (-not (Test-Path fertig.txt)) { Start-Sleep 2 }"}),
    ("ssh_geraet", {"aktion": "befehl", "name": "pi", "befehl": "sleep 10; uptime"}),
    ("handy_bedienen", {"aktion": "warten", "sekunden": 2}),
    ("warten", {"sekunden": 5}),
])
def test_echte_warte_befehle_bleiben_ausgenommen(name, args):
    assert ist_warten(name, args)
    assert not _gesperrt_nach(name, args)
