# Obsidian Orbit — Grafik-Prompt

**Ziel:** futuristisches, aber zurückhaltendes Kosmos-Thema für Hyperstead.

## Prompt
Entwirf zwei zusammengehörige Premium-Vektorgrafiken für Hyperstead. Motiv: abstrakte Umlaufbahnen, ein leuchtender Planetenkern und wenige Satellitenpunkte. Die Ästhetik ist präzise, ruhig, technisch und elegant – kein Sci-Fi-Spiel, keine Neon-Überladung. Farbwelt: Mitternachtsblau, kühles Cyan, gedämpftes Violett und ein kleiner warmer Sternakzent. Keine Schrift, keine fremden Markenzeichen, keine UI-Elemente, keine Personen.

1. **Background SVG:** breites 16:10-Motiv mit radialem Tiefenverlauf, drei feinen elliptischen Umlaufbahnen, einem großen ruhigen Planeten nahe der Mitte, zwei bis drei kleineren Himmelskörpern und wenigen Sternpunkten. Die Mitte bleibt kontrastarm genug, damit Text und Bedienelemente lesbar bleiben.
2. **Logo SVG:** quadratisches Orbit-Signet mit zentralem Kreis und zwei elliptischen Bahnen. Auf dunklem Navy-Grund, klare Linien, bei 30 × 30 px erkennbar.

**Technische Ausgabe:** SVG-Namespace `http://www.w3.org/2000/svg`, viewBox, Grundformen und lokale Verläufe. Keine Skripte, CSS-Styles, Filter, Bilder, Links, Animationen, externen Ressourcen oder Texte. Nur svg, defs, linearGradient, radialGradient, stop, rect, circle, ellipse, path, line, polygon, polyline und g. Hex-Farben. Background und Logo getrennt ausgeben.

## Umsetzungshinweis
Die finale SVG-Fassung muss in `catalog/obsidian-orbit.json` unter `background_svg` und `logo_svg` stehen.