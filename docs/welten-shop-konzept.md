# Welten-Shop: Konzept (Entwurf, wartet auf ABIs ok)

Stand 2026-11-20. Nur Konzept und Plan, noch kein Code. Nichts davon ist gemergt oder ausgerollt.

## 1. Ziel

Kunden und Designer sollen eigene Designs **und ganze Welten** (wie Stadt, Kosmos, Molekül) bauen, zur Prüfung einreichen
und im Shop anbieten können. Vorbild für den **Ablauf** sind TradingView und der Play Store: bauen, einreichen, prüfen,
veröffentlichen, später daran verdienen. Vorbild ist **nicht** Pine Script: Niemand soll programmieren müssen.

Drei Bedingungen von ABI:

1. **Leicht für Laien.** Eine Welt entsteht durch Auswählen und Hochladen, nicht durch Programmieren.
2. **Sicher.** Keine Einreichung darf das System, andere Instanzen oder andere Kunden gefährden.
3. **Sichtbar.** Die Welten sollen Hyperstead bekannter und attraktiver machen.

## 2. Was es heute schon gibt (wird weiterverwendet)

| Teil | Datei | Was es kann |
|---|---|---|
| Theme-Format und Prüfung | `designs.py` | Design = nur Daten: 19 Farbnamen, 4 Schriften, `logo_svg`, `background_svg`. SVG nur aus einer Positivliste, keine Skripte, Styles, Bilder, Links, Animationen. Abweichungen werden abgelehnt, nie „repariert“. Vor jeder Auslieferung wird erneut geprüft (`revalidate_for_use`). |
| Prüf-KI | `design_review.py` | Zwei Prüfungen (Sicherheit, Falschaussagen), „pass“ nur, wenn beide klar „pass“ sagen. Unklares zählt als „unknown“. |
| Shop | `portal.py` | `/account/designs` (einreichen), `/admin/designs` (Betreiber gibt frei, nur nach `ai_pass`), `/designs` (Shop), Lizenzen, Kauf per Stripe (nur Attrappe getestet), Gebühr `design_fee_pct`. |
| Beispiel-Themes | `design-shop/` | Aurora Canopy, Obsidian Orbit, Desert Atelier, Schema-Doku, `validate_catalog.py` (nutzt die echte Prüfung, alle 3 bestehen). |
| Welten (Code) | `static/index.html` | `HUB_DRAW = {stadt, kosmos, molekuel}` plus Organigramm (Baum, Gliederung, Kreis) und Bauplan. Fest im Code, Vanilla-JS + SVG. |

Grenze heute: Ein Theme ändert Farben, Schrift, Logo und Hintergrund. **Neue Welten gibt es nur per Code-Release.**

## 3. Drei Wege

### A: Feste Welten im Code
Wir bauen weitere Welten (z. B. Hafen, Inselkarte, U-Bahn-Netz) fest ein.
- Plus: am sichersten, gut testbar.
- Minus: Jede Welt braucht ein Release. Kunden und Designer können nichts selbst beitragen und nichts verdienen.

### B: Welt-Baukasten (Empfehlung)
Eine Welt ist ein **Welt-Paket aus reinen Daten**, wie heute ein Theme. Es wählt aus festen, von uns gebauten Bausteinen:

| Baustein | Woraus man wählt | Wer liefert ihn |
|---|---|---|
| **Anordnung** (Layout) | feste Liste, z. B. Raster (Stadt), Umlaufbahnen (Kosmos), Netz (Molekül), Baum, Inseln, Ringe | wir, per Release (Weg A) |
| **Figuren** (Symbole) | je Rolle ein SVG: Leitung, Abteilung, Mitarbeiter, Fahrzeug/Bote, Verbindung | Autor, geprüftes SVG |
| **Kulisse** | Himmel, Boden, Rand, Dekor-Teile (Bäume, Wolken, Sterne) | Autor, geprüftes SVG |
| **Farben und Schrift** | wie heute (`designs.py`) | Autor |
| **Bewegung** | feste Liste: aus, kreisen, drehen, pulsieren, fahren | wir, Autor wählt nur |
| **Namen** | wie Dinge heißen (z. B. „Hafen“ statt „Firma“, „Schiff“ statt „Abteilung“) | Autor, nur Text, geprüft |

