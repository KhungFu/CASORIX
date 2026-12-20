# Desert Atelier — Grafik-Prompt

**Ziel:** warmes, editoriales Theme zwischen Sandstein, Papier und Architektur.

## Prompt
Erstelle zwei passende Vektorgrafiken für ein ruhiges, hochwertiges SaaS-Interface namens Hyperstead. Motiv: abstrakte Wüstenlandschaft bei spätem Sonnenlicht. Farbwelt: warmes Papier, Sand, Terrakotta, dunkler Ton und gedämpftes Gold. Die Gestaltung wirkt editorial, architektonisch und zeitlos, nicht rustikal oder kitschig. Keine Schrift, keine fremden Marken, keine UI-Elemente, keine Personen.

1. **Background SVG:** breites 16:10-Landschaftsmotiv mit warmem Verlaufshimmel, klarer Sonnenscheibe, zwei bis vier fließenden Dünenformen und wenigen feinen Stern-/Staubpunkten. Große ruhige Flächen und geringe Kontraste im Zentrum, damit die Hyperstead-Oberfläche lesbar bleibt.
2. **Logo SVG:** quadratisches Sonnensignet über zwei vereinfachten Dünenlinien, auf dunklem Ton-Grund. Sehr klare Silhouette, auch bei 30 × 30 px.

**Technische Ausgabe:** reines SVG mit Namespace `http://www.w3.org/2000/svg`, viewBox, Grundformen, Pfaden und lokalen Verläufen. Keine Skripte, CSS-Styles, Filter, Bilder, Links, Animationen, externen Ressourcen oder Text-Elemente. Nur svg, defs, linearGradient, radialGradient, stop, rect, circle, ellipse, path, line, polygon, polyline und g. Hex-Farben. Background und Logo als getrennte SVG-Codeblöcke ausgeben.

## Umsetzungshinweis
Die finale SVG-Fassung muss in `catalog/desert-atelier.json` unter `background_svg` und `logo_svg` stehen. Das Theme nutzt Georgia/Times als feste Serifenschrift.