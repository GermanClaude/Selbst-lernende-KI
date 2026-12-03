# Nova — Gesamtübersicht aller Fähigkeiten

> **Was dieses Dokument ist:** eine vollständige Übersicht, *was* Nova kann — als Überblick, bewusst **ohne** technische Details, Bauweise oder Funktionsweise. Es zeigt den Umfang, nicht die Umsetzung.

---

## ⚠️ Rechte- und Schutzhinweis (bitte zuerst lesen)

**© Nova — Alle Rechte vorbehalten.** Urheber/Eigentümer: ______________________.

Sämtliche hier aufgeführten Funktionen, Konzepte, Charaktere, Abläufe, Benennungen, das Gesamtsystem und die dahinterstehenden Ideen sind **geistiges Eigentum des Urhebers** und **streng lizenziert**.

- **Kopieren, Nachbauen, Nachahmen, Übernehmen oder Ableiten** von Funktionen, Konzepten oder der dahinterstehenden Ideen ist **ausdrücklich untersagt**.
- **Reverse Engineering, Dekompilieren, Entschlüsseln** oder das Umgehen von Schutzmechanismen ist untersagt.
- Die Weitergabe, Veröffentlichung oder kommerzielle Verwertung dieses Dokuments oder seiner Inhalte ist **ohne schriftliche Genehmigung des Urhebers nicht gestattet**.

**Zuwiderhandlungen können rechtliche Schritte nach sich ziehen** (zivil- und ggf. urheberrechtlich). Dieses Dokument dient ausschließlich der autorisierten Vorstellung des Projekts; es verrät bewusst keine Umsetzung, damit die Ideen nicht nachgebaut werden können.

*(Hinweis zur Fairness: Namen, Logo, Code und Texte sind urheber- bzw. markenrechtlich schützbar; reine Funktionsideen sind rechtlich nur begrenzt monopolisierbar. Vor Verwendung scharfer Klauseln empfiehlt sich eine anwaltliche Prüfung.)*

---

## Kurz gesagt

**Nova** ist ein lokaler, lernfähiger KI-Assistent für Windows (Handy-App für Android), der den PC wirklich bedienen, selbstständig arbeiten, sich merken, sehen, hören, sprechen und sich an die eigene Person anpassen kann — unter einem durchgängigen Sicherheits- und Berechtigungssystem, bei dem der Mensch jederzeit die Kontrolle behält. Nova ist nicht an einen einzigen KI-Anbieter gebunden, sondern kann zwischen vielen „Gehirnen" wechseln und läuft auf Wunsch sogar komplett offline.

---

## 1. Gehirne / KI-Modelle (10 austauschbare Anbieter)

Nova ist mit jedem dieser Anbieter nutzbar; umschaltbar per Klick, eigener Schlüssel.

| Gehirn | Kurzbeschreibung |
|---|---|
| **Claude (Anthropic)** | Sehr stark und gründlich; sieht Bilder; mehrere Stärke-/Denkstufen. |
| **DeepSeek** | Sehr günstig, gut für jeden Tag; schnell; kann „nachdenken". |
| **Gemini (Google)** | Kostenloser Einstieg; sieht Bilder; mehrere Stufen von blitzschnell bis sehr stark. |
| **ChatGPT (OpenAI)** | Bekannte Modelle; sieht Bilder; nutzt Werkzeuge. |
| **Abliteration AI** | Unzensiert; Prepaid. |
| **Venice AI** | Unzensiert; sieht Bilder; nutzt Werkzeuge. |
| **NanoGPT** | Unzensiert; Zahlung ohne Krypto-Zwang. |
| **OpenRouter** | Ein Schlüssel, Zugang zu hunderten Modellen (auch Gratis-Modelle). |
| **Groq** | Gratis und sehr schnell; nutzt Werkzeuge. |
| **Ollama (lokal)** | Läuft komplett offline auf dem eigenen PC, ohne Schlüssel; bindet auch andere lokale KI-Server an. |

