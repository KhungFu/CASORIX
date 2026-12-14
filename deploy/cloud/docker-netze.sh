#!/usr/bin/env bash
# Room for many customer networks (stage 1 package, ABI 2026-12-14).
# Every customer instance has its own Docker network. Out of the box Docker only has addresses for about 31 networks,
# then new customers fail with "could not find an available, non-overlapping IPv4 address pool".
# This script adds two address ranges with small networks (/24) to /etc/docker/daemon.json: room for 512 customer networks.
#
#   sudo bash deploy/cloud/docker-netze.sh --check   -> only shows the current state, changes nothing
#   sudo bash deploy/cloud/docker-netze.sh           -> adds the ranges (keeps a copy of daemon.json), asks before restarting Docker
#
# Existing networks keep their addresses. A Docker restart stops all containers for a few seconds; they start again by themselves.
set -eu
CONF=/etc/docker/daemon.json
BASES="${HS_NET_BASES:-10.201.0.0/16 10.202.0.0/16}"
SIZE="${HS_NET_SIZE:-24}"

nets=$(docker network ls --format '{{.Name}}' 2>/dev/null | grep -c '^hs-net-c' || true)
echo "== Docker networks =="
echo "  customer networks now: $nets"
if [ -f "$CONF" ] && grep -q default-address-pools "$CONF"; then
  echo "  daemon.json already has address pools:"
  python3 -c "import json;[print('   ',p) for p in json.load(open('$CONF')).get('default-address-pools',[])]"
else
  echo "  daemon.json has no own address pools (Docker default: about 31 networks)"
fi
[ "${1:-}" = "--check" ] && exit 0

if [ "$(id -u)" != "0" ]; then echo "ERROR: run with sudo."; exit 1; fi
for b in $BASES; do
  pre=$(echo "$b" | cut -d. -f1-2)
  if ip -4 route 2>/dev/null | grep -q "^$pre\."; then
    echo "ERROR: the range $b is already used on this server (ip route). Choose others: HS_NET_BASES=\"10.211.0.0/16 10.212.0.0/16\" sudo -E bash $0"
    exit 1
  fi
done

mkdir -p /etc/docker
[ -f "$CONF" ] && cp -p "$CONF" "$CONF.bak-$(date +%Y%m%d-%H%M%S)" && echo "  copy saved: $CONF.bak-…"
python3 - "$CONF" "$SIZE" $BASES <<'PY'
import json, os, sys
path, size, bases = sys.argv[1], int(sys.argv[2]), sys.argv[3:]
cfg = json.load(open(path)) if os.path.exists(path) and os.path.getsize(path) else {}
pools = cfg.get("default-address-pools", [])
have = {p.get("base") for p in pools}
for b in bases:
    if b not in have:
        pools.append({"base": b, "size": size})
cfg["default-address-pools"] = pools
tmp = path + ".tmp"
with open(tmp, "w") as f:
    json.dump(cfg, f, indent=2)
os.replace(tmp, path)
print("  written:", path)
PY
if dockerd --help 2>/dev/null | grep -q -- --validate; then
  dockerd --validate --config-file "$CONF" || { echo "ERROR: Docker does not accept the file. The copy is next to it (.bak-…)."; exit 1; }
fi
read -r -p "Restart Docker now? All containers stop for a few seconds and start again. [y/N] " a
case "$a" in
  y|Y|j|J) systemctl restart docker && echo "  [ok] Docker restarted. New customers get networks from: $BASES" ;;
  *) echo "  Not restarted. The change is active after: sudo systemctl restart docker" ;;
esac
