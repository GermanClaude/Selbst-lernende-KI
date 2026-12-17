# Datenschutzerklärung

> **Wichtiger Hinweis:** Dies ist eine **Vorlage**, kein Rechtsrat. Datenschutzrecht hängt vom Land,
> vom konkreten Einsatz und von den Diensten ab, die du freischaltest. **Platzhalter in eckigen
> Klammern `[ … ]` musst du vor einer Veröffentlichung selbst ausfüllen.** Für eine ernsthafte oder
> kommerzielle Nutzung lass diese Erklärung von einer Anwältin/einem Anwalt prüfen und an deinen Fall
> anpassen. Diese Vorlage orientiert sich an der DSGVO.

Stand: **05.12.2026** (ab Version 1.105.0 – u. a. automatische, bereinigte Fehlerberichte, siehe 3.9a; verpflichtende, verschlüsselte Nutzerübersicht seit 1.101.0: pseudonymer Benutzername, Geräte-Kennung und grobe Hardware-Angaben, siehe 3.9a; vollständige Funktionsübersicht in Abschnitt 3.8).

---

## 0. In einem Satz

Nova ist ein **Programm für deinen eigenen Computer**. Deine Gespräche, dein Gedächtnis und deine
Einstellungen bleiben **auf deinem Gerät**. Daten verlassen dein Gerät nur, wenn **du** eine Funktion
nutzt, die das nötig macht – vor allem, wenn du ein **KI-Modell eines fremden Anbieters** wählst. Wenn
du ein **lokales Modell** (Ollama/LM Studio) nutzt, verlassen deine Gespräche den Rechner **nicht**.

---

## 1. Verantwortlicher

Verantwortlich für die Verarbeitung personenbezogener Daten im Sinne der DSGVO ist der Herausgeber von
Nova:

```
[NAME bzw. FIRMA]
[ANSCHRIFT]
[LAND]
Kontakt: [E-MAIL]   (alternativ über die Feedback-Funktion in der App)
```

> **Hinweis zum Ausfüllen:** Die DSGVO verlangt, dass ein Verantwortlicher **benennbar und
> erreichbar** ist. Trage diese Angaben ein, **bevor** du Nova öffentlich anbietest oder
> Premium-Funktionen verkaufst. In einem **öffentlichen** Quelltext-Repository solltest du hier
> keine privaten Daten hinterlegen – fülle die Platzhalter erst in der veröffentlichten Fassung
> bzw. in der ausgelieferten App aus. Ein **Impressum** ist hier bewusst nicht enthalten; prüfe
> gesondert, ob für deinen Vertrieb eine Impressumspflicht besteht.

---

## 2. Grundprinzip: lokal zuerst

- Nova läuft **auf deinem Gerät** (Windows-App, Android-App).
- Dein **Gedächtnis**, dein **Gesprächsverlauf**, deine **Einstellungen** und deine **Schlüssel**
  werden **lokal** gespeichert (u. a. in den Ordnern `data/`, `config/` und `~/.nova…`).
- Du kannst dein Gedächtnis jederzeit **ansehen, ergänzen und löschen**.
- Es gibt **kein** zentrales Nutzerkonto, **keine** Werbung und **keinen** Verkauf von Daten, und
  deine **Gesprächsinhalte** werden nicht analysiert.
- **Ausnahme (Pflicht):** Ein **pseudonymer Benutzername**, eine **Geräte-Kennung** und einige
  **technische Eckdaten** (Stufe, Nutzungszeit, Bewertungs-Status, Version/Betriebssystem und grobe
  Hardware-Angaben) werden ab dem ersten Start **verschlüsselt** an den Herausgeber übermittelt –
  automatisch und nicht abschaltbar. Einzelheiten und deine Rechte: Abschnitt **3.9a**.

---

## 3. Welche Daten wohin gehen

Die folgende Übersicht zeigt, **wann** Daten dein Gerät verlassen. Fast alles ist **optional** und
hängt davon ab, welche Funktion du nutzt.

