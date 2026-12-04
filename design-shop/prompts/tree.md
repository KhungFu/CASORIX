# Tree — Grafik-Prompt

**Ziel:** freundliches Natur-Thema „Firma als Baum“ für Hyperstead. Die Grafiken stehen als SVG direkt im Design-JSON (`catalog/tree.json`).
Gebaut mit einem kleinen Python-Skript aus Grundformen (kein Bildgenerator), damit es sicher durch die Prüfung kommt.

## Prompt
Erstelle zwei zusammengehörige, ruhige Vektorgrafiken für eine Arbeits-App namens Hyperstead. Motiv: ein großer, runder Laubbaum auf einer Abendwiese.
Farben: dunkles Waldgrün, warmes Rindenbraun, frisches Blattgrün, ein schwacher warmer Abendschein. Keine Schrift, keine Buchstaben, keine fremden Logos, keine Personen, keine Knöpfe.

1. **Background SVG:** breit (16:10), dunkler Verlaufshimmel mit wenigen Sternpunkten, zwei weiche Hügel, rechts ein großer Baum (Stamm, drei Äste,
   Krone aus überlappenden Kreisen), Wurzeln als drei Linien mit kleinen runden Enden, ein paar fliegende Blätter. Links und in der Mitte viel ruhige Fläche.
2. **Logo SVG:** quadratisch mit runden Ecken, dunkelgrün. Ein Stamm teilt sich in drei Äste, jeder Ast endet in einem runden Blatt-Kreis
   (wie ein Organigramm). Auch bei 30 × 30 px erkennbar.

**Technische Ausgabe:** reines SVG mit Namespace `http://www.w3.org/2000/svg` und viewBox. Nur svg, defs, linearGradient, radialGradient, stop, rect, circle,
ellipse, path, line, polygon, polyline, g. Farben nur als Hex. Keine Skripte, keine CSS-Styles, keine Filter, keine Bilder, keine Links, keine Animation,
keine Text-Elemente. Background und Logo als getrennte SVG-Codeblöcke.
