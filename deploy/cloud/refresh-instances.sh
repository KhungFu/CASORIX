#!/usr/bin/env bash
# Aktualisiert alle vom Verwalter angelegten Kundeninstanzen auf hyperstead:latest.
# Datenvolumes bleiben erhalten; gestoppte Instanzen bleiben gestoppt.
# Seit Paket A haengt jede Instanz in einem eigenen Netz hs-net-<label>; beim Aktualisieren wird sie dorthin umgezogen.
# Das alte gemeinsame Netz wird NIE automatisch geloescht.
set -euo pipefail
cd "$(dirname "$0")/../.."
DC=(docker compose --env-file .env -f deploy/cloud/docker-compose.yml)

docker info >/dev/null
docker image inspect hyperstead:latest >/dev/null
if ! "${DC[@]}" ps --status running --services | grep -qx hyperstead-verwalter; then
  echo "FEHLER: hyperstead-verwalter laeuft nicht. Erst deploy/cloud/start.sh erfolgreich ausfuehren."
  exit 1
fi

echo "Gefundene Kundeninstanzen:"
"${DC[@]}" exec -T hyperstead-verwalter python - <<'PY'
import docker_api as D
for name, state in D.list_managed():
    i = D.inspect(name) or {}
    labels = (i.get("Config", {}).get("Labels") or {})
    plan = labels.get("hyperstead.plan", "unbekannt")
    nets = ", ".join(sorted((i.get("NetworkSettings", {}).get("Networks") or {}).keys())) or "unbekannt"
    print(f"  {name}: {state or 'unbekannt'} (Plan: {plan}, Netz: {nets})")
PY

echo
echo "Die Instanz-Container werden mit hyperstead:latest neu erstellt und in ihr eigenes Netz (hs-net-<label>) umgezogen."
echo "Kundendaten liegen in separaten Docker-Volumes; diese werden NICHT geloescht."
echo "Das alte gemeinsame Netz bleibt bestehen und wird nicht automatisch geloescht."
echo "Laufende Instanzen haben waehrend der Aktualisierung kurzzeitig eine Unterbrechung."
read -r -p "Testinstanzen jetzt aktualisieren? [j/N] " answer
case "$answer" in j|J|ja|JA|Ja) ;; *) echo "Abgebrochen; nichts wurde geaendert."; exit 0 ;; esac

"${DC[@]}" exec -T hyperstead-verwalter python - <<'PY'
import re
import docker_api as D
import verwalter

items = D.list_managed()
if not items:
    print("Keine verwalteten Kundeninstanzen gefunden.")
    raise SystemExit(0)

for name, state in items:
    match = re.fullmatch(r"hs-(c[0-9]{1,9})", name)
    if not match:
        print(f"UEBERSPRUNGEN: unerwarteter Containername {name}")
        continue
    label = match.group(1)
    try:
        result = verwalter.refresh_image(label)
    except Exception as e:
        print(f"FEHLER: {label}: {e}")
        continue
    nets = ", ".join(sorted(((D.inspect(name) or {}).get("NetworkSettings", {}).get("Networks") or {}).keys())) or "unbekannt"
    print(f"OK: {label} -> {result.get('state', 'aktualisiert')} (Netz: {nets})")
PY

# F-A1: zur Sicherheit Portal/Caddy in alle laufenden Instanznetze haengen (nur laufende; schon verbundene sind in Ordnung)
"${DC[@]}" exec -T hyperstead-verwalter python -c "
import netz
r = netz.reconnect_all()
bad = {l: netz.failed(v) for l, v in r.items() if netz.failed(v)}
print('  Instanznetze: ' + str(len(r)) + ' laufende Instanz(en) geprueft' + (', NICHT verbunden: ' + str(bad) if bad else ', Portal und Caddy verbunden'))
" 2>&1 || echo "  (Hinweis: Instanznetze konnten nicht geprueft werden; der Verwalter versucht es innerhalb einer Minute selbst.)"
echo
echo "Aktualisierung abgeschlossen. Bitte eine Kundeninstanz im Browser neu laden."
