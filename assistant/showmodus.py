"""Show-Modus (/show): eine ECHTE, aber bewusst HARMLOSE Live-Vorfuehrung.

Der Besitzer wollte, dass `/show` nicht nur Text zeigt, sondern Nova wirklich etwas am PC tut - und dass
Nova dafuer EINMAL um vollen Zugriff bittet und danach ohne staendiges Nachfragen durchlaeuft. Sicheres
Design (vom Controller gesteuert):

  1. `/show` fragt EINMAL ausdruecklich um Erlaubnis fuer eine Live-Vorfuehrung mit vollem Zugriff.
  2. Auf Ja: Vollzugriff wird NUR fuer die Show eingeschaltet - und GARANTIERT wieder abgeschaltet,
     auch bei einem Fehler. Es wird dabei NICHTS auf die Platte geschrieben (nur im Speicher), damit ein
     Absturz mitten in der Show keinen offenen Vollzugriff hinterlaesst.
  3. Nova fuehrt nur HARMLOSE Dinge wirklich aus: eine Textdatei und ein kleines Skript schreiben, ein
     Demo-Bild malen, den Ordner oeffnen - alles im Arbeitsordner. Nichts wird geloescht, nichts nach
     aussen geschickt, nichts Zerstoererisches.
  4. Die harten Grenzen (Geheimnisse, ungepruefter Fremdcode) bleiben unberuehrt - der Show-Modus
     fasst sie nicht an.

Dieses Modul ist absichtlich ohne UI geschrieben (Seiteneffekte sind injizierbar), damit es sich voll
testen laesst.
"""
from __future__ import annotations

import base64
import contextlib
import os
import sys
from pathlib import Path
from typing import Callable

SHOW_ORDNER = "nova-show"

# Ein gueltiges, winziges PNG als Notnagel, falls Pillow fehlt (1x1).
_MINI_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg==")

_BAT_INHALT = (
    "@echo off\r\n"
    "echo Hallo vom Nova Show-Modus!\r\n"
    "echo Diese kleine Datei hat Nova als Demo fuer dich geschrieben.\r\n"
    "echo Du kannst sie bedenkenlos loeschen.\r\n"
    "pause\r\n"
)

_TXT_INHALT = (
    "Hallo!\n\n"
    "Diese Datei hat Nova im Show-Modus WIRKLICH auf deinem PC angelegt - als kleine, harmlose\n"
    "Vorfuehrung. Genauso koennte ich Notizen, Listen, Berichte oder Code fuer dich schreiben.\n\n"
    "Alles hier liegt in deinem Arbeitsordner und kann bedenkenlos geloescht werden.\n"
)


@contextlib.contextmanager
def vollzugriff_nur_fuer_show(settings):
    """Schaltet Vollzugriff NUR fuer die Dauer der Show ein und setzt ihn GARANTIERT wieder auf den
    vorherigen Stand zurueck - auch bei einer Ausnahme. Es wird NICHTS gespeichert (nur im Speicher),
    damit ein Absturz keinen offenen Vollzugriff auf der Platte hinterlaesst."""
    vorher = bool(getattr(settings, "vollzugriff", False))
    settings.vollzugriff = True
    try:
        yield
    finally:
        settings.vollzugriff = vorher


def _standard_oeffnen(pfad: Path) -> None:
    """Einen Ordner/eine Datei im Datei-Explorer oeffnen (nur Windows; sonst still nichts)."""
    if sys.platform.startswith("win") and hasattr(os, "startfile"):
        os.startfile(str(pfad))   # noqa: S606 - bewusst: ein eigener Ordner im Arbeitsbereich


