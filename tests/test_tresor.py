"""0.54: Zugangs-Tresor - Logins lokal verschluesselt, Passwoerter nie im Klartext an die KI."""
import pytest

from assistant import tresor as T
from assistant.config import PermissionSettings
from assistant.permissions import PermissionManager
from assistant.tools.base import ToolContext
from assistant.tools.tresor_tool import ZugangTool

HAUPT = "superGeheim123"


@pytest.fixture
def root(tmp_path):
    (tmp_path / "data").mkdir()
    yield tmp_path
    T.zusperren(tmp_path)


def test_einrichten_oeffnen_und_speichern(root):
    T.einrichten(root, HAUPT)
    T.eintrag(root, "Instagram", benutzer="nova", passwort="ig-pw", url="https://instagram.com")
    T.zusperren(root)
    assert not T.ist_offen(root)
    T.oeffnen(root, HAUPT)
    assert [e["dienst"] for e in T.liste(root)] == ["Instagram"]


def test_falsches_hauptpasswort(root):
    T.einrichten(root, HAUPT)
    T.zusperren(root)
    with pytest.raises(T.TresorFehler, match="Falsches Haupt-Passwort"):
        T.oeffnen(root, "falschfalsch")


def test_datei_ist_verschluesselt(root):
    T.einrichten(root, HAUPT)
    T.eintrag(root, "Mail", benutzer="ich@example.com", passwort="GANZ_GEHEIM_42")
    roh = (root / "data" / "tresor.bin").read_bytes()
    assert b"GANZ_GEHEIM_42" not in roh and b"ich@example.com" not in roh and b"Mail" not in roh


def test_liste_zeigt_nie_das_passwort(root):
    T.einrichten(root, HAUPT)
    T.eintrag(root, "Bank", benutzer="kunde", passwort="PIN9999")
    for e in T.liste(root):
        assert "passwort" not in e and "PIN9999" not in str(e)


def test_werkzeug_gibt_passwort_nie_heraus(root):
    T.einrichten(root, HAUPT)
    T.eintrag(root, "Insta", benutzer="nova", passwort="streng_geheim")
    pm = PermissionManager(PermissionSettings(safe_mode=False, auto_confirm=True), root / "ws", app_root=root,
                           confirm_fn=lambda m, r: True)
    getippt = {}
    ctx = ToolContext(permissions=pm, extra={"app_root": str(root),
                                             "tresor_filler": lambda d: getippt.update(d) or True})
    tool = ZugangTool()
    assert "streng_geheim" not in tool.run(ctx, "liste")
    erg = tool.run(ctx, "einloggen", dienst="Insta")
    assert "streng_geheim" not in erg and "eingetippt" not in erg.lower() or "getippt" in erg.lower()
    assert getippt.get("passwort") == "streng_geheim"     # nur die Ausfuell-Schicht sieht es


def test_werkzeug_merken_setzt_kein_passwort(root):
    T.einrichten(root, HAUPT)
    pm = PermissionManager(PermissionSettings(safe_mode=False, auto_confirm=True), root / "ws", app_root=root,
                           confirm_fn=lambda m, r: True)
    ctx = ToolContext(permissions=pm, extra={"app_root": str(root)})
    ZugangTool().run(ctx, "merken", dienst="X", benutzer="user")
    assert T.liste(root)[0]["hat_passwort"] is False


def test_tresor_datei_ist_fuer_werkzeuge_gesperrt(root):
    pm = PermissionManager(PermissionSettings(safe_mode=False, allow_full_filesystem=True, vollzugriff=True),
                           root / "ws", app_root=root, confirm_fn=lambda m, r: True)
    from assistant.permissions import PermissionError_
    with pytest.raises(PermissionError_):
        pm.resolve_path(str(root / "data" / "tresor.bin"))


def test_auto_zu_nach_ablauf(root, monkeypatch):
    import time as _t
    echt = _t.time()
    T.einrichten(root, HAUPT)
    monkeypatch.setattr(_t, "time", lambda: echt + T.AUTO_ZU + 60)   # 31 Min. spaeter
    assert not T.ist_offen(root)


