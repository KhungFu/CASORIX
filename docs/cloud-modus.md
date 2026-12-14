# Cloud-Modus (Abo-Dienst, Schritt 1)

Ziel (Wunsch ABI 2026-11-12): Hyperstead als Abo-Dienst im Web anbieten. Jeder Kunde bekommt eine **eigene, abgeschottete Instanz**
(eigener Container, eigene Datenbank, eigener Hauptschlüssel, eigenes Passwort). Ein Fehler im Programm kann so nie Daten eines anderen
Kunden zeigen. Die lokale Version auf Pi und Laptop bleibt unverändert (ohne `PCL_CLOUD`).

## Was der Cloud-Modus macht (`PCL_CLOUD=1`)
| Bereich | Verhalten |
|---|---|
| Befehle auf dem Server | Shell, CLI-Agenten (Claude/Codex-Abo), Werkstatt, Code ausführen, Rust, Browser-Makros: **hart gesperrt**, auch wenn `.env` etwas anderes sagt (`CLOUD_LOCKED` in app.py). |
| Lokale Dienste | Ollama gilt als nicht vorhanden, Es gibt keinen lokalen Drucker auf dem Server (Einrichten per API antwortet 403), Drucken geht nur an entfernte Drucker (siehe Abschnitt Drucken unten), Webseite auf eigenem Port ist aus. Firmen-Webseiten laufen stattdessen unter eigener Domain (`docs/webseiten.md`). |
| Verbindungen (Webhooks) | Nur öffentliche http/https-Adressen. Interne Adressen (andere Container, 127.0.0.1, 10.x, 172.x …) werden blockiert. |
| API-Schlüssel | Kunde trägt sie selbst ein: Seitenleiste **🔑 API keys**. Gespeichert in `/data/tokens/schluessel.json`, jeder Wert einzeln verschlüsselt (Fernet). Werte werden nie wieder angezeigt, nicht protokolliert und gehen nicht an Agenten. |
| Start | Bricht ab ohne `PCL_SECRET_KEY` (mind. 32 Zeichen). Ein `APP_TOKEN` gibt es in der Cloud-Version nicht mehr, der Kunde registriert sich selbst. |

Erlaubte Schlüsselnamen stehen fest in `schluessel.py` (`GROUPS`, `CHOICES`). Adressen wie `OLLAMA_URL` oder Schalter wie `PCL_ALLOW_SHELL`
kann ein Kunde nie setzen.

## Trennung von der lokalen Version (Wunsch ABI 2026-11-12)
Die lokale Version (Pi, Laptop) darf auf dem eigenen Rechner arbeiten, die Cloud-Version darf auf dem Server **nichts ausführen**:
- Gesperrt: Shell, Claude/Codex-CLI, Werkstatt, Code ausführen, Rust bauen, Browser-Makros, echter Browser (`browse_page`), lokale Drucker am Server, Ollama,
  Webseite auf eigenem Port. `check_code` prüft in der Cloud nur Python und JSON (kompiliert, führt nichts aus), keine Compiler des Servers.
- Agenten schreiben nur in den Projektordner unter `/data/workspace`, nie nach außen (Pfadprüfung `_inside`, keine Dotpfade, keine Symlinks).
- **Wirklich abgeschottet ist das nur im Docker-Container** (eigener Benutzer, schreibgeschütztes Programm, keine Capabilities, Grenzen).
  Wer die Cloud-Version ohne Docker auf dem Pi testet, startet sie unter einem **eigenen Linux-Benutzer** (siehe Anleitung), damit sie die Dateien
  der lokalen Version (`.env` mit Keys, Datenbank) nicht lesen kann. Auf einem echten Server gehört sie immer in Docker.
- Eigene Ordner, eigene Datenbank und eigener Port (z. B. 8788), nie die `.env` der lokalen Version wiederverwenden.

## Hauptschlüssel `PCL_SECRET_KEY`
- Je Kunde ein eigener Zufallswert: `python -c "import secrets; print(secrets.token_urlsafe(48))"`.
- Er liegt **nicht** im Datenordner `/data`, sondern in der Instanz-Einstellung (später verwaltet das Kundenportal ihn).
  Wer nur ein Backup von `/data` hat, kann die API-Schlüssel nicht lesen.
- Geht er verloren, sind die gespeicherten Schlüssel unlesbar. Der Kunde muss sie dann neu eintragen; alle anderen Daten bleiben.
- Lokal (ohne Cloud-Modus) erzeugt Hyperstead selbst einen Schlüssel in `tokens/.schluessel-master`.

## Eine Instanz von Hand starten (Test auf dem VPS)
```bash
docker build -t hyperstead:latest .
cp deploy/cloud/env.example .env   # PCL_SECRET_KEY und die Mail-Werte eintragen
docker compose --env-file .env -f deploy/cloud/docker-compose.yml up -d
```
Der Container läuft als eigener Benutzer (uid 10001), mit schreibgeschütztem Programmordner, ohne Linux-Capabilities, mit Speicher-,
CPU- und Prozessgrenze. Port nur auf `127.0.0.1`: davor kommt in Schritt 3 ein Reverse-Proxy mit HTTPS und Subdomain je Kunde.

## Noch nicht enthalten (nächste Schritte)
- Schritt 2: Kundenportal (Registrierung, Pakete, Stripe-Abo, Instanz automatisch anlegen/sperren).
- Schritt 3: Server-Einrichtung (Caddy mit HTTPS, Subdomains, verschlüsselte Backups, Updates aller Instanzen).
- Schritt 4: Grenzen je Paket (Firmen, Agenten, Speicher).
- Im Image fehlen bewusst Blender, Browser und Compiler (klein und sicher). Filmstudio und `browse_page` sind in der Cloud darum aus.
- Rechtliches vor dem Verkauf: Impressum, Datenschutzerklärung, AVV (Auftragsverarbeitungsvertrag) für Kunden, AGB, Server in der EU.
  Das muss ein Anwalt bzw. Datenschutzberater prüfen.