So entstehen viele Welten (Hafen, Wald, Weltraumstation, Bauernhof, Unterwasser …), ohne dass fremder Code läuft.
Wer eine neue **Anordnung** braucht, wünscht sie sich, und wir bauen sie als Baustein für alle ein (Weg A).

- Plus: kein fremder Code, gleiche Prüfung wie Themes, einfach genug für Laien, Autoren können verdienen.
- Minus: Anordnungen sind begrenzt. Der Renderer und der Baukasten-Editor sind einige Pakete Arbeit.

### C: Code-Welten von Kunden (nicht empfohlen)
Autoren liefern eigenes JavaScript (auch in einem abgeschotteten iframe oder als WebAssembly).
- Plus: unbegrenzte Freiheit.
- Minus: Fremdes JavaScript läuft im Browser des Kunden, mitten in seiner Instanz. Lücken in Sandbox und CSP wurden schon oft
  gefunden, und eine Prüf-KI kann bösartigen Code nicht verlässlich erkennen. Außerdem ist es für Laien zu schwer. `designs.py`
  schließt das bewusst aus („Eigene Welten mit Code gibt es NICHT“).

**Empfehlung: B als Grundlage, A für neue Anordnungen und unsere eigenen Vorlage-Welten, C nicht.**
Die Antwort des Hyperstead-CEO (eigene Layout-Sprache „HLS“ mit Ausdrücken wie `max(8, nodes.count()/3)`) geht in die
richtige Richtung, ist aber noch zu nah an Programmieren. Der Baukasten hat **keine Formeln**, nur Auswahl und Bilder.

## 4. So einfach wird es für Laien

1. **Welt-Baukasten im Browser** (im Portal, `/account/worlds/new`): Anordnung anklicken, Figuren und Kulisse hochladen oder
   aus einer Vorlage nehmen, Farben wählen. Daneben die Live-Vorschau mit einer Beispielfirma. Kein JSON tippen.
2. **Vorlagen zum Abwandeln:** Unsere eigenen Welten (Stadt, Kosmos, Molekül) gibt es als Welt-Paket zum Kopieren.
3. **Bilder per KI:** Wer nicht zeichnen kann, beschreibt die Figur in Worten. Eine Hilfe (Prompt-Vorlagen wie heute in
   `design-shop/prompts/`) erzeugt passende SVGs. Diese laufen danach durch dieselbe Prüfung wie alles andere.
4. **Prüfknopf vor dem Einreichen:** Der Baukasten zeigt sofort, was nicht erlaubt ist, in einfachen Sätzen.

## 5. Sicherheit (gilt für jede Einreichung)

- Welt-Pakete sind **nur Daten**. Kein JavaScript, keine Styles, keine Bilder als Datei-Links, keine externen Adressen,
  keine Schriftdateien, kein Tracking. Die SVG-Regeln aus `designs.py` gelten unverändert (`clean_svg`).
- Grenzen: Paket max. 500 KB, je Figur max. 100 KB und 2.500 Elemente, max. 40 Figuren/Dekor-Teile. Der Renderer zeichnet
  höchstens eine feste Zahl Dekor-Teile je Bild (gegen absichtlich langsame Welten).
- Die Instanz prüft jedes Paket **vor jeder Anzeige erneut** (wie `revalidate_for_use`). Texte werden nur als Text
  eingesetzt, nie als HTML.
- Eine Welt ändert nur das **Aussehen**. Sie sieht keine Firmendaten außer dem, was die Anordnung ihr zum Zeichnen gibt,
  und sie kann nichts senden. Klicks, Rechte und Daten bleiben bei Hyperstead.
