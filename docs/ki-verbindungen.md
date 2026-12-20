# Werkzeuge der eigenen KI (Canva, Drive, eigene MCP-Server)

Agenten mit dem Anbieter „Claude (CLI, your subscription)“ oder „ChatGPT (Codex CLI, your subscription)“ laufen über das
Programm `claude` bzw. `codex` auf dem Rechner, auf dem Hyperstead läuft. Diese Programme können eigene Verbindungen
(MCP-Server, bei Claude auch die Konnektoren aus deinem claude.ai-Abo wie Canva) nutzen. Standardmäßig sind sie für Claude
**aus**. Hier schaltest du sie gezielt ein. Zugangsdaten gehören nur in `.env` bzw. `tokens/` (beides nie im Repo), nie in den Chat.

## 1. Konnektoren aus dem claude.ai-Abo (z. B. Canva)

1. Auf claude.ai unter Einstellungen → Konnektoren den Konnektor (z. B. Canva) verbinden.
2. In `.env` eintragen (Namen wie auf claude.ai, mehrere mit Komma):

   ```
   PCL_CLAUDE_CONNECTORS=Canva
   ```

3. Hyperstead neu starten und prüfen: `python selftest.py links` (Windows: `venv\Scripts\python selftest.py links`).

Mit Konnektoren läuft `claude` ohne `--strict-mcp-config`. Erlaubt sind aber nur die eingetragenen Konnektoren und die
Server aus `tokens/claude-mcp.json`, andere Werkzeuge werden abgelehnt (Ausnahme: Werkstatt Stufe 3 erlaubt ohnehin alles).

### Welche Anmeldung nimmt Hyperstead? (seit 2026-12-20)

Das Langzeit-Token aus `claude setup-token` (`tokens/claude-oauth-token.txt`, siehe [claude-anmeldung.md](claude-anmeldung.md))
darf nur Antworten erzeugen (Bereich `user:inference`). claude.ai-Konnektoren wie Canva brauchen den Bereich `user:mcp_servers`,
den nur die normale Anmeldung hat (`claude` starten → `/login`, liegt in `~/.claude/.credentials.json`). Ist das Token gesetzt,
hat es in der CLI Vorrang, darum meldete der Pi „NOT AVAILABLE“, obwohl `/mcp` in einer normalen `claude`-Sitzung Canva als
verbunden zeigte.

Hyperstead entscheidet darum selbst (`PCL_CLAUDE_AUTH` in `.env`, Standard `auto`):

| Wert | Verhalten |
| --- | --- |
| `auto` | Mit `PCL_CLAUDE_CONNECTORS` UND vorhandener normaler Anmeldung startet `claude` ohne Token, also mit Konnektoren. Ist die normale Anmeldung abgelaufen, läuft derselbe Aufruf einmal mit dem Token weiter (dann ohne Konnektoren, Protokoll `claude_login_fallback`). Ohne Konnektoren oder ohne normale Anmeldung: Token wie bisher. |
| `token` | Immer das Langzeit-Token (altes Verhalten, keine claude.ai-Konnektoren). |
| `login` | Nie das Token, immer die normale Anmeldung (z. B. auf dem Mac, wo die Anmeldung im Schlüsselbund liegt). |

Einrichten auf dem Pi (als der Benutzer, unter dem Hyperstead läuft):

```
cd ~/paperclip-lite && claude
```

In Claude `/login` (falls noch nicht angemeldet), dann `/mcp` prüfen, mit `/exit` beenden. Hyperstead neu starten und
`python3 selftest.py links`. Der Selbsttest zeigt jetzt zusätzlich die Zeile „Claude sign-in“ mit der benutzten Anmeldung.

Die normale Anmeldung erneuert sich selbst, kann aber ablaufen. Dann meldet Hyperstead die Konnektoren als „NOT AVAILABLE“,
arbeitet mit dem Token weiter, und du meldest dich wieder mit `claude` → `/login` an.

### Ausweg ohne normale Anmeldung: Canva als eigener MCP-Server

Canva lässt sich auch als eigener MCP-Server bei Claude Code anmelden, dann klappt es auch mit dem Token:

```
claude mcp add --transport http --scope user canva https://mcp.canva.com/mcp
claude
```

In Claude `/mcp` eingeben, `canva` wählen, „Authenticate“, im Browser bei Canva anmelden, Claude mit `/exit` beenden.
`PCL_CLAUDE_CONNECTORS=Canva` bleibt in `.env`. Hyperstead erlaubt dann auch den Server `canva` (Werkzeuge `mcp__canva__…`).
Ungeprüft, weil es nur auf dem Gerät geht.

