#!/usr/bin/env bash
# Pruefen und reparieren: "Ich komme nicht an das Portal ran" (Heimnetz/Internet).
#   bash deploy/cloud/doctor.sh          -> zeigt, was laeuft, und was zu tun ist
#   bash deploy/cloud/doctor.sh --lan    -> schaltet den Zugang aus dem Heimnetz EIN (aendert .env, startet neu) und zeigt die Adresse
set -u
cd "$(dirname "$0")/../.."
ENVF=".env"
DC=(docker compose --env-file "$ENVF" -f deploy/cloud/docker-compose.yml)
ok()   { echo "  [ok]   $*"; }
bad()  { echo "  [FEHLT] $*"; PROBLEMS=$((PROBLEMS+1)); }
PROBLEMS=0

setv() {  # setv KEY VALUE: Wert in .env setzen oder anhaengen
  if grep -q "^$1=" "$ENVF"; then sed -i "s|^$1=.*|$1=$2|" "$ENVF"; else echo "$1=$2" >> "$ENVF"; fi
}

if [ "${1:-}" = "--mail" ]; then
  H="${2:-}"; [ -n "$H" ] || { echo "Benutzung: bash deploy/cloud/doctor.sh --mail smtp.deinserver.de"; exit 1; }
  echo "== Mail-Ports von diesem Server zu $H =="
  "${DC[@]}" exec -T casorix-portal python - "$H" <<'PY'
import socket, ssl, sys
h = sys.argv[1]
for port, mode in ((587, "STARTTLS"), (465, "SSL"), (25, "STARTTLS")):
    try:
        s = socket.create_connection((h, port), timeout=10)
        if mode == "SSL":
            s = ssl.create_default_context().wrap_socket(s, server_hostname=h)
        s.settimeout(10)
        banner = s.recv(120).decode("utf-8", "replace").strip()
        print(f"  [ok]   Port {port} ({mode}): {banner[:80] or 'verbunden, aber keine Begruessung'}")
        s.close()
    except Exception as e:
        print(f"  [FEHLT] Port {port} ({mode}): {type(e).__name__} {str(e)[:60]}")
PY
  echo "  Port mit [ok] im Assistenten eintragen. Gehen alle nicht, blockiert der Anbieter/Router ausgehende Mails: dann einen Mail-Dienst mit Port 443/2525 oder anderen Anbieter nutzen."
  exit 0
fi

if [ "${1:-}" = "--instances" ]; then
  echo "== Warum startet die Kunden-Instanz nicht? =="
  docker info >/dev/null 2>&1 || { echo "  [FEHLT] Docker laeuft nicht oder du darfst es nicht benutzen"; exit 1; }
  VS="$("${DC[@]}" ps --format '{{.Service}} {{.State}}' 2>/dev/null | grep '^casorix-verwalter ' | cut -d' ' -f2)"
  if [ "$VS" = "running" ]; then ok "Verwalter laeuft"; else bad "Verwalter laeuft nicht (Status: ${VS:-nicht vorhanden}): ${DC[*]} up -d --build"; fi
  if docker image inspect casorix:latest >/dev/null 2>&1; then ok "Image casorix:latest ist da"; else bad "Image casorix:latest fehlt: ${DC[*]} build"; fi
  "${DC[@]}" exec -T casorix-portal python - <<'PY'
import os, requests
u = os.environ.get("VERWALTER_URL", "http://casorix-verwalter:8790")
try:
    r = requests.get(u + "/instances", timeout=5)
    print(f"  [ok]   Portal erreicht den Verwalter ({u}, Antwort {r.status_code})")
except Exception as e:
    print(f"  [FEHLT] Portal erreicht den Verwalter NICHT ({u}): {type(e).__name__}. Neu starten: bash deploy/cloud/start.sh")
PY
  echo "  Gruppe des Docker-Sockets: $(stat -c %g /var/run/docker.sock 2>/dev/null)  |  DOCKER_GID in .env: $(grep '^DOCKER_GID=' "$ENVF" | tail -1 | cut -d= -f2-)  (muessen gleich sein)"
  echo
  echo "-- Letzte Zeilen des Verwalters --"
  "${DC[@]}" logs --tail 25 casorix-verwalter 2>&1 | sed 's/^/   /'
  echo
  echo "-- Kunden und Stand ihrer Instanz (aus dem Portal) --"
  "${DC[@]}" exec -T casorix-portal python - <<'PY'
