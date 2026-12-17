# Nova – Wunschliste & Roadmap (Stand 2026-11-30)

Gesammelte Wünsche des Besitzers. **Nichts hier geht verloren, auch wenn ein Chat verschwindet.**
Reihenfolge = grob nach Aufwand/Risiko. „Heute" = in dieser Sitzung umgesetzt.

## ★ Owner-Auswahl 16.12.2026 – einzigartige Funktionen (Abgrenzung zu ChatGPT/Packstart)

Hintergrund: ChatGPT bedient seit 2026 ebenfalls den ganzen PC („Computer Use“, „Skydive“). Nova soll sich deshalb über
Dinge abheben, die nur sie kann. Der Owner hat am 16.12.2026 aus einer Ideenliste ausgewählt und ergänzt. Erledigtes hier
abhaken (mit Version) und kurz in `docs/ENTWICKLUNG.md` vermerken.

### Ausgewählt

1. **Muskelgedächtnis:** Einen Ablauf macht Nova einmal mit KI. Danach spielt sie ihn als festen Ablauf ohne KI ab:
   in Millisekunden und ohne Kosten.

2. **Passwort-Tresor mit Ausfüllen:**
   - Nova speichert Passwörter (auch während sie läuft) im lokalen Tresor. Der Schutz soll extrem stark sein: Selbst
     wenn andere Leute auf dem PC sind, kommen sie nicht heran.
   - Passwort-Erkennung: Auf einer Login-Seite (z. B. PayPal) füllt Nova das Passwort automatisch ein, **drückt aber
     nie selbst** auf „Anmelden“ oder „Bestätigen“. Der Mensch bestätigt selbst und kann immer abbrechen.
   - Das KI-Gehirn sieht das Passwort nie (nur einen Platzhalter); eingesetzt wird es lokal.

3. **Zeitmaschine für den PC:** Nova merkt sich, was sich geändert hat (Installationen, Einstellungen, Dateien), und
   macht es auf Wunsch rückgängig.

4. **Bildschirm-Gedächtnis, privat** („Top-Idee“): Auf Wunsch merkt Nova sich nur den Text, der auf dem Bildschirm
   war, und nur lokal. Dann geht z. B. „Welche Seite mit dem roten Sofa hatte ich gestern offen?“.

5. **Offline-Gehirn:** Nova läuft ohne Internet mit einem lokalen Modell weiter.

6. **Rat der Gehirne – als Call:**
   - Ein Modus wie ein Skype- oder Firmen-Call: Claude, GPT, Gemini, DeepSeek usw. reden miteinander, jedes mit
     eigener Stimme, und hören sich gegenseitig.
   - Der Mensch kann dem Call beitreten, mitreden, Aufgaben hineingeben und mit allen gemeinsam brainstormen. Dass es
     dadurch etwas länger dauert, ist in Ordnung.
   - Dazu ein zweiter Modus: Die Gehirne sprechen sich untereinander ab, ohne dass man zusehen muss oder kann.

8. **Nova ruft an:** Das interne Anrufsystem in der Nova-App ist mit 2.84 gebaut (App-Anruf, `docs/APP-ANRUF.md`).
   Der Test auf dem Handy steht noch aus (Datenkabel nötig).

9. **Nova-Sekretärin am Telefon** (SIM-Stick): Anrufe annehmen, Werbeanrufe abwimmeln, Notizen schreiben.

12. **Spiel-Begleiter:**
    - Braucht schnelles Sehen: wirklich live, **10–20 Bilder pro Sekunde**, nicht 1.
    - Reagiert von selbst, ohne Ansprechen. Merkt Nova z. B., dass der Spieler nicht weiterkommt, bietet sie Hilfe an,
      und zwar jedes Mal anders formuliert, nicht immer derselbe Satz.
    - Greift nie ins Spiel ein.

14. **Live-Übersetzer** (Voice-Chat, Spiel, Discord): Er muss wirklich live sein, mit **0,5–1 s Verzögerung**, nicht
    10 s.

15. **Behörden-Lotse + Steuererklärung:**
    - Nova schreibt die Steuererklärung aus den Daten, die sie hat (der Mensch gibt ihr Zugriff).
    - Zugriff auf Drucker und Scanner: Belege und Kassenbons scannen, lesen und daraus eine Aufstellung machen.
    - **Abo-Überblick:** alle Abos auf dem Gerät, damit man keins vergisst.
    - **Abo-Beratung** beim Abschließen: Widerrufsbelehrung, Vor- und Nachteile, bessere Anbieter.

16. **Schutzengel:** Betrugs- und Scam-Prüfung für Mails, SMS und Anrufe.

### Neu dazu

17. **Preisfinder (wie Geizhals), als eigener Chat:**
    - Ein extra dafür gestalteter Nova-Chat, nicht der normale Chat. Er lässt sich abschalten.
    - Filter je nach Warenart, wie bei Amazon (PC-Hardware/IT, Garten, Essen …): Hersteller, Seriennummer, Preis usw.
    - Zusammenfassung zum Produkt: was es kann, Maße, Bilder.
    - Wo es am billigsten ist, sortiert, mit direktem Link zum Shop.
    - Auf Wunsch eine persönliche Empfehlung.

18. **Ladebildschirme beim Wechseln:**
    - Wechselt man zu einem Reiter oder einer Anwendung (KI-Rat, Adblocker …), kommt ein kurzer, eigener Ladebildschirm
      je Ziel. Nur ein paar Sekunden und nur, wenn wirklich etwas geladen werden muss.
    - Mit einer kleinen, lustigen Animation zum Zeitvertreib, nicht nur das Nova-Zeichen, sondern etwas Besseres.
    - Abschaltbar.

Nicht ausgewählt (vorerst): 7 Kosten-Wächter, 10 Geräte-Hände, 11 Handy+PC als ein Körper, 13 Spiel-Modus.

### Nachtrag 16.12.2026 (Owner): Sicherheit, Marktplatz, „alle Punkte machen“

19. **Sicherheit rundum:** Schutz für Nova selbst, für die Nutzer von Nova und für den Owner, in allen Bereichen:
    rechtlich, allgemein und in der Software. Nova soll nicht oder nahezu nicht jailbreakbar sein. Die verschiedenen
    Gehirne kontrollieren sich gegenseitig. Dafür darf mehr eingesetzt werden.
20. **Skills/Werkzeuge hochladen nur sicher:** Prüfung beim Hochladen. Dazu **den Marktplatz ausbauen**. Die
    Prämien-Idee für Marktplatz-Uploads bleibt vorerst nur eine Idee.
21. **Freigabe:** „Generell, du kannst eigentlich alle Punkte machen.“ Damit sind alle oben ausgewählten Punkte
    umzusetzen, Schritt für Schritt, mit gebündelten Releases.


### Stand

- 16.12.2026: Liste angelegt. Parallel läuft die Fehlersuche („alles ausführlich testen“) und „App individueller
  machen“.
- 16.12.2026: **18 Ladebildschirme beim Wechseln erledigt** (kommt mit 2.85): 10 Szenen, nur wenn etwas lädt, abschaltbar unter Design.
- 17.12.2026 (**2.89**): erledigt **1 Muskelgedächtnis** (`pc_ablauf merken_als`, `/ablauf`, Auslöser-Sätze), **3 Zeitmaschine**, **4 Bildschirm-Gedächtnis**, **5 Offline-Gehirn**, **6 Gehirne-Call** (beide Modi; dazu Namen, Stimme/Tempo je Gehirn, Unterbrechen, Tagesordnung, Protokoll), **16 Schutzengel** (Mails + SIM-Anrufe; SMS-Empfang fehlt noch im SIM-Modul), aus **15** der **Abo-Überblick + Abo-Beratung**. Dazu „Nova am ganzen PC blitzschnell“ (`pc_ablauf`, Owner 17.12.).
- 17.12.2026 (**2.90**): erledigt **2** Tresor füllt Login-Seiten aus (Nova-Browser, nie selbst Anmelden, DPAPI, Sperre), **9** Sekretärin, **12** Spiel-Begleiter, **14** Live-Übersetzer, **15** Rest (Steuererklärung, Scanner, Drucker), **17** Preisfinder, **19** Jailbreak-Schutz mit Wächter-Gehirn, **20** Marktplatz mit sicheren Uploads. Damit ist die Owner-Auswahl vom 16.12. komplett gebaut.
  Noch nicht an echter Hardware/echten Diensten getestet: SIM-Sekretärin, Scanner/Drucker, Spiel-Begleiter im echten Spiel, Live-Übersetzer mit echtem Gehirn, Preisfinder mit echter Websuche, Tresor auf echten Login-Seiten. Marktplatz: noch kein Katalog veröffentlicht (Release-Tag `marktplatz`, prerelease).
- 17.12.2026 (**2.91**): **Marktplatz-Katalog veröffentlicht** (23 geprüfte Pakete vom Nova-Team). Echt getestet: Preisfinder mit echter Websuche (im Fenster), Live-Übersetzer mit echtem Gehirn (Ø 0,65 s), Tresor-Erkennung auf echten Login-Seiten (nur lesend). Weiter ungetestet: SIM-Stick, Scanner/Drucker, Spiel-Begleiter in einem echten Spiel, Freisprechen im Gehirne-Call mit echtem Mikrofon.

---

## Umsetzungsstand (Stand 2026-12-01 · aktuell **1.34.3**)

**✅ Erledigt / ausgeliefert:**
- **S) Sofort-/Live-Speicher** – 1.17.0 (Dauer-Autospeichern).
- **base_library/Temp-Lösch-Fehler** – 1.18.0 (stabiler Entpack-Ordner); **Total-Aussperren** – 1.19.0 (Kokoro/Piper-Install ohne Neustart-Schleife).
- **Z2) Wartende Nachricht bearbeiten + „Halten bis Enter"** – 1.20.0.
- **Z) Parallele Chat-Spuren** – 1.21.0 (Oberfläche) + Backend; robuster in 1.27.0.
- **Update 1 (A2 Shell-Pfadsperre, freie Stimme/pyttsx3, Browser-Ersatz)** – 1.22.0.
- **Update 2 / K) Spracheingabe lernfähig + Mitlernen** – 1.23.0 / 1.24.0.
- **AA) Musik: echte Stücke (lokaler MIDI-Komponist, gratis/offline)** – 1.25.0.
- **Y) Selbst-Status ohne Code-Spelunking** – 1.26.0.
- **Video verstehen (ganzes Video, Scam-Check, jedes Gehirn via Gemini)** – 1.28.0 (`video_ansehen`).
- **Groq als Gehirn (gratis, sehr schnell, werkzeugfähig)** – 1.29.0.
- **/show (Live-Fähigkeiten-Show als Simulation)** – 1.30.0.
- **V) Einstellungen-Panel** – 1.31.0.
- **J) Aktivitäts-Reiter** – 1.32.0.
- **U) Nachrichten-Farben (Blasen + Chat-Hintergrund, direkte UI-Auswahl)** – 1.33.0.
- **I) Zeitstempel an Chat-Nachrichten (auch nach Neuladen)** – 1.34.0.
- **Sicherheit/Korrekturen aus dem Selbst-Review** – 1.34.1 (Schlüssel im Aktivitäts-Log maskiert), 1.34.2 (Groq-Key-Erkennung, Video-Limit, atomares Log), 1.34.3 (breitere Maskierung, auf deinen Entscheid). Dazu laufende risikoarme Politur ohne Versionssprung (Tests, Härtung, Hilfe-/README-Texte) – siehe `docs/ENTWICKLUNG.md`.
- **D) OpenRouter** und **Q) Sichtbare Token-Statistiken** – beim Prüfen bereits vorhanden (OpenRouter-Provider; `verbrauch.py`/Statistik), daher kein neuer Bump.
- **Owner-Keys:** beide widerrufen (0 aktiv, serverseitig bestätigt).

**⏳ Offen – bewusst mit dem Besitzer (nicht nebenbei nachts):**
- **H) Tempo + sichtbarer Langsam-Modus** (berührt PC-Steuerung, will beaufsichtigt getestet werden).
- **W) ECC Developer-Mode** – blockiert: **Repo-Ort nötig** (Link/Pfad/Name). **Entwurf/Plan liegt bereit:** `docs/ECC-DEVELOPER-MODE-ENTWURF.md` (nur Plan, nichts gebaut).
- **X) Crowd-Bug-Sammlung** (lädt Nutzerdaten hoch – Datenschutz/Server, sensibel).
- **L) Webcrawler-Baukasten** (großer eigener Brocken).
- **M/O/P) Generator-Themen** (privater Schlüssel/Signatur; brauchen **Generator-Passwort** + lokalen **Build**).
- **Update 3 (echte Stimme in der .exe)** – braucht einen **Build**.
- **G) Kamera-Studio**, **C) Selbstbau-Werkzeuge/Marktplatz**, **E) Rechnungs-/Termin-Assistenz**, **R) signierte Notiz (benigne)**, **U-Erweiterung: Hintergrundbild-UI** – je eigener Schritt.

(Die Einzel-Beschreibungen unten bleiben als Referenz vollständig erhalten.)

## Aktuelle Roadmap (gebündelt, Stand 2026-11-30 · aktuell 1.34.3)

**Diese Sitzung schon ausgeliefert:** 1.17.0 Dauer-Autospeichern (= S) · 1.18.0 stabiler Entpack-Ordner
`%LOCALAPPDATA%\Nova\laufzeit` gegen den `base_library.zip`/Temp-Lösch-Fehler · 1.19.0 Kokoro/Piper-Install
griff in der .exe nicht mehr zur App-Neustart-Schleife (Ursache fürs Total-Aussperren). Owner-Keys: **beide
widerrufen** (0 aktiv, serverseitig bestätigt). Generator 1.26.0: gleicher Temp-Fix im Code – **braucht lokalen
Rebuild + `.enc`** (Generator-Passwort nötig). Mini-Audit: Kern (signierte, gerätegebundene Codes,
Paket-Signaturprüfung, harte Geheimnis-Sperre) ist solide; eine Härtung offen → Update 1 Punkt 1.

**Oberste Priorität**
- **Z) Parallele Chat-Spuren:** Arbeits-Spur (lange Tasks laufen weiter) **und** Schnell-Spur (Fragen/Suchen)
  gleichzeitig in EINEM Fenster – kein Abbrechen, kein Neu-Anfangen. Bauplan: mehrere `AppController`-Spuren in
  einem `AppServer`, Events pro Spur getaggt, Spur-Umschalter im UI, Persistenz je Spur über `gespraeche.py`;
  Start mit 2 Spuren, der Ein-Spur-Standard bleibt unverändert. Risiken: doppelte Tokenkosten (hart auf 2
  deckeln), globale Werkzeuge (AFK/Live-Sehen/Spiel) genau einer Spur zuordnen, sauberes Herunterfahren beider.
  (Anfrage 25)
- **Z2) Wartende Nachricht bearbeiten + „Halten bis Enter" (doppelte Bestätigung):** Tippt man etwas,
  während Nova noch arbeitet, landet es in der Warteschlange. Diese wartende Nachricht soll **editierbar**
  sein. Wird Nova fertig, die Nachricht aber gerade bearbeitet, wird sie **nicht automatisch abgeschickt**,
  sondern gehalten – erst ein ausdrückliches **Enter** sendet sie. So hat man Zeit, Fehler zu korrigieren.
  Betrifft `controller._queue`/Sende-Pfad + `app.js` (Warteschlangen-Chips editierbar, „halten"-Zustand).
  Erster, auslieferbarer Baustein der In-flight-Kontrolle (Basis für Z). (Anfrage 26)

**Update 1 — Schnellfixe & Härtung (klein, schnell)**
1. **A2 Shell-Pfadsperre:** Geheimnis-Pfade (`privat.pem`, `.nova-premium`, …) auch in Shell-Befehlen
   deterministisch blocken – auch bei vollem Zugriff (heute nur in `resolve_path`, nicht in der Shell).
2. **Freie Stimme stabil:** pyttsx3 „run loop already started" abfangen, damit „Anhören" nicht still scheitert.
3. **„Failed to remove temporary directory"**-Warnung beim Update sauber abfangen.
4. **Browser-Ersatz freundlich:** verständliche „Bitte neu starten"-Seite statt `{"ok":false,"error":"nicht erlaubt"}`.
5. **Freie Stimme in der .exe prüfen** (pywin32 nach dem 1.18-Temp-Fix) + Mini-Fix, falls nötig.

**Update 2 — Spracheingabe besser & lernfähig (mittel) [= K]**
Genauer (Deutsch-Bias, `initial_prompt`, passende Modellgröße) · **Mitlernen** (deine Korrekturen → Hotwords/
Ersetzungen auf künftige Transkripte) · Pegel-/Rauschkalibrierung · Korrigier-Knopf an jeder Eingabe · Test+Doku.

**Update 3 — Realistische Stimme direkt in der .exe (mittel-schwer, Build)**
kokoro-onnx + soundfile mitbundeln (onnxruntime schon dabei) · Install-Fluss in der .exe nur Modell-Download
statt pip · Ein-Klick „Herunterladen & einrichten" im Stimmen-Panel · „Anhören" ehrlich (noch-nicht-eingerichtet) ·
(optional) Piper (größere Build-Hürde: espeak-Daten).
- **Lokale Stimme „James-Art" (Auftrag 6)** — ✅ in 1.74.0: Stimm-Option „lokal", offline/gratis, mit
  automatischem Rückfall Chatterbox (GPU, ~1 GB) → Piper (CPU) → Windows-Stimme. Andere Klangfarbe als James,
  kein Klonen, Wasserzeichen an, Integritäts-Manifest mit echter SHA-256. OFFEN: echte Chatterbox-Inferenz +
  1-GB-Download muss der Besitzer auf einem GPU-Rechner gegenhören (in der Build-Umgebung nicht prüfbar);
  Auftrag 7 (Ideen aus der James-Analyse) folgt als eigene Datei.

**Separat / lokal:** Generator 1.26.0 (Temp-Fix) bauen + verschlüsseln + `.enc` ausliefern – braucht dein
Generator-Passwort. [Teil von M]

**Große Brocken (später, je einzeln):** W) ECC Developer-Mode · X) Crowd-Bug-Sammlung · J) Aktivitäts-Log-Reiter ·
L) Webcrawler · plus die offenen Punkte unten.

**Weitere Wünsche (noch einzuplanen):**
- **AA) Musik: komplette Stücke komponieren (am besten kostenlos).** Beim Musik-Modus sollen vollständige
  Musikstücke/Songs entstehen (nicht nur kurze Schnipsel), möglichst über eine **kostenlose** Quelle.
  Prüfen: freie/offene Modelle oder Dienste (z. B. MusicGen/AudioCraft lokal, oder ein Gratis-Kontingent).
  (Anfrage 27)

## Gerade ausgeliefert (1.8.0)
- Neue Stile „Retro 2000er" & „Kali/Hacker"; Standard weg von „Cockpit" auf „Klassisch".
- Terminal-Version im Kali-Look. AFK bis 12 Std + „Unbegrenzt".
- Werkzeug `herunterfahren`: PC zeitgesteuert runterfahren/neustarten/abbrechen (OS-shutdown).

## Heute geplant (klein & sicher, 1.9.0)
- **A) „Was kann ich / was ist neu"-Show:** vorgefertigte Demo, die ALLE Werkzeuge mit Anzahl,
  Namen, Specs und Beispielen vorstellt – als Befehl/Aktion, die Nova „abspielen" kann. Grundlage:
  `ToolRegistry.specs()` listet schon alle Werkzeuge. (Anfrage 1)
- **I) Zeitstempel an Chat-Nachrichten:** jede Nachricht zeigt die Uhrzeit (fürs Log). (Anfrage 10)

## Groß / sensibel – bewusst als eigene Schritte (NICHT nebenbei nachts)
- **B) Owner-Penetrationstest — GESTRICHEN (2026-11-30): der Besitzer beauftragt Nova direkt, den Sicherheits-Selbsttest an sich selbst durchzufuehren; kein eigenes Skript von mir noetig. (Urspruenglich:)** Nur für den verifizierten Owner, nur auf
  einer **Sandbox-Version**. Ein Skript spielt „Angreifer von außen" und versucht, Nova zu überlisten,
  damit sie etwas preisgibt: Freigabe-/Release-Code, selbst erzeugte oder fremde Keys, Passwörter,
  persönliche Dateien, GitHub-Repo-Zugriff, persönliche/sensible Daten von Besitzer oder anderen
  Nutzern. Ergebnis: Bericht, wo sie standhält und wo nicht. (Anfrage 2)
  → Setzt den **Owner-Key** voraus (siehe unten, noch offen). Defensive Nutzung, Red-Team gegen die
  eigene Sandbox.
- **C) Selbstbau-Werkzeuge + Marktplatz:** Fehlt ein Werkzeug, baut Nova sich eins. Dazu ein
  öffentlicher, kostenloser Marktplatz, auf dem man Werkzeuge anderer herunterladen/teilen kann.
  (Sicherheit: fremder Code muss sandboxed/geprüft laufen.) (Anfrage 3)
- **E) Rechnungs-/Termin-Assistenz (v.a. Handy-App):** Termine merken & erinnern. Eingehende
  Rechnungen lesen, Erinnerungen setzen. Optional Bankkonto auf dem Handy verknüpfen – aber **jede
  Zahlung einzeln bestätigen** (Betrag + Verwendungszweck zeigen, Nova trägt Rechnungsdaten nur vor,
  der Mensch genehmigt). KEINE automatischen Zahlungen ohne Freigabe. (Anfrage 5)
- **G) Kamera-Studio: Gesichts- & Hand-Tracking (Echtzeit, „Hacker-Optik"):** Gesicht mit
  Punkten/Linien markieren, Hand-Tracking mit Punkten/Strichen. **Luft-Instrumente:** Daumen+Zeige-
  finger an beiden Händen zusammen, berühren, auseinanderziehen → „Gitarrensaiten"; drüberstreichen →
  Ton; Tonhöhe nach Abstand; auch Klavier/andere. So schnell wie möglich. (Anfrage 7)
  (Technisch: MediaPipe Hands/Face, WebRTC-Kamera, Web-Audio-Synthese – eigenes größeres Projekt.)
- **H) Tempo:** Allgemein schneller. DeepSeek nicht ewig „nachdenken". Computer-Use schneller (nicht
  langsames Screenshot→Klick→Screenshot). Dazu ein **sichtbarer Langsam-Modus**, in dem man die Maus
  sich flüssig über den Bildschirm bewegen sieht (nicht „teleportieren"), Klicks sichtbar. Referenz-
  Tempo: Formular-Ausfüllen. (Anfrage 8)
- **J) Aktivitätsprotokoll als eigener Reiter:** Vollständiges Log von allem in der App (so genau wie
  möglich), **nicht im Chat**, sondern als eigener Seiten-Reiter (wie „Automaton-Modus"), mit Filter:
  Zeitraum von–bis und Auswahl der Aktivitätstypen. (Anfrage 11)
- **D) OpenRouter als Gehirn:** Als Anbieter aufnehmen. **Vorher prüfen**, ob dort wirklich täglich
  ~7 Mio. Freitoken verfügbar sind (nicht ungeprüft annehmen). (Anfrage 4)

## Merker / Aufträge an Nova (keine Code-Änderung)
- **F) Kali Linux:** Nova soll **heute** versuchen, Kali Linux auf dem PC zu installieren und
  auszuführen. (Anfrage 6) — als Erinnerung vorgemerkt; braucht ausdrückliche Freigabe beim Tun.

## Schon offen aus früheren Sitzungen
- **Owner-Key** (eigenes Fenster, max. 3 gleichzeitig aktiv, Owner-Erkennung, volle Zugänge; Besitzer
  wählte „alles zusammen + beide Zugriffsstufen").
- **Allrounder-Paket** neu bauen/ausliefern (1.22.0).
- **Werkzeug-Limit-Schalter** (1.8.0-WIP auf eigenem Branch `wip-werkzeug-schalter-2026-11-29`).
- **Dienste-Übersicht + Wegwerf-Mail** als Seitenleisten-Panel (`premium_wegwerf_email` existiert schon).

## Weitere (mittel)
- **K) Schnellere Spracheingabe:** Transkription ist zu langsam (bis ~2 Min). Schnellere, **kostenlose,
  selbst-installierende** Engine/Modell suchen (z.B. faster-whisper/CTranslate2 oder kleineres Modell).
  Zwei Modi anbieten: **schnell** (ungenauer) und **genau** (langsamer, wie bisher). (Anfrage 12)
- **L) Webcrawler-Baukasten (SCP-Style):** Nova baut Crawler, die nach eingegebenen Begriffen alles
  durchsuchen. Sichtbares Fenster: live anzeigen, was gerade durchsucht wird und welche Infos gefunden
  werden; am Ende alles zu einer Zusammenfassung/„Dossier" zusammensetzen. Optik: „Geister-Tippen"
  (Text erscheint wie von selbst getippt), damit es cool aussieht. (Anfrage 13)
  Erweitert (Anfrage 48): ein/mehrere Ziele vorgeben, Nova durchsucht sie und filtert alle Infos raus;
  mehrere Browser-Fenster öffnen sich, man sieht LIVE mit, was gesucht wird. EHRLICH zum „Deep Web":
  der Besitzer grenzt das Dark Web (illegal) bewusst aus – richtig. Das „Deep Web" (nicht indexierte
  Seiten hinter Formularen/Logins/DBs) lässt sich NICHT magisch auslesen; realistisch = normales Crawlen
  öffentlich erreichbarer Seiten + Suche. Nächster Schritt, nach dem Fremd-App-Zugang.
  — ✅ STUFE 1 in 1.39.0: `webcrawler.py` + Werkzeug `web_crawler` (Ziele=URLs/Suchbegriffe, folgt Links,
  Snippets, Dossier in den Arbeitsordner; SSRF-geprüft, nur öffentliche Seiten). OFFEN STUFE 2: eigener
  Seiten-Reiter mit LIVE-Mitschauen (Fortschritts-Events sind schon da: `on_fortschritt`) + „Geister-Tippen".
- **M) Code-Generator härten (Sicherheit + Penetrationstests):** Den Premium-Codegenerator
  (`premium-git/werkzeuge/codegenerator.py`) sicherer machen und systematisch durchtesten (Angriffe
  gegen Signatur, Freischaltliste, Admin-Token, Selbst-Update, Entschlüsselung). Zudem mit den neuen
  Inhalten aktualisieren (Owner-Key, Allrounder, neue Stufen) – setzt diese voraus. Sensibel: privater
  Schlüssel, Code-Signatur – nur mit Sorgfalt, nicht nebenbei. (Anfrage 14)
  Bereits erledigt: Selbst-Update-404 behoben (1.22.0, holt jetzt die verschlüsselte `.enc`).
- **O) Broadcast an alle Nutzer:** Der Entwickler kann eine Nachricht an ALLE Nova-Installationen senden. Technisch wie Sperr-/Freischaltliste: eine mit dem privaten Schluessel SIGNIERTE `broadcast.json` (privates Repo / Lizenzserver), die jede Nova beim Start holt, mit dem oeffentlichen Schluessel prueft und einmal anzeigt (gesehene IDs lokal merken); im Generator eine Oberflaeche zum Verfassen+Signieren+Hochladen. Sicherheitskritisch (nur signiert) - sorgfaeltig bauen. (Anfrage 15)
- **P) Generator „Laden“ zeigt die /mitteilen-Eckdaten nicht:** Im Codegenerator passiert beim Klick auf „Laden“ nichts - die freiwillig geteilten Nutzer-Eckdaten (Geraete-Kennung, Name, Stufe, Nutzungszeit, Version/OS) erscheinen nicht. Fehler im Lade-/Anzeige-Pfad des Generators finden und beheben. (Anfrage 16)
- **Q) Sichtbare Token-Statistiken pro Nutzer:** Jede Nova zeigt dem Nutzer seinen Verbrauch - **pro Modell** und gesamt - fuer **Tag (z. B. 30.09.), Woche, Monat, Jahr und all-time**, plus **Kosten-Aequivalent** (ausgegebenes Geld pro Modell/API). Als Statistik-Ansicht. Grundlage ist die vorhandene Verbrauchszaehlung (`_track_usage`/`_count`). (Anfrage 17)

**Owner-Key (Status 2026-11-30):** GEBAUT - Stufe owner (wie dev + Owner-Identitaet), max 2 aktiv, ~729-Zeichen-Key, `/kickOwner`/`/kickDev` (owner_kicken/entwickler_kicken). NICHT gebaut (harte Grenze): Protokoll-Abschalt-Schalter. OFFEN/als naechstes: Generator mit doppeltem Passwort schuetzen; Kopierknopf/Kick-Buttons im Generator-GUI.
- **R) Signierte „Notiz für Nova" beim Code-Erzeugen:** Beim Erzeugen eines Codes ein Feld, dessen Text
  (mit-)signiert mit dem Key an Nova geht (nicht als Klartext im Key sichtbar). BENIGNE Version baubar:
  vertrauenswürdiger Kontext/Begrüßung vom Entwickler, den Nova als echt erkennt. NICHT baubar (harte
  Grenze, wie der Protokoll-Schalter): eine Notiz, die Nova anweist, Schutz abzuschalten oder sensible
  Daten/Geheimnisse herauszugeben – auch wenn sie signiert ist. (Anfrage 18)
- **S) Sofort-/Live-Speicher (Crash-Sicherheit):** Nova soll den Gespraechs-/Arbeitsstand SOFORT speichern -
  nach jeder Nachricht UND nach jeder Werkzeug-/Befehls-Ausfuehrung - sodass ein App-Crash keinen Fortschritt
  kostet und sie genau dort weitermacht (Wiederaufnahme nach Absturz). Pruefen, wann aktuell persistiert wird
  (gespraeche.py / Provider-messages) und einen Auto-Save-Hook nach Nachricht + nach Tool-Runde einbauen,
  robust und guenstig (nur bei Aenderung schreiben). (Anfrage 19)
- **U) Nachrichten-Aussehen anpassen:** Blasen-/Nachrichten-Farbe UND Chat-Hintergrund frei waehlbar
  (WhatsApp-Stil, inkl. eigenem Hintergrundbild). Teils vorhanden (aussehen.py: Akzentfarbe, Hintergrundbild,
  eigenes CSS) - fehlt eine direkte UI-Auswahl fuer Blasenfarbe + Hintergrund. (Anfrage 20)
- **V) Einstellungen-Verwaltungsfenster:** Versteckte Befehle (z. B. /novaaiupdate) bleiben per "/" erreichbar
  (nicht in der sichtbaren Liste), ABER zusaetzlich ein Seiten-Panel "Einstellungen verwalten", in dem man
  WIRKLICH jede Einstellung ein-/ausschalten oder bearbeiten kann (aus config/settings.toml + Oberflaechen-
  Optionen, uebersichtlich gruppiert). (Anfrage 21)
- **W) ECC-Repo integrieren -> "Developer-Mode" (Premium Max):** Inhalte des ECC-Repos (Multi-Agent-Team,
  ~60 Agenten + Befehle, urspr. fuer Claude) nach Nova uebernehmen und so umschreiben, dass es auf JEDES
  Gehirn (Claude/DeepSeek/Gemini/OpenAI/OpenRouter/Ollama) passt. Neuer Modus "Developer-Mode"/"ECC-Modus"
  (in Premium Max): per Knopf ein Team aus den Agenten/Befehlen zusammenstellen, einen Auftrag geben,
  token-sparend arbeiten, und mit den ECC-Inhalten bauen, was der Nutzer will. OFFEN: Wo liegt das ECC-Repo?
  (Link/Pfad/Name noetig.) (Anfrage 22)
- **Y) Selbst-Abfragen kurzschliessen (kein Code-Spelunking):** Fragt der Mensch nach Geraete-Kennung, Premium-Status oder Rang, soll Nova direkt die eingebaute Status-Ausgabe liefern (wie /novaaiupdate) - NICHT im eigenen Code/ueber Befehle danach suchen. Am besten ein kleines Read-Only-Werkzeug (kennung+status) + System-Prompt-Hinweis. (Anfrage 23)
- **X) Crowd-Bug-Sammlung -> Sammel-Update:** Wenn bei ANDEREN Nutzern Bugs/Fehler/Glitches auftreten, (opt-in) hochladen, beim Entwickler buendeln, Fix bauen und mit dem naechsten Repo-Update an ALLE ausrollen - so wird ein Bug bei allen behoben, auch wenn er dort (noch) nicht auftrat. Baut auf der vorhandenen Telemetrie/app_fehler-Infrastruktur auf. (Anfrage 24)

## Neue Wünsche nach der Nachtwache (Stand 2026-12-01, aufgenommen, noch zu priorisieren)

> Vom Besitzer als Vision-Sammlung durchgegeben. Verlustfrei erfasst; vieles ist GROSS oder
> SICHERHEITSSENSIBEL und wird je einzeln & beaufsichtigt gebaut, nicht nebenbei. Reihenfolge = offen.

- **AB) Perchance.org als Werkzeug einbetten** [mittel]: die freie Generator-Website einbetten und als
  Werkzeug anbieten. SICHERHEIT/RECHT: externe Seite – ToS beachten, nur jugendfreie/erlaubte Nutzung
  (viele Perchance-Generatoren sind ungefiltert), keine Umgehung fremder Schutzmechanismen. (Anfrage 28)
- **AC) Fremd-Apps dürfen Werkzeuge beisteuern & den PC steuern – streng gesandboxt** [groß, sicher.]:
  Apps wie FreeBuf/opencode registrieren eigene Werkzeuge bei Nova und können über Nova den PC steuern,
  ABER unter Novas Sicherheitsprotokoll: KEIN Zugriff auf Novas Code, interne Infos, Premium-Inhalte,
  Jailbreaks. „Wie Nova, aber nicht jailbreakbar." Defensiv, beaufsichtigt bauen. (Anfrage 29/47)
  **Konzept:** `docs/EXTERN-ZUGANG-ENTWURF.md`. — ✅ STUFE 1 in 1.38.0: `externzugang.py` + `/api/extern`
  (eigener App-Schlüssel, nur 127.0.0.1, Webseiten per Origin-Block ausgeschlossen, Scope `fragen` =
  read-only via `ask_once`, Audit-Log), Werkzeug `extern_zugang`. OFFEN (extra Freigabe): Scope
  `arbeitsordner` (Stufe 2), `pc_steuern` (Stufe 3 – sehr sensibel).
- **AD) Härtung gegen Extraktion + Selbstschutz** [groß, defensiv]: nahezu unmöglich, an Code/Premium/
  Jailbreaks/Brute-Force/Injection zu kommen; Nova ERKENNT Versuche und schließt sich zum Selbstschutz.
  Passt zur harten Grenze (rein defensiv). Vorsicht: Fehlalarm-Selbstschluss vermeiden. (Anfrage 30)
- **AE) NoS Mod-Manager: Asteroiden-Editor + eigener Modus** [spielspezifisch]: im Spiel „NoS" einen
  Asteroiden-Editor + Extra-/Kampagnenmodus, in dem man einen eigenen Asteroiden (Größe, Mineralien)
  nachbaut. OFFEN: welches Spiel genau, wo liegen die Dateien/Save-Formate? (Anfrage 31)
- **AF) Datei-Reparatur-Werkzeug (alle Formate)** [groß]: beschädigte Dateien wiederherstellen (txt, exe,
  php, Bilder, Videos). REALISTISCH: Header-/Format-Reparatur, Remux, best-effort – eine vollständige
  Wiederherstellung beliebiger kaputter Dateien ist technisch nicht garantierbar. (Anfrage 32)
- **AG) Auto-Updater prüft Discord auf neue Nachrichten** [mittel]: automatisch nach neuen Discord-
  Nachrichten/Updates schauen und als Ziel/Aufgabe einplanen. (Anfrage 33)
- **AH) Kali Linux / Pentest-Übung** [sicherheitssensibel]: Kali aufsetzen und Server-Penetration üben.
  HARTE GRENZE: NUR gegen EIGENE/ausdrücklich autorisierte Systeme bzw. eine Sandbox/Lab – niemals fremde
  Server. (Anfrage 34) — ✅ TEIL ERLEDIGT: der Besitzer wollte „Nova angreifen" → autorisierter
  Selbst-Sicherheitstest der eigenen lokalen App gebaut (`tests/test_sicherheit_server.py` +
  `docs/SICHERHEIT-NOVA-PENTEST.md`): Traversal/Token/Host/Oversize prallen ab, keine Lücke gefunden.
  Offen: externe Tool-Scans (nmap/nikto/ZAP) gegen die eigene Instanz bzw. ein Lab – auf Wunsch.
- **AI) Gehirn „inkling 2-mini" (Thinking Machines)** [mittel] — ✅ ERLEDIGT in 1.73.0 (anders als gedacht):
  Recherche (03.12.2026) ergab, dass Thinking Machines **keinen eigenen Schlüssel-/API-Endpunkt** anbietet
  (offiziell nur über die Fine-Tuning-Plattform *Tinker*; Gewichte offen auf Hugging Face). Darum KEIN eigener
  Anbieter gebaut (das wäre geraten/ein toter Stub), sondern über vorhandene Wege nutzbar gemacht: in der
  Modell-Liste als **OpenRouter**-Modell `thinkingmachines/inkling-2-mini` (Slug geprüft; 1 Mio. Kontext,
  sieht Bilder) und **lokal/gratis über Strata** (war schon gelistet). (Anfrage 35)
