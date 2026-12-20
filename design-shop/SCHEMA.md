# Theme-Datenformat (aus designs.py)

Ein Shop-Theme ist ein einzelnes UTF-8 JSON-Objekt. Zulässige Felder:

- `name`: 3–50 Zeichen, Buchstaben/Zahlen/Leerzeichen sowie `._&'-`.
- `description`: Klartext, max. 400 Zeichen.
- `price_cents`: `0` (gratis) oder 100–99900 Cent; 1–99 Cent sind nicht erlaubt.
- `colors`: Dark-Mode-Farbwerte. `colors_light`: optionale Light-Mode-Farbwerte.
- `font`: optional `system`, `serif`, `mono` oder `rounded`.
- `logo_svg`: optionales Inline-SVG für das Instanzlogo.
- `background_svg`: optionales Inline-SVG als Hintergrundgrafik der Arbeitsfläche.
- `version`: optionale ganze Zahl.

Erlaubte Farbvariablen: `bg, panel, panel2, line, text, mute, accent, accent2, blue, green, red, yellow, orange, chip, dotgrid, edge, hover, toastbg, ground`.

Farben müssen Hex (`#rgb`, `#rrggbb`, `#rrggbbaa`) oder rgb()/rgba() sein. SVG muss den Namespace `http://www.w3.org/2000/svg` verwenden. Erlaubt sind nur die Positivlisten in `designs.py`; externe Referenzen, Skripte, CSS-Styles, Bilder, Links, Animationen und fremde Namespaces werden abgelehnt.

**Rasterbilder (seit 2026-12-07):** Nur die Bilder im Welt-Paket (`world.figures`, `world.levels[].figure`, `world.buildings[].figure`) dürfen statt SVG eine
`data:image/png|webp|jpeg;base64,…`-URL sein. Der Server erkennt die Art an den Magic Bytes, rechnet das Bild mit Pillow neu (ohne Metadaten), verkleinert es
(768 px, Kulisse/Boden 1600 px) und speichert es immer als PNG (max. 1,6 MB je Bild, max. 60 Bilder, ganze Datei max. 15 MB; die 500-KB-Grenze zählt nur den Text).

**Nicht unterstützt:** HTML-/CSS-/JavaScript-Themes, Rasterbilder als Logo oder App-Hintergrund, externe Fonts, eigene SVG-Filter oder neue Firmenvisualisierungsmodi.