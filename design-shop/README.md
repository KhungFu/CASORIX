# Hyperstead Design-Shop — Theme-Pakete

Dieses Verzeichnis enthält vier **uploadfertige Design-Datensätze** für den bestehenden Hyperstead Design-Shop. Sie sind keine HTML-Themes und enthalten keinen ausführbaren Code: Hyperstead erlaubt absichtlich nur geprüfte Daten.

## Enthaltene Themes

| Datei | Stil | Preis im Testpaket |
|---|---|---:|
| `catalog/aurora-canopy.json` | Nordlicht / Wald, Mint und Tannengrün | Free |
| `catalog/obsidian-orbit.json` | Orbit / Kosmos, Navy, Cyan und Violett | Free |
| `catalog/desert-atelier.json` | Wüste / Editorial, Sand, Terrakotta und Serif | Free |
| `catalog/harbour.json` | Jede Firma eine Hafenstadt auf einer alten Seekarte, **wächst mit den Punkten** (4 Stufen, 16 Gebäude, Branchen-Charakter), Segelschiffe legen an | Free |
| `catalog/ottoman-city.json` | Jede Firma eine prachtvolle **osmanische Stadt**: Palast = Leitung, Viertel mit Kuppeln und Minaretten = Teams, Holzhäuser = Mitglieder, Händlerboot (Kayık) mit Brieftauben = Bote. **Hafenstadt am Wasser** (Palast an der Kaimauer, Viertel im Bogen dahinter); Klick auf eine Stadt zeigt sie groß von innen, ohne Organigramm. Wächst in 4 Stufen (Konak → Karawanenstadt → Stadt der Köşks → Hauptstadt) mit 18 Gebäuden (Basar, Hamam, Moschee, Galata-Turm, Tulpengarten …). Erzeugt von `generators/ottoman_city.py` | Free |
| `catalog/tree.json` | Firma als Baum, **mit eigener Welt** (`world`: Anordnung Baum, Stamm/Ast/Blatt/Vogel/Wiese, Wörter Tree/Branch/Leaf, wächst vom Setzling zum Wald) zum Testen des Shops | Free |

Jedes JSON enthält Dark- und Light-Farben, eine feste Schriftwahl, ein Logo-SVG und ein Background-SVG. Die SVGs sind inline im JSON, damit keine externen Dateien oder Netzwerkzugriffe nötig sind.

## Einreichen und testen

**Ohne Code:** Kunden bauen ein Design im **Design-Studio** (`/account/designs/studio`, Vorlagen = diese Dateien). Anleitung in einfacher Sprache: [`docs/kunden-anleitung-design-studio.md`](../docs/kunden-anleitung-design-studio.md).


1. Mit einem Designer-/Kundenkonto im Portal anmelden.
2. `/account/designs` öffnen.
3. Eine JSON-Datei aus `catalog/` auswählen und einreichen (oder den Inhalt einfügen).
4. Hyperstead validiert das Datenformat und startet die doppelte KI-Prüfung. Eine Einreichung erscheint nicht sofort im Shop.
5. Der Betreiber prüft sie unter `/admin/designs`. Nur Status `ai_pass` kann manuell freigeben. Erst danach erscheint das Design unter `/designs`.
6. In einer Test-Instanz im Bereich **Appearance & design** auswählen. Dark und Light Mode, Logo, Hintergrund und Lesbarkeit prüfen.

**Wichtig:** Die vier Pakete sind auf `price_cents: 0` gesetzt, damit sie als kostenlose Testdesigns eingereicht werden können. Preis und Verkaufsstatus bitte erst nach der visuellen und rechtlichen Prüfung ändern. Die Shop-Freigabe bleibt eine bewusste Betreiberentscheidung.

## Was der aktuelle Code unterstützt

- Optional `world` = Welt-Paket nur aus Daten: `layout` (orbits/grid/tree/network), `figures` (lead, team, member Pflicht; messenger, scenery freiwillig, je SVG), `motion` (feste Liste), `words` (je max. 24 Zeichen, ohne Links). Die App zeigt sie unter „Modern“ als „✨ <Name> (all companies)“.

- Farben über die feste Variablenliste in `designs.py` (Dark: `colors`, Light: `colors_light`).
- Schrift ausschließlich aus `system`, `serif`, `mono`, `rounded`.
- Optional `logo_svg` und `background_svg` als reines SVG.
- Keine JavaScript-/HTML-Themes, CSS-Styles, externen Bilder, URLs, Fonts, Tracking, Animationen oder eigenen Visualisierungs-Engines.
- SVG-Limit 100 KB, max. 2.500 Elemente; JSON-Limit 500 KB (ohne Rasterbilder). Welt-Bilder dürfen auch PNG/WebP/JPEG sein (siehe `SCHEMA.md`). Die Upload-Validierung ist maßgeblich.

Die Shop-Karten zeigen aktuell den Background-SVG-Ausschnitt und Farbfelder; das Logo wird nach Aktivierung in der Markenposition der Kundeninstanz angezeigt. Das Background-SVG wird als Hintergrund von `#vp` verwendet.

## Prompt-Dateien

Die passenden Generator-Prompts liegen separat in `prompts/`. Sie dokumentieren Motiv, Stil, technische Grenzen und den vorgesehenen Dateipfad. Eine neu generierte SVG muss vor Upload durch `designs.py: validate()` laufen.

## Scope

Nur Theme-Daten und Dokumentation. Keine Änderungen an Shop-Backend, Datenbank, Zahlungslogik, Moderation, Kundeninstanzen oder Deployment.
## Lokal validieren

Im Repository-Root ausführen:

```bash
python design-shop/validate_catalog.py
```

Das Skript importiert die echte Produktionsvalidierung aus `designs.py` und prüft alle JSON-Dateien in `catalog/`. Es nimmt keine Verbindung zum Portal auf und verändert keine Daten.

