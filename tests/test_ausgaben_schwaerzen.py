"""Schluessel in Befehls-Ausgaben (19.12.2026): Nova las mit 'gh auth token' den GitHub-Schluessel aus, er stand dann im
Chat. Alle Schluessel hier sind erfunden und werden zur Laufzeit zusammengesetzt (sonst schlagen Schluessel-Scanner an)."""
from __future__ import annotations

import sys
import time

import pytest

from assistant import geheimnisse as G
from assistant.config import PermissionSettings
from assistant.permissions import PermissionManager
from assistant.tools.base import ToolContext
from assistant.tools.filesystem import EditFileTool, ReadFileTool, WriteFileTool
from assistant.tools.shell import ShellTool

Z = "aB3dE5fG7hJ9kL1mN3pQ5rS7tU9vW1xY3zA5"          # 36 Zeichen, gemischt
GH = "gh" + "o_" + Z


def _ctx(tmp_path, **kw):
    pm = PermissionManager(PermissionSettings(**{"safe_mode": False, "auto_confirm": True, **kw}), tmp_path,
                           confirm_fn=lambda *_a: True, app_root=tmp_path / "app")
    return ToolContext(permissions=pm)


@pytest.mark.parametrize("text", [
    GH, "ghp_" + Z, "github_pat_" + Z, "glpat-" + Z[:20], "sk-" + Z, "sk-ant-api03-" + Z, "AIza" + Z, "rnd_" + Z,
    "nvapi-" + Z, "hf_" + Z, "AKIA" + "ABCDEFGH12345678", "npm_" + Z, "xoxb-" + "123456789012-" + Z,
    "123456789" + ":AA" + (Z + Z)[:33], "eyJ" + Z + "." + Z + "." + Z, "ya29." + Z,
    "https://discord.com/api/webhooks/" + "123456789012345678/" + Z])
def test_bekannte_formate_sind_weg(text):
    neu, n = G.ausgabe_schwaerzen(f"Ausgabe: {text}\nEnde")
    assert n == 1 and Z[:12] not in neu and "Ausgabe:" in neu and neu.endswith("Ende")


@pytest.mark.parametrize("zeile, geheim", [
    ("DB_PASSWORD=Sommer!2026", "Sommer!2026"), ("export RENDER_API_KEY=" + Z, Z), ('"password": "geheimesWort"', "geheimesWort"),
    ("password=hunter2026x", "hunter2026x"), ("client_secret: " + Z, Z), ('"SecretAccessKey": "' + Z + '"', Z),
    ("Authorization: Bearer " + Z, Z), ("curl -H 'Authorization: Basic dXNlcjpwYXNzd29ydDEy'", "dXNlcjpwYXNzd29ydDEy"),
    ("origin https://nutzer:" + Z + "@github.com/x/y.git", Z), ("http://127.0.0.1:5000/?t=" + Z, Z),
    ("$env:MEIN_TOKEN = '" + Z + "'", Z), ("access_token=" + Z + "&x=1", Z)])
def test_benannte_geheimnisse(zeile, geheim):
    neu, n = G.ausgabe_schwaerzen(zeile)
    assert n >= 1 and geheim not in neu


@pytest.mark.parametrize("text", [
    "commit 8854a2f0c1d2e3f405162738495a6b7c8d9e0f1a", "sha256: 79413df8bbdf9d17e783ff68214e7e10bcff2eb59a767",
    "max_tokens: 4096", "total_tokens=123456789012", "token = get_token()", "password: str = ''", "password: Optional[str]",
    "self.token = config.token", "api_key = os.environ['X']", "password=%PASS%", "TOKEN=$TOKEN", "Error code: 404",
    "ANTHROPIC_API_KEY=sk-ant-dein-schluessel-hier", "KEY_FILE=C:\\Users\\x\\id.pem", "PRIMARY_KEY=id",
    '"passwort": "Passwort"', "secret: undefined", "tokenizer_config: bert", "PWD=/c/Users/x1y2",
    "Schluessel: siehe Einstellungen", "https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=120", "SCP Secret Laboratory",
    "550e8400-e29b-41d4-a716-446655440000", "git@github.com:GermanClaude/repo.git", "token_count = len(tokens2)"])
def test_normales_bleibt_lesbar(text):
    assert G.ausgabe_schwaerzen(text) == (text, 0)


def test_namenloser_schluessel_nur_wenn_danach_gefragt():
    assert G.ausgabe_schwaerzen(Z + "\n", "gcloud auth print-access-token")[1] == 1
    assert G.ausgabe_schwaerzen(Z + "\n", "type C:\\x\\gh_tok.txt")[1] == 1
    assert G.ausgabe_schwaerzen(Z + "\n", "dir /b")[1] == 0
    assert G.ausgabe_schwaerzen("SLAntiCheatLoader64Extra\n", 'cd "C:\\SCP Secret Laboratory" && dir /b')[1] == 0
    assert G.ausgabe_schwaerzen("8854a2f0c1d2e3f405162738495a6b7c8d9e0f1a\n", "git rev-parse token-fix")[1] == 0


