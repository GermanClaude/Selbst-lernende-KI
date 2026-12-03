"""Aenderungsjournal mit Rueckgaengig (Auftrag 8, P1.4).

Abnahme laut Auftrag: eine Datei aendern, zuruecknehmen, Inhalt ist byte-gleich. Geprueft werden
die reine Journal-Logik und das Zusammenspiel mit den Datei-Werkzeugen (schreiben, bearbeiten,
loeschen). Wichtig: Es wird nie etwas hart geloescht - der alte Stand liegt in der Sicherung.
"""
from assistant import journal
from assistant.config import PermissionSettings
from assistant.permissions import PermissionManager
from assistant.tools import build_registry, ToolContext


def _ctx(tmp_path, **kw):
    defaults = dict(safe_mode=False, auto_confirm=True, use_quarantine=True)
    defaults.update(kw)
    pm = PermissionManager(PermissionSettings(**defaults), tmp_path, confirm_fn=lambda m, r: True)
    return ToolContext(permissions=pm, memory=None), pm


# -- reine Logik ------------------------------------------------------------------

def test_aufzeichnen_und_lesen(tmp_path):
    j = journal.Journal(tmp_path)
    e = j.aufzeichnen(tmp_path / "a.txt", "schreiben", "Test", None, b"neu")
    assert e["nr"] == 1
    assert e["groesse_vorher"] is None and e["groesse_nachher"] == 3
    assert e["sha_nachher"] == journal._sha(b"neu")
    assert [x["nr"] for x in j.eintraege()] == [1]


def test_nummern_steigen(tmp_path):
    j = journal.Journal(tmp_path)
    j.aufzeichnen(tmp_path / "a", "schreiben", "", None, b"1")
    j.aufzeichnen(tmp_path / "b", "schreiben", "", None, b"2")
    assert [e["nr"] for e in j.eintraege()] == [1, 2]


def test_zurueck_stellt_byte_genau_wieder_her(tmp_path):
    ziel = tmp_path / "a.txt"
    ziel.write_bytes(b"ALT-Inhalt\x00\xff")           # auch Nicht-Text muss byte-genau zurueckkommen
    j = journal.Journal(tmp_path)
    vorher = ziel.read_bytes()
    ziel.write_bytes(b"NEU")
    j.aufzeichnen(ziel, "bearbeiten", "geaendert", vorher, b"NEU")
    res = j.zurueck(1)
    assert res["ok"] and res["byte_gleich"]
    assert ziel.read_bytes() == b"ALT-Inhalt\x00\xff"


def test_zurueck_einer_neuanlage_entfernt_datei_ohne_hartes_loeschen(tmp_path):
    ziel = tmp_path / "neu.txt"
    ziel.write_bytes(b"frisch")
    j = journal.Journal(tmp_path)
    j.aufzeichnen(ziel, "schreiben", "neu angelegt", None, b"frisch")   # vorher = None -> Neuanlage
    res = j.zurueck(1)
    assert res["ok"] and not res["byte_gleich"]
    assert not ziel.exists()                          # entfernt ...
    gesichert = list((tmp_path / journal.ORDNER / "sicherungen").glob("entfernt_*"))
    assert gesichert and gesichert[0].read_bytes() == b"frisch"   # ... aber nicht vernichtet


def test_zurueck_ist_selbst_protokolliert(tmp_path):
    ziel = tmp_path / "a.txt"
    ziel.write_bytes(b"alt")
    j = journal.Journal(tmp_path)
    j.aufzeichnen(ziel, "bearbeiten", "x", b"alt", b"neu")
    j.zurueck(1)
    assert len(j.eintraege()) == 2                     # das Rueckgaengig bekommt eine eigene Nummer


def test_unbekannte_nummer_wirft(tmp_path):
    j = journal.Journal(tmp_path)
    try:
        j.zurueck(99)
    except journal.JournalFehler:
        return
    raise AssertionError("JournalFehler erwartet")


def test_protokolliere_ist_fehlertolerant():
    # Darf bei einer kaputten Wurzel keinen Fehler werfen (Protokoll ist Beiwerk, nie der Abbruchgrund).
    journal.protokolliere(None, "x", "schreiben", "", None, b"a")   # wirft nicht


# -- Zusammenspiel mit den Datei-Werkzeugen (Abnahme) -----------------------------

def test_schreiben_bearbeiten_zuruecknehmen_byte_gleich(tmp_path):
    reg = build_registry()
    ctx, pm = _ctx(tmp_path)
    reg.execute(ctx, "datei_schreiben", {"pfad": "doku.txt", "inhalt": "Erste Fassung"})
    reg.execute(ctx, "datei_bearbeiten",
                {"pfad": "doku.txt", "suchen": "Erste", "ersetzen": "Zweite"})
    assert (tmp_path / "doku.txt").read_text(encoding="utf-8") == "Zweite Fassung"

    j = journal.Journal(pm.workspace_root)
    eintraege = j.eintraege()
    assert [e["aktion"] for e in eintraege] == ["schreiben", "bearbeiten"]
    # Die Bearbeitung zuruecknehmen -> wieder "Erste Fassung", byte-genau.
    bearbeiten_nr = eintraege[-1]["nr"]
    res = j.zurueck(bearbeiten_nr)
    assert res["byte_gleich"]
    assert (tmp_path / "doku.txt").read_bytes() == "Erste Fassung".encode("utf-8")


def test_loeschen_wird_protokolliert_und_ist_umkehrbar(tmp_path):
    reg = build_registry()
    ctx, pm = _ctx(tmp_path, use_quarantine=False)   # hart loeschen -> Journal muss trotzdem retten
    reg.execute(ctx, "datei_schreiben", {"pfad": "weg.txt", "inhalt": "wichtig"})
    reg.execute(ctx, "datei_loeschen", {"pfad": "weg.txt"})
    assert not (tmp_path / "weg.txt").exists()

    j = journal.Journal(pm.workspace_root)
    loeschen = [e for e in j.eintraege() if e["aktion"] == "loeschen"]
    assert loeschen and loeschen[-1]["groesse_vorher"] == len("wichtig")
    res = j.zurueck(loeschen[-1]["nr"])
    assert res["byte_gleich"]
    assert (tmp_path / "weg.txt").read_bytes() == b"wichtig"   # trotz hartem Loeschen zurueckgeholt


def test_neue_datei_zuruecknehmen_ueber_werkzeuge(tmp_path):
    reg = build_registry()
    ctx, pm = _ctx(tmp_path)
    reg.execute(ctx, "datei_schreiben", {"pfad": "frisch.txt", "inhalt": "neu"})
    j = journal.Journal(pm.workspace_root)
    nr = j.eintraege()[-1]["nr"]
    j.zurueck(nr)
    assert not (tmp_path / "frisch.txt").exists()     # Neuanlage rueckgaengig -> Datei wieder weg
