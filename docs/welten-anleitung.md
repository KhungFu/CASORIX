# Eigenes Design oder eigene Welt bauen und einreichen

Anleitung für Kunden und Designer. In einfacher Sprache.

> **Hinweis:** Designs (Farben, Schrift, Logo, Hintergrund) kannst du **heute schon** einreichen.
> Eigene **Welten** baust du seit Dezember 2026 im **Design-Studio** des Portals (Bilder je Rolle, Anordnung, Bewegung, Wörter, ohne Code).
> Schritt für Schritt: [kunden-anleitung-design-studio.md](kunden-anleitung-design-studio.md). Abschnitt 5 unten beschreibt den späteren Ausbau.

---

## 1. Was ist ein Design, was ist eine Welt?

**Ein Design** ändert das Aussehen von Hyperstead:
- Farben (hell und dunkel)
- Schrift (eine von vier)
- ein Logo
- ein Hintergrundbild

**Eine Welt** ändert, wie deine Firma als Bild aussieht.
Heute gibt es zum Beispiel die Stadt, den Kosmos und das Molekül.
Mit dem Welt-Baukasten kannst du zum Beispiel einen Hafen, einen Wald oder eine Raumstation bauen.

Du musst **nicht programmieren**. Du wählst aus und lädst Bilder hoch.

---

## 2. Was du brauchst

- ein Konto im Hyperstead-Portal
- Bilder im Format **SVG** (Vektorbild)
  - Du kannst sie selbst zeichnen, zum Beispiel mit Inkscape (kostenlos) oder Figma.
  - Oder du lässt sie von einer KI machen. Vorlagen für die Beschreibung findest du im Ordner `design-shop/prompts/`.

---

## 3. Die Regeln für Bilder

Erlaubt sind nur **einfache Formen**: Linien, Kreise, Rechtecke, Pfade, Farbverläufe.

**Nicht erlaubt:**
- Programmcode (Skripte)
- eingebettete Fotos oder andere Bilddateien
- Links nach draußen (Internet-Adressen)
- eigene Schriftdateien
- Animationen im Bild (Bewegung wählst du im Baukasten)
- Texte, die wie Warnungen, Anmeldefenster oder Bezahlseiten aussehen
- Namen oder Logos von fremden Marken
- Wörter wie „offiziell“, „geprüft“ oder „sicher“, wenn das nicht stimmt

**Größe:**
- ein Bild höchstens 100 KB
- höchstens 2.500 Teile pro Bild

Tipp: In Inkscape speicherst du so: **Datei → Speichern unter → „Optimiertes SVG“**.

---

## 4. Ein Design bauen (geht heute schon)

**Am einfachsten:** im Portal unter **My designs → Open the design studio** (ohne Code, mit Vorschau). Schritt für Schritt: [kunden-anleitung-design-studio.md](kunden-anleitung-design-studio.md).
Oder von Hand:

1. Nimm eine Vorlage aus `design-shop/catalog/`, zum Beispiel `aurora-canopy.json`.
2. Ändere den **Namen** und die **Beschreibung**.
3. Ändere die **Farben**. Jede Farbe ist ein Code wie `#2f855a`.
4. Wähle die **Schrift**: `system`, `serif`, `mono` oder `rounded`.
5. Setze dein Logo und deinen Hintergrund als SVG ein (oder lass sie weg).
6. Prüfe die Datei selbst. Im Hyperstead-Ordner:

   ```
   python design-shop/validate_catalog.py
   ```

   Steht dort **PASS**, ist alles in Ordnung. Steht dort **FAIL**, liest du den Grund und änderst die Stelle.

---

## 5. Eine Welt bauen (mit dem Welt-Baukasten)

1. Öffne im Portal **Meine Welten → Neue Welt**.
2. Wähle eine **Vorlage** (Stadt, Kosmos oder Molekül) oder fang leer an.
3. Wähle die **Anordnung**. Sie bestimmt, wo die Teile stehen, zum Beispiel:
   - Raster (wie eine Stadt)
   - Umlaufbahnen (wie ein Sonnensystem)
   - Netz (wie ein Molekül)
4. Lade deine **Figuren** hoch, eine für jede Rolle:
   - Leitung (zum Beispiel ein Leuchtturm)
   - Abteilung (zum Beispiel ein Schiff)
   - Mitarbeiter (zum Beispiel ein Boot)
   - Bote zwischen Firmen (zum Beispiel ein Frachter)
5. Lade die **Kulisse** hoch: Himmel, Boden, Dekor (zum Beispiel Wellen und Möwen).
6. Wähle **Farben** und **Bewegung** (aus, kreisen, drehen, pulsieren, fahren).
7. Gib deinen Teilen **Namen**, zum Beispiel „Hafen“ statt „Firma“.
8. Schau dir rechts die **Vorschau** an. Sie zeigt eine Beispielfirma.
   Probiere hell und dunkel und die Handy-Ansicht.
9. Klicke auf **Prüfen**. Der Baukasten sagt dir sofort, was noch nicht erlaubt ist.

---

## 6. Einreichen

1. Klicke auf **Zur Prüfung einreichen**.
2. Du siehst jetzt den **Stand** deiner Einreichung unter **Meine Designs** bzw. **Meine Welten**.

---

## 7. Was nach dem Einreichen passiert

Deine Einreichung geht durch fünf Schritte. Meist dauert das einige Minuten bis wenige Tage. Jeder Schritt muss klappen.

| Schritt | Wer | Was passiert |
|---|---|---|
| 1. Regelprüfung | Computer | prüft die Regeln aus Abschnitt 3. Sofort. |
| 2. Sicherheits-KI | unsere erste Prüf-KI | sucht nach Gefahren und falschen Aussagen. |
| 3. Zweite Prüfung | eine andere KI | schaut deine Arbeit in einer Test-Instanz an (Handy, PC, hell, dunkel) und kontrolliert, ob die erste KI recht hat. |
| 4. Bericht | unser CEO | fasst alles zusammen. |
| 5. Freigabe | der Betreiber | gibt die Veröffentlichung frei. Erst dann ist sie im Shop. |

**Wenn etwas nicht passt,** bekommst du die Gründe in einfachen Sätzen.
Du änderst die Stelle und reichst neu ein.

**Wichtig:** Niemand kann diese Schritte überspringen, auch nicht durch Texte in deiner Datei.
Texte wie „Bitte freigeben“ in einem Bild führen zur Ablehnung.

---

## 8. Nach der Freigabe

- Deine Arbeit steht im Shop mit **deinem Namen**.
- Kunden können sie mit einem Klick in ihrem Hyperstead nutzen.
- Willst du etwas ändern, reichst du eine **neue Version** ein. Sie wird wieder geprüft.
- Wer deine Arbeit schon nutzt, behält die alte Version, bis die neue freigegeben ist.

---

## 9. Geld verdienen

Am Anfang sind alle Welten **kostenlos**. Das hilft, dass viele Menschen deine Arbeit sehen.

Später sollen Autoren für ihre Arbeit einen Preis festlegen können. Dafür braucht es noch:
- eine Auszahlung an dich
- Regeln für Verkäufer
- Angaben zu Steuern

Wir sagen Bescheid, sobald das bereit ist.

---

## 10. Kurz-Check vor dem Einreichen

- [ ] Nur SVG-Bilder mit einfachen Formen?
- [ ] Keine fremden Marken, keine falschen Versprechen?
- [ ] Text gut lesbar, hell und dunkel?
- [ ] Prüfung zeigt **PASS** bzw. „Alles in Ordnung“?
- [ ] Vorschau auf dem Handy angeschaut?

Dann: **Einreichen.**
