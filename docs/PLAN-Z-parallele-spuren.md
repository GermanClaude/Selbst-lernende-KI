# Bauplan Z / Z2 – Parallele Chat-Spuren & In-flight-Kontrolle

> **Status: Dokumentation des IST-Zustands + Härtungsideen. Dieser Plan ändert NICHTS am Code.**
> Z (parallele Spuren) und Z2 (wartende Nachricht bearbeiten / „Halten bis Enter") sind bereits
> ausgeliefert (1.20.0 / 1.21.0 + Backend-Phase). Hier steht, wie es gebaut ist, damit es
> nachvollziehbar bleibt und spätere Erweiterungen sicher darauf aufsetzen.

## Ziel (aus Anfrage 25/26)
- **Z:** Eine **Arbeits-Spur** (lange Aufgaben laufen weiter) **und** eine **Schnell-Spur**
  (Fragen/Suchen) gleichzeitig in **einem** Fenster – kein Abbrechen, kein Neu-Anfangen.
- **Z2:** Tippt man etwas, während Nova arbeitet, landet es in der **Warteschlange**; diese wartende
  Nachricht ist **editierbar** und wird **nicht automatisch** abgeschickt, solange man sie hält –
  erst ein ausdrückliches **Enter** sendet sie (doppelte Bestätigung gegen Versehen).

## IST-Architektur

### Spuren (Z) – Backend
- `AppServer` hält eine Registry **`self.lanes`** = `{spur-id -> AppController}`; Start:
  `self.lanes = {"haupt": self.controller}`.
- **`lane(spur)`** → Controller der Spur (fehlt sie, die Haupt-Spur). **`lane_neu(spur, name)`** legt
  eine Spur an (eigener Controller über `self._factory` mit spur-getaggtem Broadcast), **`lane_liste()`**,
  **`lane_schliessen(spur)`** (die **Haupt-Spur ist unschließbar**). **`spur_aktion(body)`** bedient
  `/api/spur` (neu/liste/schliessen).
- **Token-/Speicher-Deckel:** **`MAX_SPUREN = 3`** (Haupt + 2). `lane_neu` lehnt darüber hinaus ab.
- **Routing:** Anfragen tragen `spur` (GET-Query bzw. POST-Body); der Server wählt den Controller per
  `ctl = server.lane(spur)`. Fehlt `spur`, ist es die Haupt-Spur (Sicher-als-Standard: ein Fenster
  ohne Spuren verhält sich unverändert).

### Spuren (Z) – Event-Tagging & Oberfläche
- Jede Spur sendet Ereignisse über einen **spur-getaggten Broadcast** (`_lane_broadcast(spur)`), sodass
  das Fenster Ereignisse der richtigen Spur zuordnet.
- Frontend (`app.js`): `aktiveSpur` + `spuren`-Map; `handleEvent` leitet **fremde** Spuren in die
  Hintergrund-Leiste, nur die aktive Spur schreibt sichtbar; Spur anlegen/wechseln/schließen;
  `send`/`queue`/`stop`/`history` laufen je Spur (`mitSpur(...)`).

### Globale Dienste genau EINER Spur
AFK, Live-Sehen und Spielmodus sind globale Dienste (greifen auf Mikrofon/Bildschirm/ein Spiel zu) und
gehören **nur der Haupt-Spur** – eine Neben-Spur startet beim Aufbau nur Autospeichern + Werkzeug-Kontext
(`startup_nebenspur`), nicht diese globalen Dienste. So kämpfen nicht zwei Spuren um dieselbe Hardware.

### Sauberes Herunterfahren
- `lane_schliessen` entfernt die Spur aus der Registry und fährt ihren Controller herunter; die
  Haupt-Spur bleibt. Beim App-Ende werden alle Spuren-Controller heruntergefahren.
- Nebenspuren leben nur im Arbeitsspeicher; nach einem Neustart ist ein „toter" Reiter möglich → das
  Fenster springt dann sauber zur Haupt-Spur zurück (seit 1.27.0).

### Warteschlange & Sende-Pfad (Z2)
- Pro Controller: **`self._queue`** (Liste von Items), **`self._front`** (wie viele vorne „sofort"
  sind, z. B. nach Unterbrechen/Rückkehr), **`self._last_qid`** / `self._queue_ids` (fortlaufende IDs).
- **Item-Form:** `{"id", "text", "model_text", "shown", "bilder", "images", "client_id"}`; `held` wird
  bei Bedarf ergänzt. `shown` ist der Anzeigetext (Schlüssel maskiert über `_mask_key`).
- **Einreihen (`submit`):** arbeitet Nova noch (oder AFK/`interrupt`), kommt die Nachricht in die
  Warteschlange – bei Unterbrechen/Rückkehr vorne (`insert(self._front, …)`, `_front += 1`), sonst
  hinten; **Deckel 20** (darüber freundliche Ablehnung).
- **`queue_action(action, id, text)`** (auch `/api/queue`): `clear`, `remove`, `now` (sofort, bricht die
  laufende Antwort ab und kommt nach vorn), **`edit`** (Text ändern; leer → abgelehnt; `shown` neu
  gesetzt), **`hold`/`unhold`** (`item["held"]`).
- **„Halten bis Enter" (Kern von Z2):** **`_next_job_locked`** überspringt **gehaltene** Items
  (`idx = erster Eintrag ohne held`); sind alle gehalten, kommt nichts dran – die Nachricht wartet auf
  das ausdrückliche Senden. So wird eine gerade bearbeitete Nachricht nie aus Versehen abgeschickt.
- **Anzeige:** `state()["queue"]` = je Item `{id, text (= shown oder text), held, images}`.

## Härtungs-/Erweiterungsideen (später, je einzeln, beaufsichtigt – NICHT nachts)
- **Token-Budget pro Spur sichtbar machen** (aktuell nur Anzahl-Deckel `MAX_SPUREN`): je Spur die
  laufenden Kosten zeigen und optional ein Limit anbieten.
- **Persistenz der Nebenspuren** über `gespraeche.py`, damit ein Reiter einen Neustart übersteht
  (heute bewusst nur im Speicher).
- **Klarere Spur-Benennung/Übersicht** (Arbeits- vs. Schnell-Spur als benannte Vorlagen).
- Diese Punkte brauchen Code-Änderungen und gehören als eigener, getesteter Schritt gebaut.

## Tests, die den IST-Zustand festschreiben
Siehe `tests/test_warteschlange.py` (Warteschlange/Sende-Pfad: edit, hold/unhold + Überspringen beim
nächsten Job, remove/clear, unbekannte Aktion, `state()`-Spiegelung) und die vorhandenen Spur-Tests.
Diese pinnen das heutige Verhalten, damit eine spätere Z-Erweiterung nichts unbemerkt verändert.
