# CHANGES

## Unreleased

### I-1 / I-2: Isolation (branch fix/isolation-i1-i2, base a754e9f + audit tests 4fc62ab)
- I-1: `client_ip()` reads `CF-Connecting-IP` only with `PCL_TRUST_CF=1` (default: ignored, `X-Forwarded-For` from Caddy). Caddy removes the header (`header_up -CF-Connecting-IP` in all three Caddyfiles). New lock per account (10 failures / 10 min over all addresses -> 10 min lock; single-password login: one lock for the instance), in addition to the 5-per-address lock; bounded memory.
- I-2: customer instances no longer get `PCL_MAIL_*` (incl. OAuth) or the shared `PCL_PROXY_KEY` (`PASS_ENV` in `verwalter.py`, `instance_env` in `portal.py`; refresh/plan change drop them from old containers). Mail goes through the narrow portal endpoint `POST /api/instance-mail/<label>` (own token `mail-v1`, only to the owner's address, 30/day, length limits). The instance trusts `X-Forwarded-*` only from the address of the proxy container (`PCL_PROXY_HOST`, set by the manager from `PCL_PROXY_CONTAINER`, resolved by Docker DNS in the instance's own network).
- N-1: `deploy/cloud/Caddyfile.portal` and `Caddyfile.simple` no longer send `X-PCL-Proxy` to instance blocks (a key Caddy sends on every request is visible to the instance); only the portal block keeps it. The instance trusts Caddy by address (`PCL_PROXY_HOST`). Test `test_caddyfiles_*` checks all Caddyfiles.
- Tests: `tests/test_isolation_i1_i2.py` (new), `xfail` marks I-1 and I-2 removed in `tests/test_isolation_audit.py`. README (6 languages) + `docs/cloud-modus.md`. Not tested against real Docker/Caddy/SMTP.

### W0: Worlds shop concept (docs only, waiting for ABI's ok)
- New `docs/welten-shop-konzept.md` (options A/B/C, recommendation "world kit" = data-only world packages, review chain rules -> security AI -> lead -> test instance -> CEO, work packages W1-W8) and `docs/welten-anleitung.md` (simple-language guide for customers and designers). No code, keys or dependencies changed.

### Network per instance (Paket A, branch feature/netz-je-instanz)
- Every customer instance now runs in its own bridge network `hs-net-<label>` (new `netz.py`, helpers in `docker_api.py`). Only the portal and Caddy (fixed container names, `PCL_PORTAL_CONTAINER` / `PCL_PROXY_CONTAINER`) are attached to it; instances cannot see each other.
- `verwalter.py`: create, refresh image and change plan prepare the network and connect portal/proxy; deleting an instance disconnects them and removes the network (a failure there never blocks the deletion).
- `deploy/cloud/docker-compose.yml`: fixed `container_name` for portal and Caddy. `deploy/cloud/refresh-instances.sh` moves existing instances into their own network and shows the network; the old shared network is never deleted automatically.
- Tests: `tests/test_netz_je_instanz.py`, extended `tests/test_verwalter.py`. README (6 languages): new row in "What happens when something is missing".
- Not tested against real Docker/Caddy yet.
- Docs: new `docs/netz-je-instanz.md`; `PCL_RECONNECT_INTERVAL` added to the README table "What happens when something is missing" (6 languages).

### F-A1: evaluate connect_peers, reconnect Caddy/portal after restarts (branch feature/netz-je-instanz)
- `netz.failed(res)`, `netz.proxy_name()`: evaluate the result of `connect_peers`. `verwalter.py` now checks it after create, refresh image and change plan: errors are logged (no credentials) and shown as `network_warnings` in the instance status (`NET_WARN`). A failing PROXY when creating a new instance is a hard error (502 "proxy not connected to instance network", the instance would be unreachable); a failing portal is only a warning.
- New `netz.reconnect_all()` / `verwalter.reconnect_peers()`: attach portal and Caddy again to the networks of all RUNNING managed instances (already connected = ok). Runs at Verwalter start and every `PCL_RECONNECT_INTERVAL` seconds (default 300, 0 = only at start), because Docker does not re-attach a recreated Caddy/portal container to the `hs-net-<label>` networks.
- `deploy/cloud/start.sh` and `deploy/cloud/refresh-instances.sh` call `netz.reconnect_all()` at the end (non-fatal).
- Tests: `tests/test_netz_je_instanz.py` (8 new). Not tested against real Docker/Caddy yet.