- Jede Instanz ist ein eigener Container mit eigener Datenbank (Cloud-Architektur). Eine fehlerhafte Welt kann
  höchstens die Anzeige in einer Instanz stören. Der Kunde kann jederzeit auf „Standard“ zurückschalten.
- Gesperrte Welten werden sofort für alle abgeschaltet (Status `disabled`), Instanzen fallen dann auf den Standard zurück.

## 6. Prüfkette (vereinbart mit ABI am 2026-11-20)

```
Autor reicht ein
  -> 0. Regelprüfung im Code (kein KI-Urteil: Format, SVG-Positivliste, Größen)
  -> 1. KI A „Wächter“: Sicherheit und Falschaussagen
  -> 2. KI B „Kurator“: ANDERES Modell, prüft KI A gegen Halluzination, dazu Optik und Lesbarkeit
  -> 3. CEO der Firma (KI-Agent) schreibt den Freigabebericht an ABI
  -> 4. ABI schreibt „ok“
  -> 5. Veröffentlichung im Shop (nur ein Status in der Portal-Datenbank, kein Git, kein Deployment)
```

0. **Regelprüfung:** `designs.validate`/`clean_svg` und später `welten.py`. Was hier scheitert, kommt nie zu einer KI.
   Keine KI kann diese Regeln überstimmen.
1. **KI A „Wächter“:** wie heute `design_review.review_twice`, erweitert um Welt-Fragen (irreführende Figuren, nachgemachte
   Marken, falsche Hinweise wie „offiziell“, anstößige Inhalte). Unklar = durchgefallen.
2. **KI B „Kurator“:** ein **anderes Modell** (am besten anderer Anbieter), ohne Kenntnis des Urteils von KI A. Sie bekommt
   das Paket und Bildschirmfotos aus einer Test-Instanz (Handy und PC, hell und dunkel). Jeder Fund muss eine **konkrete
   Stelle** im Paket nennen (Feld, Figur, Text). Ein Fund ohne Beleg zählt als Halluzination. Danach vergleicht der Code
   beide Urteile.
3. **CEO-Bericht:** Sagen A und B klar „pass“, schreibt der CEO-Agent einen kurzen Bericht (Autor, Vorschaubilder, beide
   Urteile). Sind A und B uneins, steht der Konflikt oben im Bericht. Fällt A durch, geht die Einreichung ohne Bericht an
   den Autor zurück.
4. **ABIs ok:** Ohne ABIs ok wird nichts veröffentlicht.
5. **Veröffentlichen:** Erst danach setzt der CEO den Status auf veröffentlicht (im Portal ein Klick, protokolliert).

Feste Regeln für die Prüf-KIs:
- Die Prüf-KIs laufen mit den **Schlüsseln der Plattform**, nie mit dem Schlüssel des Autors oder eines Kunden. Sonst
  könnte ein Autor seinen eigenen Prüfer bestimmen.
- Die Cloud hat kein Ollama (`PCL_CLOUD` sperrt es). Die Prüf-KIs im Portal sind darum Anbieter mit API. Ein kleines
  lokales Modell auf dem Pi kann ein Testlauf sein, ist aber kein Ersatz für die Prüfung im Portal.
- Text in der Einreichung ist Daten, nie Anweisung (wie heute in `design_review.py`).

Jeder Schritt wird mit Zeit, Prüfer und Begründung gespeichert (nur anhängen, nie ändern). Der Autor sieht den Stand und
die Gründe einer Ablehnung in einfachen Sätzen.

## 7. Bekanntheit und Attraktivität

- **Galerie** im öffentlichen Shop mit großen Vorschaubildern und Autorname (mit Link zum Autorprofil).
- **Teilen-Bild:** Jede veröffentlichte Welt bekommt ein Vorschaubild für soziale Netze („Gebaut mit Hyperstead“).
- **Welt der Woche** auf der Startseite.
- **Kostenlose Welten zuerst.** Viele gute Gratis-Welten locken mehr Menschen als wenige teure.
- Später: Wettbewerb „Baue deine Firmenwelt“ (nur mit ABIs ok, keine Veröffentlichung ohne ok).

