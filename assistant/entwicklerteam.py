"""Reiter 'Entwickler-Team' der App: ECC-Rollen-Team starten, live verfolgen, Ergebnis an Nova uebergeben.

Die eigentliche Arbeit macht team.team_ausfuehren mit den ECC-Rollen aus ecc.py. Diese Klasse haelt nur den
Zustand fuer die Anzeige, startet Lauf bzw. Rollen-Download im Hintergrund und meldet jede Aenderung als
Ereignis {'type': 'entwicklerteam', ...}. Alles passiert nur per Klick im Reiter (der Klick ist die Zustimmung).
Jeder fertige Lauf wird als Markdown-Bericht im Arbeitsordner gespeichert (Unterordner 'Entwickler-Team')."""
from __future__ import annotations

import logging
import re
import threading
import time
from pathlib import Path
from typing import Callable

from . import ecc, team

logger = logging.getLogger(__name__)

MAX_AUFGABE = 20_000      # Zeichen der Aufgabenbeschreibung
MAX_UEBERGABE = 60_000    # so viel vom Bericht geht direkt an Nova (der Rest steht in der Datei)
ORDNER_NAME = "Entwickler-Team"


def _gleich(text: str) -> str:
    return text


class EntwicklerTeam:
    def __init__(self, config, registry, tool_ctx, melde: Callable[[dict], None], *,
                 text: Callable[[str], str] | None = None, team_fn=None, laden_fn=None):
        self.config = config
        self.registry = registry
        self.tool_ctx = tool_ctx
        self._melde_fn = melde
        self._text = text or _gleich
        self._team_fn = team_fn or team.team_ausfuehren
        self._laden_fn = laden_fn or ecc.herunterladen
        self._lock = threading.RLock()
        self._lauf: dict | None = None
        self._cancel: threading.Event | None = None
        self._install = {"laeuft": False, "text": "", "fehler": ""}

    # ------------------------------------------------------------------------------ Zustand
    @property
    def laeuft(self) -> bool:
        with self._lock:
            return bool(self._lauf and self._lauf["status"] in ("aufteilen", "arbeitet", "stoppt"))

    def _root(self):
        return getattr(self.config, "project_root", None)

    def _lauf_kopie(self, texte: bool = True) -> dict | None:
        with self._lock:
            if not self._lauf:
                return None
            k = dict(self._lauf)
            k["teilaufgaben"] = [dict(t) if texte else {**t, "text": ""} for t in self._lauf["teilaufgaben"]]
            if not texte:
                k["bericht"] = ""
            return k

    def _apps_zustand_sicher(self) -> dict:
        try:
            return self.apps_zustand()
        except Exception:  # noqa: BLE001
            return {"gescannt": 0, "apps": []}

    def zustand(self) -> dict:
        frei = ecc.darf(self._root())
        geladen = bool(frei and ecc.ist_geladen())
        try:
            gehirne = team.verfuegbare_gehirne(self.config)
        except Exception:  # noqa: BLE001
            gehirne = []
        z = {"ok": True, "freigeschaltet": frei, "geladen": geladen, "stand": ecc.stand() if geladen else {},
             "gehirne": [{"name": g, "label": team.gehirn_label(g)} for g in gehirne],
             "installation": dict(self._install), "laeuft": self.laeuft, "lauf": self._lauf_kopie(),
             "standard_teile": ecc.STANDARD_TEILAUFGABEN, "max_teile": ecc.MAX_TEILAUFGABEN,
             "ki_apps": self._apps_zustand_sicher(),
             "rollen": [], "lizenz": ""}
        if geladen:
            z["rollen"] = [{"name": r.name, "beschreibung": r.kurz(220), "modell": r.modell, "nur_lesen": r.nur_lesen}
                           for r in ecc.rollen_laden()]
            z["lizenz"] = ecc.lizenz_text()
        return z

    def _sende(self, **extra) -> None:
        ev = {"type": "entwicklerteam", "laeuft": self.laeuft, "installation": dict(self._install),
              "lauf": self._lauf_kopie(texte=False)}
        ev.update(extra)
        try:
            self._melde_fn(ev)
        except Exception:  # noqa: BLE001 - die Anzeige darf den Lauf nicht stoppen
            logger.debug("Entwickler-Team: Ereignis ging nicht", exc_info=True)

    def _fehler(self, text: str) -> dict:
        return {"ok": False, "error": self._text(text)}

    # ------------------------------------------------------------------------------ Rollen laden
    def installieren(self) -> dict:
        if not ecc.darf(self._root()):
            return self._fehler("Das Entwickler-Team gibt es ab Premium Max.")
        with self._lock:
            if self._install["laeuft"]:
                return {"ok": True, "text": self._text("Die Rollen werden schon geladen ...")}
            self._install = {"laeuft": True, "text": self._text("Lade die Rollen von GitHub ..."), "fehler": ""}
        threading.Thread(target=self._installiere, name="ecc-laden", daemon=True).start()
        self._sende()
        return {"ok": True}

    def _installiere(self) -> None:
        def fortschritt(t: str) -> None:
            with self._lock:
                self._install["text"] = self._text(t)
            self._sende()

        text, fehler = "", ""
        try:
            info = self._laden_fn(melde=fortschritt)
            text = f"{info.get('anzahl', 0)} Rollen geladen, jede Datei auf Echtheit geprueft."
        except ecc.EccFehler as exc:
            fehler = str(exc)
        except Exception as exc:  # noqa: BLE001
            fehler = f"Das Laden ging nicht ({type(exc).__name__})."
        with self._lock:
            self._install = {"laeuft": False, "text": self._text(text), "fehler": self._text(fehler)}
        self._sende(neu_laden=True)

    def entfernen(self) -> dict:
        if self.laeuft:
            return self._fehler("Das Team arbeitet gerade - erst stoppen.")
        with self._lock:
            if self._install["laeuft"]:
                return self._fehler("Die Rollen werden gerade geladen - einen Moment.")
        weg = ecc.entfernen()
        self._install = {"laeuft": False, "text": "", "fehler": ""}
        self._sende(neu_laden=True)
        return {"ok": True, "text": self._text("Rollen entfernt." if weg else "Es waren keine Rollen geladen.")}

    # ------------------------------------------------------------------------------ Team-Lauf
    def starten(self, aufgabe: str, teilaufgaben=None, werkzeuge: str = "aus", auswahl=None, *,
                durchlaeufe=1, ersatz: bool = True, direktorin: bool = False, apps: bool = False,
                apps_sichtbar: bool = False) -> dict:
        aufgabe = str(aufgabe or "").strip()
        if not aufgabe:
            return self._fehler("Beschreibe zuerst, was das Team bauen soll.")
        if len(aufgabe) > MAX_AUFGABE:
            return self._fehler(f"Die Aufgabe ist zu lang (hoechstens {MAX_AUFGABE} Zeichen).")
        if not ecc.darf(self._root()):
            return self._fehler("Das Entwickler-Team gibt es ab Premium Max.")
        if not ecc.ist_geladen():
            return self._fehler("Lade zuerst die Experten-Rollen.")
        rollen = ecc.rollen_laden()
        namen = [str(n).strip().lower() for n in (auswahl or []) if str(n).strip()]
        if namen:
            rollen = [r for r in rollen if r.name in set(namen)]
            if not rollen:
                return self._fehler("Keine der gewaehlten Rollen ist geladen.")
        if not rollen:
            return self._fehler("Die Rollen sind nicht brauchbar (veraendert?) - bitte neu laden.")
        try:
            gehirne = team.verfuegbare_gehirne(self.config)
        except Exception:  # noqa: BLE001
            gehirne = []
        if not gehirne:
            return self._fehler("Es ist kein Gehirn eingerichtet.")
        try:
            teile = max(1, min(int(teilaufgaben or ecc.STANDARD_TEILAUFGABEN), ecc.MAX_TEILAUFGABEN))
        except (TypeError, ValueError):
            teile = ecc.STANDARD_TEILAUFGABEN
        modus = str(werkzeuge or "aus").strip().lower()
        if modus not in team.WERKZEUG_MODI:
            modus = "aus"
        try:
            durchlaeufe = max(1, min(int(durchlaeufe or 1), team.MAX_DURCHLAEUFE))
        except (TypeError, ValueError):
            durchlaeufe = 1
        zusatz: list[str] = []
        if apps:
            from . import ki_apps

            try:
                zusatz = ki_apps.team_mitglieder(self._root())
            except Exception:  # noqa: BLE001
                zusatz = []
            if not zusatz:
                return self._fehler("Keine erlaubte KI-App kann selbststaendig mitarbeiten. Suche zuerst nach KI-Apps "
                                    "und hake die an, die mitmachen duerfen (z.B. Claude, OpenCode, Codex).")
            ki_apps.sichtbar_setzen(bool(apps_sichtbar))
        optionen = {"durchlaeufe": durchlaeufe, "ersatz": bool(ersatz), "direktorin": bool(direktorin)}
        with self._lock:
            if self.laeuft:
                return self._fehler("Das Team arbeitet schon an einer Aufgabe.")
            self._cancel = threading.Event()
            self._lauf = {"id": int(time.time() * 1000), "aufgabe": aufgabe, "start": time.time(),
                          "status": "aufteilen", "phase": 0, "teilaufgaben": [], "hinweis": "", "fehler": "",
                          "dauer": None, "werkzeuge": modus, "teile": teile,
                          "gehirne": [team.gehirn_label(g) for g in gehirne + zusatz],
                          "auswahl": [r.name for r in rollen] if namen else [], "bericht": "", "datei": "",
                          "direktion": [], **optionen}
            cancel = self._cancel
        threading.Thread(target=self._arbeite, args=(aufgabe, rollen, teile, modus, len(gehirne) + len(zusatz) > 1,
                                                     cancel),
                         kwargs={**optionen, "zusatz_mitglieder": zusatz}, name="entwickler-team", daemon=True).start()
        self._sende()
        return {"ok": True}

    def stoppen(self) -> dict:
        with self._lock:
            if not self.laeuft or self._cancel is None:
                return self._fehler("Es laeuft gerade kein Team.")
            self._cancel.set()
            self._lauf["status"] = "stoppt"
        self._sende()
        return {"ok": True, "text": self._text("Wird gestoppt - laufende Rollen machen ihren Schritt noch fertig.")}

    def _teil(self, nr) -> dict | None:
        for t in (self._lauf or {}).get("teilaufgaben", []):
            if t["nr"] == nr:
                return t
        return None

    def _schritt(self, d: dict) -> None:
        art = d.get("art")
        extra = {}
        with self._lock:
            lauf = self._lauf
            if not lauf:
                return
            if art == "plan":
                lauf["teilaufgaben"] = [{**t, "label": team.gehirn_label(t["gehirn"]), "status": "wartet",
                                         "sekunden": None, "fehler": "", "text": "", "beginn": None}
                                        for t in d.get("teilaufgaben", [])]
                lauf["hinweis"] = self._text(d.get("hinweis") or "")
                if lauf["status"] == "aufteilen":
                    lauf["status"] = "arbeitet"
            elif art == "phase":
                lauf["phase"] = int(d.get("phase") or 0)
            elif art == "ersatz":                       # ein Gehirn fiel aus, ein anderes uebernimmt
                t = self._teil(d.get("nr"))
                if t is None:
                    return
                t["gehirn"], t["label"] = d.get("nach"), team.gehirn_label(d.get("nach") or "")
                t["ersatz"] = self._text(f"{team.gehirn_label(d.get('von') or '')} ging nicht ({d.get('grund') or ''})"
                                         f" - {team.gehirn_label(d.get('nach') or '')} uebernimmt.")
                extra = {"teil": dict(t)}
            elif art == "durchlauf":
                t = self._teil(d.get("nr"))
                if t is None:
                    return
                t["durchlauf"] = f"{d.get('durchlauf')}/{d.get('von')}"
                extra = {"teil": dict(t)}
            elif art == "direktion_start":
                lauf["direktion_laeuft"] = team.gehirn_label(d.get("gehirn") or "")
            elif art == "direktion":
                lauf["direktion_laeuft"] = ""
                lauf.setdefault("direktion", []).append({"phase": d.get("phase"), "ende": bool(d.get("ende")),
                                                         "gehirn": team.gehirn_label(d.get("gehirn") or ""),
                                                         "text": d.get("text") or ""})
            elif art in ("start", "fertig"):
                t = self._teil(d.get("nr"))
                if t is None:
                    return
                if art == "start":
                    t["status"], t["beginn"] = "arbeitet", time.time()
                else:
                    t["status"] = "fehler" if d.get("fehler") else "fertig"
                    t["sekunden"], t["fehler"], t["text"] = d.get("sekunden"), d.get("fehler") or "", d.get("text") or ""
                    extra = {"teil": dict(t)}
            else:
                return
        self._sende(**extra)

    def _arbeite(self, aufgabe, rollen, teile, modus, routing, cancel, durchlaeufe=1, ersatz=True,
                 direktorin=False, zusatz_mitglieder=None) -> None:
        bericht, hinweis, fehler = "", "", ""
        try:
            lauf = self._team_fn(self.config, self.registry, self.tool_ctx, aufgabe, rollen=rollen,
                                 max_teilaufgaben=teile, werkzeug_modus=modus, routing=routing,
                                 cancel_event=cancel, on_schritt=self._schritt,
                                 durchlaeufe=durchlaeufe, ersatz=ersatz, direktorin=direktorin,
                                 **({"zusatz_mitglieder": zusatz_mitglieder} if zusatz_mitglieder else {}),
                                 on_nutzung=(getattr(self.tool_ctx, "extra", None) or {}).get("nutzung_dazu"))
            bericht, hinweis = lauf.text, lauf.hinweis
        except Exception as exc:  # noqa: BLE001
            logger.warning("Entwickler-Team-Lauf fehlgeschlagen", exc_info=True)
            fehler = f"Das Team ist ausgefallen ({type(exc).__name__}: {exc})."
        with self._lock:
            l = self._lauf
            l["dauer"] = round(time.time() - l["start"], 1)
            l["bericht"], l["fehler"] = bericht, self._text(fehler)
            if hinweis:
                l["hinweis"] = self._text(hinweis)
            l["status"] = "fehler" if fehler else ("abgebrochen" if cancel.is_set() else "fertig")
            for t in l["teilaufgaben"]:
                if t["status"] in ("wartet", "arbeitet"):
                    t["status"] = "uebersprungen"
        if bericht:
            datei = self._speichern(l)
            with self._lock:
                l["datei"] = datei
        self._sende(ende=True)

    # ------------------------------------------------------------------------------ Ergebnis
    def _speichern(self, l: dict) -> str:
        """Bericht als Markdown in <Arbeitsordner>/Entwickler-Team/ - damit nichts verloren geht."""
        try:
            ordner = Path(self.config.workspace_path) / ORDNER_NAME
            ordner.mkdir(parents=True, exist_ok=True)
            kurz = re.sub(r"[^\w \-]+", "", l["aufgabe"])[:40].strip() or "Aufgabe"
            datei = ordner / (time.strftime("%Y-%m-%d %H-%M ", time.localtime(l["start"])) + kurz + ".md")
            kopf = (f"# Entwickler-Team\n\nAufgabe: {l['aufgabe']}\n\nGehirne: {', '.join(l['gehirne'])} - "
                    f"Dauer: {l['dauer']} s - Status: {l['status']}\n\n")
            datei.write_text(kopf + l["bericht"], encoding="utf-8")
            return str(datei)
        except Exception:  # noqa: BLE001
            logger.debug("Entwickler-Team-Bericht nicht gespeichert", exc_info=True)
            return ""

    def uebergabe(self) -> tuple[str, str] | None:
        """(Anzeige, Text fuer die KI) - das Ergebnis des letzten Laufs an Nova zum Zusammenfuehren."""
        with self._lock:
            l = self._lauf
            if not l or self.laeuft or not l.get("bericht"):
                return None
            bericht, datei, aufgabe = l["bericht"], l.get("datei") or "", l["aufgabe"]
        kurz = aufgabe if len(aufgabe) <= 120 else aufgabe[:117] + "..."
        anzeige = self._text(f"Ergebnis des Entwickler-Teams uebernehmen: {kurz}")
        if len(bericht) > MAX_UEBERGABE:
            bericht = bericht[:MAX_UEBERGABE] + "\n[... gekuerzt - der volle Bericht steht in der Datei]"
        ki = ("Hier ist das Ergebnis deines Entwickler-Teams (ECC-Experten-Rollen). Fuehre es zu EINEM fertigen "
              "Ergebnis zusammen: arbeite die Hinweise der Pruef-Rollen ein, sag kurz, was du dabei geaendert hast, "
              "und melde nichts als fertig, was die Pruefer noch beanstanden. Dateien schreibst du nur, wenn ich "
              "das moechte - mit den ueblichen Rueckfragen."
              + (f"\nDer vollstaendige Bericht liegt auch hier: {datei}" if datei else "")
              + f"\n\nAUFGABE:\n{aufgabe}\n\nTEAM-BERICHT:\n{bericht}")
        return anzeige, ki

    def apps_zustand(self) -> dict:
        from . import ki_apps

        d = ki_apps.laden(self._root())
        erlaubt = set(d["erlaubt"])
        return {"gescannt": d["gescannt"], "apps": [{**a, "erlaubt": a["id"] in erlaubt} for a in d["gefunden"]]}

    def apps_aktion(self, akt: str, b: dict) -> dict:
        """KI-Apps auf dem PC: suchen (nur Liste lesen), erlauben (Haken), oeffnen (nebeneinander)."""
        from . import ki_apps

        root = self._root()
        if root is None:
            return self._fehler("Kein Projektordner.")
        try:
            if akt == "apps_suchen":
                ki_apps.suchen_und_merken(root)
            elif akt == "apps_erlauben":
                ids = b.get("ids") if isinstance(b.get("ids"), list) else []
                ki_apps.erlauben(root, ids)
            else:
                ids = b.get("ids") if isinstance(b.get("ids"), list) else None
                r = ki_apps.oeffnen(root, ids, nebeneinander=b.get("nebeneinander", True) is not False)
                return {"ok": True, "ki_apps": self.apps_zustand(), "geoeffnet": r}
        except ki_apps.KiAppsFehler as exc:
            return self._fehler(str(exc))
        except Exception as exc:  # noqa: BLE001
            logger.warning("KI-Apps: %s ging nicht", akt, exc_info=True)
            return self._fehler(f"Ging nicht: {exc}")
        return {"ok": True, "ki_apps": self.apps_zustand()}

    def aktion(self, body: dict) -> dict:
        b = body if isinstance(body, dict) else {}
        akt = str(b.get("aktion") or "")
        if akt == "installieren":
            return self.installieren()
        if akt == "entfernen":
            return self.entfernen()
        if akt == "start":
            auswahl = b.get("rollen") if isinstance(b.get("rollen"), list) else None
            return self.starten(str(b.get("aufgabe") or ""), b.get("teilaufgaben"), str(b.get("werkzeuge") or "aus"),
                                auswahl, durchlaeufe=b.get("durchlaeufe") or 1, ersatz=b.get("ersatz", True) is not False,
                                direktorin=bool(b.get("direktorin")), apps=bool(b.get("apps")),
                                apps_sichtbar=bool(b.get("apps_sichtbar")))
        if akt == "stopp":
            return self.stoppen()
        if akt in ("apps_suchen", "apps_erlauben", "apps_oeffnen"):
            return self.apps_aktion(akt, b)
        return self._fehler("Unbekannte Aktion.")
