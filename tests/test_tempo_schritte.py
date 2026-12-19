"""Grosse Schritte statt vieler kleiner (19.12.2026): Shell startet Befehle so, wie sie gemeint sind
(assistant/shell_start.py), der Tempo-Waechter (assistant/tempo.py) und die AFK-Pause nur noch nach Leerlauf."""
from __future__ import annotations

import sys
import threading
import time
from types import SimpleNamespace

import pytest

from assistant import shell_start as S
from assistant import tempo as T
from assistant.config import PermissionSettings
from assistant.permissions import PermissionManager
from assistant.tools.base import ToolContext
from assistant.tools.shell import ShellTool

nur_windows = pytest.mark.skipif(sys.platform != "win32", reason="cmd/PowerShell")


def _ctx(tmp_path, gefragt=None, **kw):
    def frage(text, _risk):
        if gefragt is not None:
            gefragt.append(text)
        return True

    pm = PermissionManager(PermissionSettings(**{"safe_mode": False, "auto_confirm": gefragt is None, **kw}), tmp_path,
                           confirm_fn=frage, app_root=tmp_path / "app")
    return ToolContext(permissions=pm)


# ------------------------------------------------------------------------------------------- Shell
@nur_windows
def test_mehrzeiliger_python_code_laeuft_ganz(tmp_path):
    """Der gemessene Fehler: cmd schnitt am ersten Umbruch ab -> 'Rueckgabecode 0' ohne Ausgabe."""
    t, ctx = ShellTool(), _ctx(tmp_path)
    (tmp_path / "a b").mkdir()
    (tmp_path / "a b" / "d.txt").write_text("hallo welt", encoding="utf-8")
    aus = t.run(ctx, f'cd /d "{tmp_path}\\a b" && py -3 -c "\nimport sys\ns=open(\'d.txt\').read()\n'
                     f'for w in s.split():\n    print(w.upper())\nprint(\\"fertig\\")\n" 2>&1')
    assert "HALLO" in aus and "WELT" in aus and "fertig" in aus and "Rueckgabecode: 0" in aus
    aus = t.run(ctx, 'py -3 -c "\nprint(1)\nprint(2)\n" | findstr 2')      # mit Pipe dahinter: ueber Datei
    assert "2" in aus.split("Ausgabe:")[1] and "1" not in aus.split("Ausgabe:")[1]


@nur_windows
def test_mehrere_zeilen_und_powershell(tmp_path):
    t, ctx = ShellTool(), _ctx(tmp_path)
    aus = t.run(ctx, "echo eins\r\nrem Kommentar\r\necho zwei\r\n")
    assert "eins" in aus and "zwei" in aus and "Kommentar" not in aus
    for n in ("x.txt", "y.txt", "z.log"):
        (tmp_path / n).write_text("1")
    aus = t.run(ctx, "Get-ChildItem *.txt | Sort-Object Name | Select-Object -ExpandProperty Name")
    assert "x.txt" in aus and "y.txt" in aus and "z.log" not in aus
    aus = t.run(ctx, "gibtsnicht.exe | Select-Object -First 1")
    assert "Rueckgabecode: 1" in aus


@nur_windows
def test_powershell_erkennung():
    ja = ["Get-ChildItem C:\\", "gh auth status 2>&1 | Select-Object -First 6", "$env:TEMP", "$x = 5; $x",
          "[Environment]::OSVersion", "Remove-Item x"]
    nein = ["dir /b", 'echo "Get-ChildItem"', "powershell -Command \"Get-Date\"", "git log --pretty=format", "npm run x-y",
            "cmd /c dir", 'py -c "import re; re.sub(\'get-x\',1)"']
    assert [S.ist_powershell(b) for b in ja] == [True] * len(ja)
    assert [S.ist_powershell(b) for b in nein] == [False] * len(nein)


@nur_windows
def test_python_platzhalter(monkeypatch):
    monkeypatch.setattr(S.shutil, "which", lambda n: {"python": r"C:\x\WindowsApps\python.exe", "py": r"C:\Windows\py.exe"}.get(n))
    assert S.python_ersetzen("python -m http.server") == "py -3 -m http.server"
    assert S.python_ersetzen("cd x && python3 a.py") == "cd x && py -3 a.py"
    assert S.python_ersetzen("echo python ist toll") == "echo python ist toll"
    monkeypatch.setattr(S.shutil, "which", lambda n: r"C:\Python\python.exe")
    assert S.python_ersetzen("python a.py") == "python a.py"


