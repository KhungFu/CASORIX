# CHANGES

## Unreleased

### Voice input and read aloud (branch feature/voice-io)
- New `static/voice.js` (no library, no key, no server audio): 🎤 dictation with the browser speech recognition (`SpeechRecognition`/`webkitSpeechRecognition`) next to chat, task, schedule, knowledge and setup fields (`data-voice`), 🔊 read aloud per reply and per result (`speechSynthesis`, plain text only, no HTML), ⚙ voice settings (language de/en/tr/sr/bs/hr or browser language, "read new replies aloud automatically"; saved in localStorage). The microphone starts only after a click; first use asks for consent with a privacy note (Chrome/Edge send the recording to the browser vendor, e.g. Google; the note also says that some browser voices for reading aloud are online voices, so the text being read goes to the browser vendor, while voices installed on the device stay local). Clear messages for missing browser support, blocked microphone, no microphone, no network.
- Instance (`static/index.html`): script tag, `data-voice` fields, TIPS entries and a HELP chapter. Operator pages (`portal.py`): script tag and `data-voice` on the site builder texts.
- Headers: new `Permissions-Policy: microphone=(self), camera=(), geolocation=(), usb=()` on instance and portal. CSP unchanged (the script is served from `self`).
- Tests: `tests/test_voice.py`. Server-side STT/TTS is not part of this package.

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