import sqlite3
c = sqlite3.connect("/data/portal.db")
for u, s, n in c.execute("SELECT username, inst, inst_note FROM customers ORDER BY id"):
    print(f"   {u}: {s or '-'}  {n or ''}")
PY
  echo
  echo "Die Zeile 'Verwalter NNN: ...' bzw. der Fehler oben nennt den Grund. Danach im Betreiberbereich bei dem Kunden 'Retry instance' klicken."
  exit 0
fi

echo "== CASORIX-Cloud: Pruefung =="
if ! docker info >/dev/null 2>&1; then bad "Docker laeuft nicht oder du darfst es nicht benutzen (sudo systemctl start docker; Benutzer in Gruppe docker?)"; exit 1; fi
ok "Docker laeuft"
if [ ! -f "$ENVF" ]; then bad "Es gibt keine .env im Hauptordner. Erst 'bash deploy/cloud/install-cloud.sh' ausfuehren."; exit 1; fi
ok ".env gefunden"

if [ -n "$(docker ps -q --filter label=com.docker.compose.service=hyperstead-portal 2>/dev/null)" ]; then
  bad "Hier laeuft noch das Portal unter dem alten Namen Hyperstead. Einmal umstellen (Daten bleiben): bash deploy/cloud/start.sh"; exit 1
fi

if [ "${1:-}" = "--lan" ]; then
  setv PORTAL_BIND 0.0.0.0
  setv PCL_INSTANCE_PORT_BASE 9100
  echo "  Heimnetz-Zugang in .env eingeschaltet. Starte neu ..."
  "${DC[@]}" up -d --build
  sleep 5
fi

BIND="$(grep '^PORTAL_BIND=' "$ENVF" | tail -1 | cut -d= -f2-)"
if [ -n "$(grep '^PORTAL_HOST=' "$ENVF" | tail -1 | cut -d= -f2-)" ]; then
  ok "Zugang ueber Caddy mit HTTPS (PORTAL_HOST ist gesetzt). Router: Port 80 und 443 freigeben."
elif [ -z "$BIND" ] || [ "$BIND" = "127.0.0.1" ]; then
  bad "Das Portal ist nur auf DIESEM Rechner erreichbar (PORTAL_BIND ist leer). Loesung: bash deploy/cloud/doctor.sh --lan"
else
  ok "PORTAL_BIND=$BIND (von anderen Geraeten erreichbar)"
fi

STATE="$("${DC[@]}" ps --format '{{.Service}} {{.State}}' 2>/dev/null | grep '^casorix-portal ' | cut -d' ' -f2)"
if [ "$STATE" = "running" ]; then ok "Portal-Container laeuft"; else
  bad "Portal-Container laeuft nicht (Status: ${STATE:-nicht vorhanden}). Letzte Zeilen:"
  "${DC[@]}" logs --tail 15 casorix-portal 2>&1 | sed 's/^/        /'
  echo "        Starten: ${DC[*]} up -d --build"
fi

PORTMAP="$("${DC[@]}" port casorix-portal 8787 2>/dev/null)"
[ -n "$PORTMAP" ] && echo "  Docker-Port: $PORTMAP"

CODE="$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 http://127.0.0.1:8800/static/logo/casorix-32.png 2>/dev/null)"
if [ "$CODE" = "200" ]; then ok "Auf diesem Rechner antwortet das Portal (http://127.0.0.1:8800)"; else bad "Auf diesem Rechner antwortet das Portal NICHT (Antwort: ${CODE:-keine}). Siehe Log oben."; fi

CADDY_MODE=""
[ -n "$(grep '^PORTAL_HOST=' "$ENVF" | tail -1 | cut -d= -f2-)" ] && CADDY_MODE=1
if [ -n "$CADDY_MODE" ]; then
  PH="$(grep '^PORTAL_HOST=' "$ENVF" | tail -1 | cut -d= -f2-)"
  CS="$("${DC[@]}" --profile proxy ps --format '{{.Service}} {{.State}}' 2>/dev/null | grep '^caddy ' | cut -d' ' -f2)"
  if [ "$CS" = "running" ]; then ok "Caddy laeuft (HTTPS fuer $PH)"; else bad "Caddy laeuft nicht (Status: ${CS:-nicht vorhanden}): bash deploy/cloud/start.sh"; fi
  C="$(curl -sk -o /dev/null -w '%{http_code}' --max-time 8 --resolve "$PH:443:127.0.0.1" "https://$PH/static/logo/casorix-32.png" 2>/dev/null)"
  if [ "$C" = "200" ]; then ok "https://$PH antwortet auf diesem Rechner (HTTPS und Zertifikat funktionieren)"; else bad "https://$PH antwortet auf diesem Rechner nicht (Antwort: ${C:-keine}). Caddy-Log: ${DC[*]} --profile proxy logs --tail 30 caddy"; fi
  echo "  (Im Domain-Modus ist http://<IP>:8800 mit Absicht zu: von aussen geht alles ueber Caddy auf Port 443.)"
  IPS=""
