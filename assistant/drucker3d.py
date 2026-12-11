"""3D-Drucker im Heimnetz ansprechen: Status lesen, G-Code hochladen, Druck starten.

Unterstuetzt die zwei verbreiteten Fernsteuerungen:
  * OctoPrint  (Kopf X-Api-Key, /api/job, /api/files/local)
  * Moonraker  (Klipper/Mainsail/Fluidd; /printer/objects/query, /server/files/upload; Schluessel optional)

Eingerichtet wird nur vom Menschen selbst (=drucker <adresse> [schluessel]) - Adresse und Schluessel liegen
in der .env (DRUCKER_URL, DRUCKER_API_KEY, optional DRUCKER_ART=octoprint|moonraker). Einen Druck startet
Nova nie ohne ausdrueckliche Rueckfrage (das Werkzeug fragt mit Risk.DANGEROUS).

Reine Logik (URL pruefen, Multipart bauen, Antworten deuten) ist getrennt vom Netz; `oeffne(request)` ist
einspeisbar - Tests laufen gegen einen Schein-Drucker auf 127.0.0.1.
"""
from __future__ import annotations

import json
import os
import secrets
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

ARTEN = ("octoprint", "moonraker")
ZEITLIMIT = 15            # Sekunden fuer Status-Abfragen
ZEITLIMIT_UPLOAD = 300    # grosse G-Code-Dateien brauchen im WLAN etwas
MAX_GCODE = 512 * 1024 * 1024


class DruckerFehler(Exception):
    """Drucker nicht erreichbar / abgelehnt - mit verstaendlicher Meldung."""


def einstellung() -> dict:
    """Adresse, Schluessel und Art aus der Umgebung (.env). Leere Adresse = nicht eingerichtet."""
    return {"url": (os.environ.get("DRUCKER_URL") or "").strip(),
            "key": (os.environ.get("DRUCKER_API_KEY") or "").strip(),
            "art": (os.environ.get("DRUCKER_ART") or "").strip().lower()}


def url_pruefen(url: str) -> str:
    """Adresse saeubern: nur http/https, ein Rechnername/IP, keine Zugangsdaten in der Adresse."""
    url = (url or "").strip().rstrip("/")
    if url and "://" not in url:
        url = "http://" + url
    teile = urlsplit(url)
    if teile.scheme not in ("http", "https") or not teile.hostname:
        raise DruckerFehler("Die Drucker-Adresse muss wie http://192.168.1.50 oder http://octopi.local aussehen.")
    if teile.username or teile.password:
        raise DruckerFehler("Bitte keine Zugangsdaten in die Adresse schreiben - der Schluessel kommt extra.")
    if teile.query or teile.fragment:
        raise DruckerFehler("Die Drucker-Adresse darf keine ?- oder #-Teile haben.")
    try:
        teile.port                     # wirft bei Unsinn wie "javascript:alert(1)" -> Port "alert(1)"
    except ValueError:
        raise DruckerFehler("Die Drucker-Adresse hat einen ungueltigen Port.") from None
    return url


def _standard_oeffnen(req, timeout):
    return urllib.request.urlopen(req, timeout=timeout)  # noqa: S310 - Adresse geprueft (http/https)


def _anfrage(url: str, pfad: str, key: str = "", art: str = "", daten: bytes | None = None,
             kopf: dict | None = None, oeffne=None, timeout: float = ZEITLIMIT) -> dict:
    headers = dict(kopf or {})
    if key:
        headers["X-Api-Key"] = key
    req = urllib.request.Request(url + pfad, data=daten, headers=headers, method="POST" if daten is not None else "GET")
    try:
        with (oeffne or _standard_oeffnen)(req, timeout) as resp:
            roh = resp.read(4 * 1024 * 1024)
    except urllib.error.HTTPError as exc:
        if exc.code in (401, 403):
            raise DruckerFehler("Der Drucker lehnt ab: der Schluessel fehlt oder stimmt nicht "
                                "(=drucker <adresse> <schluessel>).") from None
        if exc.code == 409:
            raise DruckerFehler("Der Drucker ist gerade beschaeftigt oder nicht bereit (z.B. druckt schon).") from None
        raise DruckerFehler(f"Der Drucker antwortet mit Fehler {exc.code}.") from None
    except (urllib.error.URLError, OSError) as exc:
        grund = getattr(exc, "reason", exc)
        raise DruckerFehler(f"Den Drucker erreiche ich nicht ({grund}). Ist er an und im selben Netz?") from None
    try:
        return json.loads(roh or b"{}")
    except ValueError:
        return {}


def art_erkennen(url: str, key: str = "", oeffne=None) -> str:
    """'moonraker' oder 'octoprint' - per Probe-Abfrage (Moonraker antwortet auf /server/info)."""
    try:
        if "result" in _anfrage(url, "/server/info", key, oeffne=oeffne):
            return "moonraker"
    except DruckerFehler:
        pass
    _anfrage(url, "/api/version", key, oeffne=oeffne)   # wirft, wenn auch OctoPrint nicht antwortet
    return "octoprint"


def _art(url: str, key: str, art: str, oeffne) -> str:
    return art if art in ARTEN else art_erkennen(url, key, oeffne)


