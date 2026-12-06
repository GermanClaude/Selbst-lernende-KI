# Übergabe: Pflicht-Benutzername & All-Time-Users (Aufgabe B)

> **Status (04.12.2026): Unterbau vorbereitet, NOCH NICHT verdrahtet/ausgeliefert.**
> Owner-Entscheidung „Nur vorbereiten": der eigenständige Teil ist gebaut und getestet; die
> Verdrahtung in `server.py`/Controller, das Neu-Ausrollen des Apps-Skripts und der Codegenerator-Tab
> gehen an Novas eigenen Dev-Lauf (weil `server.py` gerade unfertige Nacht-Arbeit enthält und der
> Codegenerator ein separates Werkzeug außerhalb dieses Repos ist).

## Ziel (Owner-Wunsch)

Jeder Nova-Nutzer (gratis **und** Premium) wählt beim ersten Start einen **pseudonymen Benutzernamen**
(ausdrücklich **kein Klarname**), der **global eindeutig** ist. Benutzername + **Geräte-Kennung** gehen
an den Entwickler – automatisch, **auf allen Geräten, nicht abschaltbar** (Owner: „ich finde es fair").
Im **Codegenerator** entsteht ein Reiter **„All-Time-Users"**: alle Nutzer mit Benutzername + Geräte-ID,
filterbar nach Premium-Status und -Stufe (z. B. „Allrounder-Paket"), mit **Gesamt-Nutzerzahl**,
**Nutzungszeit** (gesamt + je Nutzer) und **Bewertungs-Status** (hat der Nutzer schon bewertet?). Offenlegung
in den **Nutzungsbedingungen** + der **Datenschutzerklärung**.

## Schon fertig (in diesem Repo, getestet – 19 Tests grün)

- **`assistant/benutzername.py`** – reine Logik, Netzzugriff einspeisbar:
  - `normalisieren` / `gueltig` – Form prüfen (3–24 Zeichen, erlaubt `A–Z a–z 0–9 . _ -` und Umlaute,
    keine Leerzeichen; freundliche deutsche Meldungen).
  - `namens_hash(name)` – **Datenschutz:** zum Prüfen verlässt nur der **SHA-256-Hash** (groß/klein-egal)
    des Namens das Gerät, nie der lesbare Name.
  - `frei_pruefen(config, name)` – schneller **GET**-Vorabcheck (`?aktion=name_frei&nh=…`).
  - `reservieren(root, config, name)` – verbindlicher **POST** (`aktion=name_reservieren`, sendet nur
    Hash + Geräte-ID); der Server sperrt dabei unter Lock → kollisionssicher.
  - `waehlen(root, config, name)` – Form prüfen → reservieren → lokal speichern, in einem Schritt. Gibt
    `(ok, meldung, name)`. Vergebener Name → `meldung = "Den Benutzernamen gibt es schon, bitte waehle
    einen anderen."`; **„unbekannt"** (Server offline / Aktion noch nicht ausgerollt) **gilt als frei**,
    damit der Erststart offline nicht hängen bleibt.
  - `lesen` / `setzen` / `vorhanden` – lokal in `data/benutzername.json`.
- **`assistant/telemetrie.py`** – `_nutzlast` trägt jetzt zusätzlich **`benutzername`** (verschlüsselt wie
  der Rest; lesbar nur im Codegenerator). **Geräte-ID, Stufe, Nutzungszeit (`nutzung_min`), Bewertungs-
  Status (`rezensiert`), Version/OS** sind dort **schon** enthalten.
- **`packaging/nova-feedback.gs`** – drei Ergänzungen (als Vorlage; bei Google neu veröffentlichen):
  - `doGet aktion=name_frei` → `nameFrei(nh)`,
  - `doPost aktion=name_reservieren` (unsigniert wie Telemetrie, **im vorhandenen Lock**) → `nameReservieren(nh, geraet)`,
  - Blatt **„Namen"** (`NAMEN_SPALTEN = ['Hash','Geraet','Erstellt']`) – speichert **nur Hashes**, nie den
    lesbaren Namen. Wird automatisch angelegt.
- **`tests/test_benutzername.py`** – Form, Hash, Speicher, GET/POST (frei/vergeben/unbekannt), `waehlen`.

## Was noch fehlt (3 Stellen)

### 1. `server.py` / `controller.py` – Erststart-Abfrage + „Pflicht" (nicht abschaltbar)

Beim Start prüfen: `benutzername.vorhanden(root)`. Wenn nein → Benutzernamen erfragen und so lange
blockieren, bis einer steht (das ist die „Pflicht").

- **Variante A (empfohlen, OHNE neue Route):** im Chat fragen „Wie möchtest du von Nova genannt werden?
  (Fantasiename, kein Klarname)". Die nächste Nutzer-Nachricht als Kandidat nehmen:
  `ok, meldung, name = benutzername.waehlen(root, config, kandidat)`. Bei `ok=False` die `meldung` zeigen
  und erneut fragen; bei `ok` normal weiter. Nutzt den vorhandenen Chat-Weg, keine `server.py`-Änderung.
- **Variante B (eigener Fenster-Dialog):** neue Route `POST /api/benutzername {name}` → `waehlen(...)` →
  `{ok, meldung, name}`; Overlay nutzt zusätzlich `GET …?name=` → `frei_pruefen` für die Live-Anzeige
  („frei"/„schon vergeben") beim Tippen. `/api/state` bekommt `braucht_benutzername: bool`.

**„Nicht abschaltbar":** Der Ping, der `benutzername` + `geraet` meldet, muss **unabhängig von der
freiwilligen Opt-in-Telemetrie** laufen. Sauberste Trennung (empfohlen): ein **eigener Pflicht-Ping**
(nur `benutzername`, `geraet`, `stufe`, `nutzung_min`, `rezensiert`, `version`, `os` – verschlüsselt),
getrennt von der freiwilligen Telemetrie (die zusätzlich Spitzname + Sicherheits-Markierungen sendet und
abschaltbar bleibt). So bleibt das bestehende `/mitteilen`-Opt-in unberührt und rechtlich klar abgrenzbar.
Alternativ Telemetrie-Standard auf AN und nur noch Spitzname/Flags über `/mitteilen aus` abschaltbar.

### 2. Apps-Skript neu ausrollen

Die drei Ergänzungen stehen schon in `packaging/nova-feedback.gs`. Zu tun: deine **Google-Kopie**
aktualisieren und neu veröffentlichen (*Bereitstellen → Bereitstellungen verwalten → Bearbeiten → Neue
Version → Bereitstellen* – die Adresse bleibt gleich). Das Blatt „Namen" legt das Skript selbst an.

### 3. Codegenerator – Reiter „All-Time-Users"

Die Daten kommen **schon**: `aktion=nutzer` (signiert) liefert die verschlüsselten Blöcke; der
Codegenerator entschlüsselt sie mit dem privaten Schlüssel. Jeder Block hat jetzt zusätzlich
`benutzername`. Vorhandene Felder: `geraet`, `kennung`, `stufe`, `nutzung_min`, `rezensiert`, `version`,
`os`, `name` (Profil-Spitzname), `flags`.

Tab bauen:
- Liste aller Nutzer: **Benutzername + Geräte-ID** (+ Stufe).
- **Filter** nach Stufe (gratis/premium) und Premium-Paket (`stufe`, z. B. „Allrounder").
- **Gesamt-Nutzerzahl** = Anzahl eindeutiger `geraet`.
- **Nutzungszeit**: Summe aller `nutzung_min` (gesamt) + je Nutzer („wie lange die App offen war").
- **Bewertungs-Status**: `rezensiert` je Nutzer; Verknüpfung zu Rezensionen über `kennung`/`geraet`
  (Reiter „Benachrichtigungen"/„Rezensionen").
- **Entdoppeln** wie bei `bewertungen()`: pro `geraet` den **neuesten** Block nehmen (es gibt mehrere Pings
  pro Gerät; der letzte zählt). Summen über die neuesten Blöcke bilden.

## DSGVO-Hinweis (ehrlich, keine Absage)

Pflicht + „nicht abschaltbar" kippt das heutige, bewusst freiwillige Design (`DATENSCHUTZ.md` §2 sagt
aktuell „kein Tracking"). Für EU-Nutzer stützt man das üblicherweise auf **berechtigtes Interesse**
(Art. 6 Abs. 1 lit. f DSGVO) + **klare Offenlegung**; **Auskunft (Art. 15), Widerspruch (Art. 21) und
Löschung (Art. 17)** bleiben dem Nutzer trotz AGB-Klausel. Pseudonym (kein Klarname) und **nur ein Hash
zum Prüfen** halten die Belastung gering und sind die richtige Linie. Für ernsten/kommerziellen Einsatz
anwaltlich prüfen lassen (wie die Vorlagen in ToS/Datenschutz ohnehin raten).

## Rechts-Text zum Einfügen (ERST wenn das Feature live ist)

### `NUTZUNGSBEDINGUNGEN.md` – neuer Abschnitt (z. B. als neuer §3, Rest nachnummerieren)

> ## 3. Pseudonymer Benutzername & Nutzerübersicht
>
> Beim ersten Start wählst du einen frei erfundenen **Benutzernamen** (ein **Pseudonym** – bitte
> **keinen Klarnamen**). Dieser Benutzername und eine technische **Geräte-Kennung** werden an den
> Herausgeber übermittelt, damit dieser seine Nutzer unterscheiden, dir Premium schneller freischalten
> und deine Rückmeldungen zuordnen kann. Das geschieht in **jeder** Version (auch der kostenlosen),
> **automatisch ab dem ersten Start**, und lässt sich **nicht abschalten**. Übermittelt werden **kein
> Klarname, keine E-Mail-Adresse** (außer du gibst sie beim Feedback selbst an) und **keine
> Gesprächsinhalte**. Einzelheiten – auch zu deinen Rechten – stehen in der Datenschutzerklärung.

### `DATENSCHUTZ.md` – drei Änderungen

1. **§2 „Grundprinzip: lokal zuerst"** – den Satz „kein Tracking … keine Analyse deines
   Nutzungsverhaltens" relativieren, z. B.:
   > Ausnahme: ein **pseudonymer Benutzername** und eine **Geräte-Kennung** werden ab dem ersten Start an
   > den Herausgeber übermittelt (siehe 3.9a). Sonst gilt „lokal zuerst" unverändert: kein zentrales
   > Nutzerkonto, keine Werbung, kein Verkauf von Daten, keine Analyse von Gesprächsinhalten.

2. **Tabelle 3.8** – neue Zeile:
   > | **Benutzername & Nutzerübersicht (ab Erststart, Pflicht)** | an Herausgeber | pseudonymer Benutzername (zum Prüfen nur als **Hash**) + Geräte-Kennung, Stufe, Nutzungszeit, Bewertungs-Status, Version/OS – **verschlüsselt**; **nicht abschaltbar** |

3. **Neuer Abschnitt 3.9a** (direkt nach 3.9):
   > ### 3.9a Pseudonymer Benutzername & Nutzerübersicht (Pflicht)
   >
   > Ab dem ersten Start übermittelt Nova einen von dir gewählten **pseudonymen Benutzernamen** und eine
   > technische **Geräte-Kennung** an den Herausgeber – in jeder Version und **ohne Abschaltmöglichkeit**.
   > Zweck: Nutzer unterscheiden, Premium zuordnen/freischalten, Rückmeldungen zuordnen, Nutzungsumfang
   > verstehen. Mitübermittelt werden **Stufe, Nutzungszeit, Bewertungs-Status, Version/Betriebssystem** –
   > **kein Klarname, keine E-Mail, keine Gesprächsinhalte**. Zur Prüfung der Eindeutigkeit verlässt nur ein
   > **Hash** des Namens dein Gerät, nie der lesbare Name. Alle Daten werden **auf deinem Gerät
   > verschlüsselt** (öffentlicher Schlüssel des Herausgebers); lesbar sind sie allein für den Herausgeber.
   > **Rechtsgrundlage:** berechtigtes Interesse (Art. 6 Abs. 1 lit. f DSGVO) an einer funktionierenden
   > Nutzerverwaltung und Missbrauchsabwehr. Deine Rechte (Auskunft, Widerspruch, Löschung – §8) bleiben
   > bestehen; wende dich an den Verantwortlichen (§1).

---

*Vorbereitet von Claude Opus 4.8 am 04.12.2026. Dateien: `assistant/benutzername.py`,
`tests/test_benutzername.py`, `assistant/telemetrie.py`, `packaging/nova-feedback.gs`.*
