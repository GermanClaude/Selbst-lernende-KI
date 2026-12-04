"""Ausfuehrliche System-Details fuers Feedback (Bauteile + installierte Software).

Reine Logik: die Hardware-Daten werden als fertiges dict bzw. ueber ein gefaketes 'lauf'
eingespeist, die Software-Liste direkt. Kein echter PowerShell-/Registry-Zugriff in der Suite.
"""
import json

from assistant import systeminfo as S


# -- Hardware ----------------------------------------------------------------
_DATEN = {
    "cpu": [{"Name": "AMD Ryzen 7 5800X", "NumberOfCores": 8, "NumberOfLogicalProcessors": 16}],
    "board": [{"Manufacturer": "ASUSTeK", "Product": "TUF GAMING B550"}],
    "ram": [{"Capacity": "17179869184", "Speed": 3200, "Manufacturer": "Corsair"},
            {"Capacity": 17179869184, "Speed": 3200, "Manufacturer": "Corsair"}],
    "gpu": [{"Name": "NVIDIA GeForce RTX 3070", "DriverVersion": "31.0.15.3161"}],
    "disks": [{"Model": "Samsung SSD 980", "Size": "1000204886016", "MediaType": "Fixed hard disk media"}],
}


def test_hardware_bericht_aus_daten():
    t = S.hardware_bericht(daten=_DATEN)
    assert "Prozessor: AMD Ryzen 7 5800X - 8 Kerne, 16 Threads" in t
    assert "Mainboard: ASUSTeK TUF GAMING B550" in t
    assert "Arbeitsspeicher: 32 GB (2 Riegel)" in t and "16 GB 3200 MHz Corsair" in t
    assert "Grafik: NVIDIA GeForce RTX 3070 (Treiber 31.0.15.3161)" in t
    assert "Datentraeger: Samsung SSD 980 932 GB" in t


def test_hardware_bericht_ueber_lauf():
    # Ein gefaketes PowerShell: gibt den JSON-Text zurueck (wie Get-CimInstance | ConvertTo-Json).
    t = S.hardware_bericht(lauf=lambda cmd, **k: json.dumps(_DATEN))
    assert "Prozessor: AMD Ryzen 7 5800X" in t and "Grafik: NVIDIA" in t


def test_hardware_bericht_robust_bei_muell():
    assert S.hardware_bericht(lauf=lambda cmd, **k: "kein json") == ""
    assert S.hardware_bericht(daten={}) == ""
    # Teil-Daten: nur CPU vorhanden, der Rest fehlt -> trotzdem eine saubere Zeile, kein Absturz
    t = S.hardware_bericht(daten={"cpu": [{"Name": "Intel i5"}]})
    assert t == "Prozessor: Intel i5"


def test_keine_seriennummern_abgefragt():
    # Datenschutz: die Abfrage holt bewusst KEINE Seriennummern/IDs.
    assert "SerialNumber" not in S._PS_SYSTEM and "ProcessorId" not in S._PS_SYSTEM


# -- Software ----------------------------------------------------------------
def test_software_bericht_sortiert_und_zaehlt():
    eintraege = [("Mozilla Firefox", "123.0"), ("7-Zip", "23.01"), ("mozilla firefox", "123.0")]
    t = S.software_bericht(eintraege=eintraege)
    assert t.startswith("2 installierte Programme gefunden.")   # Dubletten (Gross/Klein) zusammengefasst
    zeilen = t.splitlines()
    assert zeilen[1] == "- 7-Zip (23.01)" and zeilen[2] == "- Mozilla Firefox (123.0)"   # alphabetisch


def test_software_bericht_leer():
    assert S.software_bericht(eintraege=[]) == "Keine Programmliste gefunden."


def test_software_bericht_begrenzt(monkeypatch):
    monkeypatch.setattr(S, "MAX_SOFTWARE", 3)
    eintraege = [(f"Programm {i:02d}", "1.0") for i in range(10)]
    t = S.software_bericht(eintraege=eintraege)
    assert "... und 7 weitere" in t
    assert t.count("\n- ") == 3


# -- Zusammenbau -------------------------------------------------------------
def test_zusatz_text_baut_block_und_anonymisiert():
    t = S.zusatz_text(hardware=True, software=True,
                      hw_fn=lambda: "Prozessor: Test\nKontakt a@b.de",
                      sw_fn=lambda: "1 installierte Programme gefunden.\n- Foo (1.0)")
    assert t.startswith("=== SYSTEM-DETAILS")
    assert "Hardware (Bauteile):" in t and "Installierte Software:" in t
    assert "a@b.de" not in t and "<e-mail>" in t          # anonymisiert


def test_zusatz_text_leer_wenn_nichts_gewollt_oder_nichts_da():
    assert S.zusatz_text(hardware=False, software=False) == ""
    assert S.zusatz_text(hardware=True, software=True, hw_fn=lambda: "", sw_fn=lambda: "  ") == ""


def test_zusatz_text_nur_hardware():
    t = S.zusatz_text(hardware=True, software=False, hw_fn=lambda: "Prozessor: X")
    assert "Hardware (Bauteile):" in t and "Installierte Software:" not in t
