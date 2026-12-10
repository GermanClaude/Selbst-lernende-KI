"""KI-Apps auf dem PC: finden, erlauben, nebeneinander oeffnen, als Team-Mitglied mitarbeiten lassen.
Alles mit Attrappen - es wird kein echtes Programm gestartet und kein Fenster bewegt."""
from __future__ import annotations

import io
import threading

import pytest

from assistant import entwicklerteam, ki_apps, systemlast, team
from assistant.tools.ki_apps_tool import KiAppsTool

START = [{"Name": "Claude", "AppID": "Anthropic.Claude"}, {"Name": "Uninstall Claude", "AppID": "x"},
         {"Name": "FreeBuff", "AppID": "freebuff.app"}, {"Name": "Super AI Studio", "AppID": "super.ai"},
         {"Name": "KI-App", "AppID": "nova"}, {"Name": "Rechner", "AppID": "calc"},
         {"Name": "Microsoft Edge", "AppID": "edge"}, {"Name": "January Planner", "AppID": "jp"}]
PFADE = {"claude": r"C:\Tools\claude.cmd", "opencode": r"C:\Tools\opencode.cmd"}


def _which(name):
    return PFADE.get(name)


def _gescannt(tmp_path, erlaubt=("claude", "opencode", "freebuff")):
    ki_apps.suchen_und_merken(tmp_path, start_apps=START, which=_which, beilage_fn=lambda m: "")
    ki_apps.erlauben(tmp_path, list(erlaubt))


def test_scannen_findet_bekannte_und_vermutete_apps():
    apps = {a["id"]: a for a in ki_apps.scannen(START, _which)}
    assert apps["claude"]["app_id"] == "Anthropic.Claude" and apps["claude"]["kopflos"] is True
    assert apps["opencode"]["kopflos"] and apps["opencode"]["befehl"].endswith("opencode.cmd")
    assert apps["freebuff"]["app_id"] == "freebuff.app" and apps["freebuff"]["kopflos"] is False
    assert apps["x-super-ai-studio"]["vermutet"] is True
    assert "jan" not in apps                                   # 'January' ist nicht die App 'Jan'
    namen = " ".join(a["name"] for a in apps.values())
    assert "KI-App" not in namen and "Uninstall" not in namen and "Edge" not in namen and "Rechner" not in namen


def test_mitgeliefertes_kommandozeilenprogramm_der_desktop_app():
    start = [{"Name": "OpenCode", "AppID": "ai.opencode.desktop"}, {"Name": "LM Studio", "AppID": "lm"}]
    pfade = {"lms": r"C:\x\lms.exe"}
    apps = {a["id"]: a for a in ki_apps.scannen(start, pfade.get, beilage_fn=lambda m: (
        r"C:\P\ai.opencode.desktop\resources\opencode-cli.exe" if "resources" in m else ""))}
    assert apps["opencode"]["kopflos"] and apps["opencode"]["befehl"].endswith("opencode-cli.exe")
    assert apps["lmstudio"]["befehl"].endswith("lms.exe") and not apps["lmstudio"]["kopflos"]
    neu = ki_apps.befehl_fuer(apps["opencode"], hilfe_fn=lambda b: "--standalone  Run with a private server\n--x")
    assert neu[1:] == ["run", "--standalone", ki_apps.AUFTRAG_SATZ]                     # --archived kennt sie nicht
    alt = ki_apps.befehl_fuer(apps["opencode"], hilfe_fn=lambda b: "")
    assert alt[1:] == ["run", ki_apps.AUFTRAG_SATZ]
    # ohne Desktop-App wird auch nicht nach Beilagen gesucht
    assert "opencode" not in {a["id"] for a in ki_apps.scannen([], lambda n: None, beilage_fn=lambda m: "x.exe")}


def test_erlauben_nur_bekannte_und_team_nur_selbststaendige(tmp_path):
    _gescannt(tmp_path, erlaubt=("claude", "freebuff", "gibtsnicht"))
    assert ki_apps.laden(tmp_path)["erlaubt"] == ["claude", "freebuff"]
    assert ki_apps.team_mitglieder(tmp_path) == ["app:claude"]          # FreeBuff hat keinen Kommandozeilen-Modus
    ki_apps.suchen_und_merken(tmp_path, start_apps=[], which=lambda n: None)
    assert ki_apps.laden(tmp_path)["erlaubt"] == []                      # nicht mehr da -> nicht mehr erlaubt