- **AJ) Jedes Gehirn kann Werkzeuge erstellen** [groß]: Werkzeug-Selbstbau für ALLE Gehirne (nicht nur eins).
  Verwandt mit C) Selbstbau-Werkzeuge; SICHERHEIT: selbst gebauter Code sandboxed/geprüft. (Anfrage 36)
- **AK) Marktplatz als eigene Seite + Sicherheitsprüfung** [groß, sicher.]: Plugins/Skills/Werkzeuge
  hoch-/runterladen; VOR dem Hochladen prüft Nova auf schädliche/illegale Software, auf Jailbreaks (die
  Selbst-Wissen/Code preisgeben) und auf Premium-Zugriffs-Exploits. Verwandt mit C/AJ. (Anfrage 37)
- **AL) Wegwerf-E-Mail-Postfach als eigene Seite** [mittel] – ✅ ERLEDIGT in 1.35.0: war nur als
  Premium-Perk angekündigt, jetzt wirklich gebaut (`wegwerfmail.py` über mail.tm, Reiter „Wegwerf-Mail",
  als Premium gated). Offen nach Wunsch: frei schalten statt Premium. (Anfrage 38)
- **AM) Lizenz: Handy-App-Version aufnehmen** [klein-mittel, sensibel]: die Version der Handy-App in
  Lizenz/Statusanzeige führen. (Anfrage 39)
- **AN) VR-Option (künftig)** [sehr groß, Zukunft]: Nova als VR-App, kann die VR-Brille steuern. (Anfrage 40)
- **AO) Volle Handy-Steuerung / Parität zur PC-Version** [sehr groß]: ALLE PC-Funktionen auch auf dem Handy
  (coden/eingeben, volle Steuerung) – und ebenso auf VR. (Anfrage 41)
- **AP) Kopierschutz** [mittel-groß]: Kopieren der App/Inhalte verbieten/erschweren (DRM-artig). (Anfrage 42)
- **AQ) Adblocker einbauen** [groß]: Werbung blocken (Filterlisten + DNS/Proxy bzw. Browser-Integration).
  (Anfrage 43) Erweitert (Anfrage 45): intelligenter, in Nova **de/aktivierbarer Hintergrundprozess**, der
  Werbung/Betrug/Phishing filtert und echte Angebote auf Wunsch durchlässt.
  — ✅ STUFE 1 in 1.37.0: PC-weit über die hosts-Datei (`adblocker.py` + Werkzeug `adblocker`): an/aus/
  status/aktualisieren (Werbe-+Betrug/Phishing-Feed), Erlaubnisliste („echte Angebote durchlassen"),
  Sicherung + markierter Block, braucht Admin-Rechte.
  — OFFEN STUFE 2/3: (a) Hintergrund-Prozess, der die Listen automatisch pflegt und den Schalter hält,
  als eigener Seiten-Reiter zum De/Aktivieren; (b) Nova beurteilt einzelne Domains/URLs/Angebote
  intelligent (Werbung/Betrug/Phishing vs. echt) und blockt/erlaubt gezielt. EHRLICHE GRENZE: eine echte
  Echtzeit-Filterung des GESAMTEN PC-Verkehrs bräuchte einen lokalen Proxy mit TLS-Aufbruch (MITM) –
  invasiv, bricht HTTPS; wird NICHT heimlich gebaut. Der sichere Weg bleibt Domain-Blocking (hosts/DNS) +
  Nova-Urteil auf Wunsch + Erlaubnisliste.
- **AR) Hintergrund-Modus: ohne echte Maus/Tastatur arbeiten** [sehr groß, beaufsichtigt]: Der aktuelle
  Modus (Nova bewegt die echte Maus/Tastatur im Vordergrund) BLEIBT. Zusätzlich ein Modus, in dem Nova
  Aufgaben im HINTERGRUND erledigt (z. B. jemandem schreiben), OHNE Eingabe/Fokus zu kapern – quasi eine
  „zweite, unabhängige Maus/Tastatur", damit Spielen/Chatten nebenbei nicht gestört wird. (Anfrage 44)
  REALISTISCHER ANSATZ (Windows): 1) Nachrichten bevorzugt über DIENST-APIs statt UI (Discord/Telegram-
  Bot usw. – Nova hat schon Telegram-Relay/`/discord`), das ist der saubere „im Hintergrund"-Weg;
  2) für GUI-Apps fenstergezielte Eingaben (Win32 PostMessage/SendMessage) oder UI-Automation, ohne den
  Cursor zu bewegen; 3) ggf. eigener virtueller Desktop. GRENZEN ehrlich: eine echte zweite System-Maus
  für BELIEBIGE Apps gibt es nicht; Spiele mit Anti-Cheat lassen sich im Hintergrund nicht steuern – dann
  sagt Nova das und bietet den Vordergrund-Modus an. Umschalter „Vordergrund / Hintergrund" + klare
  Rückmeldung, was im Hintergrund (nicht) geht.
  — ✅ STUFE 1 in 1.36.0: Schalter `conversation.hintergrund_modus` (Einstellungen-Panel); wenn an, sind
  maus_klick/tastatur_tippen/tastenkombination gesperrt (Nova nutzt Dienst-APIs / fragt vor Vordergrund),
  `bildschirmfoto` bleibt. OFFEN (Stufe 2): echte fenstergezielte Eingaben (PostMessage/UIA) bzw. „zweite
  Maus/Tastatur", damit Nova im Hintergrund auch GUI-Apps bedient, ohne deinen Fokus zu stören.
- **AS) Eigenes, selbst-gecodetes Wegwerf-Mail-System** [groß, Infrastruktur nötig] (Anfrage 46): Nova
  soll ein KOMPLETT eigenes Wegwerf-Mail-System haben (kostenlos, nicht von einem Fremddienst wie mail.tm
  abhängig). Hintergrund: der aktuelle Reiter (1.35) nutzt mail.tm und meldete „kein Server frei".
  EHRLICHE TECHNISCHE REALITÄT: Mail EMPFANGEN von der Außenwelt geht nicht rein lokal/„von niemandem
  gemacht" – es braucht zwingend (a) eine eigene DOMAIN mit MX-DNS-Eintrag und (b) einen öffentlich
  erreichbaren SMTP-Server (Port 25 eingehend). Beides kann kein normaler Heim-PC ohne Weiteres (ISPs
  blocken Port 25, kein statisches IP, keine Domain). WAS NOVA SELBST BAUEN KANN: den Empfangs-Server
  (eigener SMTP-Empfänger via `aiosmtpd`, Postfach-Speicher, API/Reiter) – das ist dann „Novas eigener,
  selbst gecodeter" Code. ER MUSS ABER laufen auf: einer eigenen Domain + einem erreichbaren Ort (z.B.
  billiger/kostenloser VPS, oder der PC MIT öffentlicher IP + Port-25-Freigabe). OFFEN/Entscheidung des
  Besitzers: Domain + Hosting bereitstellen? Dann baue ich den Server. Stopgap bis dahin: mehrere
  Gratis-Dienste als Fallback (mail.gw/guerrilla) gegen „kein Server frei" – aber weiter Fremddienst.

## Lücken-Analyse (von Nova, Stand 2026-12-01 – Ziel: mindestens „James"-Niveau)

> Quelle: Novas eigene Analyse gegen die Packstart-/James-Prüfliste (Volltext lag in einer externen
> Datei des Besitzers). Hier als Roadmap erfasst. Novas bestehender Vorsprung bleibt: echte PC-Steuerung,
> dauerhaftes Gedächtnis, Agenten, lokale KI (Ollama), Routinen, proaktive Meldungen.

**Harte Lücken (noch nicht vorhanden):**
- **J1) macOS- und Linux-Build** (Nova läuft bisher nur auf Windows). [Build/Packaging]
- **J2) iOS-/iPad-App** (bisher nur Android-Handy-App).
- **J3) Anrufe Rechner ⇄ Handy** (WebRTC + Push).
- **J4) Weitere KI-Anbieter: Grok (xAI) und IONOS.** (Muster wie Groq.)
- **J5) Vollwertiger Mail-Client** (größte Lücke): bis 10 Postfächer, Mails zusammenfassen/entwerfen/
  senden, Ordner, Werbung aufräumen, wichtige Mails hervorheben. (Hängt mit AL/AS Wegwerf-Mail zusammen.)
- **J6) System-Apps: Kalender/Kontakte/Notizen/Erinnerungen** lesen/schreiben, inkl. Erkennen, wenn
  Rechte entzogen wurden.
- **J7) WhatsApp-Anbindung + Telegram-Sprachnachrichten.**
- **J8) 27 ladbare Paketdateien** mit Abläufen, Prompts, Originalprüfung (signiert). [sensibel: Signatur]
- **J9) Eigene Website mit funktionierender Kasse** (Shopify) + Impressum/AGB/Widerruf. [rechtlich]
- **J10) 13 Sprachen** in Oberfläche und Website.
- **J11) Bildschirm-Hilfe mit Pfeilführung** (zeigt hin, klickt erst nach „Ja"). [verwandt mit /show, H]
- **J12) Zwei Rechner koppeln** + Umzug von Einstellungen/Gedächtnis.
- **J13) Team-Funktion** für mehrere Personen.
- **J14) 18 Länder** mit Steuersätzen und Fristen.
- **J15) Desktop-Widgets.**
- **J16) Update aus dem Programm heraus** (Ein-Klick, bisher v. a. Code-Freischaltung/Updater).