Ideen aus dem Plan der Hyperstead-Firma (ZIP vom 2026-11-11): Bedrohungsanalyse (STRIDE), DSGVO-Datenliste und Release-Checkliste dienen
als Anforderungen. Deren Code (gemeinsame Datenbank für alle Kunden, Mandant per Kopfzeile) wurde bewusst nicht übernommen.

## Drucken in der Cloud-Version

Nur der **lokale** Drucker entfällt (kein CUPS, kein Windows-Drucker, keine Einrichtung auf dem Server). Alles andere bleibt, gedacht für die teureren Pakete:

- **Entfernter Drucker per Adresse** (`ipp://…`, `ipps://…`, `http(s)://…`) und **CUPS-Server** als „Name @ Adresse“. Erlaubt sind nur Ports 631 und 443.
- **Druck per E-Mail** (Epson Connect, HP ePrint und ähnliche): Zugangsdaten unter 🔑 API keys › „E-mail printing“ (`SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`), verschlüsselt gespeichert. Erlaubte Ports 25, 465, 587, 2525.
- **Testdrucker (Datei)** zum Ausprobieren.

Schutz: Jede Zieladresse wird mit `check_public` geprüft (keine internen/privaten Adressen, keine Weiterleitungen). Die Sperren des Servers bleiben unverändert.

**Grenze:** Ein Drucker zu Hause hinter dem Router ist aus dem Internet nicht erreichbar. Für ihn geht nur der E-Mail-Weg. Ein „Druck-Helfer“ auf dem Heimrechner wäre ein späterer Schritt.

## Telegram

In diesem Stand ist Telegram aus und unsichtbar (`PCL_TELEGRAM` nicht gesetzt): kein Bot-Abruf, keine Nachrichten, kein Eintrag unter 🔑 API keys, kein ☁️-Dienst, kein Hilfekapitel. Der Code bleibt. Wieder einschalten: `PCL_TELEGRAM=1` in der `.env` des Kunden setzen und neu starten, dann `TELEGRAM_BOT_TOKEN` und `TELEGRAM_CHAT_ID` unter 🔑 API keys eintragen.

## Konten und Testzeit (Wunsch ABI 2026-11-12)

- **Registrierung** unter `/register`: Benutzername, E-Mail, Passwort (mindestens 10 Zeichen, keine Allerweltspasswörter). Nur der **erste** Benutzer einer Instanz kann sich registrieren (eine Instanz = ein Kunde), danach ist die Seite zu. Passwörter liegen nur als scrypt-Hash in der Tabelle `accounts` der Instanz.
- **Schutz:** Limit je IP (5 Versuche je Stunde mit Mailbestätigung, 3 je Tag ohne), Honigtopf-Feld, optional Einladungscode `PCL_SIGNUP_CODE`, Sperre 10 Minuten nach 5 falschen Anmeldungen, gleiche Rechenzeit bei unbekanntem Benutzer.
- **E-Mail-Bestätigung:** Mit `PCL_MAIL_HOST` (Mailkonto der Plattform) schickt Hyperstead einen Link (24 Stunden gültig, nur der Hash steht in der Datenbank, einmal nutzbar). Ohne Mailserver gibt es keine Bestätigung, dafür das schärfere Limit. Der Link nimmt `PCL_BASE_URL`, sonst die Adresse des Aufrufs.
- **Testzeit:** `PCL_TRIAL_DAYS` (Standard 30) ab Registrierung. Danach antwortet die API mit 402 (außer `/api/info`, `/api/account`), die Daten bleiben. Freischalten mit `PCL_PLAN=active` in `.env` (später durch die Bezahlung).
- **Passwort ändern** unter 👤 Account; alle anderen Sitzungen sind danach abgemeldet.
- **Nicht gebaut:** Passwort vergessen per Mail, mehrere Benutzer je Instanz, Anmeldeseite, die Instanzen automatisch anlegt.

## Installations-Assistent (Wunsch ABI 2026-11-12)

`bash deploy/cloud/install-cloud.sh` (Linux, Raspberry Pi 64-Bit, VPS) bzw. `powershell -ExecutionPolicy Bypass -File deploy\cloud\install-cloud.ps1` (Windows mit Docker Desktop):
prüft Docker, fragt Zeitzone, öffentliche Adresse, Proxy/Tunnel, Einladungscode und optional das Mailkonto ab, schreibt `.env` im Hauptordner (Zufallsschlüssel, nur für dich lesbar), startet `docker compose up -d --build` und prüft, ob die Seite antwortet. Eine vorhandene `.env` wird nie überschrieben. Danach legt der Kunde das Konto im Browser an. Das Linux-Skript ist mit einem Docker-Ersatz getestet, das Windows-Skript und ein echter Docker-Start sind ungetestet.

## Portal und Einrichtungsassistent (Wunsch ABI 2026-11-12, Schritt 1)
- `portal.py` ist die oeffentliche Seite der Plattform, eigener Dienst `hyperstead-portal` in `deploy/cloud/docker-compose.yml` (Port 127.0.0.1:8800,
  eigene Datenbank `PORTAL_DB` = /data/portal.db, getrennt von den Kunden-Instanzen). Standard-Start von `docker compose up` ist das Portal, die
  Beispiel-Instanz `hyperstead` nur mit `--profile instanz`.
