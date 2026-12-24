#!/usr/bin/env bash
# Einrichtung fuer Einsteiger: EIN Befehl, drei Fragen, am Ende alle Zugangsdaten.
#   bash deploy/cloud/start.sh
# Installiert Docker falls noetig, schreibt die .env, startet alles und zeigt Adresse, Einrichtungscode und Router-Freigaben.
# Erneut ausfuehrbar: bestehende Werte (auch der Schluessel) bleiben, Antworten werden uebernommen.
set -u
cd "$(dirname "$0")/../.."
ENVF=".env"
COMPOSE="deploy/cloud/docker-compose.yml"
SUDO=""; [ "$(id -u)" != "0" ] && command -v sudo >/dev/null 2>&1 && SUDO="sudo"

say()  { echo; echo "== $* =="; }
die()  { echo; echo "FEHLER: $*"; exit 1; }
getv() { [ -f "$ENVF" ] && grep "^$1=" "$ENVF" | tail -1 | cut -d= -f2- || true; }
setv() { if grep -q "^$1=" "$ENVF" 2>/dev/null; then sed -i "s|^$1=.*|$1=$2|" "$ENVF"; else echo "$1=$2" >> "$ENVF"; fi; }
ask()  { local p="$1" d="$2" a; if [ -n "$d" ]; then read -r -p "$p [$d]: " a || true; echo "${a:-$d}"; else read -r -p "$p: " a || true; echo "$a"; fi; }
safe() { case "$1" in *[!A-Za-z0-9._@:/-]*) die "Ungueltige Eingabe: $1 (nur Buchstaben, Ziffern und . _ @ : / -)";; esac; }

say "Schritt 1 von 4: Docker"
if ! command -v docker >/dev/null 2>&1; then
  echo "Docker ist nicht installiert."
  read -r -p "Jetzt automatisch installieren (get.docker.com, braucht Internet und Administratorrechte)? [J/n]: " a || true
  case "${a:-j}" in n|N) die "Ohne Docker geht es nicht. Installation: https://docs.docker.com/engine/install/";; esac
  curl -fsSL https://get.docker.com -o /tmp/get-docker.sh || die "Download von get.docker.com ging nicht (Internet?)."
  $SUDO sh /tmp/get-docker.sh || die "Die Docker-Installation ist fehlgeschlagen."
  [ -n "$SUDO" ] && $SUDO usermod -aG docker "$USER" 2>/dev/null
fi
DOCKER=(docker)
if ! docker info >/dev/null 2>&1; then
  if $SUDO docker info >/dev/null 2>&1; then DOCKER=($SUDO docker); echo "  (Docker laeuft nur mit sudo. Nach erneutem Anmelden geht es ohne.)"
  else die "Docker laeuft nicht. Starten mit: sudo systemctl start docker"; fi
fi
DC=("${DOCKER[@]}" compose --env-file "$ENVF" -f "$COMPOSE")
"${DOCKER[@]}" compose version >/dev/null 2>&1 || die "'docker compose' fehlt (Docker-Compose-Plugin installieren)."
echo "  Docker ist bereit."

say "Schritt 2 von 4: Drei Fragen"
LANIP="$(hostname -I 2>/dev/null | tr ' ' '\n' | grep -E '^(10\.|192\.168\.|172\.(1[6-9]|2[0-9]|3[01])\.)' | grep -v '^172\.17\.' | head -1)"
PUBIP="$(curl -4 -s --max-time 6 https://ifconfig.me 2>/dev/null || true)"
echo "  Dieser Rechner im Heimnetz: ${LANIP:-unbekannt}    Oeffentliche IP des Anschlusses: ${PUBIP:-unbekannt}"
echo
echo "1) Hast du einen Namen (Domain) fuer das Portal, z. B. portal.deinefirma.de? Dann gibt es HTTPS (Schloss im Browser)."
echo "   Leer lassen = Zugriff nur per IP-Adresse ohne Verschluesselung (gut zum Testen)."
HOST="$(ask "Domain fuer das Portal" "$(getv PORTAL_HOST)")"; HOST="${HOST#https://}"; HOST="${HOST#http://}"; HOST="${HOST%%/*}"; safe "$HOST"
ACME=""; IDOM=""
if [ -n "$HOST" ]; then
  echo
  echo "2) E-Mail-Adresse fuer das HTTPS-Zertifikat (Let's Encrypt, nur fuer Warnungen):"
  ACME="$(ask "E-Mail" "$(getv ACME_EMAIL)")"; safe "$ACME"
  [ -n "$ACME" ] || die "Fuer HTTPS wird eine E-Mail-Adresse gebraucht."
  echo
  echo "3) Optional: Domain fuer die Instanzen deiner Kunden, z. B. apps.deinefirma.de (braucht den DNS-Eintrag *.apps.deinefirma.de)."
  echo "   Leer lassen = Instanzen nur ueber Testports (9101, 9102, ...)."
  IDOM="$(ask "Domain fuer Kunden-Instanzen" "$(getv INSTANCE_DOMAIN)")"; safe "$IDOM"