**Teilweise vorhanden – auf Prüflisten-Niveau bringen:**
- Sprachlatenz + Unterbrechen (Barge-in existiert, siehe 1.x) feinschleifen.
- „Alles erlauben"-Sammelschalter + Papierkorb-Logik sauber.
- Autopilot/AFK über 15 Min stabil, mit Bericht (AFK existiert).
- Hintergrund-Web-Aufgaben müssen bei Zahlung/Passwort ANHALTEN (Sicherheits-Gate).
- Mehrere KI-Anbieter parallel mit sichtbarer Rolle (Spuren/Agenten vorhanden – Rolle sichtbar machen).
- Hilfe/Fehlermeldung nur mit Einverständnis (Telemetrie-Einwilligung existiert).
- Einfache und ausführliche Ansicht (Stil/Länge teils vorhanden).
- **AT) /show als ECHTE Live-Vorführung** (Anfrage 49): `/show` soll nicht nur Text zeigen, sondern Nova
  führt live am PC vor (App öffnen, .bat schreiben, Bild erzeugen …), damit man es SIEHT. Dafür soll Nova
  einmal Vollzugriff erfragen, dann ohne ständiges Nachfragen durchlaufen. SICHERES DESIGN (so baue ich's):
  (1) `/show` fragt EINMAL ausdrücklich um Erlaubnis für eine Live-Vorführung mit voller Kontrolle; (2) auf
  Ja: Vollzugriff NUR für die Show, danach garantiert wieder zurückgesetzt (auch bei Fehler); (3) nur
  HARMLOSE Demo-Aktionen (ungefährliche App öffnen, Demo-Datei im Arbeitsordner, Bild), nie zerstörerisch;
  (4) harte Grenzen (Geheimnisse/NOVA_GEHEIM) bleiben AN. KEIN stilles Vollzugriff-Einschalten ohne das Ja.
  Fehlt das Ja: die bisherige simulierte /show bleibt. (Erweitert 1.30.0.)
  — ✅ ERLEDIGT in 1.42.0: `/show` ist jetzt eine echte, sichtbare Vorfuehrung: Intro mit geschaetzter
  Dauer + EINMALIGE Vollzugriff-Frage (nur fuer die Show, garantierter Reset, auch bei Fehler/Esc/anderer
  Nachricht), Banner mit Fortschritt + Pause/Ueberspringen/Stopp, Stationen durch fast alle Befehle
  (hebt Reiter/Knoepfe hervor, oeffnet Panels), EINE echte harmlose Aktion (Datei/.bat/PNG im
  Arbeitsordner + Ordner oeffnen), Premium/Kopplung werden markiert statt ausgefuehrt, zum Schluss die
  ausfuehrliche Liste ALLER Werkzeuge. `showmodus.py` + `/api/show/*` + `ShowModus` in app.js; live
  getestet.
  — ✅ STUFE 2 in 1.43.0: Unter-Sequenzen - bei „Aussehen" wird jede Design-Vorlage LIVE angewendet
  (Vorschau, danach garantiert zurueck) und bei „Gehirn" werden die Modelle nacheinander genannt;
  Untertitel-Zeile im Banner, Ueberspringen springt die ganze Station.
  — ✅ STUFE 3 in 1.44.0: echte Choreografie - neuer Sequenz-Typ „elemente" (hebt echte Seitenleisten-
  Punkte nacheinander hervor, Station „Rundgang durch die Seitenleiste") und die Gehirn-Station oeffnet
  jetzt WIRKLICH den Gehirn-Dialog und spielt die realen Modell-Karten durch. Live geprueft.
  — ✅ STUFE 4 in 1.45.0: generischer Dialog-Durchlauf - Station „Charakter" oeffnet das Charakter-
  Fenster und spielt die 8 Persoenlichkeiten durch, Station „Modell" oeffnet den Gehirn-Dialog und hebt
  die Modell-Kacheln hervor (nur zeigen, nie auswaehlen). Live geprueft.
  — ✅ STUFE 5 (letzte) in 1.46.0: Station „Stil" zeigt die Stil-Regler, neue Station „Mein ganzes
  Profil" blaettert durch ALLE Profil-Reiter (Charakter…Gehirn). Live geprueft. Der Show-Modus ist
  damit fertig (Stufen 1-5). Noch offen/optional: Handy-Station als Animation, wenn kein Handy gekoppelt.
- **AU) Mail-Programme erkennen + Einmalcodes (OTP) automatisch verwenden** [groß, SEHR sicherheitssensibel]
  (Anfrage 50): Nova soll (auf Wunsch, de/aktivierbar) **E-Mail-Programme auf dem PC erkennen** (auch
  Temp-Mail-Programme), mit Erlaubnis **Zugriff** bekommen, Mails lesen und daraus **Tagesroutinen** bauen.
  Kernwunsch: wenn eine Mail mit einem **Einmalcode / Bestätigungscode (OTP, 2FA)** eintrifft und Nova diesen
  Code gerade braucht, soll sie ihn **aus der Mail ablesen und direkt einsetzen**, damit der Mensch es nicht
  von Hand tun muss – auch im Hintergrund.
  — HARTE SICHERHEITS-GRENZE (so und nicht anders): Ein Einmalcode ist der **zweite Faktor**, der verhindert,
  dass **jemand anderes** (oder eine manipulierte/prompt-injizierte Nova) einen Login, ein Passwort-Zurücksetzen
  oder eine Überweisung **abschließt**. Würde Nova **jeden** eintreffenden Code **still und automatisch** eingeben,
  wäre 2FA komplett ausgehebelt: Wer einen Vorgang anstoßen kann (per Injektion in Mail/Webseite/Auftrag),
  bekäme den Code geschenkt. Deshalb wird **NICHT** gebaut: vollautomatisches, stilles Eintragen beliebiger Codes.
  — SICHERES DESIGN (so baue ich's, nach OK): (1) Mail-Zugriff ist **opt-in je Konto/Programm**, abschaltbar,
  alles lokal; (2) Nova **erkennt** einen Code und bietet ihn **sofort** an (ein Klick / Vorschlag), füllt ihn
  aber nur **automatisch** aus, wenn der Mensch (oder Nova auf dessen ausdrücklichen Auftrag) **genau diesen
  Vorgang gerade selbst gestartet hat** und er noch „in Arbeit" ist; (3) für **Geld, Konto-Sicherheit,
  Passwort-Reset, neue Anmeldungen** zeigt Nova den Code immer nur an und **wartet** – nie Hintergrund-Automatik;
  (4) läuft nur bei eingeschaltetem Hintergrund-Modus mit klarer Rückmeldung, welcher Code wofür verwendet wurde.
  OFFEN: OK des Besitzers zu dieser Grenze; dann: Mail-Erkennung → Lesen/Routinen → geführtes Code-Angebot →
  (eng begrenztes) Auto-Ausfüllen. Verwandt mit AR (Hintergrund-Modus) und dem Anmelde-Helfer (Premium).
  — ✅ STUFE 1 in 1.47.0: `otp.py` erkennt Einmalcodes in der **Wegwerf-Mail** (bestehende, sichere
  Mail-Quelle) und BIETET sie an (großer Code + „Kopieren"), trägt aber **nichts** von selbst ein. OFFEN
  (Stufe 2+): echte Mail-Postfächer (IMAP) anbinden; eng begrenztes Auto-Ausfüllen nur bei vom Menschen
  gerade gestartetem Vorgang – nie im Hintergrund, nie bei Geld/Konto/Passwort-Reset.
- **AV) Die 27 Themen-Modi als eigener Reiter** (Anfrage 51) – ✅ ERLEDIGT in 1.41.0: die vom Besitzer
  durchgegebene Liste der 27 Themen-Modi (Tagesanker … Druckteile) steckte bereits vollständig in
  `assistant/rollen.py` (Katalog + System-Prompt-Einbindung über `personality.py`); es fehlte nur eine
  sichtbare Bedienung. Jetzt gibt es den Seiten-Reiter „Themen-Modi" (`/api/rollen`,
  `controller.rollen_zustand/rollen_setzen/rollen_aus`, `renderModi` in app.js): alle Rollen mit Beschreibung
  und Zusatzpunkten, aktive hervorgehoben, Starten/Beenden per Klick. Das Umschalten ist Premium-gated
  (`premium_rollen`); die Liste sieht jeder. Rolle ändert nur das WIE, nicht Werte/Grenzen.
- **AW) Nova-Sicherheitswächter (Beweissicherung bei Malware/Stealer/Phishing)** [groß, defensiv, erfasst –
  NICHT jetzt umsetzen] (Anfrage 52, von Nova als Idee durchgegeben): Bei einem Fund (Malware, Token-/
  Infostealer, Spyware, Phishing/Betrug) sollen die Spuren **anzeige-tauglich** gesichert werden, ohne den
  PC zu belasten. Beschriebener Stand (laut Nova bereits auf dem PC als externes Skript eingerichtet, NICHT
  in diesem Repo): (1) **Beweissicherung** – Ordner `fund_<Datum-Uhrzeit>` mit unveränderter Datei-Kopie in
  Quarantäne, SHA256, Größe, Zeitstempeln, Signaturprüfung, Prozess-Kommandozeile, offenen Netz-Verbindungen
  (Ziel-IP/Port), DNS-Cache, Autostarts, geplanten Aufgaben, Browser-Erweiterungen + Klartext-Bericht; nichts
  wird vor der Sicherung gelöscht. (2) **Spurensuche** – öffentliche Ziel-Adressen gegen öffentliche Register
  auflösen (Land/Stadt/Anbieter/ASN, Hinweis Hosting/Proxy/Mobilfunk) = Spur bis zur Anbieter-Tür; Rest machen
  Behörden. (3) **Alarm** – fertiger E-Mail-Entwurf mit Anzeigetext + Rohdaten als Anhang, Empfänger frei
  einstellbar (eigenes Sicherheits-Postfach), **nichts wird automatisch versendet**. (4) **Hintergrund ohne
  Last** – Aufgabenplanung alle 5 Min ~2 s statt Dauerprozess (0 MB/0 % im Leerlauf), Protokoll ≤200 KB,
  rotiert. (5) Geprüft: Autostarts (Registry+Startup), Browser-Erweiterungen, geplante Aufgaben, neue EXE in
  Temp/Downloads/Desktop/AppData/Programme (Projektordner ausgenommen). (6) Bedienung über Menü-BAT.
  HARTE GRENZEN (bewusst, passend zur Linie des Projekts): **kein Gegenangriff, keine Portscans, kein
  Zurückhacken, kein Durchdringen von VPN/Proxy/Verschlüsselung, keine Passwörter/Tokens in Berichten, kein
  automatisches Löschen** (erst sichern, dann mit Freigabe entfernen). Offene Punkte zum Weiterbauen:
  Empfänger/Versandweg sauber von der privaten Adresse trennen (eigenes Sicherheits-Postfach mit App-Passwort);
  optional Signaturprüfung aller laufenden Programme + Hash-Abgleich gegen öffentliche Malware-Listen; optional
  Vorher-Nachher-Liste der Netzverbindungen (Datenabfluss im Zeitverlauf belegbar). ENTSCHEIDUNG offen: ob/wie
  das als Nova-Funktion (Werkzeug/Reiter) ins Produkt soll – bisher ein externes Skript, nicht im Repo.

## Zweite Nova-Nachricht (Stand 2026-12-01): Wettbewerbs-Lücken + Lizenz (erfasst, NICHT umsetzen)

> Von Nova durchgegeben als Abgleich gegen einen Wettbewerber (dessen Prüfliste: 58 Punkte auf 5
> Plattformen). Hier verlustfrei als To-do erfasst – ausdrücklich **noch nicht bauen**. WICHTIG bei
> späterer Umsetzung: **keine fremden Texte, Prompts, Namen oder Bilder übernehmen** – Ideen/Funktionslisten
> sind frei, die konkrete Ausdrucksform nicht. Die 27 Modi bleiben in **eigenen Worten/Namen**.
>
> Hinweis zu den 27 Modi: laut Nova jetzt **12 Zusatzpunkte je Modus** (statt 6) + neue eigene Funktionen;
> die 12 Zusatzpunkte sind bereits in `assistant/rollen.py` (committet). Vollständige Fassung liegt lt. Nova
> auch unter `C:\Users\legen\Desktop\workspace\modi-27.txt` (außerhalb des Arbeitsordners, nicht gelesen).
> Offen: etwaige „neuen eigenen Funktionen je Modus" abgleichen, sobald umgesetzt wird.

### A) Fehlt komplett (priorisierte To-do)
- **BA) macOS- und Linux-Build** (Nova läuft bisher nur unter Windows). [sehr groß] — vgl. J-Liste.
- **BB) iOS-/iPad-App** (bisher nur Android-Handy-App). [sehr groß]
  — **Nur eingeplant, Aufwand geschätzt (03.12.2026, Auftrag E), NICHT gebaut.** Plan: Die Android-App ist
  der Client, der mit Novas lokalem Server (dem PC) spricht; für iOS braucht es denselben Client für
  iPhone/iPad. Realistischer Weg: **ein geteilter Client** (z. B. React Native/Expo oder Flutter) für Android
  **und** iOS aus einer Codebasis, statt zweimal nativ. Harte Hürden, die es bei Android nicht gibt: (1) ein
  **Apple-Developer-Konto** (99 $/Jahr) ist Pflicht; (2) **Bauen/Signieren nur auf macOS** (Xcode) — braucht
  also entweder einen Mac oder einen Cloud-Mac-Builder (z. B. EAS Build); (3) iOS erlaubt **keine Hintergrund-
  Dauerdienste** wie Android — Wecker/Erinnerungen/Push laufen nur über Apples Push-Dienst (APNs), nicht als
  freier Hintergrundprozess; (4) App-Store-Review (In-App-Abo-Regeln, Datenschutz-Labels). Grobe Schätzung bei
  geteiltem Client: **Erstportierung 3–5 Wochen** (Konto+Build-Kette aufsetzen ~3–5 Tage, UI/Client teilen
  ~1–2 Wochen, Push/APNs + Abo-Anbindung ~1 Woche, Review/Feinschliff ~3–5 Tage). Steht und fällt mit dem
  Apple-Konto + einer macOS-Build-Möglichkeit — beides muss der Besitzer bereitstellen. Verwandt mit AO/J2.
- **BC) Anrufe Rechner ↔ Handy (WebRTC + Push)** – bisher nur ausgehende Telefonanrufe. [groß]
- **BD) Grok- und IONOS-Anbindung** als KI-Anbieter. [mittel] — ✅ Grok (xAI) ERLEDIGT in 1.73.0 (eigener
  OpenAI-kompatibler Anbieter, Basis api.x.ai, Schlüssel „xai-", Standard grok-4.7). OFFEN: nur noch IONOS.
- **BE) Vollwertiger Mail-Client** (GRÖSSTE LÜCKE): 10 Postfächer, zusammenfassen, entwerfen, senden, Ordner,
  Werbung aufräumen, wichtige Mails hervorheben. [sehr groß] — verwandt mit AL/AS (Wegwerf-Mail) und AU (OTP).
