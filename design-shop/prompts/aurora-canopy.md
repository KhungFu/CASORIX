# Aurora Canopy — Grafik-Prompt

**Ziel:** ruhiges, hochwertiges Natur-/Nordlicht-Thema für Hyperstead. Die Grafiken werden als SVG direkt in das Design-JSON eingebettet.

## Prompt
Erstelle zwei zusammengehörige, minimalistische Vektorgrafiken für ein Premium-SaaS-Interface namens Hyperstead. Motiv: nächtlicher immergrüner Wald unter sanften Nordlichtern. Farbwelt: tiefes Tannengrün, dunkles Petrol, kühles Mint und ein dezentes Mondlicht. Die Stimmung ist ruhig, klar, erwachsen und hochwertig, nicht verspielt. Keine Schrift, keine Buchstaben, keine Logos fremder Marken, keine UI-Screenshots, keine Buttons, keine Personen.

1. **Background SVG:** breites 16:10-Landschaftsmotiv mit dunklem Verlaufshimmel, zwei bis drei weichen Aurora-Bändern, dezenter Mondsichel oder Mondscheibe, gestaffelten Wald-/Bergsilhouetten und wenigen Sternpunkten. Viel ruhige Fläche, niedrige visuelle Komplexität, damit die App-Oberfläche lesbar bleibt.
2. **Logo SVG:** quadratisches, reduziertes Blatt-/Nordlicht-Signet, mittig, auf dunklem Tannengrün, klare Silhouette, auch bei 30 × 30 px erkennbar.

**Technische Ausgabe:** reines SVG mit Namespace `http://www.w3.org/2000/svg`, viewBox, Grundformen, Pfaden und lokalen Verläufen. Keine Skripte, keine CSS-Styles, keine Filter, keine Bilder, keine Links, keine Animation, keine externen Ressourcen. Keine Text-Elemente. Verwende nur svg, defs, linearGradient, radialGradient, stop, rect, circle, ellipse, path, line, polygon, polyline und g. Farbwerte ausschließlich als Hex. Gib Background und Logo als getrennte SVG-Codeblöcke aus.

## Umsetzungshinweis
Die finale SVG-Fassung muss in `catalog/aurora-canopy.json` unter `background_svg` und `logo_svg` stehen. Die Farbwerte liegen separat in `colors` (Dark) und `colors_light` (Light).