# Welt-Schema: so sieht eine Hyperstead-Design-Datei aus

Stand 2026-12-13. Für Kunden steht die englische Fassung im Shop unter `/designs/guide` (mit Beispiel zum Herunterladen). Maßgeblich ist der Code: `designs.py` (`validate`, `clean_world`, `_clean_levels`, `_clean_buildings`).
Was hier nicht steht, lehnt die Prüfung ab („Unknown field …“). Beispiele, die die echte Prüfung bestehen:
`design-shop/catalog/tree.json` (nur SVG) und `design-shop/catalog/ottoman-city.json` (Hafenstadt).

## Der wichtigste Punkt zuerst

Eine Design-Datei ist **eine einzige JSON-Datei**. Bilder stehen **in** der Datei, nie als Dateipfad:

- SVG als Text: `"<svg xmlns=\"http://www.w3.org/2000/svg\" viewBox=\"0 0 200 200\">…</svg>"`
- PNG/WebP/JPEG als data-URL: `"data:image/png;base64,iVBORw0KG…"`

Ein Feld wie `"background": "assets/ottoman-city-background.png"` funktioniert darum **nicht**.
Für Laien ist der einfachste Weg ohnehin, **keine JSON-Datei** zu schreiben, sondern die Bilder (oder ein ZIP) im Studio unter
„⚡ The easy way: just upload your pictures“ hochzuladen. Hyperstead baut die JSON-Datei dann selbst (`DS.auto_world`).

## Oberste Ebene

| Feld | Pflicht | Wert |
|---|---|---|
| `name` | ja | 3 bis 50 Zeichen, Buchstaben/Ziffern/Leerzeichen und `. _ & ' -` |
| `description` | nein | Text für den Shop, max. 400 Zeichen, ohne `<` `>` |
| `price_cents` | nein | `0` = kostenlos, sonst 100 bis 99900 (Cent) |
| `version` | nein | Zahl, z. B. `1` |
| `font` | nein | `system`, `serif`, `mono` oder `rounded` |
| `colors` | nein | dunkler Modus: Farbnamen → `#rrggbb` |
| `colors_light` | nein | heller Modus, gleiche Farbnamen |
| `logo_svg` | nein | **nur SVG**, quadratisch |
| `background_svg` | nein | **nur SVG**, App-Hintergrund |
| `world` | nein | die eigene Welt, siehe unten |

Erlaubte Farbnamen: `bg`, `panel`, `panel2`, `line`, `text`, `mute`, `accent`, `accent2`, `blue`, `green`, `red`, `yellow`,
`orange`, `chip`, `dotgrid`, `edge`, `hover`, `toastbg`, `ground`. Andere Felder (z. B. `theme_id`, `palette`, `assets`,
`rendering`, `mapping`) gibt es nicht.

## Die eine Begriffsliste (Wunsch ABI 2026-12-13)

Alle Welten, Dateien, Anleitungen und Meldungen benutzen nur diese neutralen Begriffe (Quelle: `designs.py`, `LAYOUTS`, `ROLES`, `MOTION_TXT`/`MOTIONS`, `PLACES`, `SIZES`, `WORDS`).
Eigene Namen (Stadt, Oase, Planet …) gehören in `words`. Andere Wörter ordnet `designs.SYNONYMS` genau einem Begriff zu (`designs.term`), die Liste steht auch in `/designs/guide#terms`.

| Art | Begriffe |
|---|---|
| Anordnung (`layout`) | `circle`, `grid`, `tree`, `network`, `row` |
| Rolle eines Bildes | `lead`, `team`, `member`, `messenger`, `scenery`, `ground`, `stage`, `building`, `skip` |
| Bewegung | `none`, `spin`, `pulse`, `sway`, `circle`, `travel`, `pause` |
| Platz eines Gebäudes | `back`, `left`, `right`, `front`, `edge`, `ring` |
| Größe eines Gebäudes | `small`, `medium`, `large` |
| Wörter (`words`) | `world`, `company`, `lead`, `team`, `member`, `messenger` |

Alte Namen bleiben gültig und werden beim Prüfen umgestellt: `orbits` → `circle`, `harbour` → `row`, `orbit` → `circle`, `dock` → `pause`, `water` → `edge`, `s`/`m`/`l` → `small`/`medium`/`large`.
In der Design-JSON (Weg B) bleiben unbekannte Felder ein Fehler. In `world.json` werden andere Wörter zugeordnet und Unbekanntes weggelassen, das Studio zeigt dazu einen Hinweis.

## `world`

Erlaubt sind nur `layout`, `figures`, `motion`, `words`, `levels`, `buildings`, `spots`, `view`.

| Feld | Wert |
|---|---|
| `layout` | `circle` (Kreis, z. B. Kosmos), `grid` (Raster, z. B. Stadt), `tree` (Baum), `network` (Netz, z. B. Molekül), `row` (Reihe mit Vorderseite, z. B. Hafen, Oase). Andere Wörter werden zugeordnet (`city` → `grid`, `harbour`/`orbits` → `row`/`circle`). |
| `figures` | Bilder je Rolle: `lead` (Leitung, Pflicht), `team` (Abteilung, Pflicht), `member` (Mitarbeiter, Pflicht), `messenger` (Bote zwischen Partnerfirmen), `scenery` (Kulisse), `ground` (Boden unter jeder Firma) |
| `motion` | `lead`: `none`/`spin`/`pulse`; `team` und `member`: `none`/`circle`/`spin`/`pulse`/`sway`; `messenger`: `travel`/`pause`/`none` |
| `view` | freiwillig: `{"rotate": true, "tilt": true}` erlaubt Besuchern Drehen bzw. Neigen. Fehlt es (Standard), bleibt die Welt gerade und flach. Zoomen geht immer und ist keine Option (ein altes `zoom` wird ignoriert). |
| `words` | eigene Wörter, je max. 24 Zeichen ohne Links: `world`, `company`, `lead`, `team`, `member`, `messenger` |
| `levels` | Wachstumsstufen, max. 6, Punkte streng aufsteigend: `{"name", "points", "figure"?}`; `figure` ersetzt ab dieser Stufe das Leitungsbild |
| `buildings` | Gebäude, die ab einer Punktzahl dazukommen, max. 32: `{"name", "points", "place", "size", "count", "sectors", "figure"}` |

Gebäude: `figure` ist Pflicht. `motion` ist freiwillig: `none` (Standard), `spin`, `pulse`, `sway`. `place` = `back`, `left`, `right`, `front`, `edge`, `ring`. `size` = `small`, `medium`, `large`.
`count` = 1 bis 8. `sectors` = leer (alle Firmen) oder aus `software`, `web`, `marketing`, `writing`, `media`, `consulting`,
`service`, `education`, `engineering`, `other`.

Bilder: SVG max. 100 KB, nur einfache Formen (keine Schrift, keine Fotos, keine Links nach außen, keine Skripte).
PNG/WebP/JPEG nur in `world` (nicht Logo/Hintergrund), je Bild max. 12 MB vor dem Neurechnen; Hyperstead rechnet neu
(Figuren 768 px, Kulisse/Boden 1600 px, immer PNG, max. 1,6 MB, fotoartige Bilder werden dafür weiter verkleinert).
Ganze Datei max. 15 MB, ohne die PNG-Bilder max. 500 KB.

## Kleinstes gültiges Beispiel

```json
{
  "name": "Ottoman City",
  "description": "Every company is an Ottoman city on the coast.",
  "price_cents": 0,
  "version": 1,
  "font": "serif",
  "colors": {"bg": "#17243A", "text": "#E9D5B2", "accent": "#D9A441", "accent2": "#2F9C9A"},
  "world": {
    "layout": "row",
    "figures": {
      "lead":   "data:image/png;base64,…Palast…",
      "team":   "data:image/png;base64,…Basar…",
      "member": "data:image/png;base64,…Karawanserei…",
      "scenery": "data:image/png;base64,…Stadtpanorama…"
    },
    "motion": {"lead": "none", "team": "none", "member": "none", "messenger": "pause"},
    "words": {"world": "Ottoman City", "company": "City", "lead": "Palace", "team": "Bazaar", "member": "Caravanserai"},
    "levels": [
      {"name": "Settlement", "points": 0},
      {"name": "Market town", "points": 100},
      {"name": "Trade city", "points": 300},
      {"name": "Imperial city", "points": 1500}
    ],
    "buildings": [
      {"name": "Harbor", "points": 300, "place": "edge", "size": "large", "count": 1, "figure": "data:image/png;base64,…Hafen…"}
    ]
  }
}
```

## Auftrag an eine Bild-KI (z. B. ChatGPT), damit es ohne Nacharbeit passt

Am einfachsten bittet man die KI nur um **Bilder mit passenden Dateinamen in einem ZIP**, nicht um eine JSON-Datei:

> Erstelle für eine Hyperstead-Welt einzelne PNG-Bilder, jedes auf durchsichtigem oder einfarbig weißem Hintergrund,
> quadratisch, isometrisch, gleicher Lichteinfall von links oben, ohne Schrift im Bild. Benenne die Dateien genau so:
> `lead-palace.png` (Hauptgebäude der Firma), `team-bazaar.png` (Abteilung), `member-workshop.png` (kleines Haus für einen Mitarbeiter),
> `messenger-boat.png` (Bote, z. B. Boot oder Vogel), `background-city.png` (breite Kulisse 16:9, darf voll bemalt sein),
> optional `ground-island.png` (Boden unter jeder Firma), Wachstumsstufen `stage-01-settlement.png`, `stage-02-market-town.png`,
> `stage-03-trade-city.png`, `stage-04-imperial-city.png` (gleiches Hauptgebäude, von klein nach groß), und weitere Gebäude mit
> beliebigem Namen (z. B. `harbor.png`, `caravanserai.png`). Keine Vorschaubilder, keine JSON-Datei. Packe alles in ein ZIP (max. 50 MB).

Dieses ZIP im Studio hochladen, fertig. Wer trotzdem eine JSON-Datei von der KI will, gibt ihr diese Datei (`docs/welt-schema.md`)
mit und verlangt: „Nur die Felder aus dem Schema, Bilder als data-URL in der Datei, kein Feld, das dort nicht steht.“

## Einstelldatei `world.json` im ZIP (seit 2026-12-13)

Wer Bilder hochlädt, kann eine kleine Datei `world.json` dazulegen und darin je Bild Rolle, Bewegung, Stufe und Gebäude festlegen.
Bilder werden nur mit ihrem Dateinamen im selben ZIP genannt. Muster und alle Felder: `/designs/guide#settings` im Shop
(Beispiel `/designs/guide/world.json`), Code `designs.parse_plan` und `designs.auto_world(..., plan=)`.

### Gemalte Welt per `world.json` (seit 2026-12-15)

Für die Anordnung `scene` (ein Gemälde ist die ganze Welt) gehören die Plätze in die `world.json`:
`"layout": "scene", "spots": [{"x": 50, "y": 40}, {"x": 20, "y": 62}, …]`. x und y sind Prozent des Gemäldes (0 bis 100),
der erste Platz ist der wichtigste (Leitung bzw. erste Firma), mindestens 2, höchstens 40. Stehen Plätze ohne `layout` in der Datei,
wird die Welt automatisch eine gemalte Welt. Ungültige Plätze lässt Hyperstead mit Hinweis weg. Andere Namen wie `places` oder
`hotspots` werden als `spots` gelesen. Das Gemälde selbst ist das Bild mit der Rolle `scenery`.

### Agenten bauen Welten selbst (Werkzeug `world_package`)

Ein Hyperstead-Agent mit dem Recht `write_files` legt Bilder (`image_generate`) und `world.json` (`write_file`) in einen Ordner,
z. B. `output/world-medieval/`, und ruft `{"tool": "world_package", "folder": "output/world-medieval"}` auf. Das Werkzeug prüft den
Ordner mit denselben Regeln wie „Nur hochladen“ im Portal (`designs.parse_plan` + `designs.auto_world`) und schreibt
`output/world-medieval.zip`. Fehler gehen an den Agenten zurück, damit er nachbessert. Hochladen und Freigeben bleibt beim Besitzer.