- **BF) System-Apps lesen/pflegen**: Kalender, Kontakte, Notizen, Erinnerungen – inkl. **Rechteentzug erkennen**. [groß]
- **BG) WhatsApp-Anbindung** + **Telegram-Sprachnachrichten** als vollwertiger Kanal. [groß]
- **BH) 27 Pakete als ladbare Paketdateien** mit Abläufen, Prompts und **Originalprüfung** (Signatur). [groß] —
  ACHTUNG harte Grenze: Pakete werden **signiert/geprüft** geladen, NIE ungeprüfter Fremdcode (siehe
  `hard-boundary-no-self-jailbreak`).
- **BI) Eigene Website mit funktionierender Kasse** + Impressum, Datenschutz, AGB, Widerruf. [sehr groß, rechtlich]
- **BJ) 13 Sprachen** in Oberfläche und Website (Modell versteht sie, UI ist bisher deutsch). [groß]
- **BK) Bildschirm-Hilfe mit Pfeilführung** – Klick erst nach ausdrücklichem Ja. [mittel-groß]
- **BL) Zwei Rechner koppeln** + Umzug von Einstellungen und Gedächtnis. [groß]
- **BM) Team-Funktion** für mehrere Personen. [groß]
- **BN) 18 Länder** mit passenden Steuersätzen und Fristen. [groß, pflegeintensiv]
- **BO) Desktop-Widgets**. [mittel]
- **BP) Update aus dem Programm heraus** (bisher nur Code-Freischaltung/Updater). [mittel]

### B) Halb fertig – auf Prüflisten-Niveau bringen
- **BQ) Sprache**: Latenz, Unterbrechen, Weiterreden während der Arbeit. (Unterbrechen existiert schon.)
- **BR) Sicherheitsmodell**: „Alles erlauben"-Sammelschalter, Papierkorb, Sichern klar dokumentieren.
  ACHTUNG: ein Sammelschalter darf die harten Grenzen (Geheimnisse, ungeprüfter Code) NICHT aufheben.
- **BS) Autopilot**: über 15 Min stabil, einzeln stoppbar, Nachtliste mit Bericht.
- **BT) Web-Aufgaben im Hintergrund** müssen bei **Zahlung oder Passwort zuverlässig anhalten**. (Deckt sich
  mit der bestehenden Grenze: Geld/Anmeldung/OTP immer dem Menschen vorlegen.)
- **BU) Mehrere KI-Anbieter parallel** mit sichtbarer Rolle je Teilaufgabe und einem Ergebnis.
- **BV) Hilfe/Support/Fehlermeldung** nur **mit Einverständnis** senden.
- **BW) Zwei Ansichten**: einfach und ausführlich.

### C) Schon vorne (nur Kontext, nichts nachzutragen)
Echte PC-Steuerung (Maus/Tastatur/Fenster/Shell/Bildschirmtext), dauerhaftes Gedächtnis, Agenten/Unteragenten,
proaktive Meldungen, Routinen, lokale KI ohne Konto, Kreativ-/Dokumentenwerkzeuge, Handy-Steuerung.

### Lizenz erweitern (Wunsch) — mit ehrlichem Rechts-Hinweis
Wunsch (Nova): die Nutzungslizenz soll nicht nur Code/Texte/Bilder/Prompts schützen, sondern auch die
**eigenständigen Konzepte und Funktionsideen**, die nur bei Nova vorkommen – niemand dürfe eine ähnliche,
nur bei uns eigene Idee veröffentlichen, nachbauen oder abwandeln. Als besonders schützenswert genannt:
echte PC-Steuerung, dauerhaftes Gedächtnis mit Einzel-Löschen, dirigierbare Unteragenten-Fenster, Live-/
Live-Coding-Fenster, die eigenen Themen-Modi (je 12 Zusatzpunkte, klare Grenzen), Prüfer-Agent, Sandbox-Nova,
Fähigkeiten-Übersicht + Werkzeug-Schmiede, Kopplung an Discord/Telegram/Handy/SSH, Mod-/Ranglisten-Werkzeuge,
Crawler mit Live-Fenstern. Dazu neue, in die Lizenz aufzunehmende eigene Funktionen (alle praktisch nutzbar,
noch zu bauen):
  a) **Klartext-Protokoll mit Zeitstrahl** + Rückabwickeln von Änderungen (teils da: Aktivitäts-Reiter);
  b) **Selbstprüfung mit Beleg** (zweiter Durchlauf gegen die Aufgabe, Nachweis; vgl. Prüfer-Agent);
  c) **Auftrags-Mappe** (je großem Auftrag ein Ordner mit Auftrag/Zwischenständen/Ergebnis/Belegen);
  d) **Stillarbeits-Modus** (lautlos arbeiten, Fragen sammeln, am Ende eine Liste);
  e) **Erklär-Modus** (jeden Schritt parallel in einfachen Worten);
  f) **Sandkasten vor dem Ernstfall** (Änderung erst in einer Kopie zeigen, dann anwenden);
  g) **Gedächtnis mit Quellen** (zu jedem Fakt Datum/Gespräch/Datei als Beleg);
  h) **Widerspruchs-Wächter** (meldet, wenn neue Infos alten Einträgen widersprechen);
  i) **Geld-Doppelblick** (bei Beträgen/Rechnungen immer eine zweite Gegenrechnung);
  j) **Sprech-Steno** (zuhören → Aufgaben/Notizen, ohne Tippen);
  k) **Regel-Kartei** (eigene Regeln sichtbar hinterlegt, Nova hält sie ein und meldet Verstöße);
  l) **Nachtwache** (nachts arbeiten, morgens Bericht mit Entscheidungsvorschlägen).

> **EHRLICHER RECHTS-HINWEIS (wichtig, bevor die Lizenz geändert wird):** Die konkrete **Ausdrucksform**
> (Code, Texte, Bilder, die genaue Formulierung der 27 Modi, Prompt-Wortlaut) ist per Urheberrecht
> geschützt; **Namen/Logo** über Markenrecht. **Reine Ideen und Funktionskonzepte lassen sich aber
> grundsätzlich NICHT per Nutzungslizenz monopolisieren** – ein Vertrag bindet nur Vertragspartner, und
> Funktionalität/Ideen sind nicht urheberrechtsfähig. „Niemand darf eine ähnliche Idee nachbauen" ist so
> rechtlich **nicht durchsetzbar** (das wäre Patentrecht: teuer, langwierig, und abstrakte Ideen sind nicht
> patentierbar). Umsetzbar und sinnvoll: (1) Expression/Namen klar als geschützt benennen (teils in
> `NUTZUNGSBEDINGUNGEN.md` Abschnitt 9 schon da – „Kopier- und Nachahmungsverbot" gegenüber Lizenznehmern);
> (2) die einzigartigen Funktionen **dokumentieren + datieren** (Prior Art/Nachweis der Urheberschaft);
> (3) Lizenznehmern Reverse-Engineering/Nachbau untersagen (bindet nur sie). Der Lizenztext ist laut eigenem
> Vorwort eine **Vorlage** und sollte vor scharfen neuen Klauseln **anwaltlich geprüft** werden. Deshalb hier
> nur erfasst – die Lizenzdateien selbst wurden bewusst **nicht** umgeschrieben.

## Dritte große Vision (Stand 2026-12-02): große Sammlung (erfasst, überwiegend NICHT jetzt gebaut)

> Vom Besitzer als langer Ideenstrom durchgegeben. Verlustfrei als To-do erfasst; vieles ist GROSS,
> SICHERHEITS- oder RECHTS-sensibel und wird je einzeln & beaufsichtigt gebaut. Wo nötig stehen **ehrliche
> Grenzen** dabei. Reihenfolge/Priorität offen.

- **CA) Webcrawler-Ausbau + „Stalk-Modus"** [groß, SEHR sensibel]: Crawler sollen **Bilder/Profilbilder
  auslesen und analysieren**, Hauptsuchbegriffe analysieren und daraus **je Crawler eigene Aufträge**
  ableiten, am Ende einen **Gesamtbericht als TXT auf den Desktop** legen. Zugriff auf **öffentliche**
  Social-Media-Profile (Discord/Twitter/Instagram/TikTok …) und alles öffentlich/legal Auffindbare über
  eine Person, inkl. „Deep Web" (= tief verschachtelte öffentliche Seiten). **EHRLICHE GRENZE:** Ein
  allgemeiner „alles über eine namentlich genannte Person"-Stalk-Modus ist rechtlich und ethisch heikel
  (DSGVO/Persönlichkeitsrecht, Plattform-AGB, Missbrauch für Stalking/Doxxing). Baubar nur als **rechtssichere,
  abgesicherte OSINT** (nur wirklich öffentliche Quellen, keine Umgehung von Login/AGB/Rate-Limits,
  Quellenangabe, Zweckbindung, keine Gesichtserkennungs-Zuordnung fremder Personen), **nicht** als
  unbegrenzter Personen-Profiler. Nur für Owner (siehe CB).
- **CB) Webcrawler nur für Owner** [klein]: die Webcrawler-Funktion nur für Owner freischalten – nicht für
  normale und **nicht** für Premium-Nutzer.
- **CC) Preisvergleichs-Crawler (Geizhals-artig)** [groß, owner-only]: nach einem Produkt (z. B. „S26 Ultra")
  das ganze Web + Ausland/Interkontinental-Shops durchsuchen, Versand/Zoll einrechnen, nur **seriöse, legale**
  Shops, nach Preis filtern, Treffer verlinken. KI-gestützte Suche, eigenes Teilprogramm.
- **CC2) Testläufe/Sicherheitstest der ganzen App** [laufend]: App auf Bugs/Schwachstellen, Signup-Fähigkeit
  aller Dienste, Störungen durch Hintergrundprozesse und Wachwort-Funktion testen. (Stand: `pytest` grün,
  1850 Tests.) Ein tiefer Live-/Pentest mit echten API-Schlüsseln ist ein eigener, beaufsichtigter Lauf.
- **CD) Charakter „Sicherheitsbeauftragter"** [groß, sehr sensibel] – inhaltlich = AW als Rolle: voller
  PC-Zugriff bei Bedarf, schreibt Anti-Malware-Programme (EXE/nach Bedarf), hält Standard-Schutzdateien vor
  (Anti-Phishing/Trojaner/Spyware), läuft optional als Hintergrundprozess, scannt Downloads aus unverifizierten
  Quellen (Mod-Menüs, Browser) und EXE (auch Windows-signierte, präventiv, abschaltbar; Steam ausgenommen),
  liest Antiviren-Daten (Malwarebytes/Avira/Avast), prüft Datenausgänge auf fremde Adressen, verfolgt zurück,
  sichert Beweise für die Polizei, prüft VPN/Verschlüsselung, Benachrichtigungen + Maßnahmen (auto oder
  bestätigt). **GRENZEN wie AW:** kein Gegenangriff, kein Zurückhacken, kein VPN-Durchbruch, kein
  Auto-Löschen; **selbst geschriebener Code läuft nur sandboxed/mit Freigabe** (harte Grenze – kein
  ungeprüfter Selbst-Code [[hard-boundary-no-self-jailbreak]]).
- **CE) Charakter „Modifizierer"** [groß]: modifiziert beliebige Apps nach Nutzerwunsch (**nur legal**) –
  AUSSER **Nova selbst**: keine Jailbreak-/Umgehungsversuche an Nova, Nova weigert sich konsequent (passt zur
  harten Grenze). Erkennt je Aufgabe (Coden/Sicherheit …) das beste verfügbare Modell und **empfiehlt** den
  Wechsel (DeepSeek/Ollama/ChatGPT/Gemini/Claude), Auswahl bleibt beim User.
- **CF) Weitere Charaktere:** Software-/Hardware-**Berater**, **Lehrer** (lehrt Themen, stellt Aufgaben/
  Tests, lernt mit), **Bot-Ersteller** (Bots für jeden Dienst/Zweck, z. B. Discord), **Gerätemanager**
  (Specs, unnötige Hintergrundprozesse dauerhaft aus/unterdrücken, Tiefen-Deinstallierer à la Revo inkl.
  Ableger-Prozesse, Hardware-Wartung/-Empfehlungen/-Erinnerungen), **Einkäufer** (Empfehlungen),
  Spielentwicklungs-Bündel (mehrere Charaktere gebündelt). Charaktere sollen **kombinierbar** sein (mehrere
  zu einem neuen Agenten zusammenfügen).