else
IPS="$(hostname -I 2>/dev/null | tr ' ' '\n' | grep -E '^[0-9]+\.[0-9]+\.[0-9]+\.[0-9]+$' | grep -v '^172\.\(1[7-9]\|2[0-9]\|3[01]\)\.' )"
for ip in $IPS; do
  c="$(curl -s -o /dev/null -w '%{http_code}' --max-time 5 "http://$ip:8800/static/logo/casorix-32.png" 2>/dev/null)"
  if [ "$c" = "200" ]; then ok "Im Heimnetz erreichbar:  http://$ip:8800"; else bad "http://$ip:8800 antwortet nicht (Antwort: ${c:-keine})."; fi
done
[ -z "$IPS" ] && [ -z "$CADDY_MODE" ] && bad "Keine Netzwerkadresse gefunden (hostname -I). Ist das LAN-Kabel/WLAN verbunden?"
fi

if command -v ufw >/dev/null 2>&1 && ufw status 2>/dev/null | grep -q "Status: active"; then
  ufw status | grep -q "8800" || bad "Firewall ufw ist aktiv und Port 8800 ist nicht erlaubt: sudo ufw allow 8800/tcp"
fi

# Platz fuer Kunden-Netze (Stufe-1-Paket): ab Werk nur ca. 31 Docker-Netze
NETS="$(docker network ls --format '{{.Name}}' 2>/dev/null | grep -c '^hs-net-c' || true)"
if [ -f /etc/docker/daemon.json ] && grep -q default-address-pools /etc/docker/daemon.json; then
  ok "Docker-Adressbereiche fuer Kunden-Netze eingerichtet ($NETS Kunden-Netze)"
elif [ "${NETS:-0}" -ge 20 ]; then
  bad "Nur ca. 31 Docker-Netze moeglich, schon $NETS Kunden-Netze: sudo bash deploy/cloud/docker-netze.sh"
else
  echo "  [Hinweis] Ab ca. 30 Kunden braucht Docker mehr Adressen: sudo bash deploy/cloud/docker-netze.sh ($NETS Kunden-Netze)"
fi

# Erreichen die Kunden-Instanzen das Portal (Design-Shop, Welten)? Wunsch ABI 2026-12-14: "The design service is not reachable"
# Fehlt das Portal im Instanznetz (z. B. gerade neu angelegt), haengt doctor.sh es selbst wieder hinein und prueft erneut.
PORTAL_C="${PCL_PORTAL_CONTAINER:-casorix-portal}"
portal_check() {
  docker exec "$1" python -c "
import os, socket, urllib.parse as p, urllib.request as u
url = os.environ.get('PCL_PORTAL_URL', 'http://casorix-portal:8787')
host = p.urlparse(url).hostname or '?'
try:
    socket.getaddrinfo(host, None)
except OSError:
    print('NAME ' + host); raise SystemExit
try:
    print(u.urlopen(url + '/static/logo/casorix-32.png', timeout=5).status)
except Exception as e:
    print('ERR ' + host + ': ' + str(e)[:100])
" 2>&1 | tail -1
}
for c in $(docker ps --format '{{.Names}}' 2>/dev/null | grep -E '^hs-c[0-9]+$'); do
  NETMODE="$(docker inspect -f '{{.HostConfig.NetworkMode}}' "$c" 2>/dev/null)"
  R="$(portal_check "$c")"
  if [ "${R%% *}" = "NAME" ] && [ "$NETMODE" = "hs-net-${c#hs-}" ]; then
    PNAME="${R#NAME }"
    echo "  [..] $c kennt den Namen $PNAME nicht. Haenge $PORTAL_C unter diesem Namen ins Netz $NETMODE ..."
    docker network disconnect -f "$NETMODE" "$PORTAL_C" >/dev/null 2>&1
    if [ "$PNAME" = "$PORTAL_C" ]; then docker network connect "$NETMODE" "$PORTAL_C" >/dev/null 2>&1
    else docker network connect --alias "$PNAME" "$NETMODE" "$PORTAL_C" >/dev/null 2>&1; fi
    R="$(portal_check "$c")"
  fi
  if [ "$R" = "200" ]; then ok "$c erreicht das Portal (Netz $NETMODE)"
  elif [ "${R%% *}" = "NAME" ]; then bad "$c kennt den Namen ${R#NAME } nicht (Netz $NETMODE). Der Name kommt aus PORTAL_INTERNAL_URL in .env (empfohlen: http://$PORTAL_C:8787). Danach: bash deploy/cloud/start.sh"
  else bad "$c erreicht das Portal NICHT (Netz $NETMODE, ${R:0:140}). Der Verwalter repariert das innerhalb einer Minute selbst; sonst: bash deploy/cloud/refresh-instances.sh"; fi
