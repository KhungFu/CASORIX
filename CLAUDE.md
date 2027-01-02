# CASORIX – Projektnotizen für die Weiterarbeit

## Name (Wunsch ABI 2026-12-24)
- Das Produkt heißt **CASORIX** (immer Großbuchstaben, früher Hyperstead). Slogan „A world of possibilities“ (nie übersetzen), Beschreibung
  „The operating system for intelligent companies.“. Türkisch: CASORIX'i, CASORIX'te, CASORIX'ten. Logo bleibt das Netz-Hexagon, bis ABI das neue liefert.
- Auch die technischen Namen heißen `casorix` (Wunsch ABI 2026-12-24 „egal ob im Code, Website oder GitHub“): Image, Container `casorix-portal|verwalter|caddy`, Labels, systemd-Dienst,
  Logo- und Skriptdateien, DNS-Beweis `_casorix`/`casorix-verify=`, Stripe-Kennungen, GitHub-Zweige `casorix/`, Release `casorix-files`, Ordner `CASORIX/<Projekt>`.
- Der alte Name bleibt NUR als Übergang, damit nichts kaputtgeht. Nicht entfernen: Schlüssel-Ableitung `hyperstead-portal-v1`/`hyperstead-keys-v1` (sonst sind alle gespeicherten Schlüssel
  unlesbar), Netz `hyperstead-net` (feste Adresse für Guacamole), Volumen `hyperstead-data`, alte Namen als Docker-Alias (`netz.OLD_PORTAL/OLD_PROXY`, compose `aliases`), alte Labels
  (`D.label_of`), `AGENT_OLD`, `RELEASE_OLD`, Route `old_logo`, `window.Hyperstead` neben `window.CASORIX` (Welten der Kunden), Passwortdatei in `backup-offsite.sh`.
  `start.sh` ersetzt die alten Container einmalig. Tests `tests/test_markenname.py`.
- GitHub-Repos seit 2026-12-24: `KhungFu/CASORIX-Cloud` (Abo-Dienst, früher Hyperstead-Cloud) und `KhungFu/CASORIX` (lokale Version, früher hyperstead-neu). Alte Adressen leitet GitHub weiter,
  darum nie ein neues Repo unter den alten Namen anlegen.

Selbst gehosteter Knoten-Editor für ein Team aus KI-Agenten (früher PaperclipLite), läuft auf einem Raspberry Pi 4
(Hostname `dexter`).

## Sprache (Wunsch ABI 2026-11-05)
- ALLES, was CASORIX selbst schreibt, ist Englisch: Oberflaeche (auch title/aria/Platzhalter/confirm), Server- und Werkzeugmeldungen (`ERROR:`/`NOTE:`/`WARNING:`),
  Agenten-Prompts, Firmenvorlagen, Telegram-Texte, Selbsttest, Druck-/Rust-Dateinamen (`print-*.txt`, `README.txt`, `TEST_REPORT.txt`, `source/`, `program/`).
  Was der Besitzer eintraegt, bleibt in seiner Sprache. Deutsch bleiben nur Code-Kommentare, `docs/`, Bezeichner, die Agenten/Daten schon nutzen
  (Werkstatt-Werkzeuge `befehl`/`nachruesten` mit `wozu`/`groesse`, film.json-Schluessel, `wissen/`, Audit-Ereignisse, interne Werte wie `antrag`/`besitzer`).
- Kommunikationssprache: `note_owner_text` (Chat, Auftrag, Rework, neue Post, Telegram) merkt `settings owner_text` und leert `owner_lang`;
  `language_line()` in `build_system` verlangt Antworten/Berichte/Dateien in der Sprache des Besitzers (mit seinen letzten Worten).
- `tr(text)`: feste Meldungen (Telegram `tg_send_now`/`tg_notify` mit `translate=True`, Buttons, Kopf/Fuss in `tg_notify_post`, Systemnotizen im Postkorb)
  uebersetzt die KI von `translator_agent()` (CEO des aktiven Projekts, sonst erster Agent mit echtem Anbieter). `owner_lang()` erkennt die Sprache per KI,
  Cache `_tr_cache`. Ohne KI, bei Englisch oder `PCL_TRANSLATE=0` unveraendert. Tests setzen `PCL_TRANSLATE=0` (conftest), Test `tests/test_sprache.py`.
- Alte deutsche Marker werden weiter erkannt (`REPORT_HEADS`, CEO-JSON `weiterleiten`/`empfehlung`, Telegram /neu /projekt /datei /hilfe, `OK_WORDS`).
- Grafik-Menue „Classic“ ohne Symbole (Wunsch ABI): „Org chart: Tree/Outline/Circle“, „Blueprint“.

## Aufbau
- `app.py`: komplettes Backend (Flask + SQLite, `PCL_WORKERS` Worker-Threads). Abschnitte: Konfiguration/.env, Datenbank,
  LLM-Anbieter (`call_llm`, alle über OpenAI-kompatibles Format), Prompt-Bau, `execute_task`, Worker, Login/Sitzung, REST-API.
- `static/index.html`: komplette Oberfläche in einer Datei (Vanilla JS, SVG-Kanten, Pan/Zoom, Drag & Drop).
- `agent_tools.py`: Werkzeuge der Agenten (Suche, Seiten, Bilder, Dateien), eigenständig, mit SSRF-Schutz (`check_public`, `safe_get`).
- `company_templates.py`: Firmenvorlagen (reine Daten).
- `deploy/` + `install.sh`: systemd-Dienst und Installer. `README.md`: Bedienung, Internetzugriff, Sicherheit.

## Wichtige Regeln im Code
- Rechte der Agenten werden **serverseitig** in `execute_task` geprüft, nie dem Modell vertrauen.
- Shell/CLI sind per Umgebungsvariable global gesperrt (`PCL_ALLOW_SHELL`, `PCL_ALLOW_CLI`).
- Schreibende `/api/`-Aufrufe brauchen den Header `X-PCL: 1` (CSRF), das Frontend sendet ihn in `api()`.
- Ohne Anmeldung (lokal ohne `APP_TOKEN`) laesst `guard` nur Host-Namen dieses Rechners zu (`local_host_header`, DNS-Rebinding). Tests `tests/test_host_pruefung.py`.
- GitHub Actions: `.github/workflows/tests.yml` laeuft bei jedem Pull Request und auf main (pytest wie lokal, nur Leserechte, keine Geheimnisse).
- Keys nur in `.env`, nie ins Repo. Audit-Log ist append-only (nur Insert).
- Anbieter `mock` liefert Testantworten ohne Key und delegiert an Mitarbeiter, praktisch für Tests.

## Unternehmens-Workflow (`execute_task`)
- Modi: `work` (Blatt), `plan` (Chef delegiert), `review` (Chef nach Abschluss aller Kinder: liest Berichte, kann per `review`
  zurückgeben, weiter delegieren oder abschließen). Status `waiting_subtasks`; `finish`/`wake_parent` wecken den Chef.
- Limits: `MAX_REVISIONS` 2 je Kind, `MAX_REVIEW_PASSES` 4 (danach `final_only`), `PCL_MAX_DEPTH` 8. Kein Budget.
- Rechte: delegate, judge, auto_run, write_files, shell, recruit.
- Modus `recruit`: Agent mit Recht `recruit`, ohne Mitarbeiter, oberste Aufgabe → `recruit_team` legt Agenten mit `provider=''` an (Rechte nur aus `RECRUIT_PERMS`, max. `RECRUIT_MAX`). Plan-Modus bricht ab, solange Kinder ohne KI existieren. Teamumbau bei bestehendem Team: in plan/review (nicht `final_only`, nicht geplant) darf ein Agent mit `recruit` `recruit`/`dismiss`/`change` liefern → `change_team` (nur `descendants`, Entlassene per `delete_agent` mit Hochruecken, nicht bei offenen Aufgaben; `change` setzt nur `RECRUIT_PERMS`). `tools_for_role` (Stichwoerter `ROLE_TOOLS`) ergaenzt Rechte anhand Name/Rolle/Anweisung, beim Einstellen und bei geaenderter Rolle. Schranke `recruit` gilt auch dafuer (approval-`data` ist dann ein Dict). Zuweisung über `/api/models/replace` (provider `''`, optional `project_id`), `model_health` meldet sie als `unassigned`.
- Zeitplan: Tabelle `schedules` (`at` = HH:MM | `open` | `close`, `days` Mo=0), Öffnungszeiten in `settings` (`hours:<pid>`). `schedule_tick` (Worker, alle 20 s) startet fällige Zeitpläne (`tasks.schedule_id`, Nachholfenster 6 h, kein Doppelstart) und nimmt bei Arbeitsbeginn liegengebliebene Aufgaben wieder auf (`resume_open_tasks`, `tasks.resumed` ≤ `PCL_MAX_RESUMES`). `gate_all` hält Queue außerhalb der Öffnungszeiten an. API: `/api/projects/<id>/hours|schedules`, `/api/schedules/<id>[/run]`. Zeitzone `PCL_TZ`. Kontrollgang: `schedules.kind='inspect'` → `fire_schedule` hängt `inspection_report(pid)` (Fakten aus tasks/audit/schedules) + `INSPECT_TASK` an die Beschreibung; `/api/projects/<id>/report`. Geplante Aufgaben lösen nie den Modus `recruit` aus. Bearbeiten (Wunsch ABI 2027-01-01): PUT `/api/schedules/<id>` nimmt alle Felder (`_sched_in` prüft für Neu und Bearbeiten), Text bis `SCHED_TEXT_MAX` 6000 = `SCHED_MAX` in index.html, zu lang = 400, nie kürzen; spätere Uhrzeit am selben Tag leert `last_run`. UI ein Formular `form('s'|'e')`. Tests `tests/test_zeitplan_bearbeiten.py`.
- Projektordner: `projects.folder` (Slug des Namens), `proj_dir(pid)` überall statt `WORKSPACE/<id>`; `assign_folder` bei Neuanlage, `migrate_folders` benennt alte Nummernordner um. Löschen eines Projekts lässt den Ordner stehen, ein gleichnamiges neues Projekt übernimmt ihn.
- Veröffentlichen: `site_start/site_stop` starten je Projekt einen `ThreadingHTTPServer` (`PCL_SITE_HOST`, Ports ab `PCL_SITE_PORT_BASE`), liefert `site_root(pid)` = `www/` im Projektordner (existiert er nicht: Rückfall auf den Projektordner ohne `input/`), nie Dotfiles/Symlinks nach außen; Einstellung `site:<pid>`, Start in `start_sites()`. Recht `publish` → Aktion `publish` erzeugt Freigabe (`approvals.kind='publish'`), Klick startet die Seite. API `/api/projects/<id>/site`.

- Ollama (`_call_ollama`/`_ollama_stream`): immer Streaming (OpenAI-SSE), `OLLAMA_TIMEOUT` = Wartezeit ohne neue Daten (1800), `OLLAMA_MAX_TIME`
  = Gesamtzeit (7200, 0 = aus), keine Wiederholung. `call_llm` traegt jede laufende Anfrage in `LLM_LIVE` ein (`live_list`, im Graph als `live`,
  Dashboard `#livebar`). Chat mit echten Modellen laeuft als Hintergrund-Job (`CHAT_JOBS`, `GET /api/agents/<id>/chat/job`), mock antwortet sofort.

## Werkzeuge der Agenten
- `run_with_tools` (app.py): Modell antwortet mit `{"tools":[...]}` → Server führt `agent_tools.run_tool` aus → nächste Runde, max. `MAX_TOOL_STEPS`, danach erzwungene Endantwort. Ältere Ergebnisse werden gekürzt (kleine Kontextfenster).
- Web-Suche (ABI 2027-01-02, Kompass 13 bekam zwei Runden „No results“, in Wahrheit Mensch-Prüfung von DuckDuckGo): `web_search` geht `_search_services` durch (Tavily, Brave mit Schlüssel, dann DuckDuckGo,
  Tavily ohne Schlüssel; mit `SEARXNG_URL` nur eingerichtete Dienste). Ausfall = `SearchFail` -> nächster Dienst, alle aus = `ToolError` mit Gründen, nie „No results“. Tests `tests/test_websuche.py`.
- `copy_files` (Recht `write_files`): kopiert/verschiebt Datei oder Ordner im Projektordner (z. B. `site/`→`www/`), nie nach `input/`/Dotordner, Limits 500 Dateien/100 MB. Das Teamlisting im Prompt (`build_system`) nennt die Rechte jedes Mitarbeiters; `publish` per Agent verlangt `www/index.html`. CLI-Anbieter haben keine eigenen Werkzeuge (Arbeitsordner `workspace/.cli-run/`), Dateien entstehen über die Server-Werkzeuge.
- Programmieren (Recht `code`, Standard aus): `write_code` schreibt Quelltext jeder Sprache (nicht `input/`/Dotdateien, max. 500 KB), `check_code` prüft ohne Ausführung: Python per `compile()`, JSON intern, sonst `CODE_CHECKERS` (node --check, rustc --emit=metadata, javac -proc:none, gcc/g++ -fsyntax-only, gofmt -e, bash -n, ruby -c, php -l, luac -p, tsc, kotlinc, mcs, swiftc) mit minimaler Umgebung (keine Keys) und `PCL_CODE_TIMEOUT`. Fehlt der Compiler, meldet es das. `perl -c`/ghc bewusst nicht (führen Code aus).
- Ausführen (Recht `run_code`, Standard aus, nur mit `bwrap`, `PCL_ALLOW_RUN=0` sperrt): `tools.run_code` startet `RUNNERS` (py/js/sh/rb/php/lua)
  per `_sandbox_cmd` (bubblewrap: `--unshare-all` = kein Netz, nur `/usr` + Teile von `/etc`, Projekt ro unter `/projekt`, Temp-Arbeitsordner
  `/arbeit`, `--clearenv`) mit rlimits (`PCL_RUN_MEM_MB`, CPU, Dateigröße) und `PCL_RUN_TIMEOUT` (killpg). Neue Dateien → `output/run/<zeit>/`.
- Rust komplett (`rust_builder.py`, Werkzeug `rust_project`, Recht `run_code`, sichtbar nur mit `cargo_enabled`): Crate (Ordner mit Cargo.toml) wird
  ohne Dotdateien/`target`/`rust-toolchain*` nach `.rust/<name>/crate` kopiert (copy2 = Zeitstempel bleiben, inkrementell), `cargo fetch` OHNE Sandbox
  (Netz, fuehrt nichts aus, CARGO_HOME `.rust/cargo-home`), dann build/test/run `--release --offline` in bubblewrap (`T._sandbox_cmd` + Toolchain-sysroot ro,
  `/cargo` rw, `CARGO_TARGET_DIR=/arbeit/target`, rlimits `PCL_CARGO_MEM_MB`). Toolchain-Programme direkt aus `rustc --print sysroot` (nicht rustup-Huelle).
  Ohne bwrap (Windows) nur mit `PCL_CARGO_UNSAFE=1` direkt mit Minimal-Umgebung (ABI hat das am 2026-11-02 so gewaehlt). `op=package` nur bei gruenen
  Tests -> `output/<name>.zip` (README.txt, TEST_REPORT.txt, source/, program/). `_lock` = ein Bau gleichzeitig. Projekt-ZIP (`_projekt.zip`) laesst Dotordner aus.
  `/api/info` liefert `rust` = Modus, `allow_run` = run_code ODER rust. Tests `tests/test_rust.py` (echtes cargo), `selftest.py rust`. Auf Pi/Windows ungetestet.
- Linux-PATH: `win_pfade.erweitern` haengt auf Linux `~/.cargo/bin` + `~/.local/bin` an (Dienst/Selbsttest fanden cargo/rustc nicht, ABI 2026-12-20); `selftest.run_ok` liest die Kopfzeile `exit code 0`.
- Echter Browser: `browse_page` (Recht `web`, nur wenn Playwright importierbar und `PCL_BROWSER`≠0): Chromium je Aufruf, `_browser_lock` (1 Instanz),
  `ctx.route` + `route_web_socket` prüfen JEDE Anfrage mit `check_public` (Restrisiko DNS-Rebinding), WebRTC/Downloads/Service Worker aus.
  Screenshot fängt `run_with_tools` ab wie `view_image` (geht in `seen`). `install.sh --browser|--run`, `selftest.py browser|run`.