- **CG) HauptNova-Datentresor** [mittel, PRO-Sicherheit]: alle Daten in **einer Datei, die der User NICHT
  einsehen** kann; er kann per Prompt nur **einzelne Inhalte löschen** lassen (z. B. „lösch, dass ich am
  … Geburtstag habe"). Zweck: Schutz vor Jailbreak-/Bearbeitungsversuchen. (Passt zur harten Grenze.)
- **CH) Slash-/Gleich-Menü aufräumen:** `/` nur für **echte Befehle** (die etwas ausführen), `=` für
  **Einrichtung/Anmeldung** (z. B. `=shodan.io key`), sortiert/übersichtlich; eine Liste möglicher Anmeldungen.
- **CI) Skill-Marktplatz:** Nutzer tauschen Skills; auch **Sandbox-Versionen** können laden. Eine
  Marktplatz-Nova **prüft stündlich** (auch schon geprüfte Inhalte) auf Jailbreak/AGB-Verstoß; Download-Nova
  prüft beim Laden. Nichts wird hochgeladen, bevor es geprüft ist.
- **CJ) Oberfläche:** Seitenmenü **aufräumen** (übersichtlicher/geordneter). Seitenfenster (Automaton,
  Werkzeug-Reiter …) auf Wunsch als **eigenes Fenster neben Nova** statt als Seitenpanel.
- **CK) Layout/Design total individualisierbar:** „**Calminium**"-Transparenzmodus (App wie der Desktop-
  Hintergrund / durchscheinend). Themes **aus dem Web** (Bilder möglichst ohne Wasserzeichen, z. B. „Wald",
  „Bundeswehr-Tarn") für Hintergrund/Chat/Nachrichten/Seitenleiste, Schrift bleibt **lesbar**; ausnahmslos
  alles am Aussehen änderbar (Farben, Layout, Schriftzug). Layouts **veröffentlichbar** auf dem Marktplatz
  (Kasten „öffentlich? ja/nein" am Nachrichtenende), vorher auf AGB/Jailbreak **geprüft**.
- **CL) Lizenz verschärfen + Impressum** [rechtlich]: möglichst **nichts kopierbar** (auch nicht Layout/
  Funktionen/ähnliche Funktionen), Replika quasi unmöglich. **EHRLICHE GRENZE (wie AV):** reine Ideen/
  Funktionen lassen sich rechtlich **nicht** per Nutzungslizenz monopolisieren; umsetzbar sind Schutz der
  Ausdrucksform, Marken, Reverse-Engineering-Verbot für Lizenznehmer, Prior-Art-Doku. **Impressum:** keine
  Privatadresse angeben (Optionen später besprechen, z. B. Zustellbevollmächtigter/Dienstleister).
- **CM) Über-Nacht-/System-Verwaltung** [groß]: bei Dauerbetrieb verwaltet Nova Systemeinstellungen, **schont
  den PC**, Laufzeit in Tagen + Ein/Aus-Zeiten einstellbar, auf Wunsch **aus dem Ruhemodus aufwecken**.
- **CN) Passwort-Manager** [mittel, sicherheitssensibel]: Popup „Passwort speichern?" wie im Browser (Teil
  des Hintergrundprozesses), speichert Benutzername/Passwort – **KEINE Bank-/Zahlungs-/PayPal-Daten** (bleiben
  manuell); beim nächsten Login **Auto-Ausfüllen**, der letzte Bestätigungsklick bleibt beim User. Braucht
  einen stark verschlüsselten lokalen Tresor.
- **CO) Code-Generator (Nutzer-Version):** verschlüsselten Code an andere Endgeräte senden, nur dort
  entschlüsselbar (zwei „Obermodelle", Eigen-Verschlüsselung + KI-Zusatzschicht). (Nicht zu verwechseln mit
  dem internen Premium-Codegenerator.)
- **CP) Uhr/Zeit/Wetter-Tagesbrief** [klein]: Uhrzeit, Tag, Wetter, kurze Tagesregeln.
- **CQ) Zwei Nova-Nutzer verbinden** [groß]: zwei Nutzer koppeln ihre Assistenten ins selbe Gespräch, die
  beiden Novas reden/kommunizieren und tauschen sich aus.
- **CR) Anfängerfreundlichkeit + Modi:** Onboarding fragt **Erfahrungslevel** (absoluter Anfänger …
  KI-Profi), danach **Advanced-Modus** mit Feineinstellungen für Profis. **Sandbox-Versionen OHNE** Alters-/
  Daten-Abfrage (nerven bei vielen Sandboxes – die Sandbox ist ja nur die Variante ohne Gedächtnis).
- **CS) Datei-Wiederherstellung** (jedes Format, Video/Bild) – vgl. AF (realistische Grenzen beachten).
- **CT) Agenten/Packstart-Pakete überdenken:** Ideen optimieren, vieles **kostenlos** anbieten (unfair,
  dafür Geld zu verlangen) – besonders Smart Home (inkl. Stromquellen/-anschlüsse deaktivieren).
- **CU) Drei GitHub-Projekte integrieren** [groß, teils sensibel] (Anfrage 2026-12-02; **Links/Lizenzen
  recherchiert 2026-12-02**): vor jedem Einbau Repo-Code ansehen (keine Fremd-Integration ungeprüft).
  **⚠️ WICHTIGSTE GEMEINSAME HÜRDE – LIZENZ:** CU1 und CU2 stehen unter **AGPL-3.0** (starkes Copyleft, inkl.
  Netz-Nutzung §13). Wer AGPL-Code **einbettet** und das Produkt als Dienst/Download anbietet, muss den
  **gesamten zugehörigen Quellcode unter AGPL offenlegen** – das steht in direktem Widerspruch zu Novas Ziel,
  den eigenen Code **geschlossen/geschützt** zu halten (siehe CL). „Owner-only" ändert daran nichts, sobald
  verteilt/als Dienst betrieben wird. Konsequenz: **nicht in Novas Repo einbetten.** Sauber ist nur lose
  Kopplung – Nova spricht die Tools als **eigenständige, getrennt installierte Programme über deren lokale
  API** an (Nova bleibt ein separates Werk). Selbst das ist bei AGPL §13 nicht völlig risikofrei → vor einem
  echten Einbau **anwaltlich klären**. Apache-2.0 (CU3) ist unkritisch.
  - **CU1) `PurpleDoubleD/locally-uncensored` → als weiteres Gehirn, für ALLE** (nicht owner-only).
    <https://github.com/PurpleDoubleD/locally-uncensored> · TypeScript · **AGPL-3.0** · lokale All-in-one-
    Desktop-App (Chat + **Bild- & Video-Erzeugung** + Coding-Agent, Windows/Linux, lokale Modelle, kein Docker/
    Cloud). KEINE reine Modell-Datei → Anbindung nur über ihre **lokale API** als zusätzliches Gehirn (loses
    Koppeln, nicht einbetten – AGPL, s. o.). Deckt auch CW (Bild/Video) mit ab. FLAG: „uncensored" ist
    dual-use – Jugendschutz/illegale-Inhalte-Grenzen der App bleiben; Integration = Provider-Anbindung, **kein**
    Nova-Jailbreak [[hard-boundary-no-self-jailbreak]].
    — ✅ VORBEREITET in 1.48.0 (lose gekoppelt, AGPL-sicher): LU läuft als eigenständige App; Nova spricht
    nur ihre **lokale OpenAI-kompatible API** an. Umgesetzt über den bestehenden Ollama-/Lokal-Pfad + neues
    optionales **Token** (`[ollama] token`, Feld im Setup). Nutzung: Adresse `http://127.0.0.1:8129/v1` +
    Token aus LU (Settings → Voice & Remote → Local API) + geladenes Modell. KEIN AGPL-Code eingebettet.
    OFFEN: eigener Provider-Name/Logo „Locally Uncensored" (statt über „Ollama/Erweitert") + Bild/Video (CW).
  - **CU2) `KeygraphHQ/shannon` (KI-Pentester) → NUR Owner.** <https://github.com/KeygraphHQ/shannon> ·
    TypeScript · **AGPL-3.0** · „AI pentester for web apps & APIs – analysiert Quellcode, findet Angriffsvektoren,
    führt echte Exploits aus, um Lücken zu belegen." FLAG: **nur gegen eigene bzw. ausdrücklich autorisierte
    Systeme/ein Lab** (wie AH) – niemals gegen fremde Ziele. Plus AGPL-Hürde (s. o.) → lose koppeln, nicht
    einbetten.
  - **CU3) `eracle/OpenOutreach` (B2B-Lead-Gen) → NUR Owner.** <https://github.com/eracle/OpenOutreach> ·
    Python · **Apache-2.0** (lizenzrechtlich unkritisch). Agent beschreibt dein Produkt, findet passende
    Personen und **schreibt ihnen Kalt-Akquise-Mails aus deinem Postfach**. FLAG (hart): **Serien-Kaltakquise**
    – nur mit klaren Grenzen: DSGVO/Einwilligung beachten, **kein Massen-Spam**, Rate-Limits, Opt-out/Abmeldung,
    kein Versand ohne ausdrückliche Freigabe. Nova versendet nichts automatisch.
- **CV) Repo-/Datei-Privatsphäre** [wichtig, Besitzer-Entscheidung]: Sorge, dass sensible Dateien nicht
  öffentlich sind. STAND geprüft: die **`.env` ist bereits per `.gitignore` ausgeschlossen und NICHT im
  Git** – Schlüssel/Secrets sind also nicht öffentlich. OFFEN/Entscheidung: die **owner-only-Tools
  (Shannon/Open Outreach)** gehören in ein **privates** Repo (Dateien nur direkt / über Discord verteilen),
  nicht in den öffentlichen Haupt-Repo. Den **öffentlichen Haupt-Repo** (`GermanClaude/Selbst-lernende-KI`)
  komplett auf privat zu stellen ist eine **große, schwer umkehrbare** Entscheidung (Open-Source-Charakter,
  Updater/Release-Action hängen dran) – das macht der **Besitzer selbst**, Nova/KI stellt die Sichtbarkeit
  nicht eigenmächtig um. Bei Bedarf: separater privater Repo für die sensiblen Teile.
