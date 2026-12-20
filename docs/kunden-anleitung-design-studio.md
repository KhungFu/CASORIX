# Deine eigene Welt bauen und im Shop verkaufen

Anleitung für Kunden. In einfacher Sprache. Du brauchst **keinen Code**.

Beispiel in dieser Anleitung: die Welt **„Tree“** (Baum). Jede Firma wird damit ein Baum im Wald:
der Stamm ist die Leitung, die Äste sind die Teams, jeder KI-Mitarbeiter ist ein Blatt, Vögel fliegen zwischen Partnerfirmen.

---

## Was du bauen kannst

Im Shop heißt das **Design**. Ein Design kann zwei Dinge mitbringen:

**1. Das Aussehen der App**
- **Name** und **Text** für den Shop (das schreibst du selbst)
- **Farben** für den dunklen und den hellen Modus
- **Schrift** (eine von vier)
- ein **Logo** und ein **Hintergrundbild** (SVG)
- einen **Preis** (kostenlos oder 1 bis 999 Euro)

**2. Eine eigene Welt** (wie Stadt, Kosmos oder Molekül, nur von dir)
- **Bilder für jede Rolle** (SVG): Leitung, Team, Mitglied, dazu freiwillig ein Bote zwischen Partnerfirmen und eine Kulisse.
  Beim Beispiel „Tree“: Stamm, Ast, Blatt, Vogel, Abendwiese.
- **Anordnung** aus einer festen Liste: Umlaufbahnen (wie der Kosmos), Raster (wie die Stadt), Baum, Netz (wie das Molekül).
- **Bewegung** aus einer festen Liste: steht still, dreht sich, pulsiert, kreist, schwingt, Bote fliegt hin und her.
- **Deine Wörter**: zum Beispiel „Baum“ statt „Firma“, „Ast“ statt „Team“, „Blatt“ statt „Mitglied“.

Die Welt besteht **nur aus Bildern und Wörtern, ohne Programmcode**. Darum kann sie keinem Kunden schaden.
Wer dein Design nutzt, findet die Welt in der App im Grafik-Menü unter „Modern“ mit ihrem Namen (z. B. „✨ Forest“).

---

## Was du brauchst

| Was | Wofür | Womit |
|---|---|---|
| Konto im Hyperstead-Portal | Bauen, Einreichen, Verkaufen | Portal → **Start free trial** |
| Browser (Handy oder PC) | Das **Design-Studio** | Chrome, Firefox, Safari, Edge |
| Logo und Hintergrund als **SVG** (freiwillig) | Bilder für deine Welt | Inkscape (kostenlos), Figma, oder eine KI (Vorlage unten) |
| Für Verkauf: Zahlung ist beim Betreiber eingerichtet | Kunden können bezahlen | Macht der Betreiber |

---

## Der einfachste Weg: nur hochladen

Ganz oben im Studio steht der Kasten **⚡ The easy way: just upload your pictures**.

1. Deine Bilder auswählen (SVG, PNG, WebP oder JPEG), oder eine ZIP-Datei mit allen Bildern (höchstens 50 MB, Ordner im ZIP sind egal, README/JSON-Dateien werden übersprungen).
2. Wenn du willst, einen Namen für deine Welt eintragen.
3. Den Haken **With motion** setzen oder wegnehmen: mit Bewegung oder ruhig.
   Darunter zwei Haken, beide standardmäßig aus: **Visitors may turn the world around** (Drehen) und **Visitors may tilt the world back** (Neigen). Ohne Haken bleibt die Welt immer gerade. Zoomen geht immer, dafür gibt es keinen Haken. Dieselben zwei Haken stehen auch in Abschnitt 10 des Studios.
4. Auf **⚡ Build my world** drücken.

Hyperstead erkennt an den Dateinamen, welches Bild was ist:

| Dateiname enthält | wird zu |
|---|---|
| `lead`, `leitung`, `boss`, `chef`, `palace`, `palast`, `saray`, `castle`, `schloss` | Leitung |
| `team`, `gruppe`, `abteilung` (sonst auch `bazaar`, `market`, `markt`, `pazar`, `carsi`) | Team |
| `member`, `mitarbeiter`, `agent` | Mitglied |
| `bote`, `messenger`, `bird`, `vogel`, `ship`, `schiff` | Bote zwischen Partnerfirmen |
| `kulisse`, `background`, `hintergrund` | Kulisse (auch Hintergrund der App) |
| `boden`, `ground`, `insel` | Boden unter jeder Firma |
| `wachstum-01-…`, `stage-02-…`, `stufe-03-…` | Wachstumsstufen in dieser Reihenfolge |
| `preview`, `vorschau`, `cover`, `screenshot`, `thumbnail` | wird ausgelassen (Vorschaubild, gehört nicht in die Welt) |
| alles andere | Gebäude, die mit den Punkten dazukommen |

Fehlt ein Bild, nimmt Hyperstead ein anderes dafür. Ein einziges Bild reicht schon.
PNG/JPEG-Bilder auf einfarbig weißem oder hellgrauem Grund (typisch für Bild-KIs) stellt Hyperstead selbst frei: der helle Rand wird durchsichtig.
Die Kulisse und der Boden werden nicht freigestellt.
Die Stufen bekommen feste Punkte (0, 100, 300, 700, 1500, 3000), die Welt wächst von selbst.
Danach siehst du alles im Studio und kannst noch etwas ändern oder gleich einreichen.

Den genauen Aufbau einer Design-Datei (für eine KI wie ChatGPT) beschreibt `docs/welt-schema.md`.

## Schritt für Schritt

### 1. Studio öffnen

Am schnellsten: Öffne den Shop (**Designs** oben im Menü, Adresse `/designs`) und klicke **Upload your world**.
Bist du noch nicht angemeldet, meldest du dich an oder legst ein Konto an und landest danach direkt im Studio.
Oder: **Account → My designs → Open the design studio**. Die Adresse ist `/account/designs/studio`.

### 2. Beispiel wählen

Oben steht **Start from an example**. Wähle **Tree** und klicke **Start**.
Du kannst auch **Empty** wählen und ganz neu anfangen.

### 3. Texte schreiben

- **Name in the shop:** 3 bis 50 Zeichen. Zum Beispiel `Old Oak` oder `Harbour Lights`.
  Erlaubt sind Buchstaben, Zahlen und `. _ & ' -`.
- **Text for the shop:** bis 400 Zeichen. Schreib, was deine Welt besonders macht.
  Zum Beispiel: *„Deine Firma als Baum: der Chef ist der Stamm, die Teams sind die Äste.“*

Nicht erlaubt: Wörter wie „offiziell“, „geprüft“ oder „sicher“, wenn das nicht stimmt.
Keine fremden Marken. Keine Texte, die wie Warnungen oder Anmeldefenster aussehen.

### 4. Preis festlegen

- `0` = kostenlos
- `4,99` = 4,99 Euro

Bei verkauften Designs behält Hyperstead eine Gebühr. Die Höhe steht oben im Studio.

### 5. Farben wählen

Klicke auf ein Farbfeld. Es gibt zwei Gruppen:

- **Colours, dark mode** = dunkler Modus
- **Colours, light mode** = heller Modus

Tipp: Text muss auf dem Hintergrund gut lesbar sein. Hell auf dunkel oder dunkel auf hell.

### 6. Schrift wählen

`system` (normal), `serif` (wie ein Buch), `mono` (wie eine Schreibmaschine), `rounded` (rund und freundlich).
Tree nutzt `rounded`.

### 7. Logo und Hintergrund hochladen (freiwillig)

- **Logo:** quadratisch, gut erkennbar auch ganz klein.
- **Hintergrund:** breit, etwa 16:10, ruhig, damit die Karten darauf lesbar bleiben.

Die Bilder deiner **Welt** (Leitung, Team, Mitglied, Bote, Kulisse, Boden, Stufen, Gebäude) dürfen **SVG** oder **PNG/WebP/JPEG** sein.
Logo und App-Hintergrund bleiben **nur SVG**.

