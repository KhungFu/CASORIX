#!/usr/bin/env bash
# Installations-Assistent fuer den Hyperstead-Cloud-Server (Linux, Raspberry Pi 64-Bit, VPS, macOS).
# Fragt die Betreiber-Werte ab, schreibt .env im Hauptordner, startet Docker und prueft den Start.
#   bash deploy/cloud/install-cloud.sh
set -e
cd "$(dirname "$0")/../.."
ENVF=".env"
COMPOSE="deploy/cloud/docker-compose.yml"
URL="http://127.0.0.1:8800"

ask() {  # ask "Frage" "Standard" -> Antwort in $REPLY_VAL
  local p="$1" d="$2" a
  if [ -n "$d" ]; then read -r -p "$p [$d]: " a || true; REPLY_VAL="${a:-$d}"; else read -r -p "$p: " a || true; REPLY_VAL="$a"; fi
}
clean() { case "$1" in *$'\n'*|*$'\r'*) echo "Ungueltige Eingabe (Zeilenumbruch)."; exit 1;; esac; }
yes_no() { local a; read -r -p "$1 [j/N]: " a || true; case "$a" in j|J|y|Y|ja|Ja|yes) return 0;; *) return 1;; esac; }

echo "== Hyperstead-Cloud: Installation =="
if ! command -v docker >/dev/null 2>&1; then
  echo "Docker fehlt. Installieren: https://docs.docker.com/engine/install/ (Raspberry Pi/VPS: curl -fsSL https://get.docker.com | sh)"
  exit 1
fi
if ! docker compose version >/dev/null 2>&1; then
  echo "'docker compose' fehlt (Docker Compose Plugin installieren) oder Docker laeuft nicht."
  exit 1
fi

if [ -f "$ENVF" ]; then
  echo "Die Datei $ENVF gibt es schon. Sie bleibt unveraendert."
  if ! grep -q '^PCL_SECRET_KEY=.\{32,\}' "$ENVF"; then
    echo "In $ENVF fehlt PCL_SECRET_KEY (mindestens 32 Zeichen). Bitte eintragen oder die Datei loeschen und das Skript neu starten."
    exit 1
  fi
else
  echo "Ich frage ein paar Werte ab. Alles ausser dem Schluessel ist optional (Eingabetaste = Standard/leer)."
  KEY="$(head -c 48 /dev/urandom | base64 | tr -d '=+/\n' | head -c 48)"
  ask "Zeitzone" "Europe/Berlin"; TZV="$REPLY_VAL"; clean "$TZV"
  ask "Oeffentliche Adresse mit https:// (fuer den Link in der Bestaetigungs-Mail, leer = noch keine)" ""; BASE="$REPLY_VAL"; clean "$BASE"
  PROXY=0
  if yes_no "Steht ein Reverse-Proxy (Caddy) oder ein Tunnel (Cloudflare) davor?"; then PROXY=1; fi
  BIND=""
  if yes_no "Auch von anderen Geraeten im Heimnetz erreichbar machen (zum Testen mit Handy/Laptop; Pi ohne Bildschirm: ja)?"; then BIND="0.0.0.0"; fi
  ask "Einladungscode (leer = jeder darf die leere Instanz einrichten)" ""; CODE="$REPLY_VAL"; clean "$CODE"
  MH=""; MP=587; MU=""; MPW=""; MF=""
  if yes_no "Mailkonto fuer die Bestaetigungs-E-Mail eintragen?"; then
    ask "Mailserver (SMTP)" ""; MH="$REPLY_VAL"; clean "$MH"
    ask "Port" "587"; MP="$REPLY_VAL"; clean "$MP"
    ask "Benutzername" ""; MU="$REPLY_VAL"; clean "$MU"
    read -r -s -p "Passwort (wird nicht angezeigt): " MPW || true; echo; clean "$MPW"
    ask "Absenderadresse" "$MU"; MF="$REPLY_VAL"; clean "$MF"
  else
    echo "Ohne Mailkonto gibt es keine Bestaetigung, dafuer nur 3 Registrierungsversuche je IP und Tag."
  fi
  umask 077
  {
    echo "# Betreiber-Werte dieses Servers. Nie ins Repo. Erzeugt von install-cloud.sh am $(date +%F)."
    echo "PCL_SECRET_KEY=$KEY"
    echo "PCL_TZ=$TZV"
    echo "TRUST_PROXY=$PROXY"
    echo "PCL_BASE_URL=$BASE"
    echo "PCL_SIGNUP_CODE=$CODE"
    echo "PCL_MAIL_HOST=$MH"
    echo "PCL_MAIL_PORT=$MP"
    echo "PCL_MAIL_USER=$MU"
    echo "PCL_MAIL_PASSWORD=$MPW"
    echo "PCL_MAIL_FROM=$MF"
    echo "PCL_TRIAL_DAYS=30"
    echo "PCL_PLAN="
    echo "PCL_PUBLIC_TARGET="
    echo "PCL_PUBLIC_BASE="
    echo "DOCKER_GID=$(stat -c %g /var/run/docker.sock 2>/dev/null || echo 999)"
    echo "PORTAL_BIND=$BIND"
    echo "PCL_INSTANCE_PORT_BASE=$([ -n "$BIND" ] && echo 9100)"
    echo "PORTAL_HOST="
    echo "INSTANCE_DOMAIN="
    echo "ACME_EMAIL="
  } > "$ENVF"
  chmod 600 "$ENVF"
  echo
  echo "WICHTIG: $ENVF enthaelt den Hauptschluessel fuer die API-Keys des Kunden. Bewahre eine Kopie sicher auf"
  echo "(Passwortmanager). Geht er verloren, muss der Kunde seine API-Keys neu eintragen. Alle anderen Daten bleiben."
  echo
fi

echo "== Bauen und starten (beim ersten Mal einige Minuten) =="
docker compose --env-file .env -f "$COMPOSE" up -d --build

echo "== Pruefe den Start =="
ok=0
for i in $(seq 1 60); do
  code="$(curl -s -o /dev/null -w '%{http_code}' "$URL/static/logo/hyperstead-32.png" 2>/dev/null || true)"
  if [ "$code" = "200" ]; then ok=1; break; fi
  sleep 2
done
if [ "$ok" = "1" ]; then
  echo "Hyperstead-Portal laeuft: $URL"
  echo "Naechster Schritt: im Browser oeffnen und den Einrichtungsassistenten durchgehen. Den Einrichtungscode zeigt:"
  echo "  docker compose --env-file .env -f $COMPOSE logs hyperstead-portal | grep 'SETUP CODE'"
  if grep -q '^PORTAL_BIND=.\+' "$ENVF"; then
    for ip in $(hostname -I 2>/dev/null); do echo "Im Heimnetz (andere Geraete): http://$ip:8800"; done
  else
    echo "Nur auf diesem Rechner erreichbar. Fuer das Heimnetz PORTAL_BIND=0.0.0.0 in $ENVF eintragen und das Skript-Kommando 'docker compose --env-file .env -f $COMPOSE up -d' wiederholen."
  fi
  echo "Von aussen (Internet) erreichbar wird es mit Caddy oder Tunnel (siehe PDF-Anleitung, Kapitel 3)."
else
  echo "Hyperstead antwortet noch nicht. Log ansehen:"
  echo "  docker compose --env-file .env -f $COMPOSE logs --tail 40"
  exit 1
fi