def _demo_bild(pfad: Path) -> None:
    """Ein kleines Demo-Bild malen. Mit Pillow ein huebsches, sonst ein minimal gueltiges PNG."""
    try:
        from PIL import Image, ImageDraw

        img = Image.new("RGB", (480, 270), (18, 20, 28))
        d = ImageDraw.Draw(img)
        d.rectangle([16, 16, 463, 253], outline=(90, 120, 240), width=3)
        d.text((40, 120), "Nova Show - Demo-Bild", fill=(220, 230, 255))
        d.text((40, 150), "wirklich von Nova gemalt", fill=(150, 170, 220))
        img.save(str(pfad), "PNG")
    except Exception:  # noqa: BLE001 - Pillow fehlt/zickt: Notnagel-PNG
        pfad.write_bytes(_MINI_PNG)


def demo_ordner(workspace_root) -> Path:
    return Path(workspace_root) / SHOW_ORDNER


def vorfuehren(workspace_root, melden: Callable[[str, str], None], *,
               oeffnen: Callable[[Path], None] | None = None,
               zeichnen: Callable[[Path], None] | None = None,
               soll_stoppen: Callable[[], bool] | None = None) -> dict:
    """Fuehrt die harmlosen Schritte WIRKLICH aus und meldet jeden per melden(titel, detail).

    `oeffnen`/`zeichnen` sind injizierbar (Tests), `soll_stoppen()` erlaubt ein sauberes Abbrechen
    zwischen den Schritten (z.B. /stop). Wirft NICHT - ein einzelner fehlgeschlagener Schritt haelt
    die Show nicht auf; er landet in 'fehler'. Alles bleibt im Arbeitsordner."""
    oeffnen = oeffnen or _standard_oeffnen
    zeichnen = zeichnen or _demo_bild
    ordner = demo_ordner(workspace_root)
    erstellt: list[str] = []
    fehler: list[str] = []

    def stop() -> bool:
        return bool(soll_stoppen and soll_stoppen())

    schritte = [
        ("Ordner anlegen", f"Ich lege einen Demo-Ordner an: {ordner}", "ordner"),
        ("Textdatei schreiben", "Ich schreibe eine kleine Notiz (hallo.txt).", "txt"),
        ("Mini-Skript schreiben", "Ich schreibe ein harmloses Skript (demo.bat) - nur echo + pause.", "bat"),
        ("Demo-Bild malen", "Ich male ein kleines Bild (demo.png).", "png"),
        ("Ordner oeffnen", "Ich oeffne den Ordner, damit du es direkt siehst.", "oeffnen"),
    ]

    for titel, detail, art in schritte:
        if stop():
            melden("Abgebrochen", "Die Show wurde angehalten - ich raeume nichts weg.")
            break
        try:
            if art == "ordner":
                ordner.mkdir(parents=True, exist_ok=True)
            elif art == "txt":
                p = ordner / "hallo.txt"
                p.write_text(_TXT_INHALT, encoding="utf-8")
                erstellt.append(p.name)
            elif art == "bat":
                p = ordner / "demo.bat"
                p.write_text(_BAT_INHALT, encoding="utf-8")
                erstellt.append(p.name)
            elif art == "png":
                p = ordner / "demo.png"
                zeichnen(p)
                erstellt.append(p.name)
            elif art == "oeffnen":
                oeffnen(ordner)
            melden(titel, detail)
        except Exception as exc:  # noqa: BLE001 - ein Schritt darf fehlschlagen, die Show laeuft weiter
            fehler.append(f"{titel}: {exc}")
            melden(titel + " (uebersprungen)", f"Ging gerade nicht: {exc}")

    return {"ok": not fehler, "ordner": str(ordner), "dateien": erstellt, "fehler": fehler}