*Gemeinsam: Der API-Schlüssel wird erkannt, geprüft und sicher gespeichert — und **nie an das Modell selbst weitergegeben**.*

---

## 2. Charaktere & Experten-Rollen (33)

Nova kann in eine Fach-Rolle schlüpfen, die nur den *Stil und Fokus* ändert — nie die Sicherheit oder Grenzen. Umschaltbar über einen eigenen Reiter.

**Coaching-Rollen (6):** Coder · Lerncoach · Schreibcoach · Verhandlungs-Coach · Gesundheits-Coach · Ideen-Coach.

**Themen-Modi (27):** Tagesanker · Trainingsplan · Postordnung · Eigener Ton · Gesprächsnotizen · Belegordnung · Wochenblick · Aktenordner · Kundenpflege · Webprüfer · Ideenkanal · Kanalplaner · Release-Fahrplan · Kassenbuch · Rechnungsbuch · Depotblick · Marktlexikon · Zielrechner · Fristenbuch · Videoschnitt · Lernabfrage · Stellenbewerbung · Haussteuerung · Gründungsplan · Shopassistent · Anzeigenplaner · Druckteile.

*(Jeder Themen-Modus ist ein durchdachter Begleiter für einen Lebens-/Arbeitsbereich — von Alltag und Fitness über Büro, Finanzen und Content bis Haus-Steuerung und 3D-Druck.)*

---

## 3. Werkzeuge (46 — was Nova konkret „anfassen" kann)

Jedes Werkzeug mit einer kurzen Beschreibung, *was* es tut.

### Dateien & Ordner
- **Datei lesen** — liest den Inhalt einer Datei.
- **Datei schreiben** — legt Dateien an oder überschreibt sie.
- **Datei bearbeiten** — ändert gezielt eine Stelle in einer Datei.
- **Ordner auflisten** — zeigt Dateien und Unterordner.
- **Datei löschen** — löscht (standardmäßig in einen wiederherstellbaren Papierkorb).

### System & Befehle
- **Shell-Befehl** — führt einen Systembefehl aus.
- **System-Info** — Eckdaten des Computers (Betriebssystem, Speicher, Zeit …).
- **PC-Auslastung** — Live-Werte: CPU, RAM, Akku, Laufzeit.
- **Herunterfahren** — fährt den PC herunter, startet neu oder bricht ab (zeitgesteuert).
- **App-Fehler** — zeigt die letzten Programm-Fehler zur Diagnose.
- **Eigener Status** — Novas Eckdaten (Version, Stufe, Geräte-Kennung).

### Web & Recherche
- **Web-Suche** — durchsucht das Internet nach einem Stichwort.
- **Web-Abrufen** — liest den Textinhalt einer Webseite.
- **Web-Crawler** — durchsucht Ziele systematisch und erstellt ein Dossier.
- **Shodan-Suche / Shodan-Host** — recherchiert öffentlich erreichbare Geräte/Dienste (nur lesend).
- **Video ansehen** — schaut sich ein Video an und beantwortet Fragen dazu.

### PC bedienen „wie ein Mensch"
- **Bildschirmfoto** — macht ein Foto des Bildschirms und sieht es.
- **Maus-Klick / Maus** — bewegt und klickt die Maus, zieht, scrollt.
- **Tastatur tippen / Tasten** — schreibt Text, drückt Tastenkombinationen.
- **Tastenkombination** — löst Shortcuts aus.
- **Bildschirm-Text (OCR)** — liest Text vom Bildschirm und kann darauf klicken.
- **Fenster** — verwaltet Fenster (fokussieren, minimieren, schließen …).
- **App bedienen** — bedient jede Anwendung als Text (auch ohne Bild-Modell).
- **Programm starten** — öffnet Programme, Dateien oder Adressen.
- **Zwischenablage** — liest oder beschreibt die Zwischenablage.
- **Prozesse** — zeigt laufende Programme und kann sie beenden.