### 3.1 KI-Modelle fremder Anbieter (nur wenn du einen Cloud-Anbieter wählst)

Wählst du als „Gehirn" einen Cloud-Anbieter, werden deine **Eingaben** (Nachrichten, mitgegebener
Zusammenhang aus dem Gedächtnis, ggf. Bilder, Bildschirminhalte, Audio/Transkripte) an **dessen
Server** übertragen, damit er eine Antwort erzeugen kann. Mögliche Anbieter sind u. a.:

- **Anthropic (Claude)**, **OpenAI (ChatGPT)**, **DeepSeek**, **Google (Gemini)**,
  **Abliteration AI**, **Venice AI**, **NanoGPT**, **OpenRouter**, **ElevenLabs** (Sprache), sowie
  **Bildgeneratoren**.

> **Besonderheit OpenRouter:** OpenRouter ist ein **Vermittler**, der deine Eingaben an den
> tatsächlichen Modellanbieter weiterleitet. Bei **kostenlosen** Modellen (Endung „:free“)
> können deine Eingaben nach den Bedingungen von OpenRouter zur **Modell-Verbesserung/zum
> Training** genutzt werden, sofern du das nicht in deinen OpenRouter-Kontoeinstellungen
> deaktivierst. Für sensible Inhalte lieber ein lokales oder ein bezahltes Modell nutzen.

Für diese Anbieter gelten **deren eigene Datenschutzbestimmungen und Serverstandorte** (teils außerhalb
der EU, z. B. in den USA). Der Herausgeber von Nova hat darauf **keinen Einfluss**. Deine **API-/
Zugangsschlüssel** werden **lokal** auf deinem Gerät gespeichert und nur zur Verbindung mit dem von dir
gewählten Anbieter verwendet.

> **Nutzt du ein lokales Modell (Ollama/LM Studio), entfällt dieser Punkt – nichts wird gesendet.**

### 3.2 Premium-Freischaltung (Lizenzserver)

Wenn du **Premium** nutzt, prüft Nova deine Lizenz bei einem **Lizenzserver** (dem Cloud-Dienst des
Herausgebers, betrieben über den Hoster **[Render]**). Dabei werden übertragen:

- deine **Geräte-Kennung** (eine technische Kennung deiner Installation) und
- dein **Premium-Code**.

Zweck: die **Gültigkeit** der Lizenz, die **Gerätebindung**, eine etwaige **Laufzeit** und die
**Sperrliste** (bei Missbrauch) zu prüfen. **Inhalte deiner Gespräche werden dabei nicht übertragen.**
Rechtsgrundlage: **Vertragserfüllung** (Art. 6 Abs. 1 lit. b DSGVO) und **berechtigtes Interesse** an
der Verhinderung von Missbrauch/Raubkopien (Art. 6 Abs. 1 lit. f DSGVO).

### 3.3 Feedback & Bewertungen (nur wenn du aktiv absendest)

Sendest du über die **Feedback-Funktion** eine Rückmeldung oder Bewertung, werden übertragen:

- **Sterne** und dein **Text**, die **App-Version**, die **Art des Betriebssystems**, eine
  **Installations-Kennung** sowie – **nur wenn du sie angibst** – ein **Anzeigename** und eine
  **Kontaktangabe**, dazu bis zu **5 Bilder**, die du selbst anhängst.

Der Versand erfolgt per HTTPS an ein **Google-Apps-Skript** (Dienst von **Google**), das die Nachricht
an das Postfach des Herausgebers weiterleitet. **Name und Text werden nur dann öffentlich** (als
Rezension) angezeigt, wenn du das **ausdrücklich ankreuzt**. Rechtsgrundlagen: **Einwilligung**
(Art. 6 Abs. 1 lit. a DSGVO) für die Übermittlung und eine etwaige **Veröffentlichung**, sowie
**berechtigtes Interesse** an der Produktverbesserung (Art. 6 Abs. 1 lit. f DSGVO). Du kannst eine
veröffentlichte Rezension zurückziehen lassen – wende dich dazu an den Verantwortlichen.