- Assistent im Browser (`/setup`), 5 Schritte aus echten Daten: Betreiber-Konto, oeffentliche Adresse, Mail senden (SMTP + Testmail mit Code im Betreff),
  Mail empfangen (IMAP findet die Testmail), fertig. Mail-Passwort Fernet-verschluesselt (Schluessel aus `PCL_SECRET_KEY`).
- Schutz: Solange es keinen Betreiber gibt, verlangt Schritt 1 einen Einrichtungscode (`PCL_SETUP_CODE` oder zufaellig im Log). Formulare mit CSRF-Schluessel
  an die Sitzung gebunden, Cookie SameSite=Strict, Limits je IP, Fehlermeldungen ohne Passwoerter. Danach `/admin/login`.
- `portal_mail.py` = reine Mail-Hilfen (MailError mit lesbarem Text). Tests `tests/test_portal.py` (Fake-Mailserver). Echter Mailserver ungetestet.
- Kommt noch: Preisseite + Registrierung (Schritt 2), Firmenlimit je Abo, Verwalter der Instanzen, Mails lesen, Zahlung, Design-Shop.

### Oeffentliche Seite, Registrierung, Abos (Schritt 2)
- `plans.py` (reine Daten): Test (30 Tage, 1 Firma, gratis), Starter 19 EUR (1 Firma, 1 Design), Business 49 EUR (5 Firmen), Pro ab 249 EUR (dediziert, unbegrenzt).
  Alle Stufen: alle Agenten + Drucken. PREISE SIND PLATZHALTER. Keine Firmenwebseite auf unserer Subdomain. `firm_limit(stufe)` (0 = unbegrenzt) wird in Schritt 3 in der Instanz geprueft.
- Portal: `/` Startseite (Funktionen, Preise), `/register` (Honigtopf, Limit je IP, Mailbestaetigung wenn Mailkonto da, sonst sofort angemeldet), `/verify`, `/login`, `/account`
  (Testtage, Abo-Wunsch, spaeter Instanz-Link). Tabelle `customers` in der Portal-DB. Abo-Wunsch setzt nur `wanted`; der Betreiber schaltet in `/admin` per „Set plan“ frei (Zahlung kommt in Schritt 6).
- Tests: `tests/test_portal.py`. Mobil geprueft (390 px, kein Querscroll).

### Firmenlimit je Abo (Schritt 3)
- `PCL_PLAN_KEY` (.env der Instanz oder Einstellung `plan_key`) waehlt die Stufe, `firm_limit()` (app.py) liest die Zahl aus `plans.py`: Test/Starter 1, Business 5, Pro unbegrenzt.
  Leer oder unbekannt = Test. `firm_check()` sperrt `POST /api/projects` und `/api/projects/from_template` mit 403 und Hinweis auf das Upgrade. Nur im Cloud-Modus, lokal unbegrenzt.
- Die Agentenzahl wird nie begrenzt. `/api/account` liefert `plan`, `plan_name`, `firm_limit`, `firms`, das Konto-Fenster zeigt sie. Test: `tests/test_konten.py`.

### Verwalter: eine Instanz je Kunde (Schritt 4)
- Dienst `hyperstead-verwalter` (`verwalter.py`, `docker_api.py`): hat den Docker-Socket, KEINEN Port nach aussen, nur im Netz `hyperstead-net`, Token aus `PCL_SECRET_KEY` (`instances.token`).
  Er nimmt keine freien Docker-Befehle: Image, Netz, Volumen `hs-data-c<Nummer>`, Grenzen, `read_only`, `cap_drop ALL`, `no-new-privileges` baut er selbst; vom Portal akzeptiert er nur
  Label `c<Zahl>`, Stufe und eine Liste erlaubter Werte (`PASS_ENV`). Hauptschluessel je Instanz aus dem Hauptschluessel abgeleitet. Neue Instanzen nur, solange der Server unter `PCL_HOST_MEM_MAX` (80 %) Arbeitsspeicher belegt; `VERWALTER_MAX` (Standard 0 = keine feste Grenze).
- Stufe Pro = mehr Reserve (4 GB, 2 CPUs) im selben Docker. Ein WIRKLICH eigener Server fuer Pro ist noch nicht gebaut (haendisch eigener VPS mit eigenem Portal-Eintrag).
- Portal: `ensure_instance` legt die Instanz beim Aufruf von `/account` an (1 Versuch je Minute), uebergibt Konto (Name, Mail, scrypt-Hash), Plattform-Mailkonto und Adresse
  `https://c<Nummer>.<INSTANCE_DOMAIN>`. Die Instanz legt das Konto beim Start an (`seed_owner`, schon bestaetigt): gleiche Anmeldedaten wie im Portal. „Set plan“ im Betreiberbereich
  ruft `change_plan` (Container neu, Volumen bleibt).
- Caddy (`Caddyfile.portal`, Profil `proxy`): Portal unter `PORTAL_HOST`, Kunden unter `c<Nr>.<INSTANCE_DOMAIN>` per `host_regexp`; Zertifikate nur nach `/_domain_ok` des Portals.
- Offen: Firmen-Webseiten mit eigener Domain hinter dem gemeinsamen Caddy (Domain -> Container), Pro auf eigenem Server, Sicherung der Kundenvolumen. NUR gegen Fake-Docker getestet.
  Tests `tests/test_verwalter.py`.

### Firmenpost: Mails lesen und beantworten (Schritt 5)
- `firmenpost.py` (FM): Postfach des Kunden per IMAP (993 SSL / 143 STARTTLS) nur LESEND (`BODY.PEEK`, nichts wird als gelesen markiert), Senden per SMTP (587/465). Zugang in den
  verschluesselten API-Schluesseln (Gruppe „Company e-mail“, `MAIL_*`), Hosts per `check_public` (kein SSRF), Ports fest. Kunden nutzen ihre eigenen Daten (Wunsch ABI).