### Handy & Geräte
- **Handy bedienen (Nova-App)** — steuert das Android-Handy über die Nova-App, auch aus der Ferne.
- **Handy steuern (Termux/ADB)** — tiefere Handy-Steuerung, wenn verbunden.
- **Smarthome** — steuert das Zuhause über Home Assistant.
- **Mikrocontroller** — spricht mit Arduino/ESP32 & Co.
- **Bluetooth** — findet und bedient Bluetooth-Geräte.
- **SSH-Gerät** — führt Befehle auf anderen eigenen Rechnern aus.

### Kommunikation
- **Anrufen** — ruft den eigenen Menschen auf dem Handy an (echtes Gespräch möglich).
- **Telefon wählen** — öffnet den Dialer mit einer Nummer (wählt nie selbst).
- **Telegram** — liest und sendet über den eigenen Nova-Bot.
- **Telegram-Konto** — nutzt das eigene Telegram-Konto (nur mit Nachfrage).

### Kreativ & Wissen
- **Bild erstellen** — malt ein neues Bild aus einer Beschreibung.
- **Musik komponieren** — schreibt ein kurzes, abspielbares Musikstück (offline).
- **Rechner** — rechnet exakt.
- **Einheiten umrechnen** — Länge, Masse, Temperatur, Daten u. v. m.
- **Datum rechnen** — Wochentage, Fristen, Abstände.
- **Wetter** — aktuelles Wetter und Vorhersage.

### Nova selbst steuern & schützen
- **Gehirn einstellen** — wechselt Modell und Denk-Tiefe.
- **Stimme wählen** — stellt Novas Sprechstimme um.
- **App anpassen** — ändert das Aussehen der Oberfläche.
- **Merken / Erinnern / Vergessen** — pflegt Novas dauerhaftes Gedächtnis.
- **Skill** — legt dauerhafte Verhaltensregeln in Worten fest.
- **Transkription** — nimmt Ton auf und schreibt ihn lokal mit.
- **Zeitplan** — plant Aufgaben für später (auch bei ausgeschaltetem PC, über die Cloud).
- **Wachwort** — stellt das Aufweck-Wort „Hey Nova" ein.
- **Abwesenheit (AFK)** — arbeitet allein weiter, während der Mensch weg ist.
- **Live-Sehen** — schaut (nur mit Zustimmung) auf Bildschirm/Kamera.
- **Spiel starten** — spielt auf Wunsch ein Einzelspieler-Spiel selbst.
- **Sicherheits-Check** — prüft den PC auf Schadsoftware (nur lesend).
- **Adblocker** — blockt Werbung PC-weit.
- **Zugang (Tresor)** — verwaltet gespeicherte Logins verschlüsselt (gibt nie Passwörter als Text aus).
- **Agent beauftragen** — startet eigenständige Helfer-Agenten für Teilaufgaben.
- **Fremd-App-Zugang** — vergibt und widerruft Zugänge für andere Programme.
- **Fähigkeiten** — zeigt eine vollständige, aktuelle Übersicht aller Werkzeuge.

---

## 4. Große Funktionsbausteine

