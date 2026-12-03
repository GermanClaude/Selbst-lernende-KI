# Nova ohne Anmeldung betreiben (kontoloser Modus)

Nova lässt sich **ganz ohne Konto und ohne API-Schlüssel** bei externen Diensten betreiben. Das ist
nützlich, wenn du dich nirgends anmelden willst oder Nova möglichst eigenständig laufen soll.

Tippe im Chat **`/kontolos`** (oder `/ohneanmeldung`). Nova zeigt dir dann, ob der kontolose Betrieb
bereit ist und – falls nicht – welche Schritte noch fehlen. In der App gibt es dieselbe Auskunft über
`GET /api/kontolos`.

## Die drei Bausteine

| Baustein | Dienst | Anmeldung? |
|----------|--------|------------|
| **Gehirn** | **Ollama** – läuft lokal auf deinem PC | nein, kostenlos, kein Schlüssel |
| **Bilder** | **AI Horde** | nein (manchmal etwas Wartezeit) |
| **Wegwerf-Mail** | **mail.tm / mail.gw** | nein |

### Gehirn: Ollama (lokal)

1. **Einmalig installieren:** <https://ollama.com/download>
2. **Starten:** `/ollama starten` (oder Ollama aus dem Startmenü öffnen).
3. **Ein Modell laden:** z. B. `/ollama laden qwen3.5:4b` – der Download läuft im Hintergrund, Fortschritt
   siehst du im Fenster.
4. **Als Gehirn wählen:** `/modell ollama qwen3.5:4b`.

Danach kostet dich Nova nichts mehr, und es verlässt kein Schlüssel deinen PC. Lokale Modelle haben
weniger Kontext als die großen Cloud-Modelle – Nova fasst den Verlauf dafür früher zusammen.

### Bilder: AI Horde

Steht der Bildanbieter auf **`auto`** (Standard) und ist kein Cloudflare-Schlüssel hinterlegt, malt Nova
über die kostenlose, anmeldefreie **AI Horde**. Ein eigenes (ebenfalls kostenloses) Cloudflare-Konto ist
nur optional und schneller – für den kontolosen Betrieb brauchst du es nicht. Stelle den Anbieter bei
Bedarf ausdrücklich auf `horde`.

### Wegwerf-Mail: mail.tm / mail.gw

Für Anmeldungen, bei denen du deine echte Adresse nicht hergeben willst, legt Nova eine **Wegwerf-Adresse**
an – ohne Konto. Ist der Dienst gerade überlastet, wartet Nova kurz und weicht bei Bedarf automatisch auf
einen baugleichen Ausweichserver aus. Hinweis: Eine Wegwerf-Mail muss Post von außen empfangen können,
dafür braucht es zwingend einen Mailserver im Internet – das geht aber ohne jede Anmeldung.

## Was ehrlich NICHT ganz ohne externen Dienst geht

- **Eingehende E-Mail** braucht immer einen Mailserver im Netz (siehe oben) – ohne Anmeldung, aber nicht
  „nur auf deinem PC".
- **Ein starkes Cloud-Gehirn** (Claude, GPT, Gemini …) braucht einen Schlüssel. Wenn du Wert auf maximale
  Qualität legst, ist genau **ein** Schlüssel der kleinste Kompromiss; alles andere bleibt anmeldefrei.

Nova sagt dir über `/kontolos` jederzeit den aktuellen Stand.
