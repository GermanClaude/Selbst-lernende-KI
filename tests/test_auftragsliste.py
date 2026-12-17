"""Auftragsliste (17.12.2026): Strichliste ueber Neustarts, vom Menschen Gestrichenes bleibt gestrichen,
Erinnern alle N Nachrichten, Zwischenstaende, /liste vom Handy, Gedaechtnis abschaltbar. Ohne Netz."""
from __future__ import annotations

import pytest

from assistant.auftragsliste import AuftragFehler, Auftragsliste
from assistant.config import load_config
from assistant.tools import ToolContext
from assistant.tools.auftragsliste_tool import AuftragslisteTool


class _Rechte:
    def require(self, *_a, **_k):
        return True


def test_anlegen_abhaken_und_nach_neustart_noch_da(tmp_path):
    l = Auftragsliste(tmp_path)
    a = l.anlegen("Website umbauen", ["Logo tauschen", "Impressum pruefen", "Bilder verkleinern"])
    l.punkt_setzen(a["id"], "1", "erledigt")
    l.punkt_setzen("Website umbauen", "Impressum", "in_arbeit")
    neu = Auftragsliste(tmp_path)                         # Neustart: alles noch da
    b = neu.offene()[0]
    assert [p["status"] for p in b["punkte"]] == ["erledigt", "in_arbeit", "offen"] and b["status"] == "in_arbeit"
    neu.punkt_setzen(b["id"], "Impressum pruefen", "erledigt")
    neu.punkt_setzen(b["id"], "Bilder verkleinern", "erledigt")
    assert neu.offene() == [] and neu.daten["auftraege"][0]["status"] == "erledigt"   # alles abgehakt = fertig


def test_vom_menschen_gestrichen_kommt_nicht_wieder(tmp_path):
    l = Auftragsliste(tmp_path)
    a = l.anlegen("Steuer 2026", ["Belege scannen", "Fahrtkosten ausrechnen"])
    l.punkt_setzen(a["id"], "Fahrtkosten", "gestrichen", von="mensch", grund="unnoetig")
    with pytest.raises(AuftragFehler, match="gestrichen"):
        l.punkt_dazu(a["id"], "Fahrtkosten ausrechnen")
    # beim Anlegen/Ergaenzen still uebersprungen, auch nach Neustart
    Auftragsliste(tmp_path).anlegen("Steuer 2026", ["Fahrtkosten ausrechnen", "Spenden eintragen"])
    texte = [p["text"] for p in Auftragsliste(tmp_path).offene()[0]["punkte"]]
    assert texte.count("Fahrtkosten ausrechnen") == 1 and "Spenden eintragen" in texte
    l2 = Auftragsliste(tmp_path)
    l2.auftrag_setzen("Steuer 2026", "gestrichen", von="mensch", grund="macht der Steuerberater")
    with pytest.raises(AuftragFehler, match="Steuerberater"):
        l2.anlegen("Steuer 2026")
    assert "NICHT wieder aufnehmen" in Auftragsliste(tmp_path).hinweis_text() or not Auftragsliste(tmp_path).offene()
    # Was NOVA streicht, darf sie spaeter wieder aufnehmen (nur der Mensch hat das letzte Wort)
    b = l2.anlegen("Backup", ["Fotos sichern"])
    l2.punkt_setzen(b["id"], "Fotos sichern", "gestrichen", von="nova")
    assert l2.punkt_dazu(b["id"], "Videos sichern")["text"] == "Videos sichern"


def test_erinnern_hoechstens_alle_n_nachrichten(tmp_path):
    l = Auftragsliste(tmp_path)
    assert not l.erinnern_faellig(10)                     # nichts offen: nie
    l.anlegen("Mails sortieren", ["Spam weg"])
    faellig = [l.erinnern_faellig(10) for _ in range(25)]
    assert faellig.count(True) == 2 and faellig[9] and faellig[19]
    l.neu_erinnern()                                      # Mensch hat etwas geaendert -> gleich beim naechsten Mal
    assert l.erinnern_faellig(10)
    assert not any(l.erinnern_faellig(0) for _ in range(5))   # 0 = aus