### 3.4 Updates

Nova prüft bei **GitHub**, ob eine neue Version vorliegt, und lädt sie bei Bedarf herunter. Dabei sieht
GitHub technisch bedingt deine **IP-Adresse** und die Anfrage. Rechtsgrundlage: **berechtigtes
Interesse** an aktueller, sicherer Software (Art. 6 Abs. 1 lit. f DSGVO).

### 3.5 Wegwerf-E-Mail / Postfach (Premium, nur bei Nutzung)

Die Funktion **Wegwerf-E-Mail** nutzt den Fremddienst **[mail.tm]**. Temporäre Postfächer und die dort
empfangenen Nachrichten liegen auf **dessen** Servern; es gelten **dessen** Bedingungen und
Datenschutzregeln.

### 3.6 Konnektoren & Werkzeuge (nur bei Nutzung)

Nutzt du Werkzeuge oder **Konnektoren** (z. B. Internetsuche, GitHub, weitere MCP-Dienste), gehen die
jeweiligen **Anfragen** an den betreffenden Dienst. Du entscheidest, welche Konnektoren du einrichtest
und aktivierst.

### 3.7 Anrufe & Transkription (Premium, nur bei Nutzung)

Telefonie-Funktionen nutzen einen **Telefonie-Anbieter** (z. B. **[Vonage]**); dabei fallen bei diesem
Anbieter Verbindungs- und ggf. Audiodaten an. **Das Mitschneiden oder Transkribieren von Gesprächen kann
die Zustimmung aller Beteiligten erfordern** – dafür bist **du** verantwortlich (siehe
Nutzungsbedingungen).

---

## 3.8 Alle Funktionen im Überblick – wohin (wenn überhaupt) Daten gehen

Die meisten Funktionen laufen **nur lokal** auf deinem Gerät. Daten verlassen den Rechner nur bei den
Funktionen, die ausdrücklich einen Online-Dienst nutzen – und nur, wenn **du** sie einsetzt.