def test_buendeln_befehle_und_python(tmp_path):
    t, ctx = ShellTool(), _ctx(tmp_path)
    aus = t.run(ctx, befehle=["echo erster", "echo zweiter"], python="x = 'mit \"Anfuehrung\" und %d' % 7\nprint(x)")
    assert "### 1)" in aus and "erster" in aus and "### 2)" in aus and "zweiter" in aus
    assert "### 3) Python-Skript" in aus and 'mit "Anfuehrung" und 7' in aus
    assert (tmp_path / "neben.py").write_text("WERT = 41") and "42" in t.run(ctx, python="import neben\nprint(neben.WERT+1)")
    assert "Bitte" in t.run(ctx) and "Hoechstens" in t.run(ctx, befehle=["echo x"] * 30)
    assert "(keine Ausgabe)" in t.run(ctx, python="x = 1")


def test_jede_zeile_wird_geprueft(tmp_path):
    """Jetzt laufen alle Zeilen - also muss die Rueckfrage sie auch alle sehen, und die Kurzliste gilt nicht."""
    gefragt = []
    ctx = _ctx(tmp_path, gefragt, shell_allowlist=["echo"])
    ShellTool().run(ctx, "echo harmlos")
    assert gefragt == []
    ShellTool().run(ctx, "echo harmlos\necho nochwas")
    ShellTool().run(ctx, python="print('tief drin')")
    assert "nochwas" in gefragt[0] and "tief drin" in gefragt[1]
    ctx = _ctx(tmp_path, shell_denylist=["verboten"])
    assert "Nicht ausgefuehrt" in ShellTool().run(ctx, "echo a\necho verboten")
    aus = ShellTool().run(ctx, befehle=["echo gut", "echo verboten"])
    assert "gut" in aus and "Nicht ausgefuehrt" in aus


def test_loeschen_per_python_bleibt_im_afk_gesperrt(tmp_path):
    ctx = _ctx(tmp_path, vollzugriff=True, rechte_modus="alles") if "rechte_modus" in PermissionSettings.__dataclass_fields__ \
        else _ctx(tmp_path, vollzugriff=True)
    opfer = tmp_path / "wichtig.txt"
    opfer.write_text("x")
    ctx.permissions.afk_handlungsfrei = lambda: True
    ctx.permissions.begin_away()
    for code in (f"import os\nos.remove({str(opfer)!r})", f"import pathlib\npathlib.Path({str(opfer)!r}).unlink()",
                 "import shutil\nshutil.rmtree('x')"):
        assert "Nicht ausgefuehrt" in ShellTool().run(ctx, python=code)
    assert opfer.exists()


def test_stopp_raeumt_die_skript_datei_weg(tmp_path):
    from assistant.cancel import Abgebrochen

    ctx, ev = _ctx(tmp_path), threading.Event()
    ctx.extra["cancel_event"] = ev
    vorher = S._python_datei
    pfade = []
    S._python_datei = lambda code: pfade.append(vorher(code)) or pfade[-1]
    try:
        threading.Timer(0.8, ev.set).start()
        with pytest.raises(Abgebrochen):
            ShellTool().run(ctx, python="import time\ntime.sleep(30)")
    finally:
        S._python_datei = vorher
    time.sleep(0.3)
    import os

    assert pfade and not os.path.exists(pfade[0])


# ------------------------------------------------------------------------------------------- Tempo-Waechter
def test_haeppchen_bekommt_die_ganze_datei(tmp_path):
    datei = tmp_path / "vorlage.html"
    datei.write_text("\n".join(f"zeile {i}" for i in range(608)), encoding="utf-8")
    w = T.TempoWaechter(_ctx(tmp_path))

    def ruf(a, b):
        return w.nach_werkzeug("shell_befehl", {
            "befehl": f'cd /d "{tmp_path}" && py -3 -c "s=open(\'vorlage.html\',encoding=\'utf-8\').read().splitlines();'
                      f'print(s[{a}:{b}])" 2>&1'})

    assert ruf(0, 70) == "" and ruf(70, 140) == ""
    dritte = ruf(140, 200)
    assert "ganze Datei" in dritte and "zeile 0" in dritte and "zeile 607" in dritte
    assert "zeile" not in ruf(200, 260)                          # nur einmal
    datei.write_text("neu", encoding="utf-8")                   # geaendert: darf sie wieder mitliefern
    assert "ganze Datei" in ruf(260, 300)