## 8. Geld verdienen (späterer Schritt, noch nicht bauen)

Erst wenn Galerie und Prüfkette laufen. Braucht Stripe Connect (Auszahlung an Autoren), Verkäufer-AGB, Steuerfragen und
eine feste Gebühr. Die Plattform hat dafür schon `design_fee_pct` und `design_sales`. Keine Käufe und Zahlungen ohne ABIs ok.

## 9. Pakete (klein, je eigener Branch und PR)

Nach Firmenwissen entsteht alles, was in der Instanz läuft, **zuerst lokal in `hyperstead-neu`** und kommt dann als eigenes
Paket in die Cloud („Übernommen aus hyperstead-neu <Commit>“). Shop, Prüfkette und Rollen gehören nur ins Cloud-Repo.

| Paket | Repo | Inhalt | Fertig, wenn |
|---|---|---|---|
| W0 | Cloud | Dieses Konzept und die Anleitung `docs/welten-anleitung.md` | ABI hat A/B/C entschieden |
| W1 | lokal, dann Cloud | `welten.py`: Format des Welt-Pakets und Prüfung (nutzt `designs.clean_svg`), Validator in `design-shop/validate_catalog.py` für Welten, Tests | Tests grün, alle Beispiele bestehen |
| W2 | lokal, dann Cloud | Renderer: Stadt, Kosmos und Molekül zeichnen mit Figuren und Kulisse aus einem Welt-Paket, Rückfall auf Standard | gleiche Welt sieht ohne Paket aus wie heute, Tests grün |
| W3 | lokal, dann Cloud | Zwei neue Anordnungen als Bausteine (Vorschlag: Inseln/Karte und Ringe/Hafen) | ABI hat sie im Browser gesehen |
| W4 | Cloud | Prüfkette im Portal: Status `submitted -> rules_ok -> a_pass -> b_pass -> report -> published`, zweite Prüf-KI mit Belegpflicht, CEO-Bericht, Protokoll | Tests mit Attrappen grün |
| W5 | Cloud | Test-Instanz für Prüfungen (über den Verwalter, ohne Kundendaten), Bildschirmfotos per Playwright (schon im Projekt, kein Puppeteer) | echter Docker-Test auf dem Pi |
| W6 | Cloud | Welt-Baukasten im Portal (Auswählen, Hochladen, Live-Vorschau, Prüfknopf) | ein Laie baut eine Welt ohne Hilfe |
| W7 | Cloud | Galerie, Autorprofil, Teilen-Bild, Welt der Woche | sichtbar auf der Startseite |
| W8 | Cloud | Verkauf und Auszahlung (Stripe Connect) | erst nach eigener Entscheidung ABIs |

Jedes Paket: Tests grün, Freigabebericht, Push und Merge nur mit ABIs ok für den genannten Stand.

## 10. Entscheidungen

Entschieden von ABI (Gespräch mit dem CEO von AetherStack, 2026-11-20):
1. Kein Programmieren für Nutzer, eine Lösung für Laien: **Weg B (Welt-Baukasten)**, Weg C nicht.
2. Zweite Prüfung durch eine **andere KI**, kein Mensch dazwischen.
3. Der CEO berichtet, ABI schreibt „ok“, erst dann veröffentlicht der CEO im Shop.
4. Die Modelle für KI A und KI B wählt ABI, sobald die Mitarbeiter eingerichtet sind.

Noch offen (Vorschläge, der CEO legt sie im Freigabebericht vor):
- Erste zwei neue Anordnungen: Vorschlag Inseln/Karte und Hafen/Ringe.
- Preise: am Anfang alle Welten kostenlos für alle Stufen. Verkauf erst mit Paket W8.