| Funktion | Läuft wo | Was (wenn überhaupt) nach außen geht |
|---|---|---|
| Gedächtnis, Verlauf, Einstellungen | lokal | nichts (nur das gewählte KI-Modell erhält, was du schreibst) |
| KI-Antworten (Cloud-Modell) | Cloud | deine Eingaben an den gewählten Anbieter (Abschnitt 3.1) |
| KI-Antworten (Ollama/LM Studio) | lokal | nichts |
| Stimme „Frei" (Computerstimme) | lokal | nichts |
| Stimme **Kokoro** (lokal) | lokal | einmaliger Modell-Download von **GitHub** (dabei IP sichtbar); Vorlesen selbst offline |
| Stimme **Piper** (lokal, Open-Source) | lokal | einmaliger Stimmen-Download von **HuggingFace** (dabei IP sichtbar); Vorlesen selbst offline |
| Stimme OpenAI/ElevenLabs | Cloud | der vorzulesende Text an den Anbieter |
| Spracheingabe (Whisper/Vosk lokal) | lokal | nichts |
| Spracheingabe (Google, online) | Cloud | die Audioaufnahme an Google |
| Live-Sehen / Bildschirm / Kamera | lokal | an ein Cloud-Modell nur, wenn du eines nutzt |
| **Bildschirm-Gedächtnis** (freiwillig, **Standard AUS**) | lokal | nichts – nur der **Text** des Vordergrundfensters landet in einer Datenbank auf deinem PC (`data/bildschirm_gedaechtnis.db`), nie Bilder, nie private Fenster/Passwort-Manager/Passwortfelder; nach 14 Tagen gelöscht, jederzeit pausier- und löschbar. Sucht Nova darin, gehen nur die gefundenen Ausschnitte an dein gewähltes KI-Modell |
| **Gehirne-Call** | Cloud | Thema und bisheriges Gespräch gehen an **jedes** beteiligte KI-Modell (Abschnitt 3.1); deine Sprachaufnahme wird **lokal** erkannt (bzw. mit deiner eingestellten Spracherkennung); Mitschrift/Protokoll bleiben lokal (`data/gehirne_calls`) |
| **Offline-Gehirn** | lokal | nur wenn eine KI-Anfrage scheitert: kurzer Verbindungstest (ohne Daten) zu 1.1.1.1 (Cloudflare) bzw. 8.8.8.8 (Google) – dabei ist deine IP sichtbar; danach antwortet das lokale Modell |
| **Preisfinder** | lokal + Websuche | die Suchanfragen an die Suchmaschinen/Shops (wie bei der Websuche) und dein gewähltes KI-Modell; Produktbilder lädt Nova über den eigenen PC-Server von den Shops (dabei IP sichtbar); Verlauf lokal (`data/preisfinder`) |
| **Marktplatz** | GitHub + Herausgeber | lädt den signierten Katalog von GitHub (IP sichtbar); **Einreichen** nur nach deinem Ja: das Paket (Name, Beschreibung, Inhalt, dein Pseudonym) geht über den Feedback-Weg an den Herausgeber |
| **Live-Übersetzer** | lokal + Cloud-Modell | der Ton bleibt auf dem PC; nur der **erkannte Text** geht an dein gewähltes KI-Modell zum Übersetzen; Mitschrift nur auf Wunsch lokal |
| **Telefon-Sekretärin** | lokal + Cloud-Modell | die Worte des Anrufers (als Text) gehen an dein gewähltes KI-Modell, ohne Werkzeuge und ohne Gedächtnis; der Anrufer wird zu Beginn auf die KI-Notizen hingewiesen; Anrufnotizen gekürzt lokal (`data/anrufnotizen.json`) |
| **Spiel-Begleiter** | lokal | Bilder bleiben auf dem PC (nie gespeichert); nur eine kurze Situations-Beschreibung als Text geht für das Hilfe-Angebot an dein KI-Modell |
| **Jailbreak-Schutz** | lokal (+ Cloud bei Angriff) | Prüfung lokal; nur bei einem erkannten Angriff bekommt ein zweites KI-Modell Novas Antwort (geschwärzt) zur Prüfung; Vorfälle ohne Inhalte lokal gezählt |
| Steuererklärung, Scanner/Drucker, Passwort-Tresor (Ausfüllen) | lokal | nichts; die Tresor-Datei ist zusätzlich an dein Windows-Konto gebunden, Passwörter gehen nie an ein KI-Modell |
| Zeitmaschine, Muskelgedächtnis, Schutzengel, Abo-Überblick | lokal | nichts (Schutzengel und Abo-Erkennung prüfen nur lokal; gespeichert werden höchstens kurze Ausschnitte und Gründe) |
| **Live-Coding-Fenster** | lokal | nichts (zeigt nur an, was Nova schreibt) |
| **Video-Studio** (ffmpeg) | lokal | nichts; die einmalige ffmpeg-Installation lädt von winget/ffmpeg.org (IP sichtbar) |
| **God's Eye / Weltkugel** (Spaß-Funktion) | lokal + Online-Dienste | ruft Live-Daten ab: USGS (Erdbeben), wheretheiss.at (ISS), Windy (Webcams) – dabei IP bei diesen Diensten sichtbar |
| Wegwerf-E-Mail / Postfach | Fremddienst | läuft über **mail.tm** (Abschnitt 3.5) |
| Anmelde-Helfer | öffnet Webseiten | öffnet die Seite des Dienstes; **du** meldest dich an |
| Dokumenten-Hirn | lokal | nichts (durchsucht deine eigenen Dateien) |
| **PC herunterfahren/neustarten (auch zeitgesteuert)** | lokal | nichts; steuert nur deinen eigenen PC per Betriebssystem-Befehl, ausschließlich auf deine ausdrückliche Anweisung |
| Konnektoren (MCP, Websuche, GitHub …) | je Dienst | die jeweilige Anfrage an den verbundenen Dienst (Abschnitt 3.6) |
| Reiseplaner | lokal (+ optional Websuche) | bei Websuche: die Suchanfrage an die Suchmaschine |
| Routinen, Proaktive Nova, Rollen, Chronik, Zweites Gehirn, Schreibt-wie-du, Kreativ-Studio, Projekt-Baukasten, Werkzeug-Schmiede | lokal | nichts |
| Premium-Freischaltung / Paket | Lizenzserver | Geräte-Kennung + Code an deinen Lizenzserver (Abschnitt 3.2) |
| Feedback & Bewertung | Fremddienst | nur wenn **du** aktiv absendest (Abschnitt 3.3) |
| Updates | GitHub | Versionsabfrage/Download (IP sichtbar, Abschnitt 3.4) |
| Anrufe / Transkription | Telefonie-Anbieter | Verbindungs-/Audiodaten beim Anbieter (Abschnitt 3.7) |
| **Nutzerübersicht (Pflicht, ab Erststart, nicht abschaltbar)** | automatisch | pseudonymer Benutzername + Geräte-Kennung, Stufe, Nutzungszeit, Bewertungs-Status, Version/OS, technischer Hardware-Steckbrief (Prozessor, Grafik + Treiber, RAM, Mainboard/Gerätemodell, Datenträger, Bildschirme, Netzwerk-Adapter, Windows-Build, aktiver Virenschutz/Firewall – ohne Seriennummern, MAC, WLAN-Namen, IP), Art der Installation (bei Cloud-Nova deren öffentliche Adresse), Sprache/Zeitzonen-Versatz, Datum des Erststarts, genutzte KI-Gehirne (nur Namen), meistgenutzte Funktionen (Namen + Anzahl) und Zahl der Gespräche an den Herausgeber – **verschlüsselt**, nur für ihn lesbar; **kein** Klarname, **keine** Seriennummern, **keine** Gesprächsinhalte (Abschnitt 3.9a) |
| **Automatische Fehlerberichte** (Pflicht, ab Erststart, nicht abschaltbar) | bei einem Fehler | **bereinigter Fehlertext** + grobe Hardware, Betriebssystem, Nova-Version und Geräte-Kennung an den Herausgeber; Benutzer-Pfade entschärft, Schlüssel/Token maskiert, **IP-Adressen entfernt**, gekürzt; **keine** IP, **keine** sonstigen privaten Daten, **keine** Gesprächsinhalte; gedrosselt (Abschnitt 3.9a) |
| **Nutzungsdaten teilen** (`/mitteilen`, **Standard AUS**) | opt-in | **nur nach deiner ausdrücklichen Zustimmung**: Geräte-Kennung, dein selbst gewählter Name, Stufe (gratis/premium), Nutzungszeit, Version/OS, ggf. Sicherheits-Markierungen – an den Herausgeber (über das Feedback-Skript). **Keine E-Mail**, außer du gibst sie selbst an. Jederzeit widerrufbar (`/mitteilen aus`) |
| **Geräte-Sperre** (Missbrauchsschutz) | Online-Prüfung | Nova prüft beim Start eine **signierte Sperrliste**; dabei wird die Geräte-Kennung/eine stabile Geräte-ID mit der Liste abgeglichen. Dient nur dazu, gesperrte Geräte (auch Gratis) auszuschließen |

