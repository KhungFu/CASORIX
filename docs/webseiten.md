# Firmen-Webseiten mit eigener Domain und Auftragsformular

Wunsch ABI 2026-11-12: Die Firmen in Hyperstead sollen in der echten Welt erreichbar sein. Wer z. B. eine Werbeagentur in Bursa sucht,
findet die Webseite der Firma und kann dort einen Auftrag geben. Hyperstead ist dabei nur die **Plattform** (wie Shopify):
Betreiber der Webseite ist der Kunde. Er trägt die Pflichtangaben ein und haftet für Inhalt und Aufträge.

## So geht eine Firma online
1. Das Team baut die Seite im Ordner `www/` des Projekts (`www/index.html`, dazu CSS, Bilder, Skripte mit relativen Pfaden).
2. Seitenleiste **📁 Files & connections → 🌐 Website**: Domain (z. B. `www.reklam-bursa.com`), Sprache (en/de/tr) und Pflichtangaben
   (Name, Anschrift, E-Mail sind Pflicht; Telefon, USt-IdNr., Register, Verantwortlicher, Hosting, eigene Zusatztexte optional).
3. Beim Domainanbieter die Domain auf den Server zeigen lassen: CNAME auf `PCL_PUBLIC_TARGET` (das Fenster zeigt es) bzw. A-Eintrag
   auf die IP des VPS für Domains ohne `www`.
4. **🌐 Publish**: `www/` wird als Schnappschuss nach `.public/` kopiert (ohne Dotdateien und Symlinks, max. `PCL_PUBLIC_MAX_FILES` 2000
   Dateien / `PCL_PUBLIC_MAX_MB` 200 MB). Erst ein neues Veröffentlichen bringt Änderungen online, halbfertige Arbeit der Agenten bleibt intern.
5. Agenten mit Recht `publish` beantragen das Veröffentlichen, der Besitzer gibt es unter „Approvals“ frei.

Die Domain gilt mit und ohne `www.`. Optional gibt es eine kostenlose Adresse `<firma>.<PCL_PUBLIC_BASE>` (braucht Wildcard-DNS).
Eine Domain kann nur ein Projekt nutzen, die Adresse der Plattform selbst ist gesperrt.

## Was Besucher sehen
- Die Seiten aus `.public/`, ohne Anmeldung. Unter der Kundendomain sind Oberfläche und `/api/` **nicht** erreichbar.
- In jede HTML-Seite setzt Hyperstead unten eine Fußzeile: Auftrag anfragen, Impressum, Datenschutz und den Hinweis,
  dass die Firma mit KI-Agenten arbeitet und ein Mensch jeden Auftrag prüft.
- Erzeugte Seiten: `/impressum` (`/imprint`, `/kunye`), `/datenschutz` (`/privacy`, `/gizlilik`), `/auftrag` (`/order`, `/siparis`).
  Die Texte sind ein Ausgangspunkt, keine Rechtsberatung. Die Datenschutzseite nennt die KI-Anbieter, die die Agenten der Firma nutzen.

## Auftragsformular
- Felder Name, E-Mail, Nachricht (10–5000 Zeichen), Einwilligung. Schutz: signierter Zeitstempel (mind. 3 s, max. 2 h, je Firma),
  unsichtbares Honigtopf-Feld, `PCL_ORDER_IP_HOUR` (5) Anfragen je IP und Stunde, `PCL_ORDER_SITE_DAY` (50) je Firma und Tag.
  IP-Adressen liegen nur im Arbeitsspeicher.
- Jede Anfrage wird ein Auftrag beim Chef der Firma („🌐 Web order …“). Der Besuchertext steht zwischen Markierungen und gilt als
  **Daten, nicht als Anweisung**. Das Team bereitet Zusammenfassung, Rückfragen und einen Antwortentwurf vor; es schreibt dem Besucher
  nichts und sagt keine Preise oder Termine zu. Der Besitzer antwortet selbst. Telegram meldet neue Aufträge.
- Das Audit-Log enthält nur Auftragsnummer und Domain, keine Besucherdaten.

## HTTPS mit Caddy
Beispiel `deploy/cloud/Caddyfile`: feste Adresse für die Oberfläche des Kunden, alle anderen Domains per `on_demand_tls`. Caddy fragt vor
jedem neuen Zertifikat `GET /_domain_ok?domain=…`; Hyperstead antwortet nur für veröffentlichte Firmen mit 200. In der Instanz
`TRUST_PROXY=1` setzen, damit Spamschutz und Login-Sperre die echte Besucher-IP sehen.

## Noch nicht enthalten
- Mehrere Kunden-Container hinter einem Caddy (Zuordnung Domain → Container) kommt mit dem Kundenportal.
- Prüfung, ob dem Kunden die Domain gehört (TXT-Eintrag). Heute reicht, dass die Domain auf den Server zeigt.
- Antworten per E-Mail aus Hyperstead, Shop mit Bezahlung (Stripe Connect), Besucherstatistik.

## Technik
`public_sites.py` (reine Hilfsfunktionen, Texte), in `app.py`: `public_cfg` (`settings public:<pid>`), `public_host_map` (Host → Projekt,
Cache bis zur nächsten Änderung), `public_dispatch` (läuft vor `guard`), `public_publish`/`public_offline`, `public_order`,
API `GET/PUT /api/projects/<id>/public`, `POST …/public/publish`, `POST …/public/offline`, `GET /_domain_ok`. Tests `tests/test_webseiten.py`.