- **Sprachmodus** — mit Nova sprechen statt tippen; versteht und spricht; lernt aus Korrekturen.
- **Live-/Jarvis-Modus** — flüssiges Gespräch: zuhören während des Sprechens, Dazwischenreden stoppt sofort.
- **Live-Sehen** — Nova schaut (nur mit Erlaubnis) mit und meldet sich bei Wichtigem von selbst; mit strengen Grenzen und Not-Aus.
- **Gedächtnis / Lernen** — merkt sich Fakten, Vorlieben und frühere Gespräche; korrigierbar; kein Neutraining.
- **Automatische Updates** — hält sich selbst aktuell; Nutzerdaten bleiben unangetastet.
- **AFK-Modus** — arbeitet eigenständig weiter, mit Zeit-/Kosten-/Schritt-Grenzen und Abschlussbericht.
- **Spielmodus** — spielt Einzelspieler-Spiele selbst, mit Grenzen, Not-Aus und Nacht-Bericht.
- **Musik-Werkzeug** — Songtext, Aufbau, Akkorde — plus echte abspielbare Kompositionen.
- **Mitschnitt / Transkription** — schreibt Gespräche oder PC-Ton lokal und kostenlos mit; kann Sprecher trennen.
- **Wegwerf-Mail** — temporäre E-Mail-Adresse für Anmeldungen.
- **Einmalcode-Erkennung (OTP)** — erkennt Bestätigungscodes und bietet sie an (trägt sie nie heimlich selbst ein).
- **KI-Werkstatt** — Nova und eine externe KI-App reden miteinander, der Mensch moderiert.
- **Wächter** — meldet sich von selbst bei selbst gesetzten Auslösern (z. B. Akku niedrig, neue Datei).
- **Blanke KI** — eigenes, schlichtes Chatfenster mit eigenem Modell/Schlüssel, ganz ohne Nova-Bezug — aber mit PC-Werkzeugen unter demselben Sicherheitssystem.
- **Show-Modus** — führt Nova live am PC vor (einmal Erlaubnis, dann garantierter Reset).
- **Proaktiv** — meldet sich von selbst zur passenden Zeit, mit Ruhezeiten und Limits.
- **Geteilte Werkzeuge** — zeigt und widerruft, welche fremden Apps über Nova Zugriff haben.
- **Konnektoren (MCP)** — bindet externe Dienste/Plugins an.
- **Telefon-Anruf** — echtes Telefongespräch mit Nova, inklusive Arbeiten während des Anrufs.
- **Wachwort** — „Hey Nova" weckt die App auch im Hintergrund.
- **Parallele Chat-Spuren** — lange Aufgaben laufen weiter, während man nebenbei Fragen stellt.
- **Dauer-Autospeichern** — sofortige Wiederaufnahme nach einem Absturz.
- **Premium-Stufen** — gestaffelte Ausbaustufen (Premium, Premium Max, Allrounder, Entwickler, Owner, Assistenz), fälschungssicher freigeschaltet.

---

## 5. Was Nova an sich selbst und am System ändern kann

- **Persönlichkeit & Stil:** Name, Charakter, Anrede (du/Sie), Antwortlänge, Humor, Emojis.
- **Modell & Denken:** aktives Gehirn, Modell, Denk-Tiefe, Temperatur pro Anbieter.
- **Sprache & Stimme:** Spracherkennung, Transkriptions-Qualität (schnell/genau/beste), Sprechstimme, Tempo.
- **Aussehen:** Design-Vorlagen, Akzentfarbe, Hintergrundbild, eigenes CSS, Nachrichten-Blasenfarben, Chat-Hintergrund.
- **Sicherheit & Berechtigungen:** sicherer Modus, Nachfrage-Verhalten, Arbeitsordner-Grenze, Shell-Erlaub-/Sperrlisten, Hintergrund-Modus, (bewusst gewarnte) Vollzugriffs-Schalter.
- **Arbeitsweise:** Werkzeug-Schritte pro Nachricht, automatisches Weiterarbeiten, Sparsamkeits-Modus, Verlauf zusammenfassen.
- **Gedächtnis:** was gemerkt wird und wie viel in den Kontext fließt.
- **Updates:** automatisch / fragen / aus.

*(Gefährliche Schalter sind bewusst getrennt und mit Warnung versehen; Nova kann Premium nie selbst ein- oder ausschalten.)*

---

## 6. Besondere & integrierte KI-Charaktere

