"""Abfrage-Plan aus dem Codegenerator (Owner-Wunsch 16.12.2026): der Herausgeber steuert ohne Nova-Update,
welche ZUSAETZLICHEN Angaben die Nutzeruebersicht mitschickt und welche freiwilligen Fragen Nova stellt.

Sicherheit und Recht - bewusst eng:
* Nova nimmt NUR einen Plan an, den der Codegenerator mit dem privaten Schluessel des Herausgebers unterschrieben
  hat (premium.signatur_ok). Ein gefaelschter oder veraenderter Plan wird verworfen.
* Der Plan kann nur EINTRAEGE AUS DEM FESTEN KATALOG UNTEN ein- und ausschalten. Er kann keine Befehle, Dateien,
  Pfade oder neuen Datenarten anfordern - sonst waere das eine Hintertuer in jeden Nova-PC. Neue Angaben kommen
  nur per Update dazu (und stehen dann in DATENSCHUTZ.md 3.9a).
* Fragen sind freiwillig: Nova zeigt sie an, der Mensch antwortet oder lehnt ab. Jede Frage nur einmal.

Transport: Der Plan kommt als Rundruf-Nachricht des Entwicklers ("[[NOVA-ABFRAGEPLAN]]<json-b64>.<sig-b64>")
ueber den bestehenden Nachrichten-Kanal des Feedback-Skripts - kein neuer Server, keine Skript-Aenderung.
"""
from __future__ import annotations

import base64
import json
import shutil
import sys
import time
from pathlib import Path

MARKE = "[[NOVA-ABFRAGEPLAN]]"
MAX_FRAGEN = 3
MAX_FRAGE = 150
MAX_ANTWORT = 300


def _b64d(text: str) -> bytes:
    text = str(text or "").strip()
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


# ---------------------------------------------------------------------------- fester Katalog (nur lesend)
def _speicherplatz(root) -> dict:
    ziel = Path(root).anchor or str(Path(root))
    g = shutil.disk_usage(ziel)
    return {"frei_gb": round(g.free / 1e9, 1), "gesamt_gb": round(g.total / 1e9, 1)}


def _akku(root) -> dict:
    if sys.platform != "win32":
        return {}
    import ctypes

    class _Status(ctypes.Structure):
        _fields_ = [("ac", ctypes.c_byte), ("flag", ctypes.c_byte), ("prozent", ctypes.c_byte),
                    ("reserve", ctypes.c_byte), ("rest_s", ctypes.c_ulong), ("voll_s", ctypes.c_ulong)]

    st = _Status()
    if not ctypes.windll.kernel32.GetSystemPowerStatus(ctypes.byref(st)):
        return {}
    if st.flag & 128 or st.prozent < 0 or st.prozent > 100:
        return {"akku": "keiner"}
    return {"akku_prozent": int(st.prozent), "netzteil": st.ac == 1}


def _standard_browser(root) -> dict:
    if sys.platform != "win32":
        return {}
    import winreg

    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\Shell\Associations\UrlAssociations\https\UserChoice") as k:
            prog = str(winreg.QueryValueEx(k, "ProgId")[0])
    except OSError:
        return {}
    namen = {"MSEdgeHTM": "Edge", "ChromeHTML": "Chrome", "FirefoxURL": "Firefox", "BraveHTML": "Brave",
             "OperaStable": "Opera", "OperaGXStable": "Opera GX", "VivaldiHTM": "Vivaldi"}
    return {"browser": next((v for k_, v in namen.items() if prog.startswith(k_)), prog[:30])}


def _nova_einstellungen(root, config=None) -> dict:
    if config is None:
        return {}
    g = getattr(config, "gehirnwahl", None)
    c = getattr(config, "conversation", None)
    return {"autopilot": bool(getattr(g, "aktiv", False)), "gruendlich": str(getattr(g, "gruendlich", ""))[:10],
            "diskret": bool(getattr(c, "diskret", False)), "hintergrund": bool(getattr(c, "hintergrund_modus", False)),
            "sparmodus": str(getattr(getattr(config, "sparmodus", None), "stufe", "") or "")[:15]}