- Recht `mail` (Standard aus, nicht in `RECRUIT_PERMS`), Werkzeug `mail` (`mail_tool`): `list`, `read` sofort, `reply` legt IMMER einen Entwurf an (`approvals.kind='mail'`, `data` = to/subject/body/in_reply_to).
  Erst die Freigabe des Besitzers sendet GENAU diesen Text (`run_mail` im Thread), Tageslimit `PCL_MAIL_SEND_DAY` (30). Mailtext kommt mit Warnzeile `UNTRUSTED E-MAIL CONTENT`: Daten, nie Anweisungen
  (Schutz gegen Prompt-Injection, zusaetzlich zur Freigabe). Kopfzeilen werden von Zeilenumbruechen befreit, Audit ohne Empfaenger und Text.
- Benachrichtigung per E-Mail statt Telegram: `tg_notify` ruft ohne Telegram `notify_mail` (Adresse des Kontos, Plattform-Mailkonto, hoechstens 20 je Stunde, abschaltbar im Konto-Fenster, `/api/account/notify`).
- Nicht gebaut: Anhaenge senden/lesen, mehrere Postfaecher, automatisches Abholen im Takt (Agenten lesen auf Auftrag), Passwort-vergessen-Mail. Nur gegen Fakes getestet (`tests/test_firmenpost.py`).

### Zahlung mit Stripe (Schritt 6)
- Quelle der Fakten: docs.stripe.com (abgerufen 2026-11-13): Checkout `POST /v1/checkout/sessions` mit `mode=subscription` (Antwort `url`), Kundenportal `POST /v1/billing_portal/sessions`
  (Antwort `url`), Webhook-Kopf `Stripe-Signature: t=…,v1=…`, HMAC-SHA256 ueber `<t>.<roher Text>` mit dem `whsec_`-Schluessel, Toleranz 5 Minuten.
- `stripe_api.py`: `verify` (Signatur, Zeitfenster, v0 zaehlt nicht, zweites v1 beim Geheimnis-Wechsel ok), `checkout`, `portal`, Formatpruefung fuer Schluessel/Geheimnis/Preis-Nummer.
- Portal: Betreiberbereich `/admin/payments` (Schluessel und Webhook-Geheimnis verschluesselt, nie wieder angezeigt, Preis-Nummer je Stufe). Erst wenn alles da ist, ist die Zahlung AN, sonst bleibt der Wunschablauf.
  Kunde: `/account/checkout` -> Stripe, `/account/billing` -> Kundenportal. `POST /stripe/webhook` (ohne Cookie, nur Signatur, Ereignisse einmalig in `stripe_events`):
  `checkout.session.completed` (bezahlt, Stufe aus metadata, nur Stufen mit Preis-Nummer) setzt Stufe + Instanz; `customer.subscription.updated/deleted`: aktiv -> Stufe nach Preis-Nummer,
  `past_due` -> Hinweis, `canceled/unpaid` -> zurueck auf Test (Daten bleiben, Instanz nach der Testzeit gesperrt).
- Wichtig fuer den Betreiber: Preise auf der Seite (`plans.py`) und in Stripe muessen uebereinstimmen. Steuern (Stripe Tax, USt) sind NICHT eingerichtet: erst klaeren, siehe `docs/steuern.md`.
  Erst im Test-Modus pruefen (`sk_test_…`). Nur gegen Fakes getestet (`tests/test_zahlung.py`), echtes Stripe ungetestet.

### Design-Shop (Schritt 7)
- Ein Design ist NUR DATEN (`designs.py`): Farben (feste Namen), Schrift aus fester Liste, optional zwei SVG-Grafiken (Logo, Hintergrund). `validate` lehnt jede Abweichung ab (unbekannte Felder,
  Skripte, Stile, Bilder, Links nach aussen, Entities, Animation, zu gross/zu viele Elemente) und nennt alle Probleme auf einmal. Eigene Welten MIT CODE (Stufe 3, Stadt/Kosmos-artig) sind NICHT gebaut:
  das braucht ein abgeschottetes Fenster mit eigener Schnittstelle und ist ein eigenes Vorhaben. Heute koennen Designer Landschaften/Laender/Waelder als SVG-Hintergrund und Logo liefern.
- Ablauf: Designer (jeder angemeldete Kunde) reicht ein (`/account/designs`, max. 10, Limit je Stunde) -> Pruef-KI (`design_review.py`, Anthropic oder OpenAI-kompatibel, vom Betreiber unter
  `/admin/designs` eingerichtet; bekommt nur das bereinigte Design als Daten, keine Werkzeuge, nur ein klares JSON-„pass“ zaehlt, sonst unknown/fail) -> NUR bei `ai_pass` kann der Betreiber freigeben
  (Schnappschuss `live`; spaetere Aenderungen an `data` aendern nichts am Freigegebenen) -> Shop `/designs`. Ohne Pruef-KI keine Freigabe.