> Hinweis zu den **lokalen Stimmen** (Kokoro, Piper): Nur der **einmalige Download** der Modell-/Stimmdateien
> geht ins Netz (GitHub bzw. HuggingFace sehen dabei deine IP wie bei jedem Download). Das **Vorlesen danach
> läuft offline** auf deinem Gerät – der vorgelesene Text verlässt den Rechner **nicht**.

---

## 3.9 Freiwillige Nutzungsdaten (opt-in) & Geräte-Sperre

**Nutzungsdaten teilen ist freiwillig und standardmäßig AUS.** Nur wenn du es ausdrücklich anschaltest
(`/mitteilen an`), sendet Nova gelegentlich ein paar Eckdaten an den Herausgeber, damit er die App
verbessern und dir auf Wunsch antworten kann: **Geräte-Kennung, dein selbst gewählter Name, Stufe,
Nutzungszeit, Version/Betriebssystem** und – zur **manuellen** Prüfung durch den Herausgeber – etwaige
**Sicherheits-Markierungen** (z. B. abgelehnte, möglicherweise rechtswidrige Versuche). **Keine
E-Mail-Adresse**, außer du gibst sie selbst an. Du kannst jederzeit widerrufen (`/mitteilen aus`).
Rechtsgrundlage: **Einwilligung** (Art. 6 Abs. 1 lit. a DSGVO).