def _dauer(sekunden) -> str:
    try:
        s = int(float(sekunden))
    except (TypeError, ValueError):
        return ""
    if s <= 0:
        return ""
    h, rest = divmod(s, 3600)
    return f"{h} h {rest // 60} min" if h else f"{max(1, rest // 60)} min"


def status_text_octoprint(job: dict) -> str:
    zustand = str(job.get("state") or "unbekannt")
    datei = ((job.get("job") or {}).get("file") or {}).get("name") or ""
    fort = (job.get("progress") or {})
    teile = [f"Drucker (OctoPrint): {zustand}"]
    if datei:
        teile.append(f"Datei: {datei}")
    if fort.get("completion") is not None:
        teile.append(f"{float(fort['completion']):.0f} % fertig")
    rest = _dauer(fort.get("printTimeLeft"))
    if rest:
        teile.append(f"noch ca. {rest}")
    return ", ".join(teile) + "."


def status_text_moonraker(antwort: dict) -> str:
    st = ((antwort.get("result") or {}).get("status") or {})
    ps = st.get("print_stats") or {}
    zustand = str(ps.get("state") or "unbekannt")
    teile = [f"Drucker (Klipper/Moonraker): {zustand}"]
    if ps.get("filename"):
        teile.append(f"Datei: {ps['filename']}")
    fort = (st.get("display_status") or {}).get("progress")
    if fort is not None and zustand == "printing":
        teile.append(f"{float(fort) * 100:.0f} % fertig")
    ex, bett = st.get("extruder") or {}, st.get("heater_bed") or {}
    if ex.get("temperature") is not None:
        teile.append(f"Duese {float(ex['temperature']):.0f}  GradC")
    if bett.get("temperature") is not None:
        teile.append(f"Bett {float(bett['temperature']):.0f}  GradC")
    return ", ".join(teile) + "."


def status(url: str, key: str = "", art: str = "", oeffne=None) -> str:
    url = url_pruefen(url)
    art = _art(url, key, art, oeffne)
    if art == "moonraker":
        return status_text_moonraker(_anfrage(
            url, "/printer/objects/query?print_stats&display_status&extruder&heater_bed", key, oeffne=oeffne))
    return status_text_octoprint(_anfrage(url, "/api/job", key, oeffne=oeffne))


def multipart(felder: dict, datei_feld: str, dateiname: str, inhalt: bytes) -> tuple[bytes, str]:
    """multipart/form-data von Hand (ohne Zusatz-Bibliothek). -> (Daten, Content-Type)."""
    grenze = "----nova" + secrets.token_hex(12)
    sicherer_name = "".join(c for c in dateiname if c.isalnum() or c in "._- ") or "modell.gcode"
    teile = []
    for name, wert in felder.items():
        teile.append(f'--{grenze}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{wert}\r\n'.encode())
    teile.append((f'--{grenze}\r\nContent-Disposition: form-data; name="{datei_feld}"; filename="{sicherer_name}"\r\n'
                  "Content-Type: application/octet-stream\r\n\r\n").encode() + inhalt + b"\r\n")
    teile.append(f"--{grenze}--\r\n".encode())
    return b"".join(teile), f"multipart/form-data; boundary={grenze}"


def hochladen(url: str, gcode_pfad: str, key: str = "", art: str = "", drucken: bool = False, oeffne=None) -> str:
    """G-Code auf den Drucker laden und - nur wenn `drucken` - sofort starten. -> Text fuer den Menschen."""
    url = url_pruefen(url)
    p = Path(gcode_pfad)
    if p.suffix.lower() not in (".gcode", ".gco", ".g", ".bgcode"):
        raise DruckerFehler("Drucken kann ich nur G-Code (.gcode). Erst slicen: modell_3d aktion='slicen'.")
    if not p.exists():
        raise DruckerFehler(f"Die Datei gibt es nicht: {p.name}")
    if p.stat().st_size > MAX_GCODE:
        raise DruckerFehler("Die G-Code-Datei ist ungewoehnlich gross (ueber 512 MB) - abgebrochen.")
    art = _art(url, key, art, oeffne)
    inhalt = p.read_bytes()
    if art == "moonraker":
        felder = {"root": "gcodes", **({"print": "true"} if drucken else {})}
        daten, typ = multipart(felder, "file", p.name, inhalt)
        _anfrage(url, "/server/files/upload", key, daten=daten, kopf={"Content-Type": typ}, oeffne=oeffne,
                 timeout=ZEITLIMIT_UPLOAD)
    else:
        felder = {"select": "true", "print": "true"} if drucken else {}
        daten, typ = multipart(felder, "file", p.name, inhalt)
        _anfrage(url, "/api/files/local", key, daten=daten, kopf={"Content-Type": typ}, oeffne=oeffne,
                 timeout=ZEITLIMIT_UPLOAD)
    name = "Klipper/Moonraker" if art == "moonraker" else "OctoPrint"
    if drucken:
        return f"'{p.name}' ist auf dem Drucker ({name}) und der Druck startet jetzt."
    return f"'{p.name}' liegt jetzt auf dem Drucker ({name}) - gestartet ist noch nichts."