- Passwort vergessen (Portal): `/forgot` schickt einen Link (1 Stunde, einmal nutzbar, immer gleiche Antwort, 5 je IP/Stunde, nur mit Mailkonto), `/reset` setzt das Passwort und beendet alte Sitzungen. Das Passwort in der schon laufenden Instanz des Kunden aendert das NICHT (es wurde nur beim Anlegen uebernommen).
- Doppelte Pruefung (Wunsch ABI 2026-11-13, Anbieter Anthropic): `review_twice` fragt zweimal unabhaengig (1 Sicherheit, 2 Falschaussagen, anderer Prompt); Freigabe nur, wenn beide `pass` sagen.
- Nutzen: Business/Pro/Test duerfen Gratis-Designs, Starter hat 1 Design und darf nur gekaufte (Aufpreis); bezahlte Designs brauchen eine Lizenz (Kauf per Stripe-Einmalzahlung, Webhook `grant_design`
  prueft Betrag und Waehrung, Buchung in `design_sales`: Betrag, Gebuehr `design_fee_pct` (Platzhalter 30 %)). Auszahlung an Designer macht der Betreiber von Hand (Stripe Connect NICHT gebaut,
  Steuer und Verkaeufer-Bedingungen offen).
- Sicherungen (Verwalter): taeglich ab `PCL_BACKUP_HOUR` (3) sichert `backup_all` jedes Instanz-Volumen per Hilfs-Container (Volumen nur lesend, kein Netz, nur Recht DAC_READ_SEARCH) als `<label>-<zeit>.tgz` ins Volumen `PCL_BACKUP_VOLUME` (`hs-backups`), behaelt `PCL_BACKUP_KEEP` (7). Die Instanz wird dafuer kurz angehalten (konsistente Datenbank). Stand und Fehler im Betreiberbereich, Knopf "Back up now". Echter Docker-Test: Sicherung enthaelt data.db. Seit dem Stufe-1-Paket wird auch das Portal-Volumen gesichert (`PCL_PORTAL_BACKUP`, Portal kurz angehalten). Kopie ausser Haus: `deploy/cloud/backup-offsite.sh` (restic, verschluesselt, z. B. Storage Box, `OFFSITE_REPO`). Zurueckspielen: Instanz stoppen, `tar xzf` ins Volumen `hs-data-<label>`.
- Baukasten (Wunsch ABI 2026-11-13: Preise, Gebuehr, Texte sind Einstellungssache, nichts fest): `/admin/site` im Betreiberbereich. Stufen (Name, Preis, Firmenzahl, Kurztext, Knopf, Zusatzpunkte), "in jeder Stufe enthalten", Servernotiz, Preishinweis (z. B. "Prices include VAT", Steuern rechnet die Plattform NICHT) und Gebuehr. `plans.normalize` prueft alles (Aufbau/bezahlt/dediziert bleibt fest), Entwurf `site_draft`, oeffentlich erst nach "Publish" (`site_live`, beim Start per `apply_live` geladen). Ueberschreibt `plans.py` nur im Speicher. Neue Firmenzahl: Portal gibt sie als `PCL_FIRM_LIMIT` an die Instanz, laufende Instanzen der Stufe werden bei geaenderter Zahl neu angelegt (Volumen bleibt). Stripe-Preis-IDs bleiben getrennt unter `/admin/payments`. Tests `tests/test_baukasten.py`.
- Test im Heimnetz (headless Pi): `PORTAL_BIND=0.0.0.0` (Portal `http://<IP>:8800`) und `PCL_INSTANCE_PORT_BASE=9100` (Instanz `c<N>` auf Port 9100+N, Verwalter setzt die Port-Bindung, Portal zeigt den Link). Internet-Test ohne Domain: je ein Cloudflare-Quick-Tunnel auf `localhost:8800` (Portal) und `localhost:<Port der Instanz>`. WICHTIG: `docker compose` liest `.env` im Hauptordner nur mit `--env-file .env` (sonst wurde z. B. `DOCKER_GID` ignoriert); Skripte und Doku sind angepasst. Instanzen, die vor der Einstellung angelegt wurden, bekommen den Port erst beim naechsten Stufenwechsel/Neuanlegen.
- Zugang pruefen/reparieren: `bash deploy/cloud/doctor.sh` (Docker, .env, Container, Port, Heimnetz-Adresse, ufw, oeffentliche IP), `--lan` setzt `PORTAL_BIND=0.0.0.0` + `PCL_INSTANCE_PORT_BASE=9100` in `.env` und startet neu. Mit echtem Docker getestet (Portal vorher nur 127.0.0.1, danach 0.0.0.0 und im LAN-Adresstest ok). Ob der Router/das Modem Port-Freigaben wirklich durchlaesst (CGNAT) kann das Skript nicht pruefen.
- Mailtest im Assistenten (2026-11-14, ABI kam mit "Connection unexpectedly closed" nicht weiter): Felder behalten nach einem Fehler die getippten Werte (Passwort nicht), `smtp_open` probiert bei sofortigem Abbruch/SSL-Fehler den Schwesterport (587 <-> 465) und speichert den Port, der ging; klare Meldung fuer "Server hat sofort aufgelegt". `bash deploy/cloud/doctor.sh --mail <smtp-host>` prueft Port 587/465/25 vom Server aus. Echte Mailserver ungetestet (Fakes).
- Einrichtung fuer Einsteiger (Wunsch ABI 2026-11-14, "Assistent fuer Dummies"): `bash deploy/cloud/start.sh` (Docker installieren falls noetig, drei Fragen: Domain Portal, E-Mail fuer Zertifikat, Domain Kunden-Instanzen; schreibt `.env`, startet, wartet, zeigt Zugangsdaten: Adressen, Einrichtungscode, Router-Freigaben, DNS-Eintraege). Ohne Domain: `PORTAL_BIND=0.0.0.0`, Port 8800 + Instanzports 9100+N, kein HTTPS. Mit Domain: Caddy (`--profile proxy`), `CADDYFILE=./Caddyfile.simple` (nur Portal) oder `./Caddyfile.portal` (mit Wildcard fuer Instanzen), Portal nur auf 127.0.0.1. Mit echtem Docker getestet (IP-Modus komplett; Domain-Modus nur Konfiguration, Caddy-Image im Sandkasten nicht ladbar). Nicht getestet: Docker-Installation, Ubuntu/Pi, Let's Encrypt.
- Ausspielen: Instanz holt ihr Design beim Portal (`GET /api/instance-design/<label>`, Token aus dem Instanz-Schluessel, nur das eigene), prueft es erneut (`DS.revalidate_for_use`), 60 s Cache,
  `/api/design` -> `applyDesign` in `static/index.html` (CSS-Variablen, Schrift, Logo, Hintergrund von `#vp`). Portal-Seiten mit strenger CSP (`default-src 'none'`), Vorschau nur als <img>.
