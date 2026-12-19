from assistant.config import PermissionSettings
from assistant.permissions import PermissionManager
from assistant.tools import build_registry, ToolContext


def _ctx(tmp_path, **kw):
    defaults = dict(safe_mode=False, auto_confirm=True, use_quarantine=True)
    defaults.update(kw)
    pm = PermissionManager(PermissionSettings(**defaults), tmp_path, confirm_fn=lambda m, r: True)
    return ToolContext(permissions=pm, memory=None), pm


def test_write_read_roundtrip(tmp_path):
    reg = build_registry()
    ctx, _ = _ctx(tmp_path)
    out, err = reg.execute(ctx, "datei_schreiben", {"pfad": "notiz.txt", "inhalt": "Hallo Welt"})
    assert not err and "Erstellt" in out
    out, err = reg.execute(ctx, "datei_lesen", {"pfad": "notiz.txt"})
    assert not err and "Hallo Welt" in out


def test_edit_requires_unique_match(tmp_path):
    reg = build_registry()
    ctx, _ = _ctx(tmp_path)
    reg.execute(ctx, "datei_schreiben", {"pfad": "a.txt", "inhalt": "x x x"})
    out, err = reg.execute(ctx, "datei_bearbeiten", {"pfad": "a.txt", "suchen": "x", "ersetzen": "y"})
    assert "eindeutig" in out or "-mal" in out  # nicht eindeutig -> abgelehnt


def test_edit_success(tmp_path):
    reg = build_registry()
    ctx, _ = _ctx(tmp_path)
    reg.execute(ctx, "datei_schreiben", {"pfad": "b.txt", "inhalt": "Hallo NAME!"})
    out, err = reg.execute(ctx, "datei_bearbeiten", {"pfad": "b.txt", "suchen": "NAME", "ersetzen": "Welt"})
    assert not err
    out, _ = reg.execute(ctx, "datei_lesen", {"pfad": "b.txt"})
    assert "Hallo Welt!" in out


def test_delete_goes_to_quarantine(tmp_path):
    reg = build_registry()
    ctx, pm = _ctx(tmp_path, use_quarantine=True)
    reg.execute(ctx, "datei_schreiben", {"pfad": "weg.txt", "inhalt": "data"})
    out, err = reg.execute(ctx, "datei_loeschen", {"pfad": "weg.txt"})
    assert not err and "Quarantaene" in out
    assert not (tmp_path / "weg.txt").exists()
    assert (tmp_path / ".papierkorb").exists()


def test_delete_blocked_in_safe_mode(tmp_path):
    reg = build_registry()
    ctx, _ = _ctx(tmp_path, safe_mode=True, auto_confirm=False)
    reg.execute(ctx, "datei_schreiben", {"pfad": "x.txt", "inhalt": "data"})
    # Schreiben braucht MODERATE; in safe_mode ist nur DANGEROUS gesperrt,
    # aber auto_confirm=False -> confirm_fn=True erlaubt es. Loeschen ist DANGEROUS.
    out, err = reg.execute(ctx, "datei_loeschen", {"pfad": "x.txt"})
    assert "Safe Mode" in out


def test_list_dir(tmp_path):
    reg = build_registry()
    ctx, _ = _ctx(tmp_path)
    reg.execute(ctx, "datei_schreiben", {"pfad": "eins.txt", "inhalt": "1"})
    out, err = reg.execute(ctx, "ordner_auflisten", {"pfad": "."})
    assert not err and "eins.txt" in out


def test_unknown_tool(tmp_path):
    reg = build_registry()
    ctx, _ = _ctx(tmp_path)
    out, err = reg.execute(ctx, "gibt_es_nicht", {})
    assert err and "Unbekannt" in out


def test_read_long_file_in_sections(tmp_path):
    reg = build_registry()
    ctx, _ = _ctx(tmp_path)
    (tmp_path / "lang.txt").write_text("\n".join(f"Zeile {i}" for i in range(1, 3001)), encoding="utf-8", newline="\n")
    out, err = reg.execute(ctx, "datei_lesen", {"pfad": "lang.txt"})
    assert not err and "Zeilen 1-1500 von 3000" in out and "ab_zeile=1501" in out
    assert "Zeile 1500\n" in out and "Zeile 1501" not in out
    out, err = reg.execute(ctx, "datei_lesen", {"pfad": "lang.txt", "ab_zeile": 2901})
    assert "Zeilen 2901-3000 von 3000" in out and "Zeile 3000" in out and "Ende der Datei" in out
    out, _ = reg.execute(ctx, "datei_lesen", {"pfad": "lang.txt", "ab_zeile": 5000})
    assert "nur 3000 Zeilen" in out


def test_write_append(tmp_path):
    reg = build_registry()
    ctx, _ = _ctx(tmp_path)
    reg.execute(ctx, "datei_schreiben", {"pfad": "teile.py", "inhalt": "teil1\n"})
    out, err = reg.execute(ctx, "datei_schreiben", {"pfad": "teile.py", "inhalt": "teil2\n", "anhaengen": True})
    assert not err and "Angehaengt" in out
    assert (tmp_path / "teile.py").read_text(encoding="utf-8") == "teil1\nteil2\n"


def test_read_very_long_line_is_marked(tmp_path):
    reg = build_registry()
    ctx, _ = _ctx(tmp_path)
    (tmp_path / "data.json").write_text('{"a": "' + "x" * 100_000 + '"}', encoding="utf-8")
    out, err = reg.execute(ctx, "datei_lesen", {"pfad": "data.json"})
    assert not err and "Zeile gekuerzt" in out and "Zeile 1 hat 100009 Zeichen" in out
    assert not out.startswith("Inhalt von data.json:\n")  # nicht als vollstaendig ausgeben


def test_list_dir_kappt_lange_ordner(tmp_path):
    # Mehr als 100 Eintraege -> gekappt mit ehrlichem Hinweis (Token sparen, Auftrag 9).
    reg = build_registry()
    ctx, _ = _ctx(tmp_path)
    for i in range(130):
        (tmp_path / f"datei_{i:03}.txt").write_text("x", encoding="utf-8")
    out, err = reg.execute(ctx, "ordner_auflisten", {"pfad": "."})
    assert not err
    assert "weitere von 130" in out                 # Rest-Hinweis
    assert out.count("datei_") == 100               # genau 100 gezeigt