fi

say "Schritt 3 von 4: Einstellungen schreiben und starten"
if [ ! -f "$ENVF" ]; then
  umask 077
  : > "$ENVF"
  setv PCL_SECRET_KEY "$(head -c 48 /dev/urandom | base64 | tr -d '=+/\n' | head -c 48)"
  echo "  Neue .env mit zufaelligem Hauptschluessel angelegt."
fi
if ! grep -q '^PCL_SECRET_KEY=.\{32,\}' "$ENVF"; then
  # leer oder zu kurz (z. B. aus env.example kopiert): damit lief das System nie, ein neuer Schluessel ist gefahrlos
  setv PCL_SECRET_KEY "$(head -c 48 /dev/urandom | base64 | tr -d '=+/\n' | head -c 48)"
  echo "  Hauptschluessel fehlte oder war zu kurz: neuer zufaelliger Schluessel eingetragen."
fi
# Geheimer Kopf zwischen Caddy und den Diensten: nur so wird X-Forwarded-For geglaubt (kein Erfinden der Adresse beim direkten Zugriff auf Instanz-Ports)
grep -q '^PCL_PROXY_KEY=.\{16,\}' "$ENVF" || setv PCL_PROXY_KEY "$(head -c 32 /dev/urandom | base64 | tr -d '=+/\n' | head -c 32)"
TZV="$(getv PCL_TZ)"; [ -z "$TZV" ] && TZV="$(cat /etc/timezone 2>/dev/null || echo Europe/Berlin)"
setv PCL_TZ "$TZV"
setv DOCKER_GID "$(stat -c %g /var/run/docker.sock 2>/dev/null || echo 999)"
setv PCL_TRIAL_DAYS "$(getv PCL_TRIAL_DAYS | grep . || echo 30)"
setv PCL_INSTANCE_PORT_BASE 9100
if [ -n "$HOST" ]; then
  setv PORTAL_HOST "$HOST"; setv ACME_EMAIL "$ACME"; setv INSTANCE_DOMAIN "$IDOM"
  setv TRUST_PROXY 1; setv PCL_BASE_URL "https://$HOST"
  setv PORTAL_BIND 127.0.0.1                       # von aussen nur ueber Caddy (HTTPS)
  if [ -n "$IDOM" ]; then setv CADDYFILE ./Caddyfile.portal; setv PCL_INSTANCE_TLS_BASE ""; else setv CADDYFILE ./Caddyfile.simple; setv PCL_INSTANCE_TLS_BASE 9200; fi
  PROFILE=(--profile proxy)
else
  setv PORTAL_HOST ""; setv ACME_EMAIL ""; setv INSTANCE_DOMAIN ""; setv CADDYFILE ./Caddyfile.simple
  setv TRUST_PROXY 0; setv PCL_BASE_URL ""; setv PCL_INSTANCE_TLS_BASE ""
  setv PORTAL_BIND 0.0.0.0                         # per IP-Adresse aus dem Heimnetz/Internet erreichbar
  PROFILE=()
fi
chmod 600 "$ENVF" 2>/dev/null
echo "  Starte (beim ersten Mal dauert das Bauen einige Minuten) ..."
"${DC[@]}" "${PROFILE[@]}" build || die "Das Bauen ist fehlgeschlagen. Es wurde nichts umgestellt, alles laeuft weiter wie vorher."
# Umzug auf den Namen CASORIX (2026-12-24): alte Dienste entfernen, sonst sind ihre Ports und Netze belegt. Nur Container, nie Volumen (Daten bleiben).
for svc in hyperstead-portal hyperstead-verwalter; do
  OLDC="$("${DOCKER[@]}" ps -aq --filter "label=com.docker.compose.service=$svc")"
  [ -z "$OLDC" ] || { echo "  Alter Dienst $svc wird durch ${svc/hyperstead/casorix} ersetzt ..."; "${DOCKER[@]}" stop -t 20 $OLDC >/dev/null; "${DOCKER[@]}" rm $OLDC >/dev/null; }