- **Locally Uncensored (als zusätzliches Gehirn)** — lokale All-in-one-KI; als Gehirn anbindbar. *Status: vorbereitet.*
- **Shannon (KI-Sicherheitsprüfer)** — prüft eigene Systeme auf Schwachstellen. *Nur für den Owner; nur gegen eigene/autorisierte Systeme. Status: geplant.*
- **Open Outreach (Kontakt-Assistent)** — findet passende Ansprechpartner und entwirft Nachrichten. *Nur für den Owner; nur mit Einwilligung/DSGVO, kein Massenversand. Status: geplant.*
- **Open Generative AI (Bild/Video)** — generative Bild- und Videoerzeugung. *Status: geplant.*
- **Reverse Engineer Anything (REA)** — Analyse eigener/freigegebener Software zum Verstehen und Wiederherstellen. *Nur für den Owner; nur legale Nutzung (eigene Software, Interoperabilität). Status: geplant.*

---

## 7. Roadmap — geplante & in Arbeit befindliche Funktionen

> Legende: **✓ fertig** · **◐ teilweise (Grundstufe gebaut)** · **○ geplant**
> *(Jeweils nur Titel + kurzes Ziel — bewusst ohne Umsetzung.)*

### Bereits umgesetzt (Auswahl aus der Roadmap)
- **✓ Show-Modus** — echte Live-Vorführung aller Funktionen.
- **✓ Themen-Modi-Reiter** — alle 27 Modi als eigener Bereich.
- **✓ Aktivitäts-Protokoll** — lokaler Verlauf aller Aktionen als eigener Reiter.
- **✓ Parallele Chat-Spuren** — mehrere Aufgaben gleichzeitig.
- **✓ Sofort-Speicher** — crashsichere Wiederaufnahme.
- **✓ Lernfähige, umschaltbare Spracheingabe** — schnell ↔ genau.
- **✓ Komplette Musik-Kompositionen** — offline, gratis.
- **✓ Zeitstempel & Nachrichten-Farben** — Anzeige-Komfort.
- **✓ Einstellungen-Verwaltung** — jede Einstellung umstellbar.
- **✓ Token-/Kosten-Statistik** — Verbrauch pro Modell und Zeitraum.
- **✓ Wegwerf-Mail · Blanke KI (eigenes Fenster, Datei-/Bild-Upload)**.

### In Arbeit (Grundstufe steht, Ausbau offen)
- **◐ Webcrawler-Baukasten** — eigene Suchläufe mit Dossier; Ausbau: Live-Mitschauen.
- **◐ Fremd-App-Zugang** — Apps dürfen streng abgesichert Werkzeuge nutzen; Ausbau: mehr Rechte-Stufen.
- **◐ Adblocker** — PC-weites Werbe-Blocken; Ausbau: intelligente Filterung.
- **◐ Hintergrund-Modus** — arbeiten, ohne Maus/Tastatur zu kapern; Ausbau: fenstergezielte Eingaben.
- **◐ Einmalcode-Hilfe (OTP)** — Codes anbieten; Ausbau: weitere Postfächer.
- **◐ KI-Werkstatt · Wächter** — gemeinsamer KI-Chat bzw. Selbst-Meldungen; Ausbau: wirkende Aktionen mit Freigabe.
- **◐ Selbst-Sicherheitstest** — eigene App gegen Angriffe prüfen.

### Geplant — Anbindungen & Plattformen
- **○ macOS- und Linux-Version** · **○ iOS-/iPad-App** — weitere Plattformen.
- **○ Anrufe Rechner ↔ Handy** — direkte Sprachverbindung.
- **○ Weitere Gehirne** — u. a. Grok (xAI), IONOS, „inkling 2-mini".
- **○ Vollwertiger Mail-Client** — mehrere Postfächer verwalten, zusammenfassen, aufräumen.
- **○ Eigenes Wegwerf-Mail-System** — unabhängig von Fremddiensten.
- **○ System-Apps** — Kalender, Kontakte, Notizen, Erinnerungen pflegen.
- **○ WhatsApp-Anbindung & Telegram-Sprachnachrichten**.
- **○ Zwei Rechner koppeln** — Umzug von Einstellungen und Gedächtnis.
- **○ Volle Handy-Parität & VR-Option** — alle PC-Funktionen auch mobil/VR.
- **○ Desktop-Widgets** · **○ Ein-Klick-Update aus dem Programm**.