- **SVG:** nur einfache Formen (Linien, Kreise, Rechtecke, Pfade, Farbverläufe). **Keine** Schrift, Fotos, Links, Skripte oder Animationen. Höchstens 100 KB je Bild.
- **PNG/WebP/JPEG:** z. B. Bilder aus einer Bild-KI. Höchstens 12 MB je Bild. Hyperstead rechnet jedes Bild neu (nur die Pixel, ohne versteckte Daten),
  verkleinert es (Figuren 768 px, Kulisse und Boden 1600 px) und speichert es als PNG. Ist das PNG danach noch über 1,6 MB (fotoartige Bilder),
  rechnet Hyperstead es Stufe für Stufe kleiner, statt es abzulehnen. Am besten mit durchsichtigem Hintergrund, damit die Figur frei steht.
  Die Prüf-KI kann Bilder nicht ansehen, darum schaut sich der Betreiber jedes PNG-Bild selbst an, bevor es in den Shop kommt.

So machst du ein SVG:
- **Inkscape:** zeichnen, dann *Datei → Speichern unter → „Optimiertes SVG“*.
- **KI:** Gib der KI die Beschreibung aus `design-shop/prompts/tree.md` und ändere das Motiv.

### 8. Deine eigene Welt (freiwillig)

Öffne **10. Your own world** und setze den Haken **This design brings its own world**.

1. **Layout** wählen: Orbits (Umlaufbahnen), Grid (Raster), Tree (Baum), Network (Netz) oder Harbour (Hafenstadt an der Küste).
2. **Bilder hochladen**, je eins für:
   - **Lead** = die Leitung (Pflicht), z. B. eine Sonne oder ein Stamm
   - **Team** = eine Abteilung (Pflicht), z. B. ein Planet oder ein Ast
   - **Member** = ein KI-Mitarbeiter (Pflicht), z. B. ein Mond oder ein Blatt
   - **Messenger** = Bote zwischen Partnerfirmen (freiwillig), z. B. ein Raumschiff oder ein Vogel
   - **Scenery** = Kulisse dahinter (freiwillig, breit wie 16:10)
   - **Ground** = Boden unter jeder Firma (freiwillig), z. B. eine Insel oder eine Wiese. Er wird auf die Größe der Firma gezogen.

   Figuren am besten **quadratisch** zeichnen, mit viel Rand, ohne Hintergrund.
3. **Motion** wählen: Wie bewegt sich jede Rolle?
4. **Wörter** eintragen (je höchstens 24 Zeichen): Name der Welt, Wort für Firma, Leitung, Team, Mitglied, Bote.
   Keine Links, keine Internet-Adressen.

Oben in der Vorschau siehst du eine Beispielfirma in deiner Welt.

#### Wachsen mit Punkten (freiwillig)

Firmen sammeln Belohnungspunkte für gute Arbeit. Unter **11. Growth with points** legst du fest, wie ihr Ort mit den Punkten wächst.

- **Stufen** (bis 6): ein Name und ab wie vielen Punkten, zum Beispiel *Setzling ab 0*, *Jungbaum ab 100*, *Wald ab 1500*.
  Jede Stufe braucht mehr Punkte als die davor. Wenn du willst, gibst du der Stufe ein **eigenes Bild**. Es ersetzt dann auf dieser Stufe das Bild der Leitung.
- **Gebäude** (bis 32): Name, ab wie vielen Punkten, **wo** (hinter, links, rechts, vor dem Ort, auf dem Wasser, rundherum), **Größe**, **wie viele** und ein Bild.
  Wählst du Branchen aus, erscheint das Gebäude nur bei Firmen dieser Branche, zum Beispiel mehr Lagerhäuser bei Handel und Werften bei Software.
  Unten stehen immer drei leere Zeilen. Brauchst du mehr, drücke auf Vorschau, dann kommen neue Zeilen dazu.

Wichtig:

