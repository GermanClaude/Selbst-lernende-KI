"""Werkzeug-Sammlung und Aufbau des Registry.

build_registry() stellt alle Werkzeuge zusammen. Welche gefaehrlichen Werkzeuge
tatsaechlich wirken, entscheidet zur Laufzeit der PermissionManager - hier werden
sie nur bekannt gemacht, damit das Modell weiss, dass es sie (nach Freigabe)
nutzen kann.
"""
from __future__ import annotations

from . import malen_tool  # noqa: E402 - Nova malt selbst (Bild-Datei oder live in Windows-Paint)
from . import ki_apps_tool  # noqa: E402 - andere KI-Apps auf dem PC finden, oeffnen, befragen
from . import reiter_tool  # noqa: E402 - Reiter oben in der App anlegen (Name + Symbol)
from . import browser_tool  # noqa: E402 - Nova-Browser: Webseiten direkt bedienen
from . import abfrage_tool  # noqa: E402 - Abfrage-Plan (nur Owner, mit Generator-Freigabe)
from . import erfahrung_tool  # noqa: E402 - Erfahrungsstufe zeigen/setzen (nach Ja des Menschen)
from . import (abwesenheit, agents, anruf, app_fehler, apps, aussehen, geraete, handy_app, helfer, handy_steuerung, wachwort, zeitplan, telegram, bild_tools, computer, filesystem, gehirn, memory_tools,
               mitschnitt, sehen, shell, shodan, sicherheit, skill, spiel, stimme, system_info, tresor_tool, web,
               herunterfahren, vorstellung, musik_tool, mein_status, video_tool, adblocker_tool,
               externzugang_tool, webcrawler_tool, film_tool, musikmacher_tool, team_tool, drucken3d_tool, drucker3d_tool,
               selbsttest, autostart_tool, dateireparatur_tool, sprache_tool, rechnung_tool,
               canary_tool, livefenster_tool, plattform_tool, steuer_tool, gesundheit_tool,
               nutzer_diagnose, preisvergleich_tool, scam_tool, mail_tool, berater_tool, passwort_tool,
               lernkarten_tool, vertretung_tool, dauer_tool, discord_tool, tonstudio_tool,
               fachmodus_tool, zusatzrollen_tool, optimierung_tool, neben_nova_tool, gehirne_call_tool,
               pc_ablauf_tool, zeitmaschine_tool, schutzengel_tool, abos_tool, bildschirm_gedaechtnis_tool,
               anrufnotizen_tool, sicherheit_bericht_tool, spiel_begleiter_tool, marktplatz_tool,
               steuererklaerung_tool, scanner_drucker_tool, uebersetzer_tool, auftragsliste_tool, dechiffrieren_tool,
               nova_netz_tool, folgen_tool, familie_tool, logbuch_tool)
from .base import META_WERKZEUG, Tool, ToolContext, ToolRegistry, WerkzeugNutzenTool

__all__ = ["READ_ONLY_TOOLS", "Tool", "ToolContext", "ToolRegistry", "build_registry", "subset"]