## 2. Eigene MCP-Server

Datei `tokens/claude-mcp.json` (anderer Ort: `PCL_CLAUDE_MCP=` in `.env`), Format wie bei Claude Code:

```json
{
  "mcpServers": {
    "dateien": {"command": "npx", "args": ["-y", "@modelcontextprotocol/server-filesystem", "/home/pi/bilder"]},
    "mein-dienst": {"type": "http", "url": "https://example.com/mcp", "headers": {"Authorization": "Bearer DEIN_TOKEN"}}
  }
}
```

Jeder Eintrag braucht `command` oder `url`. Ist die Datei fehlerhaft, wird sie ignoriert, und das steht im Protokoll, in
Telegram und im Prompt des CEO („CONFIGURATION ERROR“). Die Datei wird bei jedem Aufruf neu gelesen, ein Neustart ist nicht nötig.

## 3. Codex (ChatGPT)

Codex lädt seine MCP-Server selbst aus `~/.codex/config.toml` (bzw. `CODEX_HOME`), z. B.:

```toml
[mcp_servers.dateien]
command = "npx"
args = ["-y", "@modelcontextprotocol/server-filesystem", "/home/pi/bilder"]
```

Hyperstead liest nur die Namen und nennt sie dem Agenten. Ob sie laufen, prüft Hyperstead bei Codex nicht.

## Was der CEO davon sieht

- Im Systemprompt (Chat und Aufgaben) steht der Abschnitt „OWN CONNECTIONS OF YOUR AI“ mit jedem Server und seinem letzten
  Status: `connected`, `FAILED to start`, `NEEDS SIGN-IN`, `NOT AVAILABLE` oder „not checked yet“. Der Status kommt bei jedem
  Claude-Aufruf aus der Startzeile von `claude` (stream-json).
- Er soll Ergebnisse aus den Verbindungen (Links, IDs, Texte) in seine Antwort schreiben, denn nur die sieht das Team. Dateien,
  die z. B. Canva erzeugt, bleiben bei Canva, bis ein Agent sie mit `download_file` in den Projektordner holt.
- Geht eine Verbindung nicht, kommt das ins Protokoll (`ai_link_failed`) und per Telegram (je Verbindung höchstens alle 6 Stunden).
- Ohne Verbindungen bekommt nur der oberste Chef einen kurzen Hinweis auf diese Anleitung.
- API: `GET /api/ai_links` (Stand), `POST /api/ai_links/check` (kurzer Probelauf mit `haiku`, anderes Modell: `PCL_LINKS_CHECK_MODEL`).

## Bilder

Bilder kommen schon länger als echtes Bild beim Modell an: im Chat per 📎 oder wenn der Dateiname aus `input/` in der Nachricht
steht, in Aufträgen, wenn der Pfad `input/…` genannt wird, sonst über das Werkzeug `view_image`. Neu: Erwähnt der Besitzer im Chat
ein Bild („Bild“, „Referenzbild“, „Foto“, „image“, „resim“, „görsel“ …), ohne eines anzuhängen, schickt Hyperstead das
**neueste Bild aus `input/`** automatisch mit und sagt dem Agenten, dass es automatisch gewählt wurde.

## Canva für alle Agenten

Auch Agenten mit Gemini, Codex oder einem anderen Anbieter nutzen Canva: Der Server startet dafür selbst die Claude-CLI als kurzen
technischen Schritt (`canva_bruecke.py`). Voraussetzung ist die normale Claude-Anmeldung mit Canva-Konnektor (siehe oben) und `PCL_ALLOW_CLI=1`.

```
PCL_CLAUDE_CONNECTORS=Canva
IMAGE_PROVIDER=canva
IMAGE_FALLBACK=openrouter
PCL_CANVA_DESIGN=D…            # ID des Arbeitsdesigns
```

- **Arbeitsdesign:** Canva gibt erzeugte Bilder nur als Vorschau mit 200 px heraus. Darum legt Hyperstead jedes Bild als Hintergrund auf
  eine Seite eines Arbeitsdesigns und exportiert sie in voller Größe (1536×1536, 1280×1920 oder 1920×1280). Das Design braucht genau drei leere
  Seiten in dieser Reihenfolge: 2048×2048, 1664×2496, 2496×1664. Die ID (`D…`) steht in der Adresse des Designs. Bitte nicht löschen.