def test_raster_gleich_gross_nebeneinander():
    zwei = ki_apps.raster(2, (0, 0, 1920, 1040))
    assert len(zwei) == 2 and zwei[0][2] == zwei[1][2] and zwei[0][1] == zwei[1][1] and zwei[1][0] > zwei[0][0]
    vier = ki_apps.raster(4, (0, 0, 1920, 1040))
    assert len({(b, h) for _, _, b, h in vier}) == 1 and len({y for _, y, _, _ in vier}) == 2
    for x, y, b, h in ki_apps.raster(7, (100, 50, 1600, 900)):
        assert x >= 100 and y >= 50 and x + b <= 1700 and y + h <= 950
    assert ki_apps.raster(0, (0, 0, 10, 10)) == []


def test_fenster_zuordnung():
    claude = {"id": "claude", "name": "Claude"}
    assert ki_apps.passt(claude, {"titel": "Irgendwas", "exe": "claude.exe"})
    assert ki_apps.passt(claude, {"titel": "Nova-App: Claude", "exe": "powershell.exe"})
    assert not ki_apps.passt(claude, {"titel": "Nova-App: OpenCode", "exe": "claude.exe"})
    assert not ki_apps.passt(claude, {"titel": "Claudette Rezepte", "exe": "notepad.exe"})


def test_oeffnen_startet_nur_erlaubte_und_ordnet_an(tmp_path):
    _gescannt(tmp_path, erlaubt=("claude", "freebuff"))
    gestartet, angeordnet, runde = [], [], [0]

    def fenster():
        runde[0] += 1
        alt = [{"hwnd": 1, "titel": "Explorer", "exe": "explorer.exe"}]
        if runde[0] < 3:
            return alt
        return alt + [{"hwnd": 7, "titel": "Claude", "exe": "claude.exe"},
                      {"hwnd": 9, "titel": "FreeBuff", "exe": "freebuff.exe"}]

    r = ki_apps.oeffnen(tmp_path, starter=lambda a, o: gestartet.append(a["id"]), fenster_fn=fenster,
                        anordnen_fn=lambda h: angeordnet.extend(h) or len(h), schlafen=lambda s: None)
    assert gestartet == ["claude", "freebuff"] and sorted(angeordnet) == [7, 9] and r["angeordnet"] == 2
    ki_apps.erlauben(tmp_path, [])
    with pytest.raises(ki_apps.KiAppsFehler):
        ki_apps.oeffnen(tmp_path, starter=lambda a, o: None, fenster_fn=lambda: [], schlafen=lambda s: None)


def test_befehl_enthaelt_nie_den_auftragstext_und_umgebung_ohne_schluessel():
    app = {"id": "claude", "name": "Claude", "befehl": r"C:\Tools\claude.cmd", "kopflos": True}
    befehl = ki_apps.befehl_fuer(app)
    assert befehl[0].endswith("claude.cmd") and befehl[1] == "-p" and befehl[2] == ki_apps.AUFTRAG_SATZ
    assert "--strict-mcp-config" in befehl and befehl[befehl.index("--disallowedTools") + 1] == "Bash"
    assert not any(z in ki_apps.AUFTRAG_SATZ for z in '&|<>^%!"')
    env = ki_apps.sichere_umgebung({"PATH": "x", "ANTHROPIC_API_KEY": "geheim", "GH_TOKEN": "t", "DB_PASSWORD": "p"})
    assert env == {"PATH": "x"}
    assert "PWD" not in ki_apps.sichere_umgebung({"PATH": "x", "PWD": "/c/nova-git"})
    with pytest.raises(ki_apps.KiAppsFehler):
        ki_apps.befehl_fuer({"id": "freebuff", "name": "FreeBuff", "befehl": "freebuff.cmd"})


class _Proc:
    def __init__(self, ausgabe: bytes, code=0, haengt=False):
        self.stdout = io.BytesIO(ausgabe)
        self.returncode = None if haengt else code
        self._haengt, self.pid, self.getoetet = haengt, 4242, False

    def poll(self):
        return None if self._haengt and not self.getoetet else (self.returncode if self.returncode is not None else 0)