- Gleiche Punkte ergeben immer dasselbe Bild, ohne Zufall.
- Gebaute Gebäude bleiben stehen.
- Neue Gebäude erscheinen in der App mit einer kurzen Bauanimation.
- Die Punkte ändern nur das Bild, nie das Team.

In der Vorschau zeigt eine Tabelle, was eine Firma bei welcher Punktzahl sieht. Die Beispiele **Harbour** (Hafenstadt) und **Tree** (vom Setzling zum Wald) zeigen, wie es geht.

### 9. Prüfen und ansehen

Klicke **Check and preview**.

- Rechts (auf dem Handy unten) siehst du eine kleine Kopie der App, **dunkel und hell**.
- Gibt es ein Problem, steht oben **Please fix this** mit dem Grund. Ändere die Stelle und prüfe noch einmal.

### 10. Sichern

Klicke **Download my design**. Du bekommst eine Datei, zum Beispiel `old-oak.json`.
Damit kannst du später weiterarbeiten: Datei öffnen, Inhalt in **For experts: the code of your design** einfügen, **Use this code** klicken.

### 11. Einreichen

Klicke **Submit to the shop**. Den Stand siehst du unter **My designs**.

---

## Was nach dem Einreichen passiert

| Schritt | Wer | Was |
|---|---|---|
| 1. Regelprüfung | Computer | prüft Farben, Bilder, Wörter, Anordnung und Bewegung. Sofort. Code wird abgelehnt. |
| 2. Sicherheits-KI | erste Prüf-KI | sucht Gefahren und schlecht lesbare Farben. |
| 3. Text-KI | zweite Prüf-KI | sucht falsche Versprechen und fremde Marken, auch in deinen Wörtern. |
| 4. Freigabe | Betreiber | schaut es an und gibt es frei. |

Erst dann steht dein Design im **Shop** (`/designs`) mit deinem Namen.
Wenn etwas nicht passt, steht der Grund unter **My designs**. Ändere es und reiche neu ein.

---

## Verkaufen

- **Kostenlos:** Kunden klicken **Use this design**.
- **Mit Preis:** Kunden klicken **Buy**, bezahlen und können es danach nutzen.
- Jeder Verkauf wird gebucht (Betrag und Gebühr).
- Willst du etwas ändern, reichst du eine **neue Version** ein. Sie wird wieder geprüft.

---

## Kurz-Check

- [ ] Name und Text selbst geschrieben, ohne falsche Versprechen?
- [ ] Text gut lesbar, dunkel und hell?
- [ ] Bilder als SVG oder PNG, ohne Schrift und ohne fremde Marken?
- [ ] Bei einer Welt: Leitung, Team und Mitglied hochgeladen und Wörter eingetragen?
- [ ] **Check and preview** zeigt kein Problem?
- [ ] Design als Datei gesichert?

Dann: **Submit to the shop.**

---

## Für den Betreiber: den Shop mit „Tree“ testen

1. Betreiberbereich → **Design shop**: Prüf-KI eintragen (ohne sie bleibt jedes Design auf „Waiting for the review AI“).
2. Mit einem Testkunden das Studio öffnen, **Tree** starten, Name z. B. `Tree Test`, Preis `0`, **Submit to the shop**.
   (Oder `design-shop/catalog/tree.json` unter **My designs** hochladen.)
3. Nach der KI-Prüfung steht es unter **Design shop** auf „Passed the AI check“. **Approve** klicken.
4. `/designs` öffnen: Tree steht im Shop. Mit einem anderen Kunden **Use this design** klicken.
   (Kunden im Tarif Starter brauchen dafür ein bezahltes Design oder einen höheren Tarif.)
5. In dessen Instanz: Farben, Logo oben links und Hintergrund prüfen, hell und dunkel. Dann im Grafik-Menü unter „Modern“ **✨ Forest (all companies)** wählen: jede Firma ist ein Baum, Partnerfirmen verbindet ein Vogel. Antippen zoomt hinein (Innenansicht wie die Stadt).
6. Bezahlt testen: Preis `1,00`, Stripe im Testmodus, **Buy**.