# =====================================================================================
# Tour-Plan: die grosse Show steppt sichtbar durch (fast) ALLE Befehle/Faehigkeiten.
# Jede Station: titel, text (was der Befehl macht / was man damit kann), dauer (Sekunden -
# laenger bei komplexen), ziel (womit die App etwas hervorheben/oeffnen kann) und flag:
#   ""          - normal (echt zeigen/hervorheben)
#   "premium"   - Premium-Funktion (nur markieren)
#   "gekoppelt" - braucht vorher Kopplung/Anmeldung (nur kurz beschreiben, nicht ausfuehren)
#   "aktion"    - eine ECHTE harmlose Aktion (Datei/Skript/Bild schreiben + Ordner oeffnen)
# ziel kann {"werkzeug": "<MODI-key>"} (Seiten-Reiter oeffnen), {"cmd": "/x"} oder
# {"tour": "<data-tour>"} sein - die App hebt das passende Element hervor, wenn es da ist.
# =====================================================================================

# (titel, text, dauer, flag, ziel)
_STATIONEN: list[tuple] = [
    ("Willkommen zur Show", "Ich gehe jetzt der Reihe nach durch, was ich alles kann - und zeige es dir "
     "direkt in der App statt nur davon zu erzaehlen.", 5, "", None),
    ("Rundgang durch die Seitenleiste", "Zuerst ein kurzer Rundgang: ich hebe die wichtigsten Stellen "
     "der Seitenleiste nacheinander hervor.", 6, "", None),
    ("Status & Sicherheit", "/status zeigt dir Einstellungen und die Sicherheitslage auf einen Blick.", 4, "", {"cmd": "/status"}),
    ("Codewort-Schutz", "/codewort sichert heikle Aktionen mit einem Wort ab, das nur du kennst.", 4, "", {"cmd": "/codewort"}),
    ("Gedaechtnis", "/gedaechtnis: was ich mir ueber die Zeit gemerkt habe - einzeln loeschbar.", 5, "", {"cmd": "/gedaechtnis"}),
    ("Kosten", "/kosten zeigt Token-Verbrauch und Kosten - ehrlich und nachvollziehbar.", 4, "", {"cmd": "/kosten"}),
    ("Statistik", "/statistik: Verbrauch pro Modell nach Tag, Woche, Monat, Jahr.", 4, "", {"cmd": "/statistik"}),
    ("Update & Versionen", "/update sucht neue Versionen; /versionen zeigt gesicherte alte Staende, /zurueck springt zurueck.", 6, "", {"cmd": "/update"}),
    ("Autostart", "/autostart zeigt, was ich automatisch starte - und laesst sich ganz abstellen.", 4, "", {"cmd": "/autostart"}),
    ("Erlauben", "/erlauben alles = nie mehr nachfragen; /erlauben fragen = wieder nachfragen.", 4, "", {"cmd": "/erlauben alles"}),
    ("Neues Gespraech", "/neu startet frisch - Charakter und Profil unveraendert, aber sauberer Verlauf.", 3, "", {"cmd": "/neu"}),
    ("Tutorial", "/tutorial ist die kurze Einfuehrung, /tour2 die grosse Tour mit Sprachausgabe.", 5, "", {"cmd": "/tutorial"}),
    ("Stuetzraeder", "/stuetzraeder schalten Sicherheits-Hilfen an/aus - bis hin zu vollem Zugriff.", 5, "", {"tour": "stuetzraeder"}),
    ("Arbeitsordner", "Hier lege ich Dateien fuer dich ab. Gleich zeige ich das mit einer echten Datei.", 4, "", None),
    ("Stimme", "/stimme: gratis oder besonders realistisch - du waehlst.", 4, "", {"cmd": "/stimme"}),
    ("Mitschnitt", "/transkript schreibt Ton lokal mit (System + Mikrofon) - ohne Token.", 5, "", {"werkzeug": "mitschnitt"}),
    ("Protokoll", "/protokoll an fuehrt ein lokales Aktivitaets-Protokoll (kein Keylogger).", 5, "", {"werkzeug": "aktivitaet"}),
    ("Skills & Regeln", "/skill: eigene Regeln, die ich einhalte - fuer alle Gehirne oder nur eins.", 5, "", {"cmd": "/skill"}),
    ("Aussehen & Vorlagen", "/aussehen vorlage: Hacker, Mitternacht, Dracula, Retro, Pastell, Sonne - ich spiele sie jetzt LIVE durch.", 8, "", None),
    ("Aussehen zuruecksetzen", "/aussehen zuruecksetzen bringt die App ins Original-Design zurueck.", 3, "", None),
    ("Charakter", "/charakter: wie ich mich gebe - auswaehlbar und anpassbar.", 5, "", {"cmd": "/charakter"}),
    ("Stil", "/stil: Anrede, Laenge, Humor, Emojis - ganz nach dir.", 5, "", {"cmd": "/stil"}),
    ("Mein ganzes Profil", "Und hier ist mein ganzes Profil-Fenster: ich blaettere einmal durch alle Reiter.", 8, "", None),
    ("Ueber mich", "/ueber-mich zeigt, was ich ueber dich weiss - du hast die Kontrolle.", 4, "", {"cmd": "/ueber-mich"}),
    ("Verknuepfung", "/verknuepfung legt ein App-Symbol auf den Desktop.", 3, "", {"cmd": "/verknuepfung"}),
    ("Name", "/name gibt mir einen anderen Namen, wenn du magst.", 3, "", {"cmd": "/name"}),
    ("Sprache einrichten", "/sprache einrichten installiert die Spracheingabe (einmalige Einrichtung).", 4, "gekoppelt", {"cmd": "/sprache"}),
    ("Gehirn / Modelle", "/gehirn: DeepSeek, Claude, Gemini, ChatGPT, Groq, Ollama - ich spiele die Modelle gleich durch.", 9, "", {"cmd": "/gehirn"}),
    ("Sprachmodus", "/sprachmodus: einfach reden, live - frueher 'Jarvis-Modus'.", 5, "", {"tour": "jarvis"}),
    ("AFK-Modus", "/afk: ich arbeite allein weiter, wenn du weg bist - mit Bericht danach.", 5, "", {"cmd": "/afk"}),
    ("Abgleich", "/abgleich gleicht Gedaechtnis zwischen PC und Cloud-Nova ab.", 4, "", {"cmd": "/abgleich"}),
    ("Plugins (MCP)", "/plugins: Erweiterungen (MCP-Server) fuer alle Modelle einbinden.", 5, "", {"cmd": "/plugins"}),
    ("Geraete", "/geraete: Smart Home, Arduino/ESP32, Bluetooth, andere Rechner per SSH.", 5, "gekoppelt", {"cmd": "/geraete"}),
    ("Handysteuerung", "/handysteuerung steuert dein ganzes Handy per ADB - nach Kopplung.", 5, "gekoppelt", {"cmd": "/handysteuerung"}),
    ("Handy-App", "/handyapp verbindet die Nova-Handy-App (auch aus der Cloud) - wenn gekoppelt.", 5, "gekoppelt", {"cmd": "/handyapp"}),
    ("Wachwort", "/wachwort: 'Hey Nova' weckt mich, auch wenn die App zu ist.", 5, "gekoppelt", {"cmd": "/wachwort"}),
    ("Zeitplan", "/zeitplan: geplante Aufgaben, Erinnerungen und Anrufe zu einer Uhrzeit.", 4, "", {"cmd": "/zeitplan"}),
    ("Diagnose", "/diagnose erstellt einen Bericht zu Fehlern, System und Hardware.", 4, "", {"cmd": "/diagnose"}),
    ("Sicherung", "/sicherung packt Erinnerungen und Einstellungen als ZIP - und spielt sie zurueck.", 5, "", {"cmd": "/sicherung"}),
    ("Telegram-Konto", "/telegram konto verbindet dein eigenes Telegram - ich lese Chats nur auf Wunsch.", 5, "gekoppelt", {"cmd": "/telegram konto"}),
    ("Rechtliches & Lizenz", "/rechtliches, /lizenz, /datenschutz: alle Bedingungen offen und nachlesbar.", 5, "", {"cmd": "/rechtliches"}),
    ("Live-Coding-Fenster", "/livecode zeigt live, was ich gerade schreibe und aendere.", 5, "premium", {"cmd": "/livecode"}),
    ("Mitteilen", "/mitteilen schickt freiwillig zusaetzliche Daten (z. B. deinen Spitznamen) an den Entwickler - Standard aus. Die technischen Pflicht-Eckdaten gehen immer.", 4, "", {"cmd": "/mitteilen"}),
    ("Live-Sehen", "/sehen: ich schaue auf Bildschirm oder Webcam und helfe mit, was ich sehe.", 5, "", {"cmd": "/sehen"}),
    ("Spielmodus", "/spiel: ich spiele selbst, z.B. Manor Lords - starten, Nacht, stoppen.", 5, "", {"cmd": "/spiel"}),
    ("Automaton", "/automaton: ein Wirtschafts-Gedankenspiel, reine Simulation.", 5, "", {"werkzeug": "automaton"}),
    ("Handy als Kamera", "/sehen handy koppelt dein Handy per QR-Code als Kamera.", 4, "gekoppelt", None),
    ("Themen-Modi", "Ich schluepfe in Fach-Rollen: Tagesplaner, Training, Post/Fristen und viele mehr.", 7, "", {"werkzeug": "modi"}),
    ("Proben-Modus", "/proben: schwierige Gespraeche ueben - ich spiele das Gegenueber und gebe Feedback.", 5, "", {"werkzeug": "proben"}),
    ("KI-Rat", "/rat: bei Entscheidungen mehrere Perspektiven gegeneinander abwaegen.", 5, "", {"werkzeug": "kirat"}),
    ("Musik-Werkzeug", "/musik: Songtext, Aufbau und Akkorde zusammen schreiben.", 5, "", {"werkzeug": "musik"}),
    ("Wegwerf-Mail", "Temporaere E-Mail-Adresse fuer Anmeldungen - ohne deine echte Adresse.", 5, "", {"werkzeug": "wegwerfmail"}),
    ("Sicherheits-Scan", "/scan sucht gruendlich nach Malware, Spyware, Trojanern, Infostealern.", 5, "", {"cmd": "/scan"}),
    ("Shodan / OSINT", "/shodan durchsucht ins Internet gestellte Geraete und Dienste (eigener Schluessel).", 5, "", {"cmd": "/shodan"}),
    ("Modell & Denken", "/modell waehlt schnell oder besonders stark; /denken regelt, wie gruendlich ich nachdenke.", 6, "", {"cmd": "/modell"}),
    ("Terminal-Version", "/terminal wechselt zur schlanken Terminal-Oberflaeche - alles auch ohne Fenster.", 4, "", {"cmd": "/terminal"}),
    ("Jetzt mache ich etwas WIRKLICH", "Zum Beweis lege ich jetzt echte Dateien an und oeffne den Ordner.", 6, "aktion", None),
]

