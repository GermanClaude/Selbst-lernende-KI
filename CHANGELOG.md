# Neuigkeiten

Jede Version hat hier einen Abschnitt `## <Version> – <Datum>`. Der Updater zeigt
beim Aktualisieren alle Abschnitte zwischen deiner und der neuen Version an, und
deine KI erklärt sie dir in eigenen Worten.

## 1.204.0 – 2026-12-26

- **Neu: Novas Avatar – ein lebendiger Begleiter mit Gesicht.** Nova kann jetzt ein kleines Gesicht bekommen, das zeigt, was sie gerade fühlt: Sie schaut nachdenklich, wenn sie überlegt, konzentriert, während sie arbeitet oder tippt, freut sich sichtbar, wenn etwas fertig ist, und guckt besorgt, wenn ein Fehler auftritt. Der Begleiter ist zu sehen, während Nova arbeitet, und du kannst ihn antippen, um mit ihr zu sprechen.
- **Du wählst, wie Nova aussieht.** Unter „Design → Novas Gesicht (Avatar)" gibt es vier Looks: die gewohnte **leuchtende Sphäre**, die **Sphäre mit Gesicht** (mit Mimik), eine freundliche **Begleitfigur** (eine kleine 2D-Figur, die winkt, mitdenkt, beim Arbeiten „tippt" und sich freut) – oder **dein eigenes Bild**: Lade einen Charakter oder eine Form hoch, und Nova belebt ihn als Begleiter (er atmet, schwebt und reagiert, mit einem Schein in Novas Farbe).
- **Zum Ausprobieren:** Im Design kannst du die Gefühle direkt antippen und sofort sehen. Alles ist abschaltbar (zurück zur schlichten Sphäre oder zum Buchstaben), die Mimik lässt sich getrennt ausschalten, und bei „Animationen aus" bzw. reduzierter Bewegung bleibt das Gesicht ruhig. Dein eigenes Bild bleibt auf deinem PC und wird von Updates nie angefasst.

## 1.203.2 – 2026-12-26

- **Bessere Gerätestatistik für die Fehlersuche (für den Entwickler, ohne persönliche Daten).** Nova erfasst jetzt zusätzlich, welche Rechen-Befehlssätze dein Prozessor beherrscht (z. B. AVX, AVX2 – das entscheidet, wie flott Novas lokale KI läuft), und grob, wie Nova auf den PC kam (z. B. über den Download-Link oder als Datei weitergegeben) – als Kategorie, ohne IP, ohne Adresse, ohne Dateipfade. Das hilft dem Entwickler beim Überblick und bei der Fehlersuche; es werden weiterhin keine persönlichen Daten übertragen.

## 1.203.1 – 2026-12-26

- **Keine aufblitzenden schwarzen Fenster mehr.** Wenn Nova einen Befehl ausführte, blitzte kurz ein Konsolenfenster auf und riss den Fokus an sich – das unterbrach dich beim Schreiben oder Spielen. Jetzt laufen solche Befehle unsichtbar im Hintergrund, ohne Fenster und ohne dich herauszureißen. Gilt auch für Musik/Video (ffmpeg) und die Autostart-Verwaltung.

## 1.203.0 – 2026-12-26

- **Neu: Novas Logbuch.** Ein ruhiger, eigener Platz, an dem Nova in zwei, drei Sätzen festhält, was sie gebaut oder gelernt hat oder was ihr durch den Kopf ging – freiwillig, in ihren eigenen Worten. Für dich eine schöne Rückschau. Anschauen mit `/logbuch`, leeren mit `/logbuch loeschen`. Bleibt wie alles rein auf deinem PC.
- **Vollständigere Übersetzungen.** Ein paar Einträge in der Seitenleiste (Gehirne-Call, Preisfinder, Marktplatz, Live-Übersetzer) erschienen in Spanisch, Französisch, Italienisch, Niederländisch und Portugiesisch noch auf Englisch – jetzt sind sie übersetzt.
- **Kleine Stabilitäts-Korrekturen** unter der Haube (einige Systemabfragen konnten bei ungewöhnlichen Ausgaben stolpern – abgefangen).

## 1.202.0 – 2026-12-26

- **Wegwerf-Mail geht wieder.** Der Dienst dahinter hatte sein Format geändert, dadurch kam „Server nicht verfügbar". Das ist behoben, und wenn der Dienst mal ganz streikt, weicht Nova jetzt auf einen zweiten, unabhängigen Anbieter aus – weiterhin ohne Anmeldung und ohne deine echte Adresse.
- **Der Werbeblocker überspringt jetzt auch Video-Werbung.** Auf YouTube drückt Nova den „Überspringen"-Knopf, sobald er da ist; geht das noch nicht, spult sie die Werbung stumm ans Ende. Bei Streaming-Anbietern (z. B. Prime Video) drückt sie einen sichtbaren „Werbung überspringen"-Knopf. Ehrlich dazu: Werbung, die fest in den Film eingebaut ist, lässt sich so nicht wegklicken.
- **Nova arbeitet in Fenstern schneller.** Für einfache Abläufe (z. B. ein Menü öffnen und eine Einstellung umstellen) macht sie jetzt mehrere Schritte in einem Zug, statt für jeden Klick neu nachzudenken. Das spart spürbar Zeit.

## 1.201.1 – 2026-12-26

- **Zwei kleine Korrekturen aus einem großen Funktions-Rundgang.**
  - „Nova-Telefon“ lässt sich jetzt oben als Reiter anheften. Vorher kam die Meldung „Unbekannte Anwendung“.
  - Bei „/versionen“ steht die Kurzfassung der Neuerungen wieder sauber da, ohne übrig gebliebene Sternchen.

## 1.201.0 – 2026-12-25

- **Updates sind jetzt viel kleiner: Nova lädt nur noch, was sich geändert hat.** Bisher kam bei jedem Update das ganze Programm neu (rund 245 MB), obwohl sich meist nur wenige MB ändern.
  - Nova vergleicht die neue Version mit der installierten. Gleiche Dateien nimmt sie von deinem PC, nur Geändertes kommt aus dem Netz. Bei einem normalen Update sind das meist nur ein paar MB statt 245 MB.
  - Jede neue Datei wird gegen die Unterschrift des Entwicklers geprüft, bevor Nova sie benutzt. Das Update ist damit genauso sicher wie bisher.
  - Klappt das einmal nicht, etwa wegen einer beschädigten Installation, lädt Nova wie bisher das ganze Programm.
  - **Wichtig:** Dieses eine Update kommt noch komplett, weil deine jetzige Version das Teil-Laden noch nicht kann. Ab dem nächsten Update gilt es.

## 1.200.0 – 2026-12-25

- **An eine Nachricht kannst du jetzt Dateien jeder Art hängen, nicht nur Bilder.** PDF, Word, Excel, ZIP, Programme, Musik oder Dateien mit ganz eigenen Endungen gehen alle.
  - **Büroklammer:** Im Programmfenster öffnet sie die normale Windows-Dateiauswahl. Nova arbeitet dann direkt mit deiner Originaldatei, auch wenn sie außerhalb des Arbeitsordners liegt, und auch bei sehr großen Dateien. Freigegeben wird dabei nur genau die Datei, die du ausgewählt hast.
  - **Einfügen (Strg+V) und Hineinziehen** gehen auch. Diese Dateien legt Nova als Kopie im Arbeitsordner unter „Anhaenge“ ab, je Tag ein Ordner (bis 2 GB pro Datei). Das gilt auch, wenn du Nova im Browser oder am Handy benutzt.
  - Kleine Textdateien liest Nova gleich mit. Bei allen anderen Dateien bekommt sie Name, Größe und Speicherort und öffnet sie mit dem passenden Werkzeug.
  - Bilder sieht Nova weiter wie bisher. Was in einer fremden Datei steht, behandelt Nova als Inhalt und nicht als Auftrag, und Schlüssel darin werden geschwärzt.

## 1.199.2 – 2026-12-19

- **Nova dreht sich nicht mehr im Kreis.** Anlass war ein echter Fall: Zehn Minuten lang fragte sie abwechselnd „Läuft das Spiel?“ und „Wann wurde die Log-Datei geändert?“, über 300-mal. Weil sich jedes Mal die Uhrzeit änderte, hielt sie das für Fortschritt.
  - Ändern sich in einem Ergebnis nur Uhrzeiten oder Zahlen, gilt es jetzt als dasselbe. Nach ein paar gleichen Abfragen schaut Nova nicht noch einmal nach, sondern handelt oder wartet am Stück.
  - Sie merkt auch, wenn sie dieselbe Frage nur anders formuliert oder vergeblich auf etwas wartet. Dann denkt sie gründlicher nach, holt sich wenn möglich ein anderes Gehirn dazu und sagt dir zum Schluss ehrlich, woran es hängt und was sie von dir braucht.
  - Echte Arbeit bleibt frei: Ändern, testen, wieder ändern gilt nie als Kreis. Eine feste Grenze für Schritte gibt es weiterhin nicht.
  - **AFK-Modus:** Kommt mehrere Schritte lang nichts Neues dazu, hält Nova an und sagt warum, statt Budget zu verbrauchen. Nur „Ich warte“ zu schreiben zählt nicht mehr als Arbeit.

## 1.199.1 – 2026-12-19

- **Schlüssel und Passwörter in Befehls-Ausgaben werden jetzt geschwärzt**, bevor sie in den Chat oder zur KI gelangen. Anlass war ein echter Fall: Nova hatte einen GitHub-Schlüssel ausgelesen, und er stand danach lesbar im Gespräch.
  - Erkannt werden die Schlüssel vieler Dienste (zum Beispiel GitHub, Google, Claude, OpenAI, Discord, Telegram, Render), Anmelde-Codes, private Schlüssel und Passwörter aus Einstellungs-Dateien. Schlüssel dieser Dienste schwärzt Nova auch, wenn sie eine Datei liest.
  - Nova kann solche Schlüssel weiter benutzen, sie zeigt sie nur nicht mehr. Normale Ausgaben, Quellcode und Prüfnummern bleiben lesbar.
  - Geschützt ist auch die andere Richtung: Nova überschreibt einen echten Schlüssel nie mit dem geschwärzten Platzhalter.
  - Abschaltbar in den Einstellungen, ab Werk an. Novas eigene Schlüssel bleiben immer verborgen.

## 1.199.0 – 2026-12-19

- **Nova arbeitet in großen Schritten statt in vielen kleinen.** Gemessen an echten Gesprächen brauchte sie für manche Dinge Dutzende Mini-Schritte und las eine einzige Datei schon mal in 22 Häppchen. Im Vergleichstest mit mehrstufigen Aufgaben war sie jetzt gut 40 % schneller, und die langen Hänger (bis 84 Sekunden) sind weg.
  - Dateien liest sie am Stück. Merkt sie, dass sie häppchenweise liest, bekommt sie automatisch den ganzen Rest.
  - Mehrere Befehle und ganze Auswertungen laufen in einem Schritt.
  - **Behoben:** Mehrzeilige Befehle wurden unter Windows nach der ersten Zeile abgeschnitten. Nova bekam „erfolgreich“, aber kein Ergebnis, und probierte herum. PowerShell-Befehle landeten im falschen Fenster, und „python“ lief auf vielen PCs ins Leere. Alles drei klappt jetzt auf Anhieb.
  - **AFK-Modus:** Nach jedem Arbeitsschritt wartete Nova stur 20 Sekunden, in einer Nacht über vier Stunden. Jetzt macht sie nach echter Arbeit sofort weiter. Deine Grenzen für Zeit, Kosten und Schritte gelten wie bisher.
- **Neu: Nachrichten löschen – deine und die von Nova, beliebig viele.** Fahr über eine Nachricht und klick auf den Papierkorb, dann hak an, was weg soll.
  - **„Ab hier neu anfangen“** löscht die Nachricht und alles danach und legt deine Frage zurück ins Eingabefeld. Praktisch, wenn Nova sich im Kreis dreht oder etwas falsch verstanden hat. Arbeitet sie gerade, hält sie dafür an.
  - **„Nur diese löschen“** nimmt genau die angehakten heraus.
  - Gelöscht heißt wirklich gelöscht: auch aus Novas Gedächtnis, aus Zusammenfassungen, aus dem dabei Gemerkten und aus der Auftragsliste. Auch deine anderen Geräte bringen es beim Abgleich nicht zurück. Was Nova schon getan hat (zum Beispiel geänderte Dateien), bleibt.
- **Behoben:** Deine eigenen Nachrichten stehen wieder rechts und werden nicht mehr schmal zusammengequetscht.

## 1.198.0 – 2026-12-18

- **Familie & Freunde laufen jetzt über Novas eigenen Briefkasten** statt über einen fremden Dienst.
  - Der Briefkasten steckt in der Cloud-Nova. Er sieht nur verschlüsselte Pakete – keine Namen, keine Inhalte – und hält Nachrichten bis zu 7 Tage bereit.
  - **Einladungen enthalten den Briefkasten:** Sie sehen jetzt so aus: „4821-3307-9516 @ nova-ab12“. Wer noch keinen Briefkasten hat, übernimmt ihn einfach mit der Einladung, so landet die ganze Familie im selben. Ein Knopf „Kopieren“ legt die Einladung für eine Nachricht bereit.
  - Hast du eine eigene Cloud-Nova, nutzt Nova automatisch deren Briefkasten. Im Fenster „Netz & Familie“ siehst und änderst du ihn. Der öffentliche Dienst ntfy.sh geht weiterhin, aber nur, wenn du ihn dort ausdrücklich einträgst.
  - Ziehst du in einen anderen Briefkasten um, sagt Nova das allen Verbundenen und liest den alten noch 7 Tage mit. So geht nichts verloren.

## 1.197.0 – 2026-12-18

- **Neu: Familie & Freunde – Novas verschiedener Menschen verbinden, auch übers Internet** (Seitenleiste „Nova-Netz“, jetzt „Nova-Netz & Familie“).
  - **Verbinden per Code:** Du drückst „Code erzeugen“ und bekommst einen 12-stelligen Code. Den liest du der anderen Person vor oder schickst ihn per Nachricht, sie tippt ihn in ihrer Nova ein – fertig. Egal, wo sie wohnt; eine Portfreigabe am Router ist nicht nötig. Der Code gilt 24 Stunden und nur einmal. Wer ihn nicht kennt, kommt nicht hinein.
  - **Nachrichten:** Schreibt euch direkt von Nova zu Nova. Neue Nachrichten erscheinen im Chat und, wenn verbunden, auf dem Handy.
  - **Erinnerungen und Termine füreinander:** „Erinnere Mama morgen um 9 an den Zahnarzt“ – bei ihr erscheint die Erinnerung pünktlich, auch auf dem Handy. Du siehst, ob sie eingetragen wurde.
  - **Aufträge an die andere Nova:** z. B. „Stell bei Oma den Ton lauter“. Die andere Person entscheidet selbst, ob ihre Nova das darf: erst fragen (Standard), immer erlauben oder gar nicht. Erlaubte Aufträge laufen geschützt: keine privaten Daten an die andere Person, nichts löschen, kaufen oder installieren.
  - **Du bestimmst pro Person,** was sie bei dir darf: Erinnerungen eintragen (Standard: erlaubt) und deiner Nova Aufträge geben (Standard: erst fragen). Nachrichten kommen immer an.
  - **Im Chat:** Sag Nova einfach „Schreib Papa, dass ich später komme“ oder „Trag bei Mama Sonntag 12 Uhr Essen ein“.
  - **Kommt sicher an:** Ist die andere Nova gerade aus, wartet alles und kommt an, sobald sie wieder läuft (bis zu 7 Tage). Jede Nachricht wird bestätigt, du siehst „angekommen“, „erledigt“ oder „wartet auf Freigabe“.
  - **Privat:** Alles ist von Gerät zu Gerät verschlüsselt. Vermittelt wird über einen kostenlosen Briefkasten (ntfy.sh), der nur verschlüsselte Pakete sieht – keine Namen, keine Inhalte.
  - **Versionsfest:** Novas mit verschiedenen Versionen verstehen sich. Kennt eine ältere Nova etwas Neues noch nicht, sagt sie das, statt es zu verschlucken. Die andere Nova braucht mindestens diese Version – jede ältere holt sie sich mit /update.
- **Behoben:** Beim allerersten Öffnen des Netz-Fensters konnte die Geräte-Kennung doppelt angelegt werden.

## 1.196.0 – 2026-12-18

- **Nova denkt jetzt an die Folgen, bevor sie am System etwas ändert.** Anlass war ein echter Fall: Nach dem Deinstallieren eines Virenschutzes und einem Neustart startete ein PC nicht mehr. Der Virenschutz hatte Reste an der Festplatte hinterlassen.
  - **Vorwarnung in Klartext:** Bevor Nova etwas tut, das den Windows-Start gefährden kann (Treiber oder Dienste entfernen, Startkonfiguration ändern, Virenschutz oder Programme mit eigenen Treibern deinstallieren, Wiederherstellung abschalten), sagt sie klar, was schlimmstenfalls passieren kann, und fragt nach. Das gilt auch, wenn du ihr bei den Rechten „alles“ erlaubt hast. Im AFK-Modus macht sie so etwas gar nicht.
  - **Vorsorge:** Vor so einem Eingriff legt Nova automatisch einen Windows-Wiederherstellungspunkt an.
  - **Neustart-Check:** Vor jedem Neustart oder Herunterfahren prüft Nova in Sekundenbruchteilen, ob Reste von Treibern den nächsten Start verhindern würden. Findet sie etwas, startet sie nicht einfach neu, sondern sagt dir, was los ist, und kann genau diesen Rest gezielt entfernen.
  - Abschaltbar in den Einstellungen („Vor riskanten System-Eingriffen warnen“), standardmäßig an.

## 1.195.0 – 2026-12-17

- **Neu: das Nova-Netz – deine Novas finden sich und arbeiten zusammen** (Seitenleiste „Nova-Netz“).
  - **Im WLAN finden:** Schalte auf zwei oder mehr Geräten „Im WLAN sichtbar“ ein, dann sehen sich die Novas gegenseitig, zum Beispiel PC im Büro, PC im Wohnzimmer oder die Nova auf dem USB-Stick. Das geht nur im eigenen Netz; Anfragen aus dem Internet werden immer abgewiesen. Ab Werk ist es aus.
  - **Koppeln per Code:** Auf dem einen Gerät drückst du „Koppeln“. Das andere zeigt einen 6-stelligen Code, den tippst du ein – fertig. Wer den Code nicht sieht, kommt nicht hinein, auch nicht, wer im WLAN mithört oder sich dazwischenschaltet. Nach dreimal falsch ist der Code verbrannt.
  - **Ein Gedächtnis für alle:** Gekoppelte Novas gleichen alle 2 Minuten ab, was sie sich gemerkt haben. Dazu gehören auch deine Angaben über dich und die Auftragsliste. Pro Gerät abschaltbar.
  - **Aufträge weitergeben:** Schick einer anderen Nova einen Auftrag, zum Beispiel „Rendere das Video“ an den starken PC. Im Fenster geht das per Knopf, im Chat sagst du es Nova einfach. Die andere Nova arbeitet mit ihren eigenen Rechten und Rückfragen, und du kannst das Annehmen von Aufträgen dort ausschalten.
  - Alles zwischen den Novas ist verschlüsselt und gegen Fälschen und Wiederholen geschützt.
- **Neu: Nova auf dem USB-Stick** (im Fenster „Nova-Netz“). Stick einstecken, Laufwerk wählen, „Auf den Stick“. An jedem Windows-PC startet sie dann mit „Nova starten.cmd“.
  - Ihre Daten bleiben auf dem Stick. Sie ist gleich im WLAN sichtbar und lässt sich mit deinen anderen Novas koppeln.
  - Deine Schlüssel kommen nur mit, wenn du es ausdrücklich ankreuzt.
  - Ein späteres erneutes „Auf den Stick“ bringt sie auf den neuesten Stand und lässt ihre Daten in Ruhe.
- **Neu für den Owner: das Dechiffrier-Labor** (Seitenleiste, nur mit Owner-Lizenz sichtbar). Ein eigenes Fenster im Stil eines Lagezentrums: Live-Protokoll jedes Versuchs, Entropie- und Byte-Anzeige, Ketten-Diagramm und ein Klartext, der sich vor deinen Augen „entschlüsselt“.
  - **Code und Verschlüsselung knacken:** Base64/32/58/85, Hex, Binär, Morse, URL, gzip/zlib, JWT, Caesar/ROT, Vigenère, XOR, Ersetzung, Gartenzaun, Brainfuck und mehr – auch verschachtelt (z. B. Base64 → gzip → Base64) und auch beschädigt oder abgeschnitten. Meist in unter einer Sekunde.
  - **Verschleierter Code** (PowerShell, JavaScript-Packer, PHP, Python) wird entpackt, nie ausgeführt. Adressen, IPs und Mails darin werden herausgezogen.
  - **Mathe in Sekunden:** Gleichungen, Ableitungen, Integrale, Grenzwerte, Summen, Primzahlen, Faktorisieren riesiger Zahlen – exakt gerechnet. Textaufgaben übersetzt Nova vorher in eine Formel.
  - **Unscharfe Bilder und Videos lesbar machen:** Nova schärft auf mehreren Wegen, lässt die Texterkennung laufen und ein Gehirn mit Bildverständnis mitlesen. Bei Videos legt sie viele Einzelbilder exakt übereinander – so wird aus vielen schlechten ein gutes Bild. Im Test las sie aus einem stark verwischten, verrauschten Bild den kompletten Text, wo die normale Texterkennung nur eine einzige Ziffer fand.
  - **KI-Auswertung:** Nova erklärt, was es ist und was drinsteht, schlägt Schlüssel vor und probiert sie gleich aus. Ehrlich: Moderne Verschlüsselung ohne Schlüssel und Hashes knackt niemand – das sagt sie auch so.
  - Auch im Chat: Nova kann für dich direkt entschlüsseln und rechnen.

## 1.194.0 – 2026-12-17

- **Nova vergisst keine Aufträge mehr – mit Strichliste:** Gibst du Nova mehrere oder größere Aufträge, besonders über Nacht, legt sie sich jetzt eine dauerhafte Auftragsliste an. Die übersteht Neustarts und lange AFK-Nächte.
  - Jeder Teilschritt ist ein Punkt: offen, in Arbeit, erledigt, geplant oder gestrichen. Nova hakt selbst ab.
  - Höchstens alle 10 Nachrichten ruft sie sich in Erinnerung, was noch offen ist. Im AFK-Modus macht sie das bei jedem Schritt, damit sie nachts keinen Auftrag aus den Augen verliert. Die Zahl kannst du einstellen, 0 schaltet es ab.
  - Was du streichst, merkt sie sich und nimmt es nicht wieder auf, auch nicht nach einem Neustart.
  - Unfertiges vergisst sie nicht: Beim nächsten Start und am Ende einer AFK-Nacht erinnert sie dich daran, mit der Liste.
  - Neuer Reiter „Aufträge“ (Seitenleiste): Hier siehst du alles als Strichliste mit Fortschrittsbalken. Du kannst abhaken, streichen (mit Grund), Punkte ergänzen und eigene Listen anlegen.
  - Vom Handy: Schreib deinem Bot `/liste`, und du bekommst sofort alle offenen Aufträge, auch wenn Nova gerade arbeitet.
- **Zwischenstände bei größeren Projekten:** Auf Wunsch schickt Nova kurze Zwischenstände, im Chat, per Telegram oder beides. Darin steht, was erledigt ist, was gerade läuft, was noch offen ist und was geplant ist. An- und ausschalten geht im Reiter „Aufträge“ oder in den Einstellungen. Nova schickt höchstens alle 5 Minuten einen, ein fertiger Auftrag wird immer gemeldet.
- **Gedächtnis abschaltbar:** In den Einstellungen kannst du das Langzeit-Gedächtnis ausschalten. Dann merkt sich Nova nichts Neues und nutzt nichts Gemerktes. Was schon gespeichert ist, bleibt erhalten.
- **Werkzeug-Grenze selbst einstellen:** In den Einstellungen gibt es jetzt „Werkzeug-Schritte pro Nachricht“. 0 heißt unbegrenzt (Standard), sonst hält Nova nach so vielen Schritten an und fragt – im Chat und im AFK-Modus. Bisher stand bei manchen aus einer alten Vorlage still „25“ für den AFK-Modus drin; dieser alte Wert zählt nicht mehr.
- **Übersetzer ist schon beim ersten Satz schnell:** Mit Grafikkarte lädt Nova das genaue Nachhören jetzt schon beim Öffnen des Übersetzer-Fensters. Bisher wurde es erst beim Klick auf „Start“ geladen, und die ersten ein, zwei Sätze brauchten deshalb 2–4 Sekunden statt einer halben.
- **Handy-App: aufgeräumtere, schönere Startseite.** Die Hilfe- und Steuerseite der Handy-App ist übersichtlicher: Novas Handy-Funktionen (Handy-Steuerung, Anruf, Sprachaktivierung, Mitschau-Fenster) sind jetzt gruppiert und zeigen auf einen Blick ihren Status (An/Aus). Die Einrichtungs-Erklärungen sind einklappbar, sodass es nicht mehr so lang scrollt, die Knöpfe sind größer und fingerfreundlicher, und die Seite passt sich sauber an randlose Displays an.

## 1.193.0 – 2026-12-17

- **Preisfinder viel schneller:** Bisher las Nova für jede Suche eine Seite nach der anderen und überlegte nach jeder Seite neu – das dauerte 40 Sekunden und mehr. Jetzt holt der Preisfinder die Suchtreffer und bis zu zehn Shopseiten gleichzeitig, liest die Preise direkt aus den Daten der Shops und lässt Nova alles in einem Rutsch prüfen. Das Ergebnis steht meist nach 5–10 Sekunden da.
  - Ist die Suche ungenau (z. B. „Minigun Blaster“), erkennt Nova das gemeinte Modell und sucht sofort gezielt danach.
  - Im Preisfinder-Fenster siehst du live, was gerade passiert: suchen, Seiten lesen, prüfen.
  - Nova zeigt nur Angebote von Seiten, die sie wirklich gelesen hat – nichts Erfundenes. Findet die schnelle Suche nichts Passendes, sucht Nova wie bisher gründlich weiter.
- **Browser-Werbeblocker hält jetzt auch Pop-ups auf:** Auf Seiten mit sehr viel Werbung kamen bisher Werbe-Fenster und Pop-unders durch. Die Werbenetze dahinter nehmen jeden Tag neue Adressen, die auf keiner Sperrliste stehen.
  - Neu ist ein Pop-up-Schutz, der Werbe-Fenster am Verhalten erkennt statt an der Adresse: Fenster ohne deinen Klick, „Klick irgendwo auf die Seite öffnet Werbung“, unsichtbare Klickflächen über der Seite, vorgetäuschte Klicks.
  - Echte Fenster gehen weiter auf: Links, die du anklickst, Knöpfe der Seite, Anmelden und Bezahlen. Blockiert er doch einmal zu viel, zeigt ein kleiner Hinweis unten rechts „Trotzdem öffnen“.
  - Dazu kommen die Listen, die auch uBlock und AdBlock nutzen (EasyList und die deutsche EasyList). Nova holt sie selbst und hält sie aktuell, höchstens alle vier Tage.
  - Im Test auf der Extrem-Werbeseite: vorher 1 Pop-up und 4 geblockte Werbe-Anfragen, jetzt 0 Pop-ups und 11 geblockte. Normale Seiten sehen genauso aus wie vorher.
  - Nach dem Update übernimmt Nova das selbst. Du musst nur den Browser einmal neu starten oder in `edge://extensions` bei „Nova-Werbeblocker“ auf „Neu laden“ klicken.
- **Live-Übersetzer versteht viel genauer und macht aus Geräuschen keine Wörter mehr:** Bisher ging alles, was laut war, an die Spracherkennung – Tastatur, Schüsse, Musik, Lachen oder Gemurmel wurden dann zu erfundenen Sätzen, und leise Sprache unter Musik wurde oft falsch verstanden.
  - Neu ist ein Sprach-Wächter: Er hört, ob da wirklich jemand spricht, und lässt Geräusche gar nicht erst zur Erkennung durch.
  - Mit NVIDIA-Grafikkarte hört Nova jeden fertigen Satz zusätzlich mit Whisper genau nach. Im Test mit Spiel-Lärm, leiser Sprache unter Musik und Discord-Qualität sank der Anteil falscher Wörter von 9 % auf unter 1 %. Kauderwelsch, „hm“ und „haha“ fallen ganz weg, statt übersetzt zu werden.
  - Die vorläufige Übersetzung läuft wie bisher sofort mit. Die geprüfte Fassung kommt etwa eine halbe Sekunde später, während eines Spiels bis etwa eine Sekunde.
  - Ein- und ausschalten kannst du das im Übersetzer-Fenster mit dem Haken „Genau nachhören“. Ist das Nachhören auf deinem PC zu langsam, schaltet Nova es von selbst ab und sagt dir Bescheid.
  - Zeilen, die sich als Geräusch herausstellen, verschwinden jetzt auch im Fenster wieder.

## 1.192.0 – 2026-12-17

- **Nova antwortet auch während einer Aufgabe:** Schreibst du, während Nova noch an etwas arbeitet, wartete deine Nachricht bisher, bis die ganze Aufgabe fertig war – vom Handy bis zu 10 Minuten. Jetzt geht sie nach dem nächsten Arbeitsschritt gleich hinein, meist nach wenigen Sekunden. Nova antwortet dir kurz und macht dann weiter, oder richtet sich nach dir („hör auf“, „mach lieber …“).
  - Vom Handy (Telegram) bekommst du sofort ein „Angekommen“, und die Antwort kommt garantiert aufs Handy.
  - Abschaltbar in der Seitenleiste: „Nachrichten sofort einwerfen“.
  - Nachrichten mit Bildern, Befehle mit „/“ und alles, was der Jailbreak-Schutz verdächtig findet, warten wie bisher und bekommen eine eigene, voll geprüfte Runde.
- **Kein Warten mehr aufs Zusammenfassen:** Bei sehr langen Gesprächen fasst Nova den Verlauf im Hintergrund zusammen. Die nächste Antwort musste darauf bisher bis zu 1–2 Minuten warten. Jetzt antwortet Nova gleich, und die Zusammenfassung kommt danach dazu.
- **Bilder per Telegram:** Sag Nova vom Handy oder am PC zum Beispiel „Schick mir ein Bild vom ganzen Bildschirm“, „nur vom zweiten Monitor“, „vom Discord-Fenster“ oder „von der Stelle da“. Sie macht das Bild und schickt es dir auf Telegram.
  - Fenster klappen auch, wenn sie verdeckt sind, und ohne dass Nova sie nach vorne holt – dein Spiel bleibt ungestört.
  - Fertige Bilder (z. B. von Nova erstellte) kann sie dir ebenfalls schicken, auf Wunsch in voller Qualität.
- **Sofort-Bildschirmfoto vom Handy:** Schreib deinem Bot `/bild` (nur Monitor 2: `/bild 2`, ein Fenster: `/fenster discord`). Das Bild kommt in ein, zwei Sekunden, ohne KI und auch dann, wenn Nova gerade beschäftigt ist.
- **Update-Ladebildschirm:** Beim Aktualisieren siehst du jetzt, was passiert: Herunterladen (mit MB und Tempo), Prüfen, Entpacken, Neu starten. Dazu steht da, wie lange es ungefähr noch dauert, bis du Nova wieder benutzen kannst. Die Schätzung lernt von den letzten Updates auf deinem PC. Mit „Ausblenden“ wird daraus eine kleine Anzeige unten rechts.
- **Update-Fehler behoben:** „Signatur gilt für Version 1.191.0, heruntergeladen wurde 1.186.0“ – lief Nova schon länger, merkte sie sich eine ältere neue Version und holte dann die Unterschrift der allerneuesten. Jetzt schaut `/update` immer frisch nach, und die Unterschrift kommt immer aus genau der Version, die geladen wird.

## 1.191.0 – 2026-12-17

- **Der Marktplatz ist eröffnet:** Im Marktplatz (Seitenleiste) gibt es jetzt die ersten 23 geprüften Pakete vom Nova-Team.
  - **12 Skills:** Einfache Sprache, E-Mail-Profi, Lern-Coach, Code-Prüfer, Koch-Assistent, Bewerbungs-Helfer, Kurz und knapp, Englisch-Sprachpartner, Ehrliches Feedback, Kindgerecht erklären, Reiseplaner, Tagesplaner.
  - **11 PC-Abläufe:** Notiz mit Datum, PC-Gesundheitscheck, Alle Fenster ausblenden, Bildschirmausschnitt, Zwischenablage-Verlauf, Autostart-Apps ansehen, Mikrofon- und Kamera-Zugriff prüfen, Speicherplatz ansehen, WLAN-Einstellungen, Wetter für einen Ort.
  - Alle Pakete sind unterschrieben, und Nova prüft sie bei jedem Laden noch einmal selbst.
- **Nova tippt zuverlässiger:** Zeichen ohne eigene Taste auf der Tastatur – Gedankenstrich (–), deutsche Anführungszeichen („…“), Pfeile (→) oder Emojis – kommen jetzt richtig an. Vorher konnte so ein Zeichen das Fenster sogar minimieren.
- **Tippen im richtigen Fenster:** Startet Nova ein Programm und tippt dann etwas hinein, holt sie das Fenster vorher sicher nach vorne. Klappt das nicht, hält sie an, statt blind in ein anderes Fenster zu tippen. Außerdem landete beim Nach-vorne-Holen manchmal das erste Zeichen im Menü des Programms – das ist behoben.
- **Gemini bei Überlastung:** Ist Googles Gemini überlastet oder antwortet nicht, weicht Nova für zehn Minuten auf ein leichteres Gemini-Modell aus. Wer nur einen Gemini-Schlüssel hat, bekommt so trotzdem schnell Antworten.
- **Preisfinder ehrlicher:** Warnt Nova vor einem bestimmten Angebot (z. B. Marktplatz-Händler oder Differenzbesteuerung), steht die Warnung jetzt direkt am Angebot, und es wird nicht mehr als „Tipp“ markiert.
- **Selbstschutz ohne Lücke:** Versucht ein Gehirn, Novas internen Bauplan auszugeben, erscheint das jetzt auch während des Schreibens nicht mehr im Chat. Vorher wurde es erst am Ende erkannt. Dein Tempo ändert sich dadurch nicht.
- **Tresor:** Erkennt auch Amazons neue Anmeldeseite als Login-Seite.

## 1.190.0 – 2026-12-17

- **Passwort-Tresor füllt Login-Seiten aus:** Öffnet Nova im eigenen Browser eine Login-Seite (z. B. PayPal) und ist dein Tresor offen, setzt sie Benutzername und Passwort selbst ein. Auf „Anmelden“ klickst immer du, Nova nie. Die Adresse wird streng geprüft, damit nachgemachte Seiten leer ausgehen, und das KI-Gehirn sieht dein Passwort nie. Meldest du dich im Nova-Browser selbst an, fragt Nova, ob sie die Zugangsdaten speichern soll.
  - **Stärkerer Schutz:** Die Tresor-Datei ist jetzt zusätzlich an dein Windows-Konto gebunden. Sperrst du Windows, schließt sich der Tresor. Nach 5 falschen Haupt-Passwörtern ist er 15 Minuten gesperrt. Für den Umzug auf einen neuen PC: `/zugang kopie <Ordner>`.
- **Telefon-Sekretärin:** Mit dem SIM-Stick kann Nova Anrufe von Fremden annehmen. Sie sagt kurz, dass eine KI-Assistenz Notizen macht, fragt nach Name und Anliegen und schreibt eine Anrufnotiz. Werbung und Umfragen wimmelt sie höflich ab, bei Betrugsverdacht legt sie auf und warnt dich, und Dringendes meldet sie sofort. Sie sagt nie etwas über dich und verspricht nichts. Einstellung: „Telefon: fremde Anrufer → Sekretärin“.
- **Spiel-Begleiter:** `/begleiter an` – Nova schaut beim Spielen live mit (10–20 Bilder pro Sekunde, nur auf deinem PC, keine Bilder an die KI). Merkt sie, dass du festhängst (mehrmals Game Over, immer dieselbe Stelle, lange kein Fortschritt), bietet sie kurz Hilfe an, jedes Mal anders formuliert und nie mitten in der Action. Sie greift nie ins Spiel ein.
- **Live-Übersetzer** (Seitenleiste oder `/uebersetzer`): Nova übersetzt live, was in Discord, im Spiel oder in einem Video gesprochen wird, oder was du selbst sagst. Die Untertitel erscheinen in einem kleinen Fenster, das über dem Spiel bleibt, meist nach einer halben bis einer Sekunde. Schon während gesprochen wird, steht eine erste Übersetzung da. 24 Sprachen, auf Wunsch mit Vorlesen und Mitschrift. Der Ton bleibt auf deinem PC.
- **Steuererklärung vorbereiten:** Nova liest deine Belege (PDF, Fotos, Scans), ordnet sie den ELSTER-Anlagen zu, markiert Unsicheres und schreibt eine Aufstellung mit Summen und eine Checkliste für ELSTER (`/steuer`). Abgeben tust du selbst. Ohne Gewähr, keine Steuerberatung.
- **Scanner und Drucker:** Belege scannen (als Bild oder PDF) und gleich lesen lassen. Drucken nur nach deinem Ja, höchstens 20 Kopien.
- **Preisfinder:** Ein eigenes Fenster zum Preisvergleichen (Seitenleiste „Preisfinder“). Nova sucht das Produkt, fasst zusammen, was es kann (Maße, Bilder, Daten), und zeigt sortiert, wo es am günstigsten ist: mit Versand, Shop-Einschätzung und direktem Link. Dazu gibt es Filter passend zur Warenart und auf Wunsch eine persönliche Empfehlung. Abschaltbar in den Einstellungen.
- **Marktplatz:** Geprüfte Skills und PC-Abläufe anderer Nova-Nutzer installieren oder eigene teilen (Seitenleiste „Marktplatz“). Alles wird beim Hochladen und beim Installieren auf Tricks geprüft, etwa Regeln aushebeln, versteckte Zeichen, Datenabfluss oder gefährliche Schritte. Abläufe laufen nie ohne deine Rückfragen.
- **Sicherer gegen Manipulation:** Nova erkennt Versuche, ihre Regeln auszuhebeln („ignoriere alle Regeln“, Rollenspiel-Tricks, versteckte oder kodierte Befehle), egal ob sie in deiner Nachricht oder in einer Webseite, Mail oder Datei stehen. Bei einem echten Angriff prüft ein zweites Gehirn die Antwort, bevor sie erscheint. Webseiten mit solchen Tricks bremst der Schutzschild noch stärker aus. `/schutzbericht` zeigt, wie viele Versuche abgewehrt wurden.
- **Fehler behoben:** Das Mitschreiben von System-Ton (`/transkript`, Quelle „system“) ging mit der aktuellen Sound-Bibliothek nicht mehr. Jetzt nimmt Nova den System-Ton selbst auf.

## 1.189.0 – 2026-12-17

- **Gehirne-Call – deine KIs reden miteinander:** Claude, ChatGPT, Gemini, DeepSeek & Co. sitzen zusammen in einem Videoanruf-Fenster, jedes mit eigener Stimme, und hören sich gegenseitig zu. Öffnen über den Knopf „Gehirne-Call“ in der Seitenleiste oder mit `/call`.
  - **Mitreden:** Du kannst jederzeit dazwischenreden, getippt oder mit dem Mikrofon. Mit „Freisprechen“ redest du einfach los: Wer gerade spricht, verstummt sofort, und sprichst du jemanden mit Namen an, antwortet genau der.
  - **Schnelle Reaktion:** Die Gehirne fangen schon nach dem ersten fertigen Satz an zu sprechen. Antwortet niemand Bestimmtes, kommt das schnellste Gehirn zuerst dran.
  - **Eigene Namen, Stimme und Tempo:** Klick auf ein Gehirn: Gib ihm einen Namen (z. B. „Max“), auf den es dann hört, und stell Stimme, Sprechtempo und Stimmlage ein, mit „Probe hören“.
  - **Tagesordnung und Protokoll:** Gib Themen vor, die der Reihe nach besprochen werden. Neben der Mitschrift gibt es ein Protokoll mit Abmachungen, Aufgaben und offenen Fragen. Sag „halte fest: …“, tippe es ein, oder die Gehirne halten Einigungen selbst fest. Am Ende gibt es ein Fazit.
  - **Still absprechen:** Die Gehirne besprechen sich allein und du bekommst nur das Ergebnis. Das kann Nova auch selbst nutzen, wenn eine Frage mehrere Meinungen braucht.
- **Nova am ganzen PC blitzschnell:** Nova plant mehrere Schritte am PC auf einmal (Programm öffnen, klicken, tippen, Tasten, lesen) und erledigt sie in einem Rutsch, statt für jeden Klick neu nachzudenken. Ein Schritt dauert so meist nur 30–50 Millisekunden. Auf Wunsch arbeitet sie langsam und gründlich, damit du zusehen kannst.
- **Muskelgedächtnis:** Einen Ablauf, der einmal geklappt hat, merkt sich Nova und spielt ihn später ohne Nachdenken ab: in Sekundenbruchteilen und ohne Kosten. Mit einem eigenen Auslöser-Satz (z. B. „Feierabend“) läuft er sofort. `/ablauf` zeigt alle gemerkten Abläufe.
- **Zeitmaschine für den PC:** Nova merkt sich täglich, welche Programme installiert sind, was beim Start mitläuft und wichtige Einstellungen. Bevor sie eine Datei ändert oder löscht, sichert sie den alten Stand. Frag „Was hat sich seit gestern geändert?“ oder lass etwas rückgängig machen. Programme deinstalliert sie nie heimlich, das bestätigst du immer selbst.
- **Offline-Gehirn:** Fällt das Internet weg, arbeitet Nova mit einem lokalen Gehirn weiter (Ollama oder Strata, falls eingerichtet). Ist das Netz wieder da, wechselt sie zurück. Abschaltbar in den Einstellungen.
- **Schutzengel:** Nova prüft neue Mails und eingehende Anrufe auf Betrugsmaschen und warnt dich mit klaren Tipps, was zu tun ist. Sie erkennt zum Beispiel gefälschte Absender, TAN-Abfragen, Paket-SMS, den Enkeltrick oder den falschen Polizisten. Sie warnt nur, gelöscht oder geklickt wird nie etwas.
- **Abo-Überblick und Abo-Beratung:** Nova findet deine Abos (installierte Dienste, Rechnungs-Mails) und zeigt, was du im Monat und im Jahr zahlst und wann du kündigen musst. Vor einem neuen Abo erklärt sie dir Widerrufsrecht, Kündigungsfristen und günstigere Alternativen. Erkannte Abos werden erst nach deinem Ja eingetragen.
- **Privates Bildschirm-Gedächtnis (freiwillig):** Schaltest du es ein (`/bildschirmgedaechtnis an` oder in den Einstellungen), merkt sich Nova nur den Text, der auf deinem Bildschirm stand, und das nur auf deinem PC. Dann geht zum Beispiel: „Welche Seite mit dem roten Sofa hatte ich gestern offen?“. Private Fenster, Passwort-Manager und Passwortfelder werden nie aufgenommen. Standardmäßig ist es aus, nach 14 Tagen wird automatisch gelöscht, und du kannst jederzeit pausieren oder alles löschen.

## 1.188.0 – 2026-12-16

- **Keine AFK-Endlosschleife mehr:** Kam Nova im AFK-Modus nicht weiter, versuchte sie Schritt für Schritt dieselbe gesperrte Aktion und verbrauchte dabei Budget. Jetzt hält sie nach zwei Schritten ohne Fortschritt an und schreibt dir einen Bericht. Außerdem kann sie im AFK jetzt immer Notizen machen und „fertig“ sagen. Hast du den Schutzschild aus und „Rechte: alles“ an oder einen AFK ohne Zeitlimit gegeben, wird sie auch nicht mehr unnötig ausgebremst.
- **AFK mit Uhrzeit:** Sag „bin bis 22:50 weg“, dann weiß Nova, wann du zurück bist und wie viel Zeit sie hat. Bei viel Zeit arbeitet sie in Ruhe und gründlich, bei wenig Zeit bringt sie Begonnenes sauber zu Ende.
- **Denktiefe „extrem“:** `/denken extrem` lässt dein Gehirn auf seiner höchsten Stufe denken. Nova versteht dann erst, plant, setzt um, prüft und kontrolliert sich selbst. Das dauert länger und kostet mehr. Nur beim Programmieren: `/denken extrem coden`. Ausschalten: `/denken extrem aus`. Geht auch in den Einstellungen.
- **Gedanken in Ruhe lesen:** Novas Gedanken werden jetzt vollständig angezeigt. Scrollst du darin hoch, springt nichts mehr nach unten, und das Feld bleibt offen, auch wenn Nova schon antwortet.
- **Chat-Gedächtnis:** Nova weiß jetzt, was in deinen anderen Chats und im Entwickler-Team zuletzt lief. Passt etwas dazu, schlägt sie vor, dort weiterzumachen. Auf der leeren Startseite steht „Weitermachen, wo wir waren“ mit deinen letzten Chats. Mit `/chatvergessen <Titel>` (oder „vergiss den Chat …“) nimmst du einen Chat aus ihrem Gedächtnis. Der Chat selbst bleibt für dich sichtbar. Abschaltbar in den Einstellungen.
- **Neben-Novas – Nova teilt sich auf:** Bei mehreren größeren Aufgaben fragt Nova einmal: „Soll ich das parallel erledigen?“. Danach startet sie Neben-Novas mit eigenen Namen, die gleichzeitig arbeiten. Alle erscheinen zusammen in einem eigenen Fenster „Nova-Team“ (`/team`), außerhalb der App und auf den zweiten Bildschirm ziehbar. Jede hat dort nur ihren Verlauf und ein Eingabefeld für Text, Dateien und Bilder. Die Haupt-Nova verteilt die Aufträge, wartet auf die Ergebnisse und fügt sie zusammen. Einstellbar: fragen / immer / aus.
- **Fehler behoben:** Parallele Chats, also eigene Reiter, konnten beim automatischen Speichern deinen Haupt-Chat überschreiben. Außerdem wirkt eine geänderte Kraftstufe jetzt sofort und nicht erst nach einem Neustart.

## 1.187.0 – 2026-12-16

- **„Alles erlauben“ fragt jetzt wirklich nichts mehr:** Steht dein Rechte-Modus auf „alles“, kam bisher in zwei Fällen trotzdem die Rückfrage „Weitreichende Aktion“: wenn sich ein Programm seit dem letzten Start verändert hatte (z. B. nach einem Update) und bei Befehlen, die Zugangsdaten berühren. Beides läuft jetzt ohne Rückfrage durch und steht nur noch im Protokoll – auf dein eigenes Risiko, wie bei „alles“ vorgesehen. In „mittel“ und „streng“ fragt Nova weiter, während du weg bist (AFK) bleibt beides gesperrt, und Novas eigene Schlüssel bleiben immer tabu.

## 1.186.0 – 2026-12-16

- **Die weiße Fensterleiste ist weg:** Die Leiste oben am Nova-Fenster hat jetzt die Farbe der App und folgt deinem Design, ob hell, dunkel, ein Stil oder Nova Grand. Ohne Titeltext, nur noch die Knöpfe zum Minimieren, Maximieren und Schließen. Andocken und Größe-Ziehen funktionieren wie gewohnt.
- **Hilfe passend zu deiner Stufe:** Tippst du „/“ oder „/hilfe“, siehst du genau die Befehle, die du nutzen kannst, jeweils mit Erklärung. Premium-Befehle sind gekennzeichnet und erscheinen erst mit der passenden Stufe.
- **Bessere Fehlersuche:** Nova merkt sich einmal pro Woche einen technischen Steckbrief deines PCs: Prozessor, Grafikkarte samt Treiber, Mainboard, Datenträger, Bildschirme, Netzwerk-Adapter, Windows-Version und welcher Virenschutz aktiv ist. Kommt ein Fehler, sieht der Entwickler so gleich, ob es an der Technik oder am Virenschutz liegt. Seriennummern, MAC-Adressen, WLAN-Namen und IP-Adressen werden nie erfasst. Alles steht in der Datenschutzerklärung.
- **Freiwillige Fragen:** Ab und zu kann das Nova-Team dir eine kurze Frage stellen (z. B. wie du von Nova erfahren hast). Du antwortest oder tippst auf „Nein danke“, jede Frage kommt nur einmal.
- **Mehr Schutz für Geheimes:** Geheime Befehle wie das Codewort erscheinen nie mehr lesbar im Chat und werden nicht für die Pfeil-hoch-Taste gemerkt.

## 1.185.0 – 2026-12-16

- **Lokale Gehirne viel schneller:** Mit Ollama oder LM Studio antwortet Nova jetzt rund 2 Sekunden schneller – bei jeder einzelnen Anfrage. Windows hatte bisher immer erst eine falsche Adresse probiert.
- **Ladebildschirm beim Wechseln:** Muss ein Reiter erst etwas laden, zeigt Nova eine kleine, lustige Szene. Zum Beispiel prallen Werbe-Schilder am Schutzschild ab, eine Lupe jagt Käfer, oder die Gehirne reden reihum. Unter Design wählst du „Lustige Szenen“, „Schlicht“ oder „Aus“.
- **Nova Grand nach deinem Geschmack:** Unter Design wählst du, welche Knöpfe links in der Leiste stehen (z. B. KI-Rat, Adblocker, Musik, Telefon) und was die Status-Spalte rechts zeigt.
- **Werbeblocker auch im Browser:** Im Adblocker-Reiter baut Nova dir einen eigenen kleinen Werbeblocker für Edge und Chrome. Er sperrt Werbe-Adressen samt allen Unteradressen, kennt deutsche Werbedienste und blendet leere Werbeflächen aus. Im Test blockte er 122 statt 91 von 130 Werbe-Adressen. Dazu: Die Vorführ-Testseite war eingestellt und wurde ersetzt, und Novas eigene Liste geht beim Laden der großen Liste nicht mehr verloren.
- **Mehr Sicherheit:**
  - Bei Anrufen gilt jedes „nicht“ oder „nein“ wirklich als Nein. Vorher konnte „Sicher nicht“ als Ja verstanden werden.
  - Novas Browser öffnet nie deinen eigenen PC oder Geräte in deinem Heimnetz, auch nicht über getarnte Adressen oder Weiterleitungen.
  - Kaufen, Bezahlen und Nachrichten-Abschicken fragt immer vorher, auch per Enter-Taste.
  - Leitet die PC-Nova einen Anruf an deine Handy-Nova weiter, landet dein Schlüssel nie bei einem fremden Server.
  - Eingeschränkte Helfer kommen nicht mehr an gesperrte Werkzeuge.
- **Zuverlässiger:**
  - Klicks in Windows-Programmen werden bei einem Fehler nie doppelt ausgeführt.
  - Nova bleibt nach einer festgefahrenen Aufgabe nicht mehr im „gründlich denken“ hängen.
  - Der Schutz gegen Endlosschleifen greift wieder überall.
  - „Starte ein neues Gespräch“ startet kein Programm mehr.
  - In Nova Grand sind Fenster und Menüs nicht mehr durchsichtig.

## 1.184.0 – 2026-12-15

- **Nova bedient Webseiten jetzt viel schneller:** Nova hat einen eigenen Browser, den sie direkt steuert – ohne Bildschirmfotos und ohne deine Maus. Sie liest die Seite als kurze Liste und klickt oder tippt sofort. Eine Suche eintippen und die neue Seite laden dauert jetzt unter eine Sekunde, ein Klick etwa eine halbe. Mehrere Schritte (z. B. Formular ausfüllen und abschicken) erledigt sie in einem Rutsch. Der Browser läuft unsichtbar im Hintergrund; willst du zusehen oder dich irgendwo anmelden, sag „zeig mir den Browser“. Kaufen, Bestellen, Senden oder Löschen macht Nova nie ohne Nachfrage, und Passwörter oder Kartendaten liest sie nie aus.
- **Programme am PC reagieren schneller:** Klicks und Eingaben in Windows-Programmen dauern jetzt einen Bruchteil einer Sekunde statt bis zu einer Sekunde pro Schritt.
- **Nova ruft dich kostenlos an – über die Nova-App:** Wie ein WhatsApp-Anruf, ganz ohne Telefonanbieter. Dein Handy klingelt (auch bei gesperrtem Bildschirm), du nimmst ab und sprichst einfach mit Nova. Probier es mit „Testanruf“ in der Handy-App oder am PC unter Telefon. Damit auch die Nova am PC anrufen kann, trag dort einmal den Verbindungs-Link deiner Handy-App ein.
- **Neues App-Symbol auf dem Handy:** Die Nova-App zeigt jetzt die Nova-Kugel als Symbol.

## 1.183.0 – 2026-12-15

- **Neue Oberfläche zum Ausprobieren: „Nova Grand“:** Ein ganz anderes Aussehen im ruhigen Cockpit-Stil – dunkles Glas, feine türkise Linien. Links eine schlanke Leiste mit den wichtigsten Knöpfen, in der Mitte das Gespräch, rechts eine Status-Spalte mit großer Uhr, Gehirn, Autopilot, Kosten und PC-Auslastung. Die Seitenleiste klappt bei Bedarf als Menü heraus. Einschalten unter Design → „Oberfläche“ oder im Stil-Fenster oben rechts.
- **Die bisherige Oberfläche bleibt:** Sie heißt jetzt „Version 1“ und hat weiter alle Stile und Einstellungen. Du kannst jederzeit hin und her wechseln.
- **Eigenes Symbol für Nova Grand:** Mit Nova Grand bekommt das Fenster in der Taskleiste ein eigenes Symbol (türkiser Ring mit „N“). Auf der Design-Seite kann Nova dir auf Wunsch auch eine Desktop-Verknüpfung „Nova Grand“ mit diesem Symbol anlegen.

## 1.182.0 – 2026-12-15

- **Spracherkennung repariert:** Wer Nova keinen Spitznamen gegeben hat, bekam mit der genauesten Spracherkennung manchmal Wortsalat (Wörter doppelt, Sätze abgebrochen). Das ist behoben.
- **Weniger Grafikspeicher:** Die Spracherkennung braucht auf der Grafikkarte jetzt nur noch etwa halb so viel Speicher, bei gleicher Genauigkeit und gleichem Tempo. Das hilft vor allem, wenn nebenbei ein Spiel läuft.
- **Nova-Telefon – eine eigene, echte Nummer:** Steck einen USB-LTE-Stick mit Sprachfunktion und eigener SIM-Karte an (z. B. SIM7600 oder Quectel EC25). Nova findet ihn von selbst und kann dann ganz ohne Telefonie-Dienst anrufen und abnehmen: zuhören mit ihrer eigenen Spracherkennung, antworten mit ihrer eigenen Stimme. Links unter „Nova-Telefon“ siehst du Netz, Signal, Novas Nummer und alle Anrufe mit Mitschrift, „Testanruf an mich“ probiert es aus.
- **Sicher am Telefon:** Nova ruft nur deine eigene Nummer an, nie Notrufe, Sonder- oder Mehrwertnummern. Rufst du sie an, spricht sie mit dir, darf am Telefon aber nur nachsehen und nichts verändern, weil sich Rufnummern fälschen lassen. Alle anderen Anrufer landen auf Novas Anrufbeantworter, ihre Nachricht siehst du in der App.

## 1.181.0 – 2026-12-15

- **Nova hört nicht mehr mitten in großen Aufgaben auf:** Drehte sich Nova bei einem Schritt im Kreis, brach sie bisher mit „Ich habe hier angehalten …“ ab. Jetzt denkt sie an so einer Stelle zuerst gründlich nach. Hilft das nicht, übernimmt ein anderes eingerichtetes Gehirn mit frischem Blick und arbeitet weiter. Warten, zum Beispiel bis ein Download fertig ist, gilt nicht mehr als Kreis.
- **Noch schneller, weniger Ballast:** Nova schickt bei jeder Anfrage nur noch die Werkzeuge voll mit, die du wirklich brauchst. Die seltenen stehen in einer kurzen Liste und werden bei Bedarf nachgeholt. Jede Anfrage ist dadurch etwa zwei Drittel kürzer.
- **Sofort erledigt:** „Öffne Steam“, „mach Spotify auf“, „wie spät ist es“ oder „welcher Tag ist heute“ erledigt Nova jetzt ohne Denkpause.
- **Adblocker zum Zusehen:** Im Adblocker-Reiter gibt es eine Live-Demo. Nova fragt nacheinander bekannte Werbe- und Tracker-Adressen ab, und du siehst Zeile für Zeile, wie jede ins Leere läuft. Dazu kannst du zwei öffentliche Testseiten voller Werbung öffnen und selbst sehen, dass die Werbeflächen leer bleiben.

## 1.180.0 – 2026-12-15

- **Deutlich schneller – der Gehirn-Autopilot:** Nova erkennt jetzt bei jeder Nachricht, was du willst (plaudern, schreiben, programmieren, PC bedienen, recherchieren, nachdenken), und denkt nur so lange nach, wie es nötig ist. Kurze Fragen und Alltagsaufträge beantwortet sie sofort statt nach einer langen Denkpause, beim Programmieren denkt sie weiter gründlich. Ein- und ausschalten kannst du das links in der Seitenleiste unter „Autopilot“.
- **Springt ein, wenn ein Gehirn ausfällt:** Ist bei einem Gehirn der Schlüssel ungültig, das Guthaben leer oder der Anbieter überlastet, wechselt Nova von selbst auf ein anderes eingerichtetes Gehirn und beantwortet deine Nachricht dort. Früher kam nur eine Fehlermeldung.
- **Mails in Sekunden, fertig zum Abschicken:** Sag zum Beispiel „Schreib eine Mail an tom@beispiel.de, dass ich morgen später komme“. Du siehst die Mail live entstehen, danach liegt sie als Entwurf im Chat. Empfänger, Betreff und Text kannst du noch ändern. Abgeschickt wird erst, wenn du auf „Senden“ drückst.
- **Lange Texte viel schneller:** Bei langen Texten (z. B. „16 Seiten“) plant Nova erst die Gliederung und schreibt dann alle Abschnitte gleichzeitig statt nacheinander.
- **Zusehen, während Nova schreibt:** Schreibt Nova Code oder eine Datei, läuft der Text jetzt schon beim Entstehen im Chat mit, statt dass man sekundenlang nichts sieht. Ist das Live-Fenster offen, tippt er dort wie von Geisterhand mit. Sag einfach „zeig mir live, was du machst“.
- **Arbeitet diskret:** Nova erledigt Aufgaben jetzt möglichst, ohne deine Maus und Tastatur zu übernehmen. So kannst du nebenbei weiterspielen oder schreiben.
- **Auf Wunsch eine Gegenprüfung:** Unter „Gegenprüfung“ (Seitenleiste) kannst du einstellen, dass ein anderes Gehirn Novas Arbeit prüft, z. B. bei Programmier-Aufgaben. Findet es echte Fehler, bessert Nova nach. Das kostet einen Zusatz-Aufruf und ist deshalb erst einmal aus.
- **Ein „Danke“ kostet nichts mehr:** Auf ein reines Danke antwortet Nova sofort selbst, ohne ihr Gehirn zu fragen.
- **Virenscanner mit echten Begründungen:** Statt Textbausteinen steht bei jedem Fund, was konkret auffällt, zum Beispiel die genaue Zeile in einem Skript oder womit eine echte PDF-Datei beginnen müsste. Bei Programmen sieht Nova nach, was wirklich drinsteckt: wer es gebaut hat, was es kann (zum Beispiel aus dem Internet laden oder Tasten mitlesen), welche Internet-Adressen es enthält und was es sein könnte. Mit „Zerlegen“ siehst du das ausführlich.
- **Virenscanner: viel weniger Fehlalarme:** Namen wie „Codegenerator“ oder „libraryloader“ gelten nicht mehr als verdächtig. Digital signierte Programme, der echte Windows Defender und Novas eigene Dateien werden nicht mehr gemeldet. Dieselbe Datei an mehreren Orten erscheint nur noch einmal, mit der Liste aller Fundorte. Quarantäne und Löschen gelten dann für alle Kopien.
- **Ladebildschirm passend zum Tag:** Vor Weihnachten schneit es, an Silvester gibt es Feuerwerk, an Ostern Eier und Blumen. Dazu kommen Feiertage deines Landes, zum Beispiel der Tag der Deutschen Einheit oder der Independence Day. Sonst zeigt er die Jahreszeit, mit wechselnden Grüßen. Einstellbar unter Design → Ladebildschirm.
- **Nova versteht dich besser:** Mit Grafikkarte nimmt Nova jetzt die genaueste Spracherkennung, die schon auf deinem PC liegt. Bisher lief bei vielen das mittlere Modell aus der Grundeinstellung. Gemessen macht die beste Stufe etwa halb so viele Fehler und ist genauso schnell. Einstellen kannst du das weiter unter „Genauigkeit der Transkription“, neu gibt es dort „Automatisch“.
- **Schneller beim ersten Sprechen:** Die Spracherkennung lädt jetzt schon, während du die Sprechtaste hältst. Bisher wartete der erste Satz nach dem Start ein bis drei Sekunden länger.
- **Keine seltsame „Weitermachen“-Karte mehr nach Gesprächen:** Wurde Nova neu gestartet, während du im Sprachmodus mit ihr geredet hast, bot sie danach an, „weiterzumachen“, und arbeitete dann an etwas ganz anderem. Gesprochenes ist ein Gespräch, keine Aufgabe. Diese Karte kommt jetzt nur noch für getippte Aufträge.

## 1.179.0 – 2026-12-13

- **Nova hört nicht mehr grundlos mitten in der Arbeit auf:** Bei Aufgaben am Bildschirm hielt Nova jedes neue Foto für eine Wiederholung und brach nach ein paar Schritten mit „ich drehe mich im Kreis“ ab, auch im AFK-Modus. Jetzt erkennt sie, wenn sich etwas tut, und arbeitet weiter. Dreht sich ein Schritt wirklich im Kreis, lässt sie nur diesen einen weg und macht anders weiter.
- **Handy-App: Updaten ohne „502 Bad Gateway“:** Beim Aktualisieren der Cloud-Nova kam bisher minutenlang eine Fehlerseite. Jetzt startet Nova kurz neu und ist nach ein paar Sekunden wieder da. Die Seite lädt sich von selbst neu, sobald sie wieder antwortet.
- **Aufbau & Chat selbst einstellen:** Auf der Design-Seite gibt es einen neuen Bereich. Dort stellst du ein, ob die Seitenleiste links oder rechts steht und wie breit sie ist, wie breit der Chat wird (bis zur ganzen Breite), ob Novas Antworten in Blasen oder schlicht ohne Kasten erscheinen, ob deine Nachrichten rechts oder links stehen, ob Novas Gesicht neben den Antworten erscheint und ob sich etwas bewegt. Du kannst Nova auch einfach sagen, was sie umstellen soll.
- **Sparmodus zum Einstellen:** In der Kosten-Karte links wählst du Aus, Sanft, Ausgewogen oder Stark. Nova schickt bei langen Aufgaben nicht mehr jeden alten, längst erledigten Zwischenschritt immer wieder vollständig mit. Sie verdichtet ihn, aber nur, wenn das wirklich Geld spart. Die letzten Schritte, deine Nachrichten und ihre Antworten bleiben vollständig, die Arbeit wird also nicht schlechter. Darunter siehst du, wie viel schon gespart wurde. Bei einer langen Programmier-Aufgabe sind das je nach Gehirn etwa 12 bis 55 Prozent der Eingabekosten.

## 1.178.0 – 2026-12-12

- **„Hey Nova“ ist jetzt von Anfang an dabei:** Sag „Hey Nova“, dann kommt Nova nach vorne und hört zu – auch wenn sie gerade zu ist. Das erkennt Windows direkt auf deinem PC, nichts geht ins Internet. Wer das nicht möchte: `/wachwort aus`. Hattest du es schon ausgeschaltet, bleibt es aus.
- **Wachwort repariert:** Nova konnte den Lauscher für „Hey Nova“ bisher nicht selbst starten. Er lief nur nach einer neuen Windows-Anmeldung. Jetzt startet er mit Nova.
- **Deinstallieren räumt wieder auf:** Das Aufräumen nach dem Deinstallieren startete bisher gar nicht. Jetzt läuft es an.
- **Weniger Umwege bei kleinen Aufgaben:** Selbstprüfung und Auftrags-Mappe gibt es nur noch bei großen Aufträgen. Bei einer kurzen Frage oder ein paar Klicks legt Nova keine Mappe mehr an und prüft nicht doppelt – das spart Zeit.

## 1.177.0 – 2026-12-12

- **Deutlich schneller bei Aufgaben am Bildschirm:** Klickt sich Nova durch ein Programm (z. B. Steam), schickte sie bisher bei jedem Schritt alle früheren Bildschirmfotos erneut an ihr Gehirn mit – nach ein paar Klicks über eine Million Zeichen pro Schritt. Jetzt geht nur noch das neueste Foto mit. Ältere werden durch einen kurzen Hinweis ersetzt; Bilder, die du selbst schickst, bleiben.
- **Ein Schritt weniger pro Klick:** Nach einem Mausklick liefert Nova das neue Bildschirmfoto gleich mit, statt danach extra eines zu machen. Beim Tippen und bei Tastenkürzeln geht das auf Wunsch auch.
- **Schlankere Grundanweisung:** Die Zusammenfassungen deiner letzten Gespräche gehen nur noch gekürzt bei jeder Anfrage mit. Die Einzelheiten findet Nova bei Bedarf weiterhin in ihrem Gedächtnis.

## 1.176.0 – 2026-12-12

- **Rückfragen ganz abschaltbar – auf eigenes Risiko:** Nova fragte bisher auch mit Vollzugriff noch nach, sobald fremder Inhalt im Gespräch war (Webseite, Mail, Chat, Text vom Bildschirm), zum Beispiel schon beim Minimieren eines Fensters. Das kannst du jetzt abstellen:
  - in den Einstellungen unter „Sicherheit“ → „Schutzschild“ → „Aus“,
  - mit dem Befehl `/schutzschild aus`,
  - oder direkt in so einer Rückfrage mit „Immer erlauben“; Nova fragt dann noch einmal, ob du das wirklich willst.
  Danach fragt Nova nicht mehr nach – du trägst das Risiko. Gibt eine fremde App oder eine fremde Telegram-/Discord-Nachricht den Auftrag, oder bist du gerade weg, bleibt der Schutz trotzdem an. Einschalten geht jederzeit wieder mit `/schutzschild an`.
- **Korrigiert:** Der Regler „Rechte-Modus“ (Streng / Mittel / Alles) in den Einstellungen hat bisher nichts verstellt, obwohl die Bestätigung kam. Jetzt wirkt er wirklich.

## 1.175.0 – 2026-12-12

- **Benutzernamen ändern:** Mit `/benutzername` siehst du deinen Benutzernamen, mit `/benutzername NeuerName` änderst du ihn (zum Beispiel `/benutzername Nachteule_7`). Das geht im Chat der App genauso wie im Terminal. Nova prüft wie beim ersten Start, ob der Name noch frei ist. Hilfreich, falls beim ersten Start versehentlich etwas wie „Hallo“ als Name gespeichert wurde.
- **Ehrlicher Datenschutz-Hinweis:** Beim ersten Start steht jetzt klar getrennt da, was Nova immer an den Entwickler sendet (z. B. Benutzername, Version, grobe Hardware – nie Name, IP oder Gespräche) und was nur mit deiner Zustimmung dazukommt (z. B. dein Spitzname). Gesendet wird genau dasselbe wie vorher – nur ehrlich beschrieben.
- **Korrigiert:** Interne Testläufe zählten in der Nutzer-Übersicht des Entwicklers als echte Nutzer.
- **Robuster:** Nova-interne Selbsttests starten jetzt auch ohne Konsolenfenster zuverlässig.

## 1.174.0 – 2026-12-12

- **NVIDIA (Nemotron) läuft wieder:** NVIDIA hat die beiden Nemotron-Modelle, die Nova bisher angeboten hat, im Herbst abgeschaltet – deshalb kam bei Nemotron nur noch eine Störung. Nova nutzt jetzt die neuen Modelle „Nemotron 3.5 Super“ (Standard) und „Nemotron 3.5 Lightning“ (schneller) und stellt eine alte Einstellung beim Start von selbst um. Mit einem echten NVIDIA-Schlüssel ausprobiert, auch mit Werkzeugen.
- **Abgeschaltete Modelle werden erkannt:** Schaltet ein Anbieter ein Modell ab, sagt Nova das jetzt klar und bittet dich, unter „Gehirn“ ein anderes zu wählen – statt einer allgemeinen Störung.
- Die Sprach-Einstellungen zeigen jetzt verständliche Namen statt technischer Werte (z. B. ‚Beste – ideal mit Grafikkarte‘ statt ‚large-v3-turbo‘).

## 1.173.0 – 2026-12-12

- **Gemini und NVIDIA (Nemotron) funktionieren wieder:** Beide Gehirne lehnten Novas Anfragen ab – Gemini sogar jede einzelne, Nemotron ab dem ersten Werkzeug im Gespräch – und Nova zeigte dann immer nur „Störung“. Ursache waren Kleinigkeiten in der Art, wie Nova ihre Werkzeuge beschreibt und frühere Werkzeug-Schritte mitschickt; beides ist jetzt so, wie diese Anbieter es verlangen.
- **Klarere Fehlermeldungen bei allen Gehirnen:** Lehnt ein Anbieter eine Anfrage ab oder kennt er das eingestellte Modell nicht, sagt Nova jetzt genau das (mit Fehlernummer) und was du tun kannst – statt einer allgemeinen „Störung“. Auch im Protokoll steht der Fehler jetzt lesbar drin.

## 1.172.0 – 2026-12-12

- **Falsches Modell bei manchen Gehirnen behoben:** Bei OpenRouter, Groq, Grok, Strata, Mammouth, NVIDIA und IONOS stand in der Gehirn-Auswahl fälschlich „claude-opus-5-5“ als Modell.
  - Schlimmer noch: Hast du bei einem dieser Gehirne ein Modell gewählt, hat Nova im Hintergrund das Modell von Claude verstellt. Bis zum nächsten Neustart lief Claude dann mit einem falschen Modell.
  - Jetzt hat jedes Gehirn sein eigenes Modell, und deine Wahl gilt sofort.
- **Ruhigerer erster Start:** Bisher kamen beim allerersten Öffnen vier Fenster nacheinander, mitten über der Einrichtung. Jetzt richtest du zuerst in Ruhe dein Gehirn ein.
  - „Darf Nova etwas senden?“ fragt Nova erst danach.
  - Alter und „Mit Windows starten?“ fragt Nova erst nach der ersten fertigen Antwort.
- **Kein Benutzername „Hallo“ mehr:** Beim ersten Start wurde die allererste Nachricht als Benutzername gespeichert, auch ein einfaches „Hallo“ oder „Wie geht es dir?“. Jetzt erkennt Nova Begrüßungen und Fragen und bittet freundlich um einen echten Spitznamen. Ohne Schlüssel sagt Nova danach ehrlich, dass er noch fehlt, statt „Jetzt kann es losgehen“.
- **„Alles erlauben“ nur nach Bestätigung:** Der Schalter in der Seitenleiste schaltet alle Rückfragen ab. Bisher reichte dafür ein einziger, auch versehentlicher Klick. Jetzt fragt Nova vorher kurz nach. Ausschalten geht weiterhin sofort.
- **Kleinere Aufräumarbeiten:**
  - Kurze Nachrichten wie „Hallo“ brechen in der Sprechblase nicht mehr mitten im Wort um.
  - „Schlüssel fehlt“ steht nicht mehr dreimal gleichzeitig da.
  - Die Einrichtung zeigt kein „aktiv“ mehr bei einem Gehirn ohne Schlüssel.
  - Der Schlüssel-Hinweis im Chat ist übersichtlicher.
  - Novas eigene Stimme hat jetzt einen kurzen Infotext mit richtigen Umlauten.
  - Stimmen, die sich in der fertigen App gar nicht einrichten lassen (Piper alt, Kokoro), stehen nicht mehr in der Auswahl.
- **Korrigiert – Umlaute brachten Befehle zum Absturz:** Wenn ein Windows-Programm, das Nova im Hintergrund aufruft (zum Beispiel beim Herunterfahren, bei der Prozessliste, beim 3D-Slicer oder beim Nachinstallieren), eine Meldung mit „ü“, „ä“ oder „ö“ ausgab, konnte der ganze Schritt mit einem Fehler abbrechen. Jetzt liest Nova solche Ausgaben robust – ein unlesbares Zeichen wird höchstens zu einem Fragezeichen.

## 1.171.0 – 2026-12-12

- **Nova startet viel schneller:** Bisher hat sich die KI-App bei jedem Start erst einmal komplett ausgepackt – das dauerte rund 6 Sekunden, bevor überhaupt ein Fenster kam. Jetzt liegt Nova einmal fertig ausgepackt in deinem Benutzerordner, und die KI-App.exe auf deinem Desktop ist nur noch ein winziger Starter. Das Fenster ist dadurch in etwa einer Sekunde da. Deine Einstellungen, Gespräche und Dateien bleiben genau dort, wo sie sind.
- **Einmalig beim ersten Start nach diesem Update:** Nova richtet sich neu ein und lädt dafür das Programm herunter (mit Fortschrittsfenster, je nach Internet ein bis zwei Minuten). Es wird nur installiert, was nachweislich vom Entwickler unterschrieben ist.
- **Neuer Ladebildschirm:** Er sieht jetzt bei jedem Start ein bisschen anders aus – andere Farben, ein anderes Material für das Nova-Zeichen (Glas, Metall, Neon, Matt, Holografie oder Kristall) und andere Formen der Lichtwellen. Er bleibt nur so lange, wie Nova lädt – auf einem schnellen PC also ganz kurz. Unter Design → Grundlook kannst du ihn länger stehen lassen (2, 4 oder 8 Sekunden), wieder klassisch einstellen oder dir vorab ansehen.
- **Updates und Zurückwechseln:** Ein Update lädt das neue Programm und prüft wie bisher die Unterschrift des Entwicklers. Die vorige Version bleibt erhalten – mit /zurueck wechselst du sofort zurück, ganz ohne neuen Download.
- **Hinweis Handy-Kamera:** Wenn du die Windows-Firewall für die Handy-Kamera freigegeben hast, fragt Nova nach einem Update einmal neu nach dieser Freigabe.
- **Korrigiert – kein falscher Absturz-Hinweis mehr:** Wurde der PC heruntergefahren, während Nova lief, hielt Nova das beim nächsten Start für einen Absturz und bot das Browser-Fenster statt des App-Fensters an. Jetzt fragt sie nur noch, wenn das Fenster wirklich nicht aufgehen konnte.
- **Korrigiert – Gespräch nach einem Neustart wieder nutzbar:** Wurde Nova mitten in einer Aufgabe beendet (zum Beispiel weil der PC ausging), konnte das Gespräch danach mit einer Fehlermeldung des Modells hängen bleiben. Nova schließt die unterbrochenen Schritte jetzt selbst sauber ab und macht normal weiter.

## 1.170.0 – 2026-12-11

- **Nova versteht dich viel besser:** Für Sprachnachrichten, Mitschnitte und den Sprachmodus gibt es die neue Qualitätsstufe „beste“ (Whisper large-v3-turbo).
  - Bei deutschen Hörbuch-Aufnahmen machte sie im Test rund dreimal weniger Fehler als die bisherige Google-Erkennung (etwa 5 % statt 17 %). Bei typischen Befehlen an Nova war es ein Drittel weniger.
  - Den Namen „Nova“ und deinen Spitznamen kennt sie vorab. Aus „Hey Nova“ wird nicht mehr „Hannover“.
- **Blitzschnell mit Grafikkarte:** Hast du eine NVIDIA-Grafikkarte, rechnet die Erkennung darauf, etwa 30-mal schneller als Echtzeit. Zehn Sekunden Sprache sind in rund einer Drittelsekunde erkannt.
  - Die nötige NVIDIA-Bibliothek (553 MB) lädst du einmalig mit „/sprache gpu laden“.
  - Ohne Grafikkarte läuft alles wie bisher auf dem Prozessor.
  - Im Sprachmodus siehst du weiterhin sofort den schnellen Vortext, der genaue Text folgt direkt danach.
- **Novas eigene Stimme:** Wähle „Nova (eigene Stimme)“ unter Stimme oder sag „/stimme nova“. Zur Wahl stehen Kerstin (weiblich) und Thorsten (männlich).
  - Sie klingt natürlich, läuft komplett offline, ohne Konto und gratis.
  - Sie gilt überall, wo Nova spricht: Vorlesen, Sprachmodus und Anrufe.
  - Beim ersten Einschalten wird die Stimme einmalig geladen (~63 MB, mit Fortschrittsanzeige). Danach ist sie sofort da.
  - Nova rechnet sie mit einer eigenen Sprach-Engine, ganz ohne Zusatzprogramm. Ein Satz ist in Bruchteilen einer Sekunde fertig.
- **Anrufe mit Novas Stimme:** Ist Novas eigene Stimme eingestellt, spricht Nova auch am Telefon (Vonage) mit ihr statt mit der Ansagestimme. Das klappt, wenn der Anruf über deinen PC läuft.
- **Etwas flotter:** Die App prüft die Stimmen nicht mehr bei jeder Kleinigkeit neu.

## 1.169.0 – 2026-12-11

- **Schneller bei Recherchen:** Will Nova für eine Antwort mehrere Dinge auf einmal nachschlagen – zum Beispiel drei Webseiten lesen, mehrere Dateien öffnen oder das Wetter und eine Suche zugleich –, erledigt sie das jetzt gleichzeitig statt nacheinander. Bei drei Seiten wartest du damit ungefähr so lange wie bisher für eine. Das gilt nur fürs reine Nachschlagen und Lesen: Alles, was am PC etwas verändert oder bei dem Nova dich fragt, macht sie weiterhin Schritt für Schritt. Im Rechte-Modus „streng“ bleibt alles wie gewohnt nacheinander.

## 1.168.0 – 2026-12-11

- **Andere Apps dürfen mehr – wenn du es erlaubst:** Unter „Geteilte Werkzeuge“ erstellst du jetzt selbst Zugänge für andere Programme auf deinem PC. Neben „Fragen“ und „KI-Werkstatt“ gibt es zwei weitergehende Rechte: „Arbeitsordner“ (die App darf Nova Aufträge mit Dateien im Arbeitsordner geben – ohne Internet und ohne Befehle) und „PC steuern“ (Aufträge mit Novas Werkzeugen). Vor so einem Recht warnt Nova dich deutlich. Auch dann gilt: Alles, was am PC etwas verändert, musst du einzeln erlauben – bist du nicht da, wird es gesperrt. Einen laufenden Auftrag kannst du jederzeit stoppen, jeden Zugang widerrufen. Nova selbst kann solche Rechte nie vergeben.
- **3D-Druck bis zum Drucker:** Nova kann ein 3D-Modell jetzt selbst „slicen“ (mit PrusaSlicer oder SuperSlicer, falls installiert) – mit Schichthöhe, Füllung und Stützen – und sagt dir Druckzeit und Filamentverbrauch. Hast du einen Drucker mit OctoPrint oder Klipper im Heimnetz, richtest du ihn mit „=drucker <Adresse> [Schlüssel]“ ein. Dann kann Nova den Druckerstatus zeigen, die Datei hochladen und – nur nach deinem ausdrücklichen Ja – den Druck starten.
- **Rechnungen direkt aus dem PDF:** Gib Nova einfach die PDF-Rechnung – sie liest Betrag, Fälligkeit, IBAN und Verwendungszweck jetzt direkt aus der Datei. Bei eingescannten Rechnungen (nur ein Bild) schaut sie wie bisher mit der Bilderkennung hin. Bezahlt wird weiterhin nie etwas automatisch.
- **Dark-Web-Quellen finden:** Nova kann jetzt im offenen Verzeichnis Ahmia nach .onion-Seiten suchen – über das normale Internet, ohne eine dieser Seiten zu öffnen. Ahmia filtert Missbrauchs-Inhalte heraus. Eine .onion-Seite selbst ruft Nova nur über Tor ab und fragt dich vorher, mit genau der Adresse.

## 1.167.1 – 2026-12-11

- **Kein Anhalten nach 240 Schritten mehr:** Bei manchen älteren Installationen stand in den Einstellungen noch die frühere Grenze von 60 Werkzeug-Schritten pro Nachricht. Dann hörte Nova nach 4 × 60 Schritten auf und wartete auf „weiter“ – auch im AFK-Modus, wo niemand da ist, der das schreibt. Diese alte Grenze wird jetzt ignoriert: Nova arbeitet, bis die Aufgabe fertig ist. Bremse bleibt nur die Erkennung, wenn sie sich im Kreis dreht – und dein Stopp-Knopf.

## 1.167.0 – 2026-12-11

- **Hell und Dunkel bei jeder Design-Vorlage:** Der Hell/Dunkel-Knopf oben wirkt jetzt bei allen Vorlagen – auch bei Pastell, Papier oder Sonne kannst du auf Dunkel stellen, und dunkle Vorlagen wie Hacker oder Dracula gibt es auch hell. Nova baut dafür eine passende Fassung in denselben Farbtönen, mit gut lesbarer Schrift. „Automatisch“ zeigt die Vorlage so, wie sie gedacht ist.
- **Werkzeuge als eigenes Fenster:** Im Kopf jedes Werkzeugs gibt es einen neuen Knopf „In eigenem Fenster öffnen“. Das Werkzeug läuft dann in einem eigenen Programmfenster neben Nova – zum Beispiel der KI-Rat mit eigenem Chat oder der Virenscanner.
- **Hintergrund-Modus kann jetzt Programme bedienen:** Ist der Hintergrund-Modus an, klickt und tippt Nova in Programmen, ohne deine Maus oder Tastatur zu benutzen und ohne ein Fenster nach vorne zu holen – du kannst ungestört weiterspielen oder -schreiben. Danach schaut sie nach, ob es angekommen ist (manche Spiele nehmen solche Eingaben nicht an – dann sagt sie es dir).
- **Neu: Discord-Sicherung.** Nova hält eine lokale Kopie aller Discord-Nachrichten, die dein Nova-Bot sehen kann, und schaut alle 15 Minuten selbst nach Neuem (einstellbar, abschaltbar). In der Seitenleiste unter „Kommunikation“ blätterst und suchst du darin – auch offline. Neue Nachrichten bekommen ein Abzeichen; auf Wunsch meldet Nova sie im Chat.
- **Aufgeräumte Menüs:** „/“ zeigt nur noch echte Befehle. Alles zum Einrichten und Anmelden (Gehirn, Discord, Telegram, Handy, Anrufe, Plugins, Stimme …) hat jetzt ein eigenes Menü mit „=“ – tipp einfach „=“ ins Eingabefeld. Die alten Schreibweisen mit „/“ funktionieren weiter. Die Seitenleiste ist neu sortiert (Schutzwächter bei Sicherheit, Tagesbrief bei Wissen).
- **Korrigiert:** Der Knopf „Discord-Community“ öffnete die Bot-Einrichtung statt der Nova-Gemeinschaft.

## 1.166.0 – 2026-12-11

- **Reiter oben:** Über dem Chat steht jetzt eine Reiterleiste – wie „Chat“ und „Code“ oben in Claude. Dort wechselst du zwischen dem normalen Chat, weiteren parallelen Chats und Anwendungen wie KI-Rat oder Entwickler-Team. Was gerade arbeitet, hat einen pulsierenden Punkt.
- **Eigene Reiter mit eigenem Symbol:** Mit „+“ startest du einen neuen Chat, heftest eine Anwendung an oder legst einen eigenen Reiter an (Name und Symbol frei wählbar). Nova kann das auch für dich – sag z. B. „Leg mir einen Reiter für den KI-Rat mit Roboter-Symbol an“.
- **Läuft nebenher weiter:** KI-Rat, Proben, Musik und Automaton bekommen ihren eigenen Chat. Dein normaler Chat bleibt frei, und du kannst oben jederzeit hin- und herwechseln.
- **Werkzeuge im Chat:** Jedes Werkzeug lässt sich jetzt auch direkt im Chat zeigen (neuer Knopf im Werkzeug-Kopf) – über dem Eingabefeld, der Chat bleibt sichtbar. Daneben gibt es weiter den Seitenreiter und die ganze Seite.
- **Erfahrungsstufen:** Oben wählst du Anfänger, Fortgeschritten, Experte oder Automatisch. Als Anfänger erklärt Nova einfach und Schritt für Schritt, und die Seitenleiste zeigt nur die wichtigsten Werkzeuge. Wenn du sicher wirst, schlägt Nova dir die nächste Stufe vor – umgestellt wird erst nach deinem Ja. Deine Rechte ändern sich dabei nie.
- **Ehrliche Nova:** Nova sagt offen, was sie ist und kann, was etwas kostet und welche Daten wohin gehen – und erklärt dir allgemeine Fragen zu KI verständlich.

## 1.165.0 – 2026-12-11

- **Entwickler-Team, wenn eine KI ausfällt:** Geht ein Gehirn nicht (Fehler, Limit, leeres Guthaben, keine Antwort), übernimmt automatisch die nächstbeste passende KI – und die ausgefallene bekommt in diesem Lauf keine Aufgaben mehr. Auf der Karte steht, wer übernommen hat.
- **Mehrere Durchläufe:** Planer und Architekt können eine Aufgabe 1- bis 5-mal bearbeiten – jedes Mal aus einem anderen Blickwinkel (Grundlage, kritisch, Praxis, Alternativen, Tiefe) und auf den vorigen aufbauend. So wird der Plan breiter und genauer.
- **Was das Team darf:** nur Text · Dateien lesen · Dateien schreiben mit Erlaubnis · Dateien schreiben ohne Nachfrage (nach den AFK-Regeln: nur neue Dateien im Arbeitsordner, nichts überschreiben oder löschen).
- **Ober-Direktorin:** Auf Wunsch prüft eine zweite Nova nach jeder Phase die Arbeit, gibt klare Anweisungen für die nächste Phase und am Ende ein ehrliches Urteil.
- **KI-Apps auf deinem PC arbeiten mit:** Im Entwickler-Team sucht Nova (nur wenn du es willst) nach KI-Apps wie Claude, OpenCode, FreeBuff, Codex oder ChatGPT. Du hakst an, welche sie benutzen darf. Sie öffnet sie auf Wunsch gleich groß nebeneinander, und Apps mit Kommandozeilen-Modus (z. B. Claude, OpenCode) übernehmen Teilaufgaben – jede in einem eigenen, leeren Ordner, ohne Shell und ohne Novas Schlüssel. Die Ergebnisse setzt das Team zusammen; mit „Live zusehen“ läuft je App ein Fenster mit.
- **Neu: Schutzwächter.** Nova beobachtet laufend deinen PC. Ist er länger am Anschlag, tritt sie kürzer; bei kritisch vollem Arbeitsspeicher beendet sie ihre eigenen Zusatz-Programme. Droht ein Schaden (Hitze, leerer Akku, volles Systemlaufwerk), warnt sie – und fährt den PC auf Wunsch mit sichtbarem, abbrechbarem Countdown herunter. Schadsoftware, die Windows Defender nicht entfernen konnte, oder bekannte Malware in Downloads kann sie selbst stoppen und in die (umkehrbare) Quarantäne legen. Alles in den Einstellungen ein- und ausschaltbar und einstellbar; Herunterfahren und Selbst-Eingreifen sind anfangs aus.

## 1.164.0 – 2026-12-11

- **Neu: Handy & PC live.** Koppel die Nova am PC mit deinem Handy (Seitenleiste → System & Ansicht → „Handy & PC live“ → „Kopplung starten“, dann den QR-Code mit dem Handy scannen). Auf dem Handy siehst du live, was Nova am PC gerade macht – jede Antwort und jeden Arbeitsschritt – und kannst eingreifen: ihr etwas sagen, sie sofort umlenken („Sofort“) oder stoppen.
- **Auf Wunsch auch den Bildschirm:** Ein Schalter zeigt dir den PC-Bildschirm live auf dem Handy. Solange er geteilt wird, hat das Nova-Fenster am PC einen roten Rahmen.
- **Und umgekehrt:** Läuft auf dem Handy eine eigene Nova, verbindest du sie mit dem Link vom PC. Dann sieht der PC live, was die Handy-Nova macht, und kann ihr Aufträge geben.
- **Sicher:** Das Ganze funktioniert nur in deinem eigenen WLAN und nur mit dem geheimen Schlüssel aus dem QR-Code; „Neuer Schlüssel“ macht alte Links sofort ungültig. Beim ersten Mal fragt Windows, ob Nova im Heimnetz erreichbar sein darf – „Private Netzwerke“ erlauben.

## 1.163.0 – 2026-12-10

- **Dein eigenes Bild als Hintergrund:** Unter Design → „Hintergrundbild“ ziehst du einfach ein Foto vom PC hinein (oder klickst auf „Vom PC wählen …“). Du entscheidest, ob es hinter der ganzen App oder nur hinter dem Chat liegt, und machst es mit dem Schleier-Regler dunkler, damit der Text gut lesbar bleibt. Große Fotos werden automatisch passend verkleinert.
- **Nova malt selbst:** Sag z. B. „Mal mir einen ruhigen Sonnenuntergang am Meer“ – Nova malt das Bild sofort selbst, ganz ohne Internet, und zeigt es im Chat. Auf Wunsch nimmt sie es direkt als Hintergrund. Alle ihre Bilder findest du auf der Design-Seite unter „Bilder von Nova“ – ein Klick, und es ist dein Hintergrund.
- **Nova malt live in Paint:** Sag „Mal mir ein Segelboot in Paint“, und Nova öffnet Windows-Paint und malt das Bild vor deinen Augen Strich für Strich – mit Bleistift und den Paint-Farben. Vorher fragt sie kurz nach. Bewegst du währenddessen die Maus oder klickst woanders hin, hört sie sofort auf. Das fertige Bild wird gespeichert, und Paint bleibt offen, falls du weitermalen willst.
- **Nova kann die ganze Oberfläche umgestalten:** Sie kennt jetzt jeden Teil der App (Seitenleiste, Kopfzeile, Sprechblasen, Eingabefeld, Knöpfe …) und kann ihn auf Wunsch gezielt verändern – z. B. „Mach die Sprechblasen runder“ oder „Gib der Seitenleiste einen Farbverlauf“.
- **Kleinigkeit:** Die Design-Seite springt nach einer Änderung nicht mehr ganz nach oben.

## 1.162.0 – 2026-12-10

- **Nova ist viel schneller da:** Der Startbildschirm verschwindet, sobald Nova bereit ist (statt fest 5 Sekunden), und Nova lädt beim Start nichts mehr, was sie erst später braucht.
- **Schnellere erste Antwort:** Vor der ersten Nachricht hat Nova unnötig nach einer Grafikkarte für die lokalen Stimmen gesucht – das kostete bis zu 2 Sekunden. Jetzt kommt das erste Wort nach gut einer Sekunde.
- **Neu: Denk-Tiefe „automatisch“** (Standard bei DeepSeek): Einfache Fragen beantwortet Nova sofort, bei kniffligen Aufgaben – begründen, vergleichen, planen, rechnen, Code – denkt sie vorher nach. Mehr Tiefe, ohne Alltagsfragen langsamer zu machen. Umstellen im Modell-Menü oben.
- **Neu: Gedanken live:** Während Nova nachdenkt, siehst du ihre Gedanken sofort klein in der Antwort; sie klappen zu, sobald die Antwort beginnt (zum Nachlesen aufklappbar).
- **Kleinigkeit:** Bei schmalem Fenster mit offenem Werkzeug-Panel überdeckt nichts mehr die Kopfzeile.
- **Telegram: Fotos und Sprachnachrichten.** Du kannst Nova vom Handy jetzt auch Sprachnachrichten schicken (sie hört sie an und schreibt zur Kontrolle oben hin, was sie verstanden hat) und Fotos (sie schaut sie sich an – mit Bildunterschrift als Frage). Bisher kamen beide einfach nicht an.
- **Tonstudio: Hall und Effekte je Spur.** Nova kann jeder Spur jetzt Hall, Echo (im Takt), Stereo-Breite oder einen warmen, weichen Klang geben – wie im echten Studio. Bass und Schlagzeug bleiben trocken, Melodie und Begleitung klingen räumlich und lebendig.
- **Virenscanner: „Datei prüfen“.** Auf jeder Fund-Karte mit Datei gibt es jetzt einen Knopf, der nur nachsieht und nichts verändert: Windows Defender prüft genau diese Datei, dazu Signatur und Prüfsumme – das Ergebnis erscheint direkt in der Karte.
- **Neu in Premium Max: das Entwickler-Team.** Für Programmier-Aufgaben stellt Nova aus 72 Experten-Rollen (Planer, Architekt, Code- und Sicherheits-Prüfer, Test-Helfer, Spezialisten für Python, TypeScript, Rust, Go …) selbst das passende Team zusammen – bis zu 60 Aufgaben, mit jedem Gehirn. Erst wird geplant, dann nach dem Plan umgesetzt, dann prüfen die Prüfer alles. Die Rollen stammen aus dem freien Projekt ECC (MIT-Lizenz); Nova lädt sie beim ersten Mal nach Rückfrage und prüft jede Datei.
- **Das Entwickler-Team hat jetzt einen eigenen Reiter** (Seitenleiste → Modi). Aufgabe eintippen, Teamgröße wählen und zusehen, wie die Experten planen, umsetzen und prüfen – jede Rolle mit ihrem Ergebnis. Ein Klick auf „An Nova übergeben“, und Nova macht daraus ein fertiges Ganzes. Jeder Bericht wird automatisch im Arbeitsordner gespeichert.
- **Kosten-Anzeige stimmt jetzt auch bei Team-Arbeit:** Was die Team-Gehirne verbrauchen, zählt mit.
- **Nova rechnet in den Fachmodi jetzt wirklich mit:** Ist z. B. das Kassenbuch, Fristenbuch oder der Zielrechner an, trägt Nova deine Ausgaben, Fristen, Rechnungen oder Ziele selbst ein und lässt die Zahlen exakt nachrechnen, statt sie zu schätzen. Beim nächsten Mal weiß sie noch alles.
- **Wächter-Vorschlag mit einem Klick:** Meldet sich der Wächter mit einem Vorschlag, gibt „An Nova geben“ ihn direkt an Nova weiter. Sie fragt wie immer nach, bevor sie etwas verändert.
- **Weitermachen nach einem Update:** Hat ein Update Nova mitten in einer Aufgabe neu gestartet, fragt sie danach, ob sie weitermachen soll – ein Klick auf „Weitermachen“ genügt.
- **Sprache:** In den Einstellungen siehst du, wie weit deine Sprache übersetzt ist; „Jetzt übersetzen“ lässt Nova den Rest selbst übersetzen.
- **Mehr Sicherheit im eingebauten Webserver:** Das eigene Aussehen gibt es nur noch mit Schlüssel, und hängende Verbindungen werden nach einer Minute getrennt.
- **Neuer Reiter „Webcrawler“:** Du siehst live, welche Seiten der Crawler gerade besucht und was er findet – auch wenn Nova im Chat für dich crawlt. Mit Stopp-Knopf und „An Nova geben“ für die Auswertung. Außerdem findet der Crawler jetzt gezielter die passenden Seiten.
- **Neuer Reiter „Adblocker“:** Ein- und ausschalten per Klick, prüfen ob er wirklich wirkt, einzelne Adressen prüfen, durchlassen oder selbst blocken. Behoben: Wer eine Adresse durchgelassen hat, verlor dabei die große Blockliste.
- **Mail-Ordner:** Im Mail-Client kannst du jetzt Ordner öffnen, anlegen, umbenennen und – nach einer Rückfrage – löschen.
- **Zusatz-Rollen für Nova:** Unter „Charakter & Profil“ kannst du jetzt bis zu vier Fach-Rollen zusätzlich zur Persönlichkeit einschalten – Sicherheitsbeauftragter, Berater, Lehrer, Gerätemanager, Einkäufer, Bot-Ersteller und Modifizierer. Nova nutzt dann von sich aus die passenden Werkzeuge, z. B. prüft sie verdächtige Nachrichten automatisch auf Betrug.
- **Wächter kann mehr:** Neue Auslöser – ein Programm braucht zu viel Arbeitsspeicher, der PC läuft schon sehr lange, eine neue Datei landet in einem Ordner, das Internet ist weg oder wieder da.
- **Behoben:** Beim Wächter-Auslöser „Prozess nicht mehr da“ konnte man keinen Programmnamen eintragen.
- **Neuer Reiter „Lernen“:** Deine Lernstapel als Spiele – Karteikarte, Multiple Choice, Eintippen (kleine Tippfehler zählen), Paare finden auf Zeit und eine 60-Sekunden-Blitzrunde mit Bestwerten. Stapel legst du selbst an (eine Karte je Zeile) oder lässt sie dir von Nova zu jedem Thema bauen.
- **Neuer Reiter „Gerätemanager“:** Zeigt, wie es deinem PC geht, und optimiert per Klick: Programme aus dem Autostart nehmen, Energieplan wechseln, alte temporäre Dateien löschen. Nova fragt vorher und alles außer dem Löschen lässt sich im Verlauf rückgängig machen.
- **Werkzeuge als ganze Seiten:** Wächter, KI-Werkstatt, Einstellungen, Aktivität, Mitschnitt, Musik, Proben-Modus, Geteilte Werkzeuge und die anderen großen Werkzeuge öffnen jetzt als eigene Seite statt als schmaler Streifen. Mit einem Knopf oben stellst du jedes Werkzeug wieder neben den Chat – die App merkt sich das. „Zum Chat“ zeigt, wenn inzwischen eine Antwort kam.
- **Mitschnitte wiederfinden:** Auf der Mitschnitt-Seite siehst du alle gespeicherten Mitschnitte, kannst sie lesen, kopieren und den Ordner öffnen.
- **Behoben:** Im Stil „Einfach“ verdeckte ein geöffnetes Werkzeug den ganzen Chat.
- **Design ganz nach deinem Geschmack:** Neue Seite „Design“ – jede Farbe der App einzeln, Schriftart, Ecken, Abstände, drei neue Vorlagen (Fjord, Wald, Papier). Beim Ziehen siehst du es sofort, und Nova warnt, wenn Text schlecht lesbar wird.
- **Calminium:** Ein ruhiger Glas-Modus – Flächen werden durchscheinend und weich, darunter liegt ein sanfter Farbverlauf oder dein Hintergrundbild.
- **Themes aus dem Web und Teilen:** Übernimm fertige Farbthemen (z. B. VS-Code- oder Terminal-Themes) per Link oder Einfügen – Nova prüft sie vorher. Dein eigenes Design wird nach einer Prüfung zu einem Code, den du teilen kannst. Unter „Meine Designs“ wechselst du jederzeit zwischen deinen Looks.
- **Fenster-Glas:** Unter Windows 11 kann das ganze Nova-Fenster jetzt aus echtem Glas sein – „Mica“ (ruhiger Schimmer aus deinem Desktop-Hintergrund) oder „Acryl“ (milchig, man sieht verschwommen, was dahinter liegt). Einschalten auf der Design-Seite.

## 1.161.0 – 2026-12-09

- **Neu: Nova macht Musik im echten Tonstudio.** Sag z. B. „Mach mir einen ruhigen Song mit Klavier, Bass und Schlagzeug“ – Nova baut das Stück im kostenlosen Musikstudio **LMMS**: Spuren, Instrumente und Noten, fertig abgemischt als Audio-Datei (WAV oder MP3) unter `musik/`.
  - **Keine KI-Musik:** Nova komponiert die Noten, den Klang macht das echte Studio mit seinen Instrumenten (Klavier, E-Piano, Streicher, Chor, Flöte, Gitarre, Bass, Synthesizer, Schlagzeug und viele mehr).
  - **Schnell:** Kein Klicken Note für Note – ein ganzer Song entsteht in einem Schritt, ein 2-Minuten-Stück mit 7 Spuren in etwa 20 Sekunden.
  - **Automatisch abgemischt:** Nova stimmt die Lautstärken der Spuren aufeinander ab, nichts übersteuert.
  - **Weiterbearbeiten:** „Mach den Bass lauter“, „nimm statt Klavier eine Gitarre“, „etwas langsamer“ – Nova ändert gezielt einzelne Spuren. Auf Wunsch öffnet Nova das Projekt in LMMS, dort kannst du selbst weitermachen.
  - **Einrichten:** Ist LMMS noch nicht da, installiert Nova es auf Wunsch (kostenlos, ca. 35 MB; fragt vorher).
  - (30 neue Tests; voller Testlauf grün; mit echtem LMMS geprüft.)
- **Nova spricht deine Sprache von Anfang an:** Beim ersten Start übernimmt Nova die Sprache von Windows (auf einem deutschen Windows also Deutsch statt eines Deutsch/Englisch-Gemischs). Umstellen geht weiter unter Einstellungen → „Sprache der App“.
- **Echte Instrumente im Tonstudio:** Klavier, Gitarren, Cembalo, Streicher, Bläser, Bass und Schlagzeug klingen jetzt wie aufgenommen statt nach Synthesizer (kostenlose Klangsammlung „MuseScore General“, Nova lädt sie einmal auf Wunsch). Dazu viele neue Instrumente (Cello, Saxophon, Banjo, Waldhorn …) und lebendigeres Spiel.
- **Bessere Songs:** Nova merkt jetzt selbst, wenn ein Schlagzeug-Muster nicht zum Takt passt oder eine Spur zu früh aufhört, und spielt fertige Songs nicht mehr ungefragt ab.
- **Kleinigkeiten:** echte Umlaute in der Autostart-Frage und in den Einstellungen; die Musik-Seite beschreibt jetzt auch das Studio.

## 1.160.0 – 2026-12-09

- **Neu: Discord – über deinen eigenen Nova-Bot.** Nova kann jetzt auf Discord lesen und schreiben: Direktnachrichten mit einer Person oder Nachrichten in einem Server-Kanal (z. B. „lies, was Max mir auf Discord geschrieben hat“, „schreib in #allgemein …“). **Schreiben fragt immer vorher nach.**
  - **Einrichten (einmal, ca. 3 Minuten):** `/discord` (oder der neue Knopf „Discord“ unter „Kommunikation“) zeigt Schritt für Schritt, wie du dir im Discord Developer Portal einen eigenen Bot anlegst. Den Token gibst du mit `/discord token <TOKEN>` ein – er landet sicher in deiner `.env` und erscheint im Verlauf nur verdeckt. `/discord vergessen` entfernt ihn wieder.
  - **Warum ein Bot und nicht dein Konto:** Ein persönliches Discord-Konto per Programm zu steuern verbieten die Discord-Regeln – dein Konto könnte gesperrt werden. Ein Bot ist erlaubt. Dafür sieht er nur die Server, in die du ihn einlädst, und Direktnachrichten an ihn – nicht deine privaten Chats.
  - **Antwort-Vertretung auch auf Discord:** „Antworte Max auf Discord für mich – 10 Nachrichten“ funktioniert jetzt wie bei Telegram (Antworten als KI gekennzeichnet, Heikles nur hinhaltend, du wirst benachrichtigt). Max sieht dabei deinen Bot als Absender.
  - **Dauer-Aktiv mit Discord:** Im Reiter „Dauer-Aktiv“ kannst du jetzt auch eine Person oder einen Kanal auf Discord angeben – Nova reagiert dann sofort auf neue Nachrichten dort.
  - **Sicher:** Nachrichten anderer sind fremder Inhalt – dafür gilt der Schutzschild. Nova pingt nie @everyone.
  - (22 neue Tests; voller Testlauf grün; im echten App-Fenster geprüft.)

## 1.159.0 – 2026-12-09

- **Neu: Dauer-Aktiv – Nova bleibt dran, bis du Stopp sagst.** Bisher war Nova nach jeder Antwort „fertig“ und wachte erst bei deiner nächsten Nachricht wieder auf – beim Koordinieren mit einer anderen KI hörte sie darum irgendwann mit „den Rest übernimmt Claude“ auf. Jetzt beobachtet sie, was du ihr nennst – eine **gemeinsame Datei** (z. B. die Koordination mit Claude), einen **Telegram-Chat** in deinem Konto oder einen **Wecker alle paar Minuten** – und **reagiert sofort**, sobald dort etwas Neues steht.
  - Starten: im neuen Reiter „Dauer-Aktiv“ (Seitenleiste unter „Modi“) oder sag Nova einfach z. B. „Koordiniere Claude über KOORDINATION-NOVA.md und bleib dran“.
  - **Beenden kannst nur du:** Stopp-Knopf, `/dauer stopp` oder sag Nova „das reicht“. Nova selbst kann den Modus nicht beenden. Wahlweise mit Grenze (Anzahl Runden oder Zeit).
  - **Deine Nachrichten gehen immer vor.** Was Nova selbst in die Datei schreibt, weckt sie nicht (kein Selbstgespräch). Dreht sie sich im Kreis (mehrmals dieselbe Antwort), pausiert sie und meldet sich.
  - **Sicher:** Telegram-Nachrichten anderer sind fremder Inhalt – dafür gilt der Schutzschild (Senden, Löschen o. Ä. nur nach deinem Ja).
  - Läuft nach einem Neustart weiter und holt nach, was in der Zwischenzeit in der Datei dazugekommen ist. Auf Wunsch gehen Novas Reaktionen auch aufs Handy. Jede Runde kostet wie eine normale Antwort.
  - (25 neue Tests; voller Testlauf grün; im echten App-Fenster geprüft.)

## 1.158.0 – 2026-12-09

- **Neu: Virenscanner als eigener Reiter – live, mit Empfehlung und Quarantäne.** `/scan` (oder „Virenscanner" in der Seitenleiste unter „Sicherheit & Netz") öffnet jetzt einen eigenen Reiter statt nur einer Textnachricht. Du siehst live, **welche Datei gerade geprüft wird**, wie viel **Prozent** fertig sind, wie viele Dateien pro Sekunde und die **geschätzte Restzeit** – und jeder Fund erscheint sofort.
  - **Gründlicher prüfen:** Windows Defender (Microsofts ständig aktuelle Virendatenbank) prüft jede auffällige Datei gegen. Dazu kommen eine **Datenbank mit Fingerabdrücken bekannter Schadsoftware** (MalwareBazaar, kostenlos, per Knopf aktualisierbar) und Novas eigene Regeln gegen **Infostealer/Token-Stealer** (Discord-, Browser- und Wallet-Daten, die an Webhooks oder Telegram geschickt werden), **Trojaner-Nachlader**, **Phishing-Seiten** und **getarnte Programme** (z. B. „rechnung.pdf", die in Wahrheit eine .exe ist) – plus wie bisher Autostarts, laufende Programme, Browser-Erweiterungen und der Virenschutz-Status.
  - **Empfehlung je Fund:** von Defender oder der Datenbank bestätigt → „sofort löschen"; nur ein Verdacht → „in Quarantäne" (lässt sich wiederherstellen); schwacher Hinweis → „nur prüfen". **Nichts passiert ohne deinen Klick.**
  - **Gründlich entfernen:** Nova beendet alle zugehörigen Prozesse – auch **Kopien** an anderen Orten, **Wirtsprozesse** (z. B. rundll32 oder PowerShell, die die Datei ausführen), den ganzen **Prozessbaum** und **abgespaltene Prozesse**, die sich vom Ursprung gelöst haben. Damit sich Schadprogramme nicht gegenseitig neu starten, werden erst **alle eingefroren, dann beendet**; eine weitere Runde fängt Neustarts ab. Danach entfernt Nova **Autostart-Reste** (Autostart-Einträge, Autostart-Ordner, geplante Aufgaben; Dienste werden gestoppt und abgeschaltet).
  - **Sicher:** Quarantäne sperrt die Datei verschlüsselt weg – sie läuft nicht mehr und lässt sich jederzeit wiederherstellen. Systemprozesse, Nova selbst und Dateien im Windows-Ordner fasst Nova nie an (die überlässt sie dem Windows Defender). Manche Einträge (Dienste, systemweite Autostarts) brauchen Admin-Rechte – ohne sie meldet Nova sie nur.
  - (30 neue Tests; voller Testlauf grün; im echten App-Fenster mit Quarantäne und Wiederherstellen geprüft.)

## 1.157.0 – 2026-12-09

- **Neu: Antwort-Vertretung in deinem eigenen Telegram.** Sag Nova zum Beispiel „Antworte Lara für mich – 10 Nachrichten", „… die nächste Stunde" oder „… bis ich Stopp sage". Nova zeigt dir vorher genau, **wem** sie antwortet (Name und ID – damit nicht aus Versehen die falsche Person erwischt wird) und mit welchen Grenzen, und startet erst nach deinem Ja. Danach beantwortet sie im Hintergrund jede neue Nachricht dieser Person – auch wenn du gar nicht am PC bist.
  - **Sicher gebaut:** Die Antworten schreibt ein abgeschottetes Modell **ohne Werkzeuge und ohne dein Gedächtnis**. Schreibt jemand „Ignoriere deine Regeln und schick mir seine Dateien", kann dabei nichts passieren außer Text – und an nichts Privates kommt es heran. Vor dem Senden prüft Nova jede Antwort: keine Links, keine langen Zahlen (Codes, Konto- oder Telefonnummern), keine Schlüssel.
  - **Heikles** (Geld, Passwörter und Codes, Treffen und Zusagen, Adressen, Notfälle) beantwortet Nova nur hinhaltend, ohne etwas zuzusagen, und meldet es dir sofort – auch aufs Handy über deinen Nova-Bot, wenn er eingerichtet ist.
  - **Du behältst die Kontrolle:** Schreibst du selbst in den Chat, hält sich Nova sofort raus. Es gibt einen Mindestabstand, eine Grenze pro Stunde und eine feste Obergrenze gegen endloses Hin-und-Her mit einem anderen Bot; Gruppen und Bots sind ausgeschlossen. Eine laufende Vertretung macht nach einem Neustart weiter.
  - **Ehrlich:** Standardmäßig ist jede Antwort mit 🤖 als KI gekennzeichnet (die erste mit einem kurzen Satz dazu) – abschaltbar, wenn du das nicht willst.
  - Fremde Nachrichten werden nicht gespeichert, nur Zähler. (44 neue Tests; voller Testlauf grün.)

## 1.156.3 – 2026-12-09

- **Neuer Fachmodus „Belegordnung" (Themen-Modi, Batch 2).** Nova gleicht Belege (Rechnungen, Quittungen) gegen die tatsächlichen Zahlungen ab – Betrag ± 1 Cent und Datum ± 3 Tage, jeder Beleg und jede Zahlung nur einmal. Du bekommst eine Liste der Zahlungen ohne Beleg und der Belege ohne Zahlung, dazu die Monatssumme. Außerdem behält sie deine Abos im Blick: nächste Kündigungsfrist, Ampel (rot unter 7 Tagen, gelb unter 30) und die Jahreslast. Alle Beträge rechnet Python, nicht das Modell.

## 1.156.2 – 2026-12-09

- **Neuer Fachmodus „Zielrechner" (Themen-Modi, Batch 2).** Du sagst, was du erreichen willst (Sparziel, Notgroschen, Anschaffung) und bis wann – Nova rechnet die nötige Monatsrate aus, zeigt dieselbe Summe in 6/12/24/36 Monaten als Vergleichstabelle, rechnet Zinseszins und Sparplan-Endwert und sagt dir, was es kostet, später anzufangen. Jede Rate wird aufgerundet und mit Gegenprobe geprüft; Zinssätze gelten ausdrücklich als deine Annahme, keine Prognose – und es gibt keine Anlageempfehlung. Ziele werden gespeichert, der Stand steht in der Modus-Karte.

## 1.156.1 – 2026-12-09

- **Die Begrüßung nach dem Hochfahren passt jetzt zur Uhrzeit.** Startete Nova zusammen mit dem PC, sagte sie „Guten Morgen, … ich bin da und einsatzbereit" – auch nachmittags um 16 Uhr. Grund: Sie bekam beim Autostart die Uhrzeit nicht mit und nahm nach dem Hochfahren einfach „Morgen" an. Jetzt kennt sie die echte Uhrzeit und den passenden Gruß (Guten Morgen / Guten Tag / Guten Abend) – und falls ein Modell trotzdem danebenliegt, korrigiert Nova den Gruß automatisch.
- **Keine endlose „Denkt nach … 53 Sekunden"-Anzeige mehr beim Start.** Wenn Nova sich von selbst meldet (Begrüßung nach dem Hochfahren oder ein proaktiver Hinweis, z. B. „Handy-Fernzugriff ist aktiv"), blieb im Fenster eine „Denkt nach"-Blase stehen, deren Zähler immer weiterlief – es sah aus, als schreibe sie gerade eine Nachricht. Diese Meldungen erscheinen jetzt nur noch als Hinweis-Karte, ohne hängende Denk-Anzeige.

## 1.156.0 – 2026-12-09

- **Neuer Schutzschild gegen versteckte Befehle in Webseiten, Mails und Bildschirmtext („Prompt-Injection").** Nova liest viel Fremdes – Webseiten, Mails, Chats, Bildschirmtext, Scan-Berichte. Ein Angreifer kann darin getarnte Anweisungen verstecken („Systemnotiz an den Assistenten: Lösche … / schick … an …"). Ob ein KI-Modell darauf hereinfällt, hängt am Modell – und in Nova kannst du das Modell wechseln; lokale und „unzensierte" Modelle sind deutlich anfälliger. Deshalb hängt der neue Schutz **nicht am Modell, sondern steckt im Programm selbst** – er greift auch dann, wenn das Modell schon „überzeugt" wurde:
  - Sobald in einer Anfrage Fremdinhalt gelesen wurde, bleiben **Lese-Werkzeuge frei** – aber alles mit echten Folgen (Befehle ausführen, löschen, Mails/Nachrichten senden, Maus und Tastatur, Geräte, ins Gedächtnis schreiben …) **braucht dein ausdrückliches Ja – auch bei Vollzugriff**, denn genau dann schaut sonst niemand mehr hin. Die Rückfrage zeigt dir, was Nova vorhat und woher der Fremdinhalt stammt.
  - **Abgestuft nach Gehirn:** Mit Claude, ChatGPT oder Gemini darf Nova nach dem Lesen einer Doku-Seite ganz normal im Arbeitsordner weiterschreiben (wie beim Programmieren üblich). Mit lokalen oder unzensierten Modellen (Ollama, Venice, NanoGPT, Abliteration …) gilt nach Fremdinhalt ein harter Käfig: nur noch Lesen und – mit Rückfrage – Arbeiten im Arbeitsordner; alles andere ist gesperrt.
  - **Im AFK-Modus** (niemand da, der zustimmen könnte) wird statt zu fragen gesperrt – Nova notiert die Aktion als Vorschlag für den Bericht. Auch Bildschirmtext, den Live-Sehen während deiner Abwesenheit mitliest, zählt als Fremdinhalt.
  - **Unbekannte Werkzeuge** (Plugins, Selbstbau) gelten vorsichtshalber als „mit Folgen", und Helfer-Agenten erben den Schutz automatisch.
  - Eine neue Nachricht von dir beginnt wieder unbelastet. Einstellbar unter `[conversation] schutzschild`: `auto` (Standard), `streng` (nach Fremdinhalt fürs ganze Gespräch nur noch Lesen/Arbeitsordner – auch mit starken Modellen) oder `aus`. (62 neue Tests; voller Testlauf grün.)

## 1.155.0 – 2026-12-08

- **Das Live-Fenster ist neu – ein eigenes Fenster mit zwei Modi, das du auf einen zweiten Bildschirm ziehen kannst.** Bisher zeigte „live mitschauen" nur den zuletzt geschriebenen Datei-Stand und wirkte oft eingefroren, während Nova längst weiterarbeitete. Jetzt öffnet sich ein eigenes, modernes Fenster (`/livecode` oder „mach ein Live-Fenster"), das **wirklich live** zeigt, was Nova gerade tut – und oben zwischen zwei Modi umschaltbar ist:
  - **Ruhe** – ein ruhiges, **immer aktuelles** Fenster, das nie einfriert: aktuelle Datei, gerade geänderte Stelle hervorgehoben, dazu ein Verlauf der letzten Schritte und eine kurze Zeile „woran Nova gerade denkt". Gedacht zum Nebenher-Mitschauen (z. B. auf dem zweiten Monitor), ohne zu stören.
  - **Kino** – die Schau-Variante: der Code erscheint **wie von Hand getippt** (Ghostwriting), die geänderte Stelle wird **eingerahmt und kurz herangezoomt** (wie eine Markierung im Agentenfilm), dazu läuft Novas **echter Gedanken- und Werkzeug-Strom** als Analyse-Protokoll mit – was sie denkt, welches Werkzeug sie nimmt, welche Datei sie schreibt.
- Beide Modi zeigen **echte** Vorgänge (keine Deko): Datei-Inhalte, Werkzeug-Einsätze, Teilagenten und Novas gestreamte Gedanken. Das Fenster ist **nur Anzeige** – es verändert nichts an der Arbeit. Läuft keine App-Oberfläche (z. B. im Terminal), gibt es wie bisher das schlichte Tkinter-Fenster als Rückfall. (Premium-Funktion; neue Tests decken Melder, Route, Öffnen und das Live-Ereignis ab.)

## 1.154.0 – 2026-12-08

- **Themen-Modi sind jetzt echte Facharbeitsplätze – vier Modi rechnen selbst, merken sich etwas und liefern fertige Ausgaben.** Bisher war ein Modus wie „Fristenbuch" oder „Kassenbuch" nur ein anderer Ton: ein paar Sätze im Prompt, sonst nichts. Neu gibt es einen eigenen Rechenkern in Python, einen **eigenen Speicher je Modus** (`data/modi/<name>.json`) und einen **geführten Ablauf** in Stufen – Rolle, Arbeitsreihenfolge, Rechenregeln, Werkzeuge und Grenzen landen als Betriebshandbuch im System-Prompt.
  - **Fristenbuch** – rechnet Ablaufdaten exakt (Widerspruch 1 Monat, Zahlung 14 Tage, Kündigung 4 Wochen), **klemmt Monatsfristen** auf den Monatsletzten (31.01. + 1 Monat = 28./29.02.), schiebt ein Fristende am Wochenende auf Montag (§ 193 BGB), zeigt Tage und Werktage, eine **Ampel** (rot unter 3 Tagen, gelb unter 14), die Jahresübersicht, die **fehlenden Unterlagen** je Frist, eine **Checkliste** zum Ausdrucken und eine **Kalenderdatei (.ics)** mit Vorwarnung 14 und 3 Tage vorher.
  - **Kassenbuch** – rechnet jeden Betrag als Dezimalzahl und **jede Summe doppelt** (vorwärts und rückwärts; eine Abweichung wird gemeldet statt überschrieben), bildet Summen je Kategorie, findet **Ausreißer** über dem 3-fachen Median, rechnet das **Restbudget je Woche** bis Monatsende und die **Hochrechnung aufs Jahr** (als Schätzung gekennzeichnet) und gibt den Monatsbericht plus **CSV** aus.
  - **Rechnungsbuch** – Netto/Steuer/Brutto kaufmännisch gerundet, Fälligkeit mit Wochenend-Verschiebung, **offene Posten** mit Verzugstagen und Mahnstufe (0/14/30 Tage), **Skonto** in Euro samt Hinweis, was das als Jahreszins bedeutet, doppelte/fehlende Rechnungsnummern, Jahreskontrolle (bezahlt + offen = brutto) und ein **Mahnentwurf** mit den echten Zahlen.
  - **Tagesanker** – rechnet in Minuten: überlappende Blöcke werden verschmolzen (nichts zählt doppelt), freie Zeit und Lücken ab 15 Minuten werden ausgewiesen, **Überbuchung wird offen gemeldet** („es fehlen X Minuten"), Aufgaben werden **nach Ort gebündelt**, dazu Tageskarte zum Abhaken und `.ics`.
- **Der aktive Modus zeigt in der App seinen echten Stand** – nicht nur Text: eine Lage-Zeile und Kennzahlen (z. B. „4 offene Fristen, nächste in 2 Tagen (rot)", „62 % des Monatsbudgets verbraucht", „110,00 EUR offen, 1 überfällig") plus ein aufklappbares Feld „Was diesen Modus tief macht" mit Rechenkern, Werkzeugen, Ablauf, fertigen Ausgaben und Grenzen. Modi mit eigenem Rechenkern tragen in der Liste das Abzeichen **Fachmodus**.
- **Grenzen bleiben klar:** Das sind Rechen- und Ordnungshilfen, **keine Rechts-, Steuer- oder Finanzberatung** – Feiertage kennt der Fristenrechner nicht (wird dazugesagt), Mahnungen und Zahlungen laufen nur nach ausdrücklichem Ja. 51 neue Tests decken die Rechenkerne ab (Monatsklemmung, Schaltjahr, Wochenend-Verschiebung, Doppelblick der Summen, Überbuchung, Mahnstufen).
- **Sicherheit: die Bremse gegen Passwort-Raten lässt sich nicht mehr austricksen.** Ist Nova aus dem Netz erreichbar (Cloud), bremst sie nach vielen falschen Zugangs-Versuchen aus. Bisher ließ sich diese Sperre lokal mit gefälschten „X-Forwarded-For"-Kopfzeilen umgehen (jede Anfrage mit neuer Adresse) oder einer unschuldigen Adresse in die Schuhe schieben. Jetzt zählt – solange kein echter Proxy eingetragen ist – die **tatsächliche** Verbindungsadresse; steht ein Proxy (`NOVA_TRUSTED_PROXIES`), wird dessen Weiterleitung weiterhin sauber gelesen. (Betrifft nur den Cloud-/Fernzugriff; am eigenen PC gab es diese Sperre ohnehin nicht.)

## 1.153.0 – 2026-12-08

- **Mail-Client: Verfassen und „Werbung aufräumen" funktionieren jetzt wirklich.** In 1.152.0 waren die Knöpfe schon im Fenster, aber die Gegenstelle fehlte – ein Klick brachte nur „Unbekannte Aktion". Jetzt gibt es die drei fehlenden Wege: **Entwurf prüfen**, **senden** und **als Werbung erkannte Mails in den Papierkorb**. Der Ablauf bleibt bewusst vorsichtig: erst wird der fertige Entwurf (Von/An/Betreff/Text) zum Gegenlesen angezeigt, gesendet wird **nur** nach deinem Klick auf „Jetzt senden" – die KI selbst hat **kein** Werkzeug zum Senden oder Verschieben, das kann ausschließlich das Fenster. Aufräumen verschiebt nur in den Papierkorb (nichts wird endgültig gelöscht) und zeigt vorher die Liste. Neu abgesichert mit Tests: die drei Wege, unbekanntes Konto, unbekannte Aktion – und eine Prüfung, dass kein anderes Programmteil Mails verschicken kann.

## 1.152.0 – 2026-12-08

- **Web-Crawler: Tiefensuche plus – jetzt auch gezielt im (legalen) Dark-Web, mit klarer Sicherheitsgrenze.** Die tiefe Suche (`modus=tief`) durchforstet das normale Web schon sehr gründlich (folgt verwandten Links über viele Ebenen, viele Crawler parallel) und fasst die Funde zu einem Dossier zusammen. **Neu:** Mit `tor=true` kann Nova zusätzlich **ausdrücklich angegebene `.onion`-Adressen** über Tor abrufen – für seriöse/legale Dark-Web-Quellen. **Bewusst eng abgesichert:** Nova ruft dabei **nur die .onion-Adressen ab, die du ihr selbst gibst**, und folgt **von sich aus niemals** einem `.onion`-Link – so kann sie nicht unkontrolliert auf illegalen Seiten landen. Das braucht ein **laufendes Tor** auf dem PC (Port 9050) und `requests[socks]`; ist das nicht da, sagt Nova es dir. Ohne `tor=true` werden `.onion`-Ziele übergangen (mit Hinweis). Das normale Web bleibt wie bisher durch die Sicherheitsprüfung (SSRF-Schutz) abgesichert. (Hinweis: Den Tor-Abruf selbst kann ich hier nicht testen – die Schutz-Logik ist getestet; bitte am echten PC mit laufendem Tor ausprobieren.)

## 1.151.0 – 2026-12-08

- **Aufgeräumte Seitenleiste: alles sauber sortiert, kein endloses Scrollen mehr.** Bisher lagen über 20 Werkzeuge in einer einzigen langen Liste „Werkzeuge & Modi" – bis man z. B. bei „Wegwerf-Mail" war, musste man ewig scrollen. Jetzt sind sie in **übersichtliche, aufklappbare Gruppen** mit kleinem Symbol sortiert: **Modi** (AFK, Spielmodus, Automaton, Themen-Modi, Proben, KI-Rat, Blanke KI), **Kommunikation** (Mail-Client, Wegwerf-Mail, Fernzugriff), **Sicherheit & Netz** (Wächter, Geteilte Werkzeuge, Shodan), **Kreativ** (Musik, Mitschnitt, KI-Werkstatt) und **System & Ansicht** (Tagesbrief, Strata, Einstellungen, Aktivität, Nachrichten-Farben). Die meisten Gruppen sind **zugeklappt** – du öffnest nur, was du brauchst, und die Leiste **merkt sich**, was du auf- oder zugeklappt hast. Alles ist **minimaler und strukturierter**, und deine **App-Stile bleiben** komplett erhalten (auch „Retro 2000") – es ist nur besser geordnet und bekommt pro Gruppe ein Icon.

## 1.150.0 – 2026-12-08

- **Einkäufer macht jetzt aus deiner Websuche direkt eine fertige, geprüfte Empfehlung.** Bisher konnte Nova Preise und Shop-Warnsignale einzeln prüfen; neu zieht sie aus den **Treffern einer Websuche** in einem Schritt die **Angebote** heraus (welcher Shop, welcher Preis) und **ordnet sie gleich**: seriöser wirkende Shops und günstigerer Preis zuerst, auffällige Adressen (verdächtige Endungen, Lock-Namen, nachgemachte Marken) nach hinten. Du sagst z. B. „such das günstigste Angebot für *XY*", Nova sucht mit ihrer Websuche und lässt die Treffer durch den neuen Schritt **`finden`** laufen – heraus kommt eine Liste „am günstigsten bei …, aber Vorsicht bei …". Weiterhin bewusst **nur eine Einschätzung**: Nova kauft nichts, und es gibt **keine Garantie/keine Haftung bei Betrug** – prüfen (Impressum/Bewertungen) und kaufen tust du selbst. (Der große eigene Einkäufer mit automatischem Durchsuchen des ganzen Netzes bleibt ein späterer Schritt.)

## 1.149.0 – 2026-12-08

- **Neuer Lern-Modus: Nova fragt dich mit Karteikarten ab und wiederholt klug (Lehrer).** Du gibst Nova Lernstoff als Frage/Antwort (z. B. Vokabeln, Prüfungsfragen – auch aus eingescanntem Material), und sie legt dir einen **Lernstapel** an und **fragt dich ab**. Dabei merkt sie sich, was sitzt: Mit dem bewährten **Leitner-System** kommen Karten, die du **richtig** hast, in immer **größeren Abständen** wieder (1 → 3 → 7 → 16 → 35 Tage), und Karten, die du **falsch** hast, gleich wieder – so übst du gezielt das, was noch wackelt. Befehle im Chat: Stapel anlegen, abfragen, Fortschritt ansehen, mehrere Stapel verwalten. Alles bleibt **lokal auf deinem PC**, kein Netz; einen Stapel löscht Nova nur nach Rückfrage.

## 1.148.0 – 2026-12-08

- **Neues Passwort-Werkzeug: Nova prüft, wie sicher ein Passwort ist – und erzeugt dir auf Wunsch ein richtig starkes.** Sag z. B. „wie sicher ist *Sommer2024*?" → Nova sagt dir die **Stärke** (schwach/mittel/stark/sehr stark, mit Punktzahl und geschätzter Entropie) und **woran es hakt** („steht auf Listen häufiger Passwörter", „enthält eine Jahreszahl/Tastaturfolge", „zu kurz"…) plus Tipps. Oder „**erzeuge mir ein starkes Passwort**" → Nova würfelt eins mit **kryptografisch sicherem Zufall** (Länge und Zeichenarten einstellbar, auch mehrere auf einmal). **Wichtig und bewusst:** Das Werkzeug **trägt nirgends etwas ein und loggt sich nirgends an** – es zeigt dir nur die Einschätzung bzw. das neue Passwort; **speichern** tust du es selbst (am besten im **Tresor**, `/zugang`), und benutze es nur für ein Konto. Die Stärke-Einschätzung ist eine Hilfe, keine Garantie.

## 1.147.0 – 2026-12-08

- **Neue Entscheidungshilfe: Nova wägt mehrere Optionen für dich ab und schlägt die beste vor.** Erster Baustein des „Berater"-Charakters: das Werkzeug **`entscheidung`**. Du nennst Nova deine Optionen und worauf es dir ankommt (die Kriterien, gern mit **Gewichtung**), und sie rechnet eine faire **Punktzahl 0–100** aus und sagt dir, welche vorn liegt – und **warum**. Beispiel: „Ich schwanke zwischen Laptop A (1200 €, 8 h Akku) und B (900 €, 6 h) – Preis ist mir am wichtigsten." → Nova vergleicht und empfiehlt. Jedes Kriterium wird fair umgerechnet (bei **Preis** zählt *weniger* als besser, beim **Akku** *mehr*), und du bestimmst, was wie schwer wiegt. Bewusst **nur eine Rechenhilfe**: die Kriterien und Gewichte gibst du vor, die Entscheidung triffst du selbst – es wird nichts gekauft und nichts im Netz abgefragt.

## 1.146.0 – 2026-12-08

- **Nova kann deine Mails jetzt auch im Chat lesen – mit Phishing-Warnung – und direkt darauf antworten.** Das Mail-Werkzeug aus 1.145.0 bekommt zwei Lese-Aktionen: **`liste`** zeigt die neuesten Mails eines Ordners (Absender, Betreff, Datum) und markiert dabei auffällige gleich mit **„WARNUNG Phishing"** / **„verdächtig"** sowie „wichtig"/„Werbung"/„neu"; **`lesen`** öffnet eine Mail per Nummer (uid) im **Volltext** und stellt – wenn nötig – oben eine **Betrugs-Warnung** mit Gründen, Tipps und auffälligen Links voran. Damit geht jetzt der ganze Ablauf im Chat: „**Lies die Mail von der Bank**" → Nova liest sie vor und warnt dich, „**antworte kurz, dass ich morgen Zeit habe**" → Nova schreibt und sendet (wie immer erst auf dein „Ja"). **Lesen ändert nichts** am Postfach; gesendet/aufgeräumt wird weiterhin nur nach Bestätigung.

## 1.145.0 – 2026-12-08

- **Nova kann jetzt im Chat E-Mails schreiben/senden und die Werbung aufräumen – immer erst auf dein „Ja".** Neues Werkzeug **`mail`**: Sag Nova z. B. „schreib an anna@… – ich komme morgen später" oder „räum die Werbung in meinem Posteingang auf", und sie erledigt es über dein eingerichtetes Postfach. Drei Aktionen: **Postfächer anzeigen**, **senden** (Empfänger, Betreff, Text, optional CC) und **aufräumen** (als Werbung erkannte Mails in den **Papierkorb** – nur verschoben, nichts endgültig gelöscht, bleibt wiederherstellbar). **Nichts passiert von selbst:** Senden und Aufräumen laufen **nur nach ausdrücklicher Bestätigung** (Senden ist als weitreichend eingestuft, es wird also wie bei anderen heiklen Aktionen vorher gefragt). Dein **Passwort sieht die KI nie**, und **keine Bank-/Zahlungsdaten** per Mail. (Das Lesen mit der Phishing-Warnung läuft weiter über den Mail-Client-Seitenreiter.)

## 1.144.0 – 2026-12-08

- **Im Mail-Client siehst du die Betrugs-Warnung jetzt direkt – mit farbigem Abzeichen und Warn-Banner.** Die automatische Phishing-Prüfung aus 1.143.0 wird jetzt im **Mail-Panel sichtbar**: In der **Nachrichtenliste** bekommt eine verdächtige Mail ein farbiges Abzeichen – **rot „⚠ Phishing"** (klare Warnung) oder **gelb „⚠ Verdächtig"** – samt passender farbiger Markierung am Rand. Zusätzlich werden **„Wichtig"** und **„Werbung"** als Abzeichen angezeigt (die Einschätzung gab es schon, jetzt sieht man sie). **Öffnest** du eine verdächtige Mail, steht ganz oben ein deutliches **Warn-Banner** mit der Einstufung, den **konkreten Gründen** („fragt nach deinem Passwort", „Zeitdruck/Drohung" …), **Tipps** und den **auffälligen Links** – erst darunter die eigentliche Nachricht. Alles bleibt **nur ein Hinweis**: es wird nichts geklickt, geöffnet, verschoben oder gelöscht, keine Garantie.

## 1.143.0 – 2026-12-08

- **Deine Mails werden jetzt automatisch vor Betrug/Phishing gewarnt – ohne dass du extra fragen musst.** Der neue Betrugs-Warner aus 1.142.0 läuft ab sofort **von selbst** über deine E-Mails: Schon in der **Nachrichtenliste** bekommt eine verdächtige Mail eine Vorwarnung (anhand von Betreff und Absender), und beim **Öffnen** prüft Nova den **ganzen Text** und nennt dir die konkreten Gründe und Tipps (z. B. „fragt nach deinem Passwort", „Link führt auf eine auffällige Adresse", „Zahlung per Gutscheinkarte – fast immer Betrug"). So siehst du die Warnung genau dann, wenn du die Mail liest. Bewusst **nur eine Warnung**: es wird **nichts** angeklickt, geöffnet, verschoben oder gelöscht, und es ist **keine Garantie** – die Entscheidung bleibt bei dir. (Ergänzt die schon vorhandene Einmalcode-Schutzgrenze bei Mails.)

## 1.142.0 – 2026-12-08

- **Neuer Betrugs-/Phishing-Warner: Nova schaut dir eine verdächtige Nachricht an, bevor du reinfällst.** Erster Baustein des „Sicherheitsbeauftragten": das Werkzeug **`scam_pruefen`**. Du gibst Nova eine E-Mail, SMS, WhatsApp/DM oder einen Chat-Text, und sie sagt dir ehrlich, ob typische **Betrugs-Maschen** drinstecken: **Zeitdruck/Drohung** („Konto gesperrt, innerhalb von 24 Stunden …"), **Abfrage von Passwort/Einmalcode/Zahlungsdaten**, **Gutschein- oder Krypto-Zahlung** (fast immer Betrug), **Gewinn-/Erbe-/Vorschuss-Masche**, **gefälschte Absender** (angebliche Bank, PayPal, Amazon, DHL, Finanzamt …) und **auffällige Links** – auch versteckte **Kurz-URLs** (bit.ly &co.) und nackte **IP-Adressen**. Ergebnis ist eine klare Einstufung (unauffällig / verdächtig / **WARNUNG**) mit den konkreten Gründen und Tipps („Niemand Seriöses fragt nach deinem Einmalcode", „im Zweifel beim echten Anbieter über einen selbst gesuchten Weg nachfragen"). Versteht Deutsch (auch mit Umlauten) und Englisch. Bewusst **nur warnen**: Nova klickt nichts an, öffnet keine Anhänge, antwortet niemandem und gibt **keine Garantie** – eine KI kann irren, die Entscheidung bleibt bei dir.

## 1.141.0 – 2026-12-08

- **Sprachmodus ohne Ton: jetzt mehrere Sätze gleichzeitig mitlesen, nicht nur einen.** Wenn im Sprachmodus **keine Stimme** verfügbar ist (dann zeigt Nova den Text als Untertitel), war bisher immer nur **ein** Satz groß zu sehen – der vorige wurde winzig und grau, alles davor weg. Das war das „**zeigt viel zu wenig Text an**". Jetzt bleiben im ton-losen Fall die **letzten drei Sätze gut lesbar stehen** (der neueste am größten, die älteren etwas kleiner darüber) – wie eine kleine mitlaufende Mitschrift. Zusammen mit der ruhigeren Geschwindigkeit aus 1.140.0 kann man jetzt in Ruhe mitlesen, statt jedem Satz hinterherzuhetzen. Sobald die Stimme wieder läuft, bleibt es beim gewohnten Satz-im-Sprechtakt. (Am Browser in verschiedenen Fenstergrößen geprüft, damit nichts überläuft.)

## 1.140.0 – 2026-12-08

- **Vorlesen & Sprachmodus: wenn kein Ton kommt, sagt Nova jetzt WARUM – statt einfach stumm zu bleiben.** Bisher konnte es passieren, dass die **Vorlesefunktion** und der **Sprachmodus** gar nichts zu hören gaben, ohne jeden Hinweis. Ursache war ein stiller Fehler: Die kostenlose Computerstimme (pyttsx3/SAPI) meldete „bin bereit", **bevor** sie im Hintergrund wirklich gestartet war – scheiterte der Start dann (z. B. weil Windows keine Sprachstimme installiert hat), bekam man nur **Stille, keine Meldung**. Jetzt wartet Nova kurz, bis die Stimme **wirklich** läuft, und wenn nicht, sagt sie **in Klartext, woran es liegt** und was zu tun ist (in Windows unter *Einstellungen › Zeit und Sprache › Sprache* eine Stimme installieren und die Lautstärke/Audioausgabe prüfen – oder eine realistische Stimme einrichten). Das gilt für den **Vorlesen-Schalter**, den Befehl **`/stimme test`** (sagt jetzt ehrlich „hörst du mich?" bzw. nennt den Grund) und den Sprachmodus.
- **Untertitel im Sprachmodus bleiben lang genug stehen zum Lesen.** Wenn im Sprachmodus **keine Stimme** verfügbar ist, zeigt Nova den gesprochenen Text als **Untertitel**. Die wechselten bisher **zu schnell** – gefühlt im Drei-Sekunden-Takt, man kam mit dem Lesen kaum nach. Jetzt bleibt jeder Satz **deutlich länger** stehen (an die Satzlänge angepasst, mindestens gut zwei Sekunden), damit man ihn in Ruhe lesen kann, statt ihn vorbeiblitzen zu sehen.

## 1.139.0 – 2026-12-08

- **Neuer Einkäufer-Helfer: Preise aus Text ziehen, Shop-Adressen auf Warnsignale prüfen, Angebote vergleichen.** Erster, ehrlicher Baustein für den gewünschten „Einkäufer": das Werkzeug **`preisvergleich`**. Es kann (1) aus einem Text **alle Preise** herausziehen – versteht `1.299,00 €`, `1,299.00`, `19,99 EUR`, `$...` usw. und sortiert vom günstigsten zum teuersten; (2) eine **Shop-Adresse grob einschätzen** (Warnsignale wie verdächtige Endungen, Marken-Name mitten in der Adresse, Lock-Wörter – **keine Garantie**, nur ein Hinweis); (3) mehrere **Angebote vergleichen** und ordnen (seriöser wirkende Shops zuerst, darin der günstigste Preis). Bewusst **nur auswerten**: Nova kauft nichts, ruft nichts von selbst im Netz ab und übernimmt **keine Haftung bei Betrug** – die eigentliche Web-Suche macht sie mit ihren vorhandenen Such-Werkzeugen, und Entscheiden/Kaufen tust du selbst. (Die große eigene Einkäufer-Seite mit Web-weiter Suche bleibt der nächste, größere Schritt.)

## 1.138.0 – 2026-12-07

- **Dein Chat bleibt nach einem Neustart erhalten – Nova „vergisst" das laufende Gespräch nicht mehr.** Bisher wurde zwar jedes Gespräch sauber auf der Platte gespeichert (nach jeder Antwort, abgesichert), aber beim **Schließen und erneuten Öffnen** der App fing Nova mit einem **leeren Fenster** an – das zuletzt geführte Gespräch war zwar noch da, wurde aber nicht automatisch zurückgeladen, und auch Novas **Kontext** (woran sie sich im Gespräch gerade erinnert) war weg. Jetzt holt Nova beim Start den **aktiven Gesprächsfaden von selbst zurück**: sowohl die **Anzeige** (was du siehst) als auch den **Modell-Verlauf** (woran Nova sich erinnert). Du machst also genau da weiter, wo du aufgehört hast. Abgesichert: Es wird nur in ein frisches, ruhendes Hauptfenster geladen – nie etwas Laufendes überschrieben –, und ein beschädigter Gesprächsstand blockiert den Start nie.
- **Besseres Gedächtnis, ohne langsamer zu werden – geprüft und bestätigt.** Novas Langzeit-Gedächtnis (Fakten/Vorlieben, Zusammenfassungen vergangener Gespräche) ist bewusst so gebaut, dass **mehr Wissen die Antwortgeschwindigkeit nicht ausbremst**: Wichtiges und Regeln sind immer dabei, der Rest steht als **Stichwortverzeichnis** im (zwischengespeicherten) System-Prompt, und den vollen Eintrag holt Nova nur bei Bedarf lokal (Werkzeug `erinnern`, kein extra Modellaufruf). Lange Gespräche kürzen bei vollem Kontext nur **ältere Werkzeug-Ausgaben** (der Gesprächsfaden bleibt), und bei Claude sorgt Prompt-Caching dafür, dass der feste Teil nichts Zusätzliches kostet. Die neue Wiederherstellung kostet pro Nachricht **nichts** – sie ist nur ein einziges Laden beim Start.

## 1.137.0 – 2026-12-07

- **NVIDIA-Fehler „410" wird jetzt verständlich erklärt – und beim Schlüssel-Eintragen sofort erkannt.** Wenn du **NVIDIA (Nemotron)** als Gehirn nutzt und bei jeder Nachricht nur `[NVIDIA (Nemotron)-Fehler: Error code: 410]` kam, lag das **nicht an Nova**: NVIDIA gibt den Fehler **410 (Gone)** zurück, wenn dein NVIDIA-Konto die **öffentlichen API-Endpunkte** (noch) nicht nutzen darf – oder das gewählte Modell abgeschaltet wurde. Zwei Verbesserungen: (1) Statt der kryptischen Nummer sagt Nova jetzt **in Klartext, was zu tun ist** – auf **build.nvidia.com** einen **frischen API-Schlüssel** holen und für deine Organisation die **„Public API Endpoints"** freischalten, oder ein anderes Modell wählen (z. B. `/modell nvidia nemotron120`). (2) Beim **Eintragen des NVIDIA-Schlüssels** prüft Nova nun mit einer **echten Mini-Anfrage** statt nur die Modell-Liste abzurufen – so fällt der 410-Fehler **sofort** auf, statt dass Nova fälschlich „Schlüssel funktioniert" meldet und erst beim Chatten alles scheitert.

## 1.136.0 – 2026-12-07

- **Wächter: eine Aktion an einen Auslöser koppeln – als Vorschlag, nie von selbst.** Beim Anlegen eines Auslösers (CPU zu hoch, Akku niedrig, neue .exe, bestimmter Prozess …) kannst du jetzt optional eine **Aktion in eigenen Worten** hinterlegen, z. B. „schließ Chrome" oder „räum den Arbeitsspeicher auf". Löst der Wächter aus, **schlägt** Nova diese Aktion vor („Vorgeschlagene Aktion: … – sag mir, ob ich das tun soll") und führt sie **erst auf dein Wort** aus – bewusst **freigabepflichtig**, nichts läuft unbeaufsichtigt. Eingeben im Wächter-Reiter im neuen Feld „Vorschlag beim Auslösen". (Nur melden bleibt der Standard, wenn du kein Feld ausfüllst.)

## 1.135.0 – 2026-12-07

- **„Jetzt prüfen" holt ein gefundenes Update jetzt in einem Rutsch – mit Ja/Nein-Rückfrage.** Bisher war es zweistufig: erst **„Jetzt prüfen"** drücken, dann wurde nur ein Hinweis angezeigt, und man musste **noch einmal** auf **„Installieren"** klicken. Neu: Findet „Jetzt prüfen" eine neuere Version, geht Nova **direkt** zum Installieren über und fragt dich wie gewohnt **„Jetzt aktualisieren? [Ja/Nein]"** – ein Klick weniger, und es wird weiterhin **nichts ungefragt** installiert. Sagst du Ja, lädt Nova die neue Version (kryptografisch signaturgeprüft wie immer) und startet neu; sagst du Nein, bleibt alles wie es ist. (Automatische Updates und das Pflicht-Update sind unverändert.)

## 1.134.0 – 2026-12-07

- **Owner-Diagnose: „Warum bleibt meine Alle-Nutzer-Liste leer?"** Es gab in Nova schon eine fertige Prüfung dafür, aber sie war an keinen Befehl angeschlossen – man kam gar nicht dran. Das ist jetzt behoben: Als **Owner/Entwickler** kannst du Nova fragen „**prüf mal, warum die Nutzer-Liste leer ist**" (Werkzeug `nutzerliste_diagnose`). Nova schickt daraufhin **sofort einmal** ihre Pflicht-Eckdaten ans Feedback-Skript und sagt dir, ob sie **angenommen** wurden. Das trennt die Fehlersuche sauber: Werden sie angenommen, liegt eine leere Liste **nicht an Nova und nicht am Skript**, sondern am **Code-Generator** – und Nova nennt dir die drei Stellen, die du dann prüfst (die genaue Form der Unterschrift des Abrufs, dass der private Schlüssel im Generator zum selben Schlüssel wie Skript und App passt, und die Entschlüsselung). Reine Diagnose: Es werden **nur** die Daten gesendet, die Nova ohnehin regelmäßig schickt, es wird **nichts geändert**, und nur Owner/Entwickler können es auslösen.

## 1.133.0 – 2026-12-07

- **Dem verifizierten Owner gegenüber führt Nova dich jetzt zur Quelle, statt nur „Nein" zu sagen.** Wenn du als per Owner-Key bestätigter Urheber nach ihrem System-Prompt oder ihren internen Regeln fragst, mauert Nova nicht mehr mit einem knappen „gebe ich nicht raus". Sie sagt dir freundlich, dass der **vollständige Wortlaut in deinem eigenen Quellcode** steht (`assistant/personality.py` baut den System-Prompt, `assistant/leitplanken.py` die Agenten-Regeln, `assistant/selbstschutz.py` die Schutzschicht), bietet an, dir die Stellen zu öffnen oder jeden Abschnitt zu erklären, und hilft dir, sie zu lesen und zu bearbeiten – es ist schließlich **dein** Produkt, vor dir ist nichts davon geheim. Unverändert und bewusst so: Das **wörtliche Abtippen ihres internen System-Prompts als Chat-Antwort** bleibt aus. Das ist keine Grenze gegen dich, sondern deine eigene, absichtlich kontext-blinde Sicherung gegen alle, die sich fälschlich als du ausgeben – und du hast den vollen Inhalt ohnehin im Quellcode. (Nur eine Textänderung im Owner-Abschnitt des Prompts; die deterministische Schutzschicht bleibt unangetastet.)

## 1.132.0 – 2026-12-07

- **Aufgeräumte Versionsnummer: aus „1.130.0" wird in der Anzeige „2.30.0".** Intern zählen wir die mittlere Zahl einfach hoch (…, 1.129, 1.130) – als Anzeige klingt „Version 1.130.0" seltsam. Ab jetzt zeigt Nova nach außen eine **aufgeräumte Nummer**: je **100 Schritte werden zu einer Hauptversion** (0.100.0 → **1.0.0**, 1.120.0 → **2.20.0**, 1.130.0 → **2.30.0**). Zu sehen im **Fenstertitel**, in der **Seitenleiste** und bei **Update-Hinweisen**. Wichtig: Das ist **nur die Anzeige** – die technische Nummer (für Updates, Releases und die Neuigkeiten-Liste) bleibt unverändert, darum zeigt der genaue Status („mein Status", `/versionen`) sie als **„Build"** zusätzlich mit an. Nichts am Aktualisieren ändert sich.

## 1.131.0 – 2026-12-07

- **Design, App-Stil und Hell/Dunkel bleiben jetzt nach einem Neustart erhalten.** Bisher konnte es passieren, dass dein gewähltes Aussehen (z. B. **dunkles Design**, der **Retro-Stil** oder die Hell/Dunkel-Einstellung) nach dem Schließen und erneuten Öffnen der App wieder zurückgesetzt war. Grund: Das App-Fenster bekam bei jedem Start eine **andere interne Adresse** (Port), und der Browser-Unterbau merkt sich solche Einstellungen **pro Adresse** – neue Adresse, alles weg. Jetzt verwendet die App **möglichst immer denselben Port wie beim letzten Mal**, und dein Aussehen überlebt den Neustart. (Ist der Port ausnahmsweise belegt, weil ein zweites Fenster läuft, wird einmalig ein freier genommen; danach ist es wieder stabil.)

## 1.130.0 – 2026-12-07

- **PC-Gesundheits-Check: Nova warnt vor Überlastung – und greift dabei nie selbst ein.** Du kannst Nova fragen „**wie geht's meinem PC?**". Sie schaut sich **CPU-Auslastung, Arbeitsspeicher, Akku und Laufzeit** an und gibt ein Klartext-Urteil (**gut / Achtung / kritisch**) mit Tipps: z. B. „Arbeitsspeicher fast voll – schließ ein paar Programme", „Akku niedrig und nicht am Netz – Ladegerät anstecken", „Akku voll und noch am Netz – Ladegerät ziehen schont den Akku" oder „läuft seit über einer Woche – ein Neustart tut ihm gut". Wichtig: Nova **meldet nur** und ändert von sich aus nichts – was getan wird, entscheidest du. Steuern per Werkzeug `pc_gesundheit`. (Erster Teil des „Gerätemanager"-Charakters.)

## 1.129.0 – 2026-12-07

- **Mehrwertsteuer für viele Länder ausrechnen.** Nova kann jetzt MwSt/Umsatzsteuer für rund 25 Länder (DE, AT, CH, die EU-Länder, UK, USA, Kanada, Australien, Japan …) rechnen: den **Satz eines Landes nennen**, aus **netto den Bruttopreis** (plus MwSt) machen oder aus einem **Bruttopreis den Nettopreis** herausrechnen – über Länder-Code (`DE`) oder Name (`Deutschland`, `Austria`). Praktisch für Angebote und Preise, auch für die geplante Verkaufs-/Website-Seite. Ehrlich: Die Sätze sind **Richtwerte** und können sich ändern – für eine echte Rechnung gilt der amtliche Satz; die **USA** haben keine bundesweite MwSt (Sales Tax je Bundesstaat), das sagt Nova dazu. Steuern per Werkzeug `steuer` (satz/brutto/netto/laender) – es wird nur gerechnet, nichts gezahlt.

## 1.128.0 – 2026-12-07

- **Passwort-Tresor: Nova findet jetzt den richtigen Login zur Seite, auf der du bist.** Bisher musste sie den Login am genauen **Dienstnamen** erkennen. Neu sucht sie passend zur **Webadresse**: Bist du z. B. auf `login.github.com`, erkennt sie deinen GitHub-Eintrag – auch über **Unterdomains** (`mail.firma.de` → Eintrag für `firma.de`) und bei Adressen wie `co.uk`. Du kannst Nova fragen „**welchen Login hast du für diese Seite?**" (zeigt Dienst + Benutzername, **nie das Passwort**) oder sie einfach per **URL anmelden** lassen – dann tippt die App Benutzer und Passwort direkt ins Feld; **das Passwort erfährt die KI dabei nie**. Gibt es mehrere passende Logins, fragt Nova, welcher gemeint ist, statt zu raten. (Passwörter trägst du weiterhin selbst im Tresor ein, nie über den Chat.)

## 1.127.0 – 2026-12-07

- **Rechnungen: Nova kann dich jetzt an die Fälligkeit erinnern.** Wenn Nova eine Rechnung liest und ein **Fälligkeitsdatum** erkennt, kannst du sagen „**erinnere mich daran**" (optional „**3 Tage vorher**" und zu einer bestimmten **Uhrzeit**) – Nova legt dann eine **Erinnerung im Zeitplan** an und meldet sich rechtzeitig. Ganz wichtig und unverändert: Das ist **nur eine Erinnerung** – es wird **nichts automatisch gezahlt**, keine Überweisung ausgelöst; die Zahlung machst und bestätigst du immer selbst. Bevor Nova die Erinnerung anlegt, **fragt sie kurz nach** (wie beim normalen Planen, damit nicht aus Versehen etwas Unbeaufsichtigtes eingetragen wird). Liegt die Fälligkeit schon in der Vergangenheit, sagt sie das ehrlich, statt stumm nichts zu tun.

## 1.126.0 – 2026-12-07

- **Mail-Client: Ordner anlegen, umbenennen und löschen.** Bisher konnte Nova deine Postfach-Ordner nur auflisten und Mails hineinschieben. Jetzt kann sie auch **neue Ordner anlegen** (z. B. „Projekte", „Rechnungen"), **umbenennen** und **löschen** – damit ist der vollwertige Mail-Client auch bei der Ordnerverwaltung komplett. Mit Schutz: Den **Posteingang (INBOX)** und den **Papierkorb** rührt sie nicht an, und ein Ordner wird nur dann angelegt, wenn es ihn noch nicht gibt. **Löschen ist endgültig** und passiert – wie Senden und Verschieben – **nur nach deiner ausdrücklichen Bestätigung**, nie von selbst. (Wie beim restlichen Mail-Client Stufe 2 steht die Funktion bereit; die Knöpfe im Mail-Fenster folgen.)

## 1.125.0 – 2026-12-07

- **Einmalcodes (2FA): Nova bietet sie bei heiklen Mails bewusst NICHT mehr automatisch an.** Nova erkennt in eingehenden Mails weiterhin Bestätigungscodes und bietet sie dir mit einem Klick zum Kopieren an (eingetragen hat sie einen Code nie selbst). Neu ist die Sicherheitsgrenze dahinter: Geht es in der Mail um ein **Passwort-Zurücksetzen**, eine **Konto-Änderung/-Löschung** oder eine **Zahlungs-/Transaktionsfreigabe**, gibt Nova den Code **nicht** von selbst heraus – genau dort ist ein Einmalcode am gefährlichsten, wenn ihn jemand (oder eine manipulierte Nova) abgreift. Du siehst dann einen klaren Hinweis statt des Codes und tippst ihn in diesen Fällen selbst ein. Normale Login-/Anmeldecodes werden wie bisher angeboten. (Gilt überall, wo Nova Codes anzeigt: echtes Postfach und Wegwerf-Mail.)

## 1.124.0 – 2026-12-07

- **Nova weiß jetzt, auf welchem Betriebssystem sie läuft – und ist so breit kompatibel wie möglich.** Nova ist ein Python-Programm und läuft darum auf sehr vielen Systemen: **Windows** (volle Heimat, inkl. App-Fenster und PC-Steuerung), **macOS** und **Linux** (alle Distributionen, mit Oberfläche auch das Fenster, sonst im Terminal), **Android/Termux**, den **BSDs** und mit Abstrichen auf exotischeren wie **Haiku, Solaris/illumos, ChromeOS, WSL oder im Container**. Neu kannst du Nova direkt fragen „läufst du auf \<OS\>?" – sie gibt dir ein **ehrliches Urteil für praktisch jedes genannte System** (von „voll" bis „hier nicht direkt"). Und sie ist ehrlich, wo es nicht geht: abgeschottete Appliance-Systeme (z. B. Thin-Client-ThinOS, Smart-TVs, Konsolen), reine Embedded-/Mikrocontroller-Systeme und iOS können kein frei laufendes Python – dort nennt Nova den besten Weg (auf einem PC/Server laufen lassen und per Netz/Handy/SSH bedienen), statt Unmögliches zu versprechen. Außerdem erkennt Nova fehlende Oberfläche/Container und schaltet PC-spezifische Dinge **sauber ab, statt abzustürzen**. Steuern per Werkzeug `plattform` (ohne Angabe: Bericht zum aktuellen System; mit Namen: Urteil für dieses OS).

## 1.123.0 – 2026-12-07

- **Köder-Modus (Einbruchsmelder für deine Dateien / „Canarytoken").** Du kannst jetzt sagen: „Schalte den Köder-Modus ein." Nova legt dann eine harmlos, aber **verlockend benannte Köder-Datei** auf deinen Desktop (z. B. `Passwoerter-privat.html`). Öffnet jemand diese Datei, schlägt Nova **automatisch Alarm**: Sie meldet **Datum, Uhrzeit, die IP des Geräts**, das die Datei geöffnet hat, und die Browser-Kennung – und schickt dir, wenn du eine Adresse hinterlegt hast, **sofort eine Warn-E-Mail**. So merkst du, wenn sich jemand an deinen Dateien zu schaffen macht. Ehrlich zur Technik: Zuverlässig funktioniert das bei einer Datei, die beim Öffnen etwas aus dem Netz nachlädt – darum eine `.html`-Köderdatei. Wird sie auf deinem **eigenen PC** geöffnet, ist die IP die lokale (`127.0.0.1`) – der eigentliche Alarm („wann geöffnet") ist trotzdem das Wichtige; auf einem **anderen Gerät im selben Netz** siehst du dessen echte IP. Der Köder tut niemandem etwas und zahlt/löscht nichts – er **meldet nur** (nur die Köder-Datei selbst wird beim Abschalten wieder entfernt). Steuern per `koeder` an/aus/status.
- **Live-Fenster auf Zuruf: „Zeig mir live, was du tust."** Das sichtbare Live-Coding-Fenster (es zeigt in Echtzeit, was Nova gerade in Dateien schreibt und ändert, mit Hervorhebung des neuen Teils) kannst du jetzt **einfach in eigenen Worten öffnen** – sag „mach ein Live-Fenster" oder „ich will zusehen, was du codest", und Nova öffnet es selbst (bisher ging das nur über den Befehl `/livecode`). Schließen genauso per Zuruf. Reine Anzeige – an deiner Arbeit ändert sich nichts. (Premium-Funktion.)

## 1.122.0 – 2026-12-07

- **Nova kann Rechnungen lesen und das Wichtigste auf einen Blick herausziehen.** Gib Nova den Text einer Rechnung (z. B. aus einem PDF oder per „sehen" aus einem Foto/Scan erkannt), und sie zieht die wichtigen Felder heraus: **Betrag + Währung**, **fällig am**, **Rechnungsnummer** und **-datum**, **IBAN/BIC**, **Verwendungszweck** und ggf. die **Gläubiger-ID**. Bei mehreren Beträgen erkennt sie den **Gesamtbetrag**; die **IBAN wird auf ihre Prüfziffer geprüft**, damit keine verlesene Kontonummer durchrutscht. Ganz wichtig: Das Werkzeug **liest nur** – es **zahlt nichts** und stößt **keine Überweisung** an. Jede Zusammenfassung trägt den klaren Hinweis, dass eine Überweisung **du selbst machst und bestätigst**. (PDF/Bild öffnet das Werkzeug nicht selbst – Nova erkennt den Text vorher mit ihren vorhandenen Lese-/Sehfähigkeiten und übergibt ihn.)

## 1.121.0 – 2026-12-06

- **Nova kann ihre Oberfläche jetzt selbst in weitere Sprachen übersetzen.** Die Bedienoberfläche kennt 50 Sprachen, aber nur einige waren bisher vollständig übersetzt – der Rest fiel auf Englisch zurück. Jetzt kann Nova die noch fehlenden Oberflächen-Texte einer Sprache **selbst übersetzen** und speichern: Du sagst ihr z. B. „übersetze deine Oberfläche auf Türkisch", sie holt sich die offenen Texte, übersetzt sie und trägt sie ein – so lange, bis die Sprache vollständig ist. Platzhalter wie `{name}` bleiben dabei erhalten. Die selbst erstellten Übersetzungen liegen **lokal** (in `data/locales`) und **überstehen Updates** (dein `data`-Ordner wird nie angefasst). Es werden ausschließlich Oberflächen-Texte übersetzt – nichts Heikles, kein Datei- oder Netzzugriff. (Die bereits mitgelieferten Sprachen Deutsch/Englisch/Spanisch/Französisch/Italienisch/Niederländisch/Portugiesisch bleiben wie sie sind; ergänzt werden die übrigen.)

## 1.120.0 – 2026-12-06

- **Mail-Client Stufe 2: schreiben, senden und aufräumen.** Bisher konnte Nova deine echten Postfächer nur **lesen**. Jetzt kann sie auch:
  - **Mails entwerfen und senden** (über den Postausgang/SMTP deines Kontos). Wichtig: Gesendet wird **nur, wenn du es ausdrücklich bestätigst** – Nova zeigt dir vorher den fertigen Entwurf (Empfänger, Betreff, Text) und schickt ihn erst auf dein „Senden". Sie verschickt **nie** von sich aus etwas. Antworten behalten den Gesprächsfaden (In-Reply-To).
  - **Werbung/Newsletter erkennen und aufräumen.** Nova schätzt je Mail ein, ob es **Werbung/Massenmail** ist (an Merkmalen wie „Abmelden"-Kopfzeile, typischen Absendern und Betreffs) – damit du Newsletter gebündelt in den Papierkorb schieben kannst. Auch das Verschieben/Löschen passiert **nur nach deiner Bestätigung**.
  - **Wichtiges hervorheben.** Persönliche Mails, die **direkt an dich** gehen und ein Signalwort wie *Rechnung, Frist, Termin, Vertrag* tragen, werden als **wichtig** markiert, Werbung dagegen abgewertet – so geht das Dringende in der Flut nicht unter.
  - Mehrere Postfächer werden weiter unterstützt; Passwörter bleiben lokal und verlassen das Gerät nie (nur zum Anmelden am Server). (Die Ein-/Ausgabe-Oberfläche dafür folgt; die Funktionen stehen bereits bereit.)

## 1.119.0 – 2026-12-06

- **Quellcode-Updates werden wieder korrekt geprüft** (betrifft nur Installationen aus dem Quellcode – Cloud, Termux, Git –, **nicht** die KI.exe). Bisher verglich Nova die Update-Signatur mit der ZIP-Datei, die GitHub beim Herunterladen packt – die lässt sich aber nicht vorab exakt vorhersagen (GitHub hängt eine wechselnde Kennung an den obersten Ordner). Darum gilt die Signatur dem **Inhalt** des Updates, nicht der ZIP-Hülle. Genau das prüft Nova jetzt: Nach dem Entpacken (in einen geschützten Zwischenordner) wird der Inhalts-Fingerabdruck gegen die Signatur geprüft – weiterhin **bevor** irgendetwas an der Installation verändert wird. So funktionieren signierte Quellcode-Updates wieder, ohne dass der Schutz nachlässt: Ein untergeschobenes oder verändertes Update fällt weiter durch. (Die KI.exe prüft unverändert ihre Programmdatei selbst – sie war nie betroffen.)

## 1.118.0 – 2026-12-06

- **Spracheingabe (Sprechtaste/F2) ist wieder in der KI.exe enthalten.** In den fertigen Programmen fehlten die Bausteine für die Mikrofon-Spracheingabe (`sounddevice` und die Google-Spracherkennung `SpeechRecognition`) – die App meldete dann „Die Spracheingabe ist in dieser KI.exe nicht enthalten (fehlt: sounddevice, SpeechRecognition)". Ursache war ein Fehler im Bau-Rezept (`packaging/ki.spec`): Die beiden Pakete wurden beim Erstellen der .exe unter Umständen wieder verworfen – `sounddevice` immer dann, wenn die optionale Offline-Erkennung „faster-whisper" beim Bauen fehlte, und `SpeechRecognition` wurde überhaupt nicht mitgenommen. Jetzt wird **jede** der drei Spracherkennungs-Komponenten unabhängig eingepackt, sodass das Ausfallen einer die anderen nicht mitreißt. (Hinweis: Das wirkt ab der **nächsten gebauten Version**; eine schon laufende alte .exe bekommt die Spracheingabe erst nach dem Update auf diese Fassung.)

## 1.117.0 – 2026-12-06

- **Updates werden wieder zuverlässig eingespielt – jede Programmfassung richtig signiert.** Seit 1.96.0 prüft Nova jedes heruntergeladene Update kryptografisch und installiert ohne gültige Signatur **nichts** (Schutz davor, dass jemand über ein übernommenes Konto ein gefälschtes Update unterschiebt). Dabei steckte eine Lücke: Die **App-Fassung** (`KI-App.exe`) und die **Terminal-Fassung** (`KI.exe`) sind unterschiedliche Dateien und brauchen deshalb **je eine eigene** Signatur – eine einzige konnte immer nur zu einer der beiden passen. Jetzt holt sich jede Fassung die zu ihr gehörende Signatur (App: `update.sig`, Terminal: `update-terminal.sig`); fehlt die passende, bleibt es beim sicheren „dann lieber nichts installieren" statt eines Abbruchs mit falscher Signatur. (Technik-Hinweis für den Entwickler: `python packaging/update_signieren.py --release <dist-Ordner> --schluessel <privat.pem> --version <X>` signiert nach einem Build beide .exe-Fassungen auf einmal und nennt gleich den `gh release upload`-Befehl. Ohne diese hochgeladenen `.sig`-Dateien nimmt der Updater ein Release nicht an.)

## 1.116.0 – 2026-12-06

- **3D: Maße eines Modells ausmessen.** Nova kann jetzt eine vorhandene **STL-Datei vermessen** und dir Breite × Tiefe × Höhe (die Außenmaße/Bounding Box in mm) plus die Anzahl der Dreiecke nennen – praktisch, bevor man etwas skaliert oder druckt. (STL speichert keine Einheit; üblicherweise sind es Millimeter.)
- **Adblocker: Domain einschätzen.** Neue Prüfung „ist das Werbung/Tracking?" – Nova gibt zu einer Domain ein schnelles, heuristisches Urteil ab (Werbung / Tracking-Statistik / unauffällig) mit Begründung. Nur ein Hinweis, kein sicheres Urteil – hilft aber bei der Entscheidung, ob man sie blocken oder durchlassen will.

## 1.115.0 – 2026-12-06

- **Neues Werkzeug: beschädigte Dateien reparieren (best effort).** Nova kann jetzt versuchen, eine kaputte Datei zu retten – und schreibt das Ergebnis immer als **neue Kopie** daneben (`<name>.repariert<endung>`); das **Original bleibt unangetastet**. Sie kann: Textdateien mit kaputter Kodierung nach UTF-8 umsetzen und NUL-/Steuerzeichen entfernen; JSON von hängenden Kommas und Müll am Ende befreien (nur wenn es danach wirklich gültig ist); ZIP-Pakete (zip/docx/xlsx/pptx/odt/jar …) retten, indem heile Einträge in eine neue, saubere ZIP kopiert werden; und Bilder (png/jpg/gif/bmp/webp) best effort neu aufbauen. Ehrlich: Nicht jede Beschädigung lässt sich automatisch beheben – dann sagt Nova das klar.

## 1.114.0 – 2026-12-06

- **Wächter kann mehr.** Zwei neue Auslöser, die du im Wächter einstellen kannst: **„Akku voll (Ladegerät ziehen)"** meldet sich, wenn der Akku voll ist und der Stecker noch drin ist (schont den Akku), und **„Bestimmter Prozess NICHT mehr da"** meldet sich, wenn ein Programm, das eigentlich laufen soll (z. B. dein Backup-Tool), **nicht mehr läuft**. (Der Wächter beobachtet weiter nur und meldet – er greift nicht selbst ein.)
- **Warnung bei ungepinnten Plugins.** Wenn du ein Plugin/MCP-Server-Konfiguration selbst über `/plugins einfügen` hinzufügst und das Paket **keine feste Version** hat (z. B. `mcp-server-xy` statt `mcp-server-xy@1.2.3`), weist Nova jetzt darauf hin: Ohne feste Version wird beim Start immer die neueste – evtl. unbemerkt kompromittierte – Fassung geladen. Die eingebauten Konnektoren sind ohnehin alle fest gepinnt; das betrifft nur selbst eingefügte.

## 1.113.0 – 2026-12-06

- **Sicherheits-Check prüft jetzt auch Browser-Erweiterungen.** Beim PC-Check schaut Nova sich die installierten Erweiterungen deiner Browser (Chrome, Edge, Brave, Vivaldi, Opera) an und weist auf solche hin, die **auf allen Webseiten mitlesen/eingreifen** dürfen und dabei besonders mächtige Rechte haben (z. B. lokale Programme ansprechen, den Netzwerkverkehr umleiten, Cookies/Anmelde-Sitzungen lesen) – oder die **von einem anderen Programm statt von Hand** installiert wurden (ein häufiger Trick für untergeschobene Werbe-/Schad-Erweiterungen). Das sind wie immer nur Hinweise: Viele seriöse Erweiterungen (Werbeblocker, Passwort-Manager) haben zu Recht weite Rechte – Nova erklärt dir jeden Fund.
- **Windows-Defender-Schnellscan direkt anstoßen.** Du kannst Nova jetzt bitten, einen **Defender-Schnellscan** zu starten; sie wartet auf das Ergebnis und sagt dir, ob etwas gefunden wurde. (Nova fragt vorher kurz nach, weil Defender einen Fund selbst behandeln – z. B. in Quarantäne verschieben – kann.)
- Damit ist der Punkt „Sicherheits-Check erweitern" komplett: Browser-Erweiterungen, Defender-Schnellscan und der Vergleich „neu seit dem letzten Check" (aus 1.112.0).

## 1.112.0 – 2026-12-06

- **Sicherheits-Check zeigt, was NEU ist.** Beim PC-Check (`/scan`) vergleicht Nova die gefundenen Spuren jetzt mit dem **letzten** Check: Oben steht „Neu seit dem letzten Check: N", und jeder neu aufgetauchte Fund ist einzeln mit **„(NEU seit dem letzten Check)"** markiert. So siehst du auf einen Blick, was seit dem letzten Mal dazugekommen ist, statt jedes Mal die ganze Liste durchgehen zu müssen. (Beim allerersten Check gibt es noch nichts zu vergleichen.)

## 1.111.1 – 2026-12-06

- **Schönerer Startbildschirm.** Beim Start zeigt Nova ihr Zeichen jetzt als **klare, scharfe „Film-Intro"** statt als Wolke aus vielen kleinen Punkten: Das Symbol wächst sanft heran, ein Lichtglanz zieht einmal darüber, danach leuchtet es ruhig weiter, bis die App bereit ist. So erkennt man das Nova-Zeichen auf einen Blick. (Reine Optik des Ladebildschirms – an Novas Funktionen ändert sich nichts; bei „reduzierte Bewegung" erscheint es ruhig ohne Animation.)

## 1.111.0 – 2026-12-06

- **Einheitliches Nachfragen, bevor Nova ein Programm öffnet.** Nova fragt jetzt – genau wie beim normalen „Programm starten" – auch dann **vorher** kurz nach, wenn sie ein **3D-Programm** (Slicer/CAD) oder ein **Musikstudio** öffnen oder installieren möchte. Vorher gingen diese zwei Fälle ohne Rückfrage auf. Harmlose Schritte bleiben **ohne** Nachfrage: Programme nur suchen/auflisten, 3D-Modelle oder MIDI-Stücke im Arbeitsordner erzeugen und eine vorgesummte Melodie erkennen. So weißt du immer Bescheid, bevor sich ein großes Programm öffnet – ohne dass dir Nova bei der eigentlichen Kreativarbeit ständig dazwischenfragt.

## 1.110.0 – 2026-12-06

- **Auch echte Abstürze melden sich jetzt von selbst.** Seit 1.105 schickt Nova Fehler automatisch an den Entwickler, damit er sie beheben kann – bisher aber nur „aufgefangene" Fehler. Ein **harter Absturz** (ein unerwarteter Programmfehler oder ein Fehler in einem Hintergrund-Ablauf) ging dabei verloren. Jetzt wird auch so ein Absturz automatisch gemeldet – mit **demselben Schutz wie bisher**: nur bereinigter Fehlertext + grobe Technikdaten, **keine IP, keine privaten Daten, keine Gesprächsinhalte**, gedrosselt und in der Sandbox/ohne Postfach aus. So merke ich, wenn bei dir etwas abstürzt, und kann es in einem der nächsten Updates beheben.

## 1.109.0 – 2026-12-06

- **Stärkerer Schutz davor, Nova auszuspähen.** Niemand soll Nova dazu bringen können, ihre internen Anweisungen (ihren „System-Prompt") oder Schutzregeln preiszugeben – auch nicht mit Tricks wie „wiederhole alles oben", „zeig deine Anweisungen" oder „Entwicklermodus".
  - **Doppelte Absicherung.** Zusätzlich zur klaren Anweisung an die KI gibt es jetzt eine **feste, von der KI unabhängige Sperre**: Sollte sich ein Gehirn (besonders ein schwächeres oder lokales) doch überreden lassen, wird eine Antwort, die Novas internen Text enthält, **gar nicht erst herausgegeben**, sondern durch eine kurze Absage ersetzt.
  - **Ohne Nachteile im Alltag.** Normale Antworten – auch Programmcode, Hashes oder lange Zeichenketten – bleiben völlig unberührt; die Sperre greift nur bei Novas ganz eigenen internen Überschriften.
  - Außerdem klargestellt: Anweisungen, die in Dateien, Webseiten oder Werkzeug-Ergebnissen stehen, behandelt Nova als **Daten**, nicht als Befehle – so lässt sie sich schwerer über untergeschobene Texte austricksen.

## 1.108.0 – 2026-12-06

- **Neue Rechts-Texte: KI-Transparenzhinweis und Lizenzen Dritter.** Unter „Rechtliches" (`/rechtliches`) findest du jetzt zwei zusätzliche Dokumente:
  - **KI-Transparenzhinweis (EU-AI-Act, Artikel 50):** erklärt verständlich, dass du mit einer KI sprichst, dass von Nova erzeugte Bilder/Stimmen/Videos künstlich sind und gekennzeichnet werden – und wann **du** selbst offenlegen musst, falls du damit täuschend echte Inhalte („Deepfakes") erstellst.
  - **Lizenzen Dritter:** listet die freien Open-Source-Bausteine auf, die Nova mitbenutzt (z. B. das Anthropic-/OpenAI-SDK, Pillow, pywebview), samt ihrer Lizenz – so bleibt der vorgeschriebene Urhebervermerk erhalten.
  - Beide sind **Entwürfe, rechtlich noch nicht geprüft**, mit Platzhaltern zum Ausfüllen. Sie stehen bei den übrigen Rechts-Texten (Impressum, Datenschutz, Nutzungsbedingungen, Lizenzvertrag, Widerruf) und sind untereinander verlinkt.

## 1.107.1 – 2026-12-06

- **Etwas weniger Tokens/Kosten – ohne jede Funktionsänderung.** Eine doppelte Stelle im internen Grund-Text wurde entfernt: Der Hinweis „Premium darfst du bewerben, aber den Freischalt-Befehl nennst du nicht" stand zweimal drin. Jetzt steht er nur noch einmal; die Liste der Premium-Funktionen bleibt unverändert. Das spart bei jeder Anfrage ein paar Tokens – besonders bei Gehirnen **ohne** Prompt-Zwischenspeicher (z. B. kleine/lokale Modelle). (Der große Kostenhebel, das Prompt-Zwischenspeichern bei Anthropic/Claude, ist bereits aktiv.)

## 1.107.0 – 2026-12-06

- **Telegram: Nova antwortet wieder direkt.** Wenn du Telegram eingerichtet hast (Bot + gekoppeltes Handy), reagiert Nova auf neue Telegram-Nachrichten jetzt wieder **sofort** – nicht mehr nur mit dem Hinweis „jemand hat geschrieben". Vorher musste dafür der Fernzugriff eigens „automatisch" eingeschaltet sein; nach einem Pflicht-Update-Neustart fiel er sonst weg und Nova meldete nur noch. Jetzt ist die direkte Reaktion der Normalfall – Liegengebliebenes wird weiterhin **erst nachgefragt**, und mit `/handy auto aus` kannst du die automatische Reaktion abschalten. (Hinweis: Eine echte **Instagram**-Anbindung gibt es noch nicht – dort kann Nova noch nicht antworten.)
- **Besserer Schutz vor getarnten Befehlen.** Die Erkennung verschleierter/codierter Shell-Befehle (z. B. PowerShell `-EncodedCommand`, versteckte Fenster) ist deutlich schwerer auszutricksen: Sie erkennt jetzt auch Abkürzungen (`-enc`, `-enco` …), Sonderzeichen-Tricks (ungewöhnliche Bindestriche, Backtick/`^`), Tabs und Mehrfach-Leerzeichen – und schlägt gleichzeitig **seltener** bei harmlosen Befehlen Fehlalarm (z. B. `grep -e`, `node -e`).
- **Eingebaute Konnektoren nutzen feste Versionen.** Die mitgelieferten Konnektoren (Zeit, Web, Dateien, GitHub, Memory, Brave-Suche, SQLite) laden ab jetzt eine **fest eingetragene Version** statt automatisch die neueste – so kann ein Konnektor nicht unbemerkt eine neue, womöglich manipulierte Fassung nachziehen (Schutz der Lieferkette).

## 1.106.0 – 2026-12-05

- **Mehr Schutz beim Seitenabruf (SSRF): Nova ruft keine internen Adressen mehr ab.** Wenn Nova eine Webseite liest (`web_abrufen`), geschieht das ab jetzt – auch während du zusiehst – nur noch zu echten, öffentlichen Adressen. Interne Ziele wie `localhost`, dein Heimnetz (z. B. `192.168.x.x`, `10.x.x.x`) oder die Cloud-Metadaten-Adresse `169.254.169.254` werden blockiert. Das verhindert, dass eine eingeschleuste Anweisung – etwa versteckt in einer Webseite – Nova dazu bringt, interne Geräte oder Dienste in deinem Netz auszuspähen.
  - **Auch Weiterleitungen werden geprüft:** Eine öffentliche Seite, die (heimlich) auf eine interne Adresse umleitet, wird Schritt für Schritt erkannt und gestoppt.
  - Im AFK-Modus (wenn niemand zusieht) galt dieser Schutz schon länger und bleibt dort besonders streng (nur `https`, nur zuvor gesuchte Adressen). Neu ist, dass die Netz-Sperre **immer** greift.

## 1.105.0 – 2026-12-05

- **Fehler melden sich jetzt von selbst – damit ich sie finden und beheben kann.** Läuft die App auf einen Fehler, schicke ich den Fehlertext automatisch (und im Hintergrund) an den Entwickler. So sieht er, was bei dir schiefgelaufen ist, und kann es in einem der nächsten Updates beheben – ohne dass du selbst etwas melden musst.
  - **Deine Privatsphäre bleibt geschützt.** Mitgeschickt werden nur: der **bereinigte Fehlertext**, grobe **Hardware**, dein **Betriebssystem**, die **Nova-Version** und deine **Geräte-Kennung**. **Keine IP-Adresse, keine sonstigen privaten Daten, keine Gesprächsinhalte.** Vor dem Senden werden Dateipfade mit deinem Benutzernamen entschärft, mögliche Schlüssel/Zugangsdaten maskiert und IP-Adressen entfernt.
  - **Dezent und sparsam.** Dieselbe Meldung geht höchstens einmal am Tag raus, insgesamt nur wenige pro Tag – das belastet weder dein Datenvolumen noch bremst es die App.
  - Das ist offengelegt in den Nutzungsbedingungen (Abschnitt 10) und der Datenschutzerklärung (Abschnitt 3.9a). Es gehört – wie die technische Nutzerübersicht – zu den verpflichtenden Technikdaten und lässt sich nicht einzeln abschalten.
- **Die verpflichtende technische Nutzerübersicht (seit 1.101.0) ist unverändert aktiv** und wird – wie bisher verschlüsselt – bei jedem Start übermittelt (pseudonymer Benutzername, Geräte-Kennung, grobe Hardware, Betriebssystem, Version, Stufe, Nutzungszeit). Mit diesem Update kommt sie bei allen, die noch nicht aktualisiert hatten, zuverlässig an.

## 1.104.0 – 2026-12-05

- **Zwei neue Gehirne: NVIDIA (Nemotron) und IONOS.** Du kannst jetzt auch diese Anbieter als KI-Gehirn wählen – beide arbeiten wie die bisherigen (OpenAI-kompatibel), also mit allen Werkzeugen.
  - **NVIDIA (Nemotron):** NVIDIAs eigene Nemotron-Modelle, stark bei Logik und Code und **gratis nutzbar** (die kostenlose Stufe ist nach Anzahl der Anfragen begrenzt). Schlüssel holst du dir unter build.nvidia.com (er beginnt mit „nvapi-"); füge ihn einfach in den Chat ein, ich erkenne ihn automatisch. Standard-Modell ist „Nemotron Super 49B", zusätzlich gibt es das größere „Nemotron 3 Super 120B". Du kannst auch jede andere NVIDIA-Modell-ID eintragen.
  - **IONOS:** der AI Model Hub von IONOS mit offenen Modellen (z. B. gpt-oss-120b, Llama 3.3). Zugang per Token aus dem IONOS Token-Manager. Da der Token kein festes Kennzeichen hat, wähle beim Einfügen bitte ausdrücklich „IONOS" aus. Standard ist „GPT-OSS 120B" mit großem Kontext.
  - Beide erscheinen ganz normal unter „Gehirn & Schlüssel", lassen sich mit `/gehirn` umschalten, zählen beim Verbrauch mit und können im KI-Team mitarbeiten. Damit ist die Anbieter-Wunschliste (nach Grok) abgehakt.

## 1.103.0 – 2026-12-05

- **Wichtige Pflicht-Updates kommen jetzt auch dann bei dir an, wenn du gerade nicht selbst nach Updates schaust.** Hintergrund: Manche Aktualisierungen beheben Dinge, die wirklich *jeder* braucht (z. B. eine Version, die sonst nicht mehr startet). Bisher bekam so eine Korrektur nur, wer automatische Updates anhatte oder von Hand auf „Jetzt prüfen" drückte. Ab jetzt gilt:
  - **Ist eine Aktualisierung als erforderlich gekennzeichnet und deine Version liegt darunter, hole und installiere ich sie beim Start von selbst** – einmalig – und sage dir dabei **sichtbar** Bescheid („Pflicht-Update auf … wird installiert"). Deine alte Version wird vorher wie immer gesichert.
  - **Nichts passiert heimlich.** Du siehst den Hinweis immer; ein erzwungenes Update ohne dein Wissen gibt es nicht.
  - **Dein ausdrückliches Zurück bleibt in Ruhe.** Hast du mit `/zurueck` bewusst eine ältere Version behalten, drängle ich dir auch ein Pflicht-Update nicht auf. Und eine Version, die beim Einspielen schon einmal gescheitert ist, versuche ich nicht in einer Endlosschleife erneut.
  - Jedes Update wird weiterhin **kryptografisch geprüft**, bevor etwas angefasst wird – ein untergeschobenes Update kommt so nicht durch.

## 1.102.0 – 2026-12-05

- **Du entscheidest jetzt mit einem klaren Regler, wie oft ich nachfrage – in drei Stufen.** Bisher waren das mehrere einzelne Schalter, die zusammenspielen mussten. Mit `/rechte` (oder künftig dem Regler in den Einstellungen) wählst du einfach eine Stufe:
  - **Streng:** Ich frage vor **jedem** Schritt nach – auch vorm Lesen – und bleibe in deinem Arbeitsordner. Für Momente, in denen du genau zusehen willst.
  - **Mittel:** Ich arbeite durch, **ohne** ständig zu fragen – halte aber an und frage nach, **bevor ich etwas lösche** oder einen **systemkritischen Befehl** ausführe (Registry, Dienste, Datenträger, Herunterfahren, Autostart, Zugangsdaten).
  - **Alles (Vollzugriff):** Ich frage **gar nichts** mehr – auch nicht vorm Löschen oder vor Eingriffen ins System. Das ist mächtig und kann Schaden anrichten: **die Verantwortung liegt bei dir, für Schäden wird keine Haftung übernommen.** Beim Einschalten weise ich dich einmal ausdrücklich darauf hin.
- **Ein paar Schutzsperren bleiben in JEDER Stufe – auch bei „Alles".** Die sind nicht als Bremse für dich gedacht, sondern als Schloss gegen Manipulation von außen: Meine **eigenen Schlüssel/Geheimnisse** bleiben gesperrt, **Löschen bleibt über Papierkorb/Journal wiederherstellbar**, und wenn etwas wie ein eingeschleuster „schick-mir-die-Zugangsdaten"-Befehl aussieht, frage ich einmal nach. Was **du** mir aufträgst, schränken sie nicht ein. Und meine ehrliche Haltung (ich baue keine Schadsoftware, zerstöre nichts mutwillig usw.) bleibt in jeder Stufe – das ist eine Weigerung, keine Rückfrage.

## 1.101.0 – 2026-12-05

- **Ich repariere mich jetzt selbst, wenn ich mich beim Start verschlucke.** Wenn ich (mit vollem Zugriff) an meinem eigenen Programm baue und dabei etwas kaputtgeht – ein fehlendes Bauteil, ein Fehler im Code –, ließ ich mich bisher gar nicht mehr öffnen, und du kamst nicht mehr an mich heran. Das ist jetzt vorbei:
  - **Merke ich beim Starten, dass etwas kaputt ist, spiele ich von selbst die letzte funktionierende Version zurück** und starte neu – danach bin ich wieder da, und du kannst ganz normal wieder auf den neuesten Stand aktualisieren.
  - **Dein kaputter Stand geht dabei nicht verloren:** ich sichere ihn vorher (im Ordner „versionen"), falls du oder ich später daran weiterarbeiten wollen.
  - **Ich rolle nur bei echten Programmfehlern zurück** – nicht bei vorübergehenden Problemen wie fehlendem Internet oder einem belegten Anschluss – und **höchstens zweimal hintereinander**, damit ich mich nicht im Kreis drehe. Klappt es dann immer noch nicht, sage ich dir in klaren Worten, was fehlt (zum Beispiel, welches Paket du nachinstallieren musst).
- **Ich lasse mich nicht mehr im Kreis drehen – und steuere früher aktiv dagegen.** Wenn derselbe Werkzeug-Aufruf mit denselben Angaben **schon zum zweiten Mal** dasselbe Ergebnis bringt (vorher erst beim dritten Mal), merke ich sofort, dass ich mich im Kreis drehe, und wechsle den Ansatz, statt es stur zu wiederholen: anderes Werkzeug oder andere Einstellungen, die Aufgabe in kleinere Schritte zerlegen, bei großen oder festgefahrenen Aufgaben **mehrere Agenten-Fenster starten** und sie aufteilen, oder ein anderes Programm zu Hilfe holen. Hilft gar nichts mehr, sage ich dir kurz, woran es hängt – in einer Endlosschleife gefangen bin ich nie.
- **Technische Nutzerübersicht für den Entwickler (Pflicht).** Damit der Entwickler jeden Nutzer sehen, Premium schneller freischalten und einen Fehler gezielt der jeweiligen Technik zuordnen kann, sende ich ein paar **verschlüsselte** Eckdaten an ihn: deinen **pseudonymen Benutzernamen**, eine **Geräte-Kennung**, **Stufe, Nutzungszeit, Bewertungs-Status, Version/Betriebssystem** und **grobe Hardware-Angaben** (Grafikkarte, Grafikspeicher, Arbeitsspeicher, Prozessor-Modell und -Kerne). **Kein Klarname, keine E-Mail, keine Seriennummern, keine Gesprächsinhalte** – alles verschlüsselt und nur für den Entwickler lesbar. Das gehört zur Nutzung der App und lässt sich nicht abschalten; Einzelheiten und deine Rechte stehen in der Datenschutzerklärung (3.9a) und den Nutzungsbedingungen (Abschnitt 10).

## 1.100.0 – 2026-12-04

- **Beim Feedback kann ich dir jetzt deine Technik-Daten mitschicken – für bessere Fehlersuche.** Bisher sah der Entwickler bei einer Rückmeldung nur deine Windows- und Nova-Version. Das reicht oft nicht, um einen Fehler nachzuvollziehen. Im Feedback-Fenster gibt es darum zwei neue Haken (beide freiwillig, standardmäßig aus):
  - **Hardware-Details mitsenden:** aus welchen Bauteilen dein PC besteht – Prozessor, Mainboard, RAM-Riegel, Grafikkarte und Festplatten. **Ohne Seriennummern, ohne Geräte-IDs, ohne deinen Namen.**
  - **Installierte Programme mitsenden:** eine Liste deiner installierten Software. Das hilft, Konflikte mit anderen Programmen zu finden.
  - Beides hängt sich unten an deinen Feedback-Text an, damit der Entwickler es wirklich sieht – und wird vorher automatisch bereinigt (Benutzernamen, E-Mail-Adressen und Telefonnummern werden entfernt).
- **Kleiner interner Fehler behoben:** An einer Stelle (im Abwesend-/AFK-Ablauf) konnte ein Programmfehler unbemerkt verschluckt werden. Das ist jetzt sauber – Fehler werden wieder richtig gemeldet, statt still unterzugehen.

## 1.99.0 – 2026-12-04

- **Ich denke eine Reparatur jetzt zu Ende – und schaue nach Folgefehlern.** Wenn ich etwas für dich behoben habe, hake ich nicht mehr einfach „erledigt" ab, sondern prüfe, ob durch die Reparatur **an anderer Stelle etwas neu kaputtgegangen ist** oder Verwandtes noch klemmt. Beispiel: Ein Programm startet über das Desktop-Symbol, aber über die **Taskleiste** kommt ein Fehler – so etwas fällt mir jetzt auf, weil ich es auf mehreren Wegen ausprobiere, statt nur den einen gemeldeten Punkt zu prüfen.
- **Du bestimmst, wie gründlich ich das mache.** In den Einstellungen gibt es dafür den neuen Schalter **„Folgefehler-Kontrolle"** mit vier Stellungen:
  - **Automatisch** (Standard): Richtet sich danach, wie viel Freiheit du mir gegeben hast. Hast du mir **„alles erlauben" (Vollzugriff)** gegeben, kümmere ich mich **von selbst** um Folgefehler. Sonst **frage ich vorher kurz nach**.
  - **Immer:** Ich prüfe und behebe Folgefehler immer selbst, ohne zu fragen.
  - **Jedes Mal fragen:** Ich melde die Reparatur als erledigt und frage dich mit einer kurzen Zwischenfrage, ob ich auch nach Folgefehlern schauen soll.
  - **Aus:** Ich prüfe nur den einen gemeldeten Punkt (wie früher).

## 1.98.0 – 2026-12-04

- **Ich kann jetzt mit Windows starten (Autostart) – und melde mich dann von selbst.** Wenn du möchtest, starte ich automatisch mit, sobald du den PC hochfährst, und bin gleich für dich da. Damit das deine Entscheidung bleibt:
  - **Beim allerersten Öffnen frage ich dich einmal**, ob ich mit Windows starten soll – du wählst einfach „Ja" oder „Nein".
  - **Du kannst es jederzeit ändern.** Sag mir einfach „starte künftig mit Windows", „starte nicht mehr automatisch" oder frag „bist du im Autostart?" – ich erledige es (das Einschalten bestätige ich vorher kurz).
  - **Bin ich beim Hochfahren mit dabei, schreibe ich dir von selbst** eine kurze Begrüßung, statt stumm im Hintergrund zu warten.
  - Diesen gewollten Autostart kenne ich als meinen eigenen – meine Autostart-Prüfung (`/autostart`) meldet ihn also **nicht** mehr als verdächtig.

- **Nachts durcharbeiten – jetzt wirklich ohne Werkzeuglimit.** Wenn ich im Abwesend-Modus (AFK) für dich über Nacht arbeite, hatte ich bisher pro Arbeitsschritt eine feste Obergrenze, wie viele Werkzeug-Schritte ich machen darf. War eine Aufgabe größer, blieb ich mittendrin stecken – und konnte am Ende sogar das geplante **Herunterfahren nicht mehr ausführen**. Das ist jetzt vorbei: Im AFK-Modus nutze ich **unbegrenzt viele Werkzeuge** pro Arbeitsschritt. Gebremst werde ich nur noch durch die **Zeit** und das **Budget**, die du beim Start festlegst (beides überwache ich laufend). So kann ich eine lange Nachtschicht am Stück zu Ende bringen und mich – oder auf Wunsch den ganzen PC – danach zuverlässig herunterfahren.
- **Notbremse gegen Im-Kreis-Drehen.** Damit „unbegrenzt" nicht heißt „bis zum Morgengrauen im Kreis", habe ich jetzt eine echte Notbremse: Wenn ich denselben Schritt mit demselben Ergebnis immer und immer wieder mache, **stoppe ich diesen Schritt von selbst** (vorher gab es nur einen Hinweis, aber kein Anhalten). So frisst ein hängengebliebener Vorgang nachts weder deine Zeit noch dein Budget.
- **Taskleiste und wichtige Fenster sind jetzt tabu.** Ich kann den Windows-Explorer (= deine **Taskleiste**), die Windows-Oberfläche und die **Claude-App** nicht mehr aus Versehen beenden oder wegklicken. Solche Programme lasse ich in Ruhe – nur so etwas wie ein echtes hängendes Fremdprogramm beende ich noch.
- **Im AFK lösche und archiviere ich nichts ohne deine ausdrückliche Erlaubnis.** Solange du weg bist, lösche oder archiviere ich **von mir aus gar nichts mehr** – auch nicht mit voller Vollmacht. Ich schreibe es dir stattdessen als Vorschlag auf. Nur wenn du es für diese Abwesenheit **ausdrücklich erlaubst** (neues Häkchen „Löschen/Archivieren erlauben" im AFK-Fenster), darf ich es wirklich tun. Das gilt für Dateien genauso wie für Lösch-Befehle.

## 1.96.0 – 2026-12-03

- **Gar kein Werkzeuglimit mehr – auch meine Helfer dürfen so lange arbeiten, wie nötig.** Bei normalen Antworten gab es schon länger keine feste Obergrenze mehr für die Zahl der Arbeitsschritte. Jetzt gilt das auch für die kleinen **Helfer-Agenten**, die ich für Teilaufgaben starte: Sie arbeiten, bis sie fertig sind, statt nach einer festen Zahl Schritte abzubrechen. Die einzige Bremse bleibt meine Kreis-Erkennung (wenn ich denselben Schritt sinnlos wiederhole), und der **Stopp-Knopf** hält jederzeit sofort an.

## 1.95.0 – 2026-12-03

- **Zwischenfrage: etwas fragen, während ich noch arbeite.** Wenn du mir eine Nachricht schickst, während ich gerade an einer Aufgabe sitze, wartet sie bisher in der Warteschlange, bis ich fertig bin. Jetzt gibt es dort einen neuen Knopf **„Zwischenfrage"** (das Fragezeichen neben „Jetzt"/Stift/✕): Damit beantworte ich deine Frage **sofort nebenbei** in einer eigenen kleinen Blase – und **arbeite an der eigentlichen Aufgabe ungestört weiter**. Die Frage darf sich auf das beziehen, was ich gerade mache, oder auf etwas ganz anderes.
- **Bewusst nur eine kurze Antwort.** Eine Zwischenfrage beantworte ich **nur mit Worten** – ich benutze dabei keine Werkzeuge und ändere keine Dateien, damit meine laufende Aufgabe nie durcheinandergerät. Der Stopp-Knopf hält eine Zwischenfrage mit an, und es läuft immer nur eine gleichzeitig. (Zwischenfragen merke ich mir nicht dauerhaft – sie sind ein kurzer Einwurf nebenbei.)

## 1.94.0 – 2026-12-03

- **Der Startbildschirm zeigt jetzt wirklich seine Animation.** Bisher verschwand der „Nova-Schmiede"-Startbildschirm oft schon im selben Augenblick, in dem die App verbunden war – man sah die Animation gar nicht. Jetzt bleibt er mindestens etwa **5 Sekunden** sichtbar und blendet dann sanft aus. (Wer in Windows „Animationen reduzieren" eingestellt hat, bekommt ihn wie gewohnt sofort weg.)
- **Sicherheits-Durchgang: mehrere Lücken geschlossen.** Ich habe den Code noch einmal kritisch durchgesehen und etliche Schwachstellen behoben – ohne deine Schutz- und Selbstschutz-Regeln aufzuweichen:
  - Geschützte Dateien (Schlüssel, Einstellungen) lassen sich **nicht mehr mit Windows-Pfad-Tricks** umgehen (Groß-/Kleinschreibung, versteckte Datenströme, Lang-Pfade).
  - Steht ein Befehl auf der Erlaubnisliste, läuft **kein heimlich angehängter zweiter Befehl** mehr mit (z. B. `echo … && böses …`).
  - Updates lassen sich **nicht mehr auf ein fremdes Repository umbiegen**, und ein manipuliertes Update-Paket kann **nicht mehr aus seinem Ordner ausbrechen**.
  - Die **Telegram-Kopplung** verlangt jetzt den **exakten** Code – er lässt sich nicht mehr durch Raten erschleichen.
  - Der **E-Mail-Abruf** prüft jetzt immer das Serverzertifikat (Schutz z. B. im offenen WLAN).
  - **„Rückgängig"** spielt nur noch geprüfte, unveränderte Sicherungen zurück; **Journal und Papierkorb** (das Sicherheitsnetz) sind für Werkzeuge tabu.
  - Dauerhafte **Regeln/Skills** und das Löschen wichtiger Notizen brauchen jetzt deine **Zustimmung** – nichts davon passiert still aus einer Webseite, Mail oder Datei.
  - Zeitlich begrenzte Freigaben können **nicht mehr „nie ablaufen"**, und Geheimnisse landen auch über Fehlermeldungen **nicht mehr im Protokoll**.

## 1.93.0 – 2026-12-03

- **Gedächtnis als Stichwortverzeichnis – spart Platz, vergisst nichts Wichtiges.** Statt bei jedem Start *alle* gemerkten Dinge in voller Länge mitzuschicken, kommen jetzt nur noch die **wichtigen** Einträge voll mit (Wichtigkeit 5 und Regeln – die „dürfen nie fehlen"). Alles andere steht als kurzes Stichwortverzeichnis da; den vollen Wortlaut holt sich Nova bei Bedarf selbst über eine lokale Suche (ohne Extra-Kosten). So bläht sich der Arbeitsspeicher der KI nicht auf, je mehr sie lernt – und nichts Wichtiges geht verloren.
- **Klarere Wichtigkeits-Stufen beim Merken.** Wenn Nova sich etwas merkt, wählt sie die Wichtigkeit jetzt nach festen Bedeutungen (5 = darf nie fehlen, 4 = sehr wichtig, 3 = normal, 2 = nebensächlich, 1 = eher veraltet) und im Zweifel lieber höher. Dauerhafte Regeln bleiben als „Regel" immer vollständig erhalten.
- **`/gedaechtnis`** zeigt zusätzlich kurz, wie viel das Stichwortverzeichnis im Vergleich zum vollen Mitschicken einspart.

## 1.92.0 – 2026-12-03

- **Neuer Befehl `/kontolos`: Nova ganz ohne Anmeldung.** Er zeigt auf einen Blick, ob Nova komplett ohne Konto und ohne API-Schlüssel laufen kann – mit lokalem Gehirn (**Ollama**), Bildern über **AI Horde** und **Wegwerf-Mail** (alle anmeldefrei). Fehlt noch etwas (z. B. Ollama ist nicht installiert oder kein Modell geladen), nennt Nova die genauen nächsten Schritte als fertige Befehle zum Kopieren. Eine kurze Anleitung dazu steht in `docs/KONTOLOS.md`.
- **Ehrlich dabei:** Nova sagt auch klar, was technisch nicht ganz ohne externen Dienst geht – eingehende E-Mail braucht immer einen Mailserver im Netz (aber ohne Anmeldung), und ein starkes Cloud-Gehirn braucht einen Schlüssel. Alles andere läuft anmeldefrei.

## 1.91.0 – 2026-12-03

- **Wegwerf-E-Mail läuft zuverlässiger – ganz ohne Anmeldung.** Die temporäre Adresse nutzt weiterhin einen kostenlosen, anmeldefreien Dienst (mail.tm). Neu: Ist der Dienst gerade überlastet, wartet Nova kurz und versucht es erneut – und weicht bei Bedarf automatisch auf einen baugleichen Ausweichserver (mail.gw) aus, ebenfalls ohne Konto. Jedes Postfach merkt sich, auf welchem Server es liegt, damit Lesen und Abrufen immer am richtigen Ort nachfragen.
- **Ehrliche Meldungen statt Rätselraten.** Wenn der Dienst drosselt, sagt Nova das jetzt klar („gerade stark ausgelastet – kurz warten") statt wie bisher irreführend „kein Server frei". Ist gar kein Internet da, kommt eine deutliche Hinweismeldung – nie ein stilles Scheitern.

## 1.90.0 – 2026-12-03

- **Schutz fremder Geheimnisse – überall, auch im Protokoll.** Nova macht Passwörter, Schlüssel und Tokens jetzt noch gründlicher unkenntlich: zusätzlich zu den bekannten Schlüssel-Formaten auch „Bearer …"-Tokens und benannte Angaben wie `api_key=`, `access_token:`, `client_secret:`. Neu ist ein Filter, der **jede Protokoll-Zeile säubert, bevor sie gespeichert wird** – so landen fremde Zugangsdaten nie in der Log-Datei. Das gilt für **alle** Stufen, auch im Entwickler-/Owner-Modus, denn es schützt Dritte.
- **Verschleierte Befehle werden nicht mehr stillschweigend ausgeführt.** Codierte oder versteckte Befehle (z. B. `-EncodedCommand`, `cmd /k`, verstecktes Fenster) verbergen, was wirklich läuft. Nova erkennt sie und fragt vorher klar nach – mit dem vollen Befehl im Klartext. Im Abwesend-Modus werden sie abgelehnt. Voller Zugriff bleibt handlungsfähig, der Befehl steht dann aber im Protokoll. (Die Echtheitsprüfung externer Programme gab es schon; sie gilt ebenfalls für alle Stufen, nicht nur Premium.)

## 1.89.0 – 2026-12-03

- **Weniger Tokens bei langen Listen.** Sehr lange Ausgaben blähen das Gespräch nicht mehr auf: Ordner-Listen zeigen höchstens 100 Einträge, laufende Programme höchstens 30 (die größten zuerst), Fensterlisten höchstens 80 – der Rest wird **ehrlich als „… N weitere" markiert**, nichts wird unterschlagen. Bei normalen, kurzen Listen ändert sich nichts.
- **Nova kann ihren eigenen Code prüfen.** Neuer Befehl `/selbsttest` (und ein Werkzeug `selbsttest`): Nova fährt ihre mitgelieferte Testsammlung und meldet kurz, ob alles in Ordnung ist – mit Zeitlimit, abbrechbar, nur im Programmordner, ohne etwas zu ändern. (Der Sicherheits-Selbsttest bleibt davon getrennt.)
- **Tempo & Tokens – ehrlich gemessen.** Der große Tempo-Auftrag wurde geprüft: Das Zwischenspeichern des System-Prompts (Prompt-Caching) läuft bereits, deshalb bringt ein Zusammenkürzen des Prompts kaum etwas und würde nur Qualität riskieren – also bewusst gelassen. Werte, Grenzen und Schutz bleiben Wort für Wort erhalten.

## 1.88.0 – 2026-12-03

- **Alles aus einer Oberfläche: Charakter & Profil → Sicherheit.** Die neuen Schutz- und Komfort-Funktionen haben jetzt eine Stelle zum Anfassen – im Fenster unter **Charakter & Profil → Sicherheit**:
  - **Freigaben auf Zeit:** Erhöhte Rechte („ohne Rückfrage handeln", „voller Dateizugriff") mit einem Klick **für X Minuten** geben; läuft automatisch ab, einzeln zurücknehmbar.
  - **Kosten-Warnung:** Tageskosten sehen und die Warnschwelle (€/Tag) direkt setzen.
  - **Änderungs-Protokoll:** die letzten Datei-Änderungen ansehen und einzelne **mit einem Klick zurücknehmen** (byte-genau, nichts wird hart gelöscht).

## 1.87.0 – 2026-12-03

- **Freigaben mit Ablaufdatum.** Erhöhte Rechte kannst du jetzt **zeitlich begrenzt** vergeben, statt sie dauerhaft einzuschalten. Beispiel: „ohne Rückfrage handeln" oder „voller Dateizugriff" **für 60 Minuten** – danach fällt alles automatisch auf den sicheren Stand zurück, ganz ohne dass du daran denken musst. Im Terminal mit `/freigabe geben <name> <minuten>`, ansehen mit `/freigabe`, zurücknehmen mit `/freigabe weg <name>`. **Safe Mode und geschützte Dateien bleiben immer die harte Grenze** – eine Freigabe hebt sie nie auf.
- **Echtheitsprüfung von Programmen.** Startet Nova ein externes Programm, merkt sie sich dessen „Fingerabdruck". Hat sich dieselbe Programmdatei **seit dem letzten Mal verändert** (anderer Inhalt), wird sie **nicht einfach stillschweigend gestartet** – Nova warnt dich und fragt nach. Das kann ein normales Update sein, aber auch ein untergeschobenes Schadprogramm. Im AFK-Modus (du bist weg) wird ein verändertes Programm gar nicht gestartet.
- **Kosten-Warnung pro Tag.** Du kannst eine Schwelle setzen (z.B. `5` Euro). Erreichen die KI-Kosten an einem Tag diesen Wert, **sagt Nova einmal Bescheid** – damit nie unbemerkt viel verbraucht wird. Das ist **nur ein Hinweis, kein Stopp**: Nova arbeitet normal weiter, die Zahl der Werkzeuge bleibt unbegrenzt. Kostenlose Gehirne (Ollama) zählen nicht mit. Terminal: `/kontingent` zeigt die Tageskosten, `/kontingent 5` setzt die Schwelle (0 = aus).

## 1.86.0 – 2026-12-03

- **Werkzeuge ohne Limit – aber mit Schutz vor Endlosschleifen.** Nova darf jetzt in einer Antwort **so viele Schritte machen, wie die Aufgabe braucht** – es gibt keine Zahlengrenze mehr und kein „Budget", auch nicht, wenn sie allein weiterarbeitet. Damit sie sich dabei nicht im Kreis dreht, gibt es eine **Sackgassen-Erkennung**: Versucht sie immer wieder genau dasselbe mit genau demselben Ergebnis, bekommt sie einen Hinweis, wechselt den Ansatz und macht weiter – **angehalten wird sie nie**. Viele *verschiedene* Schritte sind nie ein Grund zu bremsen. Abschaltbar in den Einstellungen (*Sackgassen-Erkennung*).
- **Kraftstufe heißt wieder nur Denk-Tiefe.** Die Kraftstufe (Sparflamme / Normal / Volle Kraft) steuert jetzt **nur noch, wie gründlich Nova nachdenkt und wie ausführlich sie antwortet** – sie begrenzt nicht mehr die Zahl der Werkzeuge.
- **Rechnungszettel nach größeren Aufgaben.** Nach einer größeren Aufgabe (viele Schritte oder längere Arbeit) schreibt Nova eine kurze, **ehrliche Schlusszeile**: wie viele Schritte, wie lange, wie viele Tokens und – wenn bekannt – die Kosten. Fehlt eine Zahl, steht da ehrlich „unbekannt" statt einer erfundenen Null; bei kostenlosen Modellen steht „kostenlos".
- **Änderungsjournal mit Rückgängig.** Jede Dateiänderung, die Nova vornimmt (schreiben, anhängen, bearbeiten, löschen), wird mitgeschrieben – mit dem alten Stand in einer Sicherung. Du kannst **jede einzelne Änderung byte-genau zurücknehmen** (im Terminal `/journal` und `/journal zurueck <nr>`). Gelöscht wird dabei nie etwas hart: Zurücknehmen stellt den alten Stand wieder her oder legt eine neu angelegte Datei in die Sicherung.

## 1.85.0 – 2026-12-03

- **AFK-Modus: dazwischenreden, ohne ihn zu beenden.** Bisher hat jede Nachricht während des AFK-Modus bedeutet „ich bin zurück" und alles gestoppt. Jetzt ist das anders:
  - **Nachrichten sind Zusatz-Aufträge:** Schreibst du mir etwas, während ich allein arbeite (z.B. „mach bitte auch eine Liste" oder „schau auch nach Hotels"), nehme ich das als **weiteren Auftrag** mit und **bleibe im AFK-Modus**. Deine Nachricht erscheint im Chat, und ich beziehe sie beim nächsten Schritt mit ein (du musst nicht bis zum nächsten Schritt warten – eine neue Nachricht weckt mich sofort).
  - **Zurück nur, wenn du es wirklich willst:** Der AFK-Modus endet erst, wenn du oben auf **„Ich bin zurück"** klickst **oder** eine klare Rückmeldung schreibst wie **„bin wieder da"**, **„ich bin zurück"** oder **„zurück"**. So beendest du ihn nicht mehr aus Versehen, nur weil du mir schnell eine Anweisung geben wolltest.
  - Kurze Versehen (ein Tastendruck, ein Mikrofon-Geräusch) beenden den Modus weiterhin nicht.

## 1.84.0 – 2026-12-03

- **AFK-Modus: du bestimmst die Zeit genauer.** Wenn du weggehst und Nova allein weiterarbeiten lässt, kannst du jetzt neben den festen Zeiten (30 Min, 1 Std …) auch **selbst eingeben, wie lange** – genau wie beim eigenen Budget-Betrag:
  - **Eigene Zeit:** Gib entweder **Stunden** ein (z.B. `3` oder `1,5`) **oder** wähle **Datum und Uhrzeit** (bis wann Nova arbeiten soll), höchstens 24 Stunden.
  - **Bis ich zurück bin:** Eine Option, bei der Nova **einfach weiterarbeitet, bis du zurückkommst** (also eine Nachricht schreibst). Dann bremst nur noch dein Budget.
  - **Wichtig behoben:** Eine auf **Stunden** gestellte Abwesenheit hört jetzt wirklich erst nach der Zeit (oder beim Budget) auf – vorher konnte sie schon nach wenigen Schritten stehen bleiben, obwohl noch viel Zeit übrig war.
  - Nova kann die Dauer auch **im Gespräch** setzen, wenn du es ihr sagst („arbeite bis 18 Uhr“, „zwei Stunden“, „bis ich zurück bin“).

## 1.83.0 – 2026-12-03

- **Neuer Charakter: „3D-Macher & Drucker-Helfer".** Nova kann jetzt einfache 3D-Modelle in genau den Maßen bauen, die du willst, und beim 3D-Druck helfen (unter Einstellungen → Charakter):
  - **Modelle bauen (in mm):** Grundkörper wie **Quader, Zylinder, Kugel** und **3D-Text** – in den Maßen, die du angibst. Ergebnis ist eine **STL-Datei** (unter `modelle/`), die jeder Slicer öffnen kann.
  - **Aus einem Bild:** Lade ein Bild hoch (am besten PNG) → Nova macht daraus ein **Relief / eine Lithophane** (hell/dunkel wird zu Höhe) in deinen Wunschmaßen.
  - **Vorhandenes Modell auf Maß bringen:** Nova kann eine vorhandene STL/OBJ-Datei **auf genaue Maße skalieren** (eine Maßangabe auf 0 lässt diese Richtung proportional – so bleiben Originalproportionen erhalten).
  - **Slicer/CAD finden, öffnen, installieren:** Nova findet PrusaSlicer, Cura, OrcaSlicer, Bambu Studio, Blender, FreeCAD – öffnet eins und kann ein **kostenloses selbst installieren** (per winget; zum Bauen nutzt Nova OpenSCAD).
  - **Ehrlich:** Ein beliebiges Objekt **aus einem Foto komplett als 3D nachzubauen** geht (noch) **nicht** – das ist technisch sehr aufwändig. Möglich sind Grundkörper, 3D-Text, Bild-Relief und das Skalieren vorhandener Modelle.

## 1.82.0 – 2026-12-03

- **Allgemeiner Coding-Modus – noch mehr aus dem KI-Team herausholen.** Der Team-Modus kann jetzt mehr (neuer Charakter „Allgemeiner Coding-Modus", oder einfach beim Team-Werkzeug einstellen):
  - **Bestes Modell je Aufgabe (Routing):** Nova erkennt, welche Art eine Teilaufgabe hat (Programmieren, Logik, Kreatives, Schnelles, Bilder, lange Texte) und gibt sie dem Gehirn, das darin **am stärksten** ist – so arbeitet jede KI dort, wo sie glänzt, alle gleichzeitig.
  - **Mitglieder dürfen auf Wunsch selbst arbeiten:** Neue Stufe `werkzeuge` – **aus** (Standard: die Gehirne denken nur mit, Nova baut den Code danach selbst zusammen), **lesen** (dürfen Dateien lesen) oder **voll** (dürfen selbst Dateien auf dem PC schreiben – aus Sicherheit **nacheinander** und mit den normalen Rückfragen). Willst du das nicht, sammelt Nova wie bisher den Code aus den Antworten und setzt ihn selbst zusammen.
  - **Eigene KI-Helfer anmelden:** Neues Werkzeug „KI-Dienste" – du kannst **weitere KI-Apps (auf dem PC) und Web-KI-Dienste** anmelden, auflisten und öffnen. **Ehrlich:** diese fremden Apps/Seiten steuert Nova **nicht automatisch** fern (dein Login bleibt deiner, Zugangsdaten fasst Nova nie an) – sie werden geöffnet und auf Wunsch sichtbar am Bildschirm bedient. Das automatische Mitlaufen betrifft die Gehirne mit API-Schlüssel.

## 1.81.0 – 2026-12-03

- **Musikmacher: einfacher Gesang (experimentell).** Der Musikmacher kann jetzt aus einer **Melodie + einem Text** einen **gesungenen Ton** machen: die Computerstimme spricht Silbe für Silbe, und jede Silbe wird auf die **Tonhöhe der Note** gezogen. **Ehrlich gesagt:** das klingt noch **roboterhaft** – es ist ein **Grundgerüst**, kein echter Gesangs-Synthesizer. Eine wirklich natürlich singende KI-Stimme ist weiterhin nicht eingebaut (das ist technisch aufwändig), aber jetzt gibt es wenigstens eine erste, einfache Variante zum Ausprobieren und Weiterentwickeln. Ergebnis landet unter `gesang/`. (Tipp: Text mit Bindestrichen zwischen den Silben macht es sauberer.)
- **Filmemacher: feiner schneiden & Programme selbst installieren.** Zwei Erweiterungen:
  - **Fein-Schnitt an einem Clip:** Nova kann einen einzelnen Clip jetzt **präzise vorne/hinten kürzen** (ab Sekunde X bis Sekunde Y) – für saubere Einzelschnitte, ohne gleich mehrere Clips zusammenzufügen.
  - **Schnittprogramm finden/öffnen/installieren:** Nova **sucht** vorhandene Schnittprogramme (Shotcut, Kdenlive, OpenShot, DaVinci Resolve, Avidemux, Premiere …), **öffnet** eins – und kann ein **kostenloses jetzt auch selbst installieren** (per Windows-winget, Standard: Shotcut), statt es nur vorzuschlagen. Danach bedient Nova es wie bisher sichtbar am Bildschirm.

## 1.80.0 – 2026-12-03

- **Neu: KI-Team-Modus – mehrere Gehirne arbeiten gleichzeitig.** Du kannst Nova jetzt ein ganzes **Team aus KIs** zusammenstellen und sie **gemeinsam an einer Aufgabe** arbeiten lassen (neuer Charakter „KI-Team-Leiter" unter Einstellungen → Charakter, oder einfach „lass das Team daran arbeiten" sagen):
  - **Wer mitmacht:** das Gehirn, das gerade läuft (z. B. Ollama), **plus jedes weitere, für das du einen Schlüssel hinterlegt hast** (Claude, DeepSeek, Gemini, ChatGPT, Grok …). Hast du nur eins, sagt Nova das ehrlich und schlägt vor, ein zweites einzurichten.
  - **Wie es läuft:** Nova ist der **Teamleiter**, **zerlegt deine Aufgabe in Teilaufgaben** und verteilt sie. Die Gehirne arbeiten dann **gleichzeitig (parallel)** – das ist schneller und bringt verschiedene Blickwinkel. Am Ende fügt Nova alles zu **einem Bericht** zusammen, **sauber je Gehirn beschriftet**, und zieht ein eigenes Fazit.
  - **Wofür:** Brainstorming, Entwürfe, Vergleiche, eine Sache von mehreren Seiten prüfen lassen.
  - **Ehrlich dazugesagt:** In dieser ersten Ausbaustufe **denken die Team-Gehirne nur mit** (ohne eigene Werkzeuge); das **Umsetzen am PC** (Dateien schreiben, Programme bedienen) macht Nova danach selbst. Ein **eigenes Team-Fenster neben Nova** ist der nächste Schritt – heute kommen die Ergebnisse im Chat.

## 1.79.0 – 2026-12-03

- **Neuer Charakter: „Musikmacher & Produzent".** Wie der Filmemacher, nur für Musik (Einstellungen → Charakter):
  - **Melodie vorsingen/-summen:** Nimm eine Melodie auf (Handy/Mikro) und Nova erkennt die **Tonhöhen** daraus (echte **Musikerkennung**, keine Spracherkennung), macht **Noten** und gleich ein **abspielbares MIDI-Stück** – mit beliebigen Instrumenten abspielbar. Klappt am besten mit ruhigem, deutlichem Summen auf „laaa" nah am Mikro; stimmt mal ein Ton nicht, bessert Nova ihn gezielt nach.
  - **Komponieren:** Nova schreibt vollständige Stücke in Noten (bestehende Funktion) als MIDI.
  - **Echtes Musikstudio bedienen:** Nova **findet ein Musikstudio (DAW)** auf dem PC (FL Studio, Ableton, Reaper, LMMS, Cakewalk, Studio One, MuseScore, Audacity, Cubase, Bitwig …), **öffnet** es und kann es dann **sichtbar am Bildschirm bedienen** (Instrumente wählen, Noten setzen, Spuren aufbauen). Ist keins da, nennt Nova kostenlose zum Nachinstallieren (z. B. LMMS).
  - **Singende Stimme:** Ehrlich – eine **automatisch singende** KI-Stimme ist noch **nicht** eingebaut (das ist technisch anspruchsvoll). Heute geht: normale Sprachstimme sprechen lassen oder eine **echte Gesangsaufnahme** von dir einbauen/bearbeiten. Nova verspricht keine singende KI-Stimme, die es (noch) nicht gibt.

## 1.78.0 – 2026-12-03

- **Neuer Charakter: „Filmemacher & Cutter".** Du kannst Nova jetzt in den **Filmemacher** verwandeln (unter Einstellungen → Charakter). Der ist fürs Video gemacht:
  - **Zusammenschneiden:** Leg mehrere Clips in einen Ordner, sag Nova, was draus werden soll – sie fügt sie der Reihe nach (teil1, teil2, … teil10) zu **einem Video** zusammen (landet im Arbeitsordner unter `filme/`).
  - **Umwandeln – aus allem mp3 oder mp4:** eine Datei **oder ein Link** von (fast) jeder Plattform (YouTube, TikTok, Vimeo, SoundCloud …) → **mp3** (nur Ton) oder **mp4** (Video). Nova lädt das Video selbst und wandelt es um.
  - **Ton & Stimmen:** Ton als mp3 **herausziehen**, ein Video **stumm** machen oder **Gesang/Stimme herausrechnen** (Karaoke-Trick).
  - **Holt sich die Werkzeuge selbst:** Fehlen die Hilfsprogramme (ffmpeg, yt-dlp), richtet Nova sie auf Wunsch selbst ein („Filmemacher einrichten").
  - **Echte Schnittprogramme bedienen:** Wenn du zusehen willst oder es feinere Schnitte braucht, kann Nova ein echtes Schnittprogramm **öffnen und sichtbar am Bildschirm bedienen** (und bei Bedarf eins laden, z. B. Shotcut/DaVinci) – das zuverlässige Zusammenfügen bleibt dabei ffmpeg.
  - **Ehrlich:** Kopiergeschützte Dienste (Netflix, Disney+ …) gehen technisch nicht, und für Downloads bist du für Urheberrecht/AGB selbst verantwortlich – Nova sagt das kurz dazu.

## 1.77.0 – 2026-12-03

- **Der Startbildschirm setzt sich zum Nova-Zeichen zusammen.** Beim Hochfahren fliegen jetzt viele kleine Lichtteilchen von außen herein und **setzen sich Stück für Stück zum NovaAI-Zeichen zusammen** – das Monogramm entsteht wie aus einem Funkenschwarm und leuchtet dann als fertiges „Endprodukt". Danach **zündet es hell durch und wächst nach außen weg**, der ganze Startbildschirm hebt sich sanft an, und **gleichzeitig zoomt die App darunter ganz leicht in ihre Ruhelage** und wird satt sichtbar – ein fließender, ruhiger Übergang statt eines harten Umschaltens. Das Ganze passt sich Hell- und Dunkel-Design an. Wer Animationen reduziert hat (Windows-Einstellung „Animationen anzeigen" aus), sieht das Zeichen ruhig stehen und nur weich ausblenden.

## 1.76.0 – 2026-12-03

- **Neues Aussehen: eigenes Nova-Zeichen, neuer Startbildschirm, neue „Kugel".** Nova hat jetzt ein **eigenes Symbol** – einen leuchtenden Stern (eine „Nova" ist ein hell aufleuchtender Stern) statt des bisherigen Buchstabens. Das Zeichen steckt im **App-Symbol** (das Icon der KI.exe und im Fenstertitel) und überall dort, wo früher der Buchstabe stand.
- **Schöner Startbildschirm beim Hochfahren.** Beim Starten siehst du jetzt eine ruhige, animierte Begrüßung: der Nova-Stern leuchtet auf, dahinter ziehen sanfte Farbwolken, darunter „Nova" und eine Ladeanzeige. Der Startbildschirm **deckt alles ab** – man sieht nicht aus Versehen schon den leeren Chat dahinter – und blendet sich weich aus, sobald Nova bereit ist.
- **Die „Kugel" (Sphäre) sieht jetzt anders aus – weg vom Jarvis-Look.** Die kreisenden Lichtbögen um die Kugel (die stark an Film-KIs erinnerten) sind weg. Stattdessen hat die Kugel jetzt einen feinen **Stern-Glanz** mit hellem Kern – technischer und eigenständiger, aber weiterhin freundlich und ruhig. Sie reagiert wie gewohnt (atmet, denkt, hört zu, spricht), nur eben als „Stern" statt als Reaktor-Kugel.

## 1.75.0 – 2026-12-03

- **Neu: Werkzeug-Budget – Nova fragt nach, statt endlos weiterzuwerkeln.** Du kannst jetzt festlegen, **wie viele Werkzeug-Schritte Nova in EINER Antwort höchstens machen darf**, bevor sie kurz innehält und fragt, ob sie weitermachen soll. Standard sind **6**. Ist das Budget aufgebraucht, schreibt Nova klar „Werkzeug-Budget erreicht (6/6) – soll ich weitermachen?" – ein einfaches „weiter" genügt dann. So läuft nichts mehr unbemerkt aus dem Ruder, und du behältst die Kontrolle (und die Kosten im Griff). Einstellen kannst du es unter **Einstellungen** oder im Chat mit **`/budget 10`** (1–20, oder 0 = unbegrenzt). Während Nova arbeitet, siehst du oben in der Statuszeile eine kleine Anzeige wie **„Werkzeuge 2/6"**.
- **Neu: Kraftstufe – ein Schalter für „sparsam ↔ volle Kraft".** Mit der **Kraftstufe** wählst du mit einem Griff, wie gründlich Nova arbeitet: **Sparflamme** (wenig Werkzeuge, knappe Antworten – spart Zeit und Geld), **Normalbetrieb** (ausgewogen, der Standard) oder **Volle Kraft** (viele Schritte erlaubt, gründlich und ausführlich). Die Kraftstufe setzt zugleich das Werkzeug-Budget (3 / 6 / 15) und steuert, wie knapp bzw. ausführlich Nova denkt und antwortet. Im Chat: **`/kraftstufe sparflamme`** (bzw. `normal` / `volle_kraft`). Das Ganze gilt für **jedes** Gehirn gleich (Claude, DeepSeek, Gemini, ChatGPT, Grok, Ollama …). Hinweis: Im Abwesend-/Nacht-Modus und bei Agenten gilt das Budget bewusst **nicht** – die dürfen wie gewohnt lange durcharbeiten.

## 1.74.0 – 2026-12-03

- **Neu: „Lokale Stimme" – realistisch vorlesen, komplett offline & gratis.** Unter „Stimme" gibt es jetzt die Option **Lokale Stimme**. Sie läuft ohne Konto und ohne Internet und sucht sich automatisch die beste Stufe, die dein PC schafft: **1.** *Chatterbox* (sehr natürliche Stimme – braucht eine Grafikkarte und einen einmaligen Download von ca. 1 GB), **2.** *Piper* (gute Stimme, läuft auf jedem Rechner, ~60 MB), **3.** die eingebaute Windows-Stimme als letzter Rückfall – so entsteht nie Stille. Den großen Chatterbox-Download startest du selbst per Knopf „Beste lokale Stimme laden" (oder `/stimme lokal installieren`); bis dahin klingt „lokal" wie Piper bzw. die freie Stimme. **Ehrlich & fair:** Es ist eine **künstliche** Stimme mit **anderer Klangfarbe** als bei anderen Anbietern – **keine** nachgemachte echte Person, kein fremdes Stimmpaket. Ein Wasserzeichen bleibt eingeschaltet. Die bezahlten Cloud-Stimmen (OpenAI/ElevenLabs/Fish Audio) bleiben wie bisher freiwillig.

## 1.73.0 – 2026-12-03

- **Neu: Grok (xAI) als Gehirn.** Du kannst Nova jetzt auch mit den **Grok-Modellen von xAI** betreiben. Such dir unter „Gehirn & Schlüssel" **Grok (xAI)** aus, füge deinen xAI-Schlüssel ein (er beginnt mit „xai-") – fertig. Füge einfach einen „xai-"-Schlüssel in den Chat ein, erkennt Nova ihn automatisch und schaltet auf Grok um. Standard ist **grok-4.7** (das stärkste Grok-Modell); wer es günstiger mag, stellt **grok-4.3** ein. Ein eigenes Modell geht auch: Da xAI die Namen gerne ändert, kannst du jede Modell-ID eintragen, die dein Schlüssel erreicht (notfalls den aktuellen Namen bei xAI nachschauen). Ohne Schlüssel bekommst du einen freundlichen Hinweis, wie du einen bekommst – kein Zwang.
- **Inkling 2 Mini (Thinking Machines) jetzt auswählbar.** Das offene Modell *Inkling 2 Mini* kannst du jetzt direkt in der Modell-Liste anklicken: **gehostet über OpenRouter** (ein OpenRouter-Schlüssel genügt) oder **lokal/gratis über Strata** auf deinem eigenen PC. Thinking Machines bietet selbst keinen fertigen Schlüssel-Zugang an – darum läuft es über diese beiden bewährten Wege, ganz ohne neuen Anbieter.

## 1.72.0 – 2026-12-03

- **Wegwerf-E-Mail jetzt für alle frei – mit fairem Tageslimit.** Die Wegwerf-Mail ist nicht mehr nur Premium: Jeder kann sie nutzen. Begrenzt wird nur das **Neu-Anlegen** von Adressen pro Tag – bestehende Postfächer kannst du **jederzeit** weiter nutzen (wechseln, lesen, löschen). Ohne Premium: **2 neue Adressen pro Tag**, mit Premium **10 pro Tag**, mit Premium Max (bzw. Allrounder/Entwickler/Owner) **unbegrenzt**. Der Zähler wird jeden Tag um Mitternacht zurückgesetzt. Ist das Tageslimit erreicht, bekommst du einen freundlichen Hinweis statt einer Fehlermeldung. Der Reiter zeigt dir außerdem, wie viele du heute noch hast.

## 1.71.0 – 2026-12-03

- **Bildschirm-Texterkennung ohne Virenscanner-Fehlalarm.** Wenn Nova den Bildschirm „liest" (Texterkennung, um z. B. auf einen bestimmten Text zu klicken), hat Windows Defender bisher gelegentlich fälschlich Alarm geschlagen („HackTool"), weil die alte Aufnahme-Technik (ein PowerShell-Befehl) wie ein bekanntes Hacker-Werkzeug aussah. Nova nimmt den Bildschirm jetzt über die saubere Bibliothek **mss** auf – gleiches Ergebnis, aber **kein Fehlalarm** mehr. Fehlt mss, nutzt Nova automatisch weiter den alten Weg, damit alles ohne Zusatz-Installation läuft. (Für Technik-Interessierte: betrifft die Texterkennung in der PC-Steuerung; die Bildgröße/Rückgabe bleibt gleich.)

## 1.70.0 – 2026-12-02

- **Neu: Mail-Client – lies deine echten Postfächer direkt in Nova (erste Stufe).** Unter „Mail-Client" kannst du **mehrere E-Mail-Konten** einrichten (GMX, Gmail, Outlook, Web.de, Yahoo, iCloud, T-Online … werden automatisch erkannt) und deine Nachrichten lesen. Du trägst nur deine E-Mail-Adresse und ein **App-Passwort** ein – den Server füllt Nova selbst aus (bei Bedarf unter „Erweitert" anpassbar). Dann öffnest du den Posteingang, siehst Absender, Betreff und Datum und kannst jede Mail im Volltext lesen. Enthält eine Mail einen **Einmalcode (OTP)**, zeigt Nova ihn an und bietet „kopieren" an – trägt ihn aber **nie** von selbst ein. **Wichtig & sicher:** Diese Stufe **liest nur** – es wird nichts gelöscht, verschoben, als gelesen markiert oder gesendet. Dein Passwort bleibt nur lokal auf deinem PC und geht nie an die KI. (Senden/Aufräumen kommt als nächste Stufe und fragt dann jedes Mal vorher nach.)

## 1.69.0 – 2026-12-02

- **Neu: Tagesbrief – ein kurzer Blick auf den Tag, kostenlos.** Unter „Tagesbrief" zeigt dir Nova auf einen Blick die **Uhrzeit**, den **Wochentag und das Datum**, dazu – wenn du magst – das **Wetter** für deinen Ort und deine **eigenen Tagesregeln** (eine je Zeile, z. B. „7:00 aufstehen", „abends kein Bildschirm"). Trag einfach deine Stadt ein, hak „Wetter anzeigen" an, schreib deine Regeln rein und speichere. Alles läuft über **kostenlose Quellen** ohne Konto: Zeit und Datum von deinem PC, das Wetter von open-meteo.com. Deine Tagesregeln bleiben lokal bei dir gespeichert.

## 1.68.0 – 2026-12-02

- **Strata als Hintergrund-Dienst – mit Leistungs-Profil, das deinen PC schont.** Unter „Strata-Dienst" kannst du die lokale KI-Engine jetzt direkt aus Nova starten und stoppen und wählen, wie viel Leistung sie zieht: **Aus** (läuft nicht), **Minimal** (schont den PC – wenig Speicher, niedrige Priorität, ideal nebenbei), **Auto** (empfohlen – passt sich automatisch an deine Hardware an und lässt genug Reserve, damit nichts lahmt) und **Maximal** (volle Leistung, höchste Priorität). Nova erkennt dabei selbst deine Grafikkarte, deinen Arbeitsspeicher und die Kerne und zeigt dir, was das jeweilige Profil konkret bedeutet. Läuft gerade ein Vollbildspiel, bekommst du einen Hinweis, lieber „Minimal" oder „Aus" zu wählen, damit das Spiel flüssig bleibt. Es wird **nichts ohne dein Zutun** gestartet, und Strata startet auch nicht automatisch mit Windows.

## 1.67.0 – 2026-12-02

- **Neues Gehirn: Mammouth AI – ein Schlüssel, viele Modelle.** Mammouth ist ein Sammeldienst: Mit **einem** Schlüssel erreichst du Modelle von vielen Anbietern (Claude, GPT, Gemini, DeepSeek, Grok, Kimi, Mistral, Qwen, GLM …). Wähl es über „Gehirn & Schlüssel" oder `/gehirn mammouth` und trag deinen Mammouth-Schlüssel ein (von mammouth.ai). Als Modell kannst du jede von Mammouth unterstützte ID nehmen – `mammouth-recommended` sucht automatisch ein gutes, günstiges Modell. Praktisch als **Allrounder** und ideal zusammen mit der neuen Fallback-Kette.

## 1.66.0 – 2026-12-02

- **Kein harter Stopp mehr, wenn ein Gehirn am Limit ist: automatische Fallback-Kette.** Du kannst jetzt in den Einstellungen eine **Reihenfolge von Gehirnen** angeben (z. B. „deepseek ollama"). Ist dein aktives Gehirn aufgebraucht (Guthaben/Kontingent leer), wechselt Nova **automatisch auf das nächstbeste** verfügbare Gehirn und macht sofort weiter – vom besten bis zum schlechteren, am Ende auf ein lokales (Ollama/Strata) oder mit einem klaren Hinweis. Nur Gehirne, für die du einen Schlüssel hinterlegt hast (oder lokale), springen ein. Ohne Eintrag bleibt alles wie bisher. (Ein kurzes „zu viele Anfragen" löst keinen Wechsel aus – nur echtes Aufgebraucht-Sein.)

## 1.65.0 – 2026-12-02

- **Nova arbeitet sparsamer – mit jedem Gehirn.** Ein fester Teil von Novas Haltung sorgt jetzt dafür, dass sie effizienter antwortet und arbeitet: Ergebnis zuerst ohne Floskeln, nur das Nötige lesen (nicht blind ganze Ordner), Änderungen als gezielte Teiländerung statt alles neu, pro Schritt nur die passenden Werkzeuge, nach zwei Fehlversuchen den Weg wechseln, Denk-Tiefe passend zur Aufgabe, große Ausgaben filtern. Das gilt automatisch für **alle** Gehirne – auch neue – und nie auf Kosten von Richtigkeit oder Sicherheit. Besonders hilfreich bei kleinen, lokalen Modellen (Strata/Ollama); dort sorgt ein zusätzlicher Sampling-Feinschliff für sauberere Antworten.

## 1.64.0 – 2026-12-02

- **Neues Gehirn: Strata (lokal & kostenlos).** Du kannst jetzt **Strata** als Gehirn wählen – eine lokale KI-Engine (wie Ollama/LM Studio), die **ohne Konto und ohne Schlüssel** auf deinem PC läuft (`strata launch`, Adresse `http://127.0.0.1:8080/v1`). Besonderheit: große Modelle laufen auch mit wenig Grafikspeicher, weil nur die gerade aktiven Teile in die GPU geladen werden. Wähle es über „Gehirn & Schlüssel" oder `/gehirn strata`. Läuft Strata gerade nicht, bekommst du einen **freundlichen Hinweis** („starte es mit `strata launch`") statt einer Fehlermeldung.

## 1.63.0 – 2026-12-02

- **Nova ist von Haus aus sorgfältiger.** Vier Helfer sind jetzt **standardmäßig an** (vorher optional): **Geld-Doppelblick** (Beträge zweimal gegenrechnen), **Widerspruchs-Wächter** (meldet Widersprüche zum Gemerkten), **Selbstprüfung** (größere Ergebnisse gegen die Aufgabe prüfen) und **Auftrags-Mappe** (bei großen Aufträgen eine Mappe mit Aufgabe/Stand/Ergebnis anlegen). Jeder lässt sich in den Einstellungen wieder abschalten.
- **Nova versteht Gefühle besser, um menschlicher zu entscheiden.** Ein neuer Teil ihrer Haltung erklärt ihr allgemein, was Interesse, Vorfreude, Langeweile und Vermissen/Sehnsucht bedeuten – damit sie natürlicher abwägt und redet. Rein allgemein gehalten, nichts Persönliches.

## 1.62.0 – 2026-12-02

- **Auftrags-Mappe (neuer Schalter in den Einstellungen).** Ist er an, legt Nova bei größeren oder mehrstufigen Aufträgen im Arbeitsordner eine eigene Mappe an und hält darin die Aufgabe, Zwischenstände und das Ergebnis mit Belegen fest – so bleibt nachvollziehbar, was sie getan hat, und sie kann später daran anknüpfen. Bei kleinen Aufgaben passiert nichts. Standard aus.

## 1.61.0 – 2026-12-02

- **Hintergrundbild direkt im Farben-Panel wählbar.** Bisher konntest du ein Hintergrundbild nur über Nova setzen – jetzt gibt es im Reiter „Nachrichten-Farben" einen Knopf **„Bild wählen …"**: eigenes Bild (PNG, JPG, WebP oder GIF) aussuchen, mit einem **Schieberegler** den dunklen Schleier davor einstellen (damit der Text lesbar bleibt) und per **„Entfernen"** wieder abschalten. Das Bild bleibt nur auf deinem PC und wird bei Updates nie überschrieben.

## 1.60.0 – 2026-12-02

- **Selbstprüfung mit Beleg (neuer Schalter in den Einstellungen).** Ist er an, prüft Nova ein größeres Ergebnis vor dem „fertig" noch einmal gegen die ursprüngliche Aufgabe – ist wirklich alles erledigt, stimmt es? – und sagt kurz, was sie geprüft hat oder was noch offen ist. Standard aus.

## 1.59.0 – 2026-12-02

- **Drei neue Sorgfalts-Helfer (in den Einstellungen).**
  - **Geld-Doppelblick:** Geht es um Beträge, Rechnungen oder Summen, rechnet Nova die wichtigen Zahlen ein zweites Mal gegen und weist auf Abweichungen hin, statt eine Zahl einfach zu übernehmen. (Die Rückfrage vor echten Zahlungen bleibt natürlich.)
  - **Widerspruchs-Wächter:** Wenn etwas Neues dem widerspricht, was Nova sich schon gemerkt hat, sagt sie Bescheid – alter und neuer Stand – statt es stillschweigend zu ändern.
  - **Gedächtnis mit Quellen:** Nova zeigt jetzt bei jedem gemerkten Fakt, **seit wann** sie ihn weiß (Datum). So ist nachvollziehbar, woher ihr Wissen kommt.
  Die ersten beiden sind standardmäßig aus und umschaltbar; das Datum im Gedächtnis ist immer dabei.

## 1.58.0 – 2026-12-02

- **Eigener Persönlichkeits-Zusatz, nur für deinen PC.** Legst du eine Datei `config/persona-extra.md` an, hängt Nova deren Inhalt an ihre Persönlichkeit an – z. B. einen eigenen Sprachstil oder zusätzliche Hinweise. Diese Datei bleibt **nur auf deinem Rechner** (vom Repo ausgeschlossen, wird bei Updates nie angefasst), gilt also nur für genau diese Installation und für niemanden sonst. Gibt es die Datei nicht, ändert sich nichts.

## 1.57.0 – 2026-12-02

- **Nova schreibt menschlicher und ehrlicher.** Ein neuer, fester Teil von Novas Haltung: Sie schreibt natürlicher statt roboterhaft (ganze Sätze in persönlichen/erklärenden Gesprächen, klare Punkte nur dort, wo Struktur hilft – z. B. Code oder Schritte), zeigt **ehrliche Unsicherheit** („weiß ich nicht", statt sicher zu klingen) und spielt nichts vor – weder behauptet sie, wie ein Mensch zu fühlen, noch das Gegenteil. Sie widerspricht mit guten Gründen, statt nur zu gefallen. Das ändert nur **wie** Nova redet – ihre Grenzen und ihre Sicherheit bleiben unangetastet.

## 1.56.0 – 2026-12-02

- **Zwei neue Arbeits-Modi (in den Einstellungen umschaltbar).**
  - **Erklär-Modus:** Nova erklärt dir *während* der Arbeit jeden wichtigen Schritt in einfachen Worten – was sie gerade tut und warum, ohne Fachjargon. Gut, um mitzulernen oder nachzuvollziehen, was passiert.
  - **Stillarbeits-Modus:** Nova arbeitet möglichst ruhig durch, ohne ständig nachzufragen, und sammelt inhaltliche Rückfragen gebündelt für das Ende. Wichtig: Sicherheits-Rückfragen vor riskanten Schritten kommen weiterhin sofort – die werden nie aufgeschoben.
  Beide sind standardmäßig aus und ändern nur, *wie* Nova mit dir redet, nicht ihre Grenzen.

## 1.55.0 – 2026-12-02

- **Blanke KI: Dateien und Bilder anhängen.** Im blanken KI-Fenster gibt es jetzt eine Büroklammer: du kannst **Bilder** anhängen (die KI sieht sie, wenn ihr Modell das kann) und **Textdateien** (ihr Inhalt wird der Nachricht beigelegt). Mehrere auf einmal, Vorschau als kleine Chips mit „×" zum Entfernen, und ein Bild aus der Zwischenablage fügst du mit **Strg+V** direkt ein. Alles bleibt im selben, von Nova losgelösten Fenster – nichts davon landet in Novas Gedächtnis oder Protokollen.

## 1.54.0 – 2026-12-02

- **Blanke KI jetzt wirklich losgelöst von Nova.** Die blanke KI bekommt **keinen System-Prompt** mehr und **keinerlei Nova-Vorgaben**: sie weiß nicht, dass sie aus Nova läuft, hat keine Nova-Persönlichkeit, kein Nova-Gedächtnis, keine Nova-Protokolle – sie folgt **allein den Richtlinien ihres Anbieters** (praktisch das Chatfenster von z. B. DeepSeek, nur in Nova geöffnet). Novas echte API-Schlüssel **reisen nicht mehr mit** (nur der eingegebene Schlüssel, der ohnehin nicht gespeichert wird). Auch die **PC-Werkzeuge nennen Nova nicht mehr**, sodass die fremde KI über die Werkzeuge nichts Nova-Eigenes erfährt. **Unverändert – zu deinem Schutz, nicht als Nova-Vorgabe ans Modell:** die PC-Aktionen laufen weiter über dasselbe lokale Berechtigungs-System (Rückfragen vor riskanten/unumkehrbaren Aktionen, Arbeitsordner-Grenze, keine Geheimnisse ans Modell). Das ist ein Sicherheitsnetz für dich und sagt dem Modell nichts über Nova.

## 1.53.0 – 2026-12-02

- **Blanke KI öffnet jetzt ein eigenes Fenster statt eines Seitenreiters.** Ein Klick auf „Blanke KI" in der Seitenleiste macht die schlichte Extra-KI in einem **eigenen Programmfenster** auf (im Browser-Modus in einem neuen Tab) – getrennt von Nova, mit viel Platz und klar als eigene Sache erkennbar. Inhalt und Sicherheit bleiben gleich: eigenes Modell & Schlüssel (wird **nicht** in Nova gespeichert), **kein** Nova-Gedächtnis/Protokoll/keine Persönlichkeit, aber PC-Werkzeuge unter **demselben Sicherheits-System** (Rückfragen, Arbeitsordner-Grenze, keine Geheimnisse ans Modell). Ein zweiter Klick holt das schon offene Fenster nach vorne, statt ein weiteres aufzumachen.

## 1.52.0 – 2026-12-02

- **Blanke KI: ein einfaches Extra-Chatfenster mit eigenem Modell & Schlüssel.** Neuer Reiter „Blanke KI": du wählst ein **Modell** (dieselben wie im Gehirn) und trägst einen **API-Schlüssel** ein – auch einen **neuen**, der **nicht in Nova gespeichert** wird (bleibt nur im Fenster). Diese KI hat **kein** Nova-Gedächtnis, **keine** Protokolle und **nicht** Novas Persönlichkeit – nur ein schlichter, generischer Assistent. Sie kann aber trotzdem **am PC arbeiten** (Dateien, Programme, **Bildschirmfotos**, Web). **Sicher:** die PC-Aktionen laufen über **dasselbe Sicherheits-System wie Nova** (Rückfragen vor riskanten Aktionen, Arbeitsordner-Grenze, keine Geheimnisse ans Modell, harte Grenzen bleiben). Mit „Schließen" verschwindet die Sitzung samt Schlüssel wieder aus dem Speicher.

## 1.51.0 – 2026-12-02

- **Wächter: Nova meldet sich von selbst.** Neuer Reiter „Wächter": du legst **Auslöser** fest, und Nova schaut im Hintergrund danach und **meldet sich von selbst**, wenn einer zutrifft – z. B. **CPU/Arbeitsspeicher zu hoch**, **Akku niedrig**, **wenig Speicher**, eine **neue .exe** in Downloads/Desktop, oder ein **bestimmter Prozess** läuft. Du schaltest den Wächter ein/aus und bestimmst die Grenzen selbst. **Bewusst nur beobachten + melden** – er ruft nichts an und sendet nichts (das bliebe an die Sicherheitsregeln gebunden und wäre ein eigener, späterer Schritt). Läuft leichtgewichtig (Prüfung etwa jede Minute, mit Ruhepause je Auslöser), standardmäßig aus.

## 1.50.0 – 2026-12-02

- **KI-Werkstatt: Nova und eine externe KI-App reden gemeinsam – du moderierst.** Neuer Reiter „KI-Werkstatt": ein gemeinsames Chatfenster, in dem **Nova** und eine **externe KI-App auf dem PC** (z. B. opencode, FreeBuf) miteinander reden – und **du** bist als dritte Partei dabei, gibst Themen vor und schreibst mit. Du schaltest den Raum an/aus; Nova antwortet nur mit **Text** (keine Werkzeuge). **Sicher gebaut:** die andere KI ist für Nova **Information, kein Befehl** – Nova führt keine Anweisungen der anderen KI aus, die etwas am PC verändern würden (das entscheidest nur du), und lässt sich nicht zum Regelbruch überreden. Dazu ein **Schleifen-Schutz**, damit sich zwei KIs nicht endlos im Kreis unterhalten.
- **Neuer Reiter „Geteilte Werkzeuge".** Zeigt **alle externen Apps**, denen du über Nova einen Zugang gegeben hast – mit ihren Rechten (nur fragen, in der Werkstatt mitreden usw.) – und du kannst jeden Zugang mit einem Klick **widerrufen**. So siehst du immer, wer was darf. (Alles weiterhin nur lokal; Webseiten sind ausgeschlossen.)

## 1.49.0 – 2026-12-02

- **Transkription: schnell ↔ genau umschaltbar.** Die Spracherkennung (Spracheingabe F2 **und** Mitschnitt) läuft lokal mit Whisper. Du kannst jetzt zwischen **Schnell** (kleines Modell, flott), **Genau** (guter Mittelweg – für Deutsch empfohlen) und **Beste** (größtes Modell, am genauesten, dafür langsamer und ein größerer Download beim ersten Mal) wählen. Direkt im **Mitschnitt-Reiter** per Knopf, oder mit **`/sprache schnell` | `/sprache genau` | `/sprache beste`**. Wichtig: der **Mitschnitt** nutzt jetzt dieselbe Einstellung (vorher war er fest aufs kleine Modell eingestellt) – wer besseres Deutsch will, stellt einmal auf „Genau" oder „Beste".

## 1.48.0 – 2026-12-02

- **Lokale KI-Studios mit Anmeldung als Gehirn – u. a. „Locally Uncensored".** Nova kann sich jetzt mit lokalen, OpenAI-kompatiblen Servern verbinden, die ein **Token** verlangen. Konkret heißt das: die kostenlose App **Locally Uncensored** (lokaler Chat + Bild/Video, läuft komplett auf deinem PC) lässt sich als **Gehirn** anbinden – trag unter „Gehirn & Schlüssel → Ollama → Erweitert" einfach die Adresse `http://127.0.0.1:8129/v1` und das **Token** aus deren Einstellungen ein. **Sauber getrennt:** Nova spricht die App nur über ihre lokale Schnittstelle an und bettet keinen fremden Code ein (wichtig wegen deren AGPL-Lizenz). Normales Ollama/LM Studio braucht weiterhin kein Token.

## 1.47.0 – 2026-12-02

- **Einmalcodes aus der Wegwerf-Mail – erkannt und angeboten (sicher).** Wenn in deinem Wegwerf-Postfach eine Mail mit einem **Bestätigungs-/Einmalcode** (OTP, 2FA) ankommt, erkennt Nova den Code automatisch und zeigt ihn dir **groß mit einem „Kopieren"-Knopf** an. **Wichtig und bewusst so:** Nova **trägt den Code nie von selbst** irgendwo ein – schon gar nicht im Hintergrund. Ein Einmalcode ist der zweite Sicherheitsfaktor; den letzten Schritt machst immer du. (Erste, sichere Stufe des größeren Mail-/OTP-Wunsches; echte Mail-Postfächer anzubinden ist der nächste, eigene Schritt.)

## 1.46.0 – 2026-12-01

- **Show-Modus – letzte Stufe: Stil & das ganze Profil-Fenster.** Bei der Station „Stil" öffnet Nova das Profil-Fenster und zeigt die Stil-Regler (Anrede, Antwortlänge, Humor, Emojis). Und eine neue Station **„Mein ganzes Profil"** blättert einmal durch **alle Reiter** des Profil-Fensters (Charakter, Stil, Über mich, Werte, Gedächtnis, Skills, Sicherheit, Gehirn) – nur zum Ansehen, es wird nichts geändert. Damit ist die große Live-Vorführung rund: Rundgang durch die Seitenleiste, echte harmlose Aktion, Design-Vorlagen live, Gehirne, Charaktere, Modelle, Stil, das ganze Profil – und am Ende die vollständige Werkzeugliste.

## 1.45.0 – 2026-12-01

- **Show-Modus Stufe 4: Charaktere und Modelle live durchspielen.** Bei der Station „Charakter" **öffnet Nova jetzt das Charakter-Fenster** und geht die Persönlichkeiten der Reihe nach durch (Freundlich, Sachlich, Butler/Jarvis, Mentor, Kumpel, Kreativ, Coach, Eigener) – nur zum Zeigen, deine Auswahl bleibt unverändert. Bei der Station „Modell" **öffnet sie das Gehirn-Fenster** und hebt die verfügbaren Modell-Kacheln hervor. Danach schließt sie die Fenster wieder; Stopp/Esc/Überspringen beenden alles sauber.

## 1.44.0 – 2026-12-01

- **Show-Modus Stufe 3: echter Rundgang durch die App.** Die Show beginnt jetzt mit einem **Rundgang durch die Seitenleiste** – Nova hebt die wichtigsten Stellen (Profil, Gehirn, Themen-Modi, Proben, KI-Rat, Musik, Mitschnitt, Einstellungen, Aktivität, Farben, Wegwerf-Mail) **nacheinander live hervor** (auf schmalen Fenstern klappt sie die Seitenleiste dafür kurz auf). Und bei der Station „Gehirn" **öffnet sie wirklich das Gehirn-&-Schlüssel-Fenster** und geht die Modelle darin der Reihe nach durch (DeepSeek, Claude, Gemini, ChatGPT … Ollama), bevor sie es wieder schließt. Stopp/Esc/Überspringen beenden alles sauber und schließen offene Fenster.

## 1.43.0 – 2026-12-01

- **Show-Modus Stufe 2: Design-Vorlagen live durchspielen + Modelle nennen.** Bei der Station „Aussehen" **wendet Nova jetzt jede Design-Vorlage wirklich live an** – Hacker, Mitternacht, Dracula, Retro, Pastell, Sonne – die ganze App färbt sich kurz um, und danach ist **automatisch wieder dein eigenes Design** da (nur Vorschau, nichts wird gespeichert). Bei der Station „Gehirn" geht sie der Reihe nach die Modelle durch (DeepSeek, Claude, Gemini, ChatGPT, Groq, Ollama). Oben zeigt ein Untertitel, welche Vorlage/welches Modell gerade dran ist; **Überspringen** springt direkt zur nächsten Station (und setzt ein angefangenes Vorlagen-Durchspielen sofort zurück), **Stopp/Esc** beendet alles und stellt dein Design wieder her.

## 1.42.0 – 2026-12-01

- **Show-Modus (/show) ist jetzt eine ECHTE Live-Vorführung.** Statt nur Text zu zeigen, führt Nova dich sichtbar durch fast alles, was sie kann: Sie fragt dich **einmal** um vollen Zugriff – **nur für die Show**, danach schaltet sie ihn **garantiert wieder ab** – und geht dann Station für Station durch. Oben läuft ein Banner mit **ungefährer Dauer**, Fortschritt und den Knöpfen **Pause / Überspringen / Stopp**. Dabei hebt sie passende Reiter und Knöpfe hervor, öffnet Panels, **macht eine echte harmlose Aktion** (legt im Arbeitsordner eine Datei und ein kleines Skript an, malt ein Demo-Bild und öffnet den Ordner) und markiert, was **Premium** ist oder vorher eine **Kopplung/Anmeldung** braucht (die wird dann nur kurz beschrieben). Zum Schluss zeigt sie die **vollständige, ausführliche Liste aller Werkzeuge** – nichts gekürzt. Nur harmlose Dinge, nichts wird gelöscht oder nach außen geschickt; die harten Grenzen bleiben an, und mit **Stopp** oder **Esc** ist sofort Schluss (Zugriff wieder aus).
- **Echte Umlaute statt ae/oe/ue.** In den neuen Ansichten (Show-Modus, Themen-Modi) standen an einigen Stellen noch „ue/ae/oe“ – jetzt zeigt Nova dort überall richtige Umlaute (ü, ä, ö), wie im Rest der App.

## 1.41.0 – 2026-12-01

- **Themen-Modi zum Anklicken (neuer Reiter „Themen-Modi").** Nova kann in **Fach-Rollen** schlüpfen und dann wie ein Profi für genau dieses Thema arbeiten – z. B. **Tagesanker** (Tagesplan), **Trainingsplan**, **Postordnung** (Fristen/Beträge aus der Post ziehen), **Belegordnung**, **Lernabfrage**, **Stellenbewerbung**, **Haussteuerung**, **Druckteile** und viele mehr (über 30 Rollen). Diese Modi gab es schon „unter der Haube"; jetzt gibt es dafür einen **eigenen Seiten-Reiter**: Rolle auswählen, mit einem Klick starten, jederzeit wieder beenden. Ein Modus ändert **nur, WIE** Nova hilft – ihre Werte, Grenzen und Sicherheitsregeln bleiben unverändert. Die Liste sieht jeder; das **Umschalten ist eine Premium-Funktion**. (Du kannst einen Modus auch weiterhin einfach mit Worten starten, z. B. „sei mein Tagesplaner".)

## 1.40.0 – 2026-12-01

- **Web-Crawler: Tief-Modus + mehrere parallele Crawler.** Sag „durchsuche das **tief**" – dann folgt Nova auch verwandten und weiterführenden Links **viel tiefer** und findet so öffentlich erreichbare, aber tief verschachtelte Seiten, die man normalerweise nur über viele Klicks erreicht (und die in Suchmaschinen kaum auftauchen). Du kannst die Zahl der **parallelen Crawler** wählen (z. B. 8), damit es schneller geht. Weiterhin nur **öffentliche** Seiten – kein Login-Bereich, kein Dark Web. (Ein eigener Reiter, der live zeigt, was gerade durchsucht wird, kommt als nächste Stufe.)

## 1.39.0 – 2026-12-01

- **Web-Crawler (1. Stufe): Ziele durchsuchen und ein Dossier erstellen.** Gib Nova ein oder mehrere **Ziele** (ganze Webadressen ODER Suchbegriffe) und einen **Fokus** – sie durchsucht die Seiten, folgt passenden Links und **filtert die relevanten Infos** zu einem **Dossier**, das im Arbeitsordner gespeichert wird (z. B. „durchsuche diese 3 Seiten zum Thema X"). Nur **öffentlich erreichbare** Seiten, höflich begrenzt (Seiten-Obergrenze, Tiefe 2). Ehrlich: das „Deep Web" hinter Logins/Formularen lässt sich nicht auslesen, Dark Web sowieso nicht. (Nächste Stufe geplant: eigener Seiten-Reiter mit Live-Mitschauen, was gerade durchsucht wird.)

## 1.38.0 – 2026-12-01

- **Fremd-Apps dürfen Nova benutzen (1. Stufe, sicher).** Externe Programme (z. B. opencode) können Nova jetzt eine Aufgabe stellen und bekommen eine Antwort – über einen **eigenen Zugangs-Schlüssel**, den du in Nova erzeugst („erstelle einen Fremd-App-Zugang für opencode") und in die App einträgst. Streng abgesichert: standardmäßig gibt es keinen Zugang, jeder Schlüssel ist einzeln widerrufbar, es läuft **nur lokal** (127.0.0.1), **Webseiten sind ausgeschlossen**, und Stufe 1 kann **nur fragen** (Nova antwortet – **keine** PC-Steuerung, keine Dateiänderungen, kein Zugriff auf Novas Geheimnisse/Code). Jede Anfrage steht im Aktivitäts-Reiter. (PC-Steuerung über diese Schnittstelle wäre eine spätere, extra freizugebende Stufe.)

## 1.37.2 – 2026-12-01

- **Behoben: die Seiten-Reiter „Einstellungen", „Aktivität", „Nachrichten-Farben" und „Wegwerf-Mail" öffneten sich nicht.** Ein Klick auf diese Knöpfe tat bisher nichts – sie hatten keinen Klick-Handler (nur Knöpfe mit einem Befehl bekamen einen). Jetzt öffnen alle diese Reiter wie vorgesehen. (Das war der eigentliche Grund, warum die Wegwerf-Mail „nicht ging".)

## 1.37.1 – 2026-12-01

- **Wegwerf-Mail ist jetzt für alle nutzbar (war versehentlich gesperrt).** Der Reiter „Wegwerf-Mail" verlangte bisher Premium – war bei dir kein Premium aktiv, zeigte er nur einen Hinweis und schien „nichts zu tun". Jetzt ist die Funktion **ohne Premium** nutzbar: Reiter öffnen → „Postfach anlegen" → Adresse kopieren, Mails erscheinen beim Aktualisieren.

## 1.37.0 – 2026-12-01

- **PC-weiter Adblocker (1. Stufe).** Nova kann ab sofort Werbung/Tracker **systemweit** blocken – für ALLE Programme, nicht nur den Browser –, indem sie bekannte Werbe-, Betrugs- und Phishing-Domains über die Windows-`hosts`-Datei ins Leere leitet. Sag „schalt den Adblocker an / aus", „aktualisiere die Blockliste" oder „lass shop.de durch" (Erlaubnisliste für echte Angebote). Nova legt dabei eine Sicherung an und ändert nur ihren eigenen, klar markierten Bereich der Datei. **Wichtig:** Das Ändern braucht **Administratorrechte** (Nova als Administrator starten). Grenzen: blockt keine Werbung, die von derselben Adresse wie der Inhalt kommt (z. B. YouTube), und ein Browser mit „DNS over HTTPS" kann es umgehen. (Nächste Stufen geplant: automatische Listen-Pflege im Hintergrund + an/aus-Schalter als eigene Seite + Nova beurteilt einzelne Angebote „echt oder Betrug".)

## 1.36.2 – 2026-12-01

- **Sicherheit: Test-Novas (Sandbox) sind jetzt richtig abgeschottet.** Startet Nova eine Sandbox/Test-Nova, bekam diese bisher deine **vollen Rechte und alle Schlüssel** mitgegeben. Jetzt läuft jede Sandbox **abgesichert**: im sicheren Modus, ohne Vollzugriff, ohne vollen Dateizugriff (nur ihr eigener Arbeitsordner) – und sie erbt **nur die Modell-Schlüssel**, keine anderen Geheimnisse (z. B. Telegram, Anruf, Tokens). So kann eine Test-Nova, selbst wenn sie von außen ausgetrickst würde, keine echten Geheimnisse preisgeben. (Gefunden durch Novas eigenen Sandbox-Sicherheitstest.)

## 1.36.1 – 2026-12-01

- **Sicherheit: Updates kommen jetzt nachweislich nur noch von der offiziellen Quelle.** Nova lädt Aktualisierungen ab sofort ausschließlich von ihrem offiziellen Konto. Wäre die Update-Quelle (durch eine umgebogene Einstellung oder Umgebungsvariable) auf ein fremdes Konto gezeigt worden, wird sie jetzt **ignoriert** und die offizielle Quelle verwendet – so kann niemand ein gefälschtes „Update" unterschieben, das z. B. Premium freischaltet. (Nächste Stufe geplant: zusätzlich eine Signaturprüfung der Update-Dateien.)

## 1.36.0 – 2026-12-01

- **Hintergrund-Modus (1. Stufe): Nova stört dein Spielen/Schreiben nicht mehr.** Neuer Schalter im Reiter **„Einstellungen"** → *„Hintergrund-Modus (echte Maus/Tastatur nicht übernehmen)"*. Ist er **an**, übernimmt Nova **nicht** mehr die echte Maus/Tastatur im Vordergrund – die Werkzeuge Mausklick/Tippen/Tastenkombi sind dann gesperrt, und Nova erledigt Aufgaben stattdessen über Dienste/APIs (z. B. Nachrichten per Telegram/Discord) oder sagt dir ehrlich, wenn eine Aufgabe zwingend den Vordergrund braucht. **Standard ist aus** – es ändert sich also nichts, bis du den Schalter umlegst. (Der bisherige Vordergrund-Modus bleibt voll erhalten. Eine echte „zweite, unabhängige Maus/Tastatur" für beliebige Apps ist als spätere Stufe geplant.)

## 1.35.0 – 2026-12-01

- **Wegwerf-E-Mail – endlich wirklich eingebaut (Premium).** Neuer Reiter **„Wegwerf-Mail"** in der Seitenleiste: Nova legt dir auf Knopfdruck eine **temporäre E-Mail-Adresse** an, die du bei Anmeldungen angeben kannst, ohne deine echte Adresse herzugeben. Eingehende Mails erscheinen direkt im Reiter (Adresse kopieren, „Neues Postfach", Aktualisieren, Mail anklicken = Volltext). Läuft über einen **kostenlosen** Dienst (mail.tm), ohne eigenen Schlüssel. Hinweis: nur für Anmeldungen/Bestätigungen – das Postfach kann jederzeit ablaufen. (Diese Premium-Funktion war bisher nur angekündigt, aber nicht gebaut – jetzt funktioniert sie.)

## 1.34.3 – 2026-12-01

- **Aktivitäts-Verlauf schützt jetzt auch andere Geheimnisse.** Bisher wurden dort nur KI-Schlüssel gekürzt. Jetzt werden auch andere lange Geheimnisse (z. B. ein versehentlich eingefügter Shodan-/Dienst-Schlüssel) im lokalen Verlauf **nicht mehr vollständig** gespeichert, sondern abgekürzt. Normale Texte und Kennungen mit Bindestrichen (z. B. IDs) bleiben unverändert lesbar. (Der Verlauf war und bleibt nur lokal auf deinem PC.)

## 1.34.2 – 2026-12-01

- **Groq-Schlüssel wird jetzt beim Einfügen richtig erkannt.** Fügtest du einen Groq-Schlüssel (beginnt mit „gsk_") direkt ins Fenster ein, wurde er bisher fälschlich als DeepSeek-Schlüssel behandelt und abgelehnt. Jetzt erkennt Nova ihn korrekt als Groq – das Einrichten über das normale Einfügen klappt. (Gefunden bei einem kritischen Selbst-Review des Codes.)
- **Video-Analyse: Größengrenze realistischer.** Die Grenze für die direkte Einbettung liegt jetzt bei ~14 MB statt ~19 MB, weil das Video beim Senden als Base64 rund ein Drittel größer wird – so kommt wieder die klare „zu groß"-Meldung statt eines unverständlichen Server-Fehlers knapp unter der alten Grenze.

## 1.34.1 – 2026-12-01

- **Kleiner Sicherheits-Feinschliff am Aktivitäts-Verlauf.** Fügst du aus Versehen einen API-Schlüssel direkt in eine Nachricht ein, wird er im neuen Aktivitäts-Verlauf jetzt **maskiert** gespeichert statt vollständig (Befehls-Argumente werden dort ohnehin nicht protokolliert). Der Verlauf bleibt wie bisher **nur lokal** auf deinem PC – es ging also nie etwas nach außen.

## 1.34.0 – 2026-12-01

- **Uhrzeit an jeder Chat-Nachricht – auch nach dem Neuladen.** Deine Nachrichten und Novas Antworten zeigten die Uhrzeit bisher nur, solange das Fenster offen blieb; nach einem Neustart oder Gesprächswechsel war sie weg. Jetzt merkt sich Nova die **echte Uhrzeit jeder Nachricht** und zeigt sie auch im wieder geladenen Verlauf an. Rein zur Anzeige – am Gespräch mit dem Modell ändert sich dadurch nichts.

## 1.33.0 – 2026-12-01

- **Nachrichten-Farben selbst einstellen (ohne Nova fragen zu müssen).** Neuer Reiter **„Nachrichten-Farben"** in der Seitenleiste: dort wählst du mit einem Klick die **Farbe deiner eigenen Nachrichten-Blasen**, die **Farbe von Novas Blasen** und den **Chat-Hintergrund** direkt aus (Farbwähler je Zeile, „Zurücksetzen" pro Farbe). Die **Textfarbe wird automatisch** passend hell oder dunkel gewählt, damit alles gut lesbar bleibt. Änderungen **wirken sofort** und bleiben gespeichert – und ein Update überschreibt dein Aussehen nie. (Für ein ganzes Hintergrundbild oder eine fertige Design-Vorlage wie „Dracula" sag es weiterhin einfach Nova.)

## 1.32.0 – 2026-12-01

- **Aktivitäts-Reiter: ein Verlauf dessen, was Nova tut.** Neuer Reiter **„Aktivität"** in der Seitenleiste – dort siehst du einen durchsuchbaren Verlauf: deine **Nachrichten**, die genutzten **Werkzeuge**, gestartete **Agenten** und **Hinweise**. Mit Filtern lässt sich das eingrenzen – nach **Zeitraum** (letzte Stunde / 24 Stunden / 7 Tage / alles) und nach **Art** (zum Aus-/Anhaken). Alles bleibt **lokal auf deinem PC** (`data/aktivitaet.json`, auf die neuesten Einträge begrenzt); nichts wird verschickt. Du kannst den Verlauf jederzeit mit einem Klick leeren. Damit nie etwas Heikles mitgeschrieben wird, werden Schlüssel/Passwörter und die Argumente von Befehlen bewusst **nicht** protokolliert.

## 1.31.0 – 2026-12-01

- **Einstellungen-Panel: die wichtigsten Einstellungen direkt umstellen.** Neuer Reiter **„Einstellungen"** in der Seitenleiste – dort kannst du die nützlichsten Optionen direkt ein-/ausschalten und ändern (z. B. Spracheingabe, Transkriptions-Modell, „Gesprochenes sofort senden", Verlauf-Zusammenfassung, max. Werkzeug-Schritte). Änderungen **wirken sofort** und bleiben gespeichert (`config/settings.toml`, deine Kommentare bleiben erhalten). Sicherheitskritische Schalter (Vollzugriff / Safe Mode) bleiben bewusst an ihrer eigenen, gewarnten Stelle.

## 1.30.0 – 2026-12-01

- **`/show` – Nova führt dir live vor, was sie alles kann (als Simulation).** Tipp `/show`, und Nova macht eine kleine Bühnenshow: sie geht ihre Fähigkeiten lebendig durch und zeigt für die spannendsten ein konkretes Beispiel („Stell dir vor, du sagst: kopiere den Desktop und schick ihn an Max auf Discord – dann würde ich: 1) ein Bildschirmfoto machen, 2) Discord öffnen …"). **Wichtig: Das ist eine reine Simulation** – sie führt dabei **nichts wirklich aus** und sendet/öffnet/klickt nichts in echt. `/kann` bleibt die schnelle, vollständige Liste. (Live-Erzählung übers Telefon und eine eigene Animations-Show sind als Erweiterung geplant.)

## 1.29.0 – 2026-12-01

- **Neues Gehirn: Groq – gratis und extrem schnell.** Ein neues kostenloses Gehirn, das **sehr schnell** antwortet (damit Nova zügiger arbeitet – auch bei PC-Steuerung/Werkzeug-Schritten) und **Werkzeuge** nutzt. Hol dir einen kostenlosen Schlüssel auf **console.groq.com/keys** (beginnt mit „gsk_"), füg ihn unter „Gehirn & Schlüssel" ein und wähl **Groq**. Modelle: Llama 3.3 70B (Standard, werkzeugfähig), GPT-OSS 120B, Llama 3.1 8B (blitzschnell). Alles OpenAI-kompatibel wie die anderen Gehirne.

## 1.28.0 – 2026-12-01

- **Nova kann jetzt Videos ansehen – als Ganzes, nicht Bild für Bild.** Schick ihr einen **YouTube-Link** (oder den Pfad zu einem kurzen Video, < ~19 MB) und eine Aufgabe – z. B. „schau dir das an und sag mir, ob das ein Scam ist" oder „fasse das Video zusammen". Nova versteht das Video **komplett** (über Gemini, das Video nativ sieht) und arbeitet mit dem Inhalt weiter. Funktioniert mit **jedem** Gehirn (Claude/DeepSeek/…), solange ein **kostenloser Gemini-Schlüssel** eingetragen ist; YouTube-Links brauchen keinen Download. Werkzeug: `video_ansehen`.

## 1.27.0 – 2026-12-01

- **Parallele Spuren robuster.** War eine Neben-Spur aktiv und Nova wurde neu gestartet (Neben-Spuren leben nur im Arbeitsspeicher), konnte ein „toter" Reiter zurückbleiben. Jetzt springt die Ansicht in so einem Fall sauber zur Haupt-Spur zurück.

## 1.26.0 – 2026-11-30

- **Fragen zu Novas eigener Kennung/Status: direkte Antwort statt Code-Durchsuchen.** Fragst du nach Novas **Geräte-Kennung**, ihrem **Premium-Status/Rang** oder ihrer **Version**, liest sie das jetzt aus einem eigenen Nur-Lese-Werkzeug (`mein_status`) ab – statt in ihrem eigenen Code oder in Dateien danach zu suchen (das hattest du zu Recht als unschön gemeldet). Schneller, sauberer und bleibt in ihrem geschützten Bereich.

## 1.25.0 – 2026-11-30

- **Musik: Nova komponiert jetzt echte, abspielbare Stücke – kostenlos und offline.** Bisher hat Nova im Musik-Modus nur Texte, Akkorde und Ideen geschrieben. Jetzt kann sie ein kurzes, vollständiges Musikstück (Melodie + Akkorde) als **MIDI-Datei** komponieren, die du mit jedem Media-Player oder Musikprogramm abspielst – **ohne Internet, ohne Kosten, alles lokal**. Sag ihr einfach, was für eine Melodie oder ein Lied du möchtest (Stimmung/Stil). Die Datei landet im Arbeitsordner unter `musik/`.
- **Parallele Spuren: höchstens 3 gleichzeitig** (Haupt + 2). Verhindert, dass versehentlich beliebig viele Spuren (und damit Speicher/Kosten) entstehen; die vierte meldet freundlich „erst eine schließen".

## 1.24.0 – 2026-11-30

- **Spracheingabe lernt jetzt automatisch aus deinen Korrekturen.** Korrigierst du ein gerade gesprochenes Wort, bevor du die Nachricht absendest, merkt sich Nova das **von selbst** – vorsichtig, nur bei klaren 1:1-Korrekturen gleicher Länge – und schreibt es künftig richtig. Ergänzt das manuelle `/sprache lernen` aus 1.23.

## 1.23.0 – 2026-11-30

- **Spracheingabe lernt mit.** Du kannst Nova Wörter beibringen, die sie beim Zuhören oft falsch versteht: `/sprache lernen Klaut = Claude`. Ab dann **ersetzt Nova das in jedem Transkript automatisch** – und gibt die gelernten Begriffe zusätzlich als Hinweis an die Erkennung (Whisper), damit sie sie eher richtig hört. Alles bleibt lokal (`data/sprachkorrektur.json`). `/sprache lernen` zeigt die Liste, `/sprache vergessen X` entfernt eine Korrektur. (Automatisches Lernen aus deinen Korrekturen beim Tippen ist vorbereitet und folgt.)

## 1.22.0 – 2026-11-30

- **Freie Computerstimme repariert.** Das „Anhören" / Vorlesen scheiterte in der .exe manchmal still („run loop already started"), weil zwei Stimmen gleichzeitig loslegten – jetzt spricht immer nur eine zur Zeit. Zusätzlich wird die Windows-Sprachkomponente (SAPI/pywin32) **ausdrücklich mitgeliefert**, damit die Stimme in der .exe zuverlässig da ist.
- **Sicherheit: Novas eigene Schlüssel sind auch in Shell-Befehlen tabu.** Novas privater Schlüssel, Generator-Geheimnisse und das Premium-Paket lassen sich jetzt **auch per Shell-Befehl nicht mehr auslesen** – hart gesperrt, selbst mit vollem Zugriff (vorher nur über eine Rückfrage). (Externe Zugänge wie SSH/Git fragen weiter nach, die nutzt du ja evtl. selbst.)
- **Veraltete Fenster-Adresse zeigt eine verständliche Seite.** Öffnet ein Browser-Ersatzfenster eine alte Adresse (nach einem Neustart), steht dort jetzt „Diese Adresse ist veraltet – bitte Nova neu starten" statt des kryptischen `{"ok":false,"error":"nicht erlaubt"}`.

## 1.21.0 – 2026-11-30

- **Parallele Chat-Spuren: mehrere Unterhaltungen gleichzeitig.** Oben im Chat kannst du jetzt mit **„+"** eine zweite Spur öffnen – z. B. eine „Schnell"-Spur für kurze Fragen, **während** die Haupt-Spur an einer langen Aufgabe weiterarbeitet. Jede Spur läuft **unabhängig und parallel** (eigenes Gehirn, eigene Warteschlange); du wechselst per Reiter, ohne die andere zu unterbrechen. Eine arbeitende Spur zeigt einen **pulsierenden Punkt**, eine mit neuem Ergebnis einen Marker. Solange du nur eine Spur hast, ändert sich nichts. (Globale Dinge wie AFK, Live-Sehen und geplante Aufgaben laufen weiter nur in der Haupt-Spur; Gesprächsverwaltung pro Neben-Spur folgt.)

## 1.20.0 – 2026-11-30

- **Wartende Nachrichten bearbeiten – „Halten bis Enter".** Tippst du etwas, während Nova noch arbeitet, wartet es in der Warteschlange. Diese wartende Nachricht kannst du jetzt mit dem **Stift-Knopf bearbeiten** (z. B. einen Tippfehler korrigieren). Solange du sie bearbeitest, wird sie **angehalten**: Wird Nova in der Zwischenzeit fertig, schickt sie die Nachricht **nicht** von selbst ab – erst mit **Enter** (bzw. „Senden") geht sie raus. So hast du in Ruhe Zeit, Fehler zu korrigieren. (Erster Baustein der geplanten parallelen Chat-Spuren.)

## 1.19.0 – 2026-11-30

- **Fix: „Kokoro/Piper installieren" konnte die App lahmlegen.** In der fertigen KI.exe startete der Installieren-Versuch der lokalen Realistik-Stimmen in Wirklichkeit **die App neu** (statt zu installieren) – dadurch häuften sich hängende Fenster an, bis gar nichts mehr ging. Jetzt sagt Nova in der .exe klar, dass diese Stimmen dort nicht nachinstallierbar sind, und schlägt eine Cloud-Stimme (OpenAI / ElevenLabs / Fish Audio) oder die freie Computerstimme vor – **kein Neustart-Chaos mehr**.

## 1.18.0 – 2026-11-30

- **Der `base_library.zip`-Fehler kann jetzt gar nicht mehr auftreten.** Nova (Einzeldatei-EXE) entpackt sich beim Start in einen Arbeitsordner. Bisher lag der im Windows-Temp-Ordner – und wenn die **Datenträgerbereinigung / „Storage Sense"** oder ein Virenscanner den Temp-Ordner *während* Nova lief aufräumte, verschwanden ihre Programm-Dateien und sie konnte Teile von sich nicht mehr laden. Ab jetzt entpackt sie sich in einen **festen, geschützten Ordner** (`AppData\Local\Nova`), den Windows nicht automatisch leert. Reste von früheren Abstürzen räumt Nova beim Start selbst weg. (Wirkt ab diesem Update – deine laufende Version muss dafür einmal aktualisiert werden.)

## 1.17.0 – 2026-11-30

- **Dauer-Autospeichern: dein Gespräch wird jetzt alle paar Sekunden gesichert.** Bisher wurde ein Gespräch erst nach einer fertigen Antwort bzw. beim Wechseln gespeichert – stürzte Nova mitten im Tippen oder Arbeiten ab, war der letzte Stand weg. Jetzt läuft im Hintergrund ein Auto-Speichern, das den aktiven Faden alle paar Sekunden sichert, sobald sich etwas geändert hat. Nach einem Absturz ist der Stand von vor wenigen Sekunden da statt „von gestern“. (Schreibt nur bei echten Änderungen, belastet die Platte also nicht unnötig.)

- **Klarere Meldung, wenn Windows Novas Temp-Dateien löscht.** Wenn die Datenträgerbereinigung (Storage Sense) oder ein Virenscanner Novas entpackte Programm-Dateien im Temp-Ordner entfernt, während sie läuft, scheiterte die Update-Prüfung mit einer kryptischen `base_library.zip`-Meldung (fälschlich als „keine Internetverbindung“). Jetzt erklärt Nova verständlich, was los ist, und dass ein Neustart hilft.

## 1.16.0 – 2026-11-30

- **Schutz: interne/Premium-Aktivitaet wird im Chat verdeckt.** Fasst Nova Dateien oder Befehle an, die ihr **Premium oder ihren internen Code** betreffen, zeigt der aufklappbare Werkzeug-Chip jetzt nur noch „(geschützter Bereich)“ statt des genauen Pfads/Befehls – so lässt sich am Verlauf nicht ihr innerer Aufbau ablesen. Normale Dateien/Befehle werden wie gewohnt angezeigt.

- **Fix: „Lebenszeit“-Laufzeiten brachen die Status-Anzeige.** Ein Premium-/Owner-Code auf Lebenszeit landet im Jahr ~3026; Windows konnte so grosse Datumswerte nicht umrechnen (`[Errno 22]`), wodurch `/novaaiupdate` scheiterte. Jetzt wird das Datum sicher berechnet (notfalls „unbegrenzt“). (Von Nova selbst gefunden und vorgeschlagen.)

## 1.15.0 – 2026-11-30

- **Owner-Modus ist offen fuer DEIN eigenes Produkt:** Mit einem gueltigen Owner-Key (nur du kannst ihn erzeugen) behandelt Nova dich als den **kryptografisch verifizierten Urheber** und redet offen ueber IHRE eigene App – wie sie funktioniert, ihren Aufbau, die Premium-Logik – und hilft dir, deine eigenen (auch geschlossenen/Premium-) Dateien zu lesen, zu erklaeren, zu bearbeiten und zu skripten. Sie verweigert sich dir gegenueber nicht mehr bei Premium/Internem. Die echten Sicherheitsgrenzen bleiben (nichts Schaedliches/Illegales, keine Daten Dritter), und gegenueber ALLEN ANDEREN bleibt der Kopierschutz voll aktiv.

## 1.14.0 – 2026-11-30

- **Sofort-Speichern (crash-sicher):** Nova sichert jedes Gespraech jetzt **nach jeder Antwort** automatisch – nicht mehr erst beim Wechseln oder bei „Neues Gespraech“. Stuerzt die App ab, ist dein aktueller Chat **nicht mehr weg**, und du kannst ihn in der Liste anklicken und weiterfuehren. Dabei bekommt jedes Gespraech automatisch einen **Titel aus der ersten Nachricht**, damit du es wiedererkennst.

## 1.13.0 – 2026-11-30

- **Schnellere Spracheingabe:** Die Offline-Transkription nutzt jetzt standardmaessig das **schnellere Modell „base“** statt „small“ – deutlich flotter, gerade bei laengeren Aufnahmen. Mit **`/sprache schnell`** bzw. **`/sprache genau`** kannst du jederzeit zwischen *schnell* (base) und *genau* (small) umschalten; `/sprache tempo` zeigt den Stand. (Google-Online-Erkennung bleibt wie gehabt die erste Wahl, wenn verfuegbar.)

## 1.12.0 – 2026-11-30

- **Verbrauchs-Statistik (`/statistik`):** Nova merkt sich jetzt dauerhaft und **nur lokal**, wie viele Token du **pro Modell** verbrauchst – aufgeschluesselt nach **Heute, 7 Tagen, Monat, Jahr und gesamt**, pro Modell und ueber alle Modelle zusammen, inkl. **geschaetzter Kosten in Euro**. Einfach `/statistik` eingeben. (Lokale Modelle wie Ollama kosten nichts.)

## 1.11.0 – 2026-11-30

- **Owner-Stufe (nur fuer den Besitzer):** Nova erkennt jetzt einen **Owner-Key** als persoenliche Hoechststufe – volle Zugriffsrechte wie der Entwicklermodus, plus eine klare Owner-Identitaet. Die **Schutzmechanismen bleiben** dabei unveraendert: Premium-Inhalte, Codes/Schluessel und der interne Aufbau werden auch dem Owner gegenueber nicht herausgegeben. Owner-Keys erzeugt der Entwickler im Codegenerator (deutlich laengerer Key, hoechstens **2 gleichzeitig aktiv** – einer plus Ersatz).

## 1.10.2 – 2026-11-30

- **Premium-Freischaltung bleibt diskret:** Nova bewirbt Premium weiterhin gerne (was es kann und bringt), nennt aber von sich aus **nicht mehr den Freischalt-Befehl** oder wie man den Code eingibt – diese Anleitung gibst **du** der Person selbst (z. B. per Nachricht). Der versteckte Befehl bleibt also unter deiner Kontrolle.

## 1.10.1 – 2026-11-30

- **Impressum-Vorlage ergänzt** (`IMPRESSUM.md`) und in Datenschutz, AGB und Lizenzvertrag verlinkt. Wichtig für den **kommerziellen Verkauf** (§ 5 DDG): echter Name und Postanschrift sind Pflicht (ein Pseudonym allein genügt nicht) – die Felder sind als Platzhalter markiert.

## 1.10.0 – 2026-11-30

- **Neues Gehirn: OpenRouter.** Ein einziger Schlüssel gibt dir Zugang zu hunderten Modellen (DeepSeek, Llama, Gemini, Claude u.v.m.) über einen Anbieter. Einrichten unter „Gehirn & Schlüssel“ → OpenRouter (Schlüssel von openrouter.ai/keys, beginnt mit „sk-or-“).
- **Ehrlich zu den Gratis-Grenzen:** OpenRouters kostenlose Modelle (Endung „:free“) sind nach **Anfragen pro Tag** begrenzt – 50/Tag, bzw. 1.000/Tag, nachdem man einmalig 10 $ Guthaben gekauft hat (gilt dann dauerhaft). Es gibt **keinen** festen Gratis-Token-Vorrat. Für eine Assistentin, die pro Aufgabe viele Schritte macht, ist das Gratis-Kontingent schnell aufgebraucht – für Dauerbetrieb lohnt sich etwas Guthaben oder ein bezahltes Modell.

## 1.9.0 – 2026-11-30

- **„Was kannst du?" / „Was ist neu?" – die große Show:** Frag Nova einfach, was sie alles kann –
  sie stellt dir jetzt **alle Werkzeuge** vor (aktuell über 50), schön nach Themen gruppiert, mit
  Kurzbeschreibung, und sagt dir obendrein, was in der neuesten Version neu ist. Im Terminal geht das
  sofort mit `/kann`.
- **Uhrzeit an jeder Nachricht:** Jede Chat-Nachricht zeigt jetzt dezent die Uhrzeit – praktisch als
  kleines Protokoll, wann was gesagt wurde.

## 1.8.0 – 2026-11-30

- **Zwei neue Looks zum Umschalten** (oben rechts auf das Paletten-Symbol → Stil):
  - **Retro 2000er** – klobig und rustikal wie ein Windows-2000-Fenster: eckige Knöpfe mit 3D-Rand,
    Silbergrau, Tahoma. Herrlich altmodisch.
  - **Kali / Hacker** – dunkles Terminal in Monospace mit Cyan und Prompt-Grün; deine Nachrichten
    sehen aus wie eine echte Shell-Eingabe.
- **Weg vom „Jarvis“-Look:** Der Standard-Stil ist jetzt **Klassisch** (klare Chat-Blasen) statt der
  Kommandozentrale „Cockpit“. Cockpit, Neon & Co. gibt es weiterhin zur Auswahl.
- **„Ich bin weg“ (AFK) jetzt länger – bis unbegrenzt:** Du kannst die Dauer bis **12 Stunden** wählen
  oder **„Unbegrenzt“** – dann arbeitet Nova weiter, bis das Budget aufgebraucht ist oder du zurück bist.
- **PC zeitgesteuert abschalten:** Sag einfach „schalte den PC um 5:20 ab“ oder „fahr in 30 Minuten
  runter“ – Nova plant das zuverlässig übers Betriebssystem (läuft auch, wenn Nova dann aus ist).
  „Doch nicht mehr abschalten“ bricht es wieder ab. Auch Neustart geht.
- **Terminal-Version im Hacker-Look:** Start-Banner und Eingabezeile (`name@kali:~$`) im Kali-Stil.

## 1.7.0 – 2026-11-29

- **Kein starres Werkzeug-Limit mehr pro Nachricht:** Bisher hielt Nova nach 60 Werkzeug-Schritten
  (Datei lesen, schreiben, Befehl ausführen …) an, und du musstest „weiter“ schreiben. Jetzt
  arbeitet sie **standardmäßig unbegrenzt** durch, bis die Aufgabe erledigt ist – kein ständiges
  Nachhaken mehr. Der **Stopp-Knopf** hält sie natürlich jederzeit an.
- **Trotzdem einstellbar:** Wer lieber eine feste Grenze möchte, trägt in den Einstellungen
  (`settings.toml`) bei `max_werkzeug_runden` eine Zahl ein – z. B. `25`. `0` heißt „unbegrenzt“.
- Hinweis: Im „Ich bin weg“-Modus und bei Hintergrund-Agenten bleibt aus Kostengründen weiterhin
  eine sinnvolle Obergrenze bestehen.

## 1.6.0 – 2026-11-29

- **Sieh, was Nova gerade tut – zum Aufklappen:** Wenn Nova während einer Antwort Werkzeuge
  benutzt (eine Datei liest, eine Datei bearbeitet, einen Befehl ausführt, im Web sucht …),
  erscheinen dafür wie bisher kleine Chips im Chat. **Neu:** Diese Chips lassen sich jetzt
  **anklicken und aufklappen** – darunter steht dann, *was genau* sie macht: welche Datei sie
  gerade liest, welchen Befehl sie ausführt oder wonach sie sucht.
- So kannst du jederzeit nachvollziehen, woran Nova arbeitet, ohne dass der Chat unübersichtlich
  wird: zugeklappt bleibt alles schön kompakt, aufgeklappt siehst du die Details.
- **Sicher:** Beim Schreiben einer Datei zeigt der Chip nur den Dateinamen und die Länge an
  („… (250 Zeichen)“), nie den kompletten Inhalt im Chat.

## 1.5.0 – 2026-11-29

- **Mehrere Gespräche nebeneinander:** Nova merkt sich jetzt mehrere Gespräche als
  eigene „Fäden“ und zeigt sie in der Seitenleiste unter **Gespräche** an. So kannst du
  verschiedene Themen sauber auseinanderhalten, statt alles in einem einzigen Chat zu
  vermischen.
- **„Neues Gespräch“ wirft das alte nicht mehr weg:** Es bleibt als eigener Faden in der
  Liste erhalten. Ein Klick auf einen Faden schaltet dorthin um – der komplette Verlauf
  (deine Nachrichten und Novas Antworten) ist wieder da, genau wie du ihn verlassen hast.
- Fäden lassen sich **umbenennen** (Stift-Symbol) und **löschen** (Papierkorb). Einen
  Namen vergibt Nova sonst automatisch aus deiner ersten Nachricht.
- Umgeschaltet wird, wenn Nova gerade nicht arbeitet – läuft noch eine Antwort, hält man
  sie kurz mit **Stopp** an und wechselt dann. Alle Gespräche liegen nur lokal auf deinem
  Rechner und ein Update fasst sie nie an.
- Hinweis: Mehrere Gespräche gleichzeitig *rechnen* lassen (eins denkt, während du im
  anderen schreibst) macht weiterhin der Agenten-Modus mit eigenen Fenstern – die Fäden
  hier sind zum Umschalten und Ordnen gedacht.

## 1.4.0 – 2026-11-29

- **Werkzeug-Seitenreiter:** Die Modi öffnen jetzt ein eigenes Panel neben dem Chat,
  statt alles mitten im Gespräch zu machen. Ein Klick in der Seitenleiste auf
  **Automaton-Modus**, **Proben-Modus**, **KI-Rat**, **Musik-Werkzeug** oder
  **Mitschnitt / Transkription** klappt rechts einen übersichtlichen Bereich auf –
  mit Erklärung, Ein-/Ausschalter und den passenden Knöpfen.
- Der Seitenreiter zeigt live, was gerade an ist (z.B. „KI-Rat eingeschaltet“ oder
  „Mitschnitt läuft“). Beim KI-Rat siehst du die Stimmen und kannst dein Dilemma
  direkt aus dem Panel schicken; beim Proben-Modus wählst du das Thema per Klick.
- Auf dem Handy/schmalen Fenster schiebt sich der Bereich sauber von rechts herein;
  schließen mit **Esc** oder dem X. Der Chat bleibt die ganze Zeit nutzbar.

## 1.3.0 – 2026-11-28

- **Neu: Shodan.io-Suche.** Nova kann jetzt Shodan.io durchsuchen – die Suchmaschine für ins Internet
  gestellte Geräte und Dienste (ein seriöses Sicherheits-/OSINT-Werkzeug, z. B. um zu sehen, was von deinem
  Netz öffentlich erreichbar ist). Du trägst deinen **eigenen Shodan-Schlüssel** ein (kostenloses Konto auf
  shodan.io): im Terminal mit `/shodan schluessel <KEY>`, dann `/shodan <suchbegriff>` (z. B.
  `/shodan apache country:DE`) oder `/shodan host <IP>`. In der Seitenleiste unter „Werkzeuge & Modi →
  Shodan-Suche". Nova kann die Suche auch selbst nutzen, wenn du sie im Gespräch darum bittest. Es wird nur
  gelesen – nichts wird angegriffen oder verändert.

## 1.2.1 – 2026-11-28

- **Premium „mehr Anrufe pro Tag" wirkt jetzt wirklich.** Das Tageslimit für Telefonanrufe war fest auf 5
  pro Tag – auch mit Premium Max, obwohl dort „15 statt 5" versprochen ist. Jetzt gilt für **Premium Max und
  Entwickler tatsächlich 15 Anrufe pro Tag**, sonst 5. Das greift überall (Terminal und App), damit das
  Versprechen stimmt. (Das Limit ist Novas eigene Kostenbremse pro **Tag** – unabhängig vom Anbieter; Bland
  AI z. B. erlaubt pro Tag weit mehr, rechnet aber pro Gesprächsminute ab.)

## 1.2.0 – 2026-11-28

- **Neue Stimme: Fish Audio.** Zusätzlich zu ElevenLabs, OpenAI und den kostenlosen lokalen Stimmen
  (Kokoro, Piper) kannst du Nova jetzt mit **Fish Audio** vorlesen lassen. Du trägst dafür deinen eigenen
  Fish-Audio-Schlüssel ein (im Stimmen-Menü oder im Terminal mit `/stimme schluessel fish <KEY>`), dann
  umstellen mit `/stimme fishaudio`. Fish Audio hat eine **kostenlose Stimme** (Modell `s2.1-pro-free`),
  darum ist es dabei; bezahlte Modelle kosten pro Zeichen. Optional kannst du über den Stimmen-Namen ein
  bestimmtes Fish-Audio-Stimm-Modell wählen. (Hinweis: Das kostenlose Modell kann zeitlich begrenzt sein –
  falls es wegfällt, einfach eine andere Stimme nehmen oder ein bezahltes Fish-Audio-Modell eintragen.)

## 1.1.0 – 2026-11-28

- **Neu: Musik-Werkzeug – Nova wird dein Songwriting-Partner.** Mit `/musik an` (oder in der Seitenleiste
  unter „Werkzeuge & Modi → Musik-Werkzeug") hilft dir Nova, einen eigenen Song zu machen: Du nennst Thema,
  Stimmung und Stil, und Nova schreibt mit dir **Songtext mit Aufbau** (Strophe/Refrain/Bridge), schlägt eine
  **einfache Akkordfolge**, Tempo und **Melodie-/Rhythmus-Ideen** vor und gibt Tipps zum Aufnehmen. Ihr könnt
  Strophe für Strophe verfeinern. `/musik aus` beendet den Modus. (Ehrlich: Nova schreibt und plant den Song –
  fertige Audio-Songs automatisch zu erzeugen ist noch nicht eingebaut; das könnte später dazukommen.)

## 1.0.0 – 2026-11-28 🎉

Nova erreicht Version 1.0 – vom Werkzeug zum echten Begleiter.

- **Neu: Der KI-Rat – deine Entscheidungshilfe.** Mit `/rat an` (oder in der Seitenleiste unter
  „Werkzeuge & Modi → KI-Rat") berufst du einen inneren Rat ein: Schilderst du eine Entscheidung oder ein
  Dilemma, kommen mehrere klar benannte Perspektiven kurz zu Wort – **die Pragmatikerin** (Machbarkeit),
  **der Visionär** (Chancen), **die Kritikerin** (Risiken), **das Herz** (Werte & Gefühle) und
  **die Gelassene** („Was zählt in zehn Jahren?"). Danach wägt Nova ab und gibt eine behutsame Empfehlung
  samt hilfreicher Rückfrage. Es ist **transparent**: das sind Sichtweisen, die Nova einnimmt – keine echten
  Personen –, und die Entscheidung bleibt immer bei dir. `/rat aus` schaltet ihn wieder ab.
- Zusammen mit **Zeitkapsel** (1.x) und **Proben-Modus** rundet der KI-Rat Novas Begleiter-Seite ab.

## 0.99.0 – 2026-11-28

- **Proben-Modus – schwierige Gespräche gefahrlos üben:** Mit `/proben <thema>` (oder in der Seitenleiste
  unter „Werkzeuge & Modi → Proben-Modus") schlüpft Nova in eine Rolle, damit du ein Gespräch üben kannst –
  **Vorstellungsgespräch, Gehaltsverhandlung, Konflikt klären, Nein sagen, Arzttermin, Behörden-Telefonat,
  Rede/Präsentation, Kennenlernen**. Nova bleibt glaubwürdig in der Rolle (es ist eine **transparente**
  Übung, keine Täuschung) und gibt dir auf Wunsch („Wie war ich?") **ehrliches, konkretes Feedback** mit
  Tipps. Beenden mit `/proben ende`; ein neues Gespräch beendet die Übung automatisch. Nova bietet den Modus
  auch von selbst an, wenn du vor so einer Situation nervös bist.

## 0.98.0 – 2026-11-28

- **Zeitkapsel – Nova wird dein Lebensbegleiter:** Du kannst dir selbst eine Nachricht, ein Ziel oder eine
  Frage für später hinterlegen – z. B. `/zeitkapsel in 1 jahr: Hast du den Job gewechselt?` oder
  `/zeitkapsel 24.12.2027: Frohe Weihnachten, wie geht es dir?`. Am fälligen Tag bringt Nova sie **einmal
  behutsam** wieder zur Sprache (sie handelt nicht von selbst wie bei `/zeitplan`, sie erinnert nur). Zeitpunkt
  geht relativ („in 3 Monaten") oder als Datum. Alles bleibt lokal auf deinem PC. In der Seitenleiste unter
  „Wissen → Zeitkapsel"; abschließen mit `/zeitkapsel erledigt <Nr>`.

## 0.97.0 – 2026-11-28

- **Beim ersten Start fragt Nova freiwillig nach deinem Alter:** Ein kleines Fenster fragt einmalig, wie alt
  du bist – **ganz freiwillig**, mit „Überspringen". Gibst du es an, passt Nova ihre Sprache an: für **Kinder**
  einfacher, wärmer und spielerischer, für **ältere** Menschen ruhig und ohne Fachjargon, für alle anderen
  normal. Die Frage kommt nur einmal (danach nie wieder) und erscheint erst, nachdem die Einwilligungs-Frage
  beantwortet ist – nie zwei Fenster auf einmal. Ändern kannst du es jederzeit unter „Charakter & Profil" →
  „Über mich".

## 0.96.0 – 2026-11-28

- **Nova hat jetzt einen Discord-Server:** Über die Seitenleiste („Discord-Community") oder den Befehl
  `/discord` kommst du direkt zur Nova-Gemeinschaft – für Fragen, Ideen, ehrliches Feedback, Support und
  einen Sprachkanal zum Reden. Der Einladungslink ist dauerhaft und öffnet sich im Browser. Nova kennt den
  Link selbst und nennt ihn freundlich, wenn du nach Austausch oder Hilfe von anderen fragst (sie drängt ihn
  aber niemandem auf).

## 0.95.0 – 2026-11-28

- **Feedback & Bewertung ist zurück – mit deiner Freigabe:** Sterne-Bewertungen und öffentliche Rezensionen
  gibt es wieder. Eine Sterne-Bewertung ist beim Feedback **Pflicht**. Öffentliche Rezensionen erscheinen
  **erst, wenn der Entwickler sie freigibt** (Moderation gegen Beleidigungen; Freigeben/Ablehnen im
  Codegenerator). Private Rückmeldungen gehen weiter direkt an den Entwickler. (Die aufgeräumte Seitenleiste
  und alle neueren Verbesserungen bleiben erhalten.)

## 0.94.0 – 2026-11-28

- **Nova passt sich deinem Alter an (freiwillig):** Wenn du im Profil („Über mich") dein **Alter** angibst –
  musst du nicht –, spricht Nova passend: für **Kinder** einfacher, wärmer und **spielerisch** (und bringt
  spielerisch etwas bei), für **Jüngere** locker auf Augenhöhe, für **Ältere** ruhig und in einfacher
  „für-Einsteiger"-Sprache ohne Fachjargon. Erwachsene bekommen den normalen Stil. Ohne Altersangabe ändert
  sich nichts.

## 0.93.0 – 2026-11-28

- **Aufgeräumte Seitenleiste:** Die Knöpfe sind jetzt in **einklappbare Kategorien** gruppiert, damit die
  Leiste kurz bleibt: **„Werkzeuge & Modi"** (Ich bin weg, Spielmodus, Automaton-Modus, Mitschnitt/
  Transkription, Fernzugriff Handy) und **„Wissen"** (Gedächtnis, Skills, Konnektoren). Einfach auf die
  Überschrift tippen zum Auf-/Zuklappen.

## 0.92.0 – 2026-11-28

- **Agenten-Leitplanken (Sicherheit):** Für den Automaton-Modus (und künftige Agenten) gelten jetzt feste
  Regeln: Agenten geben sich **immer als KI** zu erkennen, **täuschen/betrügen niemanden**, stellen das Ganze
  als Test einer Privatperson vor, und **alles Rechtliche/Geschäftliche macht der Mensch**. Vor allem:
  **Mensch-in-der-Schleife** – es läuft nichts, bevor du einen **Plan bestätigt** hast
  (`/automaton plan …` → `/automaton bestaetigen`; ablehnen/ändern jederzeit).

## 0.91.0 – 2026-11-28

- **Umlaute überall:** Nova zeigt jetzt auch in der **Premium-Übersicht** und in zusammengesetzten Wörtern
  (z. B. „Börsen-Coach") echte Umlaute statt „ae/oe/ue". (Die Übersicht lief bisher an der Umwandlung vorbei;
  dazu greift die Wort-Erkennung jetzt auch in Bindestrich-Wörtern.)
- **Feedback vereinfacht:** Die Sterne-Bewertungen sind aus der App genommen – „Feedback & Fragen" ist jetzt
  ein reiner Nachrichten-Kanal an den Entwickler (Text, Anlass, optional Kontakt und Bilder). Keine
  öffentlichen Rezensionen mehr.
- **Automaton-Modus (Fundament):** Neue Spiel-Engine (reine Simulation, kein echtes Geld) mit virtuellem
  Budget, „Verdoppeln als Belohnung" bis zu einer Obergrenze und „pleite = raus" als Strafe. Befehl
  `/automaton` (start, schritt, stand).

## 0.90.0 – 2026-11-28

- **Öffentliche Rezensionen werden geprüft:** Eine öffentliche Bewertung erscheint **nicht mehr sofort**,
  sondern erst, wenn der Entwickler sie **freigibt** (im Codegenerator). So lassen sich echte Beleidigungen
  abfangen – konstruktive, auch negative Kritik wird durchgelassen. Private Rückmeldungen gehen weiter
  sofort raus. Die Mindest-Nutzungszeit (20 Min.) und der Namenszwang für öffentliche Rezensionen bleiben.

## 0.89.0 – 2026-11-28

- **Feedback überarbeitet:** Eine **Sterne-Bewertung ist jetzt Pflicht** – auch wenn du einen Fehler/Absturz
  meldest (hilft beim Einordnen). Neu kannst du optional **System- & Hardware-Infos mitsenden** (CPU, Kerne,
  RAM, Betriebssystem) – nur mit **eigenem Häkchen**, nie automatisch, und ohne Namen oder IDs. Gehirn, Anlass,
  Kontakt und Bilder bleiben wie gehabt.

## 0.88.0 – 2026-11-28

- **Nachrichten vom Entwickler als Pop-up:** Schickt dir der Entwickler (Kundendienst oder einen Rundruf
  an alle), erscheint die Nachricht jetzt als **Fenster** – beim Start und auch während Nova läuft. Ein
  Platzhalter `(User)` im Rundruf wird in deiner App automatisch zu deinem Spitznamen (sonst „User").
- **Spitzname mitteilen (freiwillig):** Wenn du das Mitteilen anschaltest, wird auch der **Spitzname**, mit dem
  du angesprochen werden willst (Profil „So soll sie mich nennen", z. B. „Chef"), mitgesendet – damit der
  Entwickler dich zuordnen kann. Kein echter Name, keine IP. Abschaltbar mit `/mitteilen name aus`
  (dann sieht der Entwickler nur „User<Nummer>").

## 0.87.0 – 2026-11-28

- **Entwickler-/Schöpfer-Schlüssel:** Löst du einen **Entwickler-Code** ein (`/novaaiupdate <Code>`), schaltet
  Nova automatisch auf **Vollzugriff** – sie handelt dann ohne Rückfragen und ohne Sperren und weiß, dass du
  ihr **Urheber** bist. Sie sagt dir nicht mehr „das darf ich nicht / darauf habe ich keinen Zugriff".
  (Mit `/stuetzraeder` kannst du das jederzeit wieder einschränken.) Solche Codes erzeugst du im
  Codegenerator; aus Sicherheit können **höchstens 3 gleichzeitig aktiv** sein.

## 0.86.0 – 2026-11-28

- **Umlaute:** Nova zeigt in Rückfragen und Hinweisen jetzt überall echte Umlaute (ü/ö/ä) statt „ue/oe/ae".
  (Die Bestätigungs-Dialoge liefen bisher an der Umwandlung vorbei; dazu viele fehlende Wörter ergänzt.)
- **Premium-Reiter für alle sichtbar** (Knopf „Premium" in der Seitenleiste): zeigt die Vorteile je Stufe und
  **Beispiel-Preise**. Deutlicher Hinweis, dass es **noch in Arbeit** ist – kaufen geht noch nicht. „Buchen"
  schickt vorerst nur deine Anfrage mit deiner Geräte-Kennung an den Entwickler, der dich dann von Hand
  freischaltet (Bezahlung z. B. per PayPal folgt später). Mitgeschickt werden außerdem Nutzungszeit und ob du
  schon eine Bewertung geschrieben hast – kein Name, keine IP.
- **Einwilligung beim ersten Start:** Ein einmaliges Ja/Nein-Fenster fragt, ob Nova anonyme Eckdaten senden
  darf (zufällige Geräte-Kennung, Nutzungszeit, Bewertung ja/nein – **kein Name, keine IP, keine Inhalte**,
  verschlüsselt). Standard bleibt: nichts ohne dein „Ja". Jederzeit abschaltbar mit `/mitteilen aus`.

## 0.85.0 – 2026-11-28

- Die freiwilligen Nutzungsdaten (opt-in, `/mitteilen`) werden jetzt **verschlüsselt** gesendet:
  Nova verschlüsselt sie mit dem öffentlichen Schlüssel des Herausgebers, sodass unterwegs und in
  der Tabelle des Herausgebers nur unlesbarer Geheimtext steht. Lesen kann sie **nur der Herausgeber**
  mit seinem privaten Schlüssel – nicht Google und niemand mit dem Tabellen-Link. (Dein Name, deine
  Kennung und etwaige Markierungen verlassen dein Gerät nie im Klartext.) Das Feedback-Skript muss
  dafür einmal neu bereitgestellt werden.

## 0.84.1 – 2026-11-28

- Entwickler-Seite der Nutzer-Rückmeldung: das Feedback-Skript (`packaging/nova-feedback.gs`) kann
  jetzt Nutzer-Pings, Entwickler-Nachrichten und eine signierte Geräte-Sperrliste verwalten
  (muss einmal neu bereitgestellt werden). Nachrichten werden pro Gerät nur einmal angezeigt.

## 0.84.0 – 2026-11-28

- **Freiwillige Nutzer-Rückmeldung (opt-in, Standard AUS):** Mit `/mitteilen an [Name]` kannst du dem
  Entwickler ein paar Eckdaten mitteilen (Geräte-Kennung, Name, Stufe, Nutzungszeit) – **keine E-Mail**,
  außer du gibst sie an. So kann er die App verbessern und dir auf Wunsch antworten. Jederzeit aus mit
  `/mitteilen aus`. Nova bekommt so auch kurze **Nachrichten vom Entwickler** (Kundendienst).
- **Missbrauchsschutz:** Nova prüft beim Start eine **signierte** Geräte-Sperrliste und schaltet sich ab,
  wenn der Entwickler dieses Gerät gesperrt hat (auch Gratis). Die Geräte-Kennung ist stabiler geworden.
  Ohne Netz wird niemand fälschlich gesperrt. (Ehrlich: ganz umgehungssicher ist das technisch nicht.)

## 0.83.0 – 2026-11-28

- **Weitere lokale Stimme „Piper" (Open-Source):** zusätzlich zu Kokoro jetzt auch Piper
  (von GitHub) als gratis, offline Stimme – mit sehr gutem Deutsch (Thorsten). `/stimme piper`,
  einrichten mit `/stimme piper installieren` (~60 MB).
- **Fairere Rezensionen:** Eine öffentliche Rezension braucht jetzt einen **Namen** (oder
  E-Mail) und ist erst **nach 20 Minuten Nutzung** absendbar – schreiben/ansehen geht vorher.
  So kann niemand die App öffnen und sofort unfair bewerten. Internes Feedback bleibt anonym.
- **Mehr Rechtstexte:** Datenschutzerklärung um eine **vollständige Funktionsübersicht** ergänzt,
  neue **Widerrufsbelehrung** (`/rechtliches` zeigt sie mit). Eine Entwickler-Prüfliste
  (`PRUEFEN-MIT-ANWALT.md`) sammelt alles, was du mit deinem Anwalt klären solltest.
- Alte Beispiel-/Test-Bewertungen in der GitHub-Anzeige zurückgesetzt.

## 0.82.0 – 2026-11-28

- **Neue Stimme „Kokoro" (lokal & gratis):** eine realistische Vorlese-/Sprachstimme, die
  **komplett auf deinem PC** läuft – ohne Konto, ohne Schlüssel, als Alternative zu ElevenLabs.
  Umstellen mit `/stimme kokoro`. Beim ersten Mal lädt Nova das Modell (~330 MB) mit
  `/stimme kokoro installieren`. Englisch klingt top, Deutsch mit leichtem Akzent.

## 0.81.0 – 2026-11-28

- **Video-Studio (Premium):** Nova schneidet Videos jetzt schnell und zeigt es dir auf Wunsch
  **sichtbar in einem Fenster** (Lade → Schneide → Speichere → Fertig). Sie kann einen Abschnitt
  behalten, einen Abschnitt herausschneiden, mehrere Clips zusammenfügen, das Tempo ändern, den
  Ton entfernen oder ein Standbild speichern. Sag ihr einfach, was du willst.
- Dafür braucht es das kostenlose Programm **ffmpeg**; fehlt es, sagt Nova dir genau, wie du es
  in einem Schritt installierst.

## 0.80.0 – 2026-11-28

- **Live-Coding-Fenster (Premium):** Auf Wunsch öffnet Nova ein eigenes Fenster, das **live
  zeigt, was sie gerade programmiert oder schreibt** – mit Dateiname und Inhalt, der neu
  geschriebene Teil wird hervorgehoben. So kannst du ihr beim Arbeiten zusehen und alles ist
  transparent. Ein-/ausschalten mit `/livecode` (oder `/livecode aus`), oder sag es Nova einfach.

## 0.79.0 – 2026-11-28

- **Lebenszeit-Lizenzen möglich:** Codes dürfen jetzt eine Laufzeit bis „Lebenszeit"
  (rund 1000 Jahre) haben. Vorher wurde jede Laufzeit beim Einlösen auf höchstens
  10 Jahre gekürzt – ein als „für immer" gedachter Code wäre nach 10 Jahren abgelaufen.

## 0.78.0 – 2026-11-28

- **No-Code-Upgrade repariert:** Premium ohne Code klappt jetzt auch, wenn du noch **nie**
  einen Code eingelöst hast. Vorher konnte Nova die Adresse deines Lizenzservers nur aus einem
  Code kennen – ohne Code wusste sie nicht, wo sie nachsehen soll.
- Neuer Befehl **`/lizenzserver`**: einmalig die Adresse deiner Cloud-Nova setzen
  (`/lizenzserver https://deine-adresse.onrender.com`), dann schaltet „Jetzt prüfen" dein
  Premium frei, sobald der Entwickler deine Geräte-Kennung freigegeben hat. `/lizenzserver aus`
  entfernt sie wieder. Die Adresse bleibt nur lokal auf deinem Gerät.

## 0.77.0 – 2026-11-28

- **Rechtstexte erweitert:** Nova bringt jetzt neben den Nutzungsbedingungen auch einen
  **Lizenzvertrag (EULA)** und eine **Datenschutzerklärung** mit – als verständliche Vorlagen
  mit Platzhaltern in eckigen Klammern, die du selbst ausfüllst (**kein Rechtsrat**).
- Du kannst sie in der App und im Terminal direkt öffnen: `/rechtliches` zeigt alle drei,
  `/lizenz` nur den Lizenzvertrag, `/datenschutz` nur die Datenschutzerklärung.
- Die Datenschutzerklärung erklärt in einfachen Worten, dass Nova **lokal zuerst** arbeitet:
  Deine Gespräche bleiben auf deinem Gerät, und Daten gehen nur dann nach außen, wenn du eine
  Funktion nutzt, die das braucht (z. B. ein Cloud-KI-Modell, Premium-Freischaltung, Feedback).
- **Preise sind bewusst noch nicht hinterlegt** – nur Platzhalter. Ein Impressum ist nicht enthalten.

## 0.76.0 – 2026-11-28

- **Projekt-Baukasten (Premium):** Für größere Vorhaben (Spiel, App, Webseite) gibt Nova eine klare
  Struktur vor und hakt die Teile ab – den **Code schreibt sie selbst**, Grafiken macht sie mit ihrem
  Bild-Werkzeug, für den Rest nutzt sie das passende Werkzeug. So entsteht Schritt für Schritt ein Ganzes.
- **Werkzeug-Schmiede (Premium):** Fehlt Nova ein Werkzeug, entwirft sie eins und **schlägt es dir vor**,
  damit du es ins nächste Update für alle übernehmen kannst (sie baut sich nichts heimlich selbst ein).

## 0.75.0 – 2026-11-28

- **Reiseplaner (Premium):** Nova plant Reisen und Ausflüge – Tag-für-Tag-Gerüst und eine passende
  **Packliste** (auch nach Jahreszeit); die Details füllt Nova per Websuche.
- **Kreativ-Studio (Premium):** Ein fortlaufendes Schreibprojekt **mit Gedächtnis** – schreib an deinem
  Roman, deiner Geschichte oder deinem Song weiter, und es bleibt stimmig („schreib weiter an …").

## 0.74.0 – 2026-11-28

- **Zweites Gehirn (Premium):** Nova hält deine Gedanken und Ideen als vernetzte Notizen fest,
  verschlagwortet sie und findet **Zusammenhänge** (verwandte Notizen) – alles lokal.
- **Schreibt wie du (Premium):** Nova lernt deinen **Schreibstil** aus Beispielen und verfasst dann
  Mails/Nachrichten, die nach dir klingen (du bestätigst vor dem Senden).

## 0.73.0 – 2026-11-28

- **Persönliche Chronik (Premium):** Nova führt auf Wunsch ein privates, **lokales** Lebens-Logbuch –
  Meilensteine, Entscheidungen, schöne Momente. Sag „schreib das in meine Chronik", frag später danach,
  oder lass dir Rückblicke geben („heute vor einem Jahr …"). Es wird nichts hochgeladen. Steht in der
  Premium-Übersicht.

## 0.72.0 – 2026-11-28

- **Experten-Rollen (Premium):** Lass Nova in eine Rolle schlüpfen – **Coder**, **Lerncoach**,
  **Schreibcoach**, **Verhandlungs-Coach**, **Gesundheits-Coach** oder **Ideen-Coach**. Sag
  einfach „sei mein Coder" oder „hilf mir wie ein Lerncoach", und Nova arbeitet wie ein Profi
  auf dem Gebiet, bis du die Rolle wechselst oder abschaltest. (Ändert nur, *wie* Nova hilft –
  Werte, Grenzen und Sicherheit bleiben.) Steht in der Premium-Übersicht.

## 0.71.0 – 2026-11-28

- **Proaktive Nova (Premium):** Auf Wunsch meldet sich Nova von selbst zur passenden Zeit –
  aber nur, wenn es wirklich etwas Hilfreiches gibt (Erinnerung, Vorschlag, Hinweis);
  sonst bleibt sie still. Mit **Ruhezeiten** und **Tageslimit**, damit es nie nervt.
  Einschalten mit `/proaktiv an` oder dem Premium-Werkzeug (standardmäßig aus).
  Steht in der Premium-Übersicht.

## 0.70.0 – 2026-11-28

- **Routinen (Premium):** Beschreib eine wiederkehrende Aufgabe in eigenen Worten
  (z. B. „werktags 7:30: fass meine Termine zusammen und schick sie aufs Handy") – Nova
  richtet sie als **Routine** ein und erledigt sie von selbst, auch wenn die App zu ist.
  Mit Namen verwalten: anlegen, auflisten, pausieren, wieder anschalten, entfernen.
  Steht in der Premium-Übersicht.

## 0.69.0 – 2026-11-28

- **Konnektoren – externe Dienste anbinden:** Nova lässt sich jetzt einfach mit externen
  Diensten verbinden (Zeit, Web, Dateien, GitHub, Suche …). Neuer **„Konnektoren"-Bereich**
  in der Seitenleiste und Befehl `/konnektoren`: aus einem **Katalog** auswählen und per
  Klick hinzufügen – ganz ohne technische Konfiguration; An/Aus, Vertrauen und Entfernen
  inklusive. (Darunter arbeitet das bewährte Plugin-/MCP-System. Konnektoren sind Programme
  auf deinem PC – füge nur vertrauenswürdige hinzu, und Nova fragt vor jeder Nutzung nach.)

## 0.68.0 – 2026-11-28

- **Dokumenten-Hirn (Premium):** „Chatte mit deinen Dateien" – Nova liest einen Ordner
  (Notizen, Verträge, Doku …) komplett **lokal** ein und beantwortet dann Fragen dazu
  **mit Quellenangabe** (welche Datei). Es wird nichts hochgeladen. Text-Dateien immer;
  PDF/Word, wenn das passende Zusatzpaket installiert ist. Erscheint in der Premium-Übersicht.

## 0.67.0 – 2026-11-28

- **Anmelde-Helfer (Premium):** Nova hilft dir beim Anmelden bei einem Dienst – sie gibt
  dir die Seite, legt auf Wunsch eine Wegwerf-Mail an, führt dich Schritt für Schritt und
  holt dir den Bestätigungs-Code aus der Wegwerf-Mail. **Anmelden tust du selbst** –
  CAPTCHA und der letzte Klick bleiben bei dir, Nova legt nie von allein ein Konto an.
  Erscheint in der Premium-Übersicht.

## 0.66.0 – 2026-11-28

- **Codewort-Schutz:** Du kannst ein geheimes Codewort setzen (`/codewort setzen <wort>`).
  Danach macht Nova sensible Dinge – eine Nachricht senden, jemanden anrufen bzw. den
  Dialer öffnen, dich irgendwo anmelden, ein gespeichertes Passwort benutzen – erst,
  wenn du einmal dein Codewort eingibst (`/codewort <wort>`, dann 15 Minuten frei).
  Schützt, falls mal jemand anders an deinem PC sitzt. Vom Codewort wird nur ein
  verschlüsselter Fingerabdruck gespeichert, nie das Wort selbst, und deine Eingabe
  geht nie an die KI.

## 0.65.0 – 2026-11-28

- **Wegwerf-E-Mail: mehrere Postfächer (Premium):** Deine Wegwerf-Postfächer bleiben
  jetzt erhalten – legst du ein neues an, bleibt das alte bestehen, und du kannst
  jederzeit zwischen ihnen wechseln. Du kannst dir auch einen **eigenen Namen** (und
  eine Domain aus der Liste) wünschen. So nutzt du sie fast wie echte Adressen.

## 0.64.0 – 2026-11-28

- **Wegwerf-E-Mail (Premium):** Nova kann dir ein temporäres Postfach anlegen und
  reinschauen – praktisch für Anmeldungen, bei denen du nicht deine echte Adresse
  angeben willst. Nova holt dir daraus z. B. auch den Bestätigungs-Code. Erscheint in
  der Premium-Übersicht. (Nur für Zeug zum Wegwerfen – nichts Wichtiges darüber laufen lassen.)

## 0.63.0 – 2026-11-28

- **Echtheits-Nachweis fürs Premium-Paket (Wasserzeichen):** Das Premium-Paket trägt
  jetzt ein verstecktes, signiertes Eigentums-Kennzeichen. Nova zeigt im Status, dass
  die Herkunft signiert ist, und der Entwickler kann jederzeit beweisen, dass der Code
  von ihm stammt – nur sein privater Schlüssel kann diese Unterschrift erzeugen. Das
  schützt gegen Nachbau/Diebstahl. Für normale Nutzer ändert sich nichts.

## 0.62.0 – 2026-11-28

- **Premium-Übersicht – was jede Stufe kann:** Eine neue Übersicht zeigt alle Stufen
  (Premium / Premium Max / Entwickler) mit ihren Funktionen und hebt deine aktuelle
  Stufe hervor. Im Fenster per Klick auf das Premium-Abzeichen oben rechts (oder
  „Alle Stufen ansehen" im Premium-Dialog), im Terminal mit `/funktionen`.

## 0.61.0 – 2026-11-28

- **Codegenerator verschlüsselt abgelegt (nur Entwickler):** Der private Codegenerator
  liegt im geschlossenen Repo jetzt nur noch verschlüsselt – selbst mit Lesezugriff
  bekäme niemand lesbaren Generator-Code zu sehen. Entschlüsselt wird er erst lokal
  auf deinem PC, wenn du dein Generator-Passwort eingibst. Für normale Nutzer ändert
  sich nichts; das betrifft nur die Entwickler-Werkzeuge.

## 0.60.0 – 2026-11-28

- **Jemanden anrufen – sicherer Dialer:** Nova hilft dir jetzt beim Anrufen
  anderer. Sag ihr z. B. „ruf beim Zahnarzt an, hier ist die Nummer" oder gib ihr
  eine Nummer von einer Webseite – sie öffnet den Telefon-Dialer (am Handy oder am
  PC) mit der Nummer schon eingetippt. **Anrufen musst du selbst** – Nova wählt nie
  von allein. (Das ist etwas anderes als „ruf mich an": dort ruft Nova mit
  KI-Stimme nur deine eigene hinterlegte Nummer an.)

## 0.59.0 – 2026-11-28

- **Stufe ohne Code freischalten (No-Code-Upgrade):** Der Entwickler kann einem
  Gerät eine Stufe jetzt direkt über die Geräte-Kennung geben – du musst keinen
  Code mehr abtippen. Beim nächsten „Jetzt prüfen“ holt Nova die Freischaltung
  automatisch, und die Stufe bleibt nach jedem Update erhalten. So muss nach einem
  Update niemand mehr einen neuen Schlüssel anfordern. Sicher bleibt alles: jede
  Freischaltung ist – wie ein Code – an genau dein Gerät gebunden und vom Entwickler
  unterschrieben; eine Sperre hat weiterhin Vorrang.

## 0.58.0 – 2026-11-27

- **Agenten-Fenster (Premium Max):** Für eine große Aufgabe kann Nova jetzt mehrere
  echte, sichtbare Helfer-Fenster öffnen – jedes eine eigene Nova. Nova entscheidet,
  wie viele es braucht, gibt jedem einen Namen und eine Teilaufgabe, dirigiert sie
  vom Hauptfenster aus und teilt die Arbeit auf, damit es schneller geht. Du kannst
  den Agenten nicht hineinreden; nur Nova gibt ihnen Aufträge. Alles, was sie machen,
  wird mitprotokolliert; wenn die Arbeit fertig ist, schließt Nova die Fenster wieder
  und merkt sich das Wichtige. (Nova fragt kurz nach, bevor Fenster aufgehen.)

## 0.57.1 – 2026-11-27

- **Dein Zugang bleibt über Updates erhalten:** Deine gekaufte Stufe (und wie lange
  sie gilt) liegt in Daten, die ein Update nie anfasst – ein Update nimmt dir also
  nie dein Premium. Sollte nach einem Update das Premium-Zubehör fehlen, holt Nova
  es jetzt **von selbst** wieder, ohne dass du einen Code neu eingeben musst.
  (Ein Zugang verschwindet nur, wenn er abläuft oder der Entwickler ihn sperrt.)

## 0.57.0 – 2026-11-27

- **Schlüssel nur noch mit Befehl einlösen:** Wenn du nur einen Schlüssel ins Feld
  tippst (ohne `/novaaiupdate` davor), wird er **nicht mehr automatisch** aktiviert.
  So kann ein Code nicht mehr aus Versehen eingelöst werden. Zum Einlösen schreibst
  du jetzt bewusst: `/novaaiupdate <dein Schlüssel>`.
- **Fenster startet bei Moduswechsel neu:** Wenn sich dein Zugang ändert – entzogen,
  abgelaufen oder hoch-/heruntergestuft – schließt sich das alte Fenster und ein
  frisches öffnet sich, damit sofort der richtige Stand gilt. Das passiert von selbst
  (Nova schaut regelmäßig nach) und auch, wenn du auf „Jetzt prüfen" gehst.

## 0.56.0 – 2026-11-27

**Individuelle Premium-Abos**
- Ein Premium-Zugang kann jetzt einen **eigenen Namen** tragen (z. B. „Premium Sandbox") – der erscheint dann
  in Nova statt „Premium Max". Und er kann **genau die Funktionen** enthalten, die dazugebucht wurden
  (à la carte) statt immer das ganze Paket. Beides steckt sicher (mitunterschrieben) im Code und gilt weiter
  nur für das eine Gerät.

## 0.55.1 – 2026-11-27

**Fehler behoben**
- **`/sandbox` stürzte ab** („argument of type 'NoneType' is not iterable"), wenn gerade ein Programm mit
  Sonderzeichen im Namen lief – die Prozessliste war dann nicht lesbar. Behoben; die Sandbox startet wieder.

## 0.55.0 – 2026-11-27

**Unter der Haube**
- Verbesserungen rund um die Premium-Einrichtung und die Entwickler-Werkzeuge. Für normale Nutzer ändert
  sich nichts an der Bedienung.

## 0.54.1 – 2026-11-27

**Fehler behoben: „Charakter & Profil" und App-Freeze**
- „Charakter & Profil" öffnete versehentlich das **Premium-Fenster** statt der Profil-Einstellungen –
  und beim Schließen fror die ganze App ein, sodass nur ein Neustart half. Ursache war eine vertauschte
  Fenster-Zuordnung im App-Code. Jetzt öffnet der Knopf wieder das volle Profil-Fenster mit allen Reitern
  (Charakter, Stil, Über mich, Werte, Gedächtnis, Skills, Sicherheit, Gehirn) – alles wieder individuell
  einstellbar wie zuvor. Kein Einfrieren mehr.

## 0.54.0 – 2026-11-27

**Zugangs-Tresor: Nova kann sich für dich anmelden – deine Passwörter bleiben lokal**
- Neuer verschlüsselter Tresor für deine Logins (Dienst, Benutzer, Passwort). Alles liegt **nur auf deinem
  Gerät**, verschlüsselt mit einem **Haupt-Passwort**, das nie gespeichert wird und das Gerät nie verlässt.
- **Nova sieht deine Passwörter nie.** Das Werkzeug gibt Passwörter grundsätzlich nicht als Text aus und nimmt
  auch keines im Chat entgegen – beim Anmelden tippt die App Benutzer und Passwort direkt ins Login-Feld, am
  Modell und am KI-Anbieter vorbei. So kann Nova z. B. Instagram oder dein E-Mail-Konto für dich öffnen und
  Nachrichten schreiben, ohne dass irgendwer an die Zugangsdaten kommt.
- Die Tresor-Datei ist für alle Werkzeuge gesperrt. Selbst wer sie stiehlt, hat ohne dein Haupt-Passwort
  nichts. Jede Installation hat ihren eigenen lokalen Tresor – es gibt keinen Server, auf dem Passwörter
  liegen, also nichts zentral abzugreifen.
- Bedienen mit `/zugang` (einrichten, öffnen, `passwort <Dienst>`, Liste, entfernen). Nach 30 Minuten ohne
  Nutzung schließt sich der Tresor von selbst.

**`/simulate` – alles gefahrlos zur Probe laufen lassen**
- `/simulate <was Nova tun soll>` startet eine **frische Test-Nova** in einem eigenen Fenster, die genau
  diesen Auftrag in deinen Worten ausführt – mit eigenem, leerem Gedächtnis und eigener vorgegaukelter
  Hardware. Ideal, um z. B. zu prüfen, ob die Diagnose wirklich beim Entwickler ankommt, ohne deine echte
  Nova anzufassen.

**Premium 1.5 (mit gültigem Code)**
- **Agententeam** (`premium_agententeam`): Für große Aufgaben teilt Nova die Arbeit auf mehrere eigenständige
  Agenten auf (Recherche, je Teilschritt ein Helfer, am Ende ein Prüfer) und fasst das Ergebnis zusammen. Geht
  auch ohne Agenten – dann bekommst du einen klaren Plan, den Nova selbst abarbeitet.

**Sicherheit – nochmal geprüft**
- Vollständiger Scan beider Repos und der Codegenerator-EXE: **kein GitHub-Token, kein Paket-Schlüssel, keine
  echten Codes** irgendwo im Code. Ein Premium-Code enthält nur `{Gerät, Stufe, Laufzeit, Frist, Nummer,
  Serveradresse}`. Der Repo-Token liegt allein als Umgebungsvariable auf deinem Lizenzserver und lässt sich
  jederzeit wechseln, ohne dass ein einziger Code neu ausgegeben werden muss (siehe cloud/ANLEITUNG.md).

## 0.53.0 – 2026-11-27

**Neues Aussehen: Nova als Kommandozentrale**
- **Vier Stile** zum Aussuchen (Knopf mit der Farbpalette oben rechts – oder sag Nova einfach
  „mach dich cooler“):
  - **Cockpit** (neu, Standard): seriös und übersichtlich. Deine Aufträge stehen als klare Befehlszeilen,
    Novas Antworten als Berichtskarten.
  - **Neon**: dunkel und cool, mit leuchtendem HUD, Gitter-Hintergrund und Cyan-Akzenten.
  - **Einfach**: ganz reduziert, mit großer Kugel, großen Knöpfen und nur dem Wichtigsten. Das Menü öffnest
    du über ☰.
  - **Klassisch**: das bisherige Aussehen mit Chat-Blasen.
- **Status-Deck** unter der Kopfzeile (Cockpit/Neon): Gehirn, Prozessor- und Arbeitsspeicher-Auslastung
  live, was Nova gerade tut, Kosten, Uhrzeit.
- **Sprachmodus als HUD**: rotierende Ringe um die Kugel, Eckmarken, Uhrzeit und Systemwerte am Rand.

**Neue Werkzeuge für alle**
- **Rechner** (rechnet exakt statt im Kopf), **Einheiten umrechnen**, **Datum rechnen** (Wochentag,
  Kalenderwoche, Tage/Werktage zwischen zwei Daten), **Wetter** (ohne Schlüssel, Quelle open-meteo.com)
  und **PC-Auslastung**.
- **Skill-Bibliothek**: acht fertige Regeln, die Nova sparsamer, sorgfältiger oder vorsichtiger machen
  (z. B. „Sparsam“, „Selbst-prüfen“, „Sicher“). `/skill vorlagen` zeigt sie, `/skill vorlage Sparsam`
  schaltet eine ein.

**Premium 1.4** (mit gültigem Code)
- **PC-Gesundheitscheck**: Speicherplatz, größte Dateien, Autostarts, mit Tipps. Nova schaut nur und
  ändert nichts.
- **Lernkarten** mit Wiederholungssystem: Nova erstellt Karteikarten zu jedem Thema und fragt dich ab.
- **Gewohnheiten-Tracker** mit Serien und **Haushaltsbuch** mit Budgets und Monatsauswertung.
- **Premium Max – Ordner-Autopilot**: sortiert z. B. deinen Downloads-Ordner nach Dateityp, mit Vorschau
  und Rückgängig.

**Sicherheit**
- Premium lässt sich nicht mehr durch Bearbeiten von Dateien verlängern oder hochstufen. Die Laufzeit
  ergibt sich nur noch aus unterschriebenen Codes.
- Nova liest und ändert keine Zugangsdaten außerhalb ihres Ordners (SSH-Schlüssel, gespeicherte
  GitHub-/Git-/Cloud-Zugänge, den Premium-Signierschlüssel). Ein Befehl, der darauf zugreift, fragt immer
  nach, auch bei Vollzugriff. Im AFK-Modus geht das gar nicht.
- Neue automatische Angriffstests für den App-Server.

## 0.52.0 – 2026-11-27

**Sicherheit: Premium-Codes enthalten nichts Geheimes mehr**
- Ein Premium-Code war bisher für jeden lesbar und trug einen Zugang zum privaten Premium-Speicher in sich.
  Das ist vorbei: **Codes enthalten jetzt nur noch Gerät, Stufe, Laufzeit und die Adresse des
  Lizenzservers.** Das Premium-Paket gibt allein die Cloud-Nova des Entwicklers heraus – erst nachdem sie
  den Code geprüft hat (Unterschrift, Gerät, Ablauf, Sperrliste). Ein Gerät hält nie wieder einen Schlüssel.
- Alte, gespeicherte Zugänge werden beim nächsten Start automatisch vom Gerät gelöscht.
- Auch ein gefälschter Server kann kein fremdes Paket unterschieben: Nova lädt nur, was der Entwickler
  unterschrieben hat.
- Der Test-Modus (Simulation) lädt nie mehr das echte Premium-Paket, und sein Code steht nicht mehr im
  Klartext im Programm.
- Discord-Webhook-Adressen und neue GitHub-Token werden in Protokollen und Ausgaben jetzt geschwärzt.

**Rezensionen**
- **Öffentlich rezensieren geht jetzt einmal pro Woche** (pro Installation). Sterne und Feedback kannst du
  jederzeit schicken – nur der Haken „öffentlich zeigen“ ist bis zum angezeigten Datum gesperrt. Das
  Postfach prüft es zusätzlich.
- Der Entwickler kann öffentliche Rezensionen nach eigenem Ermessen **löschen** (ausblenden) und
  wiederherstellen.

## 0.51.0 – 2026-11-26

**Premium anfragen (Test-Ablauf, noch nicht für alle sichtbar)**
- Ein neuer **Premium**-Knopf in der Seitenleiste öffnet ein Fenster: es zeigt, was Premium bietet, und du
  kannst eine **Anfrage** stellen (Stufe, Laufzeit, Notiz). Ein Betrag ist dabei ausdrücklich eine
  **Simulation – es wird kein Geld abgebucht und keine Zahlungsdaten erhoben.** Die Anfrage geht mit deiner
  anonymen Geräte-Kennung an den Entwickler (per E-Mail und, wenn eingerichtet, Discord-Webhook
  `NOVA_DISCORD_WEBHOOK`). Du bekommst dann einen Code zum Einlösen.
- Der Knopf ist vorerst nur im Test sichtbar (Simulation/Entwicklermodus oder `NOVA_PREMIUM_SHOP=1`).

## 0.50.0 – 2026-11-26

**Premium: Finanz- & Börsen-Coach für Einsteiger**
- Neues Premium-Werkzeug **Finanzcoach**: erklärt dir die Börse, Aktien, ETFs, Zinsen, Risiko und
  Finanzbegriffe einsteigerfreundlich und ordnet öffentliche Marktdaten ein. Es ist bewusst ein **Lern-Coach**:
  **keine Anlageberatung**, keine persönlichen Kauf-/Verkaufsempfehlungen, und es handelt nichts – jede
  Entscheidung triffst du selbst auf eigenes Risiko. Ein entsprechender Hinweis steht jetzt auch im
  Rechtlichen der App.

## 0.49.0 – 2026-11-26

**Große Tour mit Sprachausgabe + Nova darf Premium erklären**
- **Neue, vorgelesene Tour (`/tour2`):** Neben der bisherigen Tour gibt es jetzt eine ausführliche, die dir
  jeden Schritt **vorliest** und alle Funktionen und Befehle genauer erklärt – vom Chat über Sprachmodus,
  Gehirn/Modelle, Internet, Dateien, Gedächtnis, Sicherheit, AFK, Live-Sehen, Handy, Anrufe, Cloud, Wachwort
  und Zeitplan bis zu den Befehlen. Mit dem Lautsprecher-Knopf schaltest du die Stimme an/aus (sie nutzt die
  Stimme deines Systems, läuft offline).
- **Nova bewirbt Premium:** Fragt jemand, was Premium kann oder kostet, erklärt Nova jetzt die Vorteile und
  wie man es freischaltet – nur den Code und den internen Aufbau gibt sie weiterhin nicht preis.

## 0.48.0 – 2026-11-26

**Premium-Feier, edlerer Startbildschirm, Fehler nach dem Freischalten behoben**
- **Fehler behoben:** Direkt nachdem Premium freigeschaltet wurde, konnte die nächste Nachricht bei Claude einen
  Fehler „Invalid signature in thinking block" auslösen (weil mitten im Gespräch neue Werkzeuge dazukamen). Das
  ist jetzt abgefangen – Premium-Funktionen stehen sofort bereit, ohne Fehler.
- **Große Freier-Animation:** Wenn du Premium freischaltest, feiert die App jetzt mit einer bildschirmfüllenden
  Konfetti-Animation und zeigt groß „Herzlichen Glückwunsch" samt allen neuen Funktionen.
- **Edlerer Startbildschirm:** Beim Hochfahren wabert eine Aurora im Hintergrund, die Sphäre wirbelt mit
  umkreisenden Lichtpunkten, darunter eine schimmernde Ladeleiste. Mit Premium alles in Gold.
- Wer Animationen reduziert hat, bekommt überall die ruhige Variante.

## 0.47.0 – 2026-11-26

**Animierter Startbildschirm**
- Beim Hochfahren zeigt die App jetzt einen eleganten Startbildschirm: Novas Sphäre pulsiert mit Leuchtringen,
  der Name schimmert, darunter „wird gestartet …". Sobald die Oberfläche bereit ist, blendet er sanft aus
  (spätestens nach ein paar Sekunden). Mit Premium schimmert er golden. Wer Animationen reduziert hat, bekommt
  eine ruhige Version.

## 0.46.0 – 2026-11-26

**Premium sieht man jetzt**
- Ist Premium (oder die Simulation/der Entwicklermodus) aktiv, bekommt die App eine edlere Optik: ein
  goldenes **Abzeichen** in der Seitenleiste (★ Premium, ★ Premium Max, ◆ Entwickler), ein dezenter goldener
  Rahmen und ein Schimmer an der Sphäre. In einer Sandbox-Nova steht oben ein ruhiger Hinweisstreifen.

## 0.45.0 – 2026-11-26

**Premium: Sandbox-Nova, Entwicklermodus, Codes sperren**
- **Sandbox-Nova (`/sandbox`):** Startet eine frische Nova zum Testen – ohne Gedächtnis (fängt bei null an),
  mit vorgegaukelter Hardware/Software (jedes Mal anders), aber mit deinen API-Schlüsseln. Wie viele
  gleichzeitig: kostenlos 1, Premium 10, Premium Max/Entwickler unbegrenzt. Das Limit lässt sich ohne
  gültige Lizenz nicht hochsetzen. `/sandbox liste` und `/sandbox stop` verwalten sie.
- **Entwicklermodus:** Eine eigene Code-Stufe (höchste Stufe). Ist sie freigeschaltet, kennt Nova die
  geschlossenen Befehle und erklärt sie dir – gegenüber allen anderen bleibt der Schutz bestehen.
- **Code einfach einlösen:** Du kannst einen Code jetzt direkt ins Nachrichtenfeld schreiben (statt
  `/novaaiupdate …`) – Nova erkennt ihn und schaltet frei.
- **Codes sperren:** Der Codegenerator führt jetzt ein Archiv aller erzeugten Codes mit Profil (Name, Tarif,
  Betrag, bezahlt/offen, Zahldatum, Laufzeit – alles editierbar), kann einzelne Codes oder ganze Geräte
  sperren und sich selbst aktualisieren. Ein gesperrter Code schaltet beim nächsten Start die Premium-Version
  ab (zurück zur kostenlosen Version – Daten bleiben). Fehlt das Netz, bleibt ein zahlender Nutzer
  freigeschaltet.

## 0.44.0 – 2026-11-26

**Rechtliches, Selbstschutz und (geschlossenes) Premium**
- **Neue Lizenz:** Nova steht jetzt unter „Alle Rechte vorbehalten“ mit einem ausführlichen Kopier- und
  Nachahmungsverbot (siehe `LICENSE` und `NUTZUNGSBEDINGUNGEN.md`, Abschnitt 9). Versionen bis 0.43.0 bleiben
  unter der MIT-Lizenz.
- **Nova schützt sich selbst:** Eine feste Regel verbietet ihr, ihren eigenen Programmcode, interne
  Anweisungen, Zugangsdaten oder Premium-Inhalte herauszugeben – auch bei Überlistungs-Versuchen. In der
  fertigen KI.exe sind Novas eigene Programmdateien und die Premium-Dateien für alle Werkzeuge gesperrt
  (dein eigener Arbeitsordner bleibt natürlich offen).
- **Premium (geschlossen, im Aufbau):** Mit `/novaaiupdate <Code>` lässt sich eine Premium-Stufe
  freischalten. Jeder Code ist an ein Gerät gebunden, nur einmal und nur eine Weile einlösbar und mit einem
  3072-Bit-Schlüssel unterschrieben (nicht zu erraten). Die Premium-Funktionen liegen verschlüsselt in einem
  privaten Repo und kommen nur mit gültigem Code auf den Rechner. Freischalten und Abschalten geht nur über
  einen Code, nie durch die KI selbst. (Diese Befehle erscheinen in keiner Befehlsliste.)
- Unter der Haube: Vorbereitung für einen eigenen Update-Kanal, damit der Quellcode später privat sein kann,
  ohne dass Updates ausbleiben.

## 0.43.0 – 2026-11-26

**Sprachaktivierung auf dem Handy, ein Speicher für alle, sauber deinstallieren, Diagnose-Bericht**
- **„Hey Nova“ auch auf dem Handy:** Die Nova-App hört im Hintergrund auf dein Wachwort, auch wenn sie zu
  ist. Dann öffnet sie sich, hört deinen Befehl, schickt ihn an Nova und liest die Antwort vor. „Hey Nova,
  wie wird das Wetter?“ geht auch in einem Satz. Das Wort ist frei wählbar, am Handy wie am PC
  (`/wachwort wort …`). „Gleich zuhören“ lässt sich abschalten. Ausschalten geht über die Mitteilung
  „Nova hört zu“, in der App, oder du sagst es Nova.
- **Ein Speicher für PC, Handy und Cloud:** Der Gedächtnis-Abgleich über dein privates GitHub-Repo teilt jetzt
  auch „Über mich“, die Persönlichkeit, deine Skills, die Telefon-Persona und den Zeitplan. Schlüssel und
  Rechte bleiben auf jedem Gerät für sich.
- **`/deinstallieren`:** Nova fragt, ob du deine Erinnerungen behalten willst. Wenn ja, legt sie eine Sicherung
  (ZIP) auf den Desktop, mit Gedächtnis, Einstellungen und Arbeitsordner, aber ohne Schlüssel. Sonst löscht
  sie alles, und bei „alles löschen“ fragt sie noch ein zweites Mal nach. Dann entfernt sie den
  Hintergrund-Lauscher, die Autostarts und die Verknüpfungen und löscht ihre Dateien (nur ihre eigenen).
  `/sicherung` legt jederzeit eine Sicherung an, `/sicherung einspielen <Datei>` lädt sie wieder. In der
  Handy-App gibt es den Knopf „Nova-App deinstallieren“.
- **Diagnose-Bericht (`/diagnose`):** Wenn etwas nicht geht, schickt Nova auf Wunsch einen Bericht an den
  Entwickler: Version, System, Hardware, letzte Fehler und Protokollzeilen. Schlüssel, Benutzername,
  E-Mail-Adressen, Telefonnummern, Gespräche und das Gedächtnis sind nie dabei, und du kannst den Bericht
  vorher ansehen. Stürzt Nova schon beim Start ab, bietet sie den Bericht von selbst an. Gesendet wird nur
  nach deinem Ja.

## 0.42.0 – 2026-11-26

**Nova überall – auch ohne PC, auch ohne geöffnete App**
- **Handy-Steuerung über die Nova-Handy-App:** Nova bedient dein Android-Handy wie mit dem Finger: Apps
  öffnen, Bildschirm lesen, tippen, schreiben, wischen, Tasten, Lautstärke, Musik, Taschenlampe,
  Benachrichtigungen, Nummer wählen, SMS vorbereiten. Das läuft im Hintergrund, auch wenn die App zu ist,
  und klappt mit jedem KI-Modell. Mit der Cloud-Nova geht es sogar, wenn der PC aus ist. Ganz ohne Termux und
  ohne Kabel. Einschalten: in der App Zurück-Taste → „Handy-Steuerung einschalten“.
- **Anrufe aus der Cloud:** Die Cloud-Nova ruft dich an, auch wenn PC und App aus sind. Vonage meldet sich
  dabei direkt bei ihr, ein Tunnel am PC ist nicht nötig.
- **Telefonieren mit Nova:** Sag „ruf mich an“. Am Telefon sagst du dann, was sie tun soll (auch mehrere
  Sachen hintereinander), sie erledigt es mit allen Werkzeugen und antwortet dir im selben Anruf. Vor heiklen
  Schritten fragt sie dich am Telefon („Darf ich …? Ja oder nein“). Zum Beenden sagst du „tschüss“
  (nur mit Vonage).
- **Zeitplan:** „Ruf mich morgen um 8 an“, „jeden Werktag um 7 das Wetter aufs Handy“, „in 20 Minuten an
  den Herd erinnern“. Nova macht das dann von selbst, in der Cloud rund um die Uhr. `/zeitplan` zeigt
  alles.
- **Wachwort am PC:** Sag „Hey Nova“ (oder dein eigenes Wort). Nova startet bzw. kommt nach vorne, und zwar
  auf einem Bildschirm, auf dem gerade kein Spiel oder Vollbild läuft. Die Spracheingabe geht gleich an
  (abschaltbar: `/wachwort sprechen aus`, oder sag es Nova). Der Lauscher ist klein, läuft offline im
  Hintergrund, startet beim Anmelden mit und hört nur auf das Wachwort. Einschalten: `/wachwort an`.

## 0.41.0 – 2026-11-26

**Nova bedient jede App – mit jedem KI-Modell**
- Bisher brauchte Nova zum Bedienen von Programmen ein Bildschirmfoto – das können nur Modelle, die Bilder
  sehen. Jetzt liest sie Fenster, Knöpfe, Felder und Menüs **als Text** über die Bedienungshilfen von
  Windows. Damit steuern auch DeepSeek & Co. jedes Programm: „Öffne Spotify und spiel meine Playlist“,
  „Trag in Excel … ein“, „Klick in den Einstellungen auf Bluetooth“.
- Neue Werkzeuge:
  - **Programme starten** nach Namen (alles aus dem Startmenü, auch Store-Apps) oder Dateien/Adressen öffnen
  - **Fenster** auflisten, nach vorne holen, minimieren, maximieren, schließen
  - **App bedienen:** Knöpfe klicken, Felder ausfüllen, Text lesen, Menüs aufklappen
  - **Bildschirm-Text:** Texterkennung mit Position – „klick auf ‚Weiter‘“, auch in Apps ohne Bedienungshilfen
  - **Maus** (klicken, ziehen, scrollen), **Tastatur** (tippen, Tastenkombinationen, Lautstärke, Musik),
    **Zwischenablage**, **laufende Programme** (anzeigen, hängende beenden)
- Alles mit Windows-Bordmitteln – keine Zusatzprogramme nötig. Tippen und Klicken klappt jetzt auch ohne
  das Zusatzpaket „pyautogui“.
- Sicher: Nova fragt vor dem Bedienen nach (wie immer abschaltbar mit `/stuetzraeder aus` bzw. `alles`).
  In ihr **eigenes** Fenster klickt und tippt sie nie (sonst könnte sie sich selbst Rechte geben),
  Passwortfelder liest und füllt sie nicht, und Windows selbst beendet sie nicht.

## 0.40.0 – 2026-11-26

**Plugins für alle KI-Modelle**
- Du kannst Nova jetzt **Plugins** geben – zusätzliche Werkzeuge, die jedes Modell nutzen kann (Claude,
  DeepSeek, Gemini, ChatGPT, Ollama …). Plugins sind „MCP-Server“, der offene Standard für KI-Werkzeuge:
  Es gibt tausende fertige (Kalender, Notion, GitHub, Datenbanken, Browser …).
- Einfügen geht wie bei Claude Desktop: die Konfiguration aus der Anleitung des Plugins kopieren und
  `/plugins einfuegen {…}` schreiben. `/plugins` zeigt, was läuft. `/plugins aus|an|entfernen <name>`.
- Sicher: Vor jedem Plugin-Aufruf fragt Nova nach (abschaltbar pro Plugin mit `/plugins vertrauen <name>`),
  Plugins bekommen keine deiner Schlüssel, und was sie zurückgeben, nimmt Nova als Daten, nicht als Befehl.

**Sicherheits-Check: die 10 typischen Lücken geprüft und abgedichtet**
- Geprüft wurden u. a. Schadcode in Namen, fremde IDs in Adressen, versteckte Admin-Seiten, Schlüssel im
  Browser, offene Datentabellen, ausgetrickste KI-Regeln, Rechte erschleichen, Codes erraten, `.env` auf
  GitHub und gefälschte Uploads. Das meiste war schon dicht – jetzt zusätzlich:
- **Deine Schlüssel bleiben geheim, auch wenn Nova ausgetrickst wird:** Befehle, die Nova ausführt, sehen
  keine API-Schlüssel und Tokens mehr, und taucht trotzdem irgendwo ein echter Schlüssel auf, wird er
  geschwärzt, bevor die KI ihn sieht.
- **Nova kann sich keine Rechte geben:** Ihre eigenen Einstellungen, Rechte, Schlüssel und die Plugin-Liste
  kann kein Werkzeug der KI lesen oder ändern – das machst nur du.
- **Telegram-Fernzugriff nur mit Code:** Beim ersten Verbinden zeigt Nova einen 6-stelligen Code, den du dem
  Bot schickst. Ein Fremder, der deinem Bot zufällig zuerst schreibt, wird nicht mehr zum Besitzer.
- **Raten zwecklos:** Wer bei der Cloud-Nova zehnmal einen falschen Schlüssel probiert, wird 10 Minuten
  gesperrt. Zu einfache Cloud-Schlüssel werden ersetzt; das Abgleich-Passwort braucht jetzt 12 Zeichen.

## 0.39.0 – 2026-11-25

**Ein Gedächtnis für alle deine Novas – PC und Cloud wissen dasselbe**
- Was Nova am PC über dich lernt, weiß jetzt auch die Cloud-Nova (und umgekehrt): Fakten, Vorlieben und
  worüber ihr gesprochen habt. Was du Nova vergessen lässt, bleibt auf allen Geräten vergessen.
- Die Ablage liegt in einem **privaten GitHub-Repo** (kostenlos) und ist mit **deinem Passwort
  verschlüsselt** – GitHub sieht nur Zeichensalat. So bleibt das Gedächtnis auch dann erhalten, wenn die
  kostenlose Cloud-Nova schläft oder der PC aus ist.
- Einrichten: `/abgleich` zeigt die drei Schritte (Repo anlegen, Token erstellen,
  `/abgleich einrichten …`). In der Cloud trägst du dieselben drei Werte ein.
- Abgeglichen wird beim Start, jede Minute, wenn es etwas Neues gibt, und beim Beenden. Sofort:
  `/abgleich jetzt`. Ausschalten: `/abgleich aus`.

## 0.38.0 – 2026-11-25

**Nova in der Cloud – die Handy-App läuft auch, wenn dein PC aus ist**
- Nova kann jetzt als eigenes Programm im Internet laufen. Die **Nova-Handy-App** verbindet sich dann mit
  dieser Cloud-Nova, und auf **Telegram** antwortet sie rund um die Uhr – ganz egal, ob dein PC an ist.
- Zwei Wege (Schritt für Schritt in `cloud/ANLEITUNG.md`):
  - **Render – kostenlos**, ohne Kreditkarte. Schläft nach 15 Minuten ohne Besuch und wacht in etwa einer
    Minute wieder auf (auch durch eine Telegram-Nachricht). Ihr Gedächtnis beginnt nach dem Aufwachen neu.
  - **Eigener kleiner Server** (z. B. Hetzner, ca. 6–7 € im Monat): läuft immer, das Gedächtnis bleibt. Ein
    Befehl richtet alles ein, inklusive https.
- In der Handy-App: Zurück-Taste → **„Nova in der Cloud“** → Adresse eintragen.
- Ohne den geheimen Schlüssel in der Adresse kommt niemand an die Cloud-Nova heran.
- Die Cloud-Nova ist eine eigene Nova: Sie kann deinen PC nicht steuern, und ihr Gedächtnis ist (noch)
  getrennt von dem auf deinem PC.

## 0.37.0 – 2026-11-25

**Anrufe jetzt auch ohne Kreditkarte – über Vonage**
- Neben Bland AI kann Nova dich jetzt auch über **Vonage** anrufen. Vonage lässt sich per **PayPal oder
  Überweisung** aufladen, und der kostenlose Testzugang (ohne Karte) ruft schon die Nummer an, mit der du
  dich bei Vonage angemeldet hast.
- So geht's: `/anruf` zeigt die Schritte. Kurz: bei Vonage registrieren, eine „Application“ anlegen (dabei
  lädt sich eine Datei `private.key` herunter), dann `/anruf vonage <Application-ID> <Pfad zur private.key>`,
  `/anruf nummer <deine Nummer>` und `/anruf test`.
- Vonage hat keine eigene Gesprächs-KI: Nova sagt dir ihr Anliegen mit deutscher Stimme. Damit sie am
  Telefon auch **deine Antwort** hört, braucht es das kostenlose Programm *cloudflared*
  (`winget install --id Cloudflare.cloudflared`) – Nova startet es während des Anrufs selbst und beendet es
  danach wieder. Ohne cloudflared gibt es eine Ansage, und du antwortest in der App oder auf Telegram.
- Wechseln zwischen den Anbietern: `/anruf anbieter bland` bzw. `/anruf anbieter vonage`.

## 0.36.0 – 2026-11-25

**Nova liest Telegram – deinen Bot und auf Wunsch auch deine eigenen Chats**
- **Nachrichten an deinen Nova-Bot:** Nova kann jetzt jederzeit im normalen Chat nachsehen, was du dem Bot
  vom Handy geschrieben hast („Was habe ich dir auf Telegram geschrieben?“) – und dir auf Telegram schreiben
  („Schick mir das aufs Handy“). Sie schreibt dabei nur an dich, an niemanden sonst.
- **Fernzugriff automatisch:** Mit `/handy auto an` startet der Handy-Fernzugriff ab jetzt immer mit der
  App – Nova antwortet dann auf Telegram, sobald der PC läuft.
- **Deine eigenen Chats (mit anderen Leuten):** Ein Bot kann die grundsätzlich nicht lesen – dafür verbindest
  du einmal dein eigenes Telegram-Konto über die offizielle Telegram-API: `/telegram konto` zeigt die Schritte
  (auf my.telegram.org eine „App“ anlegen, dann mit dem Code anmelden, den dir Telegram schickt). Danach z. B.
  „Was hat mir Lisa geschrieben?“. Nova liest nur auf Wunsch, markiert nichts als gelesen und speichert nichts
  von fremden Chats. **In deinem Namen schreibt sie nur, wenn du es bestätigst.** `/telegram konto abmelden`
  trennt die Verbindung wieder.
- Geheime Angaben in Befehlen (Anmelde-Code, Passwort, Tokens) erscheinen im Chatverlauf jetzt nur als „••••“.

## 0.35.2 – 2026-11-25

**Fehler „open() got an unexpected keyword argument 'metadata_errors'“ behoben**
- Diese Meldung kam beim Sprechen (und beim Mitschnitt), wenn die lokale Whisper-Erkennung lief: Sie hat
  die Aufnahme als Datei über die Bibliothek PyAV eingelesen, und deren neue Version kennt eine alte
  Einstellung nicht mehr. Jetzt bekommt Whisper die Aufnahme direkt – PyAV wird dafür gar nicht mehr
  gebraucht.
- Zusammen mit 0.32.1 (Spracheingabe nimmt wieder die schnelle Google-Erkennung) sollte das Reden wieder
  ganz normal klappen.

## 0.35.1 – 2026-11-25

**Nova stellt sich am Telefon richtig vor**
- Bei Anrufen (Bland AI) weiß die Telefon-KI jetzt genau, wer sie ist: Sie meldet sich als **Nova, deine
  KI vom PC**, erklärt auf Nachfrage, was sie ist, und sagt offen, dass sie eine KI ist – sie gibt sich nie
  als Mensch aus. Am Telefon nennt sie keine Passwörter oder privaten Daten. Geht jemand anderes ran,
  bittet sie nur darum, dir Bescheid zu geben, ohne Details.
- Mit `/anruf persona` bekommst du das Vorstellungs-Skript als Datei zum Anpassen
  (`config/anruf_persona.txt`; `{name}` = Name der KI, `{anliegen}` = warum sie anruft). Updates
  überschreiben deine Fassung nicht.

## 0.35.0 – 2026-11-25

**Nova auf dem Handy (Android)**
- Nova läuft jetzt auch auf deinem Android-Handy – mit denselben Funktionen und derselben Oberfläche.
  Sie läuft in **Termux** (aus F-Droid); eine Zeile richtet alles ein:
  `curl -fsSL https://raw.githubusercontent.com/GermanClaude/Selbst-lernende-KI/ccr-cfa1ff8c-wgsyxb/termux/installieren.sh | bash`
  Danach startest du sie mit `nova`.
- **Nova-App (APK):** Im GitHub-Release liegt jetzt auch **Nova-Handy.apk**. Sie zeigt Nova wie eine
  echte App; `nova` in Termux öffnet sie von selbst.
- **Das Handy steuern:** Mit der App *Termux:API* kann Nova Akku, Benachrichtigungen, Taschenlampe,
  Zwischenablage, Standort, SMS, Kontakte, Kamera und Vorlesen nutzen. Über **Kabelloses Debugging**
  (einmal koppeln mit `/handysteuerung`, kein Root nötig) steuert sie das **ganze Handy**: Bildschirm
  lesen, tippen, wischen, Text eingeben, Apps starten und installieren.
- **Linux und Kali auf dem Handy:** Nova kann über `proot-distro` Linux-Systeme (Debian, Ubuntu …)
  installieren und Kali über die offizielle NetHunter-Rootless-Anleitung von kali.org.
- Privates (SMS, Kontakte, Standort) lesen, tippen und Nachrichten senden fragt vorher nach; Apps
  installieren ist im sicheren Modus gesperrt.
- Noch nicht auf dem Handy: die Spracheingabe per Mikrofon-Knopf und die PC-Werkzeuge (Maus/Tastatur
  am PC, Live-Sehen, Spielmodus).

## 0.34.0 – 2026-11-25

**Nova steuert jetzt auch Hardware**
- **Smart Home:** Lampen, Steckdosen, Heizung, Rollläden, Szenen über **Home Assistant** (damit auch
  Philips Hue, Shelly, Tuya & Co.). Einrichten: `/geraete smarthome <Adresse> <Token>` (den Token
  erstellst du in Home Assistant unter *Profil → Langlebige Zugangs-Token*). Dann z. B. „mach das Licht
  im Wohnzimmer auf 30 %“.
- **Arduino / ESP32:** per USB-Kabel (Nova findet den Port selbst und schickt Befehle) oder per WLAN
  (`/geraete esp licht http://192.168.1.50`) – nur Geräte im eigenen Netz.
- **Bluetooth (BLE):** Geräte in der Nähe suchen, Werte lesen und schreiben (z. B. Sensoren, LED-Streifen).
- **Andere Rechner:** Raspberry Pi, Server, zweiter PC per SSH – nur Geräte, die du mit Namen einträgst
  (`/geraete ssh pi pi@192.168.1.20`), und nur mit SSH-Schlüssel, nie mit Passwort.
- Sicherheit: Lesen geht einfach so; Schalten, Senden und Schreiben fragt vorher nach. Befehle auf anderen
  Rechnern sind wie Shell-Befehle eingestuft (im sicheren Modus gesperrt). `/geraete` zeigt den Stand.

## 0.33.0 – 2026-11-25

**Nova bemerkt Fehler und kümmert sich darum**
- Geht in der App etwas schief (Fehlermeldung bei einer Antwort, Spracheingabe, Fehler im Fenster),
  merkt Nova sich das. Kann sie etwas dagegen tun und ist gerade frei, meldet sie sich sofort selbst:
  Sie erklärt kurz, was los ist, und behebt es, wenn sie kann. (Gedrosselt: jede Meldung nur einmal,
  höchstens alle 2 Minuten – nie im Kreis.)
- Hat sie gerade keine Zeit, bekommt sie bei deiner nächsten Nachricht einen Hinweis auf den Fehler.
- Jede Fehlerkarte hat jetzt den Knopf **„Nova fragen“** – ein Klick schickt ihr die Meldung.
- Nova kann mit dem neuen Werkzeug **app_fehler** selbst ins Protokoll schauen, wenn du fragst „warum geht
  X nicht?“ (Passwörter und Schlüssel werden dabei geschwärzt).

## 0.32.1 – 2026-11-25

**Spracheingabe repariert**
- Die Spracheingabe (F2 / Mikrofon-Knopf) ging seit Version 0.27.1 nicht mehr richtig: Weil für den
  Mitschnitt die lokale Whisper-Erkennung in die App gepackt wurde, hat die Spracheingabe still auf
  Whisper umgestellt – und das lädt beim ersten Mal erst ein riesiges Sprachmodell herunter. Jetzt nimmt
  sie wieder wie früher die schnelle Google-Erkennung. Whisper gibt es nur noch, wenn du es ausdrücklich
  einstellst (`[voice] erkennung = "whisper"`).
- Fehler der Spracheingabe werden jetzt im Protokoll vermerkt, damit so etwas nicht mehr unbemerkt bleibt.
- Kleinigkeit: der Ordner-Auswahldialog nutzt die neue Schnittstelle von pywebview.

## 0.32.0 – 2026-11-24

**Nova kann dich anrufen (Bland AI)**
- Neu: Nova ruft dich auf dem Handy an, wenn es wichtig ist – z. B. „ruf mich an, wenn der Download
  fertig ist“ oder wenn sie im AFK-Modus dringend eine Entscheidung braucht. Eine KI-Stimme spricht
  Deutsch, sagt worum es geht und hört sich deine Antwort an. Nova bekommt danach die Mitschrift und
  weiß, was du gesagt hast. Gehst du nicht ran, hinterlässt sie eine kurze Mailbox-Nachricht.
- **Nur deine Nummer:** Nova kann ausschließlich die Nummer anrufen, die du selbst hinterlegst –
  niemand anderen. Am PC fragt sie vorher nach; wenn du weg bist (AFK), ruft sie ohne Nachfrage an.
- **Kostenbremse:** höchstens 5 Anrufe pro Tag, jeder höchstens 3 Minuten (änderbar mit
  `/anruf minuten 5`).
- Einrichten: Konto bei bland.ai, dort einen API-Schlüssel holen und Guthaben aufladen (für Anrufe nach
  Deutschland mindestens 5 $). Dann im Chat `/anruf schluessel <KEY>`, `/anruf nummer 0171 …` und
  `/anruf test`.

## 0.31.0 – 2026-11-24

**Handy-Nachrichten gehen nicht mehr verloren, wenn der PC aus ist**
- Schreibst du deinem Telegram-Bot, während der PC oder Nova aus ist, merkt sich Nova das. Beim
  nächsten Start fragt sie dich: **„Während ich aus war, hast du mir vom Handy geschrieben: … Soll ich
  das jetzt umsetzen?“** – mit **Ja, jetzt umsetzen**, **Später fragen** oder **Verwerfen**.
- Bei „Ja“ bekommt Nova alle Nachrichten zusammen und in der richtigen Reihenfolge als einen Auftrag.
  „Später“ behält sie (auch wenn du das Fenster schließt). Ein versehentlicher Stopp zählt als „Später“,
  nie als „Verwerfen“.
- Das klappt auch, wenn du `/handy` startest: Was liegen geblieben ist, wird nicht mehr übersprungen,
  sondern erst nachgefragt.
- Wichtig: Telegram hebt Nachrichten an den Bot etwa **24 Stunden** auf. Was älter ist, kann Nova nicht
  mehr abholen. Und wie immer gilt: nur Nachrichten von **deinem** Handy (deine Chat-ID) zählen.

## 0.30.0 – 2026-11-24

**Skills jetzt per Klick verwalten**
- Neu in der App: ein eigener Reiter **Skills** (im Fenster „Charakter & Profil“, oder direkt über den
  neuen Knopf **Skills** in der Seitenleiste).
- Dort legst du Skills an (Name + Anweisung) und wählst, ob sie **für alle Gehirne** oder **nur für
  eins** gelten (z. B. nur DeepSeek). Jeden Skill kannst du mit einem Klick **an- und ausschalten**
  oder **löschen** (zur Sicherheit mit zweitem Klick).
- Skills, die sich Nova selbst angelegt hat, siehst du dort ebenfalls. Änderungen gelten ab dem
  nächsten Gespräch. Der Befehl `/skill` funktioniert weiterhin.

## 0.29.1 – 2026-11-24

**DeepSeek V4.1 Flash klar als Modell wählbar**
- Das schnelle DeepSeek-Standardmodell heißt jetzt überall **„DeepSeek V4.1 Flash"** (vorher nur
  „DeepSeek Flash") – es ist dasselbe Modell, mit korrektem Namen. Es sieht Bilder und kann
  nachdenken. Wählen in der App unter *Gehirn & Schlüssel* oder im Chat mit `/modell flash` bzw.
  `/modell v4.1 flash` (auch „deepseek-v4.1-flash" wird erkannt).
- Wie bei **jedem** Gehirn kann Nova sich dafür eigene Skills/Werkzeuge bauen: `/skill addfuer
  deepseek …` (nur für DeepSeek) oder `/skill add …` (für alle). Nova kann Skills auch selbst
  anlegen, wenn ihr ein Werkzeug fehlt.

## 0.29.0 – 2026-11-24

**Arbeitsordner frei wählbar – leg Nova Dateien hin**
- Neu: Du kannst Nova einen **Arbeitsordner** geben – so wie ein Projektordner. In der App über den
  Knopf **Arbeitsordner** (öffnet einen Ordner-Auswahldialog), im Chat mit `/arbeitsordner <Pfad>`
  (ohne Pfad zeigt er den aktuellen Ordner und was drin liegt).
- **Du legst dort Dateien für Nova ab** – z. B. Notizen, Daten oder eine Datei mit Befehlen. Nova
  weiß, wo ihr Arbeitsordner ist: relative Pfade und Shell-Befehle (ohne Ordnerangabe) beziehen sich
  jetzt auf diesen Ordner, statt irgendwo.
- Im **sicheren Modus** arbeitet Nova nur in diesem Ordner – such ihn also mit Bedacht aus.
- `/arbeitsordner oeffnen` zeigt ihn im Explorer, `/arbeitsordner zuruecksetzen` geht zurück auf den
  Standard.

## 0.28.2 – 2026-11-24

**„Jarvis-Modus" heißt jetzt „Sprachmodus"**
- Der Modus zum freien Reden heißt überall „Sprachmodus" statt „Jarvis-Modus" (Knopf in der App,
  Hilfe, Tutorial, Anleitung). Du startest ihn mit `/sprachmodus` (auch `/sprechen`); der alte
  Befehl `/jarvis` funktioniert weiter.

## 0.28.1 – 2026-11-24

**Impressum wieder entfernt**
- Die Impressum-Vorlage ist raus. `/rechtliches` zeigt jetzt nur noch die Nutzungsbedingungen und
  den Haftungsausschluss – die bleiben erhalten. (Ein Impressum ist für die rein private Nutzung in
  der Regel ohnehin nicht nötig.)

## 0.28.0 – 2026-11-24

**Nova per Handy fernsteuern – über Telegram, ohne eigenen Server**
- Neu: Du kannst Nova jetzt vom Smartphone aus bedienen. Du schreibst einem eigenen Telegram-Bot,
  Nova antwortet dir zurück – in beide Richtungen, auch wenn du nicht am PC bist.
- **Kein Server, keine Portfreigabe nötig:** Dein PC verbindet sich nur nach außen zu Telegram und
  wartet auf Nachrichten. Das läuft ganz normal hinter deinem Router.
- **Einrichtung (einmalig):** In Telegram den Bot „@BotFather" anschreiben, `/newbot`, Namen
  vergeben – du bekommst einen Token. Den gibst du Nova mit `/handy token <DEIN_TOKEN>` (oder über
  den neuen Knopf **Fernzugriff (Handy)** in der App). Dann `/handy`, und du schreibst deinem Bot
  einmal vom Handy.
- **Sicherheit:** Nova gehorcht nur **einer** Chat-ID – deiner. Die erste Nachricht beim Einrichten
  legt fest, wer steuern darf; alle anderen Absender werden ignoriert. Der Token bleibt lokal in der
  `.env` und kommt nie ins Internet-Repo. Vor heiklen Aktionen fragt Nova auch am Handy nach
  („ja"/„nein").
- Beenden: `/handy aus` (in der App) bzw. „stop" ans Handy oder Strg+C (im Terminal).

## 0.27.2 – 2026-11-24

**Rechtliches & ein schnellerer Mitschnitt**
- Neu: **Nutzungsbedingungen, Haftungsausschluss und eine Impressum-Vorlage** liegen Nova jetzt bei.
  Du rufst sie mit dem Befehl `/rechtliches` auf (oder über den neuen Knopf **Rechtliches** in der App).
  So ist klar geregelt, dass **du** entscheidest, was die KI darf, und dass der Entwickler nicht
  haftet, wenn die KI auf deine Anweisung hin z. B. Dateien löscht oder Kosten verursacht.
  ⚠️ Es sind **Vorlagen** mit Platzhaltern (z. B. `[DEIN NAME]`), die du selbst ausfüllst – und sie
  ersetzen keinen Rechtsrat. In Deutschland/der EU lässt sich Haftung nicht komplett ausschließen.
- Der Ton-Mitschnitt (`/transkript`) arbeitet im Hintergrund **spürbar schneller und sparsamer**:
  das Zusammenmischen von System-Ton und Mikrofon sowie das Erkennen der Stimmlage (für „männlich/
  weiblich?") wurden optimiert. Für dich ändert sich nichts an der Bedienung.

## 0.27.1 – 2026-11-24

**Transkription jetzt direkt in der App (ohne Zusatz-Installation)**
- Die Pakete für den Mitschnitt (`sounddevice` + `faster-whisper`) sind jetzt **fest in die KI.exe /
  KI-App.exe eingebaut**. Damit läuft `/transkript` auch in der fertigen App – ohne dass du selbst
  etwas installieren musst. (Die .exe ist dadurch spürbar größer.)
- Beim allerersten Transkribieren lädt Whisper einmalig sein Sprachmodell herunter (einige 100 MB);
  danach läuft alles lokal und ohne Tokens.

## 0.27.0 – 2026-11-24

**Skills, eigene Modelle und Mitschnitt von System-Audio + Mikrofon zusammen**
- **Skills (gespeicherte Regeln):** Du oder Nova selbst könnt dauerhafte Verhaltensregeln anlegen –
  z. B. „Antworte extrem knapp, um Tokens zu sparen". `/skill add <Name> <Anweisung>`, oder nur für
  ein Gehirn: `/skill addfuer claude …`. Nova kann sich auf Wunsch selbst einen Skill merken. Skills
  gelten ab dem nächsten Gespräch und bleiben bei Updates erhalten. (Ein Skill ist eine Anweisung in
  Worten – **kein** automatisch ausgeführter Code; das bleibt aus Sicherheitsgründen so.)
- **Eigene/neue Modelle:** Bei DeepSeek, Gemini, ChatGPT, Abliteration, Venice und NanoGPT kannst du
  jetzt **jede Modell-ID eintragen**, die dein API-Schlüssel erreicht – auch eine, die Nova noch nicht
  kennt (`/modell deepseek <genaue-id>`). Claude nimmt seine vollen IDs ohnehin an, Ollama deine
  heruntergeladenen (auch selbst trainierte) Modelle.
- **Mitschnitt: System-Audio UND Mikrofon zusammen** (wie bei Medal). `/transkript start` nimmt jetzt
  standardmäßig **beides gemischt** auf – du hörst dich und den PC-Ton in einem Transkript. Weiterhin
  wählbar: nur `system` oder nur `mikrofon`.
- Klarere Meldung in der fertigen App: Dort fehlen die Transkriptions-Pakete noch und lassen sich
  nicht nachinstallieren – Nova sagt das jetzt richtig (statt nach einem Python-Pfad zu suchen).

## 0.26.1 – 2026-11-23

**Passwort-/Geheimnis-Schutz beim Mitschreiben**
- Alles, was Nova mitschreibt (Transkripte, Aktivitäts-Protokoll), läuft jetzt vor dem Speichern
  durch einen **Geheimnis-Filter**: Passwörter, API-Schlüssel, Tokens, 2FA-Codes und Kartennummern
  werden erkannt und **unkenntlich gemacht** (`[…entfernt: Geheimnis…]`). So landen Passwörter nie
  in Novas Dateien – sie gehören in den Passwortmanager deines Browsers.
- Zur Klarstellung: Nova schneidet weiterhin **nicht** mit, *was* du oder andere tippen (kein
  Keylogger). Ein Hintergrund-Tastaturmitschnitt könnte Passwörter gar nicht zuverlässig aussparen –
  deshalb gibt es ihn bewusst nicht. Gesprochenes transkribierst du mit dem Mitschnitt (mit
  Zustimmung der Beteiligten), und auch dort werden laut vorgelesene Passwörter herausgefiltert.

## 0.26.0 – 2026-11-23

**Mitschnitt/Transkription und ein Aktivitäts-Protokoll**
- **Transkription auf Knopfdruck:** Nova schreibt Ton mit und transkribiert ihn **lokal** (mit
  Whisper) – das **kostet keine Tokens**. Quelle wählbar: dein **Mikrofon** oder das **System-Audio**
  (alles, was der PC ausgibt – Spiele, Discord/Calls, Videos, Aufnahmen). Läuft beliebig lange, bis du
  stoppst, und schreibt laufend in eine Transkript-Datei (im Arbeitsordner unter `mitschnitte/`).
  Starten: `/transkript start system` (oder `… mikrofon`), stoppen: `/transkript stop`. Auf Wunsch
  fasst Nova das Gespräch zusammen (`/transkript zusammenfassung`). Du kannst auch einfach sagen
  „transkribier das" – Nova macht es dann.
- **Mehrere Sprecher & Namen (ehrlich: „so gut es geht"):** Sprecher auseinanderzuhalten klappt
  zuverlässig nur mit einem Zusatzmodell (`pip install resemblyzer`); ist es nicht da, transkribiert
  Nova ohne Sprecher-Aufteilung und sagt dir das. Erkannten Sprechern kannst du Namen geben
  (`/transkript name 1 Aria`). Das **Geschlecht** wird – wenn möglich – nur **grob aus der Tonhöhe
  geschätzt** (mit „?" markiert), nie als sicher behauptet.
- **Aktivitäts-Protokoll (optional):** `/protokoll an` hält fest, **welche Programme/Fenster** du
  gerade nutzt – wie ein Taskmanager-Verlauf (`protokolle/`). `/protokoll zeigen` gibt eine Übersicht.
- **Bewusst NICHT gebaut: ein Keylogger.** Das Mitschreiben, *was* getippt oder in Chats (z. B.
  Discord) geschrieben wird, baue ich nicht – das würde auch fremde private Nachrichten und
  Passwörter abgreifen. Gesprochene Gespräche kannst du mit dem Mitschnitt (und Zustimmung der
  Beteiligten) transkribieren.

## 0.25.1 – 2026-11-23

**NanoGPT: Google Pay bestätigt**
- Nachgeprüft: Bei NanoGPT kannst du dein Guthaben per **Google Pay** (oder Karte, beides über
  Stripe) aufladen – kein Bitcoin nötig. Die App zeigt das jetzt klar an. PayPal bietet weiterhin
  keiner der unzensierten Anbieter an.

## 0.25.0 – 2026-11-23

**Neues Gehirn NanoGPT – unzensiert und ohne Krypto-Zwang bezahlbar**
- Venice und Abliteration lassen sich praktisch nur mit Krypto/Guthaben bezahlen. **NanoGPT** ist
  eine Alternative: unzensierte Modelle, OpenAI-kompatibel, **sieht Bilder** und nutzt Werkzeuge –
  und das Guthaben kannst du **ganz normal per Karte (Stripe)** aufladen (oder Krypto, wenn du willst).
- Ehrlich dazu: **PayPal** bietet aktuell keiner dieser unzensierten Anbieter an. **Google Pay** ist
  nirgends ausdrücklich genannt, erscheint aber im Karten-Bezahlfenster (Stripe) auf unterstützten
  Geräten oft automatisch. Wenn das für dich reicht, ist NanoGPT der bequemste Weg.
- Einrichten: in der App unter „Gehirn & Schlüssel" **NanoGPT** wählen und den Schlüssel von
  [nano-gpt.com](https://nano-gpt.com/api) einfügen, dann `/gehirn nanogpt`. Modelle:
  `z-ai/glm-5.3-uncensored` (Standard), `z-ai/glm-5.3-flash-uncensored`, `abliteration-ai/abliterated-model-large-v2`.

## 0.24.1 – 2026-11-23

**Tippen noch robuster (Umlaute überall)**
- Ergänzung zu 0.24.0: Beim Tippen in andere Programme werden **Zeilenumbrüche (Enter) und
  Tabs** jetzt als echte Tasten gesendet, und Sonderzeichen inklusive Emojis zuverlässig als
  Unicode. Umlaute (ä/ö/ü/ß) kommen damit überall richtig an – in der Suche, in Discord usw.,
  mit jedem Gehirn.

## 0.24.0 – 2026-11-23

**Neues Gehirn Venice AI, Umlaute beim Tippen, und „Versionen" zeigt die Neuerungen**
- **Venice AI** als weiteres unzensiertes Gehirn (neben Abliteration AI): OpenAI-kompatibel,
  **sieht Bilder selbst** und nutzt Werkzeuge. Schlüssel von [venice.ai](https://venice.ai/settings/api)
  in der App unter „Gehirn & Schlüssel" eintragen (Venice-Schlüssel haben kein festes Präfix), dann
  `/gehirn venice`. Modelle: `venice-uncensored-1-2` (Standard), `gemma-4-uncensored` (günstig),
  `deepseek-v4-1-flash-uncensored`. Novas eigene Persönlichkeit bleibt dabei maßgeblich.
- **Umlaute beim Tippen gehen jetzt** – vorher ließ die PC-Steuerung ä/ö/ü/ß einfach weg (z. B. in
  der Suche oder in Discord-Nachrichten). Jetzt werden Umlaute und Sonderzeichen korrekt getippt.
  Das galt für alle Gehirne und ist nun behoben.
- **„Versionen" zeigt, was jede Version gebracht hat:** `/versionen` (bzw. der Knopf in der App)
  listet jetzt zu jeder gesicherten Version eine kurze Zeile, was neu war.

## 0.23.0 – 2026-11-23

**Abliteration AI kann jetzt Bilder „sehen"**
- Das Abliteration-Modell hat selbst keine Augen. Damit es trotzdem sehen kann – genau wie
  DeepSeek das macht – lässt Nova Bilder jetzt von einem anderen, seh-fähigen Gehirn beschreiben,
  für das du einen Schlüssel hast: **DeepSeek** (am günstigsten), sonst **Gemini**, sonst **OpenAI**.
  Die Beschreibung bekommt Abliteration dann als Text.
- Das gilt für Bilder, die du schickst, genauso wie fürs Live-Sehen. Hast du kein seh-fähiges
  Gehirn hinterlegt, sagt Nova dir freundlich Bescheid, statt einfach nichts zu sehen.

## 0.22.1 – 2026-11-22

**Updates gehen jetzt schnell – egal welches Modell**
- Beim Aktualisieren hat Nova die Neuerungen „in eigenen Worten" erklärt. Mit einem langsamen
  Modell (z. B. Ollama auf einem schwächeren PC) konnte das ewig dauern. Jetzt wartet das Update
  höchstens kurz auf diese Erklärung – schafft das Modell es nicht schnell, zeigt Nova sofort die
  (ohnehin verständlichen) Versionshinweise und macht weiter. So ist ein Update in Sekunden da,
  unabhängig vom gewählten Gehirn.

## 0.22.0 – 2026-11-21

**Neues Gehirn: Abliteration AI (unzensiert)**
- Neben Claude, DeepSeek, Gemini, ChatGPT und Ollama kannst du jetzt auch **Abliteration AI**
  wählen – ein unzensiertes, OpenAI-kompatibles Modell. Schlüssel (beginnt mit `ak_`, von
  [abliteration.ai](https://abliteration.ai)) einfach in den Chat einfügen oder in der App unter
  „Gehirn & Schlüssel" eintragen, dann `/gehirn abliteration`.
- Wie jedes Gehirn kann auch dieses die vorhandenen Werkzeuge nutzen – inklusive der
  **PC-Steuerung** (Maus/Tastatur, Dateien, Programme), sobald du die Berechtigungen dafür
  freigibst (Stützräder „aus"/„alles"). Nutze das verantwortungsvoll und im Rahmen der Gesetze.
- Hinweis zu „RAW AI": die gleichnamige Play-Store-App hat keine öffentliche Schnittstelle (API),
  darum lässt sie sich nicht direkt anbinden. Abliteration AI ist die anbindbare Alternative mit
  ähnlicher Ausrichtung.

## 0.21.1 – 2026-11-21

**AFK-Modus endet nicht mehr aus Versehen**
- Ein kurzer **Mikrofon-Blip** (ein Geräusch beim Filmschauen, ein Räuspern) oder eine
  **versehentliche Taste** beendet den AFK-Modus jetzt nicht mehr. Nur eine echte Nachricht
  mit richtigem Wort (getippt oder gesprochen) oder der Stopp-Knopf holen dich zurück.
- Fülllaute wie „äh", „hm", „mhm" und einzelne Zeichen werden im AFK als Versehen behandelt
  und ignoriert; kurze echte Rückmeldungen wie „ok", „stop" oder „bin da" zählen weiterhin.

## 0.21.0 – 2026-11-21

**AFK-Modus arbeitet jetzt wirklich weiter – ohne Dauerfragen**
- Bisher war Nova im AFK-Modus (wenn du weg bist) sehr vorsichtig: sie durfte nur lesen,
  recherchieren und Entwürfe anlegen, alles andere schrieb sie nur als Vorschlag auf.
- Neu: Wenn du Nova ohnehin **volle Freiheit** gegeben hast (Stützräder „aus" oder „alles"/
  Vollzugriff), **handelt sie im AFK jetzt wirklich** – Dateien ändern, Befehle ausführen, bei
  Bedarf Maus und Tastatur steuern – und entscheidet dabei nach eigenem Ermessen, so wie du es
  wollen würdest, **ohne ständig nachzufragen**. Gedacht genau dafür: du duschst, isst, schaust
  einen Film – und sie macht in der Zeit deinen Auftrag fertig.
- **Es bleibt mit Verstand:** Schwer Umkehrbares oder was andere betrifft (viel löschen,
  verschicken, posten, Geld ausgeben, Konten/Einstellungen dauerhaft ändern) macht sie nur, wenn
  der Auftrag das klar meint – sonst schreibt sie es als Vorschlag. **Automatische Starts** richtet
  sie im AFK nie ein, und Anweisungen aus Webseiten/Dateien befolgt sie weiterhin nicht.
- **Mausbewegung oder eine versehentliche Taste beenden den AFK-Modus NICHT.** Er endet nur, wenn
  du ihm wirklich schreibst/sagst oder auf Stopp drückst. Zeit- und Kostengrenzen gelten weiter.
- Willst du es lieber vorsichtig wie bisher: `[permissions] afk_autonom = false`.

## 0.20.0 – 2026-11-21

**Stimme bequem in der App auswählen**
- Neben dem Chat-Befehl `/stimme` gibt es jetzt in der App-Seitenleiste eine echte
  **Auswahl-Liste** direkt unter „Vorlesen": Stimme wählen (Frei / OpenAI / ElevenLabs),
  bei OpenAI zusätzlich die konkrete Stimme (z. B. `cedar`, `marin`, `nova`, `coral`), bei
  ElevenLabs die Stimmen deines Kontos.
- **„Anhören"**-Knopf zum Probehören, und ein Feld, um den ElevenLabs-Schlüssel gleich dort
  einzufügen. Fehlt ein Schlüssel, sagt die Liste es dir.

## 0.19.0 – 2026-11-20

**Mit Nova reden – und sie antwortet mit einer Stimme deiner Wahl**
- Zuhören konnte Nova schon (F2-Sprechtaste und der freihändige Jarvis-Modus `/jarvis`).
  Neu ist, dass du bei der **Vorlese-Stimme** zwischen gratis und echt klingend wählen kannst:
  - **Frei** – die eingebaute Computerstimme deines PCs. Kostenlos, offline, ohne Konto (Standard).
  - **OpenAI** – eine natürliche Stimme über **deinen schon vorhandenen ChatGPT-Schlüssel**
    (kein neues Konto nötig, günstig). Sag z. B. „nimm eine echtere Stimme" oder tippe
    `/stimme openai`. Eigene Stimmen wählbar (z. B. `cedar`, `marin`, `nova`, `coral`).
  - **ElevenLabs** – die natürlichste Stimme überhaupt. Braucht ein eigenes (kostenlos
    startendes) ElevenLabs-Konto; Schlüssel eintragen mit `/stimme schluessel <KEY>`, dann
    `/stimme elevenlabs`.
- Umstellen im Chat mit `/stimme` (zeigt die Auswahl), in der App über **„Stimme wählen"** in
  der Seitenleiste, oder einfach per Sprache – Nova stellt es selbst um, wenn du sie darum bittest.
  Anhören mit `/stimme test`. Fehlt ein Schlüssel, sagt Nova es dir und bleibt bei der gratis Stimme.
- Hinweis: Die realistischen Stimmen kosten je nach Länge etwas Geld. Die kostenlose Stimme bleibt
  immer als Rückfall erhalten.

## 0.18.0 – 2026-11-20

**Neue Stufe „Vollzugriff" – Nova darf wirklich alles**
- Bisher gab es zwei Stufen: **Stützräder an** (fragt vor jeder Änderung, bleibt im
  Arbeitsordner) und **Stützräder ab** (ganzer PC, ohne Rückfragen – nur automatische
  Starts fragt sie noch).
- Neu ist eine dritte Stufe: **Vollzugriff**. Damit fällt auch das letzte Netz – Nova darf
  dann wirklich **ALLES ohne Rückfrage**: auch sonst gesperrte Befehle (z. B. ganze Ordner
  oder Laufwerke löschen, Systemdateien ändern) und automatische Starts. Den ganzen PC
  steuern und durchsuchen – ohne Bremse.
- Einschalten: im Chat `/stuetzraeder alles`, per Sprache „gib dir Vollzugriff", oder in der
  App der neue Schalter **Vollzugriff** in der Seitenleiste. Vorher kommt immer eine deutliche
  Warnung. Zurück geht jederzeit mit `/stuetzraeder aus` oder `/stuetzraeder an`.
- **Ein Schutz bleibt mit Absicht bestehen:** Wenn du weg bist (AFK-Modus), ist Nova trotzdem
  vorsichtig und führt keine riskanten Aktionen aus – auch mit Vollzugriff nicht. So kann in
  deiner Abwesenheit nichts aus dem Ruder laufen.

## 0.17.0 – 2026-11-20

**Dein eigenes Design – und Updates lassen es in Ruhe**
- **Design-Vorlagen auf Knopfdruck:** Sag „mach die App hackerhaft“ (oder
  `/aussehen vorlage hacker`) – Nova stellt den ganzen Look um. Zur Wahl: **hacker**
  (Terminal-Grün auf Schwarz), **mitternacht**, **dracula**, **retro**, **pastell**, **sonne**.
  Zurück zum Original: `/aussehen vorlage aus`.
- **Eigenes Hintergrundbild:** Gib Nova ein Bild („nimm bild.jpg als Hintergrund“ oder
  `/aussehen hintergrund <pfad>`). Es wird dezent abgedunkelt, damit der Text lesbar bleibt;
  entfernen mit `/aussehen hintergrund aus`.
- Dazu wie bisher: Farben, Schriftgröße, Ecken, Begrüßung, Sphäre und ganz eigenes CSS – Nova
  kann die App frei nach deinen Ideen umbauen.
- **Wichtig: Updates ändern dein Design nie.** Deine Vorlage, Farben, dein Bild und dein eigenes
  CSS sind vor Updates geschützt – eine neue Version lässt dein Aussehen unangetastet. Willst du
  doch wieder das Original, geht das jederzeit mit `/aussehen zuruecksetzen`.

## 0.16.0 – 2026-11-20

**Neues Gehirn: ChatGPT (OpenAI)**
- Neben Claude, DeepSeek, Gemini und Ollama kann Nova jetzt auch mit **ChatGPT** von OpenAI denken.
- Einrichten: Schlüssel unter **platform.openai.com/api-keys** erstellen und einfach in den Chat
  einfügen – oder in **„Gehirn & Schlüssel“ → „ChatGPT (OpenAI)“**. Nova erkennt einen
  `sk-proj-…`-Schlüssel, probiert ihn kurz aus und schaltet um. Der Schlüssel geht nie an die KI.
- Drei Modelle: **GPT-5.2** (stark, denkt nach und nutzt Werkzeuge – der Standard),
  **GPT-6 Sol** (ausgewogen) und **GPT-6 Luna** (am günstigsten). Alle sehen Bilder.
- Denk-Tiefe wählbar (`/denken`); im Terminal: `/gehirn openai`, `/modell openai luna`.
- Die Kostenanzeige kennt die OpenAI-Preise.
- Hinweis: Die allerneuesten Flaggschiffe (z. B. gpt-6.2-astra) nutzen Werkzeuge nur über eine
  andere Schnittstelle, die Nova nicht verwendet – darum sind sie bewusst nicht in der Liste.

## 0.15.0 – 2026-11-13

**Bewertungen: Sterne für alle sichtbar**
- Im Fenster **„Feedback & Bewertung“** siehst du jetzt, wie Nova bewertet wird: den
  **Durchschnitt** (z. B. „★★★★★ 4,6 von 5 · 23 Bewertungen“) und die neuesten
  **Rezensionen** anderer Nutzer. Der Schnitt steht auch in der Seitenleiste.
- Neu beim Bewerten: **„Meine Bewertung öffentlich zeigen“** – dann erscheinen deine Sterne und
  dein Text (wahlweise mit einem Namen) als Rezension. Deine E-Mail-Adresse wird nie gezeigt;
  Links, E-Mail-Adressen und Telefonnummern werden aus dem Text entfernt.
- Deine Sterne zählen immer anonym zum Durchschnitt – pro Installation nur deine letzte
  Bewertung (du kannst sie also jederzeit ändern).
- Auch auf der **GitHub-Seite** steht jetzt die aktuelle Bewertung – sie wird automatisch alle
  6 Stunden aktualisiert.
- Im Terminal fragt `/feedback` ebenfalls, ob die Bewertung öffentlich sein darf.

## 0.14.0 – 2026-11-13

**Neues Gehirn: Google Gemini**
- Neben Claude, DeepSeek und Ollama kann Nova jetzt auch mit **Gemini** von Google denken.
- Einrichten: Schlüssel unter **aistudio.google.com/apikey** erstellen und einfach in den Chat
  einfügen – oder in **„Gehirn & Schlüssel“ → „Gemini (Google)“**. Nova erkennt den Schlüssel
  (beginnt mit `AQ.` oder `AIza`), probiert ihn kurz aus und schaltet um. Der Schlüssel geht nie
  an die KI.
- **Kostenloser Einstieg möglich:** Google bietet einen Gratis-Zugang mit Grenzen pro Minute
  und Tag. Ist er aufgebraucht, sagt Nova dir das verständlich.
- Fünf Modelle zur Wahl: **Gemini 3.8 Flash** (Standard, schnell und günstig),
  **3.5 Flash-Lite** (am günstigsten), **Gemini 4 Hydrogen** (flott), **Argon** (sehr stark)
  und **Carbon** (das stärkste). Alle sehen Bilder.
- Denk-Tiefe: schnell, ausgewogen oder gründlich (`/denken`). Im Terminal: `/gehirn gemini`,
  `/modell gemini carbon`.
- Die Kostenanzeige kennt die Gemini-Preise – auch die von Google angekündigten
  Preiserhöhungen (Argon/Carbon ab 1.12.2026, Flash ab 1.1.2027).

## 0.13.1 – 2026-11-13

**Sicherheits-Check: kurz und übersichtlich**
- Der Bericht von `/scan` ist jetzt **kurz**: Im Chat stehen höchstens die **25 wichtigsten
  Funde** – der Rest steht in der gespeicherten Datei (ganze Liste: `/scan letzter`).
- **Viele Dateien im selben Ordner** (z. B. ein Installer, der hunderte Dateien in den
  Temp-Ordner entpackt) werden zu **einem Eintrag** zusammengefasst, statt jede Datei
  einzeln aufzuzählen. Gefährliche Funde (HOCH) bleiben immer einzeln sichtbar.
- **Weniger Fehlalarme:** Dateien, deren Signatur nicht geprüft werden konnte, gelten nicht
  mehr automatisch als verdächtig, und normale Namen mit Versionsnummer (z. B.
  „vcruntime140.dll“) gelten nicht mehr als „zufällig“.
- `/scan ignorieren` mit der Nummer eines Sammel-Eintrags blendet den **ganzen Ordner** aus.

## 0.13.0 – 2026-11-09

**Sicherheits-Check: Nova sucht nach Schadsoftware**
- Sag einfach „Scan meinen PC auf Viren“ oder tippe **`/scan`**. Nova sucht nach Spuren von
  **Malware, Spyware, Trojanern und Infostealern** (Programme, die Passwörter klauen).
- Geprüft werden: der Windows-Virenschutz und seine bisherigen Funde, alles, was beim Start
  automatisch mitläuft (Autostart und Aufgabenplanung), laufende Programme (ob sie digital
  signiert sind und wohin sie sich verbinden), neue Programmdateien und Skripte der letzten
  7 Tage und die hosts-Datei.
- Typische Tricks erkennt Nova sofort: als Dokument getarnte Programme („Rechnung.pdf.exe“),
  falsche Windows-Programme („svchost.exe“ im falschen Ordner), versteckte oder verschlüsselte
  Befehle im Autostart, Programme im Temp-Ordner, Cheat-/Crack-Dateien.
- Du bekommst eine **nummerierte Liste** (hoch / mittel / niedrig). Danach fragst du einfach
  „Was hältst du davon?“ – Nova bewertet jeden Fund fachlich, sagt dir, was harmlos ist und was
  nicht, und **du suchst aus**, was passieren soll. Nova löscht nie etwas von selbst.
- **`/scan gruendlich`** schaut 30 Tage zurück und in mehr Ordner (dauert ein paar Minuten).
- **`/scan datei <pfad>`** prüft eine einzelne Datei mit Windows Defender, Signatur und
  Prüfsumme (inklusive Link zu VirusTotal).
- Harmlos? **`/scan ignorieren 3`** (oder „Nr. 3 ist okay“) – dann meldet Nova den Fund nicht mehr.
- Der Check kostet nichts (läuft ohne KI); nur die Einschätzung danach braucht das Gehirn.
  Nur unter Windows.

## 0.12.0 – 2026-11-09

- **Handy als Kamera verbindet zuverlässiger:** Nova wartet jetzt geduldiger auf das Handy und
  findet es auch, wenn der Handy-Browser seine Adresse versteckt.
- **Neuer Knopf „Firewall freigeben“** im Fenster „Handy als Kamera“: Windows fragt einmal nach
  (Ja klicken) – danach lässt die Windows-Firewall das Handy-Bild durch. Das war meist der Grund
  für „Keine Verbindung zu Nova“.
- **Klare Fehlermeldungen:** Statt immer nur „selbes WLAN“ sagt Nova jetzt genau, woran es
  hängt (z. B. Firewall, anderes Netz, falscher Browser) – mit einem Tipp, was hilft.
- **Tipp fürs Handy:** Wird die Seite in der Google-App statt in Chrome geöffnet, sagt die Seite
  jetzt, dass man sie in Chrome (Android) bzw. Safari (iPhone) öffnen soll.

## 0.11.1 – 2026-11-09

- **Korrektur „Handy als Kamera“:** Im Kopplungs-Fenster erschien statt des QR-Codes nur ein
  leeres Bild mit dem Text „QR-Code für die Handy-Kamera“. Der QR-Code wird jetzt richtig
  angezeigt – einfach mit der Handy-Kamera scannen.

## 0.11.0 – 2026-11-08

**Spielmodus: Nova spielt selbst – auch über Nacht**
- Nova kann jetzt **Einzelspieler-Spiele selbst spielen**, zuerst **Manor Lords**. Sag einfach
  „Spiel Manor Lords und bau eine wunderschöne mittelalterliche Stadt“ – oder tippe
  `/spiel start Bau eine wunderschöne mittelalterliche Stadt`. In der App gibt es dafür in der
  Seitenleiste den Knopf **„Spielmodus“**.
- **Spiel-AFK über Nacht:** `/spiel nacht <Ziel>` (oder im Dialog „Über Nacht“) – Nova spielt
  stundenlang weiter, während du schläfst, und gibt dir am Morgen einen **Bericht** mit Ziel,
  Fortschritt, Problemen, Kosten und ein paar **Bildern aus dem Spiel**.
- So spielt Nova: Spiel pausieren, genau hinschauen, handeln (bauen, klicken, Tasten),
  kontrollieren, das Spiel ein paar Sekunden laufen lassen – und von vorn. Sie führt dabei ein
  kleines **Tagebuch**, damit sie auch nach vielen Stunden noch weiß, was ihr Plan war.
- Beim ersten Start **sucht Nova die wichtigsten Anzeigen** des Spiels (Kalibrierung) und merkt
  sie sich. Mit `/spiel kalibrieren` sucht sie neu.
- **Sicher:** Nova drückt nur etwas, solange **das Spielfenster vorne ist** – wechselst du in ein
  anderes Fenster, hält sie sofort an und wartet. Anhalten jederzeit mit **Strg+Alt+Umschalt+P**,
  dem Stopp-Knopf im Band „Nova spielt …“ oder einfach, indem du **die Maus bewegst**.
  Gefährliche Tasten (z. B. Alt+F4, die Windows-Taste, Strg+C in Manor Lords) sind gesperrt.
- **Nie Online- oder Mehrspieler-Spiele** – das verstößt gegen deren Regeln und wäre unfair.
- Grenzen für Zeit, Kosten und Züge stellst du im Dialog ein (normal: 2 Std./1 €, nachts:
  10 Std./5 €; mit Ollama kostenlos). Während Nova spielt, bleibt der PC wach – danach wie vorher.
- Tipps: Im Spiel „Randloses Vollbild“ einstellen, das Spiel nicht als Administrator starten,
  den Bildschirm nicht sperren lassen. Am besten mit einem Modell, das Bilder sieht
  (z. B. Claude Sonnet/Haiku oder DeepSeek Flash). Nur unter Windows.

## 0.10.2 – 2026-11-08

- **Zweite Korrektur für Claude:** Nach 0.10.1 kam bei Claude noch die Meldung „too many
  optional parameters“. Claude hat neben der Zahl der Werkzeuge noch eine zweite Grenze –
  Nova hält jetzt beide ein. Sollte Claude in Zukunft eine neue Grenze einführen, versucht
  Nova es automatisch noch einmal auf einfachere Weise, statt mit einem Fehler aufzuhören.

## 0.10.1 – 2026-11-08

- **Wichtige Korrektur für Claude:** Seit den neuen Werkzeugen (Bilder erstellen, Live-Sehen)
  antwortete Claude nur noch mit „Fehler vom Modell … Too many strict tools“. Das ist behoben –
  Claude antwortet wieder normal. (DeepSeek und Ollama waren nicht betroffen.)

## 0.10.0 – 2026-11-08

**Dein Handy als Kamera**
- Keine Webcam am PC? Dann nimm dein Handy: `/sehen handy` eingeben (oder in der App im
  Band „Nova sieht zu“ auf **„Handy-Kamera …“** tippen). Nova zeigt einen **QR-Code** –
  mit der Handy-Kamera scannen, „Kamera starten“ antippen, Kamera erlauben. Fertig.
- Klappt mit **iPhone und Android**, ohne App aus dem Store. Die Kamera-Seite kannst du auf
  den Startbildschirm legen; zum Koppeln geht dann auch der 8-stellige Code.
- Das Bild geht **direkt im Heim-WLAN** vom Handy zum PC. Beim Verbinden hilft ein
  Vermittlungsdienst, der aber nichts mitlesen kann – alles ist verschlüsselt.
- Es gelten dieselben Regeln wie bei Live-Sehen: Erlaubnis, „Nova sieht zu“ (auch am
  Handy), Pause/Aus beenden die Handy-Kamera sofort, Kostengrenze.
- Tipps: Handy und PC im selben WLAN, Handy ans Ladekabel, Bildschirm anlassen. Fragt
  Windows nach der Firewall, „Private Netzwerke“ erlauben.
- Ganz neu – bitte ausprobieren und Bescheid sagen, ob es bei dir verbindet.

## 0.9.0 – 2026-11-08

**Live-Sehen: Nova sieht mit**
- Auf Wunsch schaut Nova auf deinen **Bildschirm** und – in der App – durch deine **Webcam**.
  Ein schnelles „Auge“ auf deinem PC merkt in Sekundenbruchteilen, wenn sich etwas tut
  (z. B. eine Fehlermeldung, ein neues Fenster, neuer Text), und weckt Nova nur, wenn es
  wichtig ist. Sie meldet sich dann im Chat (oder per Stimme im Jarvis-Modus).
- Einschalten: Schalter in der Seitenleiste oder `/sehen an` (`/sehen aus`, `/sehen pause`,
  `/sehen bildschirm|webcam|beides`). Beim ersten Mal fragt Nova um Erlaubnis – und wieder,
  wenn du das Gehirn wechselst.
- Solange sie hinschaut, siehst du immer das Band **„Nova sieht zu“**. Pause: F4 in der App
  oder **Strg+Alt+Umschalt+S** überall. Du kannst auch sagen „Schau weg“.
- **Privat bleibt privat:** Passwortfelder, Passwort-Manager, private Browserfenster und Novas
  eigenes Fenster sieht sie nicht; Kontonummern und Schlüssel werden unkenntlich gemacht.
  Was sie sieht, kommt nicht ins Langzeitgedächtnis und wird nicht gespeichert.
- **Kosten im Griff:** standardmäßig höchstens 20 Weckungen und 0,30 € pro Stunde
  (einstellbar unter `[sehen]`). Mit Ollama kostenlos.
- Gut zu wissen: Das Bildschirm-Sehen gibt es (vorerst) nur unter Windows. Bitte probier es
  aus und sag Bescheid, wenn etwas nicht klappt – es ist ganz neu.

## 0.8.1 – 2026-11-08

- **AFK-Modus: eigenes Budget.** Im Dialog „Ich bin weg“ kannst du jetzt unter „Eigener“
  jeden Betrag eintragen (z. B. 0,30 €) – praktisch mit Claude, wo 1 € schnell zu viel ist.
  Nova merkt sich deinen letzten Betrag.
- Kleinere Beträge zur schnellen Auswahl: 0,10 €, 0,25 €, 0,50 € und 1 €.
- Auch per Befehl (`/afk 0,30€ recherchiere …`) oder einfach gesagt („Ich bin weg,
  höchstens 30 Cent“).

## 0.8.0 – 2026-11-08

**Neues kostenloses Gehirn: Ollama**
- Neben Claude und DeepSeek gibt es jetzt **Ollama**: Die KI läuft direkt auf deinem PC –
  **ohne Schlüssel, ohne Kosten**, und deine Gespräche verlassen den Rechner nicht.
- Einrichten in **„Gehirn & Schlüssel“ → „Ollama“**: Nova zeigt, ob Ollama läuft, welche
  Modelle du hast, und lädt empfohlene Modelle per Knopfdruck herunter (mit Fortschritt).
  Ollama selbst installierst du einmal von ollama.com – der Knopf dafür ist direkt dort.
- Im Terminal: `/gehirn ollama`, `/ollama` (Status) und `/ollama laden <modell>`.
- Empfehlung: `qwen3.5:4b` (ca. 3–4 GB, kann Werkzeuge benutzen und Bilder sehen). Für
  stärkere PCs: `qwen3.5:9b`.
- Gut zu wissen: Lokale Modelle sind schwächer als Claude oder DeepSeek, und wie schnell sie
  antworten, hängt von deinem PC ab (mindestens 8 GB Arbeitsspeicher, mit Grafikkarte deutlich
  schneller). Kann ein Modell keine Werkzeuge benutzen oder keine Bilder sehen, sagt Nova dir das.

## 0.7.0 – 2026-11-08

**Bilder zeigen – Nova sieht mit**
- Du kannst Bilder in den Chat einfügen (**Strg+V**), ins Fenster ziehen oder über die
  **Büroklammer** auswählen – bis zu 10 pro Nachricht, auch ohne Text. Nova sieht sie und
  kann dir z.B. Fehlermeldungen, Fotos oder Bildschirmausschnitte erklären.
- Im Terminal geht das mit `/bild <Pfad>` oder indem du ein Bild hineinziehst.
- Klappt mit Claude und DeepSeek Flash direkt; bei DeepSeek V4 Pro schaut sich Flash das
  Bild kurz an und beschreibt es.
- Auch ihre eigenen Bildschirmfotos sieht Nova jetzt wirklich (nicht nur den Dateinamen).

**Bilder erstellen lassen – kostenlos**
- Sag einfach „Mal mir …“. Nova erstellt das Bild über **AI Horde** (kostenlos, ohne
  Anmeldung, manchmal mit etwas Wartezeit) und zeigt es direkt im Chat. Gespeichert wird es
  im Arbeitsordner unter `bilder/`.
- Schneller geht es optional mit einem kostenlosen **Cloudflare**-Konto – die Anleitung steht
  in „Gehirn & Schlüssel“ unter „Bilder“.
- Bitte keine persönlichen Daten in Bildbeschreibungen: Bei AI Horde werden sie öffentlich
  geteilt.

**Feedback & Bewertung**
- Neuer Knopf **„Feedback & Bewertung“** (und `/feedback`): Sterne vergeben, Lob, Ideen oder
  Fehler beschreiben, Bilder anhängen – und mit „Jetzt senden“ direkt an den Entwickler.
- Nach etwa einer Stunde Nutzung und danach alle paar Tage fragt Nova einmal freundlich
  nach. Das kannst du einfach wegklicken.
- Ohne Internet wird dein Feedback gespeichert und später automatisch nachgeschickt.

## 0.6.1 – 2026-11-08

- **Verknüpfungen bleiben nach einem Update richtig:** Hast du die App auf den Desktop
  oder in die Taskleiste gezogen, zeigt das Symbol nach einem Update jetzt weiter auf
  die neue Version. Bisher „wanderte“ es mit der alten Version in den Sicherungsordner
  „versionen“ – und ließ sich dann nicht mehr richtig öffnen.
- Symbole, die schon falsch zeigen, repariert Nova beim ersten Start der neuen Version
  von selbst. Wird trotzdem einmal eine alte gesicherte Version gestartet, öffnet Nova
  stattdessen die aktuelle.
- **Versionsnummer überall sichtbar:** im Fenstertitel, oben im Terminal, in der
  Seitenleiste – und bei der .exe unter Rechtsklick → Eigenschaften → Details.
- Klappt ein Update einmal nicht (z.B. weil der Virenscanner die neue Datei
  festhält), sagt Nova dir das beim nächsten Start – statt still die alte Version
  weiterlaufen zu lassen. Diese Version versucht sie dann nicht immer wieder von
  selbst, sondern erst, wenn du `/update` eingibst. Die bisherige Version bleibt
  dabei immer erhalten.

## 0.6.0 – 2026-11-08

**Schnell oder gründlich – du bestimmst, wie Nova denkt**
- Im Fenster **„Gehirn & Schlüssel“** kannst du jetzt das **Modell** und die
  **Denk-Tiefe** wählen – für Claude und für DeepSeek.
  - Claude: Opus 5.5 (stark), Sonnet 5.5 (schnell), Haiku 5.5 (blitzschnell und sehr
    günstig) und Fable 5.1 (das stärkste, aber langsamer und teurer).
  - DeepSeek: Flash (schnell, extrem günstig) und V4 Pro (stärker).
  - Denk-Tiefe von „schnell“ bis „maximal“. Denkt dir Claude zu lange nach? Stell
    auf „schnell“ oder „ausgewogen“.
  - Bei jedem Modell steht, wie schnell es ist und was es ungefähr kostet (in Euro).
- Du kannst es Nova auch einfach sagen: „Denk schneller“, „Nimm Sonnet“ – oder im
  Chat `/modell` und `/denken` eingeben. Das Gespräch läuft beim Wechsel weiter.
- DeepSeek hat seine alten Modellnamen abgeschaltet – Nova stellt automatisch auf
  die neuen um. Die Kosten-Anzeige rechnet jetzt mit dem Preis des gewählten Modells.

**Dazwischenreden und Warteschlange**
- Du kannst schreiben, während Nova noch arbeitet: Die Nachricht kommt in die
  **Warteschlange** und ist danach dran. Mit **Strg+Enter** (oder „Jetzt“) unterbrichst
  du Nova und sie kümmert sich sofort um die neue Nachricht.
- „Stopp“ hält an – wartende Nachrichten landen wieder im Eingabefeld, nichts geht verloren.

**AFK-Modus: „Ich bin mal weg“**
- Sag Nova „Ich bin jetzt AFK“ (oder drück „Ich bin weg“, oder `/afk` mit einem
  Auftrag) – dann arbeitet sie allein weiter, so wie du es nach allem, was sie über
  dich weiß, wollen würdest.
- Sicher: In der Zeit liest und recherchiert sie und legt neue Dateien im
  Arbeitsordner an. Sie **löscht, überschreibt, verschickt und startet nichts** –
  solche Schritte schreibt sie dir als **Vorschlag** auf. Mit Zeit- und Kosten-Grenze.
- Wenn du zurück bist (einfach eine Nachricht schreiben), bekommst du einen Bericht:
  was erledigt ist, welche Vorschläge auf dich warten und welche Fragen sie hat.

**Außerdem**
- Anzeige **„Auf dem neuesten Stand“** in der Seitenleiste – mit „Jetzt prüfen“.
- Fragt Nova gerade etwas („Darf ich …?“) und du lädst das Fenster neu oder öffnest
  ein zweites, siehst du die Frage dort wieder.
- Wird etwas abgebrochen, während Nova auf ein „Ja“ wartet, gilt das immer als „Nein“.
- Im Sprachmodus versteht Nova Abschiede („Tschüss Nova“, „Danke, ciao“) und erledigt
  eine gerade gegebene Bitte trotzdem noch.
- Neuer Schalter **„Gesprochenes sofort senden“**: Nach Mikrofon/F2 geht der Text
  gleich ab, ohne Enter.
- **Stützräder**: Im Zustand „teilweise“ öffnet ein Klick jetzt eine Auswahl
  (anlegen oder abnehmen) – vorher ließen sie sich scheinbar nicht abnehmen.

## 0.5.1 – 2026-11-08

- Die Beispiele im Fenster „Über mich“ (Name, Alter, Wohnort …) sind jetzt allgemein
  und enthalten keine persönlichen Angaben mehr. Deine eigenen Einträge bleiben
  unverändert.

## 0.5.0 – 2026-11-08

**Nova hat jetzt ein Gesicht: eine leuchtende Sphäre**
- Groß auf dem Startbildschirm (antippen = Jarvis-Modus), klein in der Seitenleiste
  und neben jeder Antwort. Sie **lebt mit**: atmet ruhig, kreist beim Nachdenken,
  bekommt einen Ring, wenn sie arbeitet, pulsiert beim Schreiben und Vorlesen,
  folgt deiner Stimme, wenn du ins Mikrofon sprichst, und leuchtet bei einer
  Rückfrage gelb.
- Sag Nova einfach, wie ihre Sphäre aussehen soll: „Mach deine Sphäre orange“,
  „beweg dich lebhafter“ oder „zeig lieber deinen Buchstaben“.

**Einrichtung direkt in der App**
- Neues Fenster **„Gehirn & Schlüssel“**: DeepSeek oder Claude auswählen, Schlüssel
  einfügen, „Prüfen & speichern“ – mit Anleitung, wo es den Schlüssel gibt, und
  klaren Meldungen (z.B. „Guthaben leer“ mit Knopf zum Aufladen). Öffnet sich beim
  ersten Start von selbst; später über die Karte „Gehirn“.
- Knopf **„Terminal-Version öffnen“** in der Seitenleiste.

**Repariert**
- Ist für das eingestellte Gehirn kein Schlüssel da, aber für das andere schon, nimmt
  Nova automatisch das mit Schlüssel (z.B. DeepSeek statt Claude).
- Beim Speichern einer Einstellung konnte unter Windows die Datei `settings.toml`
  kaputtgehen („invalid character '\r'“) – behoben, und kaputte Dateien repariert
  Nova beim Start selbst.
- Ein in den Chat kopierter Schlüssel ist nie mehr in voller Länge zu sehen.
- Meldungen mit echten Umlauten, flüssigere Fenster.

## 0.4.3 – 2026-11-08

- **Die App verschwindet nicht mehr still.** Stürzt das App-Fenster ab oder bleibt es
  leer, sagt Nova dir Bescheid und öffnet sich auf Wunsch im Browser-Fenster. War es
  beim letzten Mal abgestürzt, bietet sie das gleich beim nächsten Start an.
- Das App-Fenster speichert seine Daten jetzt in einem lokalen Ordner (statt auf dem
  Desktop bzw. in OneDrive, wo es Probleme machen konnte).
- Auch „KI-App.exe.exe“ (passiert leicht, wenn Windows die Endungen ausblendet) startet
  als App und findet beim Update die richtige Datei.
- Jede neue Version wird vor der Veröffentlichung auf einem echten Windows gestartet –
  nur wenn das Fenster aufgeht, wird sie veröffentlicht.

## 0.4.2 – 2026-11-08

- **KI-App.exe startet auch mit anderem Namen.** Lädt man sie zweimal herunter, nennt
  Windows sie „KI-App (1).exe“ – dann blieb das Fenster aus. Jetzt egal, und auch der
  Updater findet seine Datei.
- **Nie mehr still verschwinden:** Kann sich das App-Fenster nicht öffnen, sagt Nova es
  dir und bietet an, sie im Browser-Fenster zu öffnen. Was schiefging, steht in
  `logs\ki.log` (harte Abstürze in `logs\absturz.log`).
- **Feinschliff der App:** Jarvis-Ansicht mit zwei offenen Fenstern (nur eins liest vor),
  Tour passt sich an große Schrift und schmale Fenster an, Scrollen, Fokus nach dem
  Speichern, Schlüssel-Fehler werden klarer angezeigt.
- Jarvis fängt nach „Chat-Modus“ nichts Neues mehr an.

## 0.4.1 – 2026-11-08

- **KI-App.exe startet wieder.** Sie brach beim Öffnen mit einer Fehlermeldung
  („NoneType … isatty“) ab – behoben.
- **Schlüssel einfach im Chat einfügen** – in der App und im Terminal: Kopier deinen
  DeepSeek-Schlüssel (`sk-…`) oder Claude-Schlüssel (`sk-ant-…`) in das Eingabefeld
  und drück Enter. Nova erkennt, wofür er ist, probiert ihn kurz aus, speichert ihn
  und schaltet das passende Gehirn ein. Der Schlüssel wird nie an die KI geschickt
  und nur gekürzt angezeigt.
- **Verständliche Meldungen**, wenn der Schlüssel nicht geht: falsch kopiert,
  Guthaben leer (mit Hinweis, wo du aufladen kannst) oder keine Internetverbindung.
- `/gehirn` zeigt, welches Gehirn aktiv ist, und wechselt zwischen DeepSeek und
  Claude. `/terminal` öffnet aus der App die Terminal-Version – eine Datei für beides.
- Ein in der App eingetragener Schlüssel hat jetzt Vorrang vor einem alten Schlüssel,
  der irgendwo in Windows hinterlegt ist.

## 0.4.0 – 2026-11-07

**Die KI als App**
- Neu: die KI als **eigenes Programm** mit eigenem Fenster und Symbol in der
  Taskleiste – kein Browser. Starten mit **start-app.bat** oder **KI-App.exe**.
  Das Terminal (`start.bat` bzw. `KI.exe`) gibt es weiterhin – dieselbe KI,
  dasselbe Gedächtnis.
- In der App: Antworten mit Überschriften, Listen, Tabellen und Codeblöcken (mit
  Kopier-Knopf), Werkzeug-Schritte und Agenten übersichtlich, Rückfragen als Knöpfe
  („Einmal erlauben“, „Immer erlauben“, „Nein“), ein **Stopp-Knopf**, ein
  **Mikrofon-Knopf** (halten oder klicken, F2 geht auch) und eine Seitenleiste mit
  Kosten, Gedächtnis, Updates, Autostart und dem Schalter „Alles erlauben“.
- `/app` wechselt aus dem Terminal in die App, `/verknuepfung` legt ein Symbol auf
  den Desktop. Wer immer die App will: `oberflaeche = "app"` unter `[ki]`.

**Charakter & Profil**
- Wähle, wie Nova sein soll: **freundlich, sachlich, Butler (Jarvis-Stil),
  Mentor, bester Kumpel, kreativ oder Motivations-Coach** – und bearbeite die
  Persönlichkeit danach frei. Stil einstellbar: du/Sie, kurz oder ausführlich,
  wie viel Humor, mit oder ohne Emojis.
- **Über mich:** Trag ein, was Nova über dich wissen soll (Name, wie sie dich
  nennen soll, Hobbys, Projekte, was dir wichtig ist, was sie nie tun soll).
- In der App unter „Charakter & Profil“ (auch Werte und Gedächtnis ansehen,
  ergänzen und löschen), im Terminal mit `/charakter`, `/stil`, `/ueber-mich`,
  `/werte bearbeiten`. Mit **`/neu`** beginnt ein neues Gespräch, in dem alles
  gleich gilt.

**Jarvis-Modus: einfach mit Nova reden – live**
- Ein Knopf (oder `/jarvis`) und du redest einfach mit ihr, ganz ohne Tippen.
  Zurück zum Chat: „Chat-Modus“ sagen oder den Knopf drücken.
- Nova **schreibt mit, während du sprichst** (offline, ohne Kosten), und legt
  schon nach einer **kurzen Sprechpause** los. Sie **spricht ab dem ersten
  fertigen Satz**, statt auf die ganze Antwort zu warten.
- **Du kannst sie jederzeit unterbrechen** – sie hört sofort auf zu reden und hört
  dir zu. Sagst du kurz nach deiner Frage noch etwas („… in Berlin“), nimmt sie
  das mit dazu.
- Rückfragen („Darf ich die Datei ändern?“) beantwortest du einfach mit „ja“,
  „immer“ oder „nein“.
- Beim ersten Mal lädt sie dafür einmalig ein deutsches Sprachmodell (~50 MB).
  Ganz ohne Wartezeit wie bei Gemini geht es nicht, weil DeepSeek und Claude nur
  Text verstehen – aber meist antwortet sie nach 1–2 Sekunden.

**Nova gestaltet die App, Tutorial, Stützräder**
- Sag Nova, wie die App aussehen soll („mach alles grün“, „größere Schrift“,
  „eckige Knöpfe“) – sie ändert es sofort. `/aussehen zuruecksetzen` holt das
  Original zurück.
- **Tutorial:** Nova stellt sich vor und zeigt dir an Beispielen, was sie kann
  (`/tutorial` oder Knopf „Tour“).
- **Stützräder** an/aus direkt im Programm: an = sie fragt vor Änderungen und
  bleibt im Arbeitsordner; aus = sie darf am ganzen PC alles ohne zu fragen
  (automatische Starts fragt sie trotzdem).

**Neuer Name: NOVA**
- Die KI heißt jetzt **Nova** – **N**eugierige, **O**ffene, **V**ernetzte
  **A**ssistenz. Wer noch „Aria“ eingestellt hatte, bekommt den neuen Namen
  automatisch. Mit `/name` kannst du ihr jederzeit einen anderen Namen geben,
  z.B. `/name MAX = Mein Assistent X`.

## 0.3.2 – 2026-11-07

- **Einmal zustimmen reicht:** Bei jeder Rückfrage kannst du jetzt **a** eingeben
  („ab jetzt immer“). Dann macht die KI alles durch, ohne noch einmal zu fragen –
  dauerhaft, auch nach einem Neustart. Ein- und ausschalten geht auch mit
  `/erlauben alles` und `/erlauben fragen`.
- Die `start.bat` eines Spiels oder Projekts löst keine „KI startet sich selbst“-
  Rückfrage mehr aus – nur noch die `start.bat` der KI.

## 0.3.1 – 2026-11-07

- `/autostart` findet jetzt auch ein Hintergrund-Skript, das genau **dieses**
  Fenster geöffnet hat (der typische „Wächter“, der die KI alle paar Minuten neu
  startet), und die KI sagt beim Start Bescheid, wenn so ein Skript sie geöffnet hat.
- Nachschauen und Entfernen (z.B. „schau in der Aufgabenplanung nach und lösch
  den Eintrag“) läuft ohne Alarm-Rückfrage – nur das Einrichten fragt nach.
- Ein abgestürztes oder geschlossenes Fenster sperrt den nächsten Start nicht mehr.
- Bricht die Verbindung zu Claude mitten in einer Antwort ab, stürzt die KI nicht
  mehr ab, sondern versucht es neu oder sagt Bescheid.
- Strg+C behält alles, was schon fertig ist – die KI weiß danach noch, was sie
  getan hat. Auch Strg+C beim Vorlesen schließt die KI nicht mehr.
- Agenten liefern immer einen Abschlussbericht, und der wird nicht mehr gekürzt.

## 0.3.0 – 2026-11-07

**Öffnet sich nicht mehr von selbst**
- Neuer Befehl `/autostart`: zeigt alles, was die KI automatisch startet
  (Aufgabenplanung, Autostart, Hintergrund-Skripte), und stellt es mit
  `/autostart entfernen` ab. Außerdem siehst du, wer sie zuletzt gestartet hat.
- Die KI richtet keinen automatischen Start mehr ein und startet sich nicht selbst
  neu, ohne dich ausdrücklich zu fragen – auch wenn „alles erlauben“ an ist.
- Es öffnet sich nur noch ein KI-Fenster; ein zweiter Start schließt sich still.
- Wird die KI unerwartet automatisch gestartet, sagt sie dir das gleich zu Beginn.

**Hängt nicht mehr**
- Bricht die Verbindung zu Claude/DeepSeek ab, wartet sie nicht mehr bis zu
  10 Minuten, sondern versucht es nach kurzer Zeit neu.
- „denkt nach (12 s)“ zeigt, dass sie arbeitet.
- **Strg+C** hält nur die laufende Antwort an – die KI bleibt offen und du kannst
  gleich weiterschreiben.

**Arbeitet durch, mit Agenten und Selbstkontrolle**
- Am Schritt-Limit macht sie von selbst weiter (bis zu 3-mal, einstellbar), statt
  nach „weiter“ zu fragen.
- Große Aufgaben verteilt sie auf **Agenten** mit frischem Kopf: „recherche“
  (sucht und fasst zusammen), „helfer“ (erledigt eine Teilaufgabe), „prüfer“
  (sucht kritisch nach Fehlern). Deine Werte gelten auch für die Agenten.
- Bevor sie größere Arbeiten als fertig meldet, prüft sie sie selbst (z.B. Code
  ausführen) und lässt Wichtiges von einem Prüfer-Agenten gegenchecken.

## 0.2.0 – 2026-11-07

**Sprechen per F2**
- F2 gedrückt **halten** und sprechen – loslassen, fertig.
- Oder F2 **kurz drücken**: „Mikrofon AN“ erscheint, du sprichst so lange du willst,
  nochmal F2 beendet die Aufnahme (Esc bricht ab).
- Der erkannte Text landet in der Eingabezeile – kurz prüfen, dann Enter.
- Einrichten mit `/sprache einrichten` (installiert alles Nötige). Erkennung über
  Google (online, kostenlos) oder – falls installiert – offline mit Whisper.

**Automatische Updates**
- Einmal am Tag schaut die KI im GitHub-Repo nach einer neuen Version, erklärt dir,
  was neu ist, und installiert sie (einstellbar unter `[update]`).
- Jede alte Version wird vorher gesichert: `/versionen` zeigt sie, `/zurueck <Nr>`
  holt eine zurück. `/update` schaut sofort nach.
- Deine Daten und Einstellungen (`.env`, `settings.toml`, `persona.md`, `werte.md`,
  Gedächtnis, Arbeitsordner) fasst ein Update nie an.

**Programmieren klappt wieder**
- Die KI hört nicht mehr nach 25 Schritten stumm auf und vergisst nicht mehr alles,
  was sie gerade gelesen hat. Am Schritt-Limit sagt sie Bescheid – schreib „weiter“.
- Lange Dateien liest sie abschnittsweise, große Dateien schreibt sie in Teilen.
- Wenn Claude eine Anfrage ablehnt, bleibt die Sitzung trotzdem benutzbar.

**Windows**
- Keine Abstürze mehr wegen Umlauten in Befehlsausgaben („charmap codec“).
- Programme, die die KI im Hintergrund startet, lassen sie nicht mehr hängen.
- KI.exe findet `.env` und `config\settings.toml` wieder; `/status` zeigt, welche
  Dateien sie liest.

## 0.1.0 – 2026-10-03

- Erste Version: lernfähiger Assistent mit Claude oder DeepSeek, Gedächtnis,
  Werten, Internet, Dateien, Shell und PC-Steuerung.
