"""Abfrage-Schleifen (Owner 19.12.2026: "dass Nova nicht immer dieselben Prozesse wiederholt"). Anlass: zehn Minuten lang
abwechselnd "laeuft das Spiel?" und "wann wurde die Log-Datei geaendert?" - nur die Uhrzeit aenderte sich, und das galt
als Fortschritt. Dazu der AFK-Modus: Schritte ohne etwas Neues."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from assistant import abwesend as A
from assistant.sackgasse import (ABBRUCH, ABFRAGE_FREI_S, LESE_SPERRE, LESE_SPERRE_ZAHLEN, NOTBREMSE, STAU_DENKEN, STAU_ENDE, STAU_HILFE,
                                 STAU_HINWEIS, VARIANTEN_HINWEIS, WARTEN_HINWEIS, Sackgasse, aendert, nur_lesen)

PROZESS = {"befehl": "powershell -NoProfile -Command \"Get-Process SCPSL -ErrorAction SilentlyContinue | ForEach-Object { 'DA ' + $_.Id }\""}
LOG = {"befehl": "powershell -NoProfile -Command \"Get-ChildItem 'C:\\x\\LocalLow\\Spiel' | ForEach-Object { $_.LastWriteTime.ToString('HH:mm:ss') + ' ' + $_.Name }\""}


def _s(t=None):
    t = t if t is not None else [0.0]
    return Sackgasse(uhr=lambda: t[0])


def test_der_echte_fall_prozess_und_uhrzeit_im_wechsel():
    s, gelaufen = _s(), 0
    for i in range(150):
        for args, aus in ((PROZESS, "Ausgabe: DA 2884"), (LOG, f"Ausgabe: 18:2{i % 10}:{i % 60:02d} Player.log")):
            if s.sperre_pruefen("shell_befehl", args):
                continue
            gelaufen += 1
            s.beobachte("shell_befehl", args, aus)
    assert gelaufen == LESE_SPERRE + LESE_SPERRE_ZAHLEN and s.gesperrt_folge > 4      # frueher: 300


def test_gesperrte_abfrage_liefert_das_letzte_ergebnis_und_den_ausweg():
    s = _s()
    for _ in range(LESE_SPERRE):
        hinweis = s.beobachte("shell_befehl", PROZESS, "Ausgabe: DA 2884")
    assert "KREIS-SPERRE" in hinweis
    text = s.sperre_pruefen("shell_befehl", PROZESS)
    assert "DA 2884" in text and "HANDELN" in text and "am Stueck" in text
    assert s.sperre_pruefen("shell_befehl", LOG) is None


def test_neues_aus_anderen_abfragen_gibt_die_wiederholung_nicht_frei():
    s = _s()
    for i in range(30):
        s.beobachte("datei_lesen", {"pfad": f"{i}.txt"}, f"Inhalt Nummer {'abcdefghijklmnopqrstuvwxyz'[i % 26] * (i + 1)}")
        if not s.sperre_pruefen("shell_befehl", {"befehl": "type plan.txt"}):
            s.beobachte("shell_befehl", {"befehl": "type plan.txt"}, "Der Plan")
    assert s.ist_gesperrt("shell_befehl", {"befehl": "type plan.txt"})


@pytest.mark.parametrize("aenderung", [
    lambda i: ("datei_bearbeiten", {"pfad": "a.py", "suchen": f"x{i}", "ersetzen": "y"}, "Geaendert: a.py"),
    lambda i: ("shell_befehl", {"befehl": f"echo {i} > a.txt"}, "Rueckgabecode: 0"),
    lambda i: ("shell_befehl", {"python": f"open('a.txt','w').write('{i}')"}, "Rueckgabecode: 0"),
    lambda i: ("maus_klick", {"x": i, "y": 5}, f"Geklickt bei ({i}, 5)")])
def test_aendern_und_pruefen_ist_nie_ein_kreis(aenderung):
    s = _s()
    for i in range(40):
        for befehl, aus in (("type log.txt", f"Log: {i} Zeilen"), ("py -3 test.py", f"5 failed, 300 passed in {i}.2s")):
            assert s.sperre_pruefen("shell_befehl", {"befehl": befehl}) is None
            s.beobachte("shell_befehl", {"befehl": befehl}, aus)
        s.beobachte(*aenderung(i))
    assert not s.abbruch


def test_warten_und_zeit_geben_wieder_frei():
    t = [0.0]
    s = _s(t)
    for _ in range(LESE_SPERRE):
        s.beobachte("shell_befehl", PROZESS, "nichts")
    assert s.ist_gesperrt("shell_befehl", PROZESS)
    s.beobachte("shell_befehl", {"befehl": "Start-Sleep 30"}, "Rueckgabecode: 0")
    assert s.sperre_pruefen("shell_befehl", PROZESS) is None
    s.beobachte("shell_befehl", PROZESS, "nichts")
    assert s.ist_gesperrt("shell_befehl", PROZESS)                   # weiter unveraendert: gleich wieder zu
    t[0] += ABFRAGE_FREI_S
    assert s.sperre_pruefen("shell_befehl", PROZESS) is None


def test_vergebliches_warten_wird_angesprochen_aber_nie_gesperrt():
    s, hinweise = _s(), []
    warte = {"befehl": "Start-Sleep 60; Get-Process setup"}
    for i in range(WARTEN_HINWEIS[0] + 1):
        assert s.sperre_pruefen("shell_befehl", warte) is None
        hinweise.append(s.beobachte("shell_befehl", warte, f"laeuft seit 18:{i:02d}"))
    assert hinweise[-1] and "Ursache" in hinweise[-1] and not any(hinweise[:-1])
    s.beobachte("shell_befehl", warte, "fertig!")                     # es hat sich gelohnt: von vorn
    assert s.stau == 0 and s.beobachte("shell_befehl", warte, "fertig!") is None


def test_umformulierte_fragen_sind_stillstand():
    """Nachbau mit echtem Gehirn: jedes Mal ein anderer Befehl, jedes Mal dieselbe Antwort."""
    s, hinweise = _s(), []
    for i in range(STAU_ENDE + 1):
        hinweise.append(s.beobachte("shell_befehl", {"befehl": f"tasklist | findstr /i {'abcdefghijklmnopqrstuvwxyz'[i % 26]}{'xyz'[i // 26]}"},
                                    f"spiel.exe {2000 + i}"))
        assert s.stau == i and s.abbruch == (i >= STAU_ENDE)
    assert "STILLSTAND" in hinweise[STAU_HINWEIS[0]]


def test_stillstand_endet_mit_neuem_wissen_oder_einer_tat():
    s = _s()
    for i in range(10):
        s.beobachte("shell_befehl", {"befehl": f"type {'abcdefghij'[i]}.txt"}, "leer")
    assert s.stau == 9
    s.beobachte("datei_lesen", {"pfad": "log.txt"}, "FEHLER: Port belegt")
    assert s.stau == 0
    for _ in range(3):
        s.beobachte("datei_lesen", {"pfad": "x.txt"}, "leer")
    s.beobachte("shell_befehl", {"befehl": "taskkill /im alt.exe"}, "Rueckgabecode: 0")
    assert s.stau == 0


def test_stillstand_fuehrt_zu_gruendlichem_denken_und_anderem_gehirn(tmp_path):
    from tests.test_sackgasse_fortschritt import _setup
    from tests._fakes import DSClient

    from assistant.providers.deepseek_provider import DeepSeekProvider

    cfg, mem, reg, ctx = _setup(tmp_path)
    try:
        prov = DeepSeekProvider(cfg, "S", reg, ctx, client=DSClient([]))
        prov._sackgasse_start(True)
        prov.kreis_hilfe_moeglich = True
        stand = []
        for i in range(STAU_HILFE + 1):
            prov._sackgasse_pruefen("shell_befehl", {"befehl": f"type {'abcdefghijklmnopqrst'[i]}.txt"}, "leer")
            stand.append((prov._kreis_eskalation(), prov.effort_override))
        assert stand[STAU_DENKEN - 1] == ("", None) and stand[STAU_DENKEN] == ("", "high") and stand[-1][0] == "hilfe"
    finally:
        mem.close()


def test_varianten_hinweis():
    s = _s()
    aus = [s.beobachte("shell_befehl", {"befehl": f"findstr /n \"knopf{'abcdefghijklmnop'[i]}\" app.js"}, f"Treffer {'x' * (i + 1)}")
           for i in range(VARIANTEN_HINWEIS[0])]
    assert aus[-1] and "fast gleiche" in aus[-1] and not any(aus[:-1]) and not s.gesperrt


@pytest.mark.parametrize("name,args,lesen,tut", [
    ("shell_befehl", {"befehl": "dir /b C:\\x 2>nul & echo ---"}, True, False),
    ("shell_befehl", {"befehl": "git log --oneline -5"}, True, False),
    ("shell_befehl", {"befehl": "cd /d \"C:\\x\" && py -3 -c \"print(open('a.html',encoding='utf-8').read()[:50])\" 2>&1"}, True, False),
    ("shell_befehl", {"befehle": ["tasklist", "type a.txt | findstr x"]}, True, False),
    ("shell_befehl", {"python": "import json; print(json.load(open('a.json'))['x'])"}, True, False),
    ("datei_lesen", {"pfad": "a"}, True, False), ("fenster", {"aktion": "liste"}, True, False),
    ("werkzeug_nutzen", {"name": "datei_lesen", "argumente": {"pfad": "a"}}, True, False),
    ("shell_befehl", {"befehl": "echo x > a.txt"}, False, True), ("shell_befehl", {"befehl": "git commit -m x"}, False, True),
    ("shell_befehl", {"befehl": "Remove-Item x"}, False, True), ("shell_befehl", {"befehl": "start \"\" spiel.exe"}, False, True),
    ("shell_befehl", {"python": "import subprocess; subprocess.run(['x'])"}, False, True),
    ("shell_befehl", {"befehl": "npm run build"}, False, True), ("shell_befehl", {"befehl": "spiel.exe --test"}, False, False),
    ("shell_befehl", {"befehl": "py -3 tools\\pruefen.py"}, False, False), ("fenster", {"aktion": "fokus"}, False, False),
    ("browser", {"aktion": "klicken", "ref": "e1"}, False, True), ("browser", {"aktion": "tabs"}, True, False),
    ("bildschirmfoto", {}, False, False), ("datei_schreiben", {"pfad": "a", "inhalt": "b"}, False, True)])
def test_einordnung(name, args, lesen, tut):
    assert (nur_lesen(name, args), aendert(name, args)) == (lesen, tut)


def test_werte_ausprobieren_ist_arbeit_auch_wenn_sich_nur_zahlen_aendern():
    s = _s()
    for i in range(60):
        assert s.beobachte("shell_befehl", {"python": f"open('k.txt','w').write('rate={i}')"}, "Rueckgabecode: 0") is None
        assert s.sperre_pruefen("shell_befehl", {"befehl": "type ergebnis.txt"}) is None
        s.beobachte("shell_befehl", {"befehl": "type ergebnis.txt"}, f"Fehler 0.{60 - i}")
    assert not s.abbruch and s.stau < 6


def test_verschachtelter_befehl_mit_uhrzeit_60_mal():
    """Aus dem Nachbau: nicht als reine Abfrage erkennbar, jedes Mal nur eine andere Uhrzeit -> trotzdem ein Kreis."""
    s, gelaufen = _s(), 0
    args = {"befehl": "powershell -Command \"pruefe.exe --id 4410 | Anzeige-Hilfe\""}
    assert not nur_lesen("shell_befehl", args)
    for i in range(60):
        if not s.sperre_pruefen("shell_befehl", args):
            gelaufen += 1
            s.beobachte("shell_befehl", args, f"18:20:{i:02d} altserver laeuft")
    assert gelaufen == ABBRUCH and s.abbruch


def test_schreiben_und_lesen_im_wechsel_ohne_wirkung():
    s = _s()
    for i in range(60):
        s.beobachte("shell_befehl", {"befehl": f"pruefe 4410 > C:\\t\\diag{i}.txt"}, "Rueckgabecode: 0")
        s.beobachte("datei_lesen", {"pfad": f"C:\\t\\diag{i}.txt"}, "(leer)")
    assert s.abbruch and not s.gesperrt


def test_am_ende_ein_ehrlicher_bericht_statt_tipp(tmp_path):
    from tests.test_sackgasse_fortschritt import _ds_erinnern, _setup
    from tests._fakes import DSClient, ds_text_chunk, ds_usage_chunk

    from assistant.brain import Brain

    cfg, mem, reg, ctx = _setup(tmp_path)
    try:
        cfg.provider.aktiv = "deepseek"
        runden = [_ds_erinnern(i, "immer_gleich") for i in range(LESE_SPERRE + NOTBREMSE)]
        client = DSClient(runden + [[ds_text_chunk("Port 7777 ist belegt, soll ich altserver beenden?"), ds_usage_chunk()]])
        b = Brain(cfg, mem, reg, ctx, client=client)
        aus = b.respond("mach das Spiel an")
        assert "Port 7777" in aus and "Gib mir kurz einen Tipp" not in aus and not b.provider.kreis_ende
        assert any("Halt: Du hast dich im Kreis" in str(m.get("content")) for m in b.provider.messages)
    finally:
        mem.close()


# ------------------------------------------------------------------------------------------- AFK
def _afk(zaehler, **kw):
    s = A.AfkSession(auftrag="x", max_rounds=50, pause_seconds=20.0, **kw)
    s.stop_event.wait = lambda *_a: False
    return s


def test_afk_haelt_bei_leerlauf_an_und_sagt_warum():
    s = _afk({})
    for i in range(A.LEERLAUF_GRENZE):
        assert s.limit_reached() == ""
        s.schritt_auswerten({"erfolg": 1})                     # nur schon Bekanntes nachgesehen
        if i < A.LEERLAUF_GRENZE - 1:
            assert "ohne etwas Neues" in s.round_prompt() and "fertig" in s.round_prompt()
    assert s.limit_reached() == "leerlauf"
    s.ended = "leerlauf"
    assert "im Kreis" in s.report()


def test_afk_arbeit_warten_und_neue_auftraege_sind_kein_leerlauf():
    s = _afk({})
    for z in ({"neu": 1}, {}, {}, {}, {"gewartet": 1}, {}, {}, {}, {"neu": 3}, {}):
        s.schritt_auswerten(z)
        assert s.limit_reached() == ""
    s.schritt_auswerten({})
    s.schritt_auswerten({})
    s.eingabe("mach noch das")
    s.schritt_auswerten({})
    assert s.leerlauf == 0 and s.limit_reached() == ""


def test_afk_pause_zaehlt_nur_echte_arbeit():
    """Regression aus 2.99: 5 s lang 'Erledigt, ich warte' schreiben galt als Arbeit -> sofort der naechste Schritt."""
    assert A._pausenlaenge(20.0, 30.0, False) == 20.0 and A._pausenlaenge(20.0, 30.0, True) == A.KURZE_PAUSE_S
    assert A._pausenlaenge(20.0, 30.0) == A.KURZE_PAUSE_S


def test_neuheit_ueber_afk_schritte_hinweg(tmp_path):
    from tests.test_sackgasse_fortschritt import _setup
    from tests._fakes import DSClient

    from assistant.providers.deepseek_provider import DeepSeekProvider

    cfg, mem, reg, ctx = _setup(tmp_path)
    try:
        prov = DeepSeekProvider(cfg, "S", reg, ctx, client=DSClient([]))
        ctx.extra["afk_session"] = SimpleNamespace(gesehen=set())
        stand = []
        for schritt in range(3):
            ctx.extra["runde_zaehler"] = {}
            prov._sackgasse_start(True)
            for name, args, aus in (("shell_befehl", {"befehl": "dir"}, f"{schritt} Dateien"), ("abwesenheit", {"text": str(schritt)}, "ok"),
                                    ("shell_befehl", {"befehl": "Start-Sleep 5"}, "0")):
                prov._sackgasse_pruefen(name, args, aus)
            stand.append(dict(ctx.extra["runde_zaehler"]))
        assert stand == [{"neu": 1, "gewartet": 1}, {"gewartet": 1}, {"gewartet": 1}]
    finally:
        mem.close()


def test_gruendliches_denken_endet_wenn_nova_wieder_frei_ist(tmp_path):
    from tests.test_sackgasse_fortschritt import _setup
    from tests._fakes import DSClient

    from assistant.providers.deepseek_provider import DeepSeekProvider

    cfg, mem, reg, ctx = _setup(tmp_path)
    try:
        prov = DeepSeekProvider(cfg, "S", reg, ctx, client=DSClient([]))
        prov.effort_override = "low"
        prov._sackgasse_start(True)
        for _ in range(LESE_SPERRE):
            prov._sackgasse_pruefen("shell_befehl", PROZESS, "gleich")
        for _ in range(2):
            assert prov._sackgasse_gesperrt("shell_befehl", PROZESS)
        prov._kreis_eskalation()
        assert prov.effort_override == "high"
        for i in range(3):
            prov._sackgasse_pruefen("datei_schreiben", {"pfad": f"{i}", "inhalt": "x"}, f"Erstellt {i}")
        prov._kreis_eskalation()
        assert prov.effort_override == "low"
    finally:
        mem.close()
