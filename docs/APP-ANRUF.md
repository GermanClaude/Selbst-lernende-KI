# Nova-Anruf über die App (ohne Telefonanbieter, kostenlos)

Owner (15.12.2026): „eine Nummer hinterlegen, und dann ruft Nova diese an … ohne externe Dienste … dass sie dich auf
dem Handy anruft, wenn der PC an ist, oder übers Handy.“

Ein echter Anruf ins Telefonnetz geht nie ohne Netzbetreiber (dafür gibt es seit 2.82 den SIM-Stick). Der kostenlose Weg
ist ein **App-Anruf** wie bei WhatsApp: Nova lässt die Nova-Handy-App klingeln (Vollbild, Klingelton, auch bei
gesperrtem Bildschirm). Nach dem Annehmen sprecht ihr. Die Sprache erkennt das Handy selbst (Android SpeechRecognizer),
Nova antwortet in kurzen Sätzen, und das Handy spricht sie vor (Android TextToSpeech). So gibt es keine Tonübertragung,
keinen Dienst und keine Kosten, und es geht schnell.

Wer ruft an: die Nova, mit der die App verbunden ist (gespeicherte Adresse `https://host/?t=SCHLUESSEL`). Das ist die
Cloud-Nova, die PC-Nova (Heimnetz) oder eine Nova auf dem Handy selbst.

## Klingeln (Server → Handy)

Die App fragt schon heute im Hintergrund `GET /api/geraet/auftrag` (Header `X-KI-Token`, Long-Poll). Ab jetzt steht in
der Antwort zusätzlich:

```json
{"auftrag": null, "anruf": {"aid": "uuid", "status": "klingelt", "grund": "erinnerung", "text": "Kurzer Anlass", "seit": 1765800000.0}}
```

`anruf` ist nur gesetzt, solange es klingelt (höchstens 45 s, danach Status „verpasst“: Nova schreibt den Anlass dann in
den Chat). Kommt ein `anruf`, beendet der Server den Long-Poll sofort. Eigener Abruf ohne Gerätesteuerung (z.B. für einen
eigenen kleinen Hintergrund-Dienst nur fürs Klingeln):

`GET /api/app-anruf?warte=25` gibt `{"anruf": null | {...wie oben}}` zurück. Das ist ein Long-Poll: Die Antwort kommt
sofort, wenn es klingelt, sonst nach höchstens `warte` Sekunden (max. 25).

## Gespräch (Handy → Server), alles `POST /api/app-anruf`, Header `X-KI-Token`, JSON

| aktion | Felder | Antwort |
|---|---|---|
| `annehmen` | `aid` | `{"ok": true, "saetze": ["Hallo, hier ist Nova …"]}` (Begrüßung mit dem Anlass) |
| `ablehnen` | `aid` | `{"ok": true}` |
| `sagen` | `aid`, `text` (erkannte Sprache) | `{"ok": true, "z": 3}` (Nummer der Äußerung; Nova fängt sofort an zu antworten) |
| `auflegen` | `aid` | `{"ok": true}` (eine noch laufende Antwort landet im Chat) |
| `testen` | – | `{"ok": true, "aid": "…"}`: lässt es in 3 s klingeln (Testanruf aus den Einstellungen) |

Antwort abholen (Long-Poll, Satz für Satz, damit das Handy den ersten Satz schon sprechen kann):

`GET /api/app-anruf/antwort?aid=…&z=3&ab=0&warte=20` gibt
`{"saetze": ["…", "…"], "ab": 2, "fertig": false, "status": "verbunden"}` zurück.

- `ab` ist die Zahl der schon abgeholten Sätze. Der nächste Abruf schickt `ab=2`.
- `fertig: true` heißt: Die Antwort auf Äußerung `z` ist vollständig, das Handy hört wieder zu.
- `status: "beendet"` heißt: Nova hat aufgelegt (z.B. „Tschüss“), das Handy beendet das Gespräch.

Fehler: `{"ok": false, "error": "…"}` (z.B. unbekannte `aid`, Anruf schon beendet).

## Auslösen

- Nova selbst: Werkzeug `anrufen` mit `weg: "app"`. Das ist der Standard, wenn kein Anbieter und kein SIM-Stick
  eingerichtet ist (Erinnerung, Lagebericht, auf Wunsch).
- Owner in der App/am PC: Knopf „Testanruf aufs Handy“ (`POST /api/app-anruf {"aktion":"testen"}`).

## Weiterleitung PC → Handy-Nova (seit 2.85)

- Die PC-Nova leitet `klingeln`/`testen` an die Nova weiter, deren Link unter Telefon hinterlegt ist. Gesendet wird mit
  `X-KI-Token`, dazu `X-Nova-Weiter: 1` und `"weitergeleitet": true` im Body.
- Eine weitergeleitete Anfrage wird nie erneut weitergeleitet, so kann kein Kreis entstehen. Die eigene Adresse lässt
  sich nicht als Ziel speichern.
- Umleitungen (3xx) werden nie befolgt, damit der Schlüssel nie bei einem fremden Rechner landet.
- Nur https erlaubt, Ausnahme ist http im Heimnetz.
- Rückfragen im Anruf: Jede Verneinung gewinnt („Sicher nicht“ = Nein, `app_anruf.ja_oder_nein`). Ist eine Antwort
  unklar, fragt Nova einmal nach; bleibt sie unklar, gilt Nein.

## Grenzen

- Ohne laufende Verbindung zur Nova (Handy aus, kein Netz, Nova aus) klingelt nichts. Nova schreibt den Anlass dann in
  den Chat.
- Rückfragen („Darf ich …?“) beantwortet man im Gespräch mit „ja“ oder „nein“, wie im Chat.
