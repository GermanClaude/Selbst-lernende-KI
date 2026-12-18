"""Folgenabschaetzung: Nova denkt VOR riskanten System-Eingriffen an die Folgen (Owner-Wunsch 18.12.2026).

Anlass: Nova sollte auf dem PC der Eltern Avast deinstallieren und hat danach neu gestartet. Avast hatte sich als
Filter-Treiber an die Festplatte (Klasse "DiskDrive", UpperFilters = partmgr + aswArDisk) und an die Tastatur
(aswKbd) gehaengt; der Treiber war weg, der Eintrag blieb -> Windows kam nicht mehr an die Festplatte, Endlosschleife
"Automatische Reparatur". Gerettet von Hand (Windows-Stick, Registry offline). Nova hatte NICHT vorgewarnt.

Drei Teile:
  * befehl_einschaetzen / programm_einschaetzen: erkennt Eingriffe, die den Windows-Start oder die Rettung
    gefaehrden (Treiber/Dienste entfernen, Filter-Listen, Startkonfiguration, Sicherheitssoftware deinstallieren,
    Wiederherstellung abschalten) und liefert eine Warnung in Klartext. Die Rechte-Pruefung fragt dann IMMER
    nach - auch im Modus "alles" ([permissions] folgen_warnen, Standard an); im AFK nie ausfuehren.
  * neustart_pruefen: liest vor jedem Neustart/Herunterfahren die Registry (nur lesen) und findet genau solche
    Fallen: Filter-Eintraege, deren Treiber fehlt, abgeschaltet ist oder beim Neustart geloescht wird, und
    Start-Treiber ohne Datei. filter_entfernen repariert einen haengenden Filter-Eintrag gezielt.
  * vorsorge: legt vor dem Eingriff einen Wiederherstellungspunkt an (hoechstens alle 30 Minuten).
Alles Registry-/Datei-/Prozess-Zugreifende ist einsteckbar - die Tests laufen ohne echtes System.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from typing import Any, Callable

from .logging_setup import get_logger

logger = get_logger()

CS = "SYSTEM\\CurrentControlSet"
DIENSTE = CS + "\\Services"
KLASSEN = CS + "\\Control\\Class"
SESSION = CS + "\\Control\\Session Manager"


@dataclass(frozen=True)
class Folge:
    art: str            # "start" (Windows-Start), "rettung" (Wiederherstellung), "sicherheit" (Schutzsoftware), "neustart"
    titel: str
    warnung: str        # was schlimmstenfalls passiert - fuer Menschen
    vorsorge: bool = True   # vorher einen Wiederherstellungspunkt anlegen

    def frage(self, was: str) -> str:
        teile = [f"\u26a0\ufe0f Folgenabsch\u00e4tzung: {self.titel}", self.warnung]
        if self.vorsorge:
            teile.append("Vorsorge: Vorher lege ich einen Wiederherstellungspunkt an.")
        teile.append(f"Geplant:\n    {was[:500]}")
        teile.append("Trotzdem ausf\u00fchren?")
        return "\n\n".join(teile)


_START = ("Das greift in den Windows-Start ein (Treiber, Dienste oder Startkonfiguration). Geht dabei etwas schief "
          "oder bleiben Reste, kann es passieren, dass Windows danach NICHT MEHR STARTET (Endlosschleife "
          "\u201eAutomatische Reparatur\u201c) - genau so am 18.12.2026 nach einer Avast-Deinstallation.")
_SICHERHEIT = ("Sicherheitsprogramme (Virenschutz, Firewall) sitzen mit Treibern tief im Startvorgang. Wird die "
               "Deinstallation unterbrochen oder bleiben Reste, startet Windows danach evtl. nicht mehr. Nur das "
               "offizielle Deinstallationsprogramm bzw. Entfernungstool des Herstellers nutzen, nichts von Hand "
               "l\u00f6schen; vor dem Neustart pr\u00fcfe ich, ob Reste den Start verhindern w\u00fcrden.")
_TREIBERPROGRAMM = ("Dieses Programm bringt eigene System-Treiber mit (z.B. VPN, Virtualisierung, Anti-Cheat, "
                    "Verschl\u00fcsselung, Backup). Bleiben nach der Deinstallation Reste, kann Windows danach "
                    "Probleme beim Start haben. Vor dem Neustart pr\u00fcfe ich das.")
_RETTUNG = ("Das nimmt Windows eine Rettungsm\u00f6glichkeit (Wiederherstellungspunkte, Sicherungen oder die "
            "Reparatur-Umgebung). Geht sp\u00e4ter etwas kaputt, l\u00e4sst es sich viel schwerer retten.")

# (Muster, Titel, Text, art) - auf den kleingeschriebenen, von Anfuehrungszeichen befreiten Befehl
_MUSTER: tuple[tuple[str, str, str, str], ...] = (
    (r"\bsc(\.exe)?\s+delete\b", "Dienst/Treiber entfernen", _START, "start"),
    (r"\bsc(\.exe)?\s+config\b.*\bstart\s*=\s*(disabled|demand)", "Dienst/Treiber abschalten", _START, "start"),
    (r"\bpnputil(\.exe)?\b.*(/delete-driver|-d\b|/remove-device)", "Treiber entfernen", _START, "start"),
    (r"\b(remove-service|remove-windowsdriver)\b", "Dienst/Treiber entfernen", _START, "start"),
    (r"\bset-service\b.*-startuptype\s+(disabled|manual)", "Dienst abschalten", _START, "start"),
    (r"\bfltmc(\.exe)?\s+(unload|detach)\b", "Filter-Treiber entladen", _START, "start"),
    (r"\bdevcon(\.exe)?\s+(remove|disable|classfilter)\b", "Ger\u00e4tetreiber entfernen", _START, "start"),
    (r"(\breg(\.exe)?\s+(add|delete|import)\b|set-itemproperty|remove-itemproperty|new-itemproperty)"
     r".*(upperfilters|lowerfilters)", "Filter-Treiber-Liste \u00e4ndern", _START, "start"),
    (r"\breg(\.exe)?\s+(delete|add|import)\b.*\b(hklm|hkey_local_machine)\\system\b",
     "System-Registry \u00e4ndern", _START, "start"),
    (r"(?<![\w-])(remove-item|del|erase|rm|rmdir|rd|ri)\b.*(system32\\drivers|\.sys\b)",
     "Treiber-Datei l\u00f6schen", _START, "start"),
    (r"pendingfilerenameoperations|movefileex", "Datei beim Neustart l\u00f6schen", _START, "start"),
    (r"\b(takeown|icacls)(\.exe)?\b.*\\windows\\", "Rechte an Windows-Dateien \u00e4ndern", _START, "start"),
    (r"\b(bcdedit|bootrec|bcdboot|bootsect)(\.exe)?\b", "Startkonfiguration \u00e4ndern", _START, "start"),
    (r"\bdiskpart\b|\bformat(\.com)?\s+[a-z]:", "Datentr\u00e4ger/Partitionen \u00e4ndern", _START, "start"),
    (r"\bmanage-bde\b.*-(off|unlock|forcerecovery)|\bdisable-bitlocker\b", "Laufwerksverschl\u00fcsselung \u00e4ndern",
     _START, "start"),
    (r"\bdism(\.exe)?\b.*(/remove-package|/remove-driver|/disable-feature)", "Windows-Komponenten entfernen",
     _START, "start"),
    (r"\bwusa(\.exe)?\b.*/uninstall", "Windows-Update entfernen", _START, "start"),
    (r"\bvssadmin\b.*\b(delete|resize)\b|\bwbadmin\b.*\bdelete\b|\bdisable-computerrestore\b|"
     r"\breagentc(\.exe)?\s+/disable\b", "Wiederherstellung abschalten", _RETTUNG, "rettung"),
)
_NEUSTART = re.compile(r"\bshutdown(\.exe)?\b.*[/-](r|g|s|p|sg)\b|\brestart-computer\b|\bstop-computer\b")

SICHERHEITS_HERSTELLER = (
    "avast", "avg", "norton", "symantec", "mcafee", "kaspersky", "bitdefender", "eset", "avira", "g data", "gdata",
    "sophos", "malwarebytes", "trend micro", "f-secure", "panda", "webroot", "comodo", "360 total security",
    "zonealarm", "bullguard", "totalav", "emsisoft", "dr.web", "drweb", "quick heal", "vipre", "secure endpoint",
    "crowdstrike", "sentinelone", "cylance",
)
TREIBER_PROGRAMME = (
    "virtualbox", "vmware", "hyper-v", "vanguard", "easyanticheat", "easy anti-cheat", "battleye", "faceit",
    "veracrypt", "truecrypt", "acronis", "macrium", "openvpn", "wireguard", "nordvpn", "expressvpn", "protonvpn",
    "cyberghost", "tap-windows", "npcap", "winpcap", "daemon tools", "alcohol 120", "razer synapse", "icue",
    "armoury crate", "msi afterburner", "throttlestop",
)
# Offizielle Entfernungstools der Hersteller (raeumen Treiber-Reste auf, brauchen aber einen sauberen Neustart)
ENTFERNUNGSTOOLS = ("avastclear", "avgclear", "mcpr", "kavremover", "esetuninstaller", "nrnr", "norton_removal",
                    "bduninstall", "bitdefender_uninstall", "sophoszap", "mbst", "avira_registry_cleaner")
_DEINSTALL = re.compile(r"uninstall|deinstall|unins\d*\.exe|msiexec(\.exe)?\b.*[/-]x\b|\bclear\b|remov|entfern")


def _hersteller(text: str, liste) -> str:
    t = f" {text.lower()} "
    for h in liste:
        if re.search(r"(?<![a-z0-9])" + re.escape(h) + r"(?![a-z0-9])", t):
            return h
    return ""


def befehl_einschaetzen(befehl: str) -> Folge | None:
    """Folge eines Shell-Befehls - None = nichts Besonderes. 'neustart' loest den Neustart-Check aus."""
    t = str(befehl or "").lower().replace('"', "").replace("'", "")
    if not t.strip():
        return None
    werkzeug = next((w for w in ENTFERNUNGSTOOLS if re.search(r"(?<![a-z0-9])" + re.escape(w), t)), "")
    if werkzeug:
        return Folge("sicherheit", f"Sicherheitsprogramm restlos entfernen ({werkzeug})", _SICHERHEIT)
    h = _hersteller(t, SICHERHEITS_HERSTELLER)
    if h and _DEINSTALL.search(t):
        return Folge("sicherheit", f"Sicherheitsprogramm entfernen ({h})", _SICHERHEIT)
    for muster, titel, text, art in _MUSTER:
        if re.search(muster, t):
            return Folge(art, titel, text)
    if _NEUSTART.search(t) and not re.search(r"[/-]a\b", t):
        return Folge("neustart", "PC neu starten/herunterfahren", "", vorsorge=False)
    return None


def programm_einschaetzen(name: str) -> Folge | None:
    """Folge einer Deinstallation (Zeitmaschine/Deinstallationsprogramm) nach Programmname/Hersteller."""
    h = _hersteller(name, SICHERHEITS_HERSTELLER)
    if h:
        return Folge("sicherheit", f"Sicherheitsprogramm deinstallieren ({name})", _SICHERHEIT)
    h = _hersteller(name, TREIBER_PROGRAMME)
    if h:
        return Folge("start", f"Programm mit System-Treibern deinstallieren ({name})", _TREIBERPROGRAMM)
    return None


# ======================================================================================= Neustart-Check
class Registry:
    """Duenne Huelle um winreg (HKLM, 64-Bit-Ansicht). Tests reichen ein eigenes Objekt mit denselben Methoden."""

    def __init__(self):
        import winreg  # noqa: PLC0415 - nur unter Windows

        self.w = winreg

    def _oeffnen(self, pfad: str, schreiben: bool = False):
        w = self.w
        recht = (w.KEY_READ | w.KEY_SET_VALUE) if schreiben else w.KEY_READ
        return w.OpenKey(w.HKEY_LOCAL_MACHINE, pfad, 0, recht | w.KEY_WOW64_64KEY)

    def unterschluessel(self, pfad: str) -> list[str]:
        try:
            with self._oeffnen(pfad) as k:
                aus, i = [], 0
                while True:
                    try:
                        aus.append(self.w.EnumKey(k, i))
                    except OSError:
                        return aus
                    i += 1
        except OSError:
            return []

    def werte(self, pfad: str) -> dict | None:
        try:
            with self._oeffnen(pfad) as k:
                aus, i = {}, 0
                while True:
                    try:
                        name, wert, _typ = self.w.EnumValue(k, i)
                    except OSError:
                        return aus
                    aus[name] = wert
                    i += 1
        except OSError:
            return None

    def setzen_liste(self, pfad: str, name: str, liste: list[str]) -> None:
        with self._oeffnen(pfad, schreiben=True) as k:
            self.w.SetValueEx(k, name, 0, self.w.REG_MULTI_SZ, list(liste))


_KLASSEN_NAMEN = {
    "diskdrive": ("Festplatten", "start"), "volume": ("Laufwerke", "start"), "scsiadapter": ("Speicher-Controller", "start"),
    "hdc": ("Festplatten-Controller", "start"), "storagevolume": ("Laufwerke", "start"),
    "keyboard": ("Tastatur", "eingabe"), "mouse": ("Maus", "eingabe"), "cdrom": ("CD/DVD-Laufwerk", "geraet"),
    "net": ("Netzwerk", "geraet"), "usb": ("USB", "geraet"), "display": ("Grafik", "geraet"),
    "media": ("Ton", "geraet"),
}
_FOLGE_TEXT = {
    "start": "Windows kommt dann nicht an die Festplatte und startet NICHT MEHR (Endlosschleife \u201eAutomatische "
             "Reparatur\u201c) - genau der Avast-Fall vom 18.12.2026.",
    "eingabe": "Danach funktioniert dieses Eingabeger\u00e4t nicht mehr - auch nicht beim Anmelden.",
    "geraet": "Danach funktionieren diese Ger\u00e4te nicht mehr.",
}


def _zahl(w: dict, name: str, standard: int) -> int:
    try:
        v = w.get(name)
        return standard if v is None else int(v)
    except (TypeError, ValueError):
        return standard


def _systemroot() -> str:
    return os.environ.get("SystemRoot") or os.environ.get("windir") or r"C:\Windows"


def bilddatei(name: str, image_path: Any, systemroot: str | None = None) -> str:
    """Pfad der Treiber-Datei eines Dienstes (ImagePath in seinen ueblichen Schreibweisen)."""
    sr = (systemroot or _systemroot()).rstrip("\\")
    p = str(image_path or "").strip().strip('"')
    if not p:
        return f"{sr}\\System32\\drivers\\{name}.sys"
    p = re.sub(r"%systemroot%|%windir%", lambda _m: sr, p, flags=re.I)
    low = p.lower()
    if low.startswith("\\??\\"):
        return p[4:]
    if low.startswith("\\systemroot\\"):
        return sr + p[len("\\systemroot"):]
    if low.startswith("system32\\") or low.startswith("syswow64\\"):
        return f"{sr}\\{p}"
    return p


def anstehende_loeschungen(reg) -> set[str]:
    """Dateien, die Windows beim naechsten Start loescht (PendingFileRenameOperations mit leerem Ziel)."""
    w = reg.werte(SESSION) or {}
    liste = w.get("PendingFileRenameOperations")
    if not isinstance(liste, list):
        return set()
    aus = set()
    for i in range(0, len(liste) - 1, 2):
        quelle, ziel = str(liste[i] or ""), str(liste[i + 1] or "")
        if quelle and not ziel.strip():
            q = quelle[4:] if quelle.startswith("\\??\\") else quelle
            aus.add(q.lower())
    return aus


def neustart_pruefen(reg=None, datei_da: Callable[[str], bool] | None = None,
                     systemroot: str | None = None) -> list[dict]:
    """Fallen vor einem Neustart finden (nur lesen). Jeder Befund: art, schwere ('blockiert'|'warnung'), text
    und fuer Filter: klasse, liste, name (damit filter_entfernen gezielt reparieren kann)."""
    if reg is None:
        if sys.platform != "win32":
            return []
        reg = Registry()
    datei_da = datei_da or os.path.isfile
    loeschungen = anstehende_loeschungen(reg)
    befunde: list[dict] = []
    dienste_cache: dict[str, dict | None] = {}

    def dienst(name: str) -> dict | None:
        if name.lower() not in dienste_cache:
            dienste_cache[name.lower()] = reg.werte(f"{DIENSTE}\\{name}")
        return dienste_cache[name.lower()]

    def problem(name: str) -> str:
        w = dienst(name)
        if w is None:
            return "der Treiber ist gar nicht mehr installiert"
        if _zahl(w, "DeleteFlag", 0) == 1:
            return "der Treiber wird beim Neustart entfernt"
        if _zahl(w, "Start", 3) == 4:
            return "der Treiber ist abgeschaltet"
        datei = bilddatei(name, w.get("ImagePath"), systemroot)
        if datei.lower() in loeschungen:
            return "die Treiber-Datei wird beim Neustart gel\u00f6scht"
        if not datei_da(datei):
            return "die Treiber-Datei fehlt"
        return ""

    for guid in reg.unterschluessel(KLASSEN):
        pfad = f"{KLASSEN}\\{guid}"
        w = reg.werte(pfad) or {}
        klasse = str(w.get("Class") or guid)
        anzeige, schwere_art = _KLASSEN_NAMEN.get(klasse.lower(), (klasse, "geraet"))
        for liste_name in ("UpperFilters", "LowerFilters"):
            liste = w.get(liste_name)
            if not isinstance(liste, list):
                continue
            for f in [str(x) for x in liste if str(x or "").strip()]:
                grund = problem(f)
                if grund:
                    befunde.append({
                        "art": "filter", "schwere": "blockiert", "klasse": pfad, "liste": liste_name, "name": f,
                        "text": f"Der Filter \u201e{f}\u201c h\u00e4ngt noch an \u201e{anzeige}\u201c, aber {grund}. "
                                + _FOLGE_TEXT[schwere_art]})

    for name in reg.unterschluessel(DIENSTE):
        w = dienst(name) or {}
        typ, start = _zahl(w, "Type", 0), _zahl(w, "Start", 3)
        if typ not in (1, 2) or start not in (0, 1) or _zahl(w, "DeleteFlag", 0) == 1:
            continue
        datei = bilddatei(name, w.get("ImagePath"), systemroot)
        weg = datei.lower() in loeschungen
        if weg or not datei_da(datei):
            schwer = _zahl(w, "ErrorControl", 0) >= 2
            befunde.append({
                "art": "starttreiber", "schwere": "blockiert" if schwer else "warnung", "name": name,
                "text": f"Der Start-Treiber \u201e{name}\u201c ist eingetragen, aber "
                        + ("seine Datei wird beim Neustart gel\u00f6scht" if weg else "seine Datei fehlt")
                        + (". Windows bricht den Start dann ab." if schwer else
                           ". Windows startet vermutlich trotzdem, meldet aber einen Fehler.")})
    return befunde


def blockierend(befunde: list[dict]) -> list[dict]:
    return [b for b in befunde if b.get("schwere") == "blockiert"]


def befunde_text(befunde: list[dict]) -> str:
    if not befunde:
        return "Neustart-Check: nichts gefunden, was den Start verhindern w\u00fcrde."
    zeilen = ["Neustart-Check hat Probleme gefunden:"]
    for b in befunde:
        zeilen.append(("\u274c " if b.get("schwere") == "blockiert" else "\u26a0\ufe0f ") + b["text"])
    if any(b.get("art") == "filter" for b in befunde):
        zeilen.append("Reparatur: den h\u00e4ngenden Filter-Eintrag entfernen (Werkzeug folgen_pruefen, "
                      "aktion 'reparieren') - der Rest der Liste bleibt, wie er ist.")
    return "\n".join(zeilen)


def filter_entfernen(befund: dict, reg=None) -> str:
    """Entfernt GENAU den haengenden Namen aus der Filter-Liste seiner Klasse (Rest bleibt)."""
    if befund.get("art") != "filter":
        raise ValueError("Nur haengende Filter-Eintraege lassen sich so reparieren.")
    reg = reg or Registry()
    w = reg.werte(befund["klasse"]) or {}
    liste = [str(x) for x in (w.get(befund["liste"]) or [])]
    neu = [x for x in liste if x.lower() != str(befund["name"]).lower()]
    if neu == liste:
        return f"\u201e{befund['name']}\u201c steht schon nicht mehr in der Liste."
    reg.setzen_liste(befund["klasse"], befund["liste"], neu)
    return f"Entfernt: \u201e{befund['name']}\u201c aus {befund['liste']} (bleibt: {', '.join(neu) or 'nichts'})."


# ======================================================================================= Vorsorge
_letzter_punkt = {"zeit": 0.0, "text": ""}
VORSORGE_ABSTAND_S = 30 * 60


def wiederherstellungspunkt(beschreibung: str, run: Callable = subprocess.run) -> tuple[bool, str]:
    """Windows-Wiederherstellungspunkt anlegen (braucht Administratorrechte)."""
    if sys.platform != "win32":
        return False, "Wiederherstellungspunkte gibt es nur unter Windows."
    text = re.sub(r"[^\w .,:()\-]", "", str(beschreibung))[:60] or "Nova"
    ps = (f"Checkpoint-Computer -Description 'Nova: {text}' -RestorePointType MODIFY_SETTINGS "
          "-ErrorAction Stop -WarningVariable w 3>$null; if ($w) { 'WARNUNG: ' + ($w -join ' ') } else { 'OK' }")
    try:
        r = run(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], capture_output=True, text=True,
                errors="replace",
                timeout=180, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired) as exc:
        return False, f"Wiederherstellungspunkt ging nicht ({exc})."
    aus = f"{r.stdout or ''} {r.stderr or ''}".lower()
    if r.returncode == 0 and "warnung" not in aus:
        return True, "Wiederherstellungspunkt angelegt."
    if "1440" in aus or "already" in aus or "bereits" in aus:
        return True, "Heute gibt es schon einen Wiederherstellungspunkt - der gilt als Sicherung."
    if "access" in aus or "zugriff" in aus or "administrator" in aus:
        return False, "Ohne Administratorrechte konnte ich keinen Wiederherstellungspunkt anlegen."
    if "disabled" in aus or "deaktiviert" in aus or "service cannot" in aus:
        return False, "Die Systemwiederherstellung ist auf diesem PC ausgeschaltet - kein Punkt m\u00f6glich."
    return False, "Wiederherstellungspunkt ging nicht."


def vorsorge(beschreibung: str, anlegen: Callable[[str], tuple[bool, str]] | None = None) -> str:
    """Vor einem riskanten Eingriff: Wiederherstellungspunkt (hoechstens alle 30 Minuten). Gibt einen Satz fuer
    die Werkzeug-Antwort zurueck. Im Testlauf passiert nichts am echten System."""
    if anlegen is None:
        try:
            from .feedback import testlauf_ohne_netz

            if testlauf_ohne_netz():
                return ""
        except ImportError:
            pass
        anlegen = wiederherstellungspunkt
    jetzt = time.monotonic()
    if _letzter_punkt["zeit"] and jetzt - _letzter_punkt["zeit"] < VORSORGE_ABSTAND_S:
        return _letzter_punkt["text"]
    ok, text = anlegen(beschreibung)
    if ok:
        _letzter_punkt.update(zeit=jetzt, text=text)
    logger.info("Folgenabschaetzung/Vorsorge: %s", text)
    return ("Vorsorge: " + text) if ok else ("Vorsorge: " + text + " (Eingriff l\u00e4uft trotzdem, du hast zugestimmt.)")
