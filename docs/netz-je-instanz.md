# Netz je Kunden-Instanz (Paket A und F-A1)

Stand: Branch `feature/netz-je-instanz`. Gilt nur für den Cloud-Modus (siehe `docs/cloud-modus.md`).
Die Architektur bleibt: **eine abgeschottete Instanz je Kunde** (eigener Container, eigene Datenbank, eigenes Datenvolumen). Dieses Paket schottet zusätzlich das Netzwerk ab.

## Warum

Vorher hingen alle Kunden-Instanzen im gemeinsamen Docker-Netz `hyperstead-net`. Sie konnten sich dort gegenseitig sehen und den Port des Verwalters erreichen. Jetzt hat jede Instanz ein eigenes Netz.

## Was sich ändert

| Punkt | Neu |
|---|---|
| Netz | Je Instanz ein eigenes Bridge-Netz `hs-net-c<Nummer>` (Code: `netz.py`, Hilfsfunktionen in `docker_api.py`). Der Name wird streng aus dem Label abgeleitet (`hs-net-c` plus Ziffern), alles andere wird abgelehnt. |
| Wer hängt dort | Die Instanz selbst, das Portal und Caddy. Die Namen kommen aus `PCL_PORTAL_CONTAINER` und `PCL_PROXY_CONTAINER` (Standard `hyperstead-portal` und `hyperstead-caddy`, in `deploy/cloud/docker-compose.yml` als feste `container_name` gesetzt). Nie aus Eingaben im Portal. |
| Instanzen untereinander | Sehen sich nicht mehr. Der Verwalter-Port ist aus Instanzen nicht erreichbar. |
| Rechte | Unverändert: kein `Privileged`, kein Docker-Socket in Instanzen, `build_spec` verwirft weiterhin `Privileged`, `Binds` und eigenes `NetworkMode` aus Eingaben. |
| Aufräumen | Beim Löschen einer Instanz werden Portal und Caddy gelöst und das Netz entfernt. Scheitert das, blockiert es das Löschen nicht. Das alte gemeinsame Netz `hyperstead-net` wird **nie** automatisch gelöscht. |

Das Netz ist absichtlich **nicht** `Internal`: Instanzen brauchen Ausgang zu den KI-Anbietern. Sie erreichen deshalb weiterhin das Host-Gateway und das Heimnetz. Egress-Regeln (iptables `DOCKER-USER`) sind ein eigenes, noch offenes Paket (F-A2).

## F-A1: Verbinden prüfen und nach Neustart heilen

Docker hängt einen neu angelegten Caddy- oder Portal-Container nicht von selbst wieder in die Netze `hs-net-<Label>`. Deshalb gilt:

1. **Anlegen, Image erneuern, Plan wechseln:** Der Verwalter wertet das Ergebnis von `netz.connect_peers` aus.
   - Scheitert **Caddy**, ist das ein harter Fehler (HTTP 502). Die Instanz wäre sonst nicht erreichbar.
   - Scheitert nur das **Portal**, läuft die Instanz weiter. Die Warnung steht im Status des Verwalters unter `network_warnings` (ohne Zugangsdaten im Log). Angezeigt wird sie im Portal noch nicht (offenes Paket).
2. **Neu verbinden:** `netz.reconnect_all()` hängt Portal und Caddy erneut in die Netze **aller laufenden** Instanzen. Gestoppte werden übersprungen. Schon verbundene gelten als in Ordnung. Die Funktion wirft nie.
   - beim Start des Verwalters,
   - danach alle `PCL_RECONNECT_INTERVAL` Sekunden (Standard 300, `0` = nur beim Start),
   - am Ende von `bash deploy/cloud/start.sh` und `bash deploy/cloud/refresh-instances.sh`.

## Einstellungen

| Schlüssel | Standard | Wirkung |
|---|---|---|
| `PCL_PORTAL_CONTAINER` | `hyperstead-portal` | Containername des Portals, wird in die Instanznetze gehängt. |
| `PCL_PROXY_CONTAINER` | `hyperstead-caddy` | Containername von Caddy, wird in die Instanznetze gehängt. |
| `PCL_RECONNECT_INTERVAL` | `300` | Abstand des erneuten Verbindens in Sekunden. `0` = nur beim Start des Verwalters. |

Alle drei stehen in der README-Tabelle „Was passiert, wenn etwas fehlt“ (6 Sprachen).

## Betrieb: nach dem Merge auf dem Server

Der Merge bringt den Code nicht in laufende Container. Auf dem Server, in dieser Reihenfolge:

1. `git pull`
2. `bash deploy/cloud/start.sh` (baut neu, startet Portal, Verwalter und Caddy, ruft `netz.reconnect_all()` auf)
3. `bash deploy/cloud/refresh-instances.sh` (zieht jede Kunden-Instanz in ihr eigenes Netz um und zeigt je Instanz das Netz an)

Prüfung danach (am besten durch einen Dritten):

- `docker network ls | grep hs-net-` zeigt je Kunde ein Netz.
- Eine Kunden-Instanz ist über Caddy erreichbar.
- `docker logs` des Verwalters enthält keine Zeilen `network hs-net-…: not connected`.
- Nach `docker compose up -d --force-recreate caddy` sind die Instanzen spätestens nach `PCL_RECONNECT_INTERVAL` Sekunden wieder erreichbar (sofort nach `bash deploy/cloud/refresh-instances.sh`).

Rückweg: Das alte Netz `hyperstead-net` und alle Datenvolumes bleiben bestehen. Zurück auf den alten Stand mit `git checkout <alter Commit>` im Serverordner, danach die Schritte 2 und 3 wiederholen.

## Grenzen und Tests

- Nur gegen Attrappen getestet (`tests/test_netz_je_instanz.py`, erweitert `tests/test_verwalter.py`). Ein echter Lauf mit Docker und Caddy fehlt noch, besonders `reconnect_all` nach einem echten Caddy-Neustart.
- Offen: Anzeige von `network_warnings` im Portal (Backend und Frontend), Egress-Regeln (F-A2), Socket-Proxy für den Docker-Zugriff des Verwalters (M2).