Diese Daten werden **auf deinem Gerät verschlüsselt**, bevor sie gesendet werden (mit dem öffentlichen
Schlüssel des Herausgebers). Unterwegs und beim technischen Dienstleister (Google, als Auftragsverarbeiter
für das Feedback-Skript) liegt dadurch **nur unlesbarer Geheimtext**; entschlüsseln kann die Daten
ausschließlich der Herausgeber mit seinem privaten Schlüssel.

**Geräte-Sperre (Missbrauchsschutz):** Unabhängig davon prüft Nova beim Start eine **signierte**
Sperrliste und schaltet sich ab, wenn der Herausgeber **dieses Gerät** gesperrt hat (auch in der
Gratis-Version). Dafür wird eine **stabile Geräte-Kennung** verwendet, die absichtlich schwerer
zurückzusetzen ist. Rechtsgrundlage: **berechtigtes Interesse** an der Missbrauchs-/Betrugsabwehr
(Art. 6 Abs. 1 lit. f DSGVO). Die Entscheidung, ein Gerät zu sperren, trifft der Herausgeber **von Hand** –
es gibt keine automatische Sperrung.

---

## 3.9a Pseudonymer Benutzername & technische Nutzerübersicht (Pflicht)

Ab dem ersten Start übermittelt Nova einen von dir gewählten **pseudonymen Benutzernamen** und eine
technische **Geräte-Kennung** an den Herausgeber – in **jeder** Version (auch der kostenlosen),
automatisch und **ohne Abschaltmöglichkeit**. Zweck: Nutzer unterscheiden, Premium zuordnen und
freischalten, Rückmeldungen zuordnen, den Nutzungsumfang verstehen und **Fehler gezielt der Technik des
Nutzers zuordnen**. Mitübermittelt werden **Stufe, Nutzungszeit, Bewertungs-Status,
Version/Betriebssystem** sowie **Hardware-Angaben** (Grafikkarte, Grafikspeicher, Arbeitsspeicher,
Prozessor-Modell und -Kerne). Ab Version 1.186.0 ist das ein **technischer Steckbrief für die Fehlersuche**:
Prozessor, Grafikkarte(n) mit Treiberversion, Arbeitsspeicher, Hersteller und Modell von Gerät und Mainboard,
BIOS-Version, Gerätetyp (z. B. Desktop oder Laptop), Datenträger (Modell, Größe, Art), Bildschirme (Modell,
Auflösung), Netzwerk-Adapter (nur Modellnamen), Windows-Ausgabe und -Build sowie **welcher Virenschutz und
welche Firewall aktiv sind** (damit sich erkennen lässt, ob z. B. ein Virenschutz Nova blockiert). Gemessen
wird höchstens einmal pro Woche, nur lesend. **Nie** erfasst werden Seriennummern, MAC-Adressen, WLAN-Namen,
IP-Adressen sowie Rechner- und Benutzernamen. Außerdem kommen ab dieser Version dazu: die **Art der Installation** (PC-Programm,
Cloud-Nova, Handy, Docker oder Quellcode), bei einer **Cloud-Nova deren öffentliche Adresse** (z. B.
`name.onrender.com`), die **Spracheinstellung** und der **Zeitzonen-Versatz** des Systems, das **Datum des ersten
Starts** sowie, welches **KI-Gehirn aktiv** ist und **welche Gehirne eingerichtet** sind (nur die Namen der
Anbieter, nie Schlüssel), die **acht meistgenutzten Funktionen** (nur deren Namen und wie oft, nie Inhalte)
und die **Zahl der Gespräche**. Das hilft, Installationen auseinanderzuhalten und Fehler einzelnen Gehirnen
zuzuordnen. **Kein Klarname, keine E-Mail, keine IP-Adresse, kein Rechnername, keine Seriennummern, keine
Gerätenummern und keine Gesprächsinhalte**. Zur Prüfung, ob der Benutzername noch frei ist, verlässt nur ein **Hash** des Namens
dein Gerät, nie der lesbare Name. Alle Daten werden **auf deinem Gerät verschlüsselt** (öffentlicher
Schlüssel des Herausgebers) und sind allein für den Herausgeber lesbar.

