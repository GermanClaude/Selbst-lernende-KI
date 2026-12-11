"""Selbst-lernende-KI: ein lokaler, lernfaehiger KI-Assistent.

Module:
    config       - Einstellungen, Persona, Werte, Umgebungsvariablen laden
    memory       - dauerhaftes Gedaechtnis / Lernen (SQLite)
    permissions  - Sicherheits- und Berechtigungssystem
    tools        - Werkzeuge (Dateien, Shell, Web, System, Computer)
    personality  - baut den System-Prompt aus Persona + Werte + Gedaechtnis
    brain        - Anbindung an das Claude-Modell + Agenten-Loop
    voice        - optionale Sprachein-/-ausgabe (F2-Sprechtaste)
    updater      - automatische Updates aus dem GitHub-Repo, alte Versionen sichern
    ui.cli       - die Chat-Oberflaeche (Tastatur)

Version: bei jeder Aenderung, die Nutzer bekommen sollen, __version__ erhoehen und
CHANGELOG.md ergaenzen - daran erkennt der Updater neue Versionen.

__pflicht_ab__: Mindest-Stand fuer ein PFLICHT-Update. Ist dieser Wert gesetzt und die
installierte Version liegt DARUNTER, holt der Updater das Update auch dann (einmalig, mit
sichtbarem Hinweis), wenn automatische Updates aus sind oder der Nutzer nicht auf "Jetzt
pruefen" gedrueckt hat - fuer wichtige Korrekturen, die jeder bekommen MUSS. Leer = nichts
erzwungen (alles laeuft wie bisher). Ein ausdrueckliches /zurueck (Rollback) bleibt unangetastet.
"""

__version__ = "1.167.0"
__pflicht_ab__ = "1.103.0"