- Tests `tests/test_designs.py` (KI und Stripe sind Fakes). Echte Pruef-KI und echte Zahlung ungetestet.

### Gmail per Google-Anmeldung (statt App-Passwort)
- `google_oauth.py`: OAuth-Web-Ablauf, Mailversand/-empfang per XOAUTH2 (Scope `https://mail.google.com/`). Betreiber legt in der Google Cloud Console eine OAuth-Client-ID (Web) an, Redirect-URI `<Adresse>/oauth/google` (nur https).
- Assistent Schritt 3: Feld Client-ID/-Secret + Knopf „Sign in with Google“. Rückkehr `GET /oauth/google` prüft einmaligen `state` (Einstellung `oauth_pending`, 15 min), speichert das Refresh-Token verschlüsselt (`oauth_refresh`), setzt `mail_auth=oauth`, smtp/imap.gmail.com und sendet die Testmail an den Betreiber. Das Betreiber-Cookie ist SameSite=Strict, darum antwortet der Rückweg mit einer Seite statt Redirect.
- Instanzen bekommen `PCL_MAIL_OAUTH_CLIENT_ID/SECRET/REFRESH` und holen sich selbst Zugriffstoken (`konten.send_mail`).
- Grenze: Google-Apps im Testmodus verlieren das Refresh-Token nach 7 Tagen; dauerhaft nur mit veröffentlichter/geprüfter App oder Workspace (Typ Intern). Nur gegen Fakes getestet.

### Kunden-Anmeldung mit Google, Microsoft, Facebook
- `social.py` (reine Hilfen) + Routen `/social/<anbieter>/start|callback` in portal.py, Betreiberseite `/admin/social` (Client-ID/Secret je Anbieter, Redirect-URI `<Adresse>/social/<anbieter>/callback`). Google nimmt ersatzweise die Zugangsdaten der Mail-Anmeldung (dann beide Redirect-URIs in Google eintragen).
- Tabelle `identities(provider, subject, customer)`. Neue Konten: Google-Adresse gilt als bestätigt, Microsoft/Facebook nur nach Bestätigungsmail (ohne Mailkonto sofort). Bestehendes Passwort-Konto wird nur bei von Google bestätigter Adresse verknüpft, sonst Ablehnung (kein Konto-Übernehmen über fremde Adressen).
- Zustand per Cookie `pcl_oas` (SameSite=Lax, 15 min). Knöpfe nur mit Zugangsdaten und https-Adresse. Nur gegen Fakes getestet.

### Einrichtung per .env und Betreiber-Anmeldung mit Google & Co
- `seed_from_env()` (portal.py, beim Start vor dem Einrichtungscode): übernimmt `PCL_OPERATOR_USER/EMAIL/PASSWORD`, `PCL_BASE_URL`, `PCL_MAIL_*` (+ `PCL_IMAP_HOST/PORT`), `PCL_SOCIAL_<ANBIETER>_ID/SECRET` in die Einstellungen, **nur wo dort noch nichts steht**. Fehler stehen als `NOTE:` im Log. Sind Betreiber, Adresse und Mail da, gilt die Einrichtung als fertig. Mail aus der .env ist nicht getestet. Passwort danach aus der .env löschen.
- Betreiber-Anmeldung: Tabelle `op_identities`. Verknüpfen nur angemeldet unter `/admin/social` (einmaliger `op_link_pending`, weil das Strict-Cookie vom Anbieter-Rückweg nicht mitkommt), Anmelden über `/social/<anbieter>/start?as=op`. Der Passwort-Login bleibt. Beim Erstinstallieren geht das noch nicht, weil Client-ID und https-Adresse erst existieren müssen: erst mit Passwort/`.env` einrichten, dann verknüpfen.

### Instanz startet nicht
- `bash deploy/cloud/doctor.sh --instances`: Verwalter-Status, Image `hyperstead:latest`, Docker-Gruppe, letzte Verwalter-Logzeilen und der Fehler je Kunde. Im Betreiberbereich zeigt jeder Kunde mit nicht laufender Instanz den Grund und den Knopf „Retry instance“ (`/admin/retry`). Der Kunde sieht nur „could not be started yet“.

### Instanzen mit HTTPS ohne eigene Domain
- Domain-Modus mit Caddy, aber ohne Instanz-Domain (`ddnsking.com` & Co. haben keine Wildcards): `Caddyfile.simple` hat je Instanz 1–9 einen Block `<PORTAL_HOST>:920N` → `hs-cN:8787` (Zertifikat des Portals). `start.sh` setzt `PCL_INSTANCE_TLS_BASE=9200`, die Konto-Seite verlinkt `https://<Portal-Domain>:920N`. Router: 9201–9209 weiterleiten. Der alte Testport `127.0.0.1:910N` bleibt nur am Rechner. Caddyfile hier nicht mit echtem Caddy geprüft.