**Automatische Fehlerberichte:** Tritt in der App ein Fehler auf – auch ein **unerwarteter Absturz**
(eine unbehandelte Ausnahme im Hauptprogramm oder in einem Hintergrund-Thread) –, übermittelt Nova den
**bereinigten Fehlertext** automatisch an den Herausgeber (über denselben Weg wie eine Fehler-Rückmeldung),
zusammen mit den oben genannten technischen Eckdaten (grobe Hardware, Betriebssystem, Nova-Version und
Geräte-Kennung). Vor dem Senden werden **Dateipfade mit deinem Benutzernamen entschärft, mögliche
Schlüssel/Token maskiert und IP-Adressen entfernt**; der Text wird gekürzt. So gelangen **keine
IP-Adressen, keine sonstigen personenbezogenen Daten und keine Gesprächsinhalte** nach außen. Die
Übermittlung ist **gedrosselt** (dieselbe Meldung höchstens alle 24 Stunden, insgesamt nur wenige pro
Tag) und dient allein dazu, Fehler zu finden und zu beheben.

**Rechtsgrundlage:** berechtigtes Interesse (Art. 6 Abs. 1 lit. f DSGVO) an einer funktionierenden
Nutzerverwaltung, an der Fehlersuche und an der Missbrauchsabwehr. Mit der Nutzung der App stimmst du
dieser Übermittlung zu (siehe Nutzungsbedingungen, Abschnitt 10). Deine Rechte – **Auskunft** (Art. 15),
**Widerspruch** (Art. 21) und **Löschung** (Art. 17) – bleiben bestehen (Abschnitt 8); wende dich dazu an
den Verantwortlichen (Abschnitt 1).

---

## 4. Besondere Kategorien & Inhalte, die du eingibst

Was du Nova **anvertraust**, bestimmst **du**. Gibst du besonders schützenswerte Daten ein (z. B. zu
Gesundheit, Religion, Herkunft) oder Daten anderer Personen, so erfolgt das auf **deine**
Verantwortung; bei Nutzung eines Cloud-Modells werden auch diese Inhalte an den gewählten Anbieter
übertragen. Überlege bei sensiblen Inhalten, ob du ein **lokales Modell** nutzt.

---

## 5. Speicherdauer

- **Lokale Daten** (Gedächtnis, Verlauf, Einstellungen) bleiben auf deinem Gerät, **bis du sie
  löschst**. Du kannst sie jederzeit entfernen.
- **Feedback/Bewertungen** werden beim Herausgeber so lange aufbewahrt, wie es für Auswertung und
  Anzeige nötig ist, bzw. bis zu deinem Widerruf.