def test_texte_fuer_gehirn_handy_und_zwischenstand(tmp_path):
    l = Auftragsliste(tmp_path)
    a = l.anlegen("Spiel bauen", ["Level 1", "Gegner", "Soundtrack"])
    l.punkt_setzen(a["id"], "Level 1", "erledigt")
    l.punkt_setzen(a["id"], "Gegner", "in_arbeit")
    l.punkt_setzen(a["id"], "Soundtrack", "geplant")
    l.stand(a["id"], "Level 1 steht, Gegner-KI halb fertig.")
    h = l.hinweis_text()
    assert "Spiel bauen" in h and "[in_arbeit] Gegner" in h and "Level 1 steht" in h and "[erledigt]" not in h
    z = l.zwischenstand_text(a)
    assert "erledigt (1): Level 1" in z and "gerade: Gegner" in z and "geplant: Soundtrack" in z
    assert "Spiel bauen" in l.uebersicht_text() and "\u2705 Level 1" in l.uebersicht_text()


def test_kaputte_datei_wird_aufgehoben_nicht_ueberschrieben(tmp_path):
    (tmp_path / "data").mkdir()
    (tmp_path / "data" / "auftragsliste.json").write_text("{kaputt", encoding="utf-8")
    l = Auftragsliste(tmp_path)
    assert l.offene() == [] and (tmp_path / "data" / "auftragsliste.kaputt.json").is_file()


def test_werkzeug_fuer_das_gehirn(tmp_path):
    l = Auftragsliste(tmp_path)
    ctx = ToolContext(permissions=_Rechte(), extra={"auftragsliste": l})
    t = AuftragslisteTool()
    r = t.run(ctx, "anlegen", titel="Umzug", punkte=["Kartons", "Ummelden"])
    assert "Umzug" in r and "Kartons" in r
    assert "erledigt" in t.run(ctx, "punkt_status", punkt="Kartons", status="erledigt")
    assert "festgehalten" in t.run(ctx, "stand", text="Kartons gepackt.")
    assert "Ummelden" in t.run(ctx, "liste")
    l.punkt_setzen("Umzug", "Ummelden", "gestrichen", von="mensch", grund="schon erledigt")
    assert "gestrichen" in t.run(ctx, "punkt_dazu", text="Ummelden")
    ctx.extra["auftragsliste_aus"] = lambda: True
    assert "ausgeschaltet" in t.run(ctx, "liste")


def _ctl(tmp_path):
    from assistant.app.controller import AppController

    cfg = load_config(tmp_path)
    cfg.update.modus = "aus"
    return AppController(cfg, lambda *_: None)


