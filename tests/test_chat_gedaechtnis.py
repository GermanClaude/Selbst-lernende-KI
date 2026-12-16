"""Chat-Gedaechtnis (Owner-Wunsch 16.12.2026): Nova kennt kurz die ANDEREN Chats und Entwickler-Team-Laeufe, schlaegt
vor weiterzumachen, liest/sucht per Werkzeug und vergisst einen Chat per Titel (der Chat selbst bleibt).
Nur tmp_path, kein Modell, kein Netz."""
from __future__ import annotations

from types import SimpleNamespace

from assistant import chat_gedaechtnis as cg, gespraeche
from assistant.memory import Memory
from assistant.tools.base import ToolContext
from assistant.tools.memory_tools import ChatVerlaufTool


def _chat(root, titel, du, nova=""):
    fid = gespraeche.neu(root, "claude", titel)
    anzeige = [{"role": "user", "text": t} for t in du]
    if nova:
        anzeige.append({"role": "assistant", "text": nova})
    gespraeche.sichern(root, fid, "claude", [], anzeige)
    return fid


def _cfg(root, ws=None, an=True):
    return SimpleNamespace(project_root=root, workspace_path=ws,
                           conversation=SimpleNamespace(chat_gedaechtnis=an))


def _pm():
    return SimpleNamespace(require=lambda *a, **k: None, away=False, afk_darf_loeschen=lambda: False)


def test_prompt_kennt_andere_chats_aber_nicht_den_aktuellen(tmp_path):
    a = _chat(tmp_path, "Steuererklaerung 2026", ["Hilf mir mit der Steuer", "Was ist mit Werbungskosten?"],
              "Die Werbungskosten tr\u00e4gst du in Anlage N ein.")
    b = _chat(tmp_path, "Discord-Bot", ["Bau mir einen Discord-Bot in Python"])
    block = cg.prompt_block(_cfg(tmp_path), aktiver_faden=b)
    assert "Steuererklaerung 2026" in block and "Werbungskosten" in block and "Anlage N" in block
    assert "Discord-Bot" not in block
    assert "weiterzumachen" in block
    assert cg.prompt_block(_cfg(tmp_path, an=False)) == ""           # abschaltbar
    assert a


def test_team_berichte_stehen_drin(tmp_path):
    ws = tmp_path / "ws"
    (ws / "Entwickler-Team").mkdir(parents=True)
    (ws / "Entwickler-Team" / "2026-12-16 10-00 Login.md").write_text(
        "# Entwickler-Team\n\nAufgabe: Login-Seite fuer die Shop-App bauen\n\nGehirne: claude\n", encoding="utf-8")
    block = cg.prompt_block(_cfg(tmp_path, ws))
    assert "Entwickler-Team" in block and "Login-Seite fuer die Shop-App" in block


def test_vergessen_per_titel_nimmt_chat_und_seine_episoden_raus(tmp_path):
    fid = _chat(tmp_path, "Geheimprojekt Lara", ["Ich plane eine Ueberraschung fuer Lara"])
    andere = _chat(tmp_path, "Einkauf", ["Milch und Brot"])
    mem = Memory(tmp_path / "m.db")
    mem.faden_fn = lambda: fid
    mem.add_episode("Wir haben die Ueberraschung fuer Lara geplant.")
    mem.faden_fn = lambda: andere
    mem.add_episode("Einkaufsliste besprochen.")
    ctx = ToolContext(permissions=_pm(), memory=mem, extra={"app_root": tmp_path})
    t = ChatVerlaufTool()
    out = t.run(ctx, "vergessen", titel="geheimprojekt")
    assert "aus deinem Gedaechtnis" in out and "1 Zusammenfassung" in out
    assert "Lara" not in cg.prompt_block(_cfg(tmp_path))
    assert mem.recent_episodes() == ["Einkaufsliste besprochen."]
    assert any(e["id"] == fid for e in gespraeche.liste(tmp_path)["liste"])          # der Chat selbst bleibt
    assert t.run(ctx, "suchen", stichwort="Lara").startswith("Nichts")
    assert "wieder" in t.run(ctx, "erinnern", titel="Geheimprojekt Lara")
    assert "Lara" in cg.prompt_block(_cfg(tmp_path))


def test_lesen_suchen_liste_und_mehrdeutig(tmp_path):
    _chat(tmp_path, "Shop-App Login", ["Bau die Login-Seite", "Jetzt mit Passwort vergessen"], "Fertig, Tests gruen.")
    _chat(tmp_path, "Shop-App Warenkorb", ["Warenkorb mit Rabattcode"])
    ctx = ToolContext(permissions=_pm(), memory=None, extra={"app_root": tmp_path})
    t = ChatVerlaufTool()
    assert "Mehrere Chats passen" in t.run(ctx, "lesen", titel="Shop-App")
    text = t.run(ctx, "lesen", titel="login")
    assert "Er: Bau die Login-Seite" in text and "Du: Fertig, Tests gruen." in text
    assert "Rabattcode" in t.run(ctx, "suchen", stichwort="rabatt")
    liste = t.run(ctx, "liste")
    assert "Shop-App Login" in liste and "Shop-App Warenkorb" in liste
    assert "Keinen Chat" in t.run(ctx, "lesen", titel="gibtsnicht")


def test_im_afk_wird_nichts_vergessen(tmp_path):
    _chat(tmp_path, "Urlaub", ["Wohin im Sommer?"])
    pm = _pm()
    pm.away = True
    ctx = ToolContext(permissions=pm, memory=None, extra={"app_root": tmp_path})
    assert "AFK" in ChatVerlaufTool().run(ctx, "vergessen", titel="Urlaub")
    assert not gespraeche.liste(tmp_path)["liste"][0]["vergessen"]


def test_alte_datenbank_bekommt_die_spalte(tmp_path):
    import sqlite3

    db = tmp_path / "alt.db"
    con = sqlite3.connect(db)
    con.execute("CREATE TABLE episodes (id INTEGER PRIMARY KEY AUTOINCREMENT, summary TEXT NOT NULL, "
                "created_at REAL NOT NULL)")
    con.execute("INSERT INTO episodes (summary, created_at) VALUES ('alt', 1)")
    con.commit()
    con.close()
    mem = Memory(db)
    assert mem.recent_episodes() == ["alt"]
    assert mem.episoden_vergessen("") == 0


def test_befehl_chatvergessen(tmp_path, capsys):
    from assistant.config import load_config
    from assistant.ui import cli as cli_mod

    (tmp_path / "config").mkdir()
    _chat(tmp_path, "Bewerbung Firma X", ["Schreib mir ein Anschreiben"])
    c = cli_mod.CLI.__new__(cli_mod.CLI)
    c.config = load_config(tmp_path)
    c.brain = SimpleNamespace(memory=None, prompt_auffrischen=lambda: None)
    c._chat_vergessen_command("Bewerbung")
    assert "Vergessen" in capsys.readouterr().out
    assert gespraeche.liste(tmp_path)["liste"][0]["vergessen"] is True
