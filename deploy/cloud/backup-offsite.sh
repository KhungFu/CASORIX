#!/usr/bin/env bash
# Copy of all backups OUTSIDE this server (stage 1 package, ABI 2026-12-14).
# The manager saves every customer volume and the portal database each night into the Docker volume hs-backups,
# but that is on the same server. This script sends it encrypted to a second provider (e.g. Hetzner Storage Box) with restic.
#
# Once:
#   sudo apt install restic                           (Oracle/Ubuntu/Debian/Raspberry Pi OS)
#   in .env:  OFFSITE_REPO=sftp:u123456@u123456.your-storagebox.de:casorix
#             (SSH key of root must be allowed on the Storage Box)
#   sudo bash deploy/cloud/backup-offsite.sh --init   -> creates the password file and the encrypted store
#   sudo bash deploy/cloud/backup-offsite.sh --cron   -> runs it every night at 04:30
# Any time:
#   sudo bash deploy/cloud/backup-offsite.sh          -> one copy now
#   sudo bash deploy/cloud/backup-offsite.sh --list   -> shows the stored copies
#   sudo bash deploy/cloud/backup-offsite.sh --check  -> checks that the copies can be read
#
# IMPORTANT: keep the password file (/root/.casorix-offsite-pass) ALSO on paper or in your password manager.
# Without it nobody can read the copies, not even you.
set -eu
cd "$(dirname "$0")/../.."
envv() { grep -E "^$1=" .env 2>/dev/null | tail -n1 | cut -d= -f2- | sed 's/^"//; s/"$//'; }
REPO="${OFFSITE_REPO:-$(envv OFFSITE_REPO)}"
PASSF="${OFFSITE_PASSWORD_FILE:-$(envv OFFSITE_PASSWORD_FILE)}"; PASSF="${PASSF:-/root/.casorix-offsite-pass}"
# before the renaming (2026-12-24) the password file had this name: keep using it, otherwise the old copies could not be read
[ ! -s "$PASSF" ] && [ -s /root/.hyperstead-offsite-pass ] && PASSF=/root/.hyperstead-offsite-pass
KEEP="${OFFSITE_KEEP_DAYS:-$(envv OFFSITE_KEEP_DAYS)}"; KEEP="${KEEP:-14}"
VOL="${PCL_BACKUP_VOLUME:-$(envv PCL_BACKUP_VOLUME)}"; VOL="${VOL:-hs-backups}"

[ "$(id -u)" = "0" ] || { echo "ERROR: run with sudo."; exit 1; }
command -v restic >/dev/null || { echo "ERROR: restic is missing: sudo apt install restic"; exit 1; }
[ -n "$REPO" ] || { echo "ERROR: OFFSITE_REPO is not set in .env (example: sftp:u123456@u123456.your-storagebox.de:casorix)"; exit 1; }
R=(restic -r "$REPO" --password-file "$PASSF")

case "${1:-}" in
  --init)
    if [ ! -s "$PASSF" ]; then
      umask 077; head -c 32 /dev/urandom | base64 > "$PASSF"
      echo "  password file created: $PASSF  -> write it down / store it in your password manager NOW"
    fi
    "${R[@]}" cat config >/dev/null 2>&1 && echo "  [ok] the store already exists" || "${R[@]}" init
    exit 0 ;;
  --cron)
    echo "30 4 * * * root bash $(pwd)/deploy/cloud/backup-offsite.sh >> /var/log/casorix-offsite.log 2>&1" > /etc/cron.d/casorix-offsite
    rm -f /etc/cron.d/hyperstead-offsite  # old name, would run a second copy
    echo "  [ok] every night at 04:30, log: /var/log/casorix-offsite.log"; exit 0 ;;
  --list) "${R[@]}" snapshots; exit 0 ;;
  --check) "${R[@]}" check --read-data-subset=5%; exit 0 ;;
esac

[ -s "$PASSF" ] || { echo "ERROR: no password file, run --init first."; exit 1; }
MP=$(docker volume inspect -f '{{.Mountpoint}}' "$VOL" 2>/dev/null) || { echo "ERROR: Docker volume $VOL not found (no backup made yet?)."; exit 1; }
# Without .env and PCL_SECRET_KEY the saved API keys of the customers cannot be read: the .env goes along (encrypted by restic).
"${R[@]}" backup "$MP" .env --tag casorix --host casorix
"${R[@]}" forget --tag casorix --tag hyperstead --group-by "" --keep-daily "$KEEP" --prune
echo "  [ok] $(date '+%Y-%m-%d %H:%M') copy outside the server done"
