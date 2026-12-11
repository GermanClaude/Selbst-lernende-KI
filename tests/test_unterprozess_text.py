"""Unterprozesse im Textmodus brauchen errors=... (meist "replace"). Sonst bricht unter deutschem Windows der
ganze Aufruf mit UnicodeDecodeError ab, sobald die Ausgabe ein Umlaut aus der Konsolen-Codepage enthaelt:
'ue' ist in cp850 das Byte 0x81 - und das gibt es in cp1252 (Pythons Standard dort) gar nicht.
Echter Fehler bis 2.70 an 20 Stellen (z.B. Herunterfahren, Prozesslisten, Slicer, pip)."""
import ast
from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent / "assistant"
# Noch offen in Dateien, an denen gerade eine andere Sitzung arbeitet - dort nachziehen und dann streichen.
NOCH_OFFEN: set[str] = set()


def test_cp850_umlaut_waere_ohne_schutz_ein_absturz():
    roh = "Ungültiger Parameter".encode("cp850")
    try:
        roh.decode("cp1252")
        geht = True
    except UnicodeDecodeError:
        geht = False
    assert not geht                                            # genau das Problem ...
    assert roh.decode("cp1252", errors="replace")              # ... und so ist es entschaerft


def test_alle_unterprozesse_im_textmodus_sind_robust():
    fehlt = []
    for p in sorted(WURZEL.rglob("*.py")):
        if p.name in NOCH_OFFEN:
            continue
        for n in ast.walk(ast.parse(p.read_text(encoding="utf-8"))):
            if not isinstance(n, ast.Call):
                continue
            f = n.func
            name = f.attr if isinstance(f, ast.Attribute) else (f.id if isinstance(f, ast.Name) else "")
            if name not in ("run", "Popen", "check_output", "check_call"):
                continue
            kws = {k.arg: k.value for k in n.keywords}
            text = kws.get("text") or kws.get("universal_newlines")
            if isinstance(text, ast.Constant) and text.value is True and "errors" not in kws:
                fehlt.append(f"{p.relative_to(WURZEL)}:{n.lineno}")
    assert fehlt == [], "Unterprozess im Textmodus ohne errors=: " + ", ".join(fehlt)