# Grobe Gruppen fuer die ausfuehrliche Werkzeug-Liste am Ende (Namensmuster -> Titel).
_WZ_GRUPPEN = [
    ("Dateien & Ordner", ("datei_", "ordner_", "dokument")),
    ("Befehle & System", ("befehl", "shell", "system", "herunterfahren", "app", "prozess")),
    ("Web & Recherche", ("web_", "recherche", "shodan", "crawler")),
    ("PC steuern & sehen", ("computer", "maus", "tastatur", "sehen", "bild", "screenshot", "fenster")),
    ("Erinnern & Planen", ("erinner", "gedaecht", "zeitplan", "notiz", "memory", "aufgabe")),
    ("Telefon, Handy & Geraete", ("anruf", "handy", "telegram", "geraet", "smart")),
    ("Rollen, Agenten & Extra", ("rolle", "agent", "extern", "adblocker")),
    ("Premium", ("premium_",)),
]


# Stationen, die eine Unter-Sequenz durchspielen (Stufe 2): die Oberflaeche geht Punkt fuer Punkt
# durch - bei "themes" wendet sie jede Design-Vorlage LIVE an (und setzt danach zurueck), bei "gehirne"
# nennt/hebt sie die Modelle nacheinander hervor. Zugeordnet ueber den Stations-Titel.
_SEQUENZEN = {
    "Gehirn / Modelle": {"art": "gehirne"},
    "Charakter": {"art": "charaktere"},
    "Stil": {"art": "stil"},
    "Mein ganzes Profil": {"art": "profiltabs"},
    "Modell & Denken": {"art": "modelle"},
    "Aussehen & Vorlagen": {"art": "themes"},
    "Rundgang durch die Seitenleiste": {"art": "elemente", "items": [
        {"sel": "#sb-profile", "label": "Dein Profil - wer du bist, Charakter und Stil"},
        {"sel": "#sb-brain", "label": "Gehirn, Modell und Schluessel"},
        {"sel": "[data-werkzeug='modi']", "label": "Themen-Modi - ich schluepfe in Fach-Rollen"},
        {"sel": "[data-werkzeug='proben']", "label": "Proben-Modus - schwierige Gespraeche ueben"},
        {"sel": "[data-werkzeug='kirat']", "label": "KI-Rat - Entscheidungen von mehreren Seiten"},
        {"sel": "[data-werkzeug='musik']", "label": "Musik-Werkzeug"},
        {"sel": "[data-werkzeug='mitschnitt']", "label": "Mitschnitt / Transkription"},
        {"sel": "[data-werkzeug='einstellungen']", "label": "Einstellungen - die wichtigsten Schalter"},
        {"sel": "[data-werkzeug='aktivitaet']", "label": "Aktivitaet - was ich tue, lokal protokolliert"},
        {"sel": "[data-werkzeug='farben']", "label": "Nachrichten-Farben"},
        {"sel": "[data-werkzeug='wegwerfmail']", "label": "Wegwerf-Mail"},
    ]},
}