### Geplant — Können & Automatik
- **○ Selbstbau-Werkzeuge + Marktplatz** — Nova baut fehlende Werkzeuge; sicherer Austausch.
- **○ Werkzeug-Selbstbau für jedes Gehirn**.
- **○ Rechnungs-/Termin-Assistenz** — Fristen, Erinnerungen, Zahlungen (jede Zahlung einzeln bestätigt).
- **○ Datei-Reparatur** — beschädigte Dateien best-effort wiederherstellen.
- **○ Über-Nacht-/System-Verwaltung** — Dauerbetrieb, PC schonen, Wartung.
- **○ Passwort-Manager** — lokaler, verschlüsselter Login-Tresor (keine Zahlungsdaten).
- **○ Nutzer-Code-Generator** — verschlüsselte Übertragung zwischen Geräten.
- **○ Tagesbrief** — Uhrzeit, Wetter, kurze Tagesregeln.
- **○ Preisvergleichs-Crawler** — seriöse Shops, Versand/Zoll eingerechnet *(Owner)*.

### Geplant — weitere Charaktere
- **○ Sicherheitsbeauftragter** — Schutz, Beweissicherung bei Schadsoftware *(defensiv; kein Zurückhacken)*.
- **○ Modifizierer** — passt beliebige (legale) Apps an — außer Nova selbst.
- **○ Weitere:** Software-/Hardware-Berater, Lehrer, Bot-Ersteller, Gerätemanager, Einkäufer, Spielentwicklungs-Bündel — kombinierbar.

### Geplant — Oberfläche, Schutz & Organisation
- **○ Slash-/Gleich-Menü aufräumen** — Befehle und Einrichtung getrennt.
- **○ Panels als eigene Fenster** — Bereiche neben Nova lösen.
- **○ Voll individualisierbares Design** — Transparenzmodus, Themes, veröffentlichbare Layouts.
- **○ Skill-/Layout-Marktplatz** — mit Sicherheitsprüfung vor Upload/Download.
- **○ Daten-Tresor** — Novas Daten geschützt, nur per Prompt einzeln löschbar.
- **○ Kopierschutz & verschärfte Lizenz** — Nachbau erschweren.
- **○ Zwei Nova-Nutzer verbinden** — zwei Assistenten im selben Gespräch.
- **○ Anfänger-/Profi-Modi** — Onboarding nach Erfahrungslevel.
- **○ Mehrsprachigkeit (13 Sprachen) · Team-Funktion · Länder-Steuerprofile**.
- **○ Reverse Engineer Anything (REA)** — Analyse eigener/freigegebener Software *(Owner, nur legal)*.

*(Weitere, kleinere Roadmap-Punkte sind intern erfasst. Mehrere sensible Punkte sind bewusst nur dem Owner vorbehalten; einige Wünsche wurden aus Sicherheits-/Rechtsgründen bewusst eng gefasst oder gestrichen.)*

---

## Grundprinzipien (die sich durch alles ziehen)

- **Der Mensch behält die Kontrolle:** vor riskanten Schritten wird gefragt; ein „Nein" gilt.
- **Lokal zuerst:** Daten bleiben auf dem eigenen PC; Offline-Betrieb möglich.
- **Geheimnisse bleiben geheim:** Passwörter/Schlüssel werden nie an das Modell weitergegeben.
- **Klare harte Grenzen:** kein Schutz-Abschalten, kein Zurückhacken, kein heimliches Ausfüllen von Sicherheitscodes, kein ungeprüfter Fremdcode, keine automatischen Zahlungen.

---

*© Nova — Alle Rechte vorbehalten. Dieses Dokument und die darin beschriebenen Funktionen, Konzepte und Ideen sind streng lizenziert; Kopieren oder Nachbauen ist untersagt und kann rechtlich verfolgt werden.*