def test_gesperrte_und_grosse_dateien_werden_nicht_mitgeliefert(tmp_path):
    (tmp_path / "app" / "data" / "netz").mkdir(parents=True)
    geheim = tmp_path / "app" / "data" / "netz" / "familie.json"
    geheim.write_text('{"schluessel": "STRENGGEHEIM"}')
    gross = tmp_path / "gross.txt"
    gross.write_text("x" * 79 + "\n" * 1 + ("y" * 79 + "\n") * 3000)
    w = T.TempoWaechter(_ctx(tmp_path))
    aus = [w.nach_werkzeug("shell_befehl", {"befehl": f'type "{geheim}"'}) for _ in range(4)]
    assert "STRENGGEHEIM" not in "".join(aus)
    aus = [w.nach_werkzeug("shell_befehl", {"befehl": f'type "{gross}"'}) for _ in range(3)]
    assert "python" in aus[-1] and "yyyy" not in aus[-1]


def test_einzelschritte_hinweis_dosiert(tmp_path):
    w = T.TempoWaechter(_ctx(tmp_path))
    aus = [bool(w.nach_werkzeug("shell_befehl", {"befehl": f"echo {i}"})) for i in range(60)]
    assert [i + 1 for i, a in enumerate(aus) if a] == list(T.EINZELN_AB)
    w = T.TempoWaechter(_ctx(tmp_path))
    assert not any(w.nach_werkzeug("maus_klick", {"x": i}) for i in range(60))          # Bildschirm: geht nur einzeln
    assert not any(w.nach_werkzeug("shell_befehl", {"befehl": "echo"}, in_runde=3) for _ in range(60))   # buendelt schon


def test_regeln_im_prompt_sagen_grosse_schritte():
    from assistant.personality import _SPAR_SKILLS

    assert "GROSSE SCHRITTE" in _SPAR_SKILLS and "befehle" in _SPAR_SKILLS and "AM STUECK" in _SPAR_SKILLS
    assert "statt vieler paralleler Versuche" not in _SPAR_SKILLS


# ------------------------------------------------------------------------------------------- AFK
def test_afk_pause_nur_nach_leerlauf(monkeypatch):
    from assistant import abwesend as A

    assert A._pausenlaenge(20.0, 30.0) == A.KURZE_PAUSE_S and A._pausenlaenge(20.0, 0.3) == 20.0
    assert A._pausenlaenge(0.0, 30.0) == 0.0
    pausen = []
    monkeypatch.setattr(A, "_pause", lambda ev, s, wake=None: pausen.append(s))
    uhr = SimpleNamespace(t=0.0)
    monkeypatch.setattr(A.time, "monotonic", lambda: uhr.t)
    dauer = iter([30.0, 0.5, 12.0])

    def runde(_prompt):
        uhr.t += next(dauer)

    A.run_session(A.AfkSession(max_rounds=3, pause_seconds=20.0), runde, lambda: 0.0)
    assert pausen[:2] == [A.KURZE_PAUSE_S, 20.0]


def test_lokale_gehirne_lesen_kleinere_abschnitte(tmp_path):
    from assistant.tools.filesystem import _CHARS_LOKAL, ReadFileTool

    (tmp_path / "g.txt").write_text(("x" * 99 + "\n") * 500, encoding="utf-8")        # 50.000 Zeichen
    ctx = _ctx(tmp_path)
    assert "weiterlesen mit" not in ReadFileTool().run(ctx, "g.txt")
    ctx.extra["gehirn_lokal"] = True
    aus = ReadFileTool().run(ctx, "g.txt")
    assert "weiterlesen mit" in aus and len(aus) < _CHARS_LOKAL + 500
