# TEST_REPORT.md – Isolationsprüfung Kunde↔Kunde und Instanz↔Verwalter

Datum: 2026-11-20 | Prüfer: QA-Security (Auftrag #110/#113, unabhängig) | Basis: `main` = a754e9f | Branch: `test/isolation-audit` (nur Tests und dieser Bericht, nicht gepusht)
Weitere Stände nur gelesen (nicht ausgeführt): `fix/egress-lockdown` d234df3, `fix/docker-address-pools` 796f592.
Es wurde nichts gegen echte Server, Docker oder Caddy ausgeführt. Kein Zugangsdatum in diesem Bericht. Der ältere, unversionierte Bericht in `cloud/TEST_REPORT.md` (Branch-Prüfung vom selben Tag) blieb unverändert.

## Urteil

**Freigabe möglich: NEIN für den Produktivbetrieb mit mehreren echten Kunden** – bis I-1, I-2 und I-4 entschieden/behoben sind.
**JA** für den Merge dieses Branchs selbst: er enthält nur Tests und diesen Bericht, keine Änderung an Produktivcode.

Kritisch (sofort zu melden): **keine bestätigte Lücke**, über die ein Kunde im heutigen Code die Daten eines anderen Kunden liest. Die Trennung über Volumen, Schlüssel, Label, Ticket und Token hält in allen geprüften Pfaden (Belege unten). Die Funde sind Lücken in der zweiten Verteidigungslinie (Netz, Geheimnisse in der Umgebung, IP-Sperre). Sie werden gefährlich, sobald eine Instanz kompromittiert ist oder ein Kunde einen Fehler in der Instanz ausnutzt.

## Tests

| Lauf | Befehl | Ergebnis |
|---|---|---|
| Neue Datei | `python -m pytest -q tests/test_isolation_audit.py` | 61 bestanden, 6 erwartet fehlgeschlagen (`xfail`, strict), 0 Fehler |
| Gesamte Suite (sauberer Worktree, `env -i`, Wegwerf-`PCL_TOKENS_DIR`) | `python -m pytest -q tests` | siehe Zeile „Gesamtlauf“ am Ende dieses Abschnitts |

Wichtig zu den 6 `xfail`: Jeder beschreibt das **sichere** Verhalten und scheitert heute aus dem richtigen Grund (mit `--runxfail` geprüft: erwartete Assertion, keine Ausnahme). Mit `strict=True` schlägt der Test an, sobald die Lücke behoben wird, und das Zeichen muss dann entfernt werden. Es wurde kein bestehender Test abgeschaltet oder übersprungen. Ein Test (`test_public_resolve_bricht_nie_aus…`) überspringt nur, wenn das Dateisystem keine Symlinks erlaubt (hier nicht der Fall).

Gesamtlauf: **714 bestanden, 3 übersprungen, 6 xfailed, 0 fehlgeschlagen** (112 s). Referenz `main` ohne die neue Datei: 653 bestanden, 3 übersprungen (653 + 61 = 714). Die 3 Übersprünge sind auch auf `main` übersprungen (fehlende Umgebung: Playwright, Blender, cargo/bubblewrap), nicht von mir.

## Funde nach Schwere

### HOCH

**I-1 Anmeldesperre der Instanz per `CF-Connecting-IP` umgehbar** (Test: `test_luecke_cf_connecting_ip…`)
- Beleg: `app.py:4469-4475` – `client_ip()` nimmt bei vertrauenswürdigem Proxy zuerst `CF-Connecting-IP`, dann `X-Forwarded-For`. Die Sperre ist nur je IP geführt (`app.py:4694-4744`, `_fails[ip]`), nicht je Konto. Caddy (`Caddyfile.portal`, `.simple`) setzt `X-Forwarded-For` selbst, entfernt `CF-Connecting-IP` aber nicht (nach Caddy-Dokumentation; **nicht live geprüft**).
- Wirkung: Ein Angreifer wählt je Versuch eine neue „IP“ und probiert Passwörter ohne Sperre. Ein Treffer = voller Zugriff auf Firmen, Agenten, API-Schlüssel-Verwaltung dieses einen Kunden. Verstärkt E-3: eine Instanz kann so auch die Anmeldung einer **fremden** Instanz über Caddy ohne Begrenzung beschießen.
- Reproduktion (Server, durch ABI/DevOps): 15 falsche Anmeldungen an `https://c1.<Domain>/login` mit je anderem Kopf `CF-Connecting-IP: 10.1.1.<n>`; es erscheint keine Sperre. Im Test: Kopf `CF-Connecting-IP: 6.6.6.6` neben echtem `X-Forwarded-For` gewinnt.
- Fix: `CF-Connecting-IP` nur mit ausdrücklicher Einstellung (`PCL_BEHIND_CLOUDFLARE=1`) auswerten; in Caddy zusätzlich `header_up -CF-Connecting-IP`; Sperre zusätzlich je Konto (z. B. 10 Fehler/15 min unabhängig von der IP). Portal ist nicht betroffen (nutzt nur `X-Forwarded-For`, `portal.py:150`).

**I-2 Betreiber-Geheimnisse stehen in der Umgebung JEDER Kunden-Instanz** (Test: `test_luecke_betreiber_mailzugang…`; erweitert E-2)
- Beleg: `verwalter.py:20-21` (`PASS_ENV`) und `portal.py:817-830` (`instance_env`): `PCL_MAIL_PASSWORD`, `PCL_MAIL_OAUTH_CLIENT_SECRET`, `PCL_MAIL_OAUTH_REFRESH` (Mail-Konto der Plattform) und der gemeinsame `PCL_PROXY_KEY` gehen an alle Instanzen. Zusätzlich sichtbar im Container-Inspect.
- Wirkung: Wer in einer Instanz Lesezugriff auf die Prozessumgebung bekommt (heute keine solche Lücke gefunden; Befehle sind gesperrt), kann Mail im Namen des Betreibers versenden (mit offenem Ausgang, siehe I-4, ohne Hürde) und gegenüber dem Portal `X-Forwarded-For` erfinden (E-2).
- Fix: Mailversand der Instanz über einen schmalen Portal-Endpunkt (Token je Instanz) statt eigener Zugangsdaten; `PCL_PROXY_KEY` aus `PASS_ENV`; Instanz vertraut Caddy über die Quelladresse (feste Netzadresse) statt über geteilten Schlüssel.

**I-4 Instanznetz ist auf `main` nicht gesperrt** (Test: `test_luecke_instanznetz…`; entspricht E-1)
- Beleg: `docker_api.py:121-134` – `"Internal": False`. Die Instanz erreicht Internet, das Gateway des Hosts (alles, was dort auf `0.0.0.0` lauscht, bei `PORTAL_BIND=0.0.0.0` auch die Testports `91xx` anderer Instanzen) und auf Cloud-VPS den Metadatendienst `169.254.169.254`. Portal und Caddy hängen dazu in jedem Instanznetz (`netz.py:30-60`). SSRF-Schutz im Code (siehe „Gehalten“) ist die einzige Sperre.
- Gegenmaßnahme liegt auf `fix/egress-lockdown` (d234df3), nimmt aber Kunden-Instanzen KI-Anbieter, Websuche und Mailversand (Entscheidung ABI offen).
- Fix-Weg: erst Egress-Proxy mit Positivliste (nur KI-Hosts), dann `lock`. Bis dahin Host-Firewall (`DOCKER-USER`): Ziel `169.254.169.254`, RFC1918-Bereiche, Gateway-Adresse der `hs-net-*`-Netze aus den Instanznetzen sperren; `deploy/cloud/egress-check.sh` auf dem Server ausführen.

**M2 (bekannt, unverändert offen): Verwalter hat den Docker-Socket**
- Beleg: `docker-compose.yml` (Verwalter: Socket + `group_add`). Ein Fehler im Verwalter wäre Root auf dem Host. Der Verwalter ist nur im internen Netz `hyperstead-net` erreichbar (Instanzen sind dort nicht), Token abgeleitet aus dem Hauptschlüssel, alle Routen prüfen es (getestet). Empfehlung wie bisher: Socket-Proxy mit Positivliste der Docker-Aufrufe.

### MITTEL

**I-7 Cookie-Geltung im Testport-Modus (`Caddyfile.simple`, Instanzen unter `https://<Portal>:92xx`)**
- Beleg: Cookies sind nach Host, nicht nach Port begrenzt. Instanz-Cookie heißt bei jeder Instanz `pcl` (`app.py:4591`), Portal-Cookies `pcl_cu`/`pcl_op` (`portal.py:434,650`) liegen auf demselben Host. Der Browser schickt Portal- und Betreiber-Sitzungscookies an alle Instanz-Ports mit.
- Wirkung: Anmeldung in zwei Instanzen im selben Browser überschreibt sich (Funktion); ein kompromittierter Instanz-Server sähe das Betreiber-Cookie (HttpOnly/SameSite verhindern Auslesen durch Skripte, nicht die Weitergabe an den Server). Kein Kunde↔Kunde-Zugriff, weil jede Instanz ihr Cookie mit eigenem Schlüssel signiert (Test: `test_sitzungscookie_einer_instanz_gilt_nicht_in_einer_anderen`).
- Fix: Cookie-Name je Instanz (`pcl_c<N>`) oder Domain-Modus (`INSTANCE_DOMAIN`) für Kunden vorschreiben; `__Host-`-Präfix prüfen.

**E-3 (bekannt, ergänzt)**: Instanzen erreichen Caddy und damit andere Instanz-Hostnamen. Ergänzung: wegen I-1 ohne Begrenzung (siehe dort). Fix wie im Vorbericht (Caddy lehnt Anfragen aus Instanznetzen mit fremdem Host ab).

**I-8 Portal ist aus jedem Instanznetz erreichbar** (`PCL_PORTAL_URL`, nötig für Designs). Heißt: Jede Instanz sieht die gesamte Portal-Oberfläche (Anmeldung, Registrierung, Betreiber-Login) und kann sie beschießen. Portal begrenzt je IP (`portal.py:146-153`), aber E-2/I-2 hebelt die IP-Sperre aus. Fix: im Portal die Instanz-Endpunkte (`/api/instance-design*`) auf eigene Adresse/Port legen; der Rest bleibt aus Instanznetzen unerreichbar (Caddy-Regel oder zweiter Listener).

### NIEDRIG

- **I-3** Einmal-Ticket (`/sso`) merkt benutzte Nonces nur im Speicher (`app.py:4768`). Nach Neustart/Stufenwechsel/`refresh-instances.sh` innerhalb von 120 s gilt ein benutztes Ticket erneut. Fix: Nonce mit Ablaufzeit in der Instanz-Datenbank speichern. (Test: `test_luecke_sso_ticket_ueberlebt…`)
- **I-6** Prüfen und Merken der Ticket-Nonce ohne Sperre (`app.py:4775-4782`): zwei gleichzeitige Aufrufe können beide gelingen. Fix: atomarer DB-Eintrag (`INSERT … UNIQUE`). (Test: `test_luecke_ticket_nonce_pruefung…`)
- **I-5** `base_url()` fällt ohne `PCL_BASE_URL` auf den Host-Kopf zurück (`app.py:4585-4587`), ebenso der Testport-Link im Portal (`portal.py:896-899`). Betrifft nur den Test ohne Domain. Fix: im Cloud-Modus ohne feste Adresse keine Links mit Host-Kopf bauen. (Test: `test_luecke_base_url…`)
- **I-9** Ticket steht in der URL (`/sso?t=`), nur 120 s und einmal gültig; Instanz sendet `Referrer-Policy: no-referrer`. Caddy-Zugriffsprotokoll bei Bedarf nicht einschalten. Kein Handlungsbedarf außer Hinweis.
- **I-10** Sitzungscookie ist zustandslos: Abmelden macht ein gestohlenes Cookie nicht ungültig (bis Ablauf nach 7 Tagen oder Passwortwechsel, `app.py:4530-4532`). Fix: Sitzungsnummer in der Instanz-DB.
- **I-11** Verwalter läuft einzelsträngig (`threaded=False`), `docker stop` bis 40 s: ein hängender Aufruf bremst alle anderen. Kein Sicherheitsproblem, Verfügbarkeit.
- **I-12** `refresh-instances.sh`/Sicherungen: alle Kundensicherungen liegen im selben Volumen `hs-backups` auf demselben Host (Hilfs-Container ohne Netz, nur lesend, korrekt). Keine Auslagerung, keine Löschung beim Entfernen einer Instanz (DSGVO-Frage, Betreiberprozess klären).

## Zum GitHub-Token („schon gelöst“)

Ich habe die zehn `HANDOVER.md` (cloud, hyperstead-neu, qa-merge, wt-*, canvas-design-worktree), `wissen/`, `plan/` und `handover/` durchsucht. **Eine dokumentierte Lösung gibt es nicht.** In den `HANDOVER.md` steht nur der allgemeine Stand (CSRF-Kopf, Audit-Log). Gefunden habe ich nur das offene Problem in `handover/assignment-98.md`: Push scheitert mit 403, weil der Token auf dem Pi bei „Contents“ und „Pull requests“ kein Schreibrecht hat (fine-grained, jeweils Read and write nötig); `handover/assignment-99.md` führt „GitHub-Token-Korrektur“ weiter als offenen Punkt für ABI. Im Code: `github_repo.py` liest nur `GITHUB_DEV_TOKEN`/`GITHUB_DEV_REPO` aus der Umgebung der **Kunden-Instanz** (Eingabe in der Oberfläche, verschlüsselt, `schluessel.py`), gibt ihn nie aus (`_scrub`) und meldet 401/403 mit klaren Texten. Der Betreiber-Token vom Pi taucht in keiner Instanz, in `PASS_ENV` oder in der Cloud auf. Empfehlung: den Weg (Rechte „Contents“ und „Pull requests“ je Read and write, Token nur in `.env`, nie in Chat/Bericht) in `docs/` oder `HANDOVER.md` aufnehmen, damit er nicht erneut verloren geht.

## Gehalten (mit Beleg und Test)

1. **Netz:** Je Instanz eigenes Bridge-Netz `hs-net-c<N>`; Netzname nur aus `c<Ziffern>` (`docker_api.py:100-118`, Test `test_docker_api_prueft_namen_streng`). Instanzen hängen nicht in `hyperstead-net`; der Verwalter nur dort (`docker-compose.yml`), also aus Instanzen nicht erreichbar. Nur Portal und Caddy (feste Namen aus der Umgebung, nie aus Eingaben) kommen dazu. Aufräumen berührt nur das eigene Netz (`test_verwalter_loeschen_betrifft_nur_die_gewaehlte_instanz`).
2. **Volumen/Mounts:** Genau ein Mount `hs-data-<label>` → `/data`; kein Docker-Socket, keine Binds, nicht privilegiert, `CapDrop ALL`, `no-new-privileges`, Root-Dateisystem schreibgeschützt (`verwalter.py:55-72`, `test_spec_hat_kein_docker_socket…`). Zwei Kunden teilen weder Volumen noch Netz noch Schlüssel. Veröffentlichung in der Cloud: `site_start` gesperrt (`app.py` unter `site_start`), öffentliche Seiten nur aus dem Schnappschuss `.public/` mit Prüfung gegen `..`, Dotdateien, Symlinks (`public_sites.py:120-133`, Test mit echten Symlinks). Datei-Links (`/files/…`) brauchen ein Token je Projekt und laufen immer in der Sandbox.
3. **Schlüssel:** Hauptschlüssel des Betreibers steht in keiner Instanz; Instanzschlüssel ist je Label per HMAC abgeleitet und einseitig (`instances.py:22-28`, Test `test_hauptschluessel_des_betreibers_steht_in_keiner_instanz`). Kunden-API-Schlüssel nur aus fester Namensliste, einzeln verschlüsselt (`schluessel.py`); PCL_*-Schalter, Adressen, `PATH`, `LD_PRELOAD` lassen sich dort nicht setzen (Test). Portal kann gesperrte Umgebungswerte (`PCL_CLOUD`, `PCL_LABEL`, Schalter) nicht überschreiben (Test).
4. **Authentifizierung:** Einmal-Ticket gebunden an Instanzschlüssel (Ticket von c1 gilt nicht in c2), Ablauf 120 s nicht verlängerbar, einmal einlösbar (Tests). Cookie ohne `Domain`, `HttpOnly`, `SameSite=Strict` in Portal und Instanz (Test, Quellprüfung). Schreibende API braucht `X-PCL` (Test). Design-Token des Portals ist an das Label gebunden; `c0001`, `c01`, `C1`, Pfadtricks und der Instanzschlüssel selbst werden abgelehnt (Test).
5. **Verwalter-API:** Alle Routen verlangen das Token; 15 böse Labels (`c1;rm`, `c1/../c2`, Unicode-Ziffern, Zeilenumbruch …) werden vor jedem Docker-Aufruf abgewiesen (Test); Löschen, Stoppen, Starten, Stufe betreffen nur das gewählte Label (Test mit Aufzeichnung der echten Docker-Pfade); Anlage nimmt keine freien Docker-Felder (`Image`, `Cmd`, `Binds`, `NetworkMode` … werden ignoriert, Test). Portal gibt dem Verwalter nur `cu["id"]`/`cid` aus Datenbank oder Sitzung (Quellprüfung).
6. **Agenten:** Im Cloud-Modus sind Shell, CLI, Werkstatt, Run, Cargo, Makros, Browser, Claude-Verbindungen auch gegen gesetzte Umgebungswerte gesperrt (Test startet den Prozess mit allen Schaltern auf „an“). `RECRUIT_PERMS` enthält kein `werkstatt`, `shell`, `connect`, `upload` (Test). SSRF: `check_public` blockiert Loopback, RFC1918, Docker-Bereiche, Link-Local/Metadaten, CGNAT, IPv6-ULA, IPv4-in-IPv6, Docker-Namen (`hyperstead-portal`, `hs-c2`, `hyperstead-verwalter`) und Mischantworten; `safe_get` prüft jede Weiterleitung; Verbindungen (`connect`) sind im Cloud-Modus nur öffentlich (17 Adressen, 4 Ziele inklusive Docker-Namen und `file://`, Tests). Restrisiko: DNS-Rebinding (Auflösen und Verbinden sind zwei Schritte) – bei gesperrtem Ausgang (I-4) entfällt es.

## Grenzen dieser Prüfung

- Nicht ausgeführt und deshalb offen: echtes Docker (Wirkung von `Internal`, iptables/nftables), echtes Caddy (Kopfdurchleitung von `CF-Connecting-IP`), Zertifikatsablauf, echte Host-Firewall. Alle Netz-Aussagen sind Code-Analyse plus Docker-Aufzeichner.
- Keine Prüfung der Oberfläche (XSS) und der Stripe-Zahlung (nur Attrappen).
- Ob Kunden-Inhalte (Agenten-Webseiten) Skripte unter dem Instanz-Ursprung ausführen können, wurde nur für `/files/` (Sandbox) und `public_dispatch` (eigene Domain) geprüft.

## Empfohlene Reihenfolge

1. I-1 (kleiner Fix, hoher Nutzen) und I-2 (PASS_ENV/Mailweg) als Pakete mit Test; die sechs `xfail` entfernen, wenn sie grün werden.
2. Entscheidung ABI zu I-4: Egress-Proxy vor `lock`; bis dahin Host-Firewall und `egress-check.sh`.
3. I-7/E-3/I-8: Cookie-Name je Instanz, Caddy-Regel, Portal-Endpunkte trennen.
4. M2 (Socket-Proxy) wie geplant.
5. Nach jedem Merge prüft ein anderer als der Merger; auf dem Server (macht ABI): `git pull`, `bash deploy/cloud/start.sh`, `bash deploy/cloud/refresh-instances.sh`.

## Git

Branch `test/isolation-audit` (Worktree `/tmp/wt-iso`, Basis a754e9f), nicht gepusht. Geändert/neu: `tests/test_isolation_audit.py`, `TEST_REPORT.md`. Kein Produktivcode angefasst.