### Instanz übernimmt neue Einstellungen
- `provision` im Verwalter vergleicht die Port-Bindung des vorhandenen Containers mit der aktuellen (`PORTAL_BIND`, `PCL_INSTANCE_PORT_BASE`) und legt ihn bei Abweichung neu an (Datenvolumen bleibt, Umgebung und Firmenzahl werden übernommen). Auslöser: Betreiberbereich → beim Kunden „Apply settings to instance“ bzw. „Retry instance“. Dort lässt sich auch die öffentliche Adresse ändern (`/admin/address`).

### Kunde kommt nach der Anmeldung direkt in seine Instanz
Nach Registrierung, Anmeldung und Social-Login führt das Portal auf `/open`: Instanz bei Bedarf starten (Wartesite lädt alle 3 s neu), dann Weiterleitung auf `<Instanz>/sso?t=<Ticket>`. Das Ticket (`exp.nonce.sig`, HMAC mit dem Schlüssel der Instanz, 2 Minuten gültig, einmal einlösbar) meldet den Besitzer ohne zweite Anmeldung an. Gelingt das nicht, steht die normale Anmeldeseite der Instanz da.
Das Design wählt der Kunde in der Instanz (Menü „🎨 Design“). Die Instanz fragt das Portal über `/api/instance-designs/<label>` (Liste) und `/api/instance-designs/<label>/select` (wählen), beides mit dem Design-Token der Instanz. Das Portal prüft Stufe und Lizenz; bezahlte Designs führen zum Shop (`PCL_PORTAL_PUBLIC`). Nach dem Wechsel gilt das Design sofort.

### Profil, Login im Einheits-Formular (Wunsch ABI 2026-11-16)
- Portal: `/login` und `/register` zeigen dasselbe Formular „Sign in or register“ (Google/Microsoft/Facebook-Knöpfe, ODER, E-Mail, Continue). `POST /auth/email` entscheidet: bekannte Adresse → Passwortschritt, neue Adresse → Registrierung nur mit Passwort (Benutzername wird aus der Adresse gebildet). Apple und Telefonnummer gibt es nicht (brauchen eigene Anbieter-Konten).
- Instanz: „👤 Profile“ enthält Setup guide, Steuernummern, Rechnungsprofil, Design, Design-Shop-Link, Passwort und Abmelden. Steuernummern und Rechnungsprofil sind keine Schritte des Setup guide mehr.
- Tarife: „Your own website and domain“ steht nicht mehr beim Test; bei Pro steht „Full performance of a dedicated server“ zuletzt.

### Sicherheitsprüfung 2026-11-17
- **Erfundene Absenderadresse:** Instanzen und Portal glaubten `X-Forwarded-For` jedem, der den Instanz-Port direkt ansprach (Heimnetz-Test, `PORTAL_BIND=0.0.0.0`). So ließen sich die Sperren gegen Passwort-Raten umgehen. Jetzt schickt Caddy den geheimen Kopf `X-PCL-Proxy` (`PCL_PROXY_KEY`, setzt `start.sh`), nur dann wird `X-Forwarded-For`/`-Proto` geglaubt. Ohne Schlüssel (alte Installation) bleibt das alte Verhalten, bis `start.sh` läuft.
- **Isolation I-1/I-2 (Paket fix/isolation-i1-i2):** (a) `CF-Connecting-IP` zählt nur noch mit `PCL_TRUST_CF=1` (Betreiber hinter Cloudflare; dann in den Caddyfiles die Zeile `header_up -CF-Connecting-IP` durch `header_up CF-Connecting-IP {header.CF-Connecting-IP}` ersetzen und Cloudflares Adressen als `trusted_proxies` eintragen). (b) Zusätzlich zur Sperre je Adresse gibt es eine Sperre je Konto (10 Fehlversuche in 10 Minuten, 10 Minuten Pause). (c) Kunden-Instanzen bekommen weder Mailzugang (`PCL_MAIL_*`) noch den gemeinsamen `PCL_PROXY_KEY`. Mail geht über `POST /api/instance-mail/<Label>` des Portals (nur an den eigenen Besitzer, 30 am Tag). Der Instanz-Proxy-Schutz prüft die Adresse des Caddy-Containers (`PCL_PROXY_HOST`, vom Verwalter gesetzt). Alte Instanzen: `bash deploy/cloud/refresh-instances.sh`. (d) N-1: Die Caddyfiles schicken `X-PCL-Proxy` nur noch an das Portal, nie an Instanz-Bloecke (ein Schluessel, den Caddy bei jeder Anfrage mitschickt, ist fuer die Instanz sichtbar und nie geheim); Test `test_caddyfiles_*`. Nach dem Einspielen: `bash deploy/cloud/start.sh` (laedt Caddy neu).
- **Portal-Kopfzeilen:** Content-Security-Policy (`frame-ancestors 'none'`, `form-action 'self'`, `base-uri 'none'`) und HSTS hinter HTTPS.
- **Einmal-Ticket:** Der Link in die Instanz baut seine Adresse aus der eingetragenen Portal-Adresse, nicht mehr aus dem Host-Kopf.
- **Verwalter:** Instanz-Namen werden mit `fullmatch` geprüft (vorher passte `c1\n`).
- **Aufgeräumt:** ungenutzte Funktionen (`cfg_recv`, `valid_server`, `remote_split`), die Konstante `HOURS_DEFAULT` sowie ungenutzte Importe und Variablen entfernt.
- **Bekannte Grenzen (nicht geändert):** Alle Instanzen hängen im selben Docker-Netz `hyperstead-net`; ein gekaperter Container erreicht die anderen und den Verwalter (der braucht aber sein Token). Der Verwalter hält den Docker-Socket: Wer ihn übernimmt, übernimmt den Rechner. Das Sicherungsvolumen liegt unverschlüsselt auf der Platte. Die Domain-Prüfung per TXT-Eintrag für Firmen-Webseiten fehlt noch.