def test_privater_schluessel_auch_abgeschnitten():
    block = "-----BEGIN OPENSSH PRIVATE KEY-----\n" + (Z * 2 + "\n") * 5
    for text in (block + "-----END OPENSSH PRIVATE KEY-----\nrest", block):
        neu, n = G.ausgabe_schwaerzen("vor\n" + text)
        assert n == 1 and Z[:12] not in neu and neu.startswith("vor")
    assert G.ausgabe_schwaerzen('git grep -e "BEGIN PRIVATE KEY-----" -e x')[1] == 0


def test_grosse_ausgaben_bleiben_schnell():
    t = time.perf_counter()
    for text in ("password" * 4000, "a=b " * 8000, "token: " * 5000, "-----BEGIN PRIVATE KEY-----\nAAAA" * 800, "x" * 40_000,
                 "://a:" * 8000):
        G.ausgabe_schwaerzen(text, "type .env")
    assert time.perf_counter() - t < 5


# ------------------------------------------------------------------------------------------- in den Werkzeugen
def test_shell_ausgabe_und_hinweis(tmp_path):
    (tmp_path / "ablage.txt").write_text(GH, encoding="utf-8")
    ctx, t = _ctx(tmp_path), ShellTool()
    code = "print(open('ablage.txt').read()); import sys; print('warn', open('ablage.txt').read(), file=sys.stderr)"
    aus = t.run(ctx, python=code)
    assert Z[:10] not in aus and aus.count(G.ERSATZ) == 2 and "2 Geheimnis(se)" in aus and "Variable" in aus
    # benutzen geht weiter - nur zeigen nicht
    aus = t.run(ctx, python="s = open('ablage.txt').read(); print(len(s), s.startswith('gh'))")
    assert f"{len(GH)} True" in aus and "geschwaerzt" not in aus
    aus = t.run(ctx, befehle=["echo normal", "type ablage.txt" if sys.platform == "win32" else "cat ablage.txt"])
    assert "normal" in aus and Z[:10] not in aus


def test_schluessel_an_der_kuerzungsgrenze(tmp_path):
    from assistant.tools.shell import _MAX_OUTPUT

    code = f"print('x' * {_MAX_OUTPUT - 12} + ' ' + {GH[:4]!r} + {Z!r} + ' ende')"
    aus = ShellTool().run(_ctx(tmp_path), python=code)
    assert GH[:7] not in aus


def test_abschaltbar_aber_eigene_schluessel_nie(tmp_path, monkeypatch):
    from assistant.tools import build_registry

    monkeypatch.setenv("DEEPSEEK_API_KEY", "sk-eigener" + Z)
    (tmp_path / "a.txt").write_text(GH + "\nsk-eigener" + Z, encoding="utf-8")
    ctx = _ctx(tmp_path, ausgaben_schwaerzen=False)
    aus, _f = build_registry().execute(ctx, "shell_befehl", {"python": "print(open('a.txt').read())"})
    assert GH in aus and "sk-eigener" not in aus


def test_datei_lesen_und_schreibsperre(tmp_path):
    """Der Platzhalter darf nie ueber einen echten Schluessel geschrieben werden."""
    d = tmp_path / "konfig.py"
    d.write_text(f"TOKEN = '{GH}'\nfarbe = 'rot'\n", encoding="utf-8")
    ctx = _ctx(tmp_path)
    gelesen = ReadFileTool().run(ctx, "konfig.py")
    assert Z[:10] not in gelesen and "farbe = 'rot'" in gelesen and "geschwaerzt" in gelesen
    for versuch in (WriteFileTool().run(ctx, "konfig.py", f"TOKEN = '{G.ERSATZ}'\nfarbe = 'blau'\n"),
                    WriteFileTool().run(ctx, "konfig.py", G.ERSATZ, anhaengen=True),
                    EditFileTool().run(ctx, "konfig.py", "farbe = 'rot'", f"x = '{G.ERSATZ}'"),
                    ShellTool().run(ctx, python=f"open('konfig.py','w').write('{G.ERSATZ}')")):
        assert "Nicht ausgefuehrt" in versuch
    assert GH in d.read_text(encoding="utf-8")
    assert "Geaendert" in EditFileTool().run(ctx, "konfig.py", "farbe = 'rot'", "farbe = 'blau'")
    assert GH in d.read_text(encoding="utf-8") and "blau" in d.read_text(encoding="utf-8")


def test_tempo_waechter_liefert_keine_schluessel_nach(tmp_path, monkeypatch):
    """Regression aus 2.99: die nachgelieferte ganze Datei ging am Filter vorbei."""
    from assistant.tempo import TempoWaechter

    monkeypatch.setenv("GEMINI_API_KEY", "eigenerwert" + Z)
    (tmp_path / "n.txt").write_text(f"zeile\nMEIN_PASSWORT=Sommer!2026\n{GH}\neigenerwert{Z}\n", encoding="utf-8")
    w = TempoWaechter(_ctx(tmp_path))
    aus = [w.nach_werkzeug("shell_befehl", {"befehl": f'type "{tmp_path}\\n.txt"' if sys.platform == "win32"
                                            else f'cat "{tmp_path}/n.txt"'}) for _ in range(3)][-1]
    assert "ganze Datei" in aus and "zeile" in aus and Z[:10] not in aus and "Sommer" not in aus


def test_schalter_in_den_einstellungen():
    from assistant.einstellungen import SCHEMA

    assert any(s[:2] == ("permissions", "ausgaben_schwaerzen") for s in SCHEMA) and PermissionSettings().ausgaben_schwaerzen
