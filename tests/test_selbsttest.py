"""Code-Selbsttest (Auftrag 9, Schritt 4): pytest in einem eigenen Prozess, kurze Zusammenfassung.

Geprueft: das Auslesen der pytest-Schlusszeile, die Zusammenfassung, der Fall 'keine Tests' und ein
echter (schneller) Lauf gegen eine einzelne Testdatei.
"""
from pathlib import Path

from assistant import selbsttest


def test_zahlen_aus_schlusszeile():
    z = selbsttest._zahlen("=== 3 failed, 120 passed, 2 skipped in 1.2s ===")
    assert z == {"bestanden": 120, "fehlgeschlagen": 3, "uebersprungen": 2, "fehler": 0}
    z2 = selbsttest._zahlen("42 passed in 0.5s")
    assert z2["bestanden"] == 42 and z2["fehlgeschlagen"] == 0


def test_fehlgeschlagene_namen():
    ausgabe = "FAILED tests/test_x.py::test_a - AssertionError\nFAILED tests/test_y.py::test_b - X\nok"
    namen = selbsttest._fehlgeschlagene_namen(ausgabe)
    assert namen == ["tests/test_x.py::test_a", "tests/test_y.py::test_b"]


def test_zusammenfassung_gruen_und_rot():
    gruen = selbsttest.zusammenfassung({"ok": True, "gruen": True, "bestanden": 10, "fehlgeschlagen": 0,
                                        "fehler": 0, "uebersprungen": 1, "dauer_s": 2.0})
    assert "gruen" in gruen and "10 bestanden" in gruen
    rot = selbsttest.zusammenfassung({"ok": True, "gruen": False, "bestanden": 8, "fehlgeschlagen": 2,
                                      "fehler": 0, "uebersprungen": 0, "dauer_s": 1.0,
                                      "fehlgeschlagene": ["tests/test_x.py::test_a"]})
    assert "PROBLEMEN" in rot and "2 FEHLGESCHLAGEN" in rot and "test_a" in rot


def test_keine_tests(tmp_path):
    e = selbsttest.laufen(tmp_path)        # kein 'tests'-Ordner
    assert e["ok"] is False and e["grund"] == "keine_tests"


def test_echter_lauf_gegen_eine_datei():
    # Laeuft die echte Testsammlung gegen EINE schnelle Datei -> sollte gruen sein.
    root = Path(__file__).resolve().parent.parent
    e = selbsttest.laufen(root, bereich="tests/test_rechnungszettel.py", timeout=120)
    assert e["ok"] is True and e["gruen"] is True and e["bestanden"] > 0 and e["fehlgeschlagen"] == 0


def test_bereich_nur_sichere_argumente():
    # Nur Test-Pfade UNTER tests/ und '-k <stichwort>' sind erlaubt. Alles andere -> None (abgelehnt),
    # sonst koennte '--basetemp=<ordner>' diesen Ordner loeschen oder '-p boese' fremden Code laden.
    root = Path(__file__).resolve().parent.parent
    assert selbsttest._sichere_bereich_args("", root) == []
    assert selbsttest._sichere_bereich_args("tests/test_x.py", root) == ["tests/test_x.py"]
    assert selbsttest._sichere_bereich_args("tests/test_x.py::test_a", root) == ["tests/test_x.py::test_a"]
    assert selbsttest._sichere_bereich_args("-k rechnung", root) == ["-k", "rechnung"]
    for boese in ("--basetemp=/weg", "-p boeses_plugin", "../conftest.py", "/etc/passwd",
                  "-k boese;rm", "tests/../assistant/__init__.py"):
        assert selbsttest._sichere_bereich_args(boese, root) is None, boese


def test_laufen_lehnt_unsicheren_bereich_ab(tmp_path):
    (tmp_path / "tests").mkdir()
    e = selbsttest.laufen(tmp_path, bereich="--basetemp=/weg")
    assert e["ok"] is False and e["grund"] == "ungueltiger_bereich"