done

# Erreicht Caddy die Kunden-Instanzen? Sonst zeigt "Open CASORIX" HTTP ERROR 502 (ABI 2026-12-19, hs-c4 auf Port 9204).
# Fehlt Caddy im Instanznetz, haengt doctor.sh ihn selbst wieder hinein und prueft erneut.
PROXY_C="${PCL_PROXY_CONTAINER:-casorix-caddy}"
caddy_check() {
  docker exec "$PROXY_C" wget -q -T 5 -O /dev/null "http://$1:8787/static/logo/casorix-32.png" >/dev/null 2>&1 && echo 200 && return
  docker exec "$PROXY_C" nslookup "$1" >/dev/null 2>&1 || { echo NAME; return; }
  echo ERR
}
if docker ps --format '{{.Names}}' 2>/dev/null | grep -qx "$PROXY_C"; then
  for c in $(docker ps -a --format '{{.Names}}' 2>/dev/null | grep -E '^hs-c[0-9]+$'); do
    NETMODE="$(docker inspect -f '{{.HostConfig.NetworkMode}}' "$c" 2>/dev/null)"
    STATE="$(docker inspect -f '{{.State.Status}} {{if .State.Health}}{{.State.Health.Status}}{{end}}' "$c" 2>/dev/null)"
    case "$STATE" in
      running*) ;;
      *) bad "$c laeuft nicht (Zustand: $STATE). Letzte Zeilen: docker logs --tail 40 $c"; continue ;;
    esac
    R="$(caddy_check "$c")"
    if [ "$R" = "NAME" ] && [ "$NETMODE" = "hs-net-${c#hs-}" ]; then
      echo "  [..] $PROXY_C findet $c nicht. Haenge $PROXY_C ins Netz $NETMODE ..."
      docker network disconnect -f "$NETMODE" "$PROXY_C" >/dev/null 2>&1
      docker network connect "$NETMODE" "$PROXY_C" >/dev/null 2>&1
      R="$(caddy_check "$c")"
    fi
    if [ "$R" = "200" ]; then ok "$PROXY_C erreicht $c (Zustand: $STATE)"
    elif [ "$R" = "NAME" ]; then bad "$PROXY_C findet $c nicht (Netz $NETMODE). Danach: bash deploy/cloud/start.sh"
    else bad "$PROXY_C erreicht $c, aber die Instanz antwortet nicht (Zustand: $STATE). Startet sie gerade neu, 2 Minuten warten; sonst: docker logs --tail 40 $c"; fi
  done
fi

CODE="$("${DC[@]}" logs casorix-portal 2>&1 | grep 'SETUP CODE' | tail -1 | sed 's/.*: //')"
[ -n "$CODE" ] && { echo; echo "Einrichtungscode fuer den Assistenten im Browser: $CODE"; }

PUB="$(curl -4 -s --max-time 5 https://ifconfig.me 2>/dev/null)"
echo
echo "Von aussen (Internet):"
echo "  Oeffentliche IP dieses Anschlusses: ${PUB:-unbekannt}"
echo "  Wenn die Router-Freigabe fuer Port 80/443 (mit Caddy, empfohlen) oder 8800 auf die Heimnetz-Adresse dieses Pi zeigt,"
echo "  und der Name (z. B. assis.ddnsking.com) auf diese IP zeigt, geht es von aussen. Bei Mobilfunk-Router/CGNAT geht das meist NICHT:"
echo "  dann Tunnel: cloudflared tunnel --url http://localhost:8800   (siehe Anleitung Kapitel 3A/3D)"
echo
if [ "$PROBLEMS" = "0" ]; then echo "Alles in Ordnung auf diesem Rechner."; else echo "$PROBLEMS Punkt(e) zu beheben (siehe [FEHLT])."; fi
