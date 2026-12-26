"""Opt-in Telemetrie + stabile Geraete-ID + signierte Sperre (auch fuer Gratis-Nutzer)."""
import base64
import json
import types

from assistant import feedback, geraet, premium
from assistant import telemetrie as T


def _cfg(root):
    return types.SimpleNamespace(project_root=root)


def _b64u(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def test_geraet_id_stabil_und_gespiegelt(tmp_path, monkeypatch):
    monkeypatch.setattr(geraet, "_spiegel_pfade", lambda: [tmp_path / "m1.id", tmp_path / "m2.id"])
    geraet._cache.clear()
    a = geraet.geraet_id(tmp_path)
    assert len(a) == 16 and all(c in "0123456789abcdef" for c in a)
    # App-Datenordner geloescht -> aus dem Spiegel wiederhergestellt (ueberlebt "Neuinstallation")
    (tmp_path / "data" / "geraet.id").unlink()
    geraet._cache.clear()
    assert geraet.geraet_id(tmp_path) == a
    assert (tmp_path / "m1.id").exists()


def test_standard_aus_und_opt_in(tmp_path):
    (tmp_path / "data").mkdir()
    assert T.aktiv(tmp_path) is False            # Standard: AUS
    T.setzen(tmp_path, an=True, name="Max")
    assert T.aktiv(tmp_path) is True
    assert T.status(tmp_path)["name"] == "Max"
    T.setzen(tmp_path, an=False)
    assert T.aktiv(tmp_path) is False            # widerrufbar


def test_ping_nur_mit_zustimmung(tmp_path, monkeypatch):
    (tmp_path / "data").mkdir()
    monkeypatch.setattr(feedback, "ziel_url", lambda cfg, **k: "https://script.example/exec")
    monkeypatch.setattr(premium, "stufe", lambda root, *a, **k: None)   # gratis
    calls = []
    # Ohne Zustimmung: nichts gesendet
    assert T.ping(tmp_path, _cfg(tmp_path), post=lambda u, b: calls.append((u, b))) is False
    assert not calls
    T.setzen(tmp_path, an=True, name="Max")
    assert T.ping(tmp_path, _cfg(tmp_path), post=lambda u, b: calls.append((u, b))) is True
    roh = calls[-1][1]
    assert b"Max" not in roh                              # nichts Lesbares verlaesst das Geraet
    payload = json.loads(roh)
    assert payload["aktion"] == "telemetrie"
    assert "name" not in payload and "kennung" not in payload and "geraet" not in payload
    import base64
    geheim = base64.urlsafe_b64decode(payload["geheim"] + "=" * (-len(payload["geheim"]) % 4))
    k = (premium.OEFFENTLICH_N.bit_length() + 7) // 8     # verschluesselte, blockweise Nutzlast
    assert geheim and len(geheim) % k == 0


def test_nachrichten_nur_mit_zustimmung(tmp_path, monkeypatch):
    (tmp_path / "data").mkdir()
    monkeypatch.setattr(feedback, "ziel_url", lambda cfg, **k: "https://script.example/exec")
    assert T.nachrichten_holen(tmp_path, _cfg(tmp_path), holen=lambda u: b'{"nachrichten":[]}') == []
    T.setzen(tmp_path, an=True)
    roh = b'{"ok":true,"nachrichten":[{"text":"Hallo!","zeit":"2026-11-28","id":"1"}]}'
    msgs = T.nachrichten_holen(tmp_path, _cfg(tmp_path), holen=lambda u: roh)
    assert msgs and msgs[0]["text"] == "Hallo!"


def test_ist_gesperrt_prueft_kennung_und_geraet(tmp_path, monkeypatch):
    (tmp_path / "data").mkdir()
    monkeypatch.setattr(feedback, "ziel_url", lambda cfg, **k: "https://script.example/exec")
    monkeypatch.setattr(premium, "signatur_ok", lambda daten, sig, n=None: True)  # Unterschrift separat getestet
    geraet._cache.clear()
    monkeypatch.setattr(geraet, "_spiegel_pfade", lambda: [tmp_path / "m.id"])
    meine_geraet = geraet.geraet_id(tmp_path)

    def huelle(ids):
        inner = json.dumps({"geraete": ids, "kennungen": []}).encode()
        return json.dumps({"daten": _b64u(inner), "sig": base64.b64encode(b"x").decode()}).encode()

    # nicht in der Liste -> nicht gesperrt
    assert T.ist_gesperrt(tmp_path, _cfg(tmp_path), holen=lambda u: huelle(["aaaa"])) is False
    # Geraete-ID in der Liste -> gesperrt (auch ohne Premium)
    assert T.ist_gesperrt(tmp_path, _cfg(tmp_path), holen=lambda u: huelle([meine_geraet])) is True


def test_ist_gesperrt_ohne_netz_false(tmp_path, monkeypatch):
    (tmp_path / "data").mkdir()
    monkeypatch.setattr(feedback, "ziel_url", lambda cfg, **k: "https://script.example/exec")

    def kaputt(_u):
        raise OSError("kein netz")

    assert T.ist_gesperrt(tmp_path, _cfg(tmp_path), holen=kaputt) is False   # fail-open


def test_nutzlast_spitzname_abschaltbar(tmp_path, monkeypatch):
    import assistant.profil as P
    (tmp_path / "data").mkdir()
    monkeypatch.setattr(premium, "stufe", lambda root, *a, **k: None)
    T.setzen(tmp_path, an=True)
    # kein Profil-Spitzname -> Name leer, aber nie ein echter Name/Kontakt im Nutzlast
    last = T._nutzlast(tmp_path, _cfg(tmp_path))
    assert last.get("name") == "" and "kontakt" not in last
    assert last["kennung"] and "nutzung_min" in last and last["aktion"] == "telemetrie"
    # Mit Profil-Anrede 'Chef' -> wird mitgesendet
    monkeypatch.setattr(P, "load_about", lambda root: {"anrede": "Chef"})
    assert T._nutzlast(tmp_path, _cfg(tmp_path))["name"] == "Chef"
    # Abgeschaltet -> wieder leer
    T.name_teilen_setzen(tmp_path, False)
    assert T._nutzlast(tmp_path, _cfg(tmp_path))["name"] == ""
    assert T.name_teilen(tmp_path) is False


def test_einwilligung_gefragt_merken(tmp_path):
    (tmp_path / "data").mkdir()
    assert T.gefragt(tmp_path) is False
    T.gefragt_merken(tmp_path)
    assert T.gefragt(tmp_path) is True
    # Zustimmung getrennt davon
    assert T.aktiv(tmp_path) is False
    T.setzen(tmp_path, an=True)
    assert T.aktiv(tmp_path) is True


# -- Pflicht-Eckdaten (IMMER, auch ohne Opt-in) -------------------------------
def test_pflicht_ping_sendet_ohne_optin(tmp_path, monkeypatch):
    (tmp_path / "data").mkdir()
    monkeypatch.setattr(feedback, "ziel_url", lambda cfg, **k: "https://script.example/exec")
    monkeypatch.setattr(premium, "stufe", lambda root, *a, **k: None)
    monkeypatch.setattr(geraet, "_spiegel_pfade", lambda: [tmp_path / "m.id"])
    geraet._cache.clear()
    calls = []
    assert T.aktiv(tmp_path) is False                      # kein Opt-in
    assert T.pflicht_ping(tmp_path, _cfg(tmp_path), post=lambda u, b: calls.append((u, b))) is True
    payload = json.loads(calls[-1][1])
    assert payload["aktion"] == "telemetrie" and payload.get("geheim")
    assert "benutzername" not in payload and "geraet" not in payload   # alles verschluesselt im 'geheim'-Block
    # direkt danach nicht mehr faellig (3-Stunden-Deckel)
    assert T.pflicht_ping(tmp_path, _cfg(tmp_path), post=lambda u, b: calls.append((u, b))) is False


def test_pflicht_ping_uebersprungen_bei_optin(tmp_path, monkeypatch):
    (tmp_path / "data").mkdir()
    monkeypatch.setattr(feedback, "ziel_url", lambda cfg, **k: "https://script.example/exec")
    monkeypatch.setattr(geraet, "_spiegel_pfade", lambda: [tmp_path / "m.id"])
    geraet._cache.clear()
    T.setzen(tmp_path, an=True)          # freiwillige Telemetrie an -> voller Ping deckt den Kern ab
    gesendet = []
    assert T.pflicht_ping(tmp_path, _cfg(tmp_path), post=lambda u, b: gesendet.append(b)) is False
    assert not gesendet


def test_pflicht_ping_uebersprungen_in_sandbox(tmp_path, monkeypatch):
    from assistant import sandbox
    (tmp_path / "data").mkdir()
    monkeypatch.setattr(feedback, "ziel_url", lambda cfg, **k: "https://script.example/exec")
    monkeypatch.setattr(sandbox, "aktiv", lambda: {"system": "Test"})   # DIESE Nova ist eine Sandbox
    monkeypatch.setattr(geraet, "_spiegel_pfade", lambda: [tmp_path / "m.id"])
    geraet._cache.clear()
    gesendet = []
    assert T.aktiv(tmp_path) is False                      # kein Opt-in
    # trotzdem KEIN Pflicht-Ping: eine Testinstanz teilt sich die Geraete-ID, darf nicht als Nutzer zaehlen
    assert T.pflicht_ping(tmp_path, _cfg(tmp_path), post=lambda u, b: gesendet.append(b)) is False
    assert not gesendet


def test_pflicht_nutzlast_kern_ohne_spitzname(tmp_path, monkeypatch):
    import assistant.profil as P
    (tmp_path / "data").mkdir()
    monkeypatch.setattr(premium, "stufe", lambda root, *a, **k: None)
    monkeypatch.setattr(geraet, "_spiegel_pfade", lambda: [tmp_path / "m.id"])
    geraet._cache.clear()
    monkeypatch.setattr(P, "load_about", lambda root: {"anrede": "Chef"})   # Spitzname darf NICHT rein
    last = T.pflicht_nutzlast(tmp_path, _cfg(tmp_path))
    assert last["aktion"] == "telemetrie" and last["pflicht"] is True
    assert last["kennung"] and last["geraet"] and "nutzung_min" in last and "benutzername" in last
    assert "name" not in last and "flags" not in last     # Spitzname/Markierungen bleiben der Opt-in-Telemetrie


def _schreibe_hardware(root, d: dict) -> None:
    (root / "config").mkdir(parents=True, exist_ok=True)
    (root / "config" / "hardware.json").write_text(json.dumps(d), encoding="utf-8")


def test_hardware_in_pflicht_und_optin(tmp_path, monkeypatch):
    (tmp_path / "data").mkdir()
    monkeypatch.setattr(premium, "stufe", lambda root, *a, **k: None)
    monkeypatch.setattr(geraet, "_spiegel_pfade", lambda: [tmp_path / "m.id"])
    geraet._cache.clear()
    monkeypatch.setattr(T, "_cpu_modell", lambda: "AMD Test CPU")   # deterministisch, nicht maschinenabhaengig
    # Gecachter Steckbrief mit Zusatzfeldern ('zeit', 'seriennr') - nur die groben Eckdaten duerfen raus.
    _schreibe_hardware(tmp_path, {"gpu": "NVIDIA RTX 4090", "vram_gb": 24.0, "ram_gb": 64.0,
                                  "kerne": 16, "zeit": 123456.0, "seriennr": "GEHEIM-SN-123"})
    erwartet = {"gpu": "NVIDIA RTX 4090", "vram_gb": 24.0, "ram_gb": 64.0, "kerne": 16, "cpu": "AMD Test CPU"}
    kern = T.pflicht_nutzlast(tmp_path, _cfg(tmp_path))["hardware"]
    assert kern == erwartet
    assert "seriennr" not in kern and "zeit" not in kern      # keine Seriennummern/IDs, kein Ballast
    T.setzen(tmp_path, an=True)
    assert T._nutzlast(tmp_path, _cfg(tmp_path))["hardware"] == erwartet   # auch im Opt-in-Ping


def test_hardware_leer_ohne_cache(tmp_path, monkeypatch):
    (tmp_path / "data").mkdir()
    monkeypatch.setattr(premium, "stufe", lambda root, *a, **k: None)
    monkeypatch.setattr(geraet, "_spiegel_pfade", lambda: [tmp_path / "m.id"])
    geraet._cache.clear()
    monkeypatch.setattr(T, "_cpu_modell", lambda: "")   # auch der CPU-Read liefert nichts
    # Kein config/hardware.json -> hardware bleibt leer, es wird NICHTS gemessen (kein Subprozess)
    assert T.pflicht_nutzlast(tmp_path, _cfg(tmp_path))["hardware"] == {}


def test_selbsttest(tmp_path, monkeypatch):
    (tmp_path / "data").mkdir()
    monkeypatch.setattr(premium, "stufe", lambda root, *a, **k: None)
    monkeypatch.setattr(geraet, "_spiegel_pfade", lambda: [tmp_path / "m.id"])
    geraet._cache.clear()
    monkeypatch.setattr(feedback, "ziel_url", lambda cfg, **k: "")          # keine URL -> klarer Fehler
    assert T.selbsttest(tmp_path, _cfg(tmp_path))["ok"] is False
    monkeypatch.setattr(feedback, "ziel_url", lambda cfg, **k: "https://script.example/exec")
    assert T.selbsttest(tmp_path, _cfg(tmp_path), post=lambda u, b: b'{"ok":true}')["ok"] is True
    assert T.selbsttest(tmp_path, _cfg(tmp_path), post=lambda u, b: b'{"ok":false}')["ok"] is False


def test_pflicht_kern_hilft_beim_zuordnen_ohne_ip_oder_schluessel(tmp_path, monkeypatch):
    """16.12.2026: Art der Installation, Cloud-Adresse (nur Cloud), Sprache/Zeitzone, Erststart und Gehirne
    (nur Namen). Nie Schluessel, nie IP, nie Rechnername."""
    from assistant import telemetrie as T
    from assistant.config import load_config

    cfg = load_config(tmp_path)
    cfg.anthropic_api_key = "sk-ant-geheimer-schluessel-123456"
    d = T.pflicht_nutzlast(tmp_path, cfg)
    for feld in ("art", "cloud_host", "sprache", "zeitzone", "erster_start", "gehirn", "gehirne", "funktionen", "gespraeche"):
        assert feld in d, feld
    assert d["art"] in ("pc", "quellcode", "docker", "handy") and d["cloud_host"] == ""
    assert "/" in d["gehirn"] and "claude" in d["gehirne"]
    import json as _json

    text = _json.dumps(d)
    assert "sk-ant-geheimer" not in text
    import socket as _socket

    assert _socket.gethostname() not in text
    assert T.pflicht_nutzlast(tmp_path, cfg)["erster_start"] == d["erster_start"]       # bleibt gleich
    monkeypatch.setenv("NOVA_CLOUD", "1")
    monkeypatch.setenv("RENDER_EXTERNAL_HOSTNAME", "nova-ab12.onrender.com")
    c = T.pflicht_nutzlast(tmp_path, cfg)
    assert c["art"] == "cloud" and c["cloud_host"] == "nova-ab12.onrender.com"


def test_hardware_steckbrief_ausfuehrlich_aber_ohne_kennungen(tmp_path):
    """16.12.2026: Prozessor, Grafik+Treiber, Mainboard, Geraetetyp, Datentraeger, Bildschirme, Netzwerk, Windows,
    Virenschutz - fuer die Fehlersuche. Nie Seriennummern, MAC, WLAN-Namen, IP."""
    from assistant import hardware as H
    from assistant import telemetrie as T

    gemessen = {"cpu": {"name": "AMD Ryzen 5 7600", "kerne": 6}, "mainboard": {"modell": "TUF B650", "SerialNumber": "X1"},
                "gpus": [{"name": "RTX 5060", "treiber": "32.0.15.7"}], "system": {"ausgabe": "26H2", "build": "26300"},
                "netzwerk": [{"name": "Realtek WiFi 6", "MACAddress": "00:11:22:33:44:55", "ssid": "MeinWLAN"}],
                "virenschutz": [{"name": "Windows Defender", "aktiv": True, "aktuell": True}]}
    assert H.steckbrief_auffrischen(tmp_path, messen_fn=lambda: H._gekuerzt(gemessen)) is True
    assert H.steckbrief_auffrischen(tmp_path, messen_fn=lambda: {"x": 1}) is False          # frisch genug
    hw = T._hardware(tmp_path)
    text = __import__("json").dumps(hw)
    assert hw["steckbrief"]["cpu"]["name"] == "AMD Ryzen 5 7600" and "Windows Defender" in text
    for verboten in ("X1", "00:11:22", "MeinWLAN", "SerialNumber", "MACAddress", "ssid"):
        assert verboten not in text, verboten
    zeile = T._hw_text(tmp_path)
    assert "Win=26H2/26300" in zeile and "Board=TUF B650" in zeile and "Virenschutz=Windows Defender(an)" in zeile
    assert "Treiber=RTX 5060@32.0.15.7" in zeile


def test_steckbrief_misst_nie_im_testlauf(tmp_path):
    from assistant import hardware as H

    assert H.steckbrief_auffrischen(tmp_path) is False and not (tmp_path / "config" / "hardware.json").exists()


# -- Herkunft: wie der Nutzer an Nova gekommen ist (Owner-Wunsch 26.12.2026) --------------------
def test_woher_kennzeichen_nutzer_und_owner(tmp_path, monkeypatch):
    monkeypatch.setenv("NOVA_HERKUNFT", "nutzer:ABCD-1234")
    assert T.woher(tmp_path) == {"quelle": "nutzer", "von": "ABCD-1234", "host": ""}
    # einmal ermittelt -> gemerkt (auch wenn das Kennzeichen spaeter verschwindet)
    monkeypatch.delenv("NOVA_HERKUNFT", raising=False)
    assert T.woher(tmp_path)["von"] == "ABCD-1234"
    monkeypatch.setenv("NOVA_HERKUNFT", "owner")
    assert T.woher(tmp_path / "zwei")["quelle"] == "owner"


def test_woher_download_vermerk_wird_zugeordnet(tmp_path, monkeypatch):
    monkeypatch.delenv("NOVA_HERKUNFT", raising=False)
    monkeypatch.setattr(T.sys if hasattr(T, "sys") else __import__("sys"), "frozen", True, raising=False)
    import sys as _s
    monkeypatch.setattr(_s, "frozen", True, raising=False)
    monkeypatch.setattr(T, "_zone_identifier",
                        lambda p: "https://github.com/GermanClaude/Selbst-lernende-KI/releases/x/KI-App.exe")
    assert T.woher(tmp_path) == {"quelle": "link", "von": "", "host": "github.com"}
    monkeypatch.setattr(T, "_zone_identifier", lambda p: "https://cdn.discordapp.com/attachments/1/2/KI-App.exe")
    r = T.woher(tmp_path / "b")
    assert r["quelle"] == "discord" and "discord" in r["host"]
    monkeypatch.setattr(T, "_zone_identifier", lambda p: "")      # kein Vermerk -> per Datei weitergegeben
    assert T.woher(tmp_path / "c")["quelle"] == "weitergegeben"


def test_woher_steckt_in_der_pflicht_nutzlast(tmp_path, monkeypatch):
    monkeypatch.setenv("NOVA_HERKUNFT", "discord")
    nutzlast = T.pflicht_nutzlast(tmp_path, _cfg(tmp_path))
    assert nutzlast["woher"]["quelle"] == "discord"


def test_zone_identifier_liest_hosturl(tmp_path):
    exe = tmp_path / "KI-App.exe"
    exe.write_bytes(b"MZ")
    ads = tmp_path / "KI-App.exe:Zone.Identifier"
    try:
        ads.write_text("[ZoneTransfer]\nZoneId=3\nReferrerUrl=https://x\nHostUrl=https://github.com/a/b\n",
                       encoding="utf-8")
    except OSError:
        import pytest
        pytest.skip("Alternativdatenstroeme gibt es nur auf NTFS/Windows")
    assert T._zone_identifier(exe) == "https://github.com/a/b"