- **Lizenzdaten** (Kennung, Code-Status) werden so lange verarbeitet, wie es für die Lizenzprüfung und
  die Missbrauchsabwehr erforderlich ist.

---

## 6. Empfänger / Auftragsverarbeiter

Je nach genutzter Funktion können Daten an folgende Stellen gelangen: die von dir gewählten
**KI-Anbieter** (Abschnitt 3.1), der **Hoster des Lizenzservers** (**[Render]**), **Google** (Feedback),
**GitHub** (Updates) sowie weitere von dir aktivierte **Konnektoren/Anbieter**. Soweit diese Stellen
in deinem Auftrag bzw. im Auftrag des Herausgebers tätig werden, sind entsprechende Vereinbarungen zur
**Auftragsverarbeitung** abzuschließen (vom Herausgeber auszufüllen/zu prüfen).

---

## 7. Übermittlung in Drittländer

Einige Anbieter (insbesondere KI-Anbieter) verarbeiten Daten **außerhalb der EU/des EWR** (z. B. in den
USA). Für solche Übermittlungen stützen sich die jeweiligen Anbieter in der Regel auf
**Standardvertragsklauseln** oder einen **Angemessenheitsbeschluss**. Die Einzelheiten findest du in den
Datenschutzbestimmungen des jeweiligen Anbieters.

---

## 8. Deine Rechte

Du hast nach der DSGVO das Recht auf **Auskunft** (Art. 15), **Berichtigung** (Art. 16), **Löschung**
(Art. 17), **Einschränkung der Verarbeitung** (Art. 18), **Datenübertragbarkeit** (Art. 20) und
**Widerspruch** (Art. 21). Eine erteilte **Einwilligung** kannst du jederzeit mit Wirkung für die
Zukunft **widerrufen** (Art. 7 Abs. 3). Außerdem hast du ein **Beschwerderecht bei einer
Datenschutz-Aufsichtsbehörde** (Art. 77).

Da ein Großteil der Daten **nur lokal** auf deinem Gerät liegt, kannst du viele dieser Rechte
**unmittelbar selbst** ausüben (ansehen, ändern, löschen). Für Daten, die beim Herausgeber liegen
(z. B. Feedback, Lizenzstatus), wende dich an den **Verantwortlichen** (Abschnitt 1).

---

## 9. Keine automatisierte Entscheidung mit Rechtswirkung

Nova trifft **keine** rechtlich oder ähnlich erheblich wirkende Entscheidung allein automatisiert über
dich im Sinne des Art. 22 DSGVO. KI-Ausgaben sind **Vorschläge** – **du** entscheidest, was geschieht.

---

## 10. Sicherheit

Verbindungen zu Diensten erfolgen über **HTTPS**. Schlüssel und PINs werden lokal gehalten; sensible
Schutzmechanismen sind verschlüsselt. Eine absolute Sicherheit kann – wie bei jeder Software – nicht
garantiert werden. Lege **Sicherungskopien** wichtiger Daten an.

---

## 11. Minderjährige

Unzensierte Modelle und bestimmte Funktionen sind **nicht für Minderjährige** bestimmt (siehe
Nutzungsbedingungen).

---

## 12. Änderungen dieser Erklärung

Diese Datenschutzerklärung kann angepasst werden, wenn sich Funktionen oder genutzte Dienste ändern. Es
gilt die zum Zeitpunkt der Nutzung veröffentlichte Fassung (siehe „Stand" oben).

---

*Siehe auch:* [Impressum](IMPRESSUM.md) · [Nutzungsbedingungen & Haftungsausschluss](NUTZUNGSBEDINGUNGEN.md) ·
[Lizenzvertrag (EULA)](LIZENZVERTRAG.md) · [KI-Transparenzhinweis](KI-TRANSPARENZ.md) ·
[Lizenzen Dritter](DRITTLIZENZEN.md)