def test_app_gehirn_arbeitet_im_eigenen_ordner(tmp_path):
    app = {"id": "claude", "name": "Claude", "befehl": r"C:\Tools\claude.cmd", "kopflos": True}
    aufrufe = []

    def popen(befehl, **kw):
        aufrufe.append((befehl, kw))
        (tmp_path / "w" / "spiel.py").write_text("print(1)")
        return _Proc("\x1b[0mFertig: Spiel gebaut & getestet\r\n".encode())

    g = ki_apps.AppGehirn(app, tmp_path / "w", "Du bist Architekt.", popen=popen, lage_fn=lambda: {},
                          schlafen=lambda s: None)
    text = g.respond('Baue "Snake" && del C:\\Windows')
    befehl, kw = aufrufe[0]
    assert "Snake" not in " ".join(befehl) and kw["cwd"] == str(tmp_path / "w")
    assert not any("API_KEY" in k for k in kw["env"])
    auftrag = (tmp_path / "w" / ki_apps.AUFTRAG_DATEI).read_text(encoding="utf-8")
    assert "Du bist Architekt." in auftrag and 'Baue "Snake"' in auftrag
    assert text.startswith("Fertig: Spiel gebaut & getestet") and "spiel.py" in text and "ausgabe.txt" not in text
    assert "Fertig" in (tmp_path / "w" / "ausgabe.txt").read_text(encoding="utf-8")
    assert kw["env"]["PWD"] == str(tmp_path / "w")


def test_opencode_bekommt_abgeschottete_konfiguration(tmp_path):
    app = {"id": "opencode", "name": "OpenCode", "befehl": r"C:\P\opencode-cli.exe", "kopflos": True}
    gesehen = {}

    def popen(befehl, **kw):
        gesehen.update(kw)
        return _Proc(b"ok\n")

    ki_apps._hilfe_cache[r"C:\P\opencode-cli.exe" + "\0" + "run"] = ""
    g = ki_apps.AppGehirn(app, tmp_path / "o", popen=popen, lage_fn=lambda: {}, schlafen=lambda s: None)
    assert g.respond("x") == "ok"
    konfig = tmp_path / "o" / ki_apps.KONFIG_ORDNER / "opencode" / "opencode.json"
    assert gesehen["env"]["XDG_CONFIG_HOME"] == str(tmp_path / "o" / ki_apps.KONFIG_ORDNER)
    text = konfig.read_text(encoding="utf-8")
    assert '"bash": "deny"' in text and '"external_directory": "deny"' in text and "mcp" not in text


def test_app_gehirn_abbruch_zeitlimit_und_fehlercode(tmp_path):
    app = {"id": "claude", "name": "Claude", "befehl": "claude.cmd", "kopflos": True}
    getoetet = []

    def toeten(p):
        p.getoetet = True
        getoetet.append(p.pid)

    stopp = threading.Event()
    stopp.set()
    g = ki_apps.AppGehirn(app, tmp_path / "a", popen=lambda b, **k: _Proc(b"", haengt=True), lage_fn=lambda: {},
                          schlafen=lambda s: None, beenden=toeten)
    g.cancel_event = stopp
    assert g.respond("x") == ""                                    # schon abgebrochen: startet gar nicht erst
    g.cancel_event = None
    g.zeitlimit = -1
    with pytest.raises(ki_apps.KiAppsFehler, match="Zeitlimit"):
        g.respond("x")
    assert getoetet == [4242]
    g2 = ki_apps.AppGehirn(app, tmp_path / "b", popen=lambda b, **k: _Proc(b"", code=1), lage_fn=lambda: {},
                           schlafen=lambda s: None)
    with pytest.raises(ki_apps.KiAppsFehler, match="Code 1"):
        g2.respond("x")