done
"${DC[@]}" "${PROFILE[@]}" up -d || die "Docker konnte nicht starten. Siehe Meldungen oben; danach: bash deploy/cloud/doctor.sh"

say "Schritt 4 von 4: Pruefen"
OK=0
for i in $(seq 1 60); do
  [ "$(curl -s -o /dev/null -w '%{http_code}' --max-time 4 http://127.0.0.1:8800/static/logo/casorix-32.png 2>/dev/null)" = "200" ] && OK=1 && break
  sleep 2
done
[ "$OK" = "1" ] || { echo "  Das Portal antwortet noch nicht. Letzte Zeilen:"; "${DC[@]}" logs --tail 20 casorix-portal 2>&1 | sed 's/^/    /'; die "Pruefen mit: bash deploy/cloud/doctor.sh"; }
echo "  Das Portal laeuft."
# F-A1: Caddy/Portal nach (Neu-)Start wieder in die Netze der laufenden Kundeninstanzen haengen (Fehler hier stoppen das Skript nicht)
"${DC[@]}" exec -T casorix-verwalter python -c "
import netz
r = netz.reconnect_all()
bad = {l: netz.failed(v) for l, v in r.items() if netz.failed(v)}
print('  Instanznetze: ' + str(len(r)) + ' laufende Instanz(en) geprueft' + (', NICHT verbunden: ' + str(bad) if bad else ', Portal und Caddy verbunden'))
" 2>&1 || echo "  (Hinweis: Instanznetze konnten nicht geprueft werden; der Verwalter versucht es innerhalb einer Minute selbst.)"
CODE="$("${DC[@]}" logs casorix-portal 2>&1 | grep 'SETUP CODE' | tail -1 | sed 's/.*: //')"

IPTARGET="${LANIP:-<IP dieses Rechners>}"
echo
echo "=============================== DEINE ZUGANGSDATEN ==============================="
if [ -n "$HOST" ]; then
  echo " Portal (Internet, HTTPS):  https://$HOST"
else
  echo " Portal im Heimnetz:        http://${LANIP:-<IP>}:8800"
  [ -n "$PUBIP" ] && echo " Portal aus dem Internet:   http://$PUBIP:8800   (nur wenn du im Router Port 8800 freigibst)"
fi
echo " Einrichtungscode:          ${CODE:-(Portal ist schon eingerichtet)}"
echo "   -> Im Browser die Adresse oeffnen, der Assistent fragt nach dem Code (Betreiberkonto, Mail, Adresse)."
echo
echo " Router/Modem: diese Freigaben (Weiterleitung auf $IPTARGET) brauchst du:"
if [ -n "$HOST" ]; then
  echo "     Port 80  und  Port 443   ->  $IPTARGET      (Caddy, fuer HTTPS)"
  echo "   DNS-Eintrag beim Namensanbieter:  A   $HOST  ->  ${PUBIP:-<oeffentliche IP>}"
  [ -n "$IDOM" ] && echo "                                      A   *.$IDOM  ->  ${PUBIP:-<oeffentliche IP>}"
  [ -z "$IDOM" ] && echo "     Port 9201, 9202, ...  ->  $IPTARGET   (je Kunden-Instanz Nr. 1, 2, ... mit HTTPS: https://$HOST:9201)"
else
  echo "     Port 8800  ->  $IPTARGET      (Portal)"
  echo "     Port 9101, 9102, ...  ->  $IPTARGET   (je Kunden-Instanz Nr. 1, 2, ...; nur zum Testen)"
fi
echo " Port zu: im Router die Freigabe wieder loeschen."
echo
echo " Wichtige Datei: $(pwd)/.env  (enthaelt den Hauptschluessel. Eine Kopie sicher aufbewahren!)"
echo " Probleme?       bash deploy/cloud/doctor.sh"
echo "==================================================================================="
echo " Hinweis: Ohne HTTPS laufen Passwoerter unverschluesselt. Das ist nur zum Testen gedacht."