## GitHub-Werkzeug für Firmen (Weg A, Wunsch ABI 2026-11-17)
Firmen können über die GitHub-Schnittstelle an einem Repository arbeiten, auch im Cloud-Modus, ohne Shell und ohne Ausführen.
- Einrichtung: unter 🔑 API keys → „GitHub development“ `GITHUB_DEV_TOKEN` (feingranulares Token nur für dieses Repository: Contents und Pull requests lesen/schreiben, Checks lesen) und `GITHUB_DEV_REPO` (`owner/name`). Dazu das Recht „May work on your GitHub repository“ bei den Agenten, die es brauchen (CTO, Entwickler, QA). Der Agent kann nie ein anderes Repository wählen.
- Sofort: Dateien auflisten und lesen, Zweige, Testergebnisse (GitHub Actions) eines Zweigs, Datei in den Projektordner holen (`work/github/`).
- Nur nach Freigabe: Dateien senden (aus dem Projektordner auf einen Feature-Zweig), Pull Request öffnen, Merge (Squash). Die Freigabe zeigt Pfade, Dateianfang und beim Merge die Testergebnisse genau dieses Stands.
- Schranken (Höchststufe, Wunsch ABI 2026-11-17):
  - Agenten schreiben nur auf Zweige mit dem Anfang `hyperstead/`. Fremde Zweige, der Hauptzweig, der Standardzweig und geschützte Namen (`main`, `master`, `release` …) sind tabu. Pull Requests gehen immer in den Standardzweig.
  - Nie schreiben nach `.github/`, `.git*` (außer `.gitignore`), `.gitlab-ci.yml`, `.circleci/`, `.travis.yml`, `Jenkinsfile`, `CODEOWNERS` und ähnlichen CI-/Git-Dateien. Sonst könnte ein Agent über Workflows Geheimnisse des Repositories auslesen. Keine Pfade mit `..`, höchstens 20 Dateien je Freigabe, 1 MB je Datei.
  - Alles, was nach Schlüssel oder Token aussieht (private Schlüssel, `ghp_…`, `github_pat_…`, `sk-…`, AWS-/Slack-/Google-Schlüssel und das eigene GitHub-Token), wird nie gesendet: Sperre schon bei der Anfrage und noch einmal vor dem Senden.
  - Die Freigabe zeigt Pfade und die ersten 1200 Zeichen jeder Datei. Bau-, Abhängigkeits- und Skriptdateien (Dockerfile, `package.json`, `requirements.txt`, `.sh`, `.yml` …) sind mit „CHECK CAREFULLY“ markiert.
  - Merge nur für eigene Pull Requests: gleiches Repository (kein Fork), Zweig mit `hyperstead/`, Ziel Standardzweig. Zusätzlich müssen alle Prüfungen (GitHub Actions) dieses Stands fertig und grün sein, ohne Prüfungen gibt es keinen Merge. Das wird bei der Anfrage und noch einmal vor dem Merge geprüft. Der Merge gilt nur für den freigegebenen Stand (GitHub prüft die Prüfsumme mit).
  - Ändert sich eine Datei nach der Freigabe, wird nichts gesendet. Das Token steht nie in Meldungen, feste Adresse `api.github.com` ohne Weiterleitungen. Texte aus dem Repository sind Daten, keine Anweisungen.
- Grenze: Es wird nichts ausgeführt. Tests laufen in den GitHub Actions des Kunden, die Agenten lesen nur das Ergebnis. Echtes Ausführen (Sandbox je Kunde, Weg B) kommt erst mit dem Webserver, siehe oben unter „Noch nicht enthalten“.
- Tests: `tests/test_github.py` (GitHub als Attrappe). Echtes GitHub ist ungetestet.

## Stufe-1-Paket (Wunsch ABI 2026-12-14, Plan "Stufenplan bis 10 Millionen Kunden")
- Docker-Netze: ab Werk nur ca. 31 Netze. `sudo bash deploy/cloud/docker-netze.sh` traegt zwei Adressbereiche mit /24-Netzen in `/etc/docker/daemon.json` ein (512 Kunden-Netze). Ohne: Verwalter meldet 507 "Docker has no free network addresses".
- Speichergrenze: `capacity()` liest `/proc/meminfo` (im Container = ganzer Rechner). Ab `PCL_HOST_MEM_MAX` (80 %) keine neuen Instanzen (507), ab 70 % Warnung. `GET /capacity` (Token) liefert Speicher, Update-Stand, haengende Instanzen, Sicherungen.
- Update in Stufen: `auto_refresh` erst eine Instanz, dann je ca. 10 % (`_batches`), jede laufende muss in `PCL_CANARY_WAIT` gesund werden (Docker-HEALTHCHECK), sonst `ROLLOUT.blocked` = dieses Image wird nicht weiter verteilt.
- Ueberwachung: Portal `watch_tick` alle `PCL_WATCH_MINUTES`, feste Texte in `settings watch_now` (Dashboard "Needs your attention") und Mail an den Betreiber (gleiche Stoerung max. alle 6 h, `watch_sent`).
- Webserver: `server.py` startet Portal und Instanzen mit waitress (`PCL_WSGI`, `PCL_HTTP_THREADS`), X-Forwarded-* bleiben fuer die eigene Pruefung der App.
- Benachrichtigungen: hat der Kunde `MAIL_SMTP_*` eingetragen, geht `notify_mail` ueber sein Postfach, sonst/bei Fehler ueber die Plattform.