- Rechte `web`, `images`, `read_files` (Standard an) + `PCL_ALLOW_WEB=0` global. Webinhalte sind Daten, nie Anweisungen.
- Dateien: `/files/<pid>/<token>/<pfad>` (Link-Token per HMAC, ohne Cookie, weil Sandbox-Seiten Bilder nachladen), mit CSP `sandbox`; Ausnahme Video/Ton
  (`MEDIA_TYPES`): ohne Sandbox (Chrome blockt Medien mit Herkunft null per CORS), CSP `default-src 'none'; media-src 'self'`, feste MIME-Typen.
  `?download=1` = Anhang. Dateiansicht: Kasten „🎬 Finished videos“ (output/*.mp4…), ▶️ je Medienzeile, ⬇ je Datei. Test `tests/test_medien_abspielen.py`.
- Medien-Werkzeuge (`video_edit` per ffmpeg-Argumentlisten ohne Shell, `speak`, `make_document`, `download_file`, PDF/DOCX/EPUB lesen) liegen ebenfalls in `agent_tools.py`, Recht `media`. Pfade immer per `_inside` auf den Projektordner begrenzt, Temp-Ordner `.tmp-*` sind versteckt.
- `site_macro` (Recht `media`, nur sichtbar mit `PCL_MACROS=1`, Playwright und einem Skript `macros/<site>.py`, Vorlagen `vorlage_*` zaehlen nicht):
  startet das vom Besitzer aufgenommene Playwright-Skript als Subprozess mit minimaler Umgebung (keine Keys), `PCL_PROMPT`, `PCL_OUTPUT`
  (Temp-Ordner `output/.tmp-macro-*`), `PCL_STORAGE` (`macros/<site>.json`, Cookies, gitignored). Groesste Dateien -> `output/`. `_macro_lock`
  (eine Instanz), `PCL_MACRO_TIMEOUT` (3600). Fuer MagicLight/Google Flow (keine API). Agenten waehlen nur Name + Text. Doku `macros/README.md`.
- `video_generate` (Recht `media`, nur sichtbar mit `VIDEO_PROVIDER`): Anbieter in `video_providers.py` (`VIDEO` = Keys + Standardmodelle,
  `GEN` = je Anbieter `gen_*` -> (bytes, url, download_headers, fortsetzen_id)). `VIDEO_PROVIDER` ist eine Liste, der erste ist Standard, `call.provider`
  waehlt nur aus der Liste. Modelle `<ANBIETER>_VIDEO_MODEL` / `<ANBIETER>_I2V_MODEL`, altes `VIDEO_MODEL` gilt fuer den ersten. Gemini: Standardmodell
  `gemini-omni-1.1-flash` (Interactions-API, `continue_id` = `previous_interaction_id`), `veo-*` per `:predictLongRunning`, Code weiter in agent_tools
  (`_omni_video`/`_veo_video`). openai = Sora `/videos` (Startbild per `_fit_image` auf Videogroesse, `continue_id` = Remix), openrouter `/api/v1/videos`
  (`frame_images`), runway (`X-Runway-Version`), luma (Startbild nur https), kling (JWT HS256 aus Access/Secret Key, `kling_token`), minimax
  (query + files/retrieve), wan (DashScope async), seedance (BytePlus, Parameter als `--ratio/--duration` im Text), higgsfield (`Key id:secret`,
  Startbild ueber `files/generate-upload-url`, `Idempotency-Key`, Status `nsfw`), fal (Queue, `fal_run`, Std. `minimax/h3-max/text-to-video` = 0,03 $/s,
  Modellname ohne `/` faellt auf den Standard zurueck), replicate. `save_url` laedt nur https,
  prueft jeden Host per `check_public` und schickt Zugangsdaten nur an den ersten Host. `<ANBIETER>_VIDEO_PARAMS`/`VIDEO_PARAMS` = Zusatzfelder.
  `video_ai` (`VIDEO_AI=fal`: upscale/lipsync/sound, Dateien als data-URL max. 50 MB), `sound_generate` (`AUDIO_PROVIDER` elevenlabs|fal),
  `speak` mit `TTS_ENGINE=elevenlabs|openai` (`cloud_tts`). `engine` je Aufruf bzw. je Filmfigur (`stimme.engine`, `tts_engine`) waehlt
  ElevenLabs nur bei Bedarf; `describe` zeigt den Agenten `TTS_PREMIUM_HINT` nur mit `ELEVENLABS_API_KEY`. Cloud-Fehler -> lokale Stimme mit
  `HINWEIS:` (ausser `TTS_FALLBACK=0`), im Film Hash `ersatz` = beim naechsten `voices` neu. `speak` mit `list_voices` -> `VP.elevenlabs_voices`.
  Tests `tests/test_elevenlabs.py`. Doku `docs/videodienste.md`. Alles nur gegen Mocks getestet (`tests/test_video_providers.py`).
- `image_generate` (Recht `images` ODER `media`): `IMAGE_PROVIDER` pollinations (Std.; ohne Key alter Gratis-Endpunkt `image.pollinations.ai` ohne Referenzen, mit `POLLINATIONS_API_KEY`
  `gen.pollinations.ai/v1/images/generations`, `image` als LISTE von data-URLs, Std.-Modell `POLLINATIONS_MODEL` = `black-forest-labs/flux.2-klein-4b`; seit 2026-07 kein laufendes Gratis-Guthaben mehr) | openai (`/images/edits` mit `image[]` bei `refs`) |
  gemini (`generateContent`, Text + `inline_data`, `imageConfig.aspectRatio`/`IMAGE_SIZE`, Std.-Modell `GEMINI_IMAGE_MODEL` = `gemini-2.5-flash-image`; Modellnamen per `_model_env` bereinigt, leer = Standard) | openrouter (`/api/v1/images`, `input_references` als data-URL, Std. `google/gemini-2.5-flash-image`). `IMAGE_FALLBACK` (Std. aus, Liste in Reihenfolge, `image_fallbacks`/`_image_fallback`): `sdcpp` = eigener Bildrechner mit refs, `pollinations` = Ersatzbild ohne refs (mit Pollinations-Key mit refs); Hauptanbieter wird uebersprungen, Hinweis im Ergebnis, scheitert alles: Fehler mit allen Ursachen. `voraussetzungen.bildrechner_relevant` gilt auch fuer `IMAGE_FALLBACK=sdcpp`. `IMAGE_STYLE` wird jedem Prompt vorangestellt. sdcpp = eigener Rechner mit stable-diffusion.cpp `sd-server` (`SDCPP_URL`, `POST /sdapi/v1/txt2img`, refs als `extra_images`, `_sdcpp_size` laengste Seite `SDCPP_SIZE`, `_sdcpp_lock` = ein Bild gleichzeitig, Zeitlimit `SDCPP_TIMEOUT` 1800 s; Anleitung `docs/laptop-bildrechner.md`, Einrichtung `deploy/windows/bildrechner-einrichten.ps1`: GitHub-Release `*-bin-win-cpu-x64.zip` + 3 Modelle per curl.exe mit `.part`, UTF-8 mit BOM und CRLF wegen PowerShell 5.1; `.bat` bleibt ASCII, cmd.exe kann kein UTF-8). nvidia = `ai.api.nvidia.com/v1/genai/<IMAGE_MODEL>` (Std. flux.1-schnell nur 1024², kontext-dev mit 1 `image` als data-URL) | cloudflare = `accounts/<CF_ACCOUNT_ID>/ai/run/<IMAGE_MODEL>`, FLUX.2 per Multipart mit `input_image_N` (unter 512 px per `_small_ref`), sonst JSON | hf = `router.huggingface.co/<HF_IMAGE_PROVIDER>/models/<IMAGE_MODEL>`, Antwort Bilddatei. `_b64_image` holt Bilder aus artifacts/result/data. `refs` max. 4,
  `format` quadrat/hoch/quer, `path` nur in assets/output/karten (ueberschreibt). Eingabefehler vor dem API-Aufruf. Nur mit Mocks getestet.
- Anbieter: `PROVIDERS` mit `kind` (openai/anthropic) und `models_url` (None + `models` = feste Liste, z. B. perplexity/cloudflare; `needs_env` = zusaetzliche Pflicht-Variable wie `CF_ACCOUNT_ID`; Together liefert die Modellliste als reines Array). Neben den grossen: mistral, nvidia, together, perplexity, huggingface (`HF_TOKEN`), cloudflare. `:free`-Modelle kosten in `est_cost` 0; `list_models` (Cache 10 min), `/api/providers/<id>/models`, `/api/providers/test`.
- Hermes-Anbieter (Wunsch ABI 2026-12-12): Cloud bietet nur Online-APIs, die auch Hermes Agent (NousResearch/hermes-agent, `hermes_cli/auth.py`
  + `plugins/model-providers`) fuehrt. `_oa()` baut Eintraege (xai, zai, kimi, minimax = kind anthropic, router/meta = kind `responses` ->
  `_post_responses`, `key_alt` = weitere Schluesselnamen wie bei Hermes, z. B. DASHSCOPE_API_KEY fuer qwen). `CLOUD_EXCLUDED` (ollama, CLI-Abos, cli,
  cloudflare-Chat) + `provider_offered()`: nicht in `/api/providers`, nicht zuweisbar, `_call_llm` bricht mit Hinweis ab, `model_health` meldet sie
  zum Umstellen. MiniMax: Chat-Modellliste live per `models_url` + `models_auth="bearer"` (feste `models` nur Ersatz, `not_chat` sortiert Video/Musik aus); fest bleiben nur perplexity (`/v1/models` fuehrt nur Agent-API-Modelle), cloudflare-Chat, tencent_tokenplan. Tests `tests/test_hermes_anbieter.py`.
- Cloud-Plattformen wie Hermes (Wunsch ABI 2026-12-13, Quelle hermes-agent 84f9ea8): `cloud_plattformen.py` (CP) ohne boto3/google-auth. `bedrock` (kind
  `bedrock`, Converse-API, `AWS_BEARER_TOKEN_BEDROCK` oder SigV4 aus `AWS_ACCESS_KEY_ID`/`AWS_SECRET_ACCESS_KEY`, `sigv4_headers` gegen botocore geprueft,
  `provider_keys` -> "sigv4"), `vertex` (`auth` vertex: Dienstkonto-JSON `VERTEX_SERVICE_ACCOUNT_KEY`, JWT RS256 an feste `GOOGLE_TOKEN_URL`, nie token_uri
  der Datei, Token-Cache, 401 = neu holen, `VERTEX_CREDENTIALS_PATH` nur lokal), `azure` (`auth` azure: `AZURE_FOUNDRY_RESOURCE` + `_API_STYLE` im 🔑-Fenster,
  `AZURE_FOUNDRY_BASE_URL` nur .env, nur https auf `AZURE_HOST_SUFFIXES`, Cloud zusaetzlich `check_public`, ohne Redirects, Kopfzeilen api-key + Bearer).
  `_platform_cfg` baut je Aufruf die echte Adresse. Dazu alibaba_cn, commandcode_anthropic (`auth` bearer, `models_prefix`). `CLOUD_PLAN_ONLY_TOOLS` (alibaba_coding,
  tencent_tokenplan, opencode_go) stehen in `CLOUD_EXCLUDED`: Bedingungen erlauben die Plaene nur in Programmierwerkzeugen (ABI 2026-12-13: keine
  Abmahnung riskieren), Alibaba Token Plan/Coding Plan China darum gar nicht gebaut. StepFun Step Plan und CommandCode-API erlauben laut Doku jeden Client. Nicht gebaut: OAuth-Abos (Nous/Codex/xAI/MiniMax/Anthropic/Google AI Ultra/Ollama Cloud; offen laut ABI bis Pruefung der
  Anbieterbedingungen), Qwen OAuth (eingestellt), Copilot (nur Labs-Plugin), Entra-ID fuer Azure. Tests `tests/test_cloud_plattformen.py`, nur Mocks.
- Claude-CLI in der Cloud VORLAEUFIG zum Testen (Wunsch ABI 2026-12-12, am 2026-12-13 bestaetigt, spaeter nur auf ABIs Zeichen wieder entfernen; Label „temporary test“): angeboten, laeuft nur
  mit `PCL_CLOUD_CLI=1` (setzt `PCL_ALLOW_CLI=1` nach `CLOUD_LOCKED`), immer feste Startzeile (`PCL_CLI_*` ignoriert). Codex-CLI seit 2026-12-13 in
  `CLOUD_EXCLUDED` (Wunsch ABI: nur Claude zum Testen), nicht mehr im Image. Image mit Build-Arg `HS_AI_CLI=1`, Verwalter reicht `PCL_CLOUD_CLI` an Instanzen weiter, Claude-Token per KS
  `CLAUDE_CODE_OAUTH_TOKEN` (Gruppe „AI subscriptions (test)“).
- Higgsfield-Modelle je Firma (Wunsch ABI 2026-12-24, Karte „Bild und Video, je Firma wählbar“): `higgsfield_modelle.py` (HF, reine Daten: `IMAGE`/`VIDEO` mit Feldern je Endpunkt aus der
  Higgsfield-Doku, `clean`/`load`/`pick`/`prompt_block`/`body`). `settings higgsfield:<pid>`, `media_cfg(pid)` geht als `media` in `tools.available/describe/run_tool`; angehakt = NUR diese Modelle,
  `IMAGE_PROVIDER`/`VIDEO_PROVIDER` gelten dort nicht. Viele Modelle lehnen unbekannte Felder ab: Anfragen nur ueber `HF.body`. API `GET/PUT /api/projects/<id>/media_models` (nur Besitzer), UI
  `showMediaModels` (`#btnMedia`). Neue Modelle: Zeile in `IMAGE`/`VIDEO` mit den Feldern der Modellseite. Tests `tests/test_higgsfield_modelle.py`, nie mit echtem Schluessel geprueft.
- Weitere Bildanbieter (Wunsch ABI 2026-12-12): `IMAGE_MORE` (Schluessel + Standardmodell) / `IMAGE_MORE_GEN` in agent_tools: xai, together, deepinfra,
  fireworks, recraft, seedream, minimax, bfl (Abfrage nur *.bfl.ai), ideogram, stability, runway, luma, dashscope, fal (`fal_run(prefer=)`), replicate
  (Abfrage nur api.replicate.com). Ohne Referenzbilder -> `_no_refs` vor dem Aufruf. Video zusaetzlich xai, vidu, pixverse (ohne Startbild), ltx. seedance Std. Seedance 2.0 (`dreamina-seedance-2-0-260128`, JSON-Felder ratio/duration/generate_audio, Startbild `role first_frame`), 1.x-Modelle weiter mit --Schaltern im Text.
  Nur gegen Mocks getestet (`tests/test_bild_video_mehr.py`).
- Modellauswahl (Wunsch ABI 2026-12-12): `medien_modelle.py` (MM) `models(kind, prov)` = Live-Liste beim Anbieter (`LIVE`, nur https, ohne Redirects,
  `MAX_BYTES`, `NAME_RE`, Cache 600 s je Schluessel-Hash) + `KNOWN` (erstes = Standard). Route `GET /api/media/models`. KS `MODELS` = `<P>_IMAGE_MODEL`
  (pollinations: `POLLINATIONS_MODEL`), `<P>_VIDEO_MODEL`, `<P>_I2V_MODEL`; UI `keyModelRows` im 🔑-Fenster. `agent_tools._img_model` = Anbieter-Modell vor
  `IMAGE_MODEL`. Tests `tests/test_medien_modelle.py`. Ab 2026-12-13 auch Runway/BFL (oeffentliche OpenAPI, `_spec_models`), Cloudflare, HF, Fireworks,
  DashScope, MiniMax live; `NO_LIST` = ohne Liste -> `KNOWN` + Betreiber-Datei `PCL_MEDIA_MODELS_FILE`. `NAME_RE`/`MODEL_RE` erlauben `@` vorn (`@cf/...`).
- Chat: Tabelle `chats`, `/api/agents/<id>/chat` (+`/order`). Uploads: `/api/projects/<id>/upload` → `input/` über `save_input`
  (Name bereinigt, nie überschreiben, `renamed` in der Antwort). Chat-POST nimmt `files` (nur Pfade in `input/`, dazu automatisch Dateien aus `input/`, deren Name in der Nachricht steht), stellt `files_note` vor die Nachricht
  und hängt den INHALT an (`chat_attachment_block`: Text/PDF/DOCX über `tools.read_file`, Bilder als Bild über `call_llm(..., images=)`:
  API als image_url/image-Block, `claude_cli` per `--input-format stream-json`, `codex_cli` per `-i`; lehnt das Modell Bilder ab, Text-Retry mit Hinweis).
  `chats.files` merkt die Anhänge, ältere Nachrichten bekommen den Text gekürzt. `chat_system` listet die Dateien in `input/`.
- Bilder in Aufgaben: Werkzeug `view_image` (Recht `read_files`, Bilder und Seiten gescannter PDFs über `tools.pdf_page_images`:
  pdftoppm, sonst eingebettete Scanbilder per pypdf). `run_with_tools` fängt es ab und schickt alle Bilder des Laufs (`seen`, max.
  `PCL_RUN_MAX_IMAGES`) in jeder Runde mit; `task_images` hängt im Auftrag genannte Bilder/Scans aus `input/` gleich an. `call_llm_img` = mit Text-Rückfall.
  `read_file` liest PDFs bis `PCL_MAX_READ_MB` (200). UI: Ergebnisse mit 📋 Kopieren (`resHtml`/`copyText`, Fallback ohne HTTPS),
  `loadTasks` zeichnet nur bei Änderungen neu und nie während einer Markierung.
- Selbstkontrolle: `run_with_tools` rendert neue PDFs aus `made` (`tools.pdf_overview` = alle Seiten auf einem Bild + Seite 1) und erzwingt eine
  Runde „SELBSTKONTROLLE“ (`PCL_SELF_CHECKS`, Standard 1). `build_system` hat den Absatz ARBEITSWEISE (max. 2 Rückfragen, sonst ANNAHME, nachrechnen).
- Dateien in Aufgaben: Werkzeug `write_file` (Recht `write_files`, intern `write_code`, nicht `input/`/Dotpfade) schreibt SOFORT im Werkzeug-Schritt,
  damit `make_document` im selben Lauf daraus bauen kann (die Aktion `write_file` im End-JSON greift erst nach dem Lauf). `make_document` gibt es mit
  `media` ODER `write_files`. Teamlisting zeigt auch die Rechte des Teams darunter (`descendants`). Keine Hinweise mehr „CLI liefert nur Text“:
  CLI-Agenten erzeugen Dateien genauso über die Server-Werkzeuge (der Hinweis hatte Chefs zum Blockieren gebracht).
- `make_document` mit `html` (Pfad oder HTML-Text → `work/<name>.html`): WeasyPrint (optional, `install.sh` installiert es, braucht libpango),
  eigener URL-Fetcher erlaubt nur `data:` und Dateien im Projektordner ohne Dotpfade (kein Netz, kein SSRF). Chromium-Rückfall bewusst nicht.
- Eigene Verbindungen der Herkunfts-KI (`ai_links.py`, Doku `docs/ki-verbindungen.md`): `tokens/claude-mcp.json` (`PCL_CLAUDE_MCP`) -> `--mcp-config`
  + `--allowedTools mcp__<name>`; `PCL_CLAUDE_CONNECTORS=Canva` (claude.ai-Abo) entfernt `--strict-mcp-config` und erlaubt `mcp__claude_ai_<Name>`
  (abweichender Name aus der init-Zeile -> `LEARNED`). Mit Verbindungen laeuft claude immer per stream-json (`_run_claude_stream`), Status aus der
  init-Zeile (`parse_init`/`record`, `STATE`), Fehler -> `_links_report` (Audit `ai_link_failed`, Telegram je Verbindung alle 6 h). `prompt_block` in
  `build_system`/`chat_system`. Codex: nur Namen aus `~/.codex/config.toml`. API `/api/ai_links`(+`/check`), `selftest.py links`. Chat: `auto_image`
  haengt das neueste Bild aus `input/` an, wenn `IMG_WORDS` passt und kein Bild dabei ist. Tests `tests/test_ki_verbindungen.py`.
- Anmeldung fuer Konnektoren (Pi 2026-12-20): Langzeit-Token (setup-token, nur `user:inference`) laedt keine claude.ai-Konnektoren und hat Vorrang vor
  `~/.claude`. `AL.use_login` (`PCL_CLAUDE_AUTH` auto|token|login, `has_login` = `.credentials.json` in `CLAUDE_CONFIG_DIR`/`~/.claude`): auto = mit Konnektoren
  + Anmeldung kein Token; Anmeldefehler -> einmal mit Token (Audit `claude_login_fallback`), `AL.AUTH` fuer `selftest.py links` („Claude sign-in“).
  Piper: `agent_tools._piper_info` (exe, model, Grund), `PIPER_MODEL` mit ~/Anfuehrungszeichen/relativ, fehlt die Datei -> `models/piper/`. Tests `tests/test_claude_login_konnektoren.py`.
- Canva-Bilder (Wunsch ABI 2026-11-05, nur mit Referenzbild): Server kommt nicht an Canva, der Claude-CLI-Agent ruft Canva nativ auf. `canva_upload`
  (Recht `images`, nur mit Konnektor Canva) POSTet ein Projektbild roh an den Upload-Link (nur https `CANVA_UPLOAD_HOSTS` + `PCL_CANVA_UPLOAD_HOSTS`).
  `IMAGE_PROVIDER=canva` -> `image_generate` wirft `CANVA_HOWTO`; scheitert ein anderer Anbieter, haengt der Fehler den Weg an, und mit Referenzbildern
  gibt es dann kein Pollinations-Ersatzbild ohne Referenz. `image_save` kann `path`. Prompt-Absatz `_canva_block` in ai_links. Tests `tests/test_canva.py`.
- Canva fuer alle Agenten (Wunsch ABI 2026-12-20): `canva_bruecke.py`, `RUN` = `_canva_run` (app.py, Claude-CLI haiku mit fester `--allowedTools`-Liste, nie in
  der Cloud). Mit `IMAGE_PROVIDER=canva` + `PCL_CANVA_DESIGN` (Arbeitsdesign, Seiten quadratisch/hoch/quer) laeuft `_gen_canva`: generate-image -> Hintergrund der Seite
  setzen -> commit -> export-design -> Server laedt die Datei (Canva gibt sonst nur 200 px). IDs/Links nur aus den Werkzeug-Antworten (`parse`), Export zaehlt nur
  nach Einsetzen + commit. `CanvaQuota` (`QUOTA_RE`) -> `IMAGE_FALLBACK` (neu: openrouter) + 1 h Pause, andere Fehler ohne bezahlten Ersatz. Werkzeug `canva`
  (Recht `images`, `ASK_TOOLS` ohne Aendern/Teilen). Ohne Arbeitsdesign gilt der alte Weg. Echtes leeres Kontingent ungetestet. Tests `tests/test_canva_bruecke.py`.
  `CODEX_TOOLS_NOTE` (app.py) am Prompt-Ende fuer `codex_cli`: Codex suchte die Server-Werkzeuge sonst unter seinen eigenen. Mit Gemini und Codex echt geprueft.
- Werkzeuge mit jedem Modell (Wunsch ABI 2026-12-20): `tool_request(text, allowed)` in `run_with_tools` versteht neben `{"tools":[...]}` auch name/arguments, `<tool_call>`,
  `tool_calls` (auch nativ aus `_parse_reply`), einzelne Aufrufe und Text/`<think>` drumherum, nur erlaubte Namen; `{"result"...}` hat Vorrang. `NO_TOOL_RE` (en/de/tr):
  behauptet das Modell vor dem ersten Aufruf, kein Werkzeug zu haben, erinnert der Server genau einmal (Audit `tool`). `VIDEO_AI=auto` (`video_ai_mode`): ohne `FAL_KEY`
  `_video_ai_local` (ffmpeg/sound_generate, kein lipsync). `makro_aufnehmen.py` = codegen in zwei Fenstern (Anmeldung, Klickweg mit `CASORIX`) -> `umbauen` -> `macros/<name>.py`.
  `IMAGE_PROVIDER=canva` ist auch im 🔑-Fenster waehlbar (nur lokal). Tests `tests/test_werkzeuge_alle_modelle.py`.
- Claudes XML-Form (ABI 2027-01-02, der rohe Aufruf kam als Ergebnis in der Post an): `tool_request` liest auch `<invoke name=…><parameter …>` (`_xml_calls`). Steht XML vor dem JSON, zählt NUR das XML (daneben standen
  Platzhalter, die die Datei überschrieben hätten), nach selbst erfundenen `<function_results>` zählt nichts mehr. Abgeschnittener Aufruf -> einmal `SERVER NOTE`. `CLAUDE_TOOLS_NOTE` am Prompt-Ende für `claude_cli`.
  Tests `tests/test_claude_werkzeugform.py`.
- `claude_cli`: läuft mit `--strict-mcp-config` (keine Konnektoren wie Gmail/Drive aus dem Abo) und bekommt die System-Nachricht als
  `--system-prompt` statt des Claude-Code-Prompts. Ohne beides hielt sich das Modell für werkzeuglos und ignorierte die JSON-Werkzeuge.
  Kann ein Modell keine Bilder, sagt `call_llm_img` ihm das (Bericht nennt Agent/Modell). Angeworbene Mitarbeiter haben immer `read_files`.
  Telegram: Datei-Nachrichten (`tg_file_of`) → `tg_save_file` → Bildunterschrift = Auftrag/Überarbeitung, ohne Text in `_tg_pending` für den nächsten Auftrag, Alben über `_tg_groups`/`tg_flush_groups`.
- Oberfläche responsive: unter 820 px Menü ☰ (`#app.side-open`), Panel als Vollbild, Canvas per Pointer-Events (Touch, zwei Finger = Zoom).
- Installer: `install.sh --system` (Medien/OCR per apt), `--code` (Compiler aus `CODE_PKGS`), `--all` (alles inkl. Piper + Dienst). `selftest.py code` prüft alle Sprachen, `selftest.py film` Blender.
- OCR: `ocr_pdf`/`ocr_image` (tesseract + pdftoppm) als Rückfall in `_doc_text`/`read_file`. Piper: `_piper()` sucht im venv und in `models/piper/`. `selftest.py` prüft auf dem Pi alle externen Dienste (Suche, Bilder, LLMs, Telegram, Medien, OCR). Ollama-Zeitlimit `OLLAMA_TIMEOUT`.
- `call_llm`: bei 429/5xx oder leerer Antwort (`EmptyReply` aus `_parse_reply`, z. B. Gemini ohne `content` bei Filter) erst alle Keys, dann `PCL_LLM_RETRIES` (3) weitere Runden mit Pause `PCL_LLM_RETRY_WAIT` (8 s, verdoppelt, Retry-After beachtet). Abgeschnittene leere Antworten (`length`) werden nicht wiederholt.
- Gruppen-Umstellung: Menü „🔀 KI für Gruppe“, `GET /api/agents/all`, `POST /api/models/assign` (`agent_ids`, `provider`, `model`).
- Standardmodelle: `default_model(pid)` nimmt `PROVIDERS[pid]['model']`, ersetzt es aber, wenn die Live-Liste es nicht mehr führt (`_MODEL_PREF`). OpenRouter-Bezahlmodelle bekommen ohne `PCL_MAX_OUTPUT` `max_tokens=8192` (sonst 402 bei wenig Guthaben). Windows: Schriften aus `%WINDIR%\Fonts`, `selftest.py` gibt Windows-Hinweise (`fix()`). README-Abschnitt „Betrieb“ = Bedienanleitung je System.
- Modell-Überwachung: `model_health` (Agenten-Modell nicht mehr in der Live-Liste oder Aufruf mit 404/„model not found“ → `_bad_models`), Worker prüft alle `PCL_MODEL_CHECK_HOURS` (6) und meldet Änderungen einmalig (Audit + Telegram, Marker `settings.model_alert_sig`). UI: Menü „⚠ Modelle“, `GET /api/model_health`, `POST /api/models/replace` (Sammel-Umstellung).
- Nur gegen simulierte Antworten getestet, in der Entwicklungsumgebung gab es kein Internet: echte Suche/Bildanbieter zuerst auf dem Pi prüfen.

## Filmstudio (Werkzeug `film`, Recht `media`)
- `film_studio.py`: Drehbuch `film/film.json` (deutsche Schluessel: figuren/szenen/aktionen/dialog/kamera), `normalize` prueft und sammelt ALLE Fehler.
  Ops: save (prueft vor dem Schreiben), check, voices (`film/ton/`, Cache per Hash in `index.json`), preview (`film/vorschau/<id>.png`, app.run_with_tools haengt
  es wie view_image an), render (`film/clips/<id>.mp4`, Hash in `clips/index.json`, unveraenderte Szenen uebersprungen, `PCL_FILM_BUDGET`), assemble (`output/<name>.mp4` + `.srt`).
- Die ganze Zeitlogik (Gehen, Springen, Winken, Blick, Kamera, Mund aus Lautstaerke per ffmpeg-Rohdaten, Blinzeln) rechnet `entity_frames`/`camera_frames`
  in Python; `blender/pcl_film.py` baut nur die Szene und setzt je Bild die Werte (Bild fuer Bild rendern, fertige PNGs in `film/.frames/` werden
  bei Abbruch weiterverwendet). Bei Aenderungen am Blender-Skript `SCRIPT_VERSION` erhoehen.
- Blender-Aufruf: `-b --factory-startup --disable-autoexec -noaudio --python-exit-code 3`, Umgebung ohne KEY/TOKEN/SECRET/PASSWORD, `T._heavy_lock`
  (gleiche Sperre wie sdcpp). `blender_exe`: `BLENDER_PATH`, PATH, Windows-Standardordner (neueste Version). Erfolg nur mit `PCL_FERTIG` in der Ausgabe.
- Geraeusche je Szene (Wunsch ABI 2026-11-06): `geraeusche` [{datei, zeit, zeile, lautstaerke, schleife, dauer}], `sound_times` (zeile = Start der
  Dialogzeile + zeit, fehlende Zeile -> weg), `scene_audio` mischt sie (adelay, -stream_loop, atrim), Dateien im `_scene_hash`. MAX_GERAEUSCHE 40.
  `atmo`/`atmo_lautstaerke` je Szene (Schleife ueber die ganze Szene). Ducking: `ducken` (Drehbuch, Std. an, in jede Szene kopiert) ->
  Musik+Atmo per `DUCK` (sidechaincompress, Schluessel = Sprachmix) in `scene_audio` und Filmmusik in `op_assemble` (Schluessel = Filmton).
  `sound_notes` (in `op_check`) meldet Szenen ohne Ton, damit das Studio selbst entscheidet. Tests in `tests/test_film.py`.
- Bildfiguren drehen sich nie (werden gespiegelt), Hintergrundbild haengt an der Kamera. `speak` hat `voice/pitch/rate/target`.
- Getestet mit Blender 5.2 als pip-Paket `bpy` (Huellskript als BLENDER_PATH, `PCL_TEST_BLENDER`), eevee/workbench/cycles rendern; echtes Windows-Blender ungetestet.

## Gedaechtnis, Firmenwissen, parallele Worker
- `agents.memory`: Agent liefert optional `remember` (max. `REMEMBER_MAX`), `save_memory` haengt datiert an, dedupliziert, kuerzt auf `PCL_MEMORY_CHARS`.
  `memory_block` + `knowledge_block` (Ordner `wissen/`, `.md/.txt` in den Prompt bis `PCL_KNOWLEDGE_CHARS`, Rest als Liste) stehen in `build_system` und `chat_system`.
  API `/api/projects/<id>/knowledge` (GET/PUT `wissen/firmenwissen.md`), Upload mit `?dir=wissen`. Agent-PUT nimmt `memory`.
- Skills (Wunsch ABI 2026-12-23, mehrere .md auf einmal ablegen; das Wort „Skills“ hat ABI selbst gewaehlt): `faehigkeiten.py` (FK, reine Hilfen: `parse`/`to_md` mit Kopf
  name/description, andere Kopfzeilen bleiben in `extra`, unsichtbare Zeichen raus, ZIP nur im Speicher: Ordner mit SKILL.md, sonst alle .md). Tabellen `skills` (`everyone`, `enabled`) +
  `skill_agents`, bewusst NICHT im Projektordner: nur der Besitzer aendert sie. `skills_block` in `build_system`/`chat_system`: bis `PCL_SKILLS_CHARS` direkt, laengere per Werkzeug
  `read_skill` (haengt den Text an die System-Nachricht, weil Werkzeugergebnisse gekuerzt werden), im Chat durch Nennen des Namens. Chefs sehen die Skills ihrer Leute im Teamlisting.
  API `/api/projects/<id>/skills[/import|/export]`, `/api/skills/<id>[/export]`; Import mit `agent_id` = nur dieser Agent, gleicher Name -> `conflicts`, erst mit `replace=1` ersetzt.
  UI `showSkills`/`editSkill`, Ablageflaeche `skillDrop`/`skillWire` (Fenster und Agenten-Panel). Begleitdateien aus ZIPs werden nicht uebernommen. Tests `tests/test_skills.py`.
- Worker: `start_worker` startet `WORKERS` Threads; `claim_next` setzt unter `_claim_lock` atomar `queued`->`running` (nie zwei Aufgaben je Agent,
  max. eine Ollama-Aufgabe). Nur Worker 0 macht `schedule_tick`/Modellpruefung. `wake_parent` weckt per bedingtem UPDATE genau einmal.
  `run_claimed` setzt bei Ausnahme `failed` statt `running` haengen zu lassen.

## Uebergabe und automatisches Weitermachen (Wunsch ABI 2026-11-06)
- `handover.py`: je oberstem Auftrag `handover/assignment-<id>.md` im Projektordner (Kopf: Auftrag + Arbeitsort = Projektordner, Git-Repos bis Tiefe 2
  mit origin-URL ohne Zugangsdaten, `STAND.md`/`HANDOVER.md` bis Tiefe 4; dann `## Log`). `handover_note` (app.py) schreibt: start, jede Werkzeugrunde
  (`trail` in `run_with_tools`, sofort nach der Runde), Ergebnis + Dateien + `next_step` (neues optionales JSON-Feld), Fehler, Neustart, Modellwechsel.
  Gekuerzt ab `PCL_HANDOVER_KB` (64), Kopf bleibt. `handover_block` haengt Arbeitsort + Log-Ende (`PCL_HANDOVER_PROMPT`) an work/review_prompt, wenn die
  Aufgabe schon Eintraege hat oder `feedback` mit `RESUME_MARK` beginnt. Aus mit `PCL_HANDOVER=0`.
- `retry_later`: Ausnahme in `execute_task` -> Aufgabe bleibt `queued` mit `retry_at` (RETRY_MIN 5 min, verdoppelt, max 120) und `retries` bis
  `PCL_RETRY_MAX` (6), danach `failed` wie frueher; Eltern warten weiter (kein `finish`). `claim_next` ueberspringt `retry_at` in der Zukunft.
  Neustart (`init_db`): `running` -> `queued` mit RESUME-Feedback (nur wenn feedback leer, Revisionswuensche bleiben). `model_changed(ids)` aus
  `api_agent_put`/`models/replace`/`models/assign`: wartende sofort, gescheiterte oberste Auftraege (`Error:`, 7 Tage) wieder `queued`.
  `PCL_AUTO_RESUME=0` = altes Verhalten. Kontrollgang zeigt wartende unter „STOPPED BY AN ERROR“. Tests `tests/test_handover.py`.
- Tokens alle (Wunsch ABI 2026-12-15, Doku `docs/tokens-uebergabe.md`): JSON-Feld `progress` (goal/approach/done/open/decisions/files/next_step) mit
  JEDER Werkzeugrunde und im Ergebnis -> `handover_state` -> `HO.save_state` (`assignment-<id>.state.json` je Aufgabe + Abschnitt `## Current state` vor
  `## Log`), Dateien aus write_file/write_code/copy_files/Medien traegt der Server selbst ein. `_call_llm`: 402/`TOKEN_OUT_RE` je Key -> nach allen Keys
  `OUT_OF_TOKENS:` ohne Pausenrunden. `token_reason` (tokens|context) -> `tokens_ran_out` (stopped + exhausted, Audit `tokens_out`), Ausweich-KI
  `token_fallback` aus `perms.fallback` (UI `#f_fallback`, `clean_fallback`) dann `PCL_TOKEN_FALLBACK`, nie ein Modell aus `exhausted` -> `model_changed`.
  Nachfolger: `HO.state_block` ganz oben im Auftrag („HANDOVER FROM YOUR PREDECESSOR“, Anleitung zum Andocken). Tests `tests/test_tokens_uebergabe.py`.
- `rust_builder._target_name`: Bauordner je Toolchain `.rust/<name>/target-<release>-<sha1(rustc -vV)[:8]>` gegen E0514 durch alte Baureste
  (NEXORA, 2026-11-06, Pi hatte rustc/rustdoc/cargo 1.98.0 einheitlich). Alter `target/` bleibt liegen, nie automatisch loeschen.

## Ziele, Freigabe-Schranken, Nutzung
- `goals` (parent_id 0 = oberstes), `tasks.goal_id` (vererbt in `create_subtasks`). `goal_tree` (Tiefe + Fortschritt inkl. Unterziele),
  `goals_block` in `build_system` (nur Chefs/oberste) und `inspection_report`, `goal_line` in work/review_prompt. API `/api/projects/<id>/goals`, `/api/goals/<id>`.
- Schranken `settings gates:<pid>` (`plan`, `recruit`, Standard aus): `request_gate` legt `approvals.kind='plan'|'recruit'` mit `data` (JSON) an,
  Aufgabe `waiting_approval`; `decide_gate` (Web + Telegram `ga:`/`gd:` mit Approval-ID, atomar) erzeugt dann die Teilaufgaben bzw. ruft `recruit_team`.
  Ablehnen = `failed` -> Post -> Antwort = neu planen. Nur oberste, nicht geplante Aufgaben im Modus `plan`. Shell nie ueber Telegram.
- Ausweich-KI (Wunsch ABI 2026-11-07): `call_llm` ruft `_call_llm_once`; scheitert es, nimmt `ausweich_agent` den Anbieter aus `PCL_KI_AUSWEICH`
  (+ `PCL_KI_AUSWEICH_MODEL`), Audit `ai_fallback`, mit Bildern erst mit, dann ohne. `/api/providers/test` ruft `ausweich=False`. Tests `tests/test_ki_ausweich.py`.
  `win_pfade.bekannte_ordner` kennt `%USERPROFILE%\.local\bin` (claude.exe vom offiziellen Installer, oft ohne PATH-Eintrag).
- `call_llm` = Huelle um `_call_llm_once`/`_call_llm`, schreibt jeden Aufruf in `llm_calls` (`record_call`, `est_cost` mit `PRICES`/`PCL_PRICES`, Abo/lokal = 0).
  Abo-Warnung `PCL_ABO_WARN_5H` einmal je 5 h (`settings abo_warn:<anbieter>`). API `/api/usage?days=`.
- Tests: `tests/` (pytest, `conftest.drain()` arbeitet die Queue synchron ab). Neue Funktionen dort mit abdecken.

## Weltall und Wachstum (CASORIX)
- `growth.py` (reine Daten + Rechnung): `WORLDS` = `kosmos` (Std.) und `atom` (Wunsch ABI 2026-11-04: Quark/Atom/Molekuel/Kristall/Zelle,
  Raenge Neutrino/Elektron/Proton/Nukleon, Energie, Experimente; je Welt `explain`). Gilde/Tycoon/Gizmo-Stadt gestrichen, alte Werte faengt `world_ok` ab.
  UI `syncWorld`: Grafik Weltall -> PUT world kosmos, Atom -> atom (Organigramm/Bauplan behalten die Welt). `atomSky` = ruhiger Atom-Hintergrund je Stufe. Stufen Asteroid/Planet/Sonnensystem/Sternhaufen/Galaxie, Raenge Komet/Mond/Planet/Stern,
  Begriffe Sonne/Planet/Mond/Mission/Sternenstaub. `STAGE_POINTS`, `STAGE_TEAM`/`STAGE_DEPTH` (Grenzen nur fuers SELBST-Anwerben), `RANK_AT`, `POINTS`.
  Welt nur Oberflaeche: Agenten-Prompts nie mit Spielbegriffen (Test `test_prompts_ohne_spielbegriffe`).
- app.py: `project_world` (`settings world:<pid>`), `growth_limits_on` (`growth_limits:<pid>`, Std. an), `project_points` aus dem Audit-Log
  (task_done mit tasks.rounds, inbox_closed, task_failed, inbox_rework; dadurch automatisch nachgeruestet), `agent_ranks`, `growth_check`
  (aus `log()` bei GROWTH_EVENTS; erster Aufruf merkt `stage:<pid>` still, Aufstieg -> audit `stage_up` + Telegram einmal).
  `recruit_team` kuerzt nach Stufe (Notiz an den Chef). API `/api/worlds`, `/api/projects/<id>/growth`, PUT `/api/projects/<id>/world` (nur noch `limits` sinnvoll).
  Tests `tests/test_growth.py`.
- UI (index.html): Wachstumsleiste `#growth` (`loadGrowth` alle 10 s, `renderGrowth`), Farben per CSS-Variablen, Hell/Dunkel `data-theme`
  (localStorage `hs-theme`), keine Weltauswahl mehr. Sonnensystem `#map` (SVG im selben `#world`-Transform wie die Knoten, Weltall immer dunkel):
  `teamsOf` (Team = Wurzel oder Agent mit Unterstellten, members = alle direkt Unterstellten), `sysLayout` (Sonne = Wurzel, Planeten = ihre Kinder,
  bis 5 Planeten je eigene Bahn, sonst geteilte Bahnen; Bahnen als Ellipsen `MAP.TILT`), `systemSvg`/`moonSvg` (Monde = Kinder der Planeten, alle
  tieferen als Mini-Monde `allBelow`), `skySvg` (Sterne/Nebel/Spirale je Stufe, Zufall mit Projekt-ID als Saat). Mehrere Wurzeln = mehrere Sonnen
  nebeneinander. Eigendrehung: `bands` liefert die Oberflaeche ueber `spinWrap` zweimal nebeneinander in `.spin`, `placeMovers` verschiebt sie (`spinSpeed`, 10–20 s je Drehung, Monde ohne). Sonne (`sunSpots` mit `.spin` data-w/data-period), Strahlenkranz und Galaxie-Spirale (`.rot` data-period) sammelt `MAP.spinners`, `placeMovers` bewegt sie mit. Bewegung per `requestAnimationFrame` (`orbitTick`/`placeMovers`, Winkel = a0 + Zeit*w, ~25 fps), nur mit Bewegung an, nicht auf
  dem Handy, haelt bei Maus ueber einem Koerper (`MAP.hold`). `drawMap` baut nur neu, wenn sich `MAP.sig` (Agenten, Zaehler, Stufe, Auswahl) aendert.
  Zustandsringe `agentState` (appr > run > fail > wait). Klick ueber `mapPick`: Sonne/Planet mit Team -> `#bcard`, Mond -> Agent. Handy <=820 px `#wlist`
  (Sonne, Planeten, Monde als eingerueckte Karten). Ansicht `VIEW` world|plan (localStorage `hs-view`).
- Grafik-Auswahl: aufklappbares Menue `#gViewBtn`/`#gViewMenu` (world, org+baum/gliederung/kreis, atom, plan; `markView`, `viewMenu`).
  Dunkle Farbvariablen in `:root` NIE auf sich selbst zeigen lassen (`--edge:var(--edge)` machte die Bauplan-Linien unsichtbar). `untangle`: liegen
  Agenten im Bauplan aufeinander, einmal je Projekt `autoLayout`. Verbinden (Port ziehen, Agent/Karte auf anderen ziehen) immer ueber `connectAsk` (confirm, Zyklus-Pruefung).
- Atom (`VIEW='atom'`, `#atomsvg`, `drawAtom`/`atomPlace`): Molekuel-Netzwerk (Wunsch ABI 2026-11-04): `atomLayout` = Faecher um den Vorgesetzten + Abstossen/Federn, Saat = Projekt-ID; Kugelgroesse nach Ebene (Wurzel cyan, Ebene 1 `ATOM_MID`, tiefer `ATOM_SMALL`), Staebe `.abond` = parent-Beziehung, mehrere Wurzeln lose verbunden. Steht still, keine Animation, keine Pulsringe; `atomPlace` ist leer.
- Logo (seit 2026-12-15 Netz-Hexagon, Wunsch ABI „futuristisch, international“; vorher Blender-Molekuel aus PR #10): `static/logo/casorix.svg` (Favicon
  `type=image/svg+xml` in index.html, app.py-Login, portal.py) + `casorix-{32,180,192,512,1024}.png` per `node docs/logo/logo_png.js` (180 auf dunkler Flaeche fuer iOS),
  Seitenleiste `.brand img.logo`, `/static/logo/` ohne Anmeldung (guard). Anleitung `docs/logo-prompt.md`, Test `test_logo_svg_netz_hexagon`.
- Organigramm (Ansicht `VIEW='org'`): `#orgsvg` im `#world`-Transform, drei Arten
  (`ORG.style` baum|gliederung|kreis, localStorage `hs-org`), Layouts liefern nur `nodes`, `orgRender` wendet Verschiebungen `ORG.off` an
  (localStorage `hs-orgpos`, je Projekt+Art, `#orgReset`) und zeichnet Linien neu: `orgBaum` (oben nach unten, mehr als 2 Mitarbeiter ohne Team werden gestapelt),
  `orgGliederung` (eine Zeile je Agent, eingerueckt; `fit` nur nach Breite), `orgKreis` (Wurzel in der Mitte, Ringe je Ebene, Winkel nach Blattzahl,
  mehrere Wurzeln -> Projektname in der Mitte). Karten `orgCard` mit Zustandsfarbe `ORG_COL`, Klick -> `selectAgent`. `drawOrg` baut nur bei neuer `ORG.sig`.
- Betriebszentrale: `project_ops(pid)` / `GET /api/projects/<id>/ops` (aktive + fehlgeschlagene Aufgaben 7 Tage, offene Freigaben, Zeitplaene,
  Kosten heute/7 Tage aus `llm_calls`, Fehler-Ereignisse und letzte Ereignisse aus `audit`, `open` = `is_open`). UI `showOps` (🛰, Klick auf `#gStats`),
  Knoepfe nutzen vorhandene APIs (`/tasks/<id>/run`, `/schedules/<id>/run`). Growth-API liefert zusaetzlich `cost_today`/`calls_today` (💶 in der Leiste).
- Feinschliff: `celebrate(g)` (`#party`, Konfetti nur ohne `motionOff()`), Rang-Aufstieg als Toast (Vergleich alter `WORLD.g.ranks`), Schalter Bewegung
  im ⓘ-Fenster (`setMotion`, localStorage `hs-motion`, `data-motion=off`). `#ov` ist `role=dialog`, `openOv`/`closeOv` setzen den Fokus, Esc schliesst
  Feier/Fenster/Gebaeudekarte, `:focus-visible`-Rahmen. Pruefskript (nicht im Repo): alle sichtbaren Bedienelemente brauchen Text, title oder aria-label.
- Anleitung/Hilfe: `HELP` (Kapitel als HTML, offline), `showHelp(kapitel)` (📖, Suche, `<details>`), `HELP_MAP` ordnet Fenstertitel einem Kapitel zu
  (ⓘ `#ovhelp` in `openOv`). `TIPS` (Selektor -> Text oder Funktion) setzt per `applyTips` + MutationObserver `title` auf jeden Knopf/Link ohne
  eigenen Hinweis; Hilfe-Modus (`data-helpmode`, localStorage `hs-helpmode`) faengt den ersten Klick ab und zeigt `#tipbox`. Neue Knoepfe brauchen
  `title` oder einen TIPS-Eintrag, sonst schlaegt `tests/test_ui_hilfe.py` fehl. Neue Funktionen auch in `HELP` beschreiben.
- Postkorb: `inbox_delete(ids|None)` setzt `tasks.inbox='deleted'` (nur oberste Aufgaben mit new/closed, Audit `inbox_deleted`, Aufgabe bleibt).
  API `POST /api/inbox/delete` (`ids`), `POST /api/inbox/clear` nur mit `confirm: true` (UI fragt per `confirm()`). UI: Haken `data-sel`, `#in_all`/`#in_del`/`#in_clear`.
- Seitenleiste `#sidemenu`: Kategorien als `<details class="side-grp" data-grp=…>` (arbeit offen, team/daten/auswertung zu), Zustand localStorage `hs-side`,
  `sideDots()` (aus `refresh`) zeigt einen Punkt an zugeklappten Kategorien mit sichtbarem Zaehler. Neue Menueknoepfe in eine Kategorie einsortieren.

## Alle Firmen (Uebersicht, Plan `docs/ebenen-plan.md`)
- Firma = Projekt. `firms_overview()` / `GET /api/firms`: je Projekt Stufe, Agenten (nur id/name/role/parent_id/busy, keine Rechte/Anbieter),
  `busy` (running+queued), `partners`; dazu `links`. Partnerschaften setzt nur der Besitzer: Tabelle `firm_links` (a<b, UNIQUE),
  `POST /api/firms/links` (a, b, note; doppelt -> `exists`), `DELETE /api/firms/links/<id>`, Audit `firm_link`/`firm_unlink`, Projekt loeschen
  entfernt seine Links. Agenten sehen die Links nicht (nur das Firmenverzeichnis beim Auslagern). Tests `tests/test_firmen.py`.
- Auslagern (Wunsch ABI 2026-11-12): oberster Chef (kein parent_id, Recht delegate, `coop_of(pid).send`) bekommt in plan/review (nicht
  `final_only`, Tiefe < MAX_DEPTH) `firms_block` (Name/Ziel/Rollen der Firmen aus `partner_firms`: `accept` an, Chef mit KI, nicht in
  `project_chain` = keine Ringe) und das Feld `outsource` [{firm,title,description,files}] (max. `OUTSOURCE_MAX`). `create_outsourced` legt die
  Aufgabe beim `top_agent` der Partnerfirma an, mit parent_task_id = eigene Aufgabe (dadurch wake_parent/review/revise wie im Team),
  kopiert `files` nach `input/from-<ordner>/task-<id>/` (`transfer_files`, Limits wie copy_files) und legt `firm_links` (note outsourcing) an.
  `finish` -> `deliver_outsourced`: neue Dateien der Partnerfirma seit `created` (ohne input/handover/partner/Dotpfade) nach
  `partner/<ordner>/task-<id>/` beim Auftraggeber, Hinweis ans Ergebnis. `top_task` endet an der Firmengrenze (Handover je Firma).
  Planschranke gilt mit (`approvals.data` Eintraege mit `firm_id`). Projekt loeschen: Kinder anderswo -> parent NULL (eigene Post),
  wartender Auftraggeber wird geweckt. `settings coop:<pid>` {send, accept} Std. an, API `/api/projects/<id>/coop`, UI im 🤝-Fenster.
  Mock: `OUTSOURCE TO <Firma>` / `SEND FILE <pfad>`. Tests `tests/test_auslagern.py`.
- Seitenleiste (Wunsch ABI 2026-11-04, mit Bildern): unter „Projekte“ grosser Knopf „＋ Neues Projekt“ `#btnNewProj` (-> `newProjectDialog`: leer oder Vorlage), KEIN 🏙 und keine Ansichtsknoepfe. Grafik-Menue `#gViewMenu` in zwei Gruppen `.vgrp`: Klassik (Organigramm baum/gliederung/kreis, Bauplan) und Modern (nur hub stadt/kosmos/molekuel per `data-hubworld`). Weltall/Atom je Projekt aus dem Menue entfernt (Wunsch ABI 2026-11-04 abends, Code `drawMap`/`drawAtom` noch da), `setView` mappt world/atom -> org. In `VIEW='hub'` bleiben Kopfzeile und `#growth` sichtbar; `#hubbar` hat nur noch 🤝/← Alle Firmen/Suche (kein eigener Welt-Umschalter, kein `#hubClassic`). `#palette` (Agent hinzufuegen) ist in JEDER Ansicht sichtbar (Wunsch ABI): ausserhalb des Bauplans legt `addAgent(k)` ohne x/y rechts neben allen an, Hinweis je Ansicht (`.hint-plan/-org/-hub`), „Ordnen“ im Organigramm = Anordnung zuruecksetzen, im Hub = Drehung/Neigung zuruecksetzen + `fit` (Wunsch ABI).
- Drehen/Neigen im Hub (Wunsch ABI 2026-11-04): `HUB.cam[welt]` = {rot, tilt 0–60} (localStorage `hs-hubcam`), `hubCamApply` setzt CSS `perspective rotateX rotateZ` auf `#hubsvg` (Ursprung = Mitte `HUB.box`) und `--hrot`; `text` dreht per CSS zurueck um seinen Anker (transform-origin = x/y-Attribut, `transform-box:view-box`, darum Texte im Hub nie mit eigenem `transform`), `.hlogo` um die Mitte. `hubTurn(dr,dt)`; Knoepfe `.cam` (#hRotL/#hRotR/#hTiltUp/#hTiltDn/#hCam0) in `.zoom` nur im Hub, rechte Maustaste/Shift-Ziehen = `drag.type='turn'`, Touch: zwei Finger drehen/gemeinsam schieben im `pinch`. `fit` passt den gedrehten Umriss ein. Klicks laufen ueber DOM-Treffer, funktionieren gedreht.
- Links gewaehlte Firma im Hub (Wunsch ABI 2026-11-04): `hubMarkCur` (Ende von `drawHub` und in `openProject`) setzt `.firm.cur` (Leuchten, pulsiert ohne `motionOff`) und `#hubsvg.has-cur` (andere 50 %), nur aussen und ab 2 Firmen; `hubShowCur` faehrt sanft hin (Zoom bleibt). `openProject` verlaesst im Hub eine andere geoeffnete Firma.
- UI moderne Ebene (`VIEW='hub'`, `#hubsvg`, `#hubbar` Umschalter 📐 Klassisch = zurueck zu `HUB.back` / `data-hubworld` stadt|kosmos,
  localStorage `hs-hubworld`/`hs-hubback`): `loadFirms` (alle 4,5 s), `drawHub` -> `HUB_DRAW[welt]()` (neue Welt = neuer Eintrag), `hubTeams`
  (Leitung + Abteilungen wie im Weltall). Stadt `hubCity`/`hubBuilding` (isometrisch, Fenster nur bei `busy` hell (sonst 7 %), Fensterfarbe per `style` weil CSS `.win` das fill-Attribut ueberdeckt, Baustil je Firma `hubStyle` turm|buero|zwilling|campus aus `isoBox`, Hoehe nach Stufe, Box nach `HUB.zmax`, Beschriftungen in eigener Ebene obenauf),
  Kosmos `hubCosmos`/`hubSystem` (Planeten kreisen per rAF nur mit Bewegung, seit 2026-11-04 auch auf dem Handy mit ~15 fps und im Innern; `HUB.hold` haelt unter Maus/Finger an; Sonne `hubSunR` waechst mit Stufe+Team; keine Firmensymbole (Wunsch ABI); Beschriftungen per CSS-Variable `--lz` aus `applyView` gegen Herauszoomen vergroessert, zweite Zeile per `dy` in em). Klick -> `hubSelect` -> `#hubcard`
  (Leitung/Abteilungen, Name -> `hubOpenFirm` = klassische Ansicht + `selectAgent`). JS steht VOR dem Atom-Abschnitt (Atom-Test verbietet rAF dort).
- Innen (Phase 2): Klick auf Firma -> `hubEnter(pid, dep, agent)` (`hubZoomTo` faehrt 380 ms hin, dann `HUB.inside`). `hubInsideCity` (Etagen,
  eine Etage je Hierarchie-Ebene aus `hubLevels` (beliebig tief, Leitung ganz oben in der Chefetage, Wunsch ABI 2026-11-04), je Person ein Raum `.room` in Abteilungsspalten, Dach waechst mit der Stufe, `hubBuilding` bekommt Etagen nach Tiefe + Anbau ab Stufe 2; `--lz` innen max. 1,25; rechts `hubOrgChart`, `data-dep` -1 = Leitung, sonst Index in `hubTeams().deps`) bzw. `hubInsideCosmos` (statisch, damit man trifft). `#hubdeps` Liste,
  `hubDep` -> `#hubcard` zeigt Team (`hubAgRow`). `HUB.cardOff` = Infofenster zu (Handy beim Hineingehen). `hubLeave`/Esc/`#hubOut`. Suche `#hubSearch`
  -> `#hubResults` (Firmen + Agenten nach Name/Rolle). `fit` laesst im Innern links 226 px und bei offenem Infofenster rechts 346 px frei.
- Zusammenarbeit (Phase 3): nur `links` erzeugen Verbindungen. `hubTraffic` (Anzahl/Tempo aus `busy` beider Firmen, ruhend = 1 langsames
  Fahrzeug), Stadt `hubCityRoads`/`hubRoadPath` (Strasse nur durch die Gassen zwischen den Grundstuecken, orange Leuchtkanten, Fahrzeuge vor den Gebaeuden gezeichnet), Kosmos
  `hubCosmosRoutes` (Bogen zwischen den Sonnen, nur Raumschiffe; zarte Spur `.sroute` nur bei aktiver Zusammenarbeit). Abteilungssymbole `hubDepIcon` (Stichwoerter aus Name/Rolle). Canva-Bilder kommen in der Cloud-Sitzung nur als 200-px-Vorschau an, darum alles SVG. `HUB.tr` + `.veh`, `hubAlong` hin und zurueck, `hubPlaceTraffic`
  (Schiffe drehen in Flugrichtung). Dialog `showFirmLinks(pid)` (🤝 `#hubLink` oben, `#hubCardLink` im Infofenster).
- Molekuel-Welt (Wunsch ABI 2026-11-04, `HUB_DRAW.molekuel`): `molStyle(seed,farbe)` (Saat = Projekt-ID -> Spreizung/Stablaenge/Streckung/Drehung/Farbreihe), `molLayout`/`molSvg` im Atom-Abschnitt (ohne rAF) gemeinsam fuer Atom-Ansicht und Hub; `firmTree(f)`, `hubMolecules` (statisch, `hubMolBonds` = Stab zwischen den Leitungen von Partnern + Funken `.veh.spark` ueber `HUB.tr`), innen `hubInsideMol` (data-agent/data-dep). `#hubcard` ausserhalb von `view-hub` per CSS versteckt.
- Zurück/Monde (Wunsch ABI 2026-11-04): `#gBack` (← vor `#gViews`) + `GHIST` (`gState` = view/org/world/inside/dep/pid, `gNote` am Ende von setView/hubWorld/hubEnter/hubLeave/hubDep/openProject, max. 40, nur im Tab), `gBack` stellt genau das Design wieder her (`busy` verhindert neue Einträge). Knopf „📐 Firma öffnen“ (`#hubOpen`) entfernt, `hubOpenFirm` öffnet den Agenten ohne Ansichtswechsel. Kosmos: `hubMoons` (Mitarbeiter = Monde um den Planeten, `HUB.moons`/`HUB.moonEls`, innen klickbar mit data-agent), `hubSpin` (Oberfläche in `.hspin` mit data-w/data-p, dreifach nebeneinander, geclippt) = Eigendrehung von Sonnen und Planeten; `hubPlace` bewegt beides.
- Firmenlogo (Wunsch ABI 2026-11-04): `/api/projects/<id>/logo` GET/POST/DELETE, nur PNG/JPEG/WebP nach Magic Bytes (`logo_kind`, kein SVG), `LOGO_MAX` 2 MB,
  Datei `.logo.<art>` im Projektordner (Dotdatei = fuer Agenten/Webseite/ZIP unsichtbar), GET mit CSP sandbox. `firms_overview` liefert `logo` = mtime (Cache-Brecher).
  UI `hubLogo(f,x,y,groesse,rund)` (Schild auf dem Dach, in der Sonne, innen am Dachaufbau), Knoepfe `#hubLogoUp`/`#hubLogoDel` im Infofenster, `hubLogoPick`.

## Verbindungen (Webhooks)
- Tabelle `connections` (Besitzer legt URL/Methode/Kopfzeilen fest, `${ENV}` in Kopfzeilen aus .env, `confirm`, `on_post`). Recht `connect`
  -> `connections_doc` im Werkzeugblock, `call_connection` in `run_with_tools` (confirm -> `approvals.kind='connect'`, Task endet `waiting_approval`).
  `conn_request` ohne Redirects, max. 200 KB, `PCL_CONN_TIMEOUT`. Private Adressen erlaubt (nur Besitzer setzt sie).
  `notify_connections_post` aus `inbox_arrived` (Thread). Eingang `POST /hook/<pid>/<hook_token>` (guard-Ausnahme, `settings hook:<pid>`,
  Schluessel per `hook_nonce:<pid>` erneuerbar) -> `inbox_new_order`. Generische Freigabe beendet nur Aufgaben in `waiting_approval`.

## Cloud-Upload (`cloud_upload.py`, Recht `upload`, Standard aus, nicht in `RECRUIT_PERMS`)
- Dienste github (Contents-API bis `GITHUB_CONTENTS_MAX` 50 MB, sonst Release-Asset `GITHUB_UPLOAD_RELEASE`), gdrive (Scope `drive.file`, Ordner
  per Name suchen/anlegen, resumable in `DRIVE_CHUNK`), onedrive (Graph `Files.ReadWrite`, bis 4 MB PUT, sonst Upload-Session). Google/Microsoft per
  Geraete-Code (`device_start`/`device_poll`, Poll-Thread in `api_cloud_login`, Status in `_cloud_logins`), Refresh-Token in `tokens/<dienst>.json`
  (`PCL_TOKENS_DIR`, gitignored, chmod 600; Microsoft rotiert das Token bei jedem Refresh).
- app.py: `cloud_ready()` (+ telegram), `cloud_folders(pid)` = Zielordner je Projekt (`settings cloud:<pid>`, Std. `CASORIX/<Projekt>`),
  `project_file` (keine Dotpfade), `do_upload`/`start_upload_job` (Thread, `_cloud_jobs`). Werkzeug `cloud_upload` (`cloud_doc`, `request_upload`)
  legt IMMER `approvals.kind='upload'` an (Wunsch ABI), Agent waehlt nur Unterordner. Freigabe startet den Upload im Thread, `approval_add_result`
  haengt den Link an und beendet die Aufgabe erst, wenn kein Upload mehr laeuft. Web: Fenster ☁️ Cloud, Knopf ☁️ je Datei (Ordner aus dem Dialog
  gilt absolut). Telegram `/datei [suche]` + Knoepfe `sf:<n>` (`_tg_filelist`), `tg_send_file` (sendDocument, max. 50 MB).
- `cloud_setup_block` (nur oberster Chef, nur im Chat): Status je Dienst + Kurzanleitung `CLOUD_GUIDE`, damit der CEO ABI durch die Einrichtung fuehrt
  (ABI-Wahl 2026-11-04 statt Repo-Anlegen per Werkzeug). Nie Tokens im Chat erfragen.
- Tests `tests/test_cloud.py` nur gegen Mocks, Anleitung `docs/cloud.md`.

## YouTube (`youtube_channel.py`, Recht `youtube`, Standard aus, nicht in `RECRUIT_PERMS`)
- Wunsch ABI 2026-11-05: Kanal mitverwalten. Rahmen: nur offizielle YouTube Data API, KEIN Browser-Skript bei Google, Upload nur nach Freigabe
  JE VIDEO, immer `private` (+ `publishAt` = YouTube veroeffentlicht zum Termin), keine fremden Videos herunterladen, Zahlen nur aus CSV-Export.
- Kanal-Datei `youtube/kanal.json` (deutsche Schluessel: serie/sprachen/kanaele/rhythmus/folgen mit titel/beschreibung/keywords/hashtags/datei je Sprache).
  `prepare` -> `youtube/packages/<epNN-lang>/package.json` (Feld `body` = videos.insert-Body, `uploaded` bleibt beim Neu-Vorbereiten), `title.txt`,
  `description.txt`, `keywords.txt`, `youtube/schedule.csv` (`;`, BOM), `youtube/REVIEW.md`. Pruefungen: Titel 100, Beschreibung 5000 Bytes, `<>`,
  Tags 500 (YouTube-Zaehlung `tags_length`), Hashtags, ffprobe 9:16 + 45-60 s, Rhythmus >3/Woche = Warnung. `analyze` liest Studio-CSV (Spalten per Stichwort EN/DE/TR, `_num` fuer 1.234/1,234/0:00:48).
- app.py: `youtube_doc`, `youtube_tool` (op upload -> `approvals.kind='youtube'`, data `{"package"}`), Entscheidung startet `yt.upload(root, pkg, pkg)` im Thread
  (`output='running …'` zaehlt wie upload in `approval_add_result`). UI: Haken `#p_youtube`, Freigabe-Text, HELP-Eintrag.
- Anmeldung nur per CLI durch den Besitzer: `python youtube_channel.py login <lang>` (Loopback + PKCE, Scope `youtube.upload`) oder `--device`
  (Google erlaubt dort nur Scope `youtube`). Tokens `tokens/youtube-<lang>.json`, je Sprache ein Kanal. Testmodus = 7 Tage. `.env`: `YOUTUBE_CLIENT_ID/SECRET`.
- Tests `tests/test_youtube.py` (Mocks), Doku `docs/youtube.md` (mit Quellen). Echter Upload/Studio-Spalten DE/TR ungetestet.

## Werkstatt (`werkstatt.py`, Recht `werkstatt`, Standard aus, nicht in `RECRUIT_PERMS`, Schalter `PCL_ALLOW_WERKSTATT=1`)
- ABI-Wunsch 2026-11-04: alle KIs sollen wie am Terminal arbeiten und Werkzeuge nachruesten; jeder Antrag Mitarbeiter -> CEO -> ABI (Web + Telegram) -> zurueck.
- Stufe je Agent in `perms.werkstatt_stufe` (1 alles Antrag, 2 Std. = `W.classify` 'frei' laeuft sofort, 'antrag' = Installation/Loeschen/Pfad ausserhalb,
  3 alles frei nur mit `PCL_WERKSTATT_FREI=1`); 'verboten' (.env, tokens/, Keys, printenv) immer. `werkstatt_level(agent)` = 0 ohne Recht/Schalter.
  `classify` ist Mustererkennung, keine Sandbox (so in Doku gesagt).
- Werkzeuge `befehl`/`nachruesten` in `run_with_tools` (`werkstatt_tool`), Doku `W.doc` in `build_system`. `W.run`: PowerShell (Windows) bzw. bash,
  Argumentliste ohne shell=True, `clean_env` (ohne KEY/TOKEN/SECRET/PASSWORD, `npm_config_yes=false`), ein Befehl gleichzeitig (`W._lock`), killpg/taskkill bei Zeitlimit.
- Antrag: `approvals.kind='werkstatt'`, `data` = cmd/shell/wozu/groesse/grund/stufe(ceo|besitzer|ceo_abgelehnt)/ceo. `werkstatt_ceo` (per `_bg`) fragt `top_agent`
  per `W.ceo_prompt` (JSON weiterleiten/empfehlung), dann Telegram-Knoepfe `wa:`/`wd:`. `decide_werkstatt` (Web + Telegram, atomar) fuehrt im Hintergrund aus,
  `W.note_installed` -> `wissen/werkzeuge.md`, `werkstatt_resume` setzt die Aufgabe mit `feedback` = `WERKSTATT_MARK ...` wieder auf queued (work/review_prompt
  zeigen das als eigenen Block). Laeuft die Aufgabe noch, holt das Ende von `execute_task` es nach (`_werkstatt_notes`). Max `PCL_NACHRUEST_MAX` je Aufgabe.
- Claude/Codex: `werkstatt_cli_args` in `_call_llm` (auch im Chat): claude ohne `--tools ""`, `--tools/--allowedTools` (Stufe 1 Read/Glob/Grep, ab 2 + Bash/Edit/Write/Web),
  `--disallowedTools` .env/tokens + Installationsbefehle, Stufe 3 `--permission-mode bypassPermissions`; codex `--sandbox read-only|workspace-write` bzw. bypass, `-C`.
  cwd = Projektordner, Zeitlimit `PCL_WERKSTATT_TIMEOUT`. Gegen echte CLIs ungetestet. Tests `tests/test_werkstatt.py`, Doku `docs/werkstatt.md`.
- Nicht gebaut: Stopp-Knopf fuer laufende Befehle, Live-Protokoll eines CLI-Laufs.

## Softwarefirma Steadforge Labs (Wunsch ABI 2026-11-11)
- Vorlage `softwarefirma` in `company_templates.py` (CEO, CTO Release Management, Cloud architect, Backend, Frontend, QA & Security unter dem CEO,
  Product & Business), `RELEASE_RULE` steht in CEO- und CTO-Prompt. Texte zum Einfuegen (Firmenwissen, CEO-Startauftrag, Freigabe-Saetze) und
  Anleitung in `docs/steadforge/`. Firmenwissen als Text ins Feld (nur .md/.txt kommen in den Prompt, `PCL_KNOWLEDGE_CHARS` 8000).
- Werkstatt `PUBLISH` (werkstatt.py): git push, gh pr merge/ready, gh release, gh repo, gh workflow run, gh api mit PUT/POST/PATCH/DELETE,
  docker/npm/cargo publish, Deploy-CLIs, kubectl/terraform = immer Antrag (auch Stufe 2), dazu `--disallowedTools` fuer claude_cli.
  Stufe 3 (`PCL_WERKSTATT_FREI=1`) umgeht das bewusst. Tests `tests/test_softwarefirma.py`, `test_classify_veroeffentlichen_nur_mit_ok`.

## Cloud-Modus / Abo-Dienst Schritt 1 (Wunsch ABI 2026-11-12, Doku `docs/cloud-modus.md`)
- Architektur: eine abgeschottete Instanz (Container) je Kunde, KEINE gemeinsame Datenbank aller Kunden. `PCL_CLOUD=1` -> `CLOUD_LOCKED`
  ueberschreibt direkt nach `load_env()` alle Schalter fuer Befehle/CLI/Werkstatt/Run/Cargo/Makros/Claude-Verbindungen. Ollama nie konfiguriert,
  `cloud_guard` 403 nur fuer `/api/printers/setup` (kein lokaler Drucker; entfernte IPP/CUPS/Mail-Drucker bleiben, Ziele per `check_public`, Ports 631/443 bzw. 25/465/587/2525, SMTP-Keys in KS-Gruppe „E-mail printing“, `tests/test_druck_cloud.py`), `site_start` aus, `conn_request` nur oeffentliche http(s)-Hosts (`check_public`).
  Start bricht ab ohne `APP_TOKEN` >= 12 oder ohne `KS.ready()`. `/api/info` liefert `cloud_mode`, UI blendet 🖨 aus.
- `schluessel.py` (KS): erlaubte Namen nur aus `GROUPS`/`CHOICES`/`VIDEO_PROVIDER`, Werte einzeln per Fernet in `<tokens>/schluessel.json`,
  Hauptschluessel `PCL_SECRET_KEY` (>= 32, Pflicht im Cloud-Modus; lokal `tokens/.schluessel-master`). `KS.apply()` beim Import ueberschreibt .env.
  API `GET/PUT /api/keys` (nie Werte zurueck, Audit nur Namen), UI `showKeys` (🔑 API keys in „Team & AI“). Telegram-Werte erst nach Neustart.
- Docker: `Dockerfile` (python:3.12-slim, ffmpeg/poppler/tesseract, uid 10001, Daten nur in `/data`, `PCL_SESSION_FILE`), `deploy/cloud/docker-compose.yml`
  (read_only, cap_drop ALL, no-new-privileges, Limits, Port nur 127.0.0.1), `deploy/cloud/env.example` (Betreiber-.env im Hauptordner, compose `env_file: ../../.env`), Installations-Assistent `deploy/cloud/install-cloud.sh`/`.ps1` (fragt Werte, schreibt `.env` nie ueber eine vorhandene, `docker compose up`, Test auf :8801; .ps1 ungetestet). Tests `tests/test_cloud_modus.py`.

## Konten und 30 Tage Test (Cloud-Repo, Wunsch ABI 2026-11-12, Doku `docs/cloud-modus.md`)
- `konten.py` (KO, reine Hilfen: Regeln, scrypt, Token-Hash, `mail_cfg` = PCL_MAIL_* der PLATTFORM, `Limiter`), Tabelle `accounts`, Routen `/register` (nur solange kein Konto
  existiert), `/verify`, `/resend`, `/login`, `/logout`, `/api/account`, `/api/account/password` in app.py. `ACCOUNTS = CLOUD` ersetzt APP_TOKEN (Start braucht es dort nicht mehr).
  Cookie `id.exp.sig` mit Hash des Passworts im Schluessel (Passwortwechsel beendet alte Sitzungen). `acc_state`: Test `PCL_TRIAL_DAYS` (30), danach 402 fuer `/api/*`
  ausser info/account; `PCL_PLAN=active` oder `settings plan` schaltet frei. Ohne Mailserver keine Bestaetigung + 3 Versuche je IP/Tag. UI `showAccount`/`trialBar`. Tests `tests/test_konten.py`.

## Firmen-Webseiten mit eigener Domain (Wunsch ABI 2026-11-12, Doku `docs/webseiten.md`)
- Plattform wie Shopify: Kunde ist Betreiber und haftet, CASORIX liefert nur aus. `public_sites.py` = reine Hilfen (Domain pruefen, Schnappschuss
  `www/`->`.public/` atomar mit Limits, Fusszeile, Impressum/Datenschutz/Auftragsformular en/de/tr, Formular-Token, `Limiter` nur im Speicher).
- app.py: `settings public:<pid>` (domain, sub, lang, form, legal, published), `public_host_map` (Cache per Signatur der Settings), `public_dispatch`
  per `app.before_request` VOR `guard` registriert: Kundendomain -> nur Seite/Pflichtseiten/`POST /_order`, nie App/API. `public_order` legt die
  Aufgabe direkt an (NICHT `inbox_new_order`, sonst aendert Besuchertext `owner_text`), Besuchertext als Daten markiert, Audit ohne Besucherdaten.
  Agent-`publish` + Freigabe nutzen `public_publish`, sobald `public_configured`. `public_prompt` in `build_system`. `/_domain_ok` (guard-Ausnahme)
  fuer Caddy `on_demand_tls`. Env `PCL_PUBLIC_BASE`/`PCL_PUBLIC_TARGET`, Limits `PCL_ORDER_IP_HOUR`/`PCL_ORDER_SITE_DAY`. UI `showPublic` (🌐 Website).
- Offen: Routing mehrerer Container hinter einem Caddy, TXT-Domainpruefung, E-Mail-Antworten, Shop/Stripe Connect. Tests `tests/test_webseiten.py`.

## Einfache Einrichtung (Wunsch ABI 2026-11-12: so einfach wie ein Shop-Baukasten, nicht kopiert)
- UI `newProjectDialog` = Assistent in 4 Schritten (`NW`, `nwRender`: About you -> Team -> AI -> Done). Vorschlag per `POST /api/templates/suggest`
  (`company_templates.suggest`, Stichwoerter `KEYWORDS` en/de/tr, `dienstleister` immer dabei). `from_template` nimmt `about`/`location` (vor das Ziel,
  "What we do: ...") und `ai_later` (provider ''). Vorlage `dienstleister` (CEO, Kundenservice, Marketing, Webdesigner mit publish, Recherche).
- Leitfaden `setup_steps(pid)` / `GET|PUT /api/projects/<id>/setup` (7 Schritte aus echten Daten, nur `setup_hide:<pid>` gespeichert), UI `showSetup`,
  `SETUP_DO` oeffnet das passende Fenster, Zaehler `#setupbadge` (`setupBadge` in `openProject`). Tests `tests/test_einrichtung.py`.

## USt-Nummern wie bei Shopify (Wunsch ABI 2026-11-12, Doku `docs/steuern.md`)
- `steuer.py` (TAX): `check` = EU per VIES-REST (`vies_check`, GR->EL, pending bei Ausfall), TR per VKN-Pruefziffer (`vkn_ok`), sonst Format; `clean_profile`/
  `profile_missing` (Europa: Nummer ODER "none"), `clean_regs` (gepruefte Eintraege ohne `recheck` nicht neu abfragen), `prompt_block` (VAT nur fuer Laender mit Registrierung, OSS = EU-Privatkunden).
- app.py: `settings billing_profile` + `/api/billing`, `settings tax:<pid>` + `/api/projects/<id>/taxes`, `public_legal` (Impressum nimmt erste gepruefte Nummer,
  wenn `legal.vat` leer), `tax_prompt` in `build_system` (wie `public_prompt`), `tax_recheck_pending` im Worker 0 alle `PCL_TAX_RECHECK_HOURS` (Thread).
  Setup-Schritte `taxes` (+ `billing` nur mit `CLOUD`). Audit nie mit Nummern. UI `showTaxes` (🧾 Taxes), `showBilling` (🧾 Billing profile). Tests `tests/test_steuern.py` (VIES gemockt).

## Post / Telegram
- Cloud-Modus (Wunsch ABI 2026-11-12): Telegram standardmaessig AUS und unsichtbar; lokale Version (ohne `PCL_CLOUD`, Wunsch ABI 2026-12-20) AN, `PCL_TELEGRAM=0` schaltet ab. `TG_ON` = `PCL_TELEGRAM` (Std. `0` mit CLOUD, sonst `1`), sonst `TG_TOKEN`/`TG_CHATS` leer (kein Poll/Versand), kein KS-Eintrag, kein ☁️-Dienst, kein Hilfekapitel (`telegram_available` in `/api/info`). Code bleibt. Test `tests/test_telegram_aus.py`.
- `tasks.inbox`: `''` / `new` / `closed`, nur für oberste Aufgaben. `finish()` → `inbox_arrived()` → Telegram-Nachricht.
- `inbox_close`, `inbox_rework` (setzt feedback/prev_result, passes=0), `inbox_new_order` werden von Web-API und Telegram geteilt.
- Telegram: Long-Polling (`tg_poll`), eigener Sender-Thread (`tg_notify` ist threadsicher), `tg_msgs` mappt Nachricht→Auftrag
  für Antworten. Nur `TELEGRAM_CHAT_ID` darf steuern. Token nie loggen (`_safe`). Test: `TELEGRAM_API` auf Fake-Server setzen.
- Befehlskanal (Wunsch ABI 2026-11-22): `TELEGRAM_CMD_CHAT_ID` (`TG_CMD_CHATS`, steuert nichts, `/start` dort bestaetigt nur). JSON-Feld `owner_commands`
  (`owner_commands_block` haengt ```shell-Bloecke ans Ergebnis), `tg_notify_post` -> `tg_notify_commands`: jeder Shell-Codeblock (`SHELL_LANGS`, max. `CMD_MAX`)
  als eigene HTML-`<pre>`-Nachricht (Kopieren per Tipp), ohne zweiten Chat mit ⌨️ in den normalen Chat. Nur bei neuer Post, nicht bei /post. Tests `tests/test_befehlskanal.py`.

## Lokale Version = dieses Repo ohne PCL_CLOUD (Wunsch ABI 2026-12-20)
- CASORIX (früher hyperstead-neu) hat am 2026-12-20 den ganzen Stand von CASORIX-Cloud uebernommen (Merge). Lokal (Pi/Laptop) bleibt `PCL_CLOUD` leer: CLI-Abos
  (`claude_cli`/`codex_cli`, OAuth-Token), Ollama, Werkstatt, Drucker, Telegram wie bisher. Cloud-Dateien (portal.py, verwalter.py, Dockerfile, deploy/cloud)
  liegen mit im Repo, laufen lokal aber nicht. Nur-lokal: Ausweich-KI `PCL_KI_AUSWEICH`, Ollama-Knoepfe im Assistenten (`nw_loc_all`/`nw_loc_team`).
- Danach einzeln uebernommen: Skills (Cloud-PR #118, 2026-12-23). Noch nur in der Cloud: Verlauf/Stopp/Notbremse (#111), Welten mit eigenem Code (#116/#117).

## Starten und testen
```bash
./install.sh && ./venv/bin/python app.py      # http://127.0.0.1:8787
```
Windows: `install.ps1` + `deploy/windows/casorix-start.bat`, Doku `docs/windows.md`. Subprozesse mit `text=True` immer `encoding="utf-8", errors="replace"` (Windows-Standard ist cp1252), `.env` mit `utf-8-sig`, `_run_cli` loest das Programm per `shutil.which` auf (`claude.cmd`). Auf echtem Windows ungetestet.
Tests: `python -m pytest -q tests` (mock-Anbieter, ohne Internet). UI-Prüfung weiter per Playwright (nicht im Repo).
`env_sync.py` (Wunsch ABI 2026-12-13): ergaenzt fehlende Schluessel aus `.env.example`/`deploy/cloud/env.example` (auto = Vorlage mit mehr Treffern), Vorschau ohne `--write`, sonst Sicherung `.env.bak-<zeit>` (600) und nur Anhaengen. Auskommentiert vorhanden = vorhanden, optionale Zeilen bleiben `#`, Geheimnisse (`SECRET`-Muster) immer leer, Ausgabe nur Namen. Nur stdlib. Tests `tests/test_env_sync.py`.

## Roadmap (Reihenfolge nach Wunsch des Besitzers)
1. Betrieb stabilisieren: echte Provider-Keys testen, Tunnel (Tailscale) einrichten.
2. Heartbeat: Agenten wachen nach Zeitplan auf (Tabelle `schedules`, Worker prüft fällige Einträge).
3. Agenten können Dateien lesen; optional Web-Zugriff.
4. **Zuletzt:** Anbindung an `swarm.py` (DEXTER) als Agent, z. B. über Anbieter `webhook`/`cli`.

## Gemaelde-Welt `scene` (Wunsch ABI 2026-12-14 „meine Welt soll genauso aussehen wie hier“)
- Anordnung `scene` (designs.py `LAYOUTS`, Synonyme painting/illustration/resim ...): `figures.scenery` = EIN gemaltes Bild ist die ganze Welt, `world.spots`
  [{x,y} in Prozent, max. `SPOTS_MAX`, Pflicht >= 2, erstes = wichtigstes]. App `ownScene`: aussen Firma k an Platz k (Schild `sceneTag`, Pins), innen Leitung an
  Platz 0, Abteilung i an Platz i+1, Tauben per `ownRoutes(pos,null,true)` auf gestrichelten Boegen `.own-sroute`. Ohne Bild/Plaetze faellt `ownSet` auf grid zurueck.
  Deckende grosse Bilder speichert `_raster_png` als JPEG (`JPEG_QUALITY`), wenn PNG zu gross waere; `clean_raster` liefert dann `data:image/jpeg`.
  `ottoman-city.json` = scene mit `generators/assets/ottoman-panorama.jpg` (aus ABIs ZIP), die Iso-Stadt liegt in `ottoman-city-iso.json`. Gebaeude wachsen im Bild nicht sichtbar.

## Drehen/Neigen eigener Welten (Wunsch ABI 2026-12-19)
- `world.view` {rotate, tilt} (`DS.VIEW_OPTIONS`, `_clean_view`, nur `true` gespeichert, altes `zoom` ignoriert), world.json `view` (Synonym camera), Haken `q_rotate`/`q_tilt` (Nur hochladen) und `wv_*` (Abschnitt 10), Standard aus.
  App: `hubCamAllow`/`hubCamEff` nur fuer `HUB.world==='eigen'` (`OWN.view`), Knoepfe per `#app.cam-norot/.cam-notilt` versteckt. Zoomen immer an, keine Option. Tests `tests/test_welt_ansicht.py`.
- Gekaufte im Grafik-Menue (Wunsch ABI 2026-12-19): Portal `instance-designs` liefert `owned` (eigen oder Lizenz), App `loadOwned` (alle 120 s, nur Cloud) fuellt `#gOwned`
  (nicht aktive Welten + Gruppe „Your looks“), Klick -> `/api/designs/select`. `#btnDesign`/`#btnShop` aus der Seitenleiste entfernt, Design/Shop nur im Profilmenue. `#btnLogout` (Seitenleiste) nur noch ohne Konten (`!S.info.accounts`), sonst Abmelden nur im Profilmenue (Wunsch ABI 2026-12-19). Tests `tests/test_gekaufte_im_menue.py`.

## Visuelles Grundprinzip aller Welten (verbindlich, ABI 2026-12-14)
- `docs/visuelles-grundprinzip.md`: jede CASORIX-Welt ist EINE zusammenhaengende, organische Landschaft (wie ein Aufbauspiel), nie Kacheln,
  Bildkarten im Raster oder schwebende Gebaeude; klare Groessenstufen, lesbar auf jeder Zoomstufe, Kooperationen als bewegte, zum Thema passende Boten.
  Gilt themenunabhaengig fuer alle kuenftigen Welten. Umgesetzt bisher nur fuer Anordnung `row` (`ownIso` + `ownLand`, organischer Umriss `ownBlob`,
  Hafen an der Kueste); circle/grid/tree/network zeichnen noch Bilder auf einer Kulisse.

## Pflicht bei jedem Merge
- Nach jedem Update die README aktualisieren: Die Tabelle „Was passiert, wenn etwas fehlt“ im Abschnitt Betrieb bekommt eine Zeile für jede neue oder geänderte Datei, jeden Schlüssel oder jede Abhängigkeit. Der Besitzer verlangt das ausdrücklich.
- Jede neue oder umbenannte Umgebungsvariable kommt mit Kommentar und sicherem Platzhalter (nie echte Werte) in `.env.example` (Cloud-Betreiber: `deploy/cloud/env.example`). `tests/test_env_example.py` vergleicht alle `os.environ.get`/`_env`-Namen im Code damit; rein interne Namen stehen dort in `INTERN` (Wunsch ABI 2026-11-22).
- Jeden Text (README, Anleitungen, Antworten im Thread) vor dem Merge oder Senden auf Rechtschreibfehler prüfen. Der Besitzer verlangt das ausdrücklich.
- Die README gibt es in sechs Sprachen, je eine Datei: `README.md` (Deutsch, Hauptdatei), `README.en.md`, `README.tr.md`, `README.sr.md`, `README.bs.md`, `README.hr.md`. Jede Änderung an der README wird in allen sechs Dateien gleich umgesetzt (gleiche Abschnitte, gleiche Tabellen, gleiche Zeilen für „Was passiert, wenn etwas fehlt“). Alle Sprachdateien verlinken oben die anderen. Nach der Übersetzung auf Rechtschreibung prüfen und Anker-Links kontrollieren.
- Nur die README wird übersetzt. Dashboard, Oberfläche und Anleitungen in `docs/` bleiben Deutsch bzw. unübersetzt.

## Claude-CLI-Anmeldung
- `claude_oauth_token()` liest `tokens/claude-oauth-token.txt` (`PCL_TOKENS_DIR`), sonst `CLAUDE_CODE_OAUTH_TOKEN`; `_call_llm` gibt es per
  `_run_cli(extra_env=...)` NUR an Programme `claude*` weiter (`_run_cli` filtert sonst alle `*_TOKEN`). Anmeldefehler (`_CLAUDE_AUTH_RE`) ->
  `CLAUDE_LOGIN_HINT` + Telegram max. alle 6 h; Token-Datei aelter als 335 Tage -> Telegram taeglich. Skripte `deploy/claude-erneuern.sh`,
  `deploy/windows/claude-erneuern.ps1` (claude setup-token, Token unsichtbar einlesen). Doku `docs/claude-anmeldung.md`, Test `tests/test_claude_anmeldung.py`.
- Dateiansicht (`showFiles`): Dateien nach Ordnern der ersten Ebene gruppiert, Kästchen je Datei/Ordner + „Select all“ → `POST /api/projects/<id>/files/delete` {paths} (`delete_project_files`, keine Dot-Pfade, leere Unterordner weg); „🧹 Empty folder“ → `POST …/files/clear` {folder, confirm:true} (`clear_project_folder`, nur erste Ebene, Dot-Dateien bleiben).

## Windows-Voraussetzungen (2026-11-06, Wunsch ABI)
- `voraussetzungen.py` (nur Windows): `teile()` = Liste aller Zusatzprogramme mit `da()`/`install()` (winget, pip im venv, Downloads nach `tools/`).
  NIE ohne Rueckfrage installieren (`frage`: j/n/a/x). `install.ps1` ruft es ohne Option (fragt alles), `casorix-start.bat` mit `--start`
  (eine Frage, 20 s, Standard n, damit der Autostart nie haengt; mit n Abgelehntes in `.voraussetzungen-nein`). `--liste` zeigt nur.
- `win_pfade.erweitern()` (Import in agent_tools) liest PATH aus der Registry neu und haengt bekannte Ordner an (WinGet Links/Packages,
  Tesseract, Git\bin, .cargo\bin, npm, JDK, Ruby, Lua, tools\poppler), setzt TESSDATA_PREFIX auf tools\tessdata. Tests `tests/test_voraussetzungen.py`.

## Portal, Plattform und Design-Shop (Cloud-Repo, Wunsch ABI 2026-11-12/13, Doku `docs/cloud-modus.md`)
- `portal.py` (eigener Dienst `casorix-portal`, eigene DB `PORTAL_DB`): Einrichtungsassistent `/setup` (Einrichtungscode im Log), Startseite mit Preisen (`plans.py`, Platzhalterpreise),
  Kundenkonten, `/account`, Betreiberbereich `/admin` (+ `/admin/payments`, `/admin/designs`). `portal_mail.py` testet SMTP/IMAP. Tests `tests/test_portal.py`, `test_zahlung.py`, `test_designs.py`, `test_verwalter.py`.
- Eine Instanz je Kunde: `verwalter.py` (Docker-Socket, nur internes Netz, Token aus `PCL_SECRET_KEY`, baut Container-Einstellungen selbst, nur Label `c<Zahl>`), `docker_api.py`, `instances.py` (Client + Schluessel-Ableitung).
  Instanz legt das Konto beim Start aus `PCL_OWNER_*` an (`seed_owner`). Firmenlimit `firm_limit()` aus `PCL_PLAN_KEY` (`plans.py`), nur Cloud.
- `firmenpost.py` + Recht `mail`: lesen per IMAP, Antworten nur als Entwurf (`approvals.kind='mail'`), Mailtext = nicht vertrauenswuerdige Daten. Benachrichtigung per E-Mail statt Telegram (`notify_mail`).
- Design-Studio (Wunsch ABI 2026-12-04: Kunden bauen Welten ohne Code, schreiben Texte, verkaufen im Shop): `/account/designs/studio` im Portal, nur Formular ohne Skript
  (CSP der Designseiten), Vorlagen = `design-shop/catalog/*.json` (Beispiel `tree.json`), `studio_state` (Code-Ansicht als Grundlage, Formularfelder darueber, Farbe nur bei
  Aenderung gegenueber `o<modus>_<var>`), `studio_mock` = Vorschau dunkel/hell wie `applyDesign`, Einreichen ueber `submit_design` (gleich wie Hochladen). Anleitung `docs/kunden-anleitung-design-studio.md`, Tests `tests/test_design_studio.py`.
- Welt-Paket (ABI-Wahl 2026-12-04 „nur aus Daten“, kein Code): Feld `world` im Design (`DS.clean_world`: `LAYOUTS` orbits/grid/tree/network, `FIGURES` lead/team/member
  Pflicht + messenger/scenery per `clean_svg`, `MOTIONS`, `WORDS` max. 24 Zeichen ohne Links), `MAX_JSON` 500 KB, Pruef-KIs lesen es mit. Studio Abschnitt 10 + `studio_world`.
  Instanz: `applyDesign` -> `ownSet` (Menue „✨ <world> (all companies)“ per textContent), `HUB_DRAW.eigen` = `hubOwn`/`ownFirm`/`ownRoutes` (Bilder nur als `<image>` data-URL,
  Bewegung orbit ueber HUB.mv/HUB.moons, spin/pulse/sway per CSS, aus bei motionOff), Innenansicht ueber `hubBase()` (orbits->kosmos, network->molekuel, sonst stadt).
- Wachstum nach Punkten (Wunsch ABI 2026-12-04, Hafenwelt + „Setzling -> Wald“): `world.levels` (max. `LEVELS_MAX` 6, aufsteigend, optional `figure` = ersetzt
  die Leitung auf dieser Stufe) und `world.buildings` (max. 32: name/points/place aus `PLACES`/size `SIZES`/count/sectors aus `DS.SECTORS` = `RL.SECTORS`/figure),
  Anordnung `harbour`, Bild `ground` (unter jeder Firma, gestreckt), Bewegung messenger `dock` (Pause an beiden Enden, `m.dock` in `hubAlong`). Instanz: `ownLevel`/
  `ownBuilt` nur aus `f.points` + `f.sectors` (`firms_overview` liefert `sectors` aus dem Verzeichnisprofil), `ownBuildings` feste Plaetze, KEIN Zufall;
  Bauanimation `.own-build` nur fuer Schluessel, die nicht in localStorage `hs-ownbuilt:<welt>` stehen (erster Besuch ohne Animation). `ownCard` im Infofenster.
  Studio Abschnitt 11 (`_studio_growth`, Zeilen `lv_*`/`b_*`, `b_rows`), Vorschau-Tabelle `studio_growth_preview`. Beispiele `harbour.json`, `tree.json`.
  SVG-Attribut `role` nur img/presentation/none (Grafikprogramme setzen es).
- Shop wie ein Marktplatz (Wunsch ABI 2026-12-07, „wie TradingView/MetaTrader“, keine toten Links): `/designs` hat oben immer „Upload your world“ (`/designs/upload`:
  angemeldet -> Studio, sonst `/login?next=/account/designs/studio`; `/register` folgt dem Cookie `pcl_next`), Filter `?kind=all|worlds|looks` (`design_is_world`),
  leerer Shop = „The shop is being built up“ + Zahl wartender Einreichungen, Abschnitt `#how`. `error_page`/`http_error`: freundliche Fehlerseiten (Admin per `page`,
  `/api/`+`/hook/` JSON, Weiterleitungen unveraendert). Handy: `.mnav` zeigt Platform/Pricing/Designs/Companies. Test `tests/test_shop_upload.py` (Link-Crawler).
- „Nur hochladen“ (Wunsch ABI 2026-12-04, Laien): Kasten oben im Studio, `act=quick` -> `studio_quick`/`_quick_files` (SVGs oder ZIP nur im Speicher, nur .svg,
  Groessen vor dem Lesen, Basename, max. `AUTO_MAX_FILES`) -> `DS.auto_world` (Rolle aus Dateinamen `AUTO_ROLES` en/de/tr, Stufen nach Nummer mit `AUTO_POINTS`,
  eigenes Leitungsbild = letzte Stufe, Rest = Gebaeude, Layout aus `AUTO_LAYOUT_HINTS`, Haken Bewegung an/aus). Gleiche Dateien = gleiche Welt.
- PNG in Welten (Wunsch ABI 2026-12-07, Karte „SVGs plus PNG-Upload“): `DS.clean_picture` = SVG (Positivliste) ODER `clean_raster` (Magic Bytes `raster_kind`,
  Pillow neu gerechnet nach RGBA ohne Metadaten, `RASTER_SIDE` 768 / `RASTER_SIDE_BIG` 1600 fuer scenery/ground, immer PNG, `RASTER_OUT_MAX` 1,6 MB, `_raster_png` per
  lru_cache, weil die Instanz vor jeder Auslieferung neu prueft). Nur Welt-Bilder, Logo/Hintergrund bleiben SVG. `MAX_JSON` zaehlt ohne data-URLs, `MAX_TOTAL` 15 MB.
  Pruef-KI bekommt `DS.strip_rasters` (Hinweis statt base64), Betreiber sieht die Bilder in `/admin/designs` (`design_rasters`). Studio `_pic_upload`, Code-Ansicht
  per `_studio_rasters` mit der neu gerechneten Fassung, „Nur hochladen“ nimmt .png/.webp/.jpg (ZIP max. 15 MB). App: `svgUrl` reicht `data:image/png;base64` durch. Tests `tests/test_welt_png.py`.
- KI-Bildpakete (Wunsch ABI 2026-12-08, Ottoman-City-ZIP von ChatGPT mit PNGs auf weissem Grund + erfundenen JSONs): `QUICK_ZIP_MAX` 50 MB (`MAX_CONTENT_LENGTH` 52 MB),
  `RASTER_IN_MAX` 12 MB, `_raster_png` verkleinert zu grosse PNGs stufenweise (4/5) bis `RASTER_SIDE_MIN` statt abzulehnen, `DS.cut_plain_background` stellt
  Figuren/Gebaeude auf einfarbig hellem Grund frei (nur in `auto_world`, nie scenery/ground), `AUTO_SKIP` (preview/cover…), palace/saray -> lead, bazaar/markt -> team.
  Echtes Schema fuer KI-Auftraege: `docs/welt-schema.md` (kein Layout `city`, keine Dateipfade, Bilder als data-URL). Tests in `tests/test_welt_png.py`.
- Innenansicht eigener Welten (Wunsch ABI 2026-12-07: „nur das zusaetzliche Organigramm muss weg, die Stadt waechst, ich klick mich rein und sehe zu“):
  `hubInsideOwn(f)` zeigt dieselbe Firma per `ownFirm(f,true)` gross (Namen, Klick ueber data-agent/data-dep, Leitung data-dep=-1), Zeile Stufe/Punkte/Gebaeude, KEIN `hubOrgChart`.
  Haeuser eines Viertels ohne die Teamleitung selbst (sonst doppelter Name).
- Vorlage `design-shop/catalog/ottoman-city.json` (Wunsch ABI 2026-12-07: osmanische Hafenstadt, Layout `harbour`, Bote = Kayik mit Brieftauben, Bewegung `dock`) wird von `design-shop/generators/ottoman_city.py` erzeugt (reines SVG, Licht von links oben, Kulisse nur grosse Formen, weil die App sie stark vergroessert).
- Iso-Stadt fuer Anordnung `row` (Wunsch ABI 2026-12-14 „Uebersichtlichkeit, wie ein historisches Aufbauspiel“): `ownFirm` -> `ownIso` (Kacheln `ISO` 2:1, `isoP`,
  Bloecke `ISO_SLOTS` je `ISO.B` Kacheln: Mitte Palast = Leitung, dann je Abteilung ein Block (Gebaeude hinten, Haeuser auf `ISO_HOUSE_CELLS`), dann Wachstum 9 je Block,
  Strassen = Rand jedes Blocks, Platte mit Rand in Firmenfarbe = eigener Stadtbereich, Zeichnen nach Tiefe gx+gy). Beschriftung nur als Schilder `ownTag` in eigener Ebene
  (`ownTagFit` misst, `ownTagDeclutter` blendet Ueberlappende aus: Firma > Abteilung > Haus), Groesse `--lzt`, Zoomklassen `zoom-far/mid/near` an `#world` (applyView).
  Kulisse aller eigenen Welten gedaempft (`.own-scenery` + `.own-veil`). Boten fliegen bei `row` im Bogen ueber die Daecher (`.own-fly`). Klick auf ein Gebaeude aussen =
  `hubEnter(firma, abteilung)`. Hub-Zoom bis 0,1. Ottoman City: Bote = Brieftaube, Kulisse ruhiger (Generator).
  Gemeinsame Landschaft (Wunsch ABI 2026-12-14 „Staedte als Teil der Landschaft“): `ownLand(box, plates, paare)` statt Kulissenbild bei `row` (aussen und innen):
  Wiesen, Huegel, Felder, Baeume (feste Saat, nie auf Staedten), Fluss zwischen zwei Spalten mit Bruecken, Kueste unten, Feldwege zu Nachbarn rechts/unten ohne Partnerschaft. `ownIso` liefert `plate`.
  Kopfsteinpflaster und Pferdewagen (Wunsch ABI 2026-12-14): Partner (`links`) verbindet `ownRoadPts` (Tor `ownGate` auf dem Plattenrand -> Kurve, 33 Punkte) als Pflasterstrasse
  (`.own-cob`, Muster `#ownCobbleL` in `HUB_DEFS`, Bruecken mit Gelaender), darauf `ownCartSvg` (App-eigenes SVG, Halt an beiden Toren per `dock`) vor den Tauben in `HUB.tr`.
  Stadtstrassen innen mit Muster `#ownCobble`, Platte laeuft per `.own-plotfade` aus, Gaerten/Baeume am Stadtrand, keine Baeume auf Strassen.
- Welten einreichen/Pruefkette (Fehler + Wunsch ABI 2026-12-13): Werkzeug >= 3.1 begrenzt Formular-Textfelder auf 500 KB -> Welten mit PNGs gingen mit 413 verloren.
  `_body_limit` setzt `request.max_form_memory_size = DESIGN_FIELD_MAX` NUR fuer `DESIGN_FORM_PATHS` (/account/designs[/studio], /admin/designs).
  Pruefkette `DR.review_chain(design, KI1, KI2)`: KI 1 (`review_*`) Sicherheit, nur bei pass KI 2 (`review2_*`, `same_ai` = anderes Modell Pflicht) Sicherheit + Falschaussagen;
  ohne KI 2 -> `needs_ai`. Wechsel auf `ai_pass` -> `notify_design_green` (Mail an Betreiber, ohne Inhalt). Live NUR per Approve. `/admin/designs`: beide KIs, Kette erklaert,
  „Add a world or design yourself“ (JSON/Datei/Bilder-ZIP, owner 0 = „CASORIX“, `design_owner`, gleiche Kette), Bericht je KI (`design_report`).
  Musteranleitung `/designs/guide` (+ `example.json` = `GUIDE_EXAMPLE`, aus den Listen in designs.py gebaut): keine JSON noetig, Dateinamen, Text fuer ChatGPT/Canva, JSON fuer Programmierer, haeufige Fehler.
  Studio sagt nach Bauen/Vorschau „Not submitted yet“. Tests `tests/test_pruefkette.py`, `tests/test_welt_png.py`.
- Welten vom eigenen Agenten (Wunsch ABI 2026-12-15, Firmenwissen `welt-auftrag-casorix-agent.md` im Projektordner von ABI): `PLAN_TOP` kennt `spots`
  (Synonyme places/hotspots/positions/slots/pins), `parse_plan` laesst ungueltige Plaetze mit Hinweis weg, `auto_world` uebernimmt sie und waehlt ohne `layout`
  bei >= 2 Plaetzen `scene`. Werkzeug `world_package` (agent_tools, Recht `write_files`): Ordner erste Ebene (keine Dot-/input-Pfade, Grenzen wie `_quick_files`)
  -> `DS.parse_plan` + `DS.auto_world` -> `output/<ordner>.zip`. Hochladen/Freigabe bleibt beim Besitzer. Tests `tests/test_welt_paket.py`, Doku `docs/welt-schema.md`.
- Einstelldatei `world.json` im Bilder-ZIP (Wunsch ABI 2026-12-13, Karte „Ja, mit Bewegung je Gebaeude“): `DS.PLAN_NAMES`, `parse_plan` (streng: `PLAN_TOP`,
  `pictures` {Dateiname: {role aus `PLAN_ROLES`, Felder je Rolle `PLAN_PIC`}}, nur Dateinamen ohne Pfad, max. `PLAN_MAX`), `auto_world(..., plan=)`: genannte Bilder
  nach Datei, Rest nach Dateinamen; nennt die Datei Stufen/Gebaeude, kein automatisches Wachstum (kein „Capital“/Quarter/Edge). Neues optionales Gebaeudefeld
  `motion` (`BUILD_MOTIONS` none/spin/pulse/sway, nur gespeichert wenn gesetzt), App `OWN.build[].anim` -> `.own-<m>` in `ownBuildings`, Studio `b_motion_<i>`.
  `_quick_files` liefert (bilder, probleme, plan). Anleitung `/designs/guide` (#settings, #alive mit Beispielen je Welt, `GUIDE_PLAN` + `/designs/guide/world.json`),
  Shop-Karte „For designers“. Tests `tests/test_world_json.py` (ganzer Weg bis `/api/instance-design`).
- EINE Begriffsliste (Wunsch ABI 2026-12-13: „einheitliche, eindeutige Begriffe, keine spezifischen, leichter fuer Laien“): `designs.py` `LAYOUTS` circle/grid/tree/network/row,
  `ROLES`, `MOTION_TXT` none/spin/pulse/sway/circle/travel/pause (`MOTIONS` je Rolle), `PLACES` back/left/right/front/edge/ring, `SIZES` small/medium/large, `WORDS`.
  Gespeichert wird nur noch in diesen Begriffen; `SYNONYMS[art]` ordnet andere Woerter (alte Namen orbits/harbour/orbit/dock/water/s/m/l, Chatbot-Woerter wie city/assets/caravan)
  genau EINEM Begriff zu, `term(art, wort)`. `clean_world` (Design-JSON) ordnet zu, bleibt aber streng bei Unbekanntem; `parse_plan(text, notes)` (world.json) ist nachsichtig:
  zuordnen oder weglassen, Hinweise in `notes` (Studio-Kasten „How CASORIX read your settings file“ ueber `g.term_notes`), Fehler nur bei unlesbarer Datei. Listen als `assets`
  [{file, type}], Pfade -> Dateiname, Dateinamen gross/klein egal. App `ownSet` uebersetzt per `OWN_TERM`/`ownMot` auf die internen Zeichen-Namen. Anleitung `/designs/guide#terms`
  (`guide_terms`, aus designs.py gebaut). Tests `test_begriffe_eindeutig`, `test_andere_woerter_eindeutig_zugeordnet` in `tests/test_world_json.py`.
- Pruef-KIs aus der Anbieterliste (Wunsch ABI 2026-12-13: „Gemini oder Grok oder was anderes“): `PROVIDERS`/`CLOUD_EXCLUDED` liegen in `anbieter.py` (reine Daten, app.py
  importiert nach `load_env()`), Portal `REVIEW_PROVIDERS` = alle mit https-`url` und kind openai/anthropic/responses, ohne `CLOUD_EXCLUDED`/mock/Vertex/Azure/Bedrock,
  dazu `custom` (eigene OpenAI-kompatible Adresse; alte Einstellung openai+base wird so gelesen). `DR.review` nutzt `kind`/`url`/`auth`, `DR._post` nur https ohne Redirects,
  `DR.list_models` = Modellliste wie im Agentenfenster (Knopf `load`, Auswahl `pick`). `DR.same_ai` vergleicht `model_core` (ohne Anbieter-Vorsatz/Datum), auch ueber
  Anbieter hinweg. Anbieterwechsel ohne neuen Schluessel loescht den alten. Tests in `tests/test_pruefkette.py`.
  Rueckmeldung (Wunsch ABI 2026-12-13): Meldungen stehen OBEN (`note`), Speichern meldet je KI `review_summary` (Anbieter, Modell, Schluessel maskiert, ready/fehlt).
  Gespeicherte Schluessel nur per `masked` (erste 6 Zeichen + Punkte, unter 16 Zeichen ganz verdeckt) als Platzhalter + `stored_hint`, nie als `value`; auch Stripe/Social.
  `run_review` liefert den Berichtstext, „Run AI check“ meldet Status + Bericht und markiert die Zeile (`g.checked`).
  Fehler nennen die KI (`_named`) und bei HTTP-Fehlern Status + Erklaerung `HTTP_HINTS` + Anbietertext ohne Schluessel (`http_reason`). Speichern prueft das Modell gegen
  die Live-Liste (nur Hinweis). Gemini laeuft bei den Pruef-KIs ueber die eigene Schnittstelle (`kind` gemini, `GEMINI_NATIVE`, `x-goog-api-key`, `maxOutputTokens` 4096 wegen
  Denk-Tokens), weil neue Schluessel „AQ.“ am OpenAI-kompatiblen Weg mit Bearer scheitern (ABI 2026-12-13). Agenten in app.py nutzen weiter den OpenAI-kompatiblen Weg. Die Modellliste der Agenten (`list_models`) holt Gemini seit 2026-12-15 ebenfalls nativ (`models_native`, `GEMINI_MODELS_URL`, `x-goog-api-key`, nur `generateContent`), weil sie mit „AQ.“-Schluesseln leer blieb.
- Betreiber-Dashboard `/admin` (Wunsch ABI 2026-12-13: „Nachrichten auf /admin hinterlassen, dort bestaetigen, aufgeraeumt“): Kacheln (wartet auf Freigabe, in Pruefung,
  live, Bewertungen, Kunden, Pruef-KIs x von 2, Stripe), Kasten „Waiting for your approval“ (alle `ai_pass` mit Vorschau, PNGs, Bericht) -> `POST /admin/decide`
  (Betreiber + CSRF, Meldung nur feste Texte `DASH_DONE`), „Needs your attention“, „Areas“, Kunden/Einstellungen in `<details>`. `design_decide` = gemeinsame
  Freigabe/Ablehnung fuer Dashboard und /admin/designs (bedingtes UPDATE, Audit `design_approved`/`design_rejected`, Grund `designs.reason` per `clean_reason`).
  Gruen-Mail an den Betreiber verlinkt `/admin`. Designer bekommen ihren Stand (Wunsch ABI: per Mail und im Kundenbereich): `CUSTOMER_STATUS` (nie KI-Bericht),
  `notify_designer` bei ai_pass/ai_fail (nur beim Wechsel)/approved/rejected (+ Grund), nur bestaetigte Konten mit Mailserver; `/account` zeigt „News about your uploads“
  + „My designs (n new)“ (`design_news`, `designs.cust_seen` wird beim Oeffnen von /account/designs gesetzt). Tests `tests/test_admin_dashboard.py`.
- Dashboard Ja/Nein fuer ALLE Einreichungen (ABI 2026-12-13, #5 hing mit ReadTimeout unsichtbar): „Waiting for your decision“ = `ai_pass` + `OVERRIDE_FROM`
  (review/needs_ai/ai_unknown/ai_fail) via `dash_card`; `approve_anyway` nur mit Haken `confirm` + Warnung `OVERRIDE_HTML` (Audit `design_approved_without_ai`,
  Serverregeln `DS.validate` laufen trotzdem), `recheck` startet `run_review` im Hintergrund. „Latest submissions“ (`dash_recent`, auch zurueckgezogene).
  `DR._post` versucht bei Timeout/Verbindungsfehler genau einmal neu (`RETRY_WAIT`), Kette 180 s je Aufruf. PAGE-CSS: `.box` ohne Ueberlauf, Tabellen scrollen (Handy).
  Ablehnen = `REJECT_DAYS` 14 Tage (`designs.delete_after`), Kunde sieht Frist + „Send a changed version“ (`/account/designs/<id>/resubmit`, gleiche Zeile, Kette neu;
  auch nach `ai_fail`) und `/account/designs/<id>/download`. `design_cleanup` (bei /admin, /account, /account/designs, max. alle 10 min) erinnert einmal ab
  `REMIND_DAYS` 7 vor Ablauf (Mail) und loescht danach, ausser es gibt Lizenzen/Verkaeufe (Audit `design_deleted_after_reject`).
- Welt aussuchen (ABI 2026-12-13 „Ich kann es nicht aussuchen“): `showDesigns` + `#btnDesign` waren seit #40 weg (Profilmenue „Choose design“ lief ins Leere), wieder da,
  `#btnDesign` sichtbar mit `cloud_mode`. Liste zeigt Welten (`world` = Name im Menue, `mine`), „Use this world“ schaltet um und oeffnet die Welt. `may_use_design`: eigene
  freigegebene Designs immer (auch Starter), sonst Lizenz/Tarif wie bisher. Shop `/designs/<id>`: „Use this world“ + `WORLD_HOWTO` (MODERN → ✨ Name), `/use` fuehrt zurueck
  auf die Seite. Instanz holt das Design alle 120 s (Cache 60 s) und beim Zurueckkehren in den Tab; neue Welt im Menue -> Toast. Kein refresh-instances noetig. Tests `tests/test_welt_aussuchen.py`.
- Welt erschien trotz Auswahl nicht (ABI 2026-12-13): Kunden-Instanzen liefen auf altem Image (kannten Begriff `row` noch nicht) und `/api/design` schwieg bei Fehlern.
  Jetzt: Verwalter `auto_refresh` (im 5-min-Takt vor `reconnect_peers`, `D.image_id`, `PCL_AUTO_REFRESH` Std. 1) setzt Instanzen mit altem Image per `refresh_image` neu auf.
  Instanz `/api/design`: prueft nur bei neuer Portal-Antwort (sha256), ETag + `no-cache` (Browser laedt 8-MB-Welten nicht alle 2 min neu), `name` = Shop-Name fuers Menue
  (`ownSet(w, title)`, Portal `world_name` = Designname), Fehler in `_design_cache["err"]` -> `/api/design/state` -> Warnkasten im Design-Fenster. Tests in `tests/test_welt_aussuchen.py`.
- Stufe-1-Paket (Wunsch ABI 2026-12-14, Stufenplan bis 10 Mio Kunden, Doku `docs/cloud-modus.md`): Verwalter nimmt neue Kunden bis `PCL_HOST_MEM_MAX` (80 % Speicher aus `/proc/meminfo`, 507 sonst),
  `VERWALTER_MAX` Std. 0; Docker-Netze voll -> 507 mit Hinweis auf `deploy/cloud/docker-netze.sh` (daemon.json default-address-pools /24). `auto_refresh` in Stufen (`_batches`, `healthy`,
  `ROLLOUT`, `PCL_CANARY_WAIT`), `backup_all` sichert auch das Portal-Volumen (`portal_volume`, `PCL_PORTAL_BACKUP`), `GET /capacity`. Portal `watch_tick`/`_watch_loop` (`PCL_WATCH_MINUTES`) -> Dashboard + Mail.
  `server.py` = waitress fuer app.py/portal.py (`PCL_WSGI`, `PCL_HTTP_THREADS`). `notify_mail` ueber das eigene SMTP des Kunden (`FM.can_send`). Kopie ausser Haus `deploy/cloud/backup-offsite.sh` (restic, `OFFSITE_*`). Tests `tests/test_stufe1.py`.
- „The design service is not reachable“ (ABI 2026-12-14, Instanz hs-c4 nach Netz-Umbau): `_portal_call`/`api_design` nennen jetzt den Grund (`portal_reason`: Name unbekannt im
  Instanznetz / abgelehnt / Zeitueberschreitung / HTTP-Status, Host ohne Token) und loggen ihn. Verwalter `repair_networks` (5-min-Takt) setzt Instanzen, deren
  `HostConfig.NetworkMode` nicht `hs-net-<label>` ist, per `refresh_image` neu auf. `doctor.sh` prueft je `hs-c*` per `docker exec`, ob das Portal erreichbar ist.
- Portal nach start.sh unbekannt (ABI 2026-12-14, hs-c4 „Name or service not known“, mit echtem Docker 29 nachgestellt): compose legt Portal/Caddy NEU an, der neue Container
  haengt nicht in den hs-net-*-Netzen, und der Verwalter startet oft vorher. Peer-Wache `_peer_loop`/`watch_peers_once` (`PCL_PEER_WATCH` 15 s, nur bei neuer Container-ID/StartedAt
  -> `reconnect_peers`), `_reconnect_loop` verbindet zuerst. `D.connect(net, c, aliases)`: „already exists“ zaehlt nur, wenn `_endpoint_ok` (aktueller Container mit allen Namen),
  sonst loesen + neu. `netz.portal_alias` = Host aus `PORTAL_INTERNAL_URL` (ABIs .env hatte `local.casorix-portal`; jeder gueltige Name ausser IP) als Alias des Portals im Instanznetz. `instance_lock` (RLock + flock `PCL_VERWALTER_LOCK`) um
  `refresh_image`/`change_plan`, `D.remove` wartet bei 409 bis 30 s. `doctor.sh` nennt den Namen und haengt das Portal selbst ein. Tests in `tests/test_welt_aussuchen.py`, `tests/test_netz_je_instanz.py`.
- `stripe_api.py`: Webhook-Signatur, Kasse (Abo und Einmalzahlung), Kundenportal. `designs.py` (nur Daten, strenge SVG-Positivliste), `design_review.py` (Pruef-KI, nur klares pass), Freigabe nur nach `ai_pass`.
- Offen: Welten mit Code (Stufe 3), Stripe Connect/Auszahlung, Steuern, Pro auf eigenem Server, Domain->Container fuer Firmen-Webseiten, Backups der Kundenvolumen, Passwort vergessen. Alles nur gegen Fakes getestet.

## GitHub-Werkzeug fuer Firmen (Cloud-Repo, Wunsch ABI 2026-11-17, Doku `docs/cloud-modus.md`)
- `github_repo.py` (GH) + Recht `github` (Standard aus, nicht in `RECRUIT_PERMS`): Repository des Kunden NUR ueber api.github.com (keine Shell, nichts wird ausgefuehrt, `allow_redirects=False`).
  Schluessel `GITHUB_DEV_TOKEN`/`GITHUB_DEV_REPO` (KS-Gruppe „GitHub development“), genau EIN Repo, der Agent waehlt nie ein anderes.
- Lesen sofort (`files/read/get/branches/ci`), `push/pr/merge` immer `approvals.kind='github'` (`github_tool`, Ausfuehrung `github_run` im Thread): nur Zweige `casorix/…` (`AGENT_PREFIX`), nie Haupt-/Standardzweig/geschuetzte Namen,
  nie CI-/Git-Dateien (`CI_NAMES`, `.github/`, `.git*`), Geheimnis-Sperre (`find_secret`), Datei-Hash wird nach der Freigabe geprueft, Merge nur fuer eigene PRs (`merge_check`: kein Fork, `casorix/`, Standardzweig) mit gruenen Pruefungen (`ci_state`), vor der Anfrage UND vor dem Merge, nur fuer den freigegebenen Stand (`sha`). Tests `tests/test_github.py` (GitHub-Attrappe). Weg B (Sandbox) erst mit Webserver.

## Firmenverzeichnis mit Rangliste (Cloud-Repo, Wunsch ABI 2026-12-04, Entwurf `docs/punkte-rangliste-entwurf.md` auf Branch `design/punkte-rangliste`)
- Paket F1: `rangliste.py` (RL, reine Hilfen fuer Instanz UND Portal: `SECTORS`/`LANGS`, `clean_text` ohne Steuer-/Formatzeichen, `clean_profile`, `clean_website`
  nur https, `logo_png` = Logo neu als PNG max. 256 px, `listing_token` Zweck `listing-v1`, `named_host_url` = keine IP/localhost/Port-Adressen anzeigen; `LANGS`/`COUNTRIES`/`COMMON_LANGS` aus `laender.py` = reine Daten, 184 Sprachen ISO 639-1, 250 Laender ISO 3166-1 + XK, Wunsch ABI 2026-12-04; UI Sprachen als Chips + Auswahlliste, Land als Auswahlliste; Portal-Filter Sprache/Land zeigt nur vorhandene Werte). Instanz: `settings listing:<pid>`, `/api/projects/<id>/listing`,
  `listing_sync` meldet die VOLLE Liste eingeschalteter Profile an `POST {PCL_PORTAL_URL}/api/instance-listing/<label>` (nur Cloud), nach Speichern, Logo,
  Stufenaufstieg, Projekt loeschen und Start. Portal: Tabelle `listings`, prueft alles erneut, Tarifgrenze `PL.firm_limit`, oeffentliche Seiten `/ranking`
  (Platz 1..N gesamt/je Branche, Suche, 50 je Seite), `/ranking/how`, `/firm/<label>/<pid>`, `/firm-logo/...`, CSP ohne Skripte, Titel maskiert.
  Nie veroeffentlichen: Aufgaben, Ergebnisse, Dateien, Kosten, Modelle. Tests `tests/test_rangliste.py`.
- Paket F2 Anfragen: Portal-Tabellen `requests` (sender, from_label/pid/name = gewaehlte eigene Firma oder „CASORIX customer <user>“, to_label/pid/customer,
  subject/body/wish/budget, status new|forwarded|replied|declined, reply) und `request_blocks`. Formular auf `/firm/<label>/<pid>` nur fuer angemeldete
  fremde Kunden (`request_block_reason`: bestaetigt, Konto aelter `PCL_REQUEST_MIN_DAYS` (14), nicht blockiert), `RL.clean_request`, Grenzen `RL.REQ`
  (10/Tag, 3 je Firma in 30 Tagen), Mail an den Besitzer OHNE Inhalt. `/account/requests` (Antworten/Ablehnen/Blockieren, `request_act`). Instanz holt
  per `RL.lead_token` (Zweck `lead-v1`) `GET/POST /api/instance-requests/<label>[/<id>]`; `/api/requests` + `/api/requests/<id>/forward|reply|decline`,
  UI `showRequests` (📨 Requests). Erst „Forward to CEO“ -> `request_forward` = Aufgabe beim `top_agent` mit `RL.request_task_text` (Datenblock, nicht
  `inbox_new_order`). Agenten sehen Anfragen nie vorher. Tests `tests/test_anfragen.py`.
- Paket F3 Monatswertung: `wertung.py` (WT, reine Rechnung: `WEIGHTS` Kunde 40/Abnahme ohne Nacharbeit 25/Zuverlaessigkeit 15/Reaktion 10/Aktivitaet 10,
  fehlende Teile anteilig verteilt; `count_month` (nur oberste Auftraege mit echter KI, gleicher Titel 7 Tage einmal, max. 10/Tag), `clean_stats`
  (Portal begrenzt), `reaction_share` (48 h), `rank` (gewertet ab `MIN_ACCEPTED` 3, sonst ohne Platz am Ende), `tally` (Medaillen)). Instanz:
  `listing_stats(pid)` -> `stats` {Monat: Rohzahlen} im Listing (aktueller + voriger Monat), Worker 0 meldet alle 6 h. Portal: `listing_stats`
  (festgeschriebene Monate nie mehr), `_listing_rows` = vorlaeufige Wertung des laufenden Monats, `rank_freeze_due` schreibt den Vormonat 24 h
  nach Monatsende (UTC) einmal in `rank_months`/`rank_frozen`. Kundenurteil kommt mit F4. Tests `tests/test_monatswertung.py`.
- Paket F3b Angebot/Auftrag/Rechnung: `auftrag.py` (AU, reine Hilfen: `clean_offer`, `clean_billing` (seller: IBAN mod 97, Kontoinhaber, USt oder
  Kleinunternehmer), `invoice_notes` (Reverse Charge EU/EU mit USt-Nr., Kleinunternehmer), `invoice_task_text` (Pruefliste), `sanitize_pdf` (pypdf:
  Seiten neu ohne /Annots /AA, Katalog ohne OpenAction/Names/AcroForm, max. 10 MB/50 Seiten)). Portal: `orders` (ein Auftrag je Anfrage, Stufen
  offered|offer_declined|ordered|delivered|accepted|invoiced|paid, Wechsel nur per `ex_n` bedingt/atomar, `account_order_act` prueft Seite + Stufe),
  `billing` (buyer bzw. `seller:<label>:<pid>`, neue IBAN mit Mail-Bestaetigung `/account/iban-confirm`, 48 h `seller_flag_until`), `/account/business`,
  Rechnung nur als Download (attachment, CSP sandbox), `invoice_reminders` (einmal nach Faelligkeit), `pay_record` (Zahlungsmoral, keine Sperre).
  Instanz: Knopf „Prepare invoice“ -> `invoice_task` (Aktion `invoice_data` beim Portal, erst ab accepted). Kein Agent kann anbieten/abrechnen/bezahlt
  setzen. CASORIX haelt kein Geld. Tests `tests/test_auftrag.py`.
- Paket F4 Kundenbewertungen: `bewertung.py` (BW, reine Hilfen: `clean_rating` 1-5 Sterne + Text max. 500, `clean_reply`, `clean_report` (`REPORT_REASONS`),
  `shrunk_mean` (+3 gedachte 3-Sterne-Bewertungen), `hold_reason` (gegenseitig bewertet / viele neue Konten in 7 Tagen), `SYSTEM`/`prompt` fuer die Pruef-KI).
  Portal: `ratings` (eine je Anfrage, status published|check|held|removed), `rating_reports`. Bewerten nur der Absender nach `paid`, 30 Tage, Konto
  bestaetigt + `req_min_days`, eine je Kunde/Firma/Monat (`rate_block_reason`, `rating_save`, Aktionen `rate`/`rating-reply` in `account_order_act`).
  Nur Sterne -> sofort sichtbar, Text -> `run_rating_check` (`DR.review_text`, nur klares pass veroeffentlicht, sonst held). Firma antwortet einmal.
  Firmenseite `_firm_ratings` mit Melden (`POST /firm/<label>/<pid>/report/<rid>`, jeder, 10/h je IP, Melder als IP-Hash). Betreiber `/admin/ratings`
  (freigeben, entfernen, Antwort entfernen, Meldungen schliessen, KI-Pruefung; alles im Audit). `_month_rank` fuellt `rating`/`n_ratings` (6 Monate).
  Tests `tests/test_bewertung.py`.
- Paket F5 Dateien zum Auftrag: `auftragsdateien.py` (OF, reine Hilfen: `KINDS` nur pdf/png/jpg/webp/txt/csv/md/json, `check_file` prueft Inhalt
  (Magic Bytes, PIL neu gerechnet ohne Metadaten, `PIXELS_MAX`, PDF per `AU.sanitize_pdf`, Text UTF-8 ohne Steuerzeichen, JSON gueltig), `room_left`
  (10 Dateien/50 MB je Seite), `STAGES` ordered|delivered). Portal: `order_files` (side buyer|seller), Aktionen `files`/`file-delete` in `account_order_act`,
  Download `/account/requests/<rid>/files/<fid>` (attachment, sandbox, nosniff), Instanz-API `GET/POST /api/instance-requests/<label>/<rid>/files[/<fid>]`.
  `_body_limit`: 1 MB je Anfrage ausser `BIG_BODY_PATHS` (Rechnung, Dateien; global 16 MB). Instanz: `request_files_in` (nur Kundendateien nach
  `input/from-requests/request-<id>/`, erneut geprueft) und `request_files_out` (vom Besitzer gewaehlte Projektdateien, nie `FILES_OUT_BLOCKED`
  input/handover/wissen, aufgeloester Pfad), beide nur per Klick (`/api/requests/<rid>/files-in|files-out`, UI `pickRequestFiles`). Tests `tests/test_auftragsdateien.py`.
  Stripe Connect/Gebuehr bewusst NICHT gebaut (ABI: keine Provision, CASORIX haelt kein Geld).
- Paket F6 Platz in der Leiste (Wunsch ABI 2026-12-04, ABI hielt „Level/Stage 1/5“ fuer die Bewertung): Portal `GET /api/instance-listing/<label>`
  (Token `listing-v1`, nur eigene Firmen: place/of/listed/sectors/stars/ratings/medals/path aus `_listing_rows`). Instanz `directory_status(pid)` liest
  nur den Zwischenspeicher `_listing_status` (Abruf im Hintergrund, `LISTING_STATUS_TTL` 600 s, nach `listing_sync` sofort neu), prueft jeden Wert
  (Zahlen, `clean_text`, Pfad-Muster, `named_host_url`), `api_growth` liefert `directory`. UI `renderDir` -> `#gDir` („🏆 Place 3 of 12 · ★ 4.5 (6)“,
  Link zur oeffentlichen Seite). Wachstumsleiste bricht um statt zu ueberlappen (`#growth.on` flex-wrap, `.g-stage` schrumpft nicht). Tests `tests/test_rangliste_status.py`.
- Offen (ABI): KI-Abos fuer bezahlte Arbeit an Dritte erst nach Pruefung der Anbieterbedingungen, keine Token-Funktionen bauen. Pakete F1-F5 gebaut.