def test_wartet_bei_ueberlast_bis_wieder_luft_ist():
    lagen = iter([{"ram": 97}, {"cpu": 99}, {"cpu": 30, "ram": 40}])
    geschlafen = []
    assert ki_apps.auf_luft_warten(lage_fn=lambda: next(lagen), schlafen=geschlafen.append) == ""
    assert len(geschlafen) == 2
    assert systemlast.zu_voll({"ram": 95}).startswith("Arbeitsspeicher")
    assert systemlast.zu_voll({"ram_frei_gb": 0.4}).startswith("nur noch")
    assert systemlast.zu_voll({"cpu": None, "ram": None}) == ""
    l = systemlast.lage(0.05)
    assert set(l) == {"cpu", "ram", "ram_frei_gb", "platte", "platte_frei_gb"}


def test_team_mit_app_mitglied(tmp_path, monkeypatch):
    erstellt = []

    class _Prov:
        def __init__(self, name):
            self.name, self.last_text = name, ""

        def respond(self, text, **kw):
            return f"{self.name}: erledigt"

    def app_fabrik(config, sp, reg, ctx, client=None, provider_name=None):
        erstellt.append(provider_name)
        return _Prov(provider_name)

    monkeypatch.setattr(ki_apps, "gehirn_fabrik", app_fabrik)
    aufgaben = [team.Teilaufgabe(1, "deepseek", "Plane", art="logik"), team.Teilaufgabe(2, "deepseek", "Baue", art="code")]
    monkeypatch.setattr("assistant.providers.build_provider", app_fabrik)
    lauf = team.team_ausfuehren(None, None, None, "App", mitglieder=["deepseek"], zusatz_mitglieder=["app:claude"],
                                splitter=lambda t, m: aufgaben, routing=True)
    assert lauf.mitglieder == ["deepseek", "app:claude"]
    assert "app:claude" in erstellt
    assert team.gehirn_label("app:claude") == "Claude (App)"
    assert "code" in team.staerken_von("app:claude")


def test_entwicklerteam_app_aktionen(tmp_path, monkeypatch):
    class _Cfg:
        project_root = tmp_path

    monkeypatch.setattr(ki_apps, "scannen", lambda **kw: [{"id": "claude", "name": "Claude", "app_id": "A",
                                                           "befehl": "c", "kopflos": True, "vermutet": False,
                                                           "eintrag": "Claude"}])
    d = entwicklerteam.EntwicklerTeam(_Cfg(), None, None, lambda ev: None)
    r = d.aktion({"aktion": "apps_suchen"})
    assert r["ok"] and r["ki_apps"]["apps"][0]["erlaubt"] is False
    r = d.aktion({"aktion": "apps_erlauben", "ids": ["claude"]})
    assert r["ki_apps"]["apps"][0]["erlaubt"] is True
    monkeypatch.setattr(ki_apps, "oeffnen", lambda root, ids, nebeneinander=True: {"geoeffnet": ["Claude"]})
    assert d.aktion({"aktion": "apps_oeffnen"})["geoeffnet"]["geoeffnet"] == ["Claude"]


class _Rechte:
    def __init__(self, ja=True):
        self.ja, self.gefragt, self.app_root = ja, [], None

    def require(self, risk, text):
        self.gefragt.append(text)
        if not self.ja:
            from assistant.permissions import PermissionError_
            raise PermissionError_("nein")


def test_werkzeug_fragt_vor_suchen_und_erlauben(tmp_path, monkeypatch):
    from assistant.tools.base import ToolContext

    monkeypatch.setattr(ki_apps, "startmenue_apps", lambda: START)
    monkeypatch.setattr(ki_apps.shutil, "which", _which)
    rechte = _Rechte()
    ctx = ToolContext(permissions=rechte, extra={"app_root": str(tmp_path)})
    w = KiAppsTool()
    assert "Noch nicht gesucht" in w.run(ctx, "liste")
    text = w.run(ctx, "suchen")
    assert "Claude (id claude)" in text and "nicht erlaubt" in text and "durchsuchen" in rechte.gefragt[0]
    text = w.run(ctx, "erlauben", ids=["claude"])
    assert "Claude" in rechte.gefragt[1] and "ERLAUBT" in text
    assert "nicht erlaubt" in w.run(ctx, "fragen", app="opencode", auftrag="x")
    nein = ToolContext(permissions=_Rechte(ja=False), extra={"app_root": str(tmp_path)})
    from assistant.permissions import PermissionError_
    with pytest.raises(PermissionError_):
        w.run(nein, "oeffnen")