def _ganzer_satz(text: str) -> str:
    return " ".join((text or "").split())


def tour_plan(registry=None, root=None, *, version: str = "") -> dict:
    """Der vollstaendige Show-Plan: Stationen (sichtbarer Rundgang) + die ausfuehrliche Werkzeug-/
    Befehlsliste am Ende + geschaetzte Gesamtdauer. 'registry' liefert die echten Werkzeuge."""
    stationen = [{"titel": t, "text": _ganzer_satz(txt), "dauer": int(d), "flag": flag, "ziel": ziel,
                  "sequenz": _SEQUENZEN.get(t)}
                 for (t, txt, d, flag, ziel) in _STATIONEN]
    werkzeuge: list[dict] = []
    if registry is not None:
        try:
            namen = sorted(registry.names())
        except Exception:  # noqa: BLE001
            namen = []
        rest = set(namen)
        for titel, muster in _WZ_GRUPPEN:
            treffer = [n for n in namen if n in rest and any(m in n for m in muster)]
            for n in treffer:
                rest.discard(n)
                try:
                    besch = _ganzer_satz(getattr(registry.get(n), "description", ""))
                except Exception:  # noqa: BLE001
                    besch = ""
                werkzeuge.append({"gruppe": titel, "name": n, "beschreibung": besch})
        for n in sorted(rest):
            try:
                besch = _ganzer_satz(getattr(registry.get(n), "description", ""))
            except Exception:  # noqa: BLE001
                besch = ""
            werkzeuge.append({"gruppe": "Weitere", "name": n, "beschreibung": besch})
    dauer = sum(s["dauer"] for s in stationen) + max(0, len(werkzeuge)) * 1  # grobe Schaetzung inkl. Liste
    return {"ok": True, "version": version, "dauer": dauer,
            "stationen": stationen, "werkzeuge": werkzeuge,
            "werkzeug_anzahl": len(werkzeuge)}