def build_registry(include_computer: bool = True, include_agents: bool = True) -> ToolRegistry:
    registry = ToolRegistry()
    memory_tools.register(registry)
    filesystem.register(registry)
    system_info.register(registry)
    web.register(registry)
    shodan.register(registry)   # Shodan.io: Geraete-/Sicherheitssuche (eigener Schluessel)
    shell.register(registry)
    if include_computer:
        computer.register(registry)
        apps.register(registry)   # jede App bedienen - auch fuer Modelle ohne Bildverstaendnis
        handy_app.register(registry)  # das Handy ueber die Nova-Handy-App bedienen (auch aus der Cloud)
        browser_tool.register(registry)   # Nova-Browser: Webseiten direkt bedienen (schnell, ohne Fotos)
        scanner_drucker_tool.register(registry)   # Scanner (WIA) + Drucker - drucken nur nach Rueckfrage
    if include_agents:
        agents.register(registry)
    aussehen.register(registry)
    bild_tools.register(registry)
    gehirn.register(registry)
    abwesenheit.register(registry)
    sehen.register(registry)
    bildschirm_gedaechtnis_tool.register(registry)   # privates Bildschirm-Gedaechtnis (suchen/pausieren/loeschen)
    spiel.register(registry)
    spiel_begleiter_tool.register(registry)  # Spiel-Begleiter: schaut beim Spielen mit, bietet Hilfe an (greift nie ein)
    sicherheit.register(registry)
    stimme.register(registry)
    mitschnitt.register(registry)
    skill.register(registry)
    anruf.register(registry)
    abfrage_tool.register(registry)   # nur Owner: Abfrage-Plan ansehen/aendern (owner_generator)
    zeitplan.register(registry)
    wachwort.register(registry)
    app_fehler.register(registry)
    geraete.register(registry)
    handy_steuerung.register(registry)
    telegram.register(registry)
    helfer.register(registry)    # Rechner, Einheiten, Datum, Wetter, PC-Auslastung
    tresor_tool.register(registry)   # Zugangs-Tresor (Logins, Passwoerter lokal verschluesselt)
    herunterfahren.register(registry)   # PC zeitgesteuert herunterfahren/neustarten/abbrechen
    musik_tool.register(registry)       # kurze, abspielbare Musikstuecke als MIDI komponieren (lokal, gratis)
    mein_status.register(registry)      # eigene Kennung/Premium/Version (statt im Code danach zu suchen)
    logbuch_tool.register(registry)     # Novas eigenes Logbuch - freiwillige, kurze Notizen in eigenen Worten
    video_tool.register(registry)       # ein Video (YouTube-Link/Datei) ansehen und analysieren (ueber Gemini)
    film_tool.register(registry)        # Filmemacher: umwandeln (mp3/mp4), zusammenschneiden, Tonspuren
    musikmacher_tool.register(registry)  # Musikmacher: Melodie vorsingen -> Noten/MIDI, Musikstudio oeffnen
    team_tool.register(registry)        # KI-Team: mehrere Gehirne gleichzeitig an einer Aufgabe
    neben_nova_tool.register(registry)  # Neben-Novas: Nova teilt sich auf (eigenes Fenster "Nova-Team")
    gehirne_call_tool.register(registry)  # Gehirne-Call: die Gehirne reden miteinander (still beraten / offener Call)
    pc_ablauf_tool.register(registry)   # PC-Tempo: viele PC-Schritte in EINEM Aufruf + Muskelgedaechtnis
    anrufnotizen_tool.register(registry)  # Telefon-Sekretaerin: Anrufnotizen ansehen/abhaken/loeschen
    zeitmaschine_tool.register(registry)  # Zeitmaschine: Programme/Autostart/Einstellungen/Dateien merken + rueckgaengig
    uebersetzer_tool.register(registry)  # Live-Uebersetzer: Discord/Spiel/Mikrofon live uebersetzen (Untertitel)
    auftragsliste_tool.register(registry)   # Auftragsliste: dauerhafte Strichliste fuer Auftraege (17.12.2026)
    dechiffrieren_tool.register(registry)   # Dechiffrier-Labor im Chat (nur Owner)
    nova_netz_tool.register(registry)       # andere Novas im Heimnetz (Auftraege, Abgleich)
    familie_tool.register(registry)         # Familien-Verbindung (andere Menschen, auch uebers Internet)
    folgen_tool.register(registry)          # Folgenabschaetzung + Neustart-Check (Avast-Vorfall)
    selbsttest.register(registry)       # Code-Selbsttest (pytest) - Nova prueft ihren eigenen Programmcode
    drucken3d_tool.register(registry)   # 3D-Macher: einfache Modelle (STL) + Slicer finden/oeffnen
    drucker3d_tool.register(registry)   # 3D-Drucker im Heimnetz (OctoPrint/Moonraker): Status, drucken
    adblocker_tool.register(registry)   # PC-weiter Adblocker ueber die hosts-Datei (an/aus/status)
    externzugang_tool.register(registry)  # Fremd-App-Zugang verwalten (Roadmap AC, Stufe 1: nur 'fragen')
    webcrawler_tool.register(registry)  # Web-Crawler: Ziele durchsuchen, Links folgen, Dossier (Roadmap L)
    vorstellung.register(registry)   # Werkzeug 'faehigkeiten': vollstaendige Selbstvorstellung
    autostart_tool.register(registry)  # Nova mit Windows starten lassen (an/aus/status)
    dateireparatur_tool.register(registry)  # beschaedigte Dateien best effort reparieren (Kopie, Original bleibt)
    sprache_tool.register(registry)     # Oberflaeche selbst in weitere der 50 Sprachen uebersetzen
    rechnung_tool.register(registry)    # Rechnung lesen (Betrag/faellig/IBAN ...) - NUR lesen, zahlt nichts
    canary_tool.register(registry)      # Koeder-Modus (Canarytoken): Datei auf Desktop, Alarm beim Oeffnen
    livefenster_tool.register(registry)  # Live-Fenster: live sichtbar zeigen, was Nova gerade schreibt/aendert
    plattform_tool.register(registry)   # Plattform/OS-Kompatibilitaet: laeuft Nova hier (oder auf OS X)?
    steuer_tool.register(registry)      # MwSt/Umsatzsteuer vieler Laender ausrechnen (Richtwerte)
    gesundheit_tool.register(registry)  # PC-Gesundheit/Auslastung beurteilen + Tipps (nur melden)
    nutzer_diagnose.register(registry)  # Owner-Diagnose: warum bleibt die Alle-Nutzer-Liste leer?
    preisvergleich_tool.register(registry)  # Einkaeufer-Kern: Preise aus Text ziehen, Shop pruefen, vergleichen
    scam_tool.register(registry)        # Sicherheitsbeauftragter: Nachricht auf Betrug/Phishing pruefen (nur warnen)
    schutzengel_tool.register(registry)  # Schutzengel: Mail/SMS/Anruf/Chat auf Betrug pruefen (nur warnen)
    abos_tool.register(registry)         # Abo-Ueberblick + Abo-Beratung (Vorschlaege erst nach Ja eintragen)
    sicherheit_bericht_tool.register(registry)   # Jailbreak-Schutz: Zaehlung erkannter/abgewehrter Versuche
    steuererklaerung_tool.register(registry)  # Steuererklaerung vorbereiten (Belege, Aufstellung, ELSTER-Checkliste) - gibt nie ab
    marktplatz_tool.register(registry)  # Marktplatz: gepruefte Skills/Ablaeufe anderer Nutzer (installieren/einreichen nur nach Ja)
    mail_tool.register(registry)        # Mail schreiben/senden + Werbung aufraeumen (per Chat, nur nach Bestaetigung)
    berater_tool.register(registry)     # Berater: Optionen gewichtet vergleichen (Entscheidungshilfe, rechnet nur)
    passwort_tool.register(registry)    # Passwort-Staerke pruefen + starke Passwoerter erzeugen (sicherer Zufall)
    lernkarten_tool.register(registry)  # Lehrer: Lernkarten/Quiz mit Wiederholung (Leitner), lokal
    vertretung_tool.register(registry)  # Antwort-Vertretung im eigenen Telegram (Hintergrund, Modell ohne Werkzeuge)
    malen_tool.register(registry)       # Nova malt selbst: Bild aus Formen-Plan, sofort oder live in Windows-Paint
    ki_apps_tool.register(registry)     # andere KI-Apps (Claude, OpenCode, FreeBuff ...) finden/oeffnen/befragen
    reiter_tool.register(registry)      # Reiter oben anlegen/entfernen (z.B. Roboter-Symbol fuer den KI-Rat)
    erfahrung_tool.register(registry)   # Erfahrungsstufe: Nova begleitet Stufe fuer Stufe nach oben
    dauer_tool.register(registry)       # Dauer-Aktiv-Modus: bei jedem neuen Ereignis wieder aufwachen
    discord_tool.register(registry)     # Discord ueber den Nova-Bot (lesen; senden mit Nachfrage)
    tonstudio_tool.register(registry)   # echtes Musikstudio (LMMS): Spuren/Noten direkt, automatisch abgemischt
    fachmodus_tool.register(registry)   # Themen-Modi: Rechenkern + eigener Speicher wirklich aufrufbar
    zusatzrollen_tool.register(registry)  # kombinierbare Zusatz-Charaktere (Fach-Rollen) an/aus
    optimierung_tool.register(registry)  # Geraetemanager: Autostart/Energieplan/TEMP - nur nach Rueckfrage
    return registry


