"""Verschleierungs-Erkennung (permissions._ist_verschleiert): erkennt codierte/versteckte Shell-Befehle
auch dann, wenn sie mit PowerShell-Abkuerzungen, Unicode-Strichen, Tabs/Mehrfach-Leerraum oder
cmd-Trennzeichen getarnt werden. Und sie meldet NICHT bei harmlosen -e-Flags (grep/node/sed)."""
import pytest

from assistant.permissions import _ist_verschleiert

B64 = "SQBFAFgAIAAoAE4AZQB3AC0ATwBiAGoAZQBjAHQA"   # langer Base64-Block (>20 Zeichen)

VERSCHLEIERT = [
    f"powershell -EncodedCommand {B64}",
    f"powershell -encodedcommand {B64}",
    f"powershell -enc {B64}",
    f"powershell -enco {B64}",
    f"powershell -encod {B64}",
    f"powershell -encode {B64}",
    f"powershell -encoded {B64}",
    f"powershell /enc {B64}",
    f"powershell –enc {B64}",          # En-Strich statt Bindestrich
    f"powershell -enc\t{B64}",              # Tabulator als Trenner
    f"powershell -enc    {B64}",            # mehrere Leerzeichen
    f"powershell -e^nc {B64}",              # cmd-Caret im Token
    "powershell -e`n`c " + B64,             # Backtick-Fragmente (PowerShell-Escape)
    f"powershell -e {B64}",                 # Kurzform -e + Base64
    f"pwsh -en {B64}",
    "powershell -nop -w hidden -enc " + B64,
    "cmd /k whoami",
    "cmd.exe /k dir",
    "powershell -WindowStyle Hidden -Command x",
    "powershell -w hidden -command x",
    "powershell -win hidden -command x",
    "powershell -windowst hidden -command x",
    "[Convert]::FromBase64String('QUJD')",
]

HARMLOS = [
    "grep -e foo bar.txt",
    'node -e "console.log(1)"',
    "sed -e s/a/b/ datei.txt",
    "powershell -encoding utf8 -command Get-Content x",
    "powershell -executionpolicy bypass -file skript.ps1",
    "powershell -windowstyle normal -command x",
    "cmd /c echo hallo",
    "dir /b",
    "ls -la",
    "git commit -m test",
]


@pytest.mark.parametrize("befehl", VERSCHLEIERT)
def test_erkennt_verschleierung(befehl):
    assert _ist_verschleiert(befehl) is True, befehl


@pytest.mark.parametrize("befehl", HARMLOS)
def test_meldet_keine_harmlosen(befehl):
    assert _ist_verschleiert(befehl) is False, befehl