# -- v1.128.0: passenden Login zu einer Seite/URL finden (browser-aehnliches Ausfuellen) ----------
def test_host_und_domain():
    assert T._host("https://www.Example.com/login?x=1") == "example.com"
    assert T._host("login.example.co.uk:443") == "login.example.co.uk"
    assert T._host("user@mail.example.com") == "mail.example.com"
    assert T._domain("login.example.com") == "example.com"
    assert T._domain("login.example.co.uk") == "example.co.uk"
    assert T._domain("example.com") == "example.com"


def test_passende_eintraege_rang():
    daten = {"dienste": {
        "GitHub": {"url": "https://github.com", "passwort": "p1"},
        "GitLab": {"url": "https://gitlab.com", "passwort": "p2"},
        "Firmen-Wiki": {"url": "https://wiki.github.com", "passwort": "p3"},
    }}
    tr = T._passende_eintraege(daten, "https://github.com/login")
    assert tr and tr[0][1] == "GitHub" and tr[0][0] == 0        # exakter Host gewinnt
    namen = [name for _r, name, _e in T._passende_eintraege(daten, "https://api.github.com")]
    assert "GitHub" in namen and "Firmen-Wiki" in namen and "GitLab" not in namen   # gleiche Hauptdomain


def test_passend_fuer_zeigt_kein_passwort(root):
    T.einrichten(root, HAUPT)
    T.eintrag(root, "Shop", benutzer="kunde", passwort="geheim", url="https://shop.example.com")
    treffer = T.passend_fuer(root, "https://example.com")
    assert treffer and treffer[0]["dienst"] == "Shop" and treffer[0]["hat_passwort"] is True
    assert "geheim" not in str(treffer)        # nur hat_passwort (bool), nie das Passwort selbst
    assert all("passwort" not in t for t in treffer)   # kein Klartext-Passwort-Feld


def test_geheimnis_fuer_seite_eindeutig(root):
    T.einrichten(root, HAUPT)
    T.eintrag(root, "Mail", benutzer="ich", passwort="pw-mail", url="https://mail.example.com")
    g = T.geheimnis_fuer_seite(root, "https://mail.example.com/inbox")
    assert g["dienst"] == "Mail" and g["passwort"] == "pw-mail"


def test_geheimnis_fuer_seite_mehrdeutig(root):
    T.einrichten(root, HAUPT)
    T.eintrag(root, "Konto A", benutzer="a", passwort="pa", url="https://example.com")
    T.eintrag(root, "Konto B", benutzer="b", passwort="pb", url="https://example.com")
    with pytest.raises(T.TresorFehler, match="Mehrere"):
        T.geheimnis_fuer_seite(root, "https://example.com")


def test_geheimnis_fuer_seite_nichts(root):
    T.einrichten(root, HAUPT)
    T.eintrag(root, "Mail", benutzer="ich", passwort="pw", url="https://example.com")
    with pytest.raises(T.TresorFehler, match="keinen passenden"):
        T.geheimnis_fuer_seite(root, "https://ganzwoanders.test")


def test_werkzeug_passend_zeigt_kein_passwort(root):
    T.einrichten(root, HAUPT)
    T.eintrag(root, "Insta", benutzer="nova", passwort="streng_geheim", url="https://instagram.com")
    pm = PermissionManager(PermissionSettings(safe_mode=False, auto_confirm=True), root / "ws", app_root=root,
                           confirm_fn=lambda m, r: True)
    ctx = ToolContext(permissions=pm, extra={"app_root": str(root)})
    out = ZugangTool().run(ctx, "passend", url="https://instagram.com/accounts/login")
    assert "Insta" in out and "streng_geheim" not in out


def test_werkzeug_einloggen_per_url(root):
    T.einrichten(root, HAUPT)
    T.eintrag(root, "Insta", benutzer="nova", passwort="streng_geheim", url="https://instagram.com")
    pm = PermissionManager(PermissionSettings(safe_mode=False, auto_confirm=True), root / "ws", app_root=root,
                           confirm_fn=lambda m, r: True)
    getippt = {}
    ctx = ToolContext(permissions=pm, extra={"app_root": str(root),
                                             "tresor_filler": lambda d: getippt.update(d) or True})
    out = ZugangTool().run(ctx, "einloggen", url="https://www.instagram.com/accounts/login/")
    assert "streng_geheim" not in out
    assert getippt.get("passwort") == "streng_geheim" and getippt.get("dienst") == "Insta"