- **Ausweichen:** `IMAGE_FALLBACK` greift bei Canva nur, wenn das Kontingent leer ist (bei Canva oder im Claude-Abo). Danach fragt
  Hyperstead Canva eine Stunde lang nicht. Andere Fehler kosten kein Guthaben, der Agent bekommt den Grund gemeldet.
- **Werkzeug `canva`** (Recht `images`): Jeder Agent kann Designs suchen, lesen, neu anlegen, kopieren, in der Größe ändern und exportieren.
  Bestehende Designs ändern, teilen oder veröffentlichen kann er darüber nicht.
- **Verbrauch:** Jeder Aufruf zählt auf das Claude-Abo (Modell `PCL_CANVA_MODEL`, Standard `haiku`). Es entsteht ein Bild nach dem anderen,
  je etwa 30 bis 60 Sekunden. Die Bilder bleiben auch in deinen Canva-Uploads liegen.
- **Geprüft am 2026-12-20 auf dem Pi:** Bild mit Referenzbild (1920×1280) und Suche. **Nicht geprüft:** ein echtes leeres Kontingent. Der
  Wortlaut der Canva-Meldung ist unbekannt, erkannt werden übliche Formulierungen (`QUOTA_RE`).

## Bilder über Canva ohne Arbeitsdesign (nur Claude-CLI-Agenten)

Canva erreicht nur die Claude-CLI, nicht der Hyperstead-Server selbst. Darum erzeugt ein Claude-CLI-Agent die Bilder mit seinem
Canva-Konnektor, und Hyperstead hilft mit zwei Werkzeugen (Recht `images`, sichtbar nur mit `PCL_CLAUDE_CONNECTORS=Canva`):

1. Agent ruft Canva `create-upload-url` auf (einmal nutzbarer Upload-Link).
2. `canva_upload {"path": "input/referenz.jpg", "upload_url": "…"}`: Hyperstead schickt das Referenzbild roh an Canva und gibt
   die Antwort mit der Media-ID zurück. Erlaubt sind nur https-Links von `canva.com`, `canva-api.com`, `canva.cn`; weitere Hosts
   mit `PCL_CANVA_UPLOAD_HOSTS=` in `.env`, falls Canva den Upload über einen anderen Host schickt (die Fehlermeldung nennt ihn).
3. Canva `generate-image` mit dem Prompt und `imageReferences` = Media-ID, dann `get-generate-image-job` bis `SUCCESS`.
4. `image_save {"url": "…", "path": "karten/bilder/k01.png"}` holt das Bild in den Projektordner, danach `view_image`.

So nutzt du es:

- `IMAGE_PROVIDER=canva` in `.env` ohne `PCL_CANVA_DESIGN`: `image_generate` erzeugt dann selbst nichts, sondern erklärt dem Agenten diesen Weg.
- Bleibt ein anderer Anbieter eingestellt und scheitert er (z. B. OpenRouter ohne Guthaben, HTTP 402), nennt die Fehlermeldung
  den Canva-Weg. Ist `IMAGE_FALLBACK=pollinations` gesetzt und gibt es Referenzbilder, aber keinen `POLLINATIONS_API_KEY`, gibt es
  **kein** Gratis-Ersatzbild mehr, denn das würde ohne Referenzbild Figuren und Stil verfehlen.
- Der Agent, der die Bilder macht, muss den Anbieter „Claude (CLI, your subscription)“ und das Recht `images` haben.

**Ungeprüft:** Der echte Canva-Upload und die Bildgröße. Aus der Cloud-Testumgebung kam das Canva-Bild nur als kleine Vorschau
(ca. 200 px) an. Ist das Bild auf dem Laptop auch so klein, kann der Agent es in ein Canva-Design legen und mit `export-design` als
PNG exportieren.

## Grenzen

- Getestet: Durchreichen eines eigenen MCP-Servers an `claude -p` mit echtem Claude-Aufruf (Werkzeugaufruf und Status kamen an),
  Fehler- und Statusmeldungen mit Tests. **Nicht getestet:** echte claude.ai-Konnektoren (Canva) auf dem Pi/Laptop, Codex mit MCP.
- Jeder Aufruf startet die MCP-Server neu. Langsame Server machen jede Antwort langsamer.
- Die Verbindungen gelten für alle Claude-CLI-Agenten aller Firmen gleich, nicht je Firma.