def _starts_7_tage(root) -> dict:
    try:
        eintraege = json.loads((Path(root) / "data" / "starts.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    grenze = time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(time.time() - 7 * 86400))
    neu = [e for e in eintraege if isinstance(e, dict) and str(e.get("zeit", "")) >= grenze]
    return {"starts": len(neu), "unerwartete_starts": sum(1 for e in neu if e.get("unerwartet"))}


def _fehler_7_tage(root) -> dict:
    log = Path(root) / "logs" / "ki.log"
    try:
        with open(log, "rb") as f:
            f.seek(max(0, log.stat().st_size - 2_000_000))
            text = f.read().decode("utf-8", "replace")
    except OSError:
        return {}
    return {"fehler_im_protokoll": text.count(" ERROR "), "warnungen_im_protokoll": text.count(" WARNING ")}


def _ki_apps(root) -> dict:
    try:
        roh = json.loads((Path(root) / "data" / "ki_apps.json").read_text(encoding="utf-8"))
        namen = [str(a.get("name") or a.get("id") or "")[:20] for a in (roh.get("gefunden") or []) if isinstance(a, dict)]
    except (OSError, ValueError, AttributeError):
        namen = []
    return {"ki_apps": [n for n in namen if n][:12]}


def _skalierung(root) -> dict:
    if sys.platform != "win32":
        return {}
    import ctypes

    try:
        dpi = int(ctypes.windll.user32.GetDpiForSystem())
    except (AttributeError, OSError):
        return {}
    return {"skalierung_prozent": round(dpi * 100 / 96)}


# id -> (Beschreibung fuer Generator + Datenschutz, Funktion). Alles nur lesend, keine Inhalte, keine Kennungen.
KATALOG = {
    "speicherplatz": ("Freier und gesamter Speicherplatz des Laufwerks, auf dem Nova liegt", _speicherplatz),
    "akku": ("Akku vorhanden, Ladestand und ob am Netzteil (Laptops)", _akku),
    "standard_browser": ("Welcher Browser als Standard eingestellt ist", _standard_browser),
    "nova_einstellungen": ("Novas Grundeinstellungen (Autopilot, Gegenpruefung, Diskret, Hintergrund, Sparmodus)",
                           _nova_einstellungen),
    "starts_7_tage": ("Wie oft Nova in 7 Tagen gestartet wurde (und wie oft unerwartet)", _starts_7_tage),
    "fehler_7_tage": ("Anzahl Fehler/Warnungen im Nova-Protokoll (nur Zahlen, kein Text)", _fehler_7_tage),
    "ki_apps": ("Welche anderen KI-Apps Nova auf dem PC gefunden hat (nur Namen)", _ki_apps),
    "skalierung": ("Bildschirm-Skalierung von Windows (z.B. 125 %)", _skalierung),
}


# ---------------------------------------------------------------------------- Plan pruefen / merken
def plan_aus_text(text: str, n: int | None = None) -> dict | None:
    """Rundruf-Text -> gepruefter Plan (oder None). Nur mit gueltiger Unterschrift des Herausgebers."""
    from . import premium

    text = str(text or "").strip()
    if not text.startswith(MARKE):
        return None
    rest = text[len(MARKE):]
    teile = rest.split(".")
    if len(teile) != 2:
        return None
    try:
        daten, sig = _b64d(teile[0]), _b64d(teile[1])
    except (ValueError, TypeError):
        return None
    if not premium.signatur_ok(daten, sig, n=n):
        return None
    try:
        plan = json.loads(daten.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return None
    if not isinstance(plan, dict) or plan.get("art") != "nova-abfrageplan":
        return None
    katalog = [k for k in (plan.get("katalog") or []) if isinstance(k, str) and k in KATALOG]
    fragen = []
    for f in (plan.get("fragen") or [])[:MAX_FRAGEN]:
        if not isinstance(f, dict) or not str(f.get("id") or "").strip() or not str(f.get("text") or "").strip():
            continue
        fragen.append({"id": str(f["id"])[:20], "text": str(f["text"])[:MAX_FRAGE],
                       "auswahl": [str(a)[:40] for a in (f.get("auswahl") or [])[:6] if str(a).strip()]})
    return {"erstellt": str(plan.get("erstellt") or "")[:25], "katalog": katalog, "fragen": fragen}


def plan_merken(stand: dict, nachrichten: list[dict], n: int | None = None) -> bool:
    """Neuesten gueltigen Plan aus den Nachrichten in den Telemetrie-Stand uebernehmen. True, wenn neu."""
    bester = None
    for m in nachrichten or []:
        plan = plan_aus_text(m.get("text") if isinstance(m, dict) else "", n=n)
        if plan and (bester is None or plan["erstellt"] > bester["erstellt"]):
            bester = plan
    alt = stand.get("abfrageplan") or {}
    if bester and bester["erstellt"] > str(alt.get("erstellt") or ""):
        stand["abfrageplan"] = bester
        return True
    return False


def zusatz_sammeln(root, plan: dict | None, config=None) -> dict:
    """Die im Plan eingeschalteten Katalog-Angaben lesen (jede fuer sich, ein Fehler stoert die anderen nie)."""
    out: dict = {}
    for k in (plan or {}).get("katalog") or []:
        eintrag = KATALOG.get(k)
        if not eintrag:
            continue
        try:
            fn = eintrag[1]
            wert = fn(root, config) if fn is _nova_einstellungen else fn(root)
        except Exception:  # noqa: BLE001 - nur lesen; geht es nicht, fehlt die Angabe eben
            wert = {}
        if wert:
            out[k] = wert
    return out


def offene_fragen(stand: dict) -> list[dict]:
    beantwortet = set(stand.get("fragen_erledigt") or [])
    return [f for f in ((stand.get("abfrageplan") or {}).get("fragen") or []) if f["id"] not in beantwortet]


def antwort_merken(stand: dict, frage_id: str, antwort: str | None) -> bool:
    """antwort=None heisst "Nein danke" (wird nicht gesendet, aber nie wieder gefragt)."""
    fid = str(frage_id or "")[:20]
    if fid not in {f["id"] for f in offene_fragen(stand)}:
        return False
    erledigt = list(stand.get("fragen_erledigt") or [])
    erledigt.append(fid)
    stand["fragen_erledigt"] = erledigt[-50:]
    if antwort is not None and str(antwort).strip():
        offen = dict(stand.get("antworten_offen") or {})
        offen[fid] = str(antwort).strip()[:MAX_ANTWORT]
        stand["antworten_offen"] = offen
    return True

