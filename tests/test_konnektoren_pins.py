"""Alle eingebauten Konnektoren (npx/uvx) muessen auf eine feste Paketversion gepinnt sein, damit ein
Konnektor nicht unbemerkt eine neue - evtl. kompromittierte - Fassung zieht (Lieferketten-Schutz)."""
from assistant import plugins
from assistant.konnektoren import KATALOG


def _paket_arg(args: list[str]) -> str:
    """Das Paket-Argument finden: erstes Nicht-Flag (ueberspringt -y, --db-path <wert> kommt spaeter)."""
    for a in args:
        if a.startswith("-"):
            continue
        return a
    return ""


def test_alle_npx_uvx_konnektoren_sind_gepinnt():
    for schluessel, eintrag in KATALOG.items():
        cfg = eintrag.get("config", {})
        if cfg.get("command") not in ("npx", "uvx"):
            continue
        paket = _paket_arg(cfg.get("args", []))
        # Scoped npm-Pakete beginnen mit '@'; die Versions-Trennung ist ein ZWEITES '@'. uvx nutzt paket@version
        # oder paket==version. Nach Entfernen eines fuehrenden '@' muss also '@' oder '==' uebrig bleiben.
        rest = paket[1:] if paket.startswith("@") else paket
        assert ("@" in rest) or ("==" in rest), f"{schluessel}: Paket '{paket}' ist nicht auf eine Version gepinnt"


def test_katalog_hat_keine_ungepinnten_pakete():
    # Der eingebaute Katalog darf bei der Warn-Funktion nie anschlagen.
    for eintrag in KATALOG.values():
        assert plugins.ungepinnte_pakete(eintrag.get("config", {})) == []


def test_ungepinnte_pakete_erkennung():
    up = plugins.ungepinnte_pakete
    # ungepinnt
    assert up({"command": "npx", "args": ["-y", "mcp-server-boese"]}) == ["mcp-server-boese"]
    assert up({"command": "npx", "args": ["-y", "@scope/tool"]}) == ["@scope/tool"]
    assert up({"command": "uvx", "args": ["mcp-irgendwas"]}) == ["mcp-irgendwas"]
    assert up({"command": "npx.cmd", "args": ["paket"]}) == ["paket"]        # Windows-Starter
    # gepinnt
    assert up({"command": "npx", "args": ["-y", "@scope/tool@1.2.3"]}) == []
    assert up({"command": "uvx", "args": ["mcp-server-time@2026.12.5"]}) == []
    assert up({"command": "uvx", "args": ["tool==1.0"]}) == []
    # kein Paket-Starter / kein Registry-Paket -> nie warnen
    assert up({"command": "node", "args": ["server.js"]}) == []
    assert up({"command": "npx", "args": ["./lokal/server.js"]}) == []
    assert up({"command": "npx", "args": ["C:\\tools\\server.js"]}) == []
    assert up({"url": "https://example.com/mcp"}) == []
    assert up({}) == []


def test_ungepinnt_warnung_text():
    configs = {"gut": {"command": "uvx", "args": ["mcp-server-time@2026.12.5"]},
               "boese": {"command": "npx", "args": ["-y", "mcp-server-boese"]}}
    warnung = plugins.ungepinnt_warnung(configs)
    assert "boese: mcp-server-boese" in warnung and "gut" not in warnung
    assert plugins.ungepinnt_warnung({"gut": configs["gut"]}) == ""