# Werkzeuge, die nur lesen - fuer Agenten, die nichts veraendern sollen.
READ_ONLY_TOOLS = ("datei_lesen", "ordner_auflisten", "web_suche", "web_abrufen", "system_info", "erinnern",
                   "rechner", "einheiten_umrechnen", "datum_rechnen", "wetter", "pc_auslastung")


def subset(registry: ToolRegistry, names) -> ToolRegistry:
    """Neues Registry mit nur den genannten Werkzeugen (die es im Original gibt).

    Das Meta-Werkzeug 'werkzeug_nutzen' wird NICHT geteilt: seine Instanz im Original zeigt aufs volle Registry -
    ein eingeschraenkter Agent kaeme darueber an jedes Werkzeug. Der Ausschnitt bekommt ein eigenes, das nur
    seine eigenen Werkzeuge kennt."""
    result = ToolRegistry()
    for name in names:
        tool = registry.get(name)
        if tool is None:
            continue
        if name == META_WERKZEUG:
            tool = WerkzeugNutzenTool()
            tool._registry = result
        elif name == pc_ablauf_tool.PcAblaufTool.name:   # Schritte nur mit den Werkzeugen DIESES Ausschnitts
            tool = pc_ablauf_tool.PcAblaufTool()
            tool._registry = result
        result.register(tool)
    return result
