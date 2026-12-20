# Logo von Hyperstead

Seit dem 15. Dezember 2026 (Wunsch ABI: „futuristisch und international“) zeigt das Logo ein **Netz-Hexagon**:
ein „H“ aus vernetzten Knoten in einem Sechseck, mit einem Farbverlauf von Cyan nach Violett.

- **Vier Knoten an den Enden des H:** die Agenten des Teams.
- **Großer Knoten in der Mitte:** die Leitung, die alles verbindet.
- **Sechseck:** die Firma als feste, sichere Hülle (Wabe = Zusammenarbeit).

Das Logo enthält keinen Text und keine Sprache, es funktioniert auf hellem und dunklem Grund und bleibt als Favicon mit 16 px lesbar.

Vorher (4. November bis 15. Dezember 2026) war das Logo ein buntes 3D-Molekül aus Blender (PR #10, passend zur damaligen Atom-Ansicht).
Davor stand in der Seitenleiste nur ein „H“ auf einem farbigen Quadrat. Das alte Blender-Skript liegt in der Git-Historie (`docs/logo/logo_blender.py`).

## Dateien

| Datei | Zweck |
|---|---|
| `static/logo/hyperstead.svg` | Das eigentliche Logo (Vektor, jede Größe scharf), auch Favicon in modernen Browsern |
| `static/logo/hyperstead-1024.png` | Großes Logo (z. B. für Präsentationen, Profilbild), transparent |
| `static/logo/hyperstead-512.png` | App-Symbol, transparent |
| `static/logo/hyperstead-192.png` | Logo in der Seitenleiste, auf der Anmeldeseite und als Symbol auf dem Handy-Startbildschirm |
| `static/logo/hyperstead-180.png` | Symbol auf iPhone/iPad (Zum Home-Bildschirm), auf dunkler Fläche, weil iOS Transparenz schwarz füllt |
| `static/logo/hyperstead-32.png` | Symbol im Browser-Tab (ältere Browser) |
| `docs/logo/logo_png.js` | Erzeugt alle PNGs aus der SVG |

## PNGs neu erzeugen

Nach jeder Änderung an `static/logo/hyperstead.svg`:

```bash
node docs/logo/logo_png.js     # braucht Playwright mit Chromium (wie die UI-Prüfung)
```

## Farben

| Zweck | Farbe |
|---|---|
| Verlauf Anfang (oben links) | `#06b6d4` (Cyan) |
| Verlauf Ende (unten rechts) | `#7c3aed` (Violett) |
| Dunkle Fläche (App-Symbol) | `#0b1220` |