def test_controller_erinnert_meldet_zwischenstaende_und_liste_vom_handy(tmp_path, monkeypatch):
    ctl = _ctl(tmp_path)
    try:
        handy = []
        monkeypatch.setattr(ctl, "_dauer_handy", lambda text: handy.append(text))
        assert ctl._mit_auftraege_hinweis("hallo", None) is None          # nichts offen
        a = ctl.auftraege.anlegen("Fotos sortieren", ["Urlaub 2025", "Doppelte loeschen"])
        texte = [ctl._mit_auftraege_hinweis(f"n{i}", None) for i in range(10)]
        assert texte[:9] == [None] * 9 and "Fotos sortieren" in texte[9] and texte[9].endswith("n9")
        assert "Urlaub 2025" in ctl._mit_auftraege_hinweis("", "AFK-Runde", afk=True)   # AFK: jede Runde
        # Zwischenstaende: aus -> nichts; telegram -> gedrosselt aufs Handy; Abschluss immer
        ctl.auftraege.stand(a["id"], "Halb durch")
        assert handy == []
        ctl.config.conversation.zwischenstaende = "telegram"
        ctl.auftraege.stand(a["id"], "Urlaub fertig")
        ctl.auftraege.stand(a["id"], "noch einer")               # gedrosselt (5 min)
        assert len(handy) == 1 and "Urlaub fertig" in handy[0]
        ctl.auftraege.punkt_setzen(a["id"], "1", "erledigt")
        ctl.auftraege.punkt_setzen(a["id"], "2", "erledigt")      # -> fertig: kommt immer
        assert len(handy) == 2 and "Fertig" in handy[1]
        ctl.auftraege.anlegen("Rechnungen", ["Strom"])
        assert "Rechnungen" in ctl._auftraege_handy_befehl("/liste") and ctl._auftraege_handy_befehl("hallo") is None
        # Mensch streicht im Reiter -> gemerkt, Nova bekommt es beim naechsten Mal mit
        r = ctl.auftraege_aktion({"aktion": "punkt_streichen", "auftrag": "Rechnungen", "punkt": "Strom",
                                  "grund": "laeuft per Lastschrift"})
        assert r["ok"] and r["gestrichen"][0]["von"] == "mensch"
        assert ctl.auftraege_aktion({"aktion": "gibtsnicht"})["ok"] is False
    finally:
        ctl.shutdown()


def test_auftragsliste_aus_und_start_erinnerung(tmp_path):
    ctl = _ctl(tmp_path)
    try:
        ctl.auftraege.anlegen("Garage aufraeumen", ["Werkzeug sortieren"])
        hinweise = []
        ctl._notice = lambda text, level="info", **k: hinweise.append(text)
        ctl._auftraege_beim_start()
        assert hinweise and "Garage aufraeumen" in hinweise[0]
        ctl.config.conversation.auftragsliste = False
        assert ctl._mit_auftraege_hinweis("x", None, afk=True) is None
        assert ctl._auftraege_handy_befehl("/liste") == "Die Auftragsliste ist ausgeschaltet."
    finally:
        ctl.shutdown()


def test_gedaechtnis_abschaltbar(tmp_path):
    from assistant.memory import Memory
    from assistant.personality import build_system_prompt
    from assistant.tools.memory_tools import RememberTool

    cfg = load_config(tmp_path)
    mem = Memory(str(tmp_path / "m.sqlite3"))
    mem.remember("Mag gruenen Tee", "vorliebe", 5)
    assert "gruenen Tee" in build_system_prompt(cfg, mem)
    cfg.memory.aktiv = False
    assert "gruenen Tee" not in build_system_prompt(cfg, mem)
    ctx = ToolContext(permissions=_Rechte(), memory=mem, extra={"gedaechtnis_aus": lambda: True})
    assert "ausgeschaltet" in RememberTool().run(ctx, "Neuer Fakt")
    from assistant import einstellungen

    assert any(e["section"] == "memory" and e["key"] == "aktiv" for e in einstellungen.lesen(cfg))


def test_mehrere_auftraege_bekommen_sofort_den_strichlisten_hinweis(tmp_path):
    from assistant.auftragsliste import mehrere_auftraege

    assert mehrere_auftraege("Ich gehe schlafen. Bitte: 1) Wetter pruefen 2) Liste schreiben 3) rechnen")
    assert mehrere_auftraege("Kannst du ueber Nacht die Fotos sortieren und die Mails beantworten?")
    assert mehrere_auftraege("Mach bitte:\n- Logo tauschen\n- Impressum pruefen")
    assert not mehrere_auftraege("Was ist 2+2?") and not mehrere_auftraege("Hallo, wie geht es dir heute so?")
    ctl = _ctl(tmp_path)
    try:
        t = ctl._mit_auftraege_hinweis("Ueber Nacht: 1) A erledigen 2) B erledigen", None)
        assert t and "ZUERST" in t and t.endswith("B erledigen")
        assert "AFK-Zeit" in ctl._mit_auftraege_hinweis("", "Runde 1", afk=True)
    finally:
        ctl.shutdown()