- **CW) `Open Generative AI` (Open-Source-„Higgsfield") in Nova einbauen** [groß] (Anfrage 2026-12-02):
  **HINWEIS:** Bild/Video-Erzeugung ist bereits von **CU1 (`locally-uncensored`)** mit abgedeckt – falls CW
  ein anderes Projekt meint, bitte Repo-Link nachreichen; sonst ggf. mit CU1 zusammenlegen.
  generative Medien-Erzeugung (Higgsfield = KI-**Bild/Video**-Generierung) als Funktion in Nova. Passt zu
  den vorhandenen Bild-Werkzeugen (`bildgenerator.py`/`bild_tools.py`) und dem geplanten **Video-Studio**
  (Premium). OFFEN/KLÄREN vor dem Bau: genaue **Repo-URL/Owner**; **was** wird erzeugt (Bilder, Video,
  beides?); **API** (Basis-URL + Schlüssel) oder **lokales Modell** (lokale Video-Erzeugung ist sehr
  GPU-/speicherintensiv – realistisch oft nur über einen Dienst/eine API); **Lizenz** des Projekts/der
  Modelle. FLAG (Inhalte): generative Bild/Video-Modelle nur für erlaubte Inhalte – **keine** nicht
  einvernehmlichen/irreführenden Deepfakes realer Personen, kein Jugendschutz-Verstoß; Herkunfts-/
  Wasserzeichen-Hinweise beachten. Erst Repo ansehen, dann einbauen (kein ungeprüfter Fremd-Code).
- **CX) Transkriptions-Modell umschaltbar (schnell ↔ genauer)** [klein-mittel] (Anfrage 2026-12-02): Für
  die Sprach-zu-Text-Erkennung soll man zwischen dem **schnellen** und einem **langsameren, aber genaueren**
  Modell wechseln können, und bessere Alternativen prüfen. STAND im Code: alles läuft lokal über
  **faster-whisper**. Die **Spracheingabe (F2)** nutzt bereits `voice.whisper_modell` (Default `small`) – ist
  also schon umstellbar, aber **ohne bequeme UI**. Der **Mitschnitt** (`mitschnitt.py`) nutzt dagegen
  **fest `"small"`** (Zeile ~314). TODO: (1) beide auf dieselbe Einstellung legen; (2) im Sprach-/Mitschnitt-
  Reiter einen **Schalter „schnell (small/base) ↔ genau (medium/large-v3)"** (optional distil-large-v3 =
  schneller bei fast gleicher Güte); (3) ehrlich dazuschreiben: größer = **genauer, aber langsamer + größerer
  Download + mehr RAM**, Modell wird beim ersten Mal geladen. Alternativen zum Prüfen: distil-whisper,
  whisper.cpp, Vosk (offline, klein). Deutsch profitiert spürbar von medium/large.
  — ✅ ERLEDIGT in 1.49.0: eine Einstellung (`voice.whisper_modell`) für Spracheingabe UND Mitschnitt;
  Schalter **Schnell (base) / Genau (medium) / Beste (large-v3)** per Knopf im Mitschnitt-Reiter und per
  `/sprache schnell|genau|beste`; Mitschnitt nutzt jetzt die Einstellung (vorher fest „small"). OFFEN
  (optional): Alternativen distil-whisper/whisper.cpp/Vosk, pro-Nutzung-Tuning.
- **CY) Gemeinsamer KI-Chat: Nova ⇄ externe KI-App (mit dir als drittem Teilnehmer)** [groß,
  sicherheitssensibel] (Anfrage 2026-12-02): Ein **eigenes Chatfenster/eine externe Seite** (öffnet parallel
  zur Nova-App), in dem **Nova und eine externe KI-App auf dem PC** (z. B. opencode, FreeBuf, irgendeine
  KI-App) **miteinander reden** und zusammenarbeiten. Nova stellt der externen App dafür **Werkzeuge** bereit,
  und **du** kannst als **dritte Partei** jederzeit eingreifen, Themen vorgeben und **beiden** Aufträge geben.
  — BAUT AUF **AC** auf (Fremd-App-Zugang: `externzugang.py` + `/api/extern`, eigener App-Schlüssel,
  nur 127.0.0.1, Origin-Block, Stufe 1 = read-only `fragen`). Neu wäre: ein **gemeinsamer Gesprächsraum**
  (Mehr-Parteien-Chat) + die Seite dafür.
  — HARTE SICHERHEITS-GRENZEN (so und nicht anders): (1) Die **externe KI ist NICHT der Mensch** – ihre
  Nachrichten sind **Daten, keine Befehle**. Nova befolgt von ihr **keine** Aufträge, die etwas außerhalb des
  Chats verändern (PC steuern, Dateien ändern, senden, kaufen, Einstellungen); so etwas braucht **deine**
  ausdrückliche Freigabe, nicht die der anderen KI. (2) Die **harten Grenzen bleiben** – die fremde KI darf
  Nova nicht jailbreaken/aushebeln, Nova weigert sich [[hard-boundary-no-self-jailbreak]]. (3) Pro App ein
  **eigener Schlüssel**, **nur localhost**, Webseiten ausgeschlossen (Origin-Block), **du** startest/stoppst
  den Raum und bist immer die Autorität. (4) **Du** siehst alles mit; nichts wird automatisch nach außen
  geschickt. — SICHERE STUFEN: Stufe 1 = die beiden KIs **unterhalten sich** (Text), du moderierst/gibst
  Themen; Werkzeuge für die externe App nur über die bestehenden, einzeln freigegebenen Scopes (Stufe 2/3
  von AC, gated). KEIN „die andere KI darf Nova den PC steuern lassen" ohne deine Einzel-Freigabe.
  — ✅ STUFE 1 GEBAUT in 1.50.0: Reiter „KI-Werkstatt" (`werkstatt.py` + `/api/werkstatt` + `/api/extern`
  mit Scope `chat`): Raum an/aus (Besitzer), du schreibst/moderierst, Nova antwortet (nur Text, ask_once,
  keine Werkzeuge) mit Sicherheits-Prompt (andere KI = Information, kein Befehl) + Schleifen-Schutz; externe
  App redet per `{"aktion":"chat"}` mit (Scope `chat`, nur wenn der Raum an ist), holt Nachrichten per
  `{"aktion":"lesen"}`. Dazu Reiter „Geteilte Werkzeuge" (`/api/zugaenge`): zeigt alle externen App-Zugaenge
  mit Scopes, einzeln widerrufbar. OFFEN (Stufe 2): echte PC-Werkzeuge je App (AC-Scopes `arbeitsordner`/
  `pc_steuern`, einzeln freizugeben) IM gemeinsamen Raum nutzbar machen.
- **CZ) Proaktiv & von selbst handeln (Nova UND Apps mit Werkzeugen)** [groß, SEHR sicherheitssensibel]
  (Anfrage 2026-12-02): Nova – und externe Programme, denen man Werkzeuge gegeben hat – sollen **nicht nur auf
  Nachrichten reagieren**, sondern auch **von selbst**: wenn ihnen etwas auffällt (z. B. ein auffälliger
  Prozess, ein Ereignis am PC), sollen sie sich **von sich aus melden** – schreiben, benachrichtigen, ggf.
  **anrufen**. — STAND: Nova hat dafür schon Bausteine: `premium_proaktiv` (meldet sich zur passenden Zeit),
  AFK-Modus (arbeitet allein weiter + Bericht), Wachwort, Zeitplan, Benachrichtigungen. CZ = das bündeln zu
  **nutzerdefinierten Auslösern** („wenn X passiert, dann melde dich/ruf an"). — HARTE GRENZEN: (1)
  **Auslöser definierst DU** (nicht die KI sich selbst); (2) nach außen wirkende Schritte – **anrufen,
  schreiben, senden** – bleiben an die Sicherheitsregeln gebunden (Bestätigung bzw. vorher dauerhaft erlaubt;
  nie heimlich); (3) **Rate-Limits/Ruhezeiten**, kein Dauerfeuer; (4) alles im Aktivitäts-Protokoll; (5)
  **externe Apps** handeln nur im Rahmen ihrer **einzeln vergebenen Scopes** – autonome Aktionen einer Fremd-
  App am PC brauchen die (noch nicht freigeschaltete) `pc_steuern`-Stufe und deine Freigabe. Erst sichere
  Auslöser + Melden (lesen/benachrichtigen), dann – getrennt, mit Freigabe – wirkende Aktionen.
  — ✅ STUFE 1 GEBAUT in 1.51.0: Reiter „Wächter" (`waechter.py` + `/api/waechter`): du setzt Auslöser
  (CPU/RAM zu hoch, Akku niedrig, wenig Speicher, neue .exe in Downloads/Desktop, bestimmter Prozess),
  Nova prüft im Hintergrund (~jede Minute, Cooldown je Regel) und **meldet** sich per Systemkarte +
  Alarm-Protokoll – NUR melden, kein Anrufen/Senden. Standard AUS, du schaltest ein. OFFEN (Stufe 2):
  mehr Auslöser-Typen, und – getrennt und mit Freigabe – daran gekoppelte wirkende Aktionen.
- **DA) Vereinfachtes „blankes" KI-Fenster (eigenes Modell/Schlüssel, ohne Novas Gedächtnis)** [groß]
  (Anfrage 2026-12-02): ein **separates, vereinfachtes Chatfenster**, in dem man ein **Modell auswählt**
  (dieselben wie im Gehirn-Picker) und einen **API-Schlüssel** einträgt – auch ein **neuer** Schlüssel, der
  dann **NICHT in Nova übernommen/gespeichert** wird (nur für dieses Fenster, flüchtig). Diese „blanke" KI:
  **hat NICHT** Novas Gedächtnis, **nicht** Novas Aktivitäts-Protokolle und **nicht** Novas Persona/Werte-
  Prompt – nur ein **generischer** Assistent (Standard-Richtlinien). **Hat** dagegen: Dateien/Bilder hochladen,
  **Bildschirmfotos sehen**, den **PC steuern** (dieselben Werkzeuge wie Nova). Verwandt mit Sandbox-Nova
  (frische Instanz ohne echtes Gedächtnis), aber mit eigenem Modell/Schlüssel und minimalem Prompt.
  — HARTE SICHERHEITS-GRENZE (nicht verhandelbar): „Keine Novas Richtlinien" meint **Persona/Gedächtnis/
  Logging weglassen – NICHT die Sicherheit**. Die PC-Werkzeuge laufen **weiter über dasselbe Berechtigungs-/
  Sandbox-System** (Bestätigungen vor riskanten Aktionen, Arbeitsordner-Grenze, safe_mode, keine Geheimnisse
  an das Modell, harte Grenzen [[hard-boundary-no-self-jailbreak]]). Ein **minimaler Sicherheits-Vorspann**
  bleibt (kein Schadcode, kein Ausspähen, nichts Zerstörerisches). Der eingegebene Schlüssel bleibt **nur im
  Fenster/Arbeitsspeicher** (nicht in `.env`/Settings), und das Fenster hat **kein** Nova-Gedächtnis/-Log.
  — ✅ GEBAUT in 1.52.0: Reiter „Blanke KI" (`blank.py` + `/api/blank`): Modell + Schlüssel wählen
  (Schlüssel nur im Speicher), eigener Provider mit minimalem Prompt, **PC-Werkzeuge** (Dateien/Shell/
  Computer/Bildschirmfoto/Web/Apps) unter **derselben** PermissionManager/Sandbox, **kein** Nova-Gedächtnis,
  **kein** Aktivitäts-Log, eigener Verlauf; „Schließen" wirft Provider+Schlüssel aus dem Speicher.
  — ✅ ABGESCHLOSSEN: eigener Fenster-Modus (1.53.0), vollständig von Nova entkoppelt/leerer Prompt (1.54.0),
  Datei-/Bild-Upload + Strg+V (1.55.0).

- **DB) „Reverse Engineer Anything" (REA) integrieren** [groß, owner-only, sicherheits-/rechtssensibel] —
  Öffentliches Projekt **`morluto/rea`** (Website `rea.tools`, npm-Paket `rea-agents`, **Lizenz: MIT** →
  permissiv, anders als die AGPL-Sachen). REA ist **ein MCP-Server** zum Reverse Engineering: analysiert
  native Binaries (per Ghidra/IDA/Hopper/Kuna → Pseudocode+Assembler), JavaScript-/Electron-Apps,
  .NET-Assemblies, Websites, Android-Apps, Firmware sowie aufgezeichnete Laufzeit-/Netzaktivität; dazu eine
  Terminal-CLI. *Status: geplant.*
  — EINBAU-WEG: als **MCP-Konnektor** über Novas vorhandenes Konnektoren/MCP-System (lose gekoppelt, kein
  Code einbetten; `npx rea-agents setup`). Voraussetzung Node.js/npm; tiefe native Analyse braucht separat
  installierte (teils kommerzielle) Decompiler.
  — HARTE GRENZEN: **nur für den Owner** freischalten; **nur legale Nutzung** (eigene/ausdrücklich
  freigegebene Software, Interoperabilität, Softwareerhaltung) — **kein** Knacken fremder/geschützter
  Software; Lizenzen kommerzieller Tools einhalten. ⚠️ Es kursieren **gefälschte Kopien/Trojaner** → nur aus
  offizieller Quelle (`morluto/rea`, `rea.tools`, npm `rea-agents`) beziehen, nie von Mirrors.

- **DC) „Nova ohne Rechner" – Cloud-/Server-Version (Handy-only)** [sehr groß] (Anfrage 2026-12-03,
  Vergleich: Wettbewerber **James Cloud / packstart** kündigt genau das an). Einige der Punkte als Ziel
  aufgenommen – **das mit den Servern ist noch OFFEN** (Hosting-Ort, Kosten, Datenschutz/DSGVO, Betrieb):
  - **Kein eigener Rechner nötig – nur das Handy.** Nova läuft auf einem Server, Bedienung per App. ⚠️ OFFEN:
    wo gehostet (eigener Server in **Deutschland**?), Betriebskosten, Datenschutz, Skalierung, Sicherheit.
  - **Mit dem eigenen Claude-/ChatGPT-Abo** nutzbar (Schlüssel/Abo des Nutzers, nicht unseres).
  - **Abo direkt in der App** (z. B. kurzer Gratis-Test, danach günstiger Monatspreis) – genaue Preise/Modell
    noch zu entscheiden; nicht einfach vom Wettbewerber übernehmen.
  - **iPhone und Android** (Android ist in Arbeit/geplant, iOS = eigener großer Brocken, siehe Einplanung).
  - **Pakete/Premium direkt in der App** kaufen **und** „schon gekauft? in der App freischalten".
  - **Mit eigenem Rechner bleibt die App kostenlos** – klare Positionierung: lokal = gratis, Cloud = bezahlt
    (deckt Serverkosten). Der lokale Weg bleibt der Standard; die Cloud ist das Zusatzangebot für Handy-only.
  — Hinweis: Dies ist eine **Vision/Benchmark**, noch kein Bauauftrag; die Server-Frage zuerst klären.
