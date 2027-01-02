# CASORIX

🌐 Jezici: [Deutsch](README.md) · [English](README.en.md) · [Türkçe](README.tr.md) · [Srpski](README.sr.md) · [Bosanski](README.bs.md) · **Hrvatski**

**A WORLD OF POSSIBILITIES** · The operating system for intelligent companies.

Tim agenata umjetne inteligencije kao uređivač čvorova, samostalno hostan, dovoljno lagan za Raspberry Pi.
Napravite projekt, povucite agente na površinu, povežite ih (nadređeni → suradnik), postavite AI pružatelja, radne upute i prava po čvoru te dodijelite zadatke.

> Detaljne upute u `docs/` trenutno su napisane samo na njemačkom. Nazivi gumba i izbornika u aplikaciji ostaju na njemačkom.

## Instalacija

CASORIX je Python program (Flask + SQLite) i radi na više sustava. Više instalacija
može raditi paralelno; svaka ima svoje tvrtke i podatke.

| Sustav | Stanje | Upute |
| --- | --- | --- |
| Raspberry Pi / Linux (Debian, Ubuntu) | glavni sustav, puni opseg funkcija | dolje |
| Windows 10/11 | radi, bez `run_code`, izrada Rust programa samo bez izolacije preko prekidača, neke funkcije traže dodatne programe | [docs/windows.md](docs/windows.md) |
| macOS | testirano (radi) | dolje (ručno) |
| Vlastito računalo za slike (npr. stari laptop bez grafičke kartice) | besplatne slike s referentnim slikama za CASORIX | [docs/laptop-bildrechner.md](docs/laptop-bildrechner.md) |

Selidba s jednog računala na drugo: zaustavite CASORIX i kopirajte `data.db`, mapu `workspace/` i `.env`
([primjer Pi → Windows](docs/windows.md)).

### Raspberry Pi / Linux

```bash
git clone https://github.com/KhungFu/CASORIX casorix && cd casorix
./install.sh --service     # venv, ovisnosti, .env s nasumičnom lozinkom, systemd servis
nano .env                  # unesite API ključeve, zatim: sudo systemctl restart casorix
```

Bez servisa: `./install.sh`, pa `./venv/bin/python app.py` → http://127.0.0.1:8787.
Lozinka za prijavu nalazi se u `.env` (`APP_TOKEN`). Ažuriranje, ponovno pokretanje, sigurnosna kopija: [Rad](#rad-tko-što-gdje-kada-i-kako).
Više funkcija (video, OCR, prevoditelji, preglednik): `./install.sh --all`.

### Windows

PowerShell u mapi CASORIX:

```powershell
git clone https://github.com/KhungFu/CASORIX casorix; cd casorix
powershell -ExecutionPolicy Bypass -File install.ps1
notepad .env
deploy\windows\casorix-start.bat
```

`install.ps1` zatim provjerava sve preduvjete (video, glas, preglednik, OCR, filmski studio, poslužitelj za slike, Rust, prevoditelji), prikazuje svaki dio koji nedostaje s naredbom i veličinom i pita **prije svake instalacije** (j/n = da/ne, a = da za sve ostale, x = ne za sve ostale). Bez „j” se ništa ne instalira. `casorix-start.bat` provjerava ponovno pri svakom pokretanju i postavlja jedno pitanje s 20 sekundi za odgovor; bez odgovora CASORIX se jednostavno pokreće (automatsko pokretanje nikad ne zapne). Samo prikaz: `venv\Scripts\python.exe voraussetzungen.py --liste`.

Što nedostaje na Windowsu, automatsko pokretanje i paralelni rad s Pi-jem: [docs/windows.md](docs/windows.md).
Kasnije ažuriranje: `git pull`, pa ponovno pokrenite.

### macOS (testirano)

```bash
git clone https://github.com/KhungFu/CASORIX casorix && cd casorix
python3 -m venv venv && ./venv/bin/pip install -r requirements.txt
cp .env.example .env       # upišite APP_TOKEN=<duga lozinka>, dodajte API ključeve
./venv/bin/python app.py   # http://127.0.0.1:8787
```

`install.sh` je napravljen za Debian/Ubuntu (apt), pa na macOS-u radite ručno kao gore. Dodatni programi preko Homebrewa
(`brew install ffmpeg tesseract poppler`). `run_code` postoji samo na Linuxu.

### Slike na vlastitom računalu

Računalo u kućnoj mreži (i bez grafičke kartice, barem 8 GB RAM-a) može za CASORIX besplatno raditi slike s
referentnim slikama. U `.env` ostavite aktivne točno ova dva retka (samo jedan redak `IMAGE_PROVIDER=` bez `#`):

```
IMAGE_PROVIDER=sdcpp
SDCPP_URL=http://<IP računala za slike>:1234    # na samom računalu za slike: http://127.0.0.1:1234
```

Postavljanje: [docs/laptop-bildrechner.md](docs/laptop-bildrechner.md).

### Animirani filmovi uz Blender

Ako je Blender instaliran na računalu na kojem radi CASORIX, agenti izrađuju crtane filmove: likove s vlastitim glasovima i
pokretima usta, scene, kameru, titlove, gotov film sa zvukom (alat `film`, predložak tvrtke „🐶 Animationsstudio“).
Ako CASORIX sam ne pronađe Blender, upišite ga u `.env`:

```
BLENDER_PATH=C:\Program Files\Blender Foundation\Blender 4.2\blender.exe
```

Upute i format scenarija (na njemačkom): [docs/filmstudio.md](docs/filmstudio.md).

## Rad: tko što, gdje, kada i kako

**Tko:** sve ovo radi vlasnik računala (vi), a ne agenti. Naredbe se izvršavaju u
mapi CASORIX: na Pi-ju u terminalu (`cd ~/casorix`), na Windowsu u PowerShellu
(`cd $HOME\casorix`, ili gdje god ste stavili mapu).

### Kratki pregled

| Što | Kada | Raspberry Pi / Linux (sa servisom) | Windows |
| --- | --- | --- | --- |
| Pokretanje | nakon instalacije, nakon ponovnog pokretanja bez automatskog starta | `sudo systemctl start casorix` | dvostruki klik na `deploy\windows\casorix-start.bat` (prozor ostavite otvoren) |
| Zaustavljanje | prije selidbe, sigurnosne kopije, ažuriranja | `sudo systemctl stop casorix` | zatvorite prozor za pokretanje (ili u njemu Ctrl+C) |
| Ponovno pokretanje | nakon svake promjene u `.env`, nakon ažuriranja | `sudo systemctl restart casorix` | zatvorite prozor za pokretanje, ponovno pokrenite `casorix-start.bat` |
| Radi li? | kada ima problema | `systemctl status casorix` | je li prozor za pokretanje otvoren? Preglednik: <http://127.0.0.1:8787> |
| Pregled dnevnika | kod pogrešaka | `journalctl -u casorix -f` (Ctrl+C prekida) | prikazuje se u prozoru za pokretanje |
| Ažuriranje | kada postoji nova verzija (npr. nakon spojenog pull requesta) | vidi dolje | vidi dolje |
| Provjera | nakon instalacije, ažuriranja, novih ključeva | `python3 selftest.py` | `python selftest.py` |
| Ključevi / postavke | novi ključ, drugi pružatelj slika | `nano .env`, pa ponovno pokrenite | `notepad .env`, pa ponovno pokrenite |
| Sigurnosna kopija | redovito, prije selidbe i većih ažuriranja | kopirajte `data.db`, `workspace/`, `.env` (prvo zaustavite) | isto u mapi CASORIX |

### Ažuriranje (preuzimanje nove verzije)

**Raspberry Pi / Linux**, u terminalu:

```bash
cd ~/casorix
git pull
./install.sh               # potrebno samo ako se requirements.txt promijenio; .env ostaje nepromijenjen
sudo systemctl restart casorix
python3 selftest.py llm     # kratka provjera odgovaraju li AI pružatelji
```

**Windows**, u PowerShellu:

1. `cd $HOME\casorix`
2. `git pull`
3. Samo ako su se paketi promijenili (ili kada niste sigurni): `powershell -ExecutionPolicy Bypass -File install.ps1`
   (postojeći `.env` ostaje nepromijenjen).
4. Zatvorite crni prozor za pokretanje CASORIX-a.
5. Ponovno pokrenite `deploy\windows\casorix-start.bat` (dvostruki klik ili upišite u PowerShell).
6. Provjera: `python selftest.py llm`

Ako `git pull` javi „local changes would be overwritten“, sami ste promijenili neku datoteku programa.
`git stash` odlaže promjenu na stranu, zatim ponovite `git pull`. Vaši podaci (`data.db`, `workspace/`, `.env`)
nikada nisu ugroženi, jer ih Git ne poznaje.

### Automatsko pokretanje

- **Pi:** `./install.sh --service` postavlja servis; on se tada sam pokreće pri svakom podizanju sustava.
- **Windows:** Win+R, upišite `shell:startup` i tamo stavite prečac do `deploy\windows\casorix-start.bat`
  (i do `bildrechner-start.bat`, ako ga koristite). Windows se za to mora sam prijaviti
  ([docs/windows.md](docs/windows.md), odjeljak 4).

### Mijenjanje postavki u `.env`

- Svaka postavka stoji točno jednom, bez `#` na početku. Reci s `#` su isključeni. Kod dupliciranih redaka
  vrijedi prvi.
- Nakon svake promjene ponovno pokrenite CASORIX, inače vrijedi staro stanje.
- Ključeve nikada ne kopirajte u chatove, snimke zaslona ili repozitorij. Ako je ključ ipak negdje završio: opozovite ga kod pružatelja i unesite novi.
- Zatim provjerite sa `selftest.py`. Pojedina područja: `selftest.py llm`, `web`, `telegram`, `media`, `ocr`, `code`.
- Sve postavke koje nedostaju dodajte odjednom (i preko SSH-a): `python3 env_sync.py` samo pokazuje što u `.env` nedostaje u odnosu na predložak (samo imena, nikad vrijednosti). `python3 env_sync.py --write` najprije izrađuje sigurnosnu kopiju `.env.bak-<vrijeme>`, a zatim dodaje retke koji nedostaju. Postojeći retci ostaju nepromijenjeni, neobavezni retci ostaju isključeni s `#`, ključevi i lozinke uvijek se dodaju prazni. Predložak (`.env.example` ili na cloud poslužitelju `deploy/cloud/env.example`) skripta bira sama; fiksno s `--template local` odnosno `--template cloud`.

### Čitanje samoprovjere

- **OK:** radi.
- **MISSING (nedostaje):** neobavezno; redak navodi naredbu za dodavanje (na Windowsu naredbu za Windows).
  Potrebno samo ako to vaši agenti koriste (npr. video, glasovni izlaz, skenirani PDF-ovi).
- **ERROR (pogreška):** nešto što ste unijeli ne radi, najčešće nevažeći ili istekao ključ ili servis koji
  ne radi (npr. računalo za slike). Redak navodi razlog.
- Pojedinačni timeout kod web servisa često je samo privremen: pokušajte kasnije.

### Računalo za slike (ako se koristi)

- **Gdje:** na računalu koje pravi slike (npr. laptop), u mapi `C:\bildrechner`.
- **Kada:** mora raditi dok agenti trebaju praviti slike.
- **Kako se postavlja (jednom):** u PowerShellu u mapi CASORIX
  `powershell -ExecutionPolicy Bypass -File deploy\windows\bildrechner-einrichten.ps1` (preuzima program i modele).
- **Kako se pokreće:** pokrenite `C:\bildrechner\bildrechner-start.bat`, prozor ostavite otvoren. U `.env` datoteci CASORIX-a
  `IMAGE_PROVIDER=sdcpp` i `SDCPP_URL=...` ([upute](docs/laptop-bildrechner.md)), zatim ponovno pokrenite CASORIX.

### Filmski studio (ako se koristi)

- **Gdje:** na računalu s Blenderom (npr. laptop). Tvrtka s alatom `film` mora raditi u **ovoj** instanci CASORIX.
- **Kada:** Blender ne mora biti otvoren, CASORIX ga za svaku scenu pokreće u pozadini i ponovno zatvara.
- **Provjera:** `python selftest.py film` (Windows) ili `python3 selftest.py film`.
- **Koliko traje:** pri 640×360 i 12 sličica u sekundi, ovisno o laptopu, oko 1 do 5 minuta po 10 sekundi filma. Blender nikad ne radi istovremeno s računalom za slike.

### Selidba (npr. Pi → laptop)

Korak po korak u [docs/windows.md](docs/windows.md), „Phase 2 – Umzug“ (na njemačkom). Ukratko: zaustavite oba, kopirajte `data.db`,
`workspace/` i `.env`, pokrenite na novom računalu i provjerite, pa tek onda isključite stari.
Telegram unosite samo na jednom računalu.

### Što se događa kada nešto nedostaje

Ovaj popis se dopunjuje pri svakoj promjeni programa. Svaki redak kaže što sustav radi i što vi trebate učiniti.

| Nedostaje | Što sustav radi | Što vi radite |
| --- | --- | --- |
| `.env` | CASORIX se pokreće bez ključeva i bez lozinke, dostupan samo s ovog računala. S `HOST=0.0.0.0` pokretanje se prekida dok je `APP_TOKEN` prazan. | `./install.sh` (Pi) odnosno `install.ps1` (Windows) ga stvara s nasumičnom lozinkom. |
| Lozinka (`APP_TOKEN`) nedostaje, a adresa nije `localhost` ili `127.0.0.1` | CASORIX odgovara s „Without a password …“ (403). Tako strana web-stranica u pregledniku ne može potajno pristupiti aplikaciji (DNS rebinding). Računi u oblaku i instalacije s lozinkom nisu pogođeni. | Otvorite `http://localhost:8787` ili u `.env` upišite `APP_TOKEN` (najmanje 12 znakova) i ponovno pokrenite. |
| Postavka u `.env` (redak nedostaje ili je isključen sa `#`) | CASORIX koristi zadanu vrijednost. Sve postavke s objašnjenjem i zadanom vrijednošću nalaze se u `.env.example` (bez stvarnih vrijednosti); ažuriranje ne prepisuje postojeći `.env`. | Kopirajte željeni redak iz `.env.example` u `.env`, upišite vrijednost, ponovno pokrenite. |
| Ključ za pretraživanje (`TAVILY_API_KEY`, `BRAVE_API_KEY`) ili `SEARXNG_URL` | Pretraživanje weba pita DuckDuckGo, a zatim Tavily bez ključa. Oba povremeno blokiraju automatske zahtjeve. Ako nijedna usluga ne odgovori, alat javlja `ERROR: the web search is NOT working` s razlogom za svaku uslugu, nikada „No results“. Ako je uneseni ključ nevažeći ili potrošen, uskače sljedeća usluga, a razlog stoji u rezultatu. Uz `SEARXNG_URL` nijedan zahtjev ne ide bez pitanja prema DuckDuckGo-u ili Tavilyju bez ključa. | Uzmite besplatan ključ na tavily.com i unesite ga pod 🔑 API keys, grupa „Search“ (vrijedi odmah), ili ga upišite u `.env`. |
| Predložak za `env_sync.py` (`.env.example` odnosno `deploy/cloud/env.example`) | `env_sync.py` javlja `ERROR: template not found` i ništa ne mijenja. Bez `--write` skripta nikad ništa ne mijenja; s `--write` uvijek najprije nastaje `.env.bak-<vrijeme>` (čitljivo samo vama). | Ažurirajte repozitorij (`git pull`) ili navedite predložak s `--template <putanja>`. |
| Dodatni programi za Windows (ffmpeg, Piper/edge-tts, preglednik, Tesseract + jezici, Poppler, Blender, poslužitelj za slike, Rust + Build Tools, Node/TypeScript, Java, Go, GCC, Git Bash, Ruby, PHP, Lua) | `install.ps1` i `casorix-start.bat` prikazuju popis s naredbama i pitaju prije svake instalacije. Dijelove odbijene s „n” pamti `.voraussetzungen-nein`: pokretanje više ne pita, `install.ps1` ponovno pita. Ako se `requirements.txt` promijenio od zadnje instalacije, pokretanje nudi `pip install`. Novo instalirane programe CASORIX pronalazi bez novog prozora (PATH se dopunjuje pri pokretanju). Ako poslužitelj za slike ne radi (`IMAGE_PROVIDER=sdcpp`, lokalno), pokretanje nudi da ga pokrene. | Odgovoriti „j” u prozoru ili pokrenuti `powershell -ExecutionPolicy Bypass -File install.ps1`. Ako instalacija ne uspije, u ispisu stoji naredba za ručni rad. |
| `data.db` | Stvara se nova i prazna. Tvrtke, zadaci i pošta su nestali. | Prvo napravite sigurnosnu kopiju (vidi Rad). Vraćajte samo iz kopije. |
| API ključ u `.env` | Pružatelj se u samoprovjeri prijavljuje kao MISSING i agenti ga ne koriste. Ako je unesen, ali nevažeći: ERROR s HTTP 401. | Unesite ključ ili isključite redak s `#`. |
| Ollama nedostupna ili model prevelik | Zadatak ne uspijeva uz „Ollama not reachable“ odnosno „Not enough RAM for this model“; model koji nedostaje javlja „`ollama pull …`“. Ako Ollama `OLLAMA_TIMEOUT` sekundi ništa ne pošalje, zahtjev se prekida s tom napomenom, bez ponavljanja. | `systemctl status ollama`, preuzmite manji model (`ollama pull qwen2.5:1.5b`) i odaberite ga kod agenta, ili povećajte `OLLAMA_TIMEOUT`. |
| Vlastita veza AI-ja (npr. Canva iz Claude pretplate, vlastiti MCP server) | CASORIX čita stanje pri svakom Claude pozivu. Ako veza ne radi („FAILED“, „NEEDS SIGN-IN“, „NOT AVAILABLE“) ili je `tokens/claude-mcp.json` neispravan, to se bilježi (`ai_link_failed`), Telegram javlja najviše svakih 6 sati, a CEO ti to iskreno kaže umjesto da se pravi da ju je koristio. Bez podešavanja sve radi kao prije, samo bez veza. | [docs/ki-verbindungen.md](docs/ki-verbindungen.md) (njemački): `PCL_CLAUDE_CONNECTORS=Canva` u `.env` ili serveri u `tokens/claude-mcp.json`, zatim `python selftest.py links`. |
| Normalna Claude prijava (`~/.claude`, `claude` → `/login`) uz `PCL_CLAUDE_CONNECTORS` | Dugotrajni token iz `claude setup-token` ne učitava claude.ai konektore. Zato CASORIX uz konektore i postojeću normalnu prijavu pokreće `claude` bez tokena (`PCL_CLAUDE_AUTH=auto`). Bez normalne prijave sve radi dalje s tokenom, Canva tada pokazuje „NOT AVAILABLE“, a `selftest.py links` navodi uzrok u redu „Claude sign-in“. Ako je prijava istekla, poziv se jednom ponovi s tokenom (zapis `claude_login_fallback`). | Kao korisnik CASORIX-a pokreni `claude`, `/login`, `/exit`, ponovo pokreni CASORIX, vidi [docs/ki-verbindungen.md](docs/ki-verbindungen.md) (njemački). `PCL_CLAUDE_AUTH=token` vraća staro ponašanje. |
| `PIPER_MODEL` u `.env` pokazuje na nepostojeću datoteku | CASORIX uzima glas iz `models/piper/`, `selftest.py media` to kaže u redu „Piper“. Dozvoljeni su `~`, navodnici i putanje relativne prema CASORIX mapi. Ako ni tamo nema glasa, samotest navodi razlog (nema programa `piper` ili nema `.onnx` datoteke). | Ispravi ili obriši red `PIPER_MODEL`, inače `./install.sh`. |
| Slike preko Canve bez radnog dizajna (`IMAGE_PROVIDER=canva` ili Canva konektor, bez `PCL_CANVA_DESIGN`) | CASORIX tada sam ne izrađuje sliku. Claude CLI agent šalje referentnu sliku u Canvu pomoću `canva_upload` i ondje izrađuje sliku. Bez Canva konektora `image_generate` javlja „not connected“. Ako drugi pružatelj slika ne uspije, pogreška navodi put preko Canve, a uz referentne slike više nema besplatne zamjenske slike bez reference. | [docs/ki-verbindungen.md](docs/ki-verbindungen.md) (njemački): `PCL_CLAUDE_CONNECTORS=Canva`, agent s pružateljem Claude (CLI) i pravom `images`. Ako Canva pokazuje „NOT AVAILABLE“: prijavi Canvu naredbom `claude mcp add --scope user canva https://mcp.canva.com/mcp` (odjeljak u uputama). |
| Canva za sve agente (`IMAGE_PROVIDER=canva` + `PCL_CANVA_DESIGN`) | Svaki agent, i s Geminijem ili Codexom, izrađuje slike u tvojoj Canvi (i s referentnim slikama) i dobiva ih u punoj veličini. Poslužitelj za to koristi Claude CLI, svaki se poziv računa u tvoju Claude pretplatu. Ako je kvota u Canvi ili u Claude pretplati potrošena, preuzima `IMAGE_FALLBACK=openrouter` (troši kredit), a Canva se jedan sat ne pita ponovno. Kod drugih pogrešaka nema plaćene zamjenske slike, nego poruka s razlogom. Ako radni dizajn u Canvi nedostaje, nijedna slika ne uspijeva. | Ne briši radni dizajn u Canvi, pokreni `selftest.py links`, vidi [docs/ki-verbindungen.md](docs/ki-verbindungen.md). |
| Datoteka zvučnog efekta u scenariju (`geraeusche` u filmskom studiju) | Provjera scenarija javlja svaku datoteku koja nedostaje ili ne odgovara, sa scenom i brojem, i ništa se ne sprema. Ako se zvuk odnosi na red dijaloga koji ne postoji, izostavlja se samo taj zvuk. | Izradi datoteku naredbom `sound_generate` (`AUDIO_PROVIDER=elevenlabs`) ili stavi svoju u `film/geraeusche/`, vidi [docs/filmstudio.md](docs/filmstudio.md) (njemački). |
| Atmo ili glazba u scenariju (`atmo`, `musik`, `ducken` u filmskom studiju) | Ako datoteka nedostaje, provjera scenarija javlja scenu i polje, i ništa se ne sprema. Bez atmo, glazbe i zvučnih efekata `op=check` navodi tihe scene, a film se ipak izrađuje. Glazba i atmo automatski se stišavaju dok netko govori. | Izradi datoteku naredbom `sound_generate` (`kind` sfx ili music) ili stavi svoju; `"ducken": false` isključuje stišavanje, vidi [docs/filmstudio.md](docs/filmstudio.md). |
| `SDCPP_URL` (uz `IMAGE_PROVIDER=sdcpp`) | Zahtjevi za slike ne uspijevaju uz poruku „SDCPP_URL is missing“ (nedostaje). Uz `IMAGE_FALLBACK=pollinations` izrađuje se besplatna nadomjesna slika bez referenci, uz napomenu u rezultatu. | Dodajte redak u `.env`, ponovno pokrenite CASORIX. |
| Računalo za slike nije dostupno (laptop isključen, vatrozid, kriva IP) | Kao gore: pogreška „ConnectionError“ (nije dostupno), uz nadomjesnu sliku. | Uključite laptop, pokrenite `bildrechner-start.bat`, provjerite IP i vatrozid. |
| Računalo za slike kao rezerva (`IMAGE_FALLBACK=sdcpp`) | Ako glavni pružatelj ne uspije (npr. Gemini ili OpenRouter bez kredita, kvota potrošena), CASORIX naručuje sliku od vlastitog računala za slike, s istim referentnim slikama i napomenom u rezultatu. Ako je računalo za slike isključeno ili nedostaje `SDCPP_URL`, koristi se sljedeća rezerva s popisa (npr. `IMAGE_FALLBACK=sdcpp,pollinations`), inače pogreška navodi oba uzroka. Na Windowsu pokretanje nudi da pokrene računalo za slike. | Postavite `SDCPP_URL`, pokrenite `bildrechner-start.bat`, vidi [docs/laptop-bildrechner.md](docs/laptop-bildrechner.md). |
| `sd-server.exe` (Windows, računalo za slike) | `bildrechner-start.bat` prikazuje „sd-server.exe fehlt“ (nedostaje) i ništa ne pokreće. | Pokrenite `deploy\windows\bildrechner-einrichten.ps1`. |
| Datoteka modela (Windows, računalo za slike) | Startna datoteka navodi nedostajuću datoteku i ne pokreće se. Ako nedostaje samo veliki jezični model (`Qwen3-4B-Q4_K_M.gguf`), koristi se manji, ako postoji. | Ponovno pokrenite skriptu za postavljanje; preuzima samo nedostajuću datoteku. |
| Windows runtime `VCOMP140.DLL` | `sd-server.exe` javlja „VCOMP140.DLL nicht gefunden“ (nije pronađen) i prekida rad. | Ponovno pokrenite skriptu za postavljanje (korak 3 instalira runtime), pa otvorite startnu datoteku. |
| Pravilo vatrozida za port 1234 (Windows) | Samo Pi ne može doći do računala za slike. Sam laptop radi dalje. | Pokrenite naredbu iz [docs/laptop-bildrechner.md](docs/laptop-bildrechner.md), odjeljak 4, kao administrator. |
| Makro u `macros/` ili prijava `macros/<stranica>.json` (uz `PCL_MACROS=1`) | Bez makroa alat `site_macro` ne postoji. Bez sačuvane prijave makro staje uz napomenu. Ako MagicLight ili Flow promijene stranicu, `site_macro` javlja ERROR i stavlja `<sajt>-fehler.png` u `output/`. Samoprovjera (`browser`) prikazuje MISSING. | Makro (ponovo) snimiti prema [macros/README.md](macros/README.md). |
| `makro_aufnehmen.py` (snimanje makroa bez programiranja) | Ako datoteka nedostaje, makroe moraš izrađivati ručno iz predloška. Bez zaslona ili bez Playwrighta snimanje se ne pokreće. | `git pull`, pokreni na radnoj površini, vidi [macros/README.md](macros/README.md). |
| `VIDEO_AI=auto` bez `FAL_KEY` | `video_ai` samo povećava videozapise pomoću ffmpega (bez novih detalja) i dodaje zvukove preko `AUDIO_PROVIDER`. Sinkronizacija usana javlja da nedostaje `FAL_KEY`. S ključem odmah sve ide preko fal.ai (košta). | Unesi `FAL_KEY` u prozoru 🔑 API keys. |
| Raspakirani ZIP (`input/<ime>/`) | Pri učitavanju CASORIX sigurno raspakira svaki ZIP u `input/<ime>/` (bez `..` putanja, poveznica i `__MACOSX`). Ako je ZIP oštećen ili raspakiran veći od `PCL_UNZIP_MAX_MB` (zadano 2000), ostaje samo ZIP, a dnevnik prikazuje `file_unzip_failed`. Ako agent čita ZIP bez mape (npr. učitan prije ažuriranja), `read_file` ga tada raspakira. | Ništa. Za vrlo velike ZIP-ove povećaj `PCL_UNZIP_MAX_MB` ili učitaj u dijelovima. `PCL_UNZIP_UPLOADS=0` isključuje raspakiranje. |
| `ffmpeg`, `tesseract`, `pdftoppm`, glasovni izlaz | Funkcija nedostaje. Agenti koji je traže javljaju pogrešku u rezultatu. Samoprovjera prikazuje ERROR (Pi) odnosno MISSING (Windows). | Instalirajte program (naredbe u samoprovjeri i u [docs/windows.md](docs/windows.md)). |
| Blender (alat `film`) | `save`, `check`, `voices` i `assemble` i dalje rade. `preview` i `render` javljaju „Blender was not found“ (Blender nije pronađen) uz napomenu o `BLENDER_PATH`. Samoprovjera prikazuje MISSING. | Instalirajte Blender (`winget install BlenderFoundation.Blender`) ili postavite `BLENDER_PATH` u `.env`, ponovno pokrenite. |
| `film/film.json` (scenarij) | `film` javlja „film/film.json is missing“ (nedostaje) i traži da se prvo s `op=save` spremi scenarij. Neispravan scenarij se ne sprema, odgovor navodi sve pogreške. | Ništa, agenti ga sami izrađuju. Možete ga napisati i ručno ([docs/filmstudio.md](docs/filmstudio.md)). |
| Slika, glazba ili `.blend` datoteka navedena u scenariju | Provjera navodi scenu, lik i putanju, ništa se ne renderira. | Stavite datoteku u `assets/` ili `input/` ili ispravite putanju u scenariju. |
| Klip scene (`film/clips/`) | `assemble` navodi scene koje nedostaju i ništa ne montira. Ako se `render` prekine (vremensko ograničenje), gotove sličice ostaju spremljene i sljedeći poziv nastavlja odatle. | Ništa, agenti ponovno pozivaju `render`. |
| Govor za film | `voices`/`render` se prekidaju porukom „No speech output available“ (nema govora). Scene bez dijaloga i dalje rade. | Kao kod „govora“ iznad (na Windowsu `edge-tts` + `TTS_ENGINE=edge`). |
| `cargo` (Rust, alat `rust_project`) | Alat se agentima ne prikazuje; `check_code` i dalje provjerava `.rs` datoteke ako postoji `rustc`. Samoprovjera (`selftest.py rust`) prikazuje MISSING s naredbom za instalaciju. | Instalirajte Rust: Pi `curl https://sh.rustup.rs -sSf \| sh`, Windows `winget install Rustlang.Rustup`. Zatim ponovno pokrenite CASORIX. |
| `~/.cargo/bin` nije u `PATH` (servis, ljuska bez `~/.profile`) | CASORIX pri pokretanju sam dodaje `~/.cargo/bin` i `~/.local/bin` u `PATH` (`win_pfade.py`), cargo i rustc se pronalaze. Pogrešan `PCL_CARGO_PATH` se preskače i pretraga se normalno nastavlja. | Ništa ne treba raditi. Ako je cargo negdje drugdje: u `.env` postavite `PCL_CARGO_PATH` na punu putanju. |
| bubblewrap pri izradi Rust programa (Pi/Linux) | `rust_project` ostaje skriven, isto kao `run_code`. | `./install.sh --run` |
| `PCL_CARGO_UNSAFE=1` (Windows) | Windows nema izolaciju, zato `rust_project` bez prekidača ostaje skriven. S prekidačem laptop gradi bez izolacije. | Postavite ga samo ako znate rizik ([Rust programi](#-potpuna-izrada-rust-programa)), zatim ponovno pokrenite. |
| `Cargo.toml` u Rust mapi | `rust_project` javlja „Cargo.toml is missing in …“ i navodi datoteke koje agent prvo mora napraviti. | Ništa, agent ih pravi pomoću `write_code`. |
| Internet za Rust ovisnosti (crates.io) | `cargo fetch` ne uspijeva, ništa se ne gradi, agent dobiva poruku o grešci. Već preuzete ovisnosti ostaju u `.rust/cargo-home` i rade dalje. | Provjerite internet i ponovno pokrenite zadatak. |
| Položeni testovi za Rust paket | Paket se **ne** pravi („NO PACKAGE“); agent dobiva greške s brojem reda i mora ih ispraviti. Bez testova paket nastaje s upozorenjem WARNING u rezultatu. | Ništa, agent ispravlja i ponovno gradi. Ako odustane, vratite zadatak preko šefa. |
| Mapa `.rust/` u projektu (mapa za izradu) | Pri sljedećoj izradi pravi se ponovno, što tada traje duže (sve se ponovno preuzima i kompajlira). Skrivena je i nije dio ZIP preuzimanja. | Ništa. Smijete je obrisati ako ponestane mjesta. |
| Telegram token ili ID chata | Telegram ostaje isključen, sve ostalo radi. Samoprovjera prikazuje MISSING. | Potrebno samo ako želite poruke na telefonu. |
| Mapa ili datoteka u projektu (`wissen/`, `input/`) | Mape koje ne postoje smatraju se praznima. Agenti rade dalje bez znanja o tvrtki. | Stvorite ili otpremite datoteku ili mapu u projektu. |
| Obrisana datoteka ili ispražnjena mapa (prikaz datoteka, „🗑 Delete selected“ / „🧹 Empty folder“) | Datoteke su trajno nestale, nema koša za smeće. Sama mapa ostaje, agenti rade dalje i datoteke koje nedostaju tretiraju kao gore. Ako se obrisana datoteka nalazi u scenariju ili je navedena u zadatku, agent je prijavljuje kao nedostajuću. | Ako vam datoteke još trebaju, prvo preuzmite „⬇ Everything as ZIP“, inače ponovno otpremite datoteku. |
| Ključ video pružatelja (npr. `KLING_SECRET_KEY`, `HIGGSFIELD_API_KEY_SECRET`) | `video_generate` javlja „VIDEO_PROVIDER=…, but … is missing in .env“ i ništa ne stvara; ostali pružatelji s popisa rade dalje. Samoprovjera prikazuje pružatelja kao MISSING. | Unesite ključ ([docs/videodienste.md](docs/videodienste.md)) ili uklonite pružatelja iz `VIDEO_PROVIDER`, ponovno pokrenite. |
| Kredit kod video pružatelja | Pružatelj odgovara pogreškom (često HTTP 402/429 ili „insufficient balance“), agent dobiva tekst u rezultatu. Nijedan drugi pružatelj ne uskače. | Nadoplatite kredit ili odaberite drugog pružatelja preko `provider` ili u `VIDEO_PROVIDER`. |
| `FAL_KEY` (uz `VIDEO_PROVIDER=fal`, `VIDEO_AI=fal` ili `AUDIO_PROVIDER=fal`) | `video_generate`, `video_ai` odnosno `sound_generate` javlja „FAL_KEY is missing“ i ništa ne stvara. | Unesite ključ s fal.ai ili uklonite redak `VIDEO_AI`/`AUDIO_PROVIDER`. |
| `ELEVENLABS_API_KEY` (bolji glasovi po potrebi) | Sve radi kao prije s lokalnim glasovima. Ako se ipak koristi `engine: elevenlabs` ili `TTS_ENGINE=elevenlabs`, ili ElevenLabs/OpenAI ne uspije (ključ, kredit, internet), govori lokalni glas, a rezultat počinje s „NOTE: … nicht genutzt” i razlogom. U filmu se redak pri sljedećem `voices` ponovno pokuša s cloud glasom. S `TTS_FALLBACK=0` zadatak se umjesto toga prekida. | Ključ s elevenlabs.io upisati u `.env` i ponovno pokrenuti. Upute: 📖 → „🎙 Voices and ElevenLabs”. |
| Kredit ili internet kod ElevenLabsa, odnosno `OPENAI_API_KEY` (`TTS_ENGINE=openai`) | Uskače lokalni glas, a rezultat sadrži NOTE s HTTP kodom. U filmu se redak pri sljedećem `voices` ponovo pokušava s cloud glasom. Uz `TTS_FALLBACK=0` zadatak se umjesto toga prekida. Ako nema ni lokalnog glasa, `speak` javlja "No speech output available". | Nadopunite kredit ili provjerite ključ. Za zamjenski glas instalirajte espeak-ng ili Piper. |
| AI suradnika kojeg je CEO tek zaposlio | Novi suradnik se stvara, ali ne dobiva zadatke. Ako CEO nakon toga ponovno planira, zadatak se prekida s „These employees have no AI assigned yet: …“ (još nije dodijeljen AI). U izborniku **⚠ Models** stoji kao „No AI yet“. | Dodijelite AI u izborniku ⚠ Models i odgovorite „Weiter“ u pošti. |
| Prava suradnika kojeg je zaposlio CEO | Sustav dodaje prava koja nedostaju na temelju uloge (popis gore). Ako se nijedna ključna riječ ne poklapa, dobiva samo *čitanje datoteka* i može odgovoriti samo tekstom. | Označite prava u panelu agenta ili CEO-u preciznije zadajte ulogu. |
| Suradnik kojeg CEO želi otpustiti ili izmijeniti | Ako tog imena nema u njegovu timu (tipfeler, drugi tim, već otpušten), uputa se preskače i bilježi u rezultatu. Ako suradnik još ima otvoren zadatak, ostaje. | Ništa, ili kasnije ponovno zadajte. |
| `video_providers.py` (programska datoteka) | Alati za video, zvuk i glasove iz oblaka nestaju za agente, sve ostalo radi dalje. | Ponovno pokrenite `git pull`, datoteka je dio programa. |
| `GITHUB_UPLOAD_TOKEN` ili `GITHUB_UPLOAD_REPO` | GitHub se pod ☁️ Cloud prikazuje kao „not set up”, agentima se ne nudi kao cilj. Sve ostalo radi. | Unesite token i repozitorij ([docs/cloud.md](docs/cloud.md), na njemačkom), ponovno pokrenite. |
| CUPS (`lp`) na Pi-ju, pisač ili pravo CEO-a na ispis | Pod 🖨 Printer piše „CUPS missing” ili postoji samo testni pisač. 🖨 Print javlja „No printer chosen yet” ili „Printing is blocked” i ništa ne šalje. | `./install.sh --print`, postavite pisač ([docs/drucken.md](docs/drucken.md)), odaberite ga i dopustite pod 🖨 Printer. |
| Pisač je pronađen, ali papir ne izlazi (zaustavljen, offline, bez upravljačkog programa/`raw`, zapeo posao) | Nakon slanja CASORIX nekoliko sekundi provjerava posao (`PCL_PRINT_CHECK_WAIT`, zadano 6) i umjesto „poslano” javlja uzrok. 🩺 Check printer prikazuje stanje, red i upravljački program. | Uklonite uzrok iz poruke, tablica „Testseite kommt nicht heraus” u [docs/drucken.md](docs/drucken.md) (na njemačkom). |
| Pi: printer only found on the network, not set up in CUPS | The list shows "(found on the network, not set up)". Printing on it fails, CASORIX names the cause and shows **🔧 Set up printer**. | Click **🔧 Set up printer** once (driverless, shared) or `sudo lpadmin … -m everywhere` ([docs/drucken.md](docs/drucken.md)). |
| Windows: printers of other devices are missing on this computer | Windows only lists its own printers. CASORIX says so when there are none or only virtual ones (PDF, OneNote) and shows `Get-Printer` errors. Without PowerShell in PATH it uses the one in `System32`. | Add the printer in Windows, or enter its IP, address or e-mail address under 🖨 Printer › **Remote printers**. |
| Remote printers (IP, address, e-mail) | Under 🖨 Printer › **Remote printers** one address per line: network printer by IP/name/`ipp://` (directly via IPP, PDF or JPEG, no driver), a computer with CUPS ("Name @ address") or the printer's e-mail address (Epson Connect, HP ePrint: PDF attachment). Unreachable = "not reachable", own printers stay selectable. | E-mail needs `SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD` (optional `SMTP_PORT`, `SMTP_FROM`) in the `.env`, allow the sender in the cloud service ([docs/drucken.md](docs/drucken.md)). |
| Linux: printer from cups-browsed without address ("No destination host name supplied by cups-browsed") | 🩺 Check printer detects this and shows the command to set the printer up with a fixed address. | `sudo lpadmin -p Epson -E -v ipp://PRINTER-IP/ipp/print -m everywhere` |
| Windows: PowerShell slow, broken or not in PATH | The laptop's own printers come straight from the Windows print spooler (`winspool`), default printer first. Printing uses PowerShell (time limit `PCL_PRINT_WIN_TIMEOUT`, default 120 s), without PowerShell Notepad. | Nothing needed. If a printer is missing, check under Settings › Printers & scanners that Windows knows it. |
| `GDRIVE_CLIENT_ID`/`GDRIVE_CLIENT_SECRET` ili `ONEDRIVE_CLIENT_ID` | Usluga ostaje „not set up”, gumb „Sign in” ne postoji. | Registrirajte aplikaciju i unesite retke ([docs/cloud.md](docs/cloud.md)), ponovno pokrenite. |
| Prijava kod Googlea/Microsofta (mapa `tokens/`) | Usluga stoji na „not signed in”. Prijenos javlja „not signed in yet” odnosno „sign-in expired” i ništa ne prenosi. | ☁️ Cloud → Prijava. Pri selidbi s Pi-ja na laptop jednostavno se ponovno prijavite na laptopu. |
| Datoteka veća od 50 MB za Telegram | Telegram je ne prima. `/datei` je označava s ⚠️ i ne šalje je, agent dobiva napomenu. | Kao cilj odaberite Google Drive, OneDrive ili GitHub. |
| `cloud_upload.py` (programska datoteka) | CASORIX se ne pokreće (pogreška pri uvozu). | Ponovno pokrenite `git pull`, datoteka je dio programa. |
| `YOUTUBE_CLIENT_ID`/`YOUTUBE_CLIENT_SECRET` | Priprema i analiza i dalje rade. Prijenos javlja „YOUTUBE_CLIENT_ID and YOUTUBE_CLIENT_SECRET are missing“, agenti saznaju da nijedan kanal nije prijavljen. | Izradite Google Cloud projekt i upišite retke ([docs/youtube.md](docs/youtube.md)), ponovno pokrenite. |
| YouTube prijava (`tokens/youtube-<jezik>.json`) | Nema prijenosa za ovaj kanal („not signed in“). Dok je Google projekt u testnom načinu, prijava istječe nakon 7 dana („sign-in expired“). | `python youtube_channel.py login de` (ili `en`, `tr`) na računalu na kojem radi CASORIX. |
| `tzdata` (samo Windows) | Raspored javlja „Unknown time zone“, paketi ne dobivaju termin. | `venv\Scripts\pip install -r requirements.txt` |
| Pozivi alata u Claudeovu vlastitom obliku (`<invoke …>`, `app.tool_request`) | Poslužitelj ih izvršava isto kao `{"tools": [...]}`. Ako je poziv prekinut, poslužitelj ga jednom ponovno traži. Bez toga je sirovi poziv završavao kao rezultat u pošti, a datoteka je nedostajala. | Ništa, samo ažurirati |
| `youtube_channel.py` (programska datoteka) | CASORIX se ne pokreće (pogreška pri uvozu). | Ponovno pokrenite `git pull`, datoteka je dio programa. |
| `PCL_ALLOW_WERKSTATT=1` | Polje „Radionica” je sivo, nijedan agent ne dobiva `befehl` ni `nachruesten`. Sve ostalo radi kao i prije. | Dodajte redak u `.env`, ponovno pokrenite, označite polje kod agenta ([docs/werkstatt.md](docs/werkstatt.md)). |
| `PCL_KI_AUSWEICH` (rezervna umjetna inteligencija, npr. `ollama`) | Bez ključa zadatak ne uspijeva kada pružatelj agenta ne radi (Claude izvan mreže, ograničenje pretplate, istekla prijava) i pokušava se ponovno kasnije. S ključem odmah odgovara rezervna umjetna inteligencija, a zapisnik prikazuje `ai_fallback`. Ako i ona ne uspije, pogreška navodi oba uzroka. Gumb ▶ Test nikada ne prelazi na rezervu. | Dodajte `PCL_KI_AUSWEICH=ollama` (po želji `PCL_KI_AUSWEICH_MODEL`) u `.env`, ponovno pokrenite, vidi [docs/claude-anmeldung.md](docs/claude-anmeldung.md). |
| `claude.exe` u `C:\Users\<vi>\.local\bin` (Windows) | Ako mapa nedostaje u PATH-u, CASORIX je sada sam pronalazi. Ako `claude` potpuno nedostaje, ▶ Test javlja „'claude' is not installed or not signed in on the server”. | Pokrenite `deploy\windows\claude-erneuern.ps1`, zatim ponovno pokrenite CASORIX. |
| Ollama u čarobnjaku „＋ New company” (lokalna verzija) | Ako je Ollama postavljena, korak 3 nudi „🖥️ Everything local (Ollama)” i „🖥️ Only employees local (Ollama)”. Ako Ollama trenutno nije dostupna, čarobnjak to kaže, izbor ipak radi. U cloudu gumbi nedostaju. | Pokrenite `ollama serve` ili provjerite `OLLAMA_URL` u `.env`. |
| Program koji je agentu potreban (npr. Node.js, Remotion, Python paket) | Agent s radionicom podnosi zahtjev za nadogradnju: CEO ga provjerava, vi dobivate ✅/❌ preko Telegrama i pod ✋ Odobrenja. Nakon vašeg „da” poslužitelj instalira i zadatak se nastavlja. Bez radionice agent samo navodi što nedostaje. | Pročitajte zahtjev i odlučite. Bez Telegrama samo preko weba. |
| Node.js na Pi-ju ili sudo/apt zahtjevi iz radionice | Servis radi bez root prava (`NoNewPrivileges`). CASORIX odmah odbija zahtjeve `sudo`/`apt install` i agentu daje put bez sudo-a, pa ne dobivate zahtjev koji ne može uspjeti. `./install.sh --all` sada instalira i Node.js. | `./install.sh --node` ili `bash deploy/node-ohne-sudo.sh --remotion`; nedostajuće sistemske biblioteke instalirajte sami sa `sudo apt install …` ([docs/werkstatt.md](docs/werkstatt.md)). |
| AI CEO-a (kod zahtjeva za nadogradnju) | Zahtjev stiže izravno vama uz napomenu „No CEO with AI” ili „CEO not reachable”. | Odlučite sami ili dodijelite CEO-u AI. |
| `werkstatt.py` (programska datoteka) | CASORIX se ne pokreće (pogreška pri uvozu). | Ponovno pokrenite `git pull`, datoteka je dio programa. |
| Git prijava na uređaju (za `git push`/`gh` iz radionice, npr. predložak „Software company“) | Push, merge, release i deployment uvijek idu kao zahtjev (CEO provjerava, vi potvrđujete pod ✋ Approvals ili putem Telegrama), i na razini radionice 2. Bez prijave odobrena naredba ne uspijeva i agent to javlja. Agenti nikada ne vide pristupne podatke. | Na uređaju jednom postavite `gh auth login` (Pi) ili Git Credential Manager (Windows) ([docs/steadforge/ANLEITUNG.md](docs/steadforge/ANLEITUNG.md)). |
| `PCL_CLOUD=1` (cloud način za uslugu pretplate, npr. u Docker slici) | Bez njega: CASORIX radi lokalno kao i prije. S njim: shell, CLI agenti, radionica, pokretanje koda, Ollama, lokalni pisači i interne adrese su blokirani, čak i ako ih `.env` dopušta. | Postavite ga samo za instance kupaca ([docs/cloud-modus.md](docs/cloud-modus.md)). |
| `deploy/cloud/install-cloud.sh` / `.ps1` (pomoćnik za instalaciju cloud verzije) | Bez njih se instalira ručno: `cp deploy/cloud/env.example .env`, unesite `PCL_SECRET_KEY`, `docker compose --env-file .env -f deploy/cloud/docker-compose.yml up -d --build`. Skripta nikad ne prepisuje postojeći `.env`. | `bash deploy/cloud/install-cloud.sh` ([docs/cloud-modus.md](docs/cloud-modus.md)). |
| `PCL_SECRET_KEY` (glavni ključ za 🔑 API keys) | Lokalno CASORIX sam stvara `tokens/.schluessel-master`. U cloud načinu CASORIX se bez njega ne pokreće. Pogrešan ili izgubljen ključ: spremljeni API ključevi ne mogu se pročitati, sve ostalo ostaje. | Za svakog kupca postavite dugu nasumičnu vrijednost, ne čuvajte je u mapi s podacima ([docs/cloud-modus.md](docs/cloud-modus.md)). |
| `PCL_MAIL_HOST`, `PCL_MAIL_PORT`, `PCL_MAIL_USER`, `PCL_MAIL_PASSWORD`, `PCL_MAIL_FROM`, `PCL_BASE_URL` (cloud: mail račun platforme za potvrdu e-poštom) | Bez `PCL_MAIL_HOST` registracija ne šalje e-poruku za potvrdu, ali su dopuštena samo 3 pokušaja po IP adresi dnevno. Bez `PCL_BASE_URL` poveznica koristi adresu zahtjeva. | Unesite u `.env` ([docs/cloud-modus.md](docs/cloud-modus.md)). |
| `PCL_SIGNUP_CODE`, `PCL_TRIAL_DAYS`, `PCL_PLAN` (cloud: kod pozivnice, dani probe, aktivacija) | Bez njih: pozivnica nije potrebna, probno razdoblje 30 dana, nakon toga podaci ostaju sačuvani ali zaključani. `PCL_PLAN=active` otključava. Cloud verzija nema `APP_TOKEN`: kupac se sam registrira. | Postavite samo po potrebi u `.env`. |
| `PCL_PLAN_KEY` (cloud: nivo pretplate instance) | Bez njega važi nivo Probni: 1 tvrtka. `starter` = 1, `business` = 5, `pro` = neograničeno. Kad se dostigne ograničenje, stvaranje tvrtke javlja da je potrebna nadogradnja. Lokalna verzija nikada nije ograničena. | Operater ga postavlja u `.env` instance. |
| `verwalter.py`, `docker_api.py`, `instances.py`, `DOCKER_GID`, `INSTANCE_DOMAIN`, `PORTAL_HOST` (cloud: jedna instanca po kupcu) | Bez upravitelja ili Docker socketa instanca kupca ostaje na „priprema se“, a portal pokušava ponovo svakog minuta. Pogrešan `DOCKER_GID` blokira pristup Dockeru (greška u logu upravitelja). Bez `INSTANCE_DOMAIN` instanca radi, ali nema adresu. | Standardno pokretanje uključuje upravitelja. `docker compose --profile proxy up -d` dodatno pokreće Caddy. |
| `PCL_BACKUP_HOUR`, `PCL_BACKUP_KEEP`, `PCL_BACKUP_VOLUME`, `/forgot` (cloud: sigurnosne kopije i zaboravljena lozinka) | Bez vrijednosti: svaki dan od 3 sata svaki volumen kupca kopira se u volumen `hs-backups` (kratko se zaustavi, 7 kopija). Greške se vide u operatorskom dijelu pod „Backups“. Od paketa za fazu 1 kopira se i baza portala (`PCL_PORTAL_BACKUP`, zadano 1). „Zaboravljena lozinka“ traži poštanski račun, inače stranica upućuje na operatera. |
| `/admin/site` „Site builder“, `PCL_FIRM_LIMIT` (cloud: razine, cijene, tekstovi, provizija) | Bez objavljivanja vrijede vrijednosti rezervnog mjesta iz `plans.py` (19/49/od 249 €, provizija 30 %). Operater unosi nazive, cijene, broj tvrtki, tekstove i proviziju i objavljuje. Stripe cijene se podešavaju odvojeno. `PCL_FIRM_LIMIT` postavlja portal po instanci; bez njega vrijedi broj tvrtki iz `plans.py`. |
| `PORTAL_BIND`, `PCL_INSTANCE_PORT_BASE` (cloud: test u kućnoj mreži) | Bez njih je portal dostupan samo na samom računalu (`127.0.0.1:8800`), a instance kupaca bez domene nemaju vlastitu adresu. S `PORTAL_BIND=0.0.0.0` i `PCL_INSTANCE_PORT_BASE=9100` portalu i instanci `c<N>` (port 9100+N) pristupaš s drugih uređaja u kućnoj mreži. Samo za testiranje, nikad na internetu bez HTTPS-a. |
| `google_oauth.py`, postavke `oauth_*` (cloud: Gmail preko Google prijave) | Ako datoteka nedostaje, portal se ne pokreće (import). Bez spremljenih Google podataka slanje pošte ostaje na lozinci. Ako Google pristup kasnije nedostaje (opozvan ili istekao nakon 7 dana u probnom načinu), test pošte to javlja i ponovo se prijavljuješ u čarobnjaku. |
| Postavka `mail_skipped` (cloud: pošta preskočena u čarobnjaku) | Bez poštanskog računa računi kupaca odmah se aktiviraju (bez potvrde e-poštom), „Zaboravljena lozinka“ ne radi, a vrijede 3 registracije po IP adresi dnevno. Samo za testiranje; poštanski račun kasnije dodaj u čarobnjaku. |
| `social.py`, postavke `social_*`, tablica `identities` (cloud: prijava kupaca preko Googlea/Microsofta/Facebooka) | Ako datoteka nedostaje, portal se ne pokreće (import). Bez spremljenog client ID-a i secreta (operatorski prostor, Social sign-in) ili bez https adrese gumbi ostaju skriveni, a prijava e-poštom radi dalje. Ako Facebook ne podijeli e-adresu, prijava se odbija uz napomenu. |
| `PCL_OPERATOR_*`, `PCL_IMAP_*`, `PCL_SOCIAL_*` u `.env`, tablica `op_identities` (cloud: postavljanje preko `.env`, prijava operatera preko Googlea/Microsofta/Facebooka) | Ako vrijednost nedostaje, čarobnjak je traži u pregledniku. `.env` popunjava samo ono što je u portalu još prazno; kasnije izmjene u pregledniku ostaju. Neispravne vrijednosti navode se u logu kao `NOTE:` i preskaču. Preuzeti podaci o pošti nisu testirani. Bez povezanog računa prijava operatera ostaje na lozinci. Ako se spremljena tajna nekog pružatelja ne može pročitati (npr. nakon novog `PCL_SECRET_KEY`), njegov gumb nedostaje na stranici za prijavu; operaterski dio navodi razlog, a pri pokretanju portal ponovno uzima tajnu iz `PCL_SOCIAL_*`. |
| `PCL_REG_PER_DAY` (cloud: novi računi po IP adresi dnevno bez potvrde e-poštom) | Bez vrijednosti vrijede 3 računa po IP adresi dnevno dok poštanski račun nije postavljen (s poštom: 5 na sat). Neispravni unosi se ne računaju. Za testiranje povećaj i ponovo pokreni. |
| `PCL_INSTANCE_TLS_BASE`, portovi 9201–9209 u `docker-compose.yml`/`Caddyfile.simple` (cloud: instance kupaca s HTTPS-om bez vlastite domene) | Bez vrijednosti stranica računa prikazuje probnu poveznicu `http://<IP>:910N` (samo kućna mreža) ili ništa. Uz Caddy i domenu portala `start.sh` postavlja 9200: instancu N dostižeš na `https://<domena portala>:920N`. U usmjerivaču proslijedi portove 9201 do 9209 na računalo. Uz domenu instanci (wildcard DNS) koristi se `cN.<domena>`. |
| `PCL_PORTAL_PUBLIC` (portal ga šalje instancama kupaca), jednokratna karta `/open` → `/sso` | Bez adrese portala izbor dizajna u instanci ne prikazuje poveznicu na trgovinu; bez važeće karte (istekla, iskorištena) kupac završava na običnoj stranici za prijavu svoje instance. |
| `PCL_PROXY_KEY` (`.env`, postavlja `start.sh`; Caddy ga šalje kao zaglavlje `X-PCL-Proxy`) | Bez njega (stara instalacija) portal i cloud instance više ne vjeruju nijednom `X-Forwarded-*` (fail-closed): vide samo adresu Caddyja i prijavljuju HTTP umjesto HTTPS. `start.sh` ga postavlja pri sljedećem pokretanju. |
| `PCL_TRUST_CF` (samo za operatere iza Cloudflarea), `PCL_PROXY_HOST` (postavlja upravitelj), putanja pošte `/api/instance-mail/<oznaka>` portala (Cloud: izolacija I-1/I-2) | Bez `PCL_TRUST_CF=1` zaglavlje `CF-Connecting-IP` se zanemaruje (Caddy ga dodatno uklanja). Korisničke instance ne dobivaju ni `PCL_MAIL_*` ni `PCL_PROXY_KEY`: poštu šalju preko portala (samo svom vlasniku, 30 dnevno) i `X-Forwarded-*` vjeruju samo Caddy kontejneru (`PCL_PROXY_HOST`). Ako `PCL_PROXY_HOST` nedostaje (stara instanca, prije `refresh-instances.sh`): instanca vidi samo adresu Caddyja i javlja HTTP umjesto HTTPS. Bez poštanskog računa u portalu nijedna instanca ne šalje poštu. |
| `deploy/cloud/doctor.sh` (cloud: provjera pristupa) | Bez datoteke je moguća samo ručna provjera. `bash deploy/cloud/doctor.sh` pokazuje što radi i što nedostaje, `--lan` uključuje pristup iz kućne mreže (mijenja `.env`, ponovno pokreće) i ispisuje adresu. Provjerava i dolazi li Caddy do svake instance kupca (inače „Open CASORIX“ prikazuje HTTP ERROR 502) i po potrebi sam ponovno spaja Caddy u mrežu instance. |
| `GITHUB_UPLOAD_RELEASE` (prazno) | Datoteke veće od 50 MB idu u izdanje `casorix-files`. Ako repozitorij već ima staro izdanje `paperclip-ablage`, CASORIX ga i dalje koristi. Ništa nije potrebno. Vlastiti naziv postavite s `GITHUB_UPLOAD_RELEASE=`. |
| Stari nazivi od prije promjene imena u CASORIX (mapa, usluga, spremnici `hyperstead-…`, `deploy/windows/hyperstead-start.bat`) | Sve radi i dalje. U cloudu `bash deploy/cloud/start.sh` jednom zamjenjuje stare spremnike, podaci ostaju. Portal i Caddy i dalje su dostupni pod starim nazivom, stara `.env` ne mora se mijenjati. Na Pi-ju `./install.sh --service` prebacuje uslugu. Na Windowsu stara `.bat` pokreće novu `casorix-start.bat`. |
| `deploy/cloud/refresh-instances.sh` (cloud: prebacivanje korisničkih instanci na novi kod) | Bez datoteke korisnički kontejneri i nakon novog građenja (`start.sh`) rade sa starim image-om. Skripta prvo pita i ponovo izrađuje svaku instancu iz `casorix:latest`; volumen podataka, paket i postavke ostaju, zaustavljene instance ostaju zaustavljene. Pojedinačno radi i gumb „Apply settings to instance“ u operatorskom dijelu. |
| `netz.py`, `PCL_PORTAL_CONTAINER`, `PCL_PROXY_CONTAINER` (cloud: vlastita Docker mreža `hs-net-<label>` za svaku instancu kupca) | Bez datoteke upravitelj se ne pokreće. Bez naziva vrijede `casorix-portal` i `casorix-caddy` (fiksni `container_name` u `docker-compose.yml`); ako se ne poklapaju, portal i Caddy ne mogu doći do instance. Postojeće instance prelaze u svoju mrežu tek s `bash deploy/cloud/refresh-instances.sh`; stara zajednička mreža se nikad ne briše automatski. |
| `PCL_AUTO_REFRESH` (cloud: upravitelj, zadano 1) | S 1 upravitelj svakih 5 minuta sam prebacuje svaku instancu kupca koja još radi sa starom slikom na novu sliku (podaci i stanje rada ostaju, kratak prekid). S 0 instance ostaju na staroj verziji dok se ne pokrene `bash deploy/cloud/refresh-instances.sh`; novi svjetovi tada mogu nedostajati u izborniku aplikacije. Instancu koja je samo izrađena, a nikad pokrenuta („created“, npr. zato što je `start.sh` ponovno izradio upravitelja usred ažuriranja), upravitelj sam pokreće; pokreće je i „Open CASORIX“. Namjerno zaustavljene ostaju ugašene. | Nakon `git pull` dovoljno je `bash deploy/cloud/start.sh`. |
| `PCL_PEER_WATCH` (cloud: upravitelj, zadano 15 sekundi), `PCL_VERWALTER_LOCK` (datoteka zaključavanja, zadano `/tmp/hs-verwalter.lock`) | Kada `start.sh` ponovno napravi portal ili Caddy, upravitelj ih u roku od `PCL_PEER_WATCH` sekundi ponovno spaja u svaku mrežu instance, i pod imenom iz `PORTAL_INTERNAL_URL`. Bez datoteke zaključavanja (nije zapisiva) zaključavanje vrijedi samo unutar upravitelja; tada `refresh-instances.sh` i samopopravak mogu istodobno obnavljati istu instancu, Docker javlja 409, a brisanje čeka do 30 sekundi. | Ništa; `deploy/cloud/doctor.sh` prikazuje ime koje se ne može razriješiti i sam ponovno spaja portal. |
| `PCL_HOST_MEM_MAX`, `VERWALTER_MAX` (cloud: koliko kupaca nosi jedan poslužitelj) | Bez vrijednosti upravitelj prima nove kupce dok poslužitelj koristi manje od 80 % memorije; fiksnog maksimuma više nema (prije 50). Kada je poslužitelj pun, novi kupac ne dobiva instancu, a operater vidi „The server is full“ na nadzornoj ploči i e-poštom. Bez čitljivog `/proc/meminfo` (Docker Desktop) nema ograničenja memorije. | Planirati drugi poslužitelj čim nadzorna ploča javi „almost full“. |
| `deploy/cloud/docker-netze.sh` (cloud: mjesto za mnogo mreža kupaca) | Bez skripte, ili prije nego što se jednom pokrene, Docker ima adrese za samo oko 31 mrežu: otprilike od 30. kupca izrada instance ne uspijeva, a upravitelj javlja „Docker has no free network addresses“ upravo s ovom naredbom. `doctor.sh` upozorava od 20 mreža kupaca. | Jednom pokrenuti `sudo bash deploy/cloud/docker-netze.sh` (mjesto za 512 mreža, nakon pitanja kratko ponovno pokreće Docker). |
| `PCL_CANARY_WAIT` (cloud: ažuriranje u fazama, zadano 180 s) | Nakon ažuriranja upravitelj najprije prebacuje JEDNU instancu kupca na novu verziju, zatim po oko 10 %. Ako instanca za to vrijeme ne javi „zdrava“, ažuriranje za tu sliku staje, ostali kupci ostaju na staroj verziji, a nadzorna ploča i e-pošta navode instancu. | Ispraviti pogrešku u zapisniku te instance, izraditi novu sliku (`start.sh`). |
| `PCL_WATCH_MINUTES` (cloud: nadzor u portalu, zadano 5) | Portal svakih 5 minuta provjerava upravitelja, memoriju, zaglavljene instance, zaustavljena ažuriranja i starost sigurnosne kopije. Problemi se vide pod „Needs your attention“ i idu operateru e-poštom (isti problem najviše svakih 6 sati). Bez poslužitelja e-pošte samo na nadzornoj ploči. | Upisati poslužitelj e-pošte u čarobnjaku za postavljanje. |
| `deploy/cloud/backup-offsite.sh`, `OFFSITE_REPO`, `OFFSITE_PASSWORD_FILE`, `OFFSITE_KEEP_DAYS`, program `restic` (cloud: kopija izvan poslužitelja) | Bez skripte, bez `restic` ili bez `OFFSITE_REPO` sigurnosne kopije su samo na istom poslužitelju: ako on otkaže, nestaju i one. Skripta kaže što nedostaje. Bez datoteke s lozinkom nitko ne može pročitati kopije. | `sudo apt install restic`, `OFFSITE_REPO` u `.env`, zatim `--init` i `--cron`. Datoteku s lozinkom čuvati i na papiru. |
| `server.py`, `waitress`, `PCL_WSGI`, `PCL_HTTP_THREADS` (web poslužitelj za portal i instance) | Bez `waitress` (stara slika bez novog `pip install`) portal i aplikacija pokreću se kao prije s Flask testnim poslužiteljem i to javljaju pri pokretanju. Bez `server.py` se ne pokreću. `PCL_WSGI=flask` nameće stari način, `PCL_HTTP_THREADS` (16) = istodobni zahtjevi. | `pip install -r requirements.txt` ili `bash deploy/cloud/start.sh`. |
| `MAIL_SMTP_*` kupca (🔑 API keys → Company e-mail) za obavijesti | Ako je kupac upisao svoj poštanski sandučić, obavijesti idu preko njega. Bez unosa, ili ako ne uspije, e-pošta ide kao prije preko poštanskog računa platforme. | Ništa nije potrebno. |
| `PCL_RECONNECT_INTERVAL` (cloud: upravitelj u redovitim razmacima ponovno povezuje portal i Caddy s mrežama instanci) | Bez vrijednosti vrijedi 300 sekundi; `0` = samo jednom pri pokretanju upravitelja. Nakon ponovnog pokretanja ili ponovnog stvaranja Caddyja ili portala Docker novi spremnik ne povezuje sam s mrežama `hs-net-<label>`; do sljedećeg prolaza instance nisu dostupne preko Caddyja. Odmah pomaže `bash deploy/cloud/start.sh` ili `bash deploy/cloud/refresh-instances.sh`. Ako povezivanje ne uspije, u statusu upravitelja stoji `network_warnings`. |
| `github_repo.py`, `GITHUB_DEV_TOKEN`, `GITHUB_DEV_REPO` (🔑 API keys → GitHub development, pravo „May work on your GitHub repository“; cloud i lokalno) | Bez tokena i repozitorija (owner/name) ili bez prava agenti ne vide alat `github`. Sa oba čitaju JEDAN uneseni repozitorij preko GitHub sučelja (datoteke, grane, rezultate testova iz Actions). Slanje datoteka, pull request i merge rade tek nakon tvoje suglasnosti, samo na grane `casorix/…`, nikada na glavnu granu, nikada u CI/Git datoteke poput `.github/` i ništa što liči na ključ. Merge samo za vlastiti pull request sa zelenim testovima. Na poslužitelju se ništa ne izvršava. Bez `github_repo.py` aplikacija se ne pokreće. Koristi fine-grained token samo za taj repozitorij. |
| `deploy/cloud/start.sh`, `Caddyfile.simple`, `CADDYFILE` (cloud: postavljanje za početnike) | Bez `start.sh` put vodi preko `install-cloud.sh` s više pitanja. `bash deploy/cloud/start.sh` po potrebi instalira Docker, postavlja tri pitanja (domena, e-pošta, domena instanci), pokreće sve i prikazuje adresu, kod za postavljanje i prosljeđivanje portova na ruteru. Bez domene portal radi preko IP adrese bez HTTPS-a (samo za testiranje). `CADDYFILE` bira Caddy datoteku (samo portal ili portal i instance). |
| `firmenpost.py`, `MAIL_IMAP_*`, `MAIL_SMTP_*`, `MAIL_FROM`, `PCL_MAIL_SEND_DAY` (poštanski sandučić tvrtke) | Ako `firmenpost.py` nedostaje, CASORIX se ne pokreće. Bez pristupnih podataka za poštu (🔑 API keys → Company e-mail) agenti javljaju da čitanje/slanje nije podešeno. Pogrešni podaci ili portovi osim 993/143 i 587/465 odbijaju se jasnom rečenicom. Pošta se šalje samo nakon odobrenja, najviše `PCL_MAIL_SEND_DAY` (30) dnevno. | Kupac unosi poštanski sandučić u sučelju i dozvolu „May read and answer e-mail“ postavlja po agentu. |
| `stripe_api.py` (cloud: plaćanje preko Stripe-a) | Ako datoteka nedostaje, portal se ne pokreće. Bez Stripe pristupa (operatorski dio → Payments: ključ, webhook tajna, ID-jevi cena) plaćanje je isključeno: kupci samo šalju želju za paketom, a operator ga ručno aktivira. Webhook sa pogrešnim potpisom ili prestarim vremenom se odbija. Kad se pretplata otkaže ili nije plaćena, instanca se vraća na nivo Probni, podaci ostaju. | Operator unosi Stripe pristup u pregledaču i prvo testira u test režimu. |
| `designs.py`, `design_review.py`, `PORTAL_INTERNAL_URL` (cloud: trgovina dizajnima) | Ako jedna od datoteka nedostaje, CASORIX ili portal se ne pokreće. Bez postavljene AI provere (operatorski dio → Design shop) poslati dizajni ostaju na „čeka AI proveru“ i ne mogu se odobriti. Ako instanca ne može da dosegne portal, ostaje uobičajen izgled. Dizajn sa skriptom, linkom ili nepoznatim poljem odbija se već pri slanju. | Operator unosi AI proveru u pregledaču i svaki dizajn lično potvrđuje. |
| `anbieter.py` (popis pružatelja za agente i AI provjeru) | Ako datoteka nedostaje, ne pokreće se ni CASORIX ni portal. AI provjere u trgovini dizajnima nude iste mrežne pružatelje kao agenti (npr. Gemini, Grok, Mistral, DeepSeek, OpenRouter), bez lokalnih modela, CLI pretplata, Bedrock, Vertex i Azure. Ako se popis modela ne učita, ostaju fiksni nazivi ili polje za unos. | U operatorskom dijelu → Design shop za svaki AI odaberite pružatelja, unesite ključ, pritisnite „Save and load the models“ i odaberite model. AI 2 mora biti drugi model. |
| `design-shop/catalog/*.json` (primjeri dizajna poput „Tree“, predlošci u dizajnerskom studiju `/account/designs/studio`) | Ako mapa ili datoteka nedostaje, dizajnerski studio prikazuje samo ostale predloške ili „Empty“; kupci i dalje mogu izrađivati, provjeravati, slati i prodavati. Neispravan predložak se tiho preskače. | Vratite datoteku iz repozitorija (`git checkout -- design-shop/catalog`). Upute za kupce: [docs/kunden-anleitung-design-studio.md](docs/kunden-anleitung-design-studio.md). |
| Trgovina dizajnima `/designs` i ulaz `/designs/upload` (portal) | Ako još nema odobrenih dizajna ili svjetova, trgovina umjesto prazne stranice prikazuje „The shop is being built up“ s gumbom „Upload your world“ i objašnjenjem koraka. Posjetitelji koji nisu prijavljeni preko „Upload your world“ dolaze do prijave ili registracije, a zatim izravno u dizajnerski studio. Nepoznate adrese prikazuju stranicu pogreške s putovima do početne stranice, trgovine i popisa tvrtki (sučelja pod `/api/` odgovaraju u JSON-u). | Ništa ne treba raditi; čim operator odobri prvi dizajn, on se pojavljuje u trgovini. |
| Paket svijeta u dizajnu (`world`: slike po ulozi, raspored, kretanje, riječi) | Ako dizajn u upotrebi nema svijet, grafički izbornik ne prikazuje stavku „✨ …“; grad, kozmos i molekula ostaju. Ako nedostaje obavezna slika (vodstvo, tim, član) ili svijet sadrži kod, poveznice ili nepoznata polja, dizajn se odbija već pri slanju. Ako je bio odabran vlastiti svijet, a dizajn se isključi, aplikacija ponovno prikazuje grad. | U dizajnerskom studiju (`/account/designs/studio`, odjeljak 10) prenesite slike koje nedostaju i pošaljite ponovno. |
| Rast prema bodovima u svijetu (`world.levels`, `world.buildings`, raspored `harbour`, primjeri `harbour.json` i `tree.json`) | Bez razina i zgrada svaka tvrtka izgleda isto, bez obzira na broj bodova. Ako tvrtka nema djelatnost (profil u imeniku), dobiva samo zgrade bez djelatnosti. Ako se izbriše memorija preglednika, animacija gradnje jednom se preskače; sam grad ostaje isti jer se računa samo iz bodova. Neispravne razine ili zgrade provjera odbija pri slanju. | U dizajnerskom studiju, odjeljak 11, unesite razine i zgrade te ponovno pošaljite. Djelatnost vlasnik postavlja u profilu tvrtke u imeniku. |
| PNG/WebP/JPEG slike u svjetovima (`world.figures`, slike razina i zgrada; `designs.clean_raster`, potreban je `pillow`) i predložak `design-shop/catalog/ottoman-city.json` (raspored `scene`: jedna naslikana slika osmanskog lučkog grada iz `design-shop/generators/assets/ottoman-panorama.jpg` cijeli je svijet, svaka tvrtka stoji s natpisom na stalnoj znamenitosti iz `world.spots`, unutra je uprava kod palače, a odjeli na drugim mjestima, golubovi pismonoše lete po isprekidanim lukovima između partnerskih tvrtki) i `design-shop/catalog/ottoman-city-iso.json` (osmanski grad u izometrijskom prikazu: palača = uprava, srednje zgrade = odjeli, kuće = zaposlenici, ulice između parcela, svi gradovi u zajedničkom krajoliku s poljima, šumama, rijekom i seoskim cestama, golubovi pismonoše između partnerskih tvrtki, partnere spaja popločana cesta s konjskim kolima, gradovi se vrtovima meko stapaju s krajolikom, obalni gradovi imaju luku s brodicama; raste s bodovima, klik na zgradu otvara unutarnji prikaz, izrađuje ga `design-shop/generators/ottoman_city.py`) | Bez `pillow` provjera odbija svaku PNG sliku; SVG svjetovi rade dalje. Slika koja nije pravi PNG/WebP/JPEG ili je i nakon smanjivanja veća od 1,6 MB odbija se pri slanju. Slika bez prozirnosti koja bi kao PNG bila prevelika sprema se kao JPEG. Svijet sa `scene` bez kulise ili s manje od 2 mjesta se odbija (aplikacija se vraća na mrežu). Logo i pozadina aplikacije ostaju samo SVG. KI za provjeru ne vide PNG slike, zato ih `/admin/designs` prikazuje operateru. Bez predloška on samo nedostaje u popisu dizajn-studija. | `pip install -r requirements.txt`; spremite sliku manju (najduža strana 768 px za figure, 1600 px za kulisu i tlo je dovoljno). Predložak ponovno izraditi: `python design-shop/generators/ottoman_city.py`. |
| Lanac provjere u trgovini dizajna (portal: AI 1 `review_*`, druga, drukčija AI `review2_*` pod `/admin/designs`, `design_review.review_chain`, e-pošta „All green“ operateru), upute `/designs/guide` (+ `/designs/guide/example.json`), veliki svjetovi sa slikama (`DESIGN_FIELD_MAX` samo za stranice dizajna) | Bez druge AI, ili ako su obje AI isti model, svaka prijava ostaje na „čeka AI za provjeru“ i ne može se odobriti. Bez poslužitelja e-pošte ne stiže e-pošta „All green“, stanje se vidi samo pod `/admin/designs`. Ništa se ne objavljuje bez operaterova „Approve“. Prije ove izmjene svjetovi sa stvarnim slikama (tekst dizajna veći od 500 KB) gubili su se pri slanju uz „File too large“. | Pod `/admin/designs` unijeti AI 1 i drukčiju AI 2, u operaterskom dijelu postaviti poslužitelj e-pošte. Svjetovi bez JSON-a: učitati samo slike s nazivima uloga kao ZIP (vidi `/designs/guide`). |
| Datoteka postavki `world.json` u ZIP-u sa slikama (`designs.parse_plan`, primjer `/designs/guide/world.json`) i pokret za svaku zgradu (`world.buildings[].motion`) | Bez `world.json` CASORIX razvrstava slike po nazivima datoteka kao i dosad. Druge riječi u `world.json` (npr. `city`, `assets`, `dock`, putanja umjesto naziva datoteke) CASORIX pridružuje pojmovima; nepoznato i slike kojih nema u ZIP-u izostavlja, a studio pokazuje kako je datoteka pročitana. Odbija se samo nečitljiva datoteka (nije JSON, prevelika). Stari svjetovi bez `motion` kod zgrada ostaju isti, njihove zgrade stoje mirno. | Preuzeti primjer s `/designs/guide`, prilagoditi nazive datoteka i staviti ga u ZIP sa slikama. |
| Jedinstveni popis pojmova (`designs.LAYOUTS`/`ROLES`/`MOTION_TXT`/`PLACES`/`SIZES`/`WORDS`, pridruživanje `designs.SYNONYMS`/`designs.term`, uputa `/designs/guide#terms`) | Riječ koje nema u `SYNONYMS` ne pridružuje se: u `world.json` se izostavlja uz napomenu, u JSON-u dizajna je pogreška s popisom pojmova. Stari spremljeni svjetovi (`orbits`, `harbour`, `orbit`, `dock`, `water`, `s`/`m`/`l`) pri provjeri se prebacuju na pojmove, aplikacija razumije oba. | Koristiti pojam iz `/designs/guide#terms` ili riječ u `designs.SYNONYMS` pridružiti točno jednom pojmu (test `test_begriffe_eindeutig`). |
| Mjesta `spots` u `world.json` (oslikani svijet, raspored `scene`) i alat agenta `world_package` (pravo `write_files`, `agent_tools.world_package`) | Bez `spots` ZIP sa slikama ne može napraviti oslikani svijet: raspored `scene` traži najmanje 2 mjesta, inače portal odbija svijet. Neispravna mjesta izostavljaju se uz napomenu. Bez prava `write_files` agent ne vidi `world_package` i ne može provjeriti i zapakirati svoju mapu svijeta; bez `world.json` alat razvrstava slike po nazivima datoteka. | U `world.json` upisati `"spots": [{"x": 50, "y": 40}, …]` (postotak slike, prvo mjesto je najvažnije); agentu dati pravo `write_files`. |
| Okretanje/naginjanje vlastitih svjetova (`world.view` s `rotate`/`tilt`, kvačice u studiju i kod „samo učitaj“, `designs.VIEW_OPTIONS`) | Bez `view` (zadano) svijet ostaje ravan i vodoravan: gumbi za okretanje i naginjanje su skriveni, povlačenje desnom tipkom miša samo pomiče. Zumiranje uvijek radi i nije opcija; staro `view.zoom` se zanemaruje. Nepoznate opcije dizajn-JSON odbija, a `world.json` ih izostavlja uz napomenu. | Pri slanju označite „Visitors may turn the world around“ ili „… tilt the world back“, ili upišite `"view": {"rotate": true, "tilt": true}`. |
| Kupljeni svjetovi i izgledi u grafičkom izborniku (`loadOwned` u `static/index.html`, polje `owned` iz `/api/instance-designs/<label>`), dizajn i trgovina samo u izborniku profila | Bez portala (nije način oblaka) ili ako portal ne odgovara, izbornik prikazuje samo ugrađene prikaze i trenutačno aktivan svijet; pokušava ponovno svake 2 minute. Starija inačica portala bez `owned` prikazuje samo vlastite i aktivne dizajne. | Ažurirajte portal i instancu (`git pull`, `start.sh`). Odabir dizajna i otvaranje trgovine idu preko izbornika profila (krug gore desno). |
| Odjava samo u izborniku profila (`#btnLogout` u `static/index.html`) | S računima (oblak) „Sign out“ je samo u izborniku profila, više ne u bočnoj traci. Bez računa (lokalno s `APP_TOKEN`) nema izbornika profila, pa „Sign out“ ostaje u bočnoj traci pod Account. | Ažurirajte instancu (`git pull`, `start.sh`). Odjava: krug gore desno → „🚪 Sign out“. |
| „Samo učitaj“ u dizajnerskom studiju (SVG, PNG, WebP ili JPEG slike ili ZIP do 50 MB, CASORIX raspoređuje slike prema nazivu datoteke) | Ako je ZIP oštećen, veći od 50 MB ili ne sadrži slike, studio javlja upravo to; prevelika slika (preko 12 MB) se izostavlja, a ostatak se ipak izrađuje. README, JSON i datoteke za pregled (`preview`, `cover`) se preskaču. Slike na jednobojnoj svijetloj podlozi se izrezuju, prevelike slike nalik fotografijama postupno se smanjuju umjesto da budu odbijene. Ako CASORIX ne prepozna ulogu, koristi drugu sliku za nju. | Jasno imenujte slike (npr. `lead.png`, `team.png`, `stage-01-seedling.png`) i ponovno učitajte, ili u studiju zamijenite pojedinačne slike. |
| `docs/welt-schema.md` (točna struktura datoteke dizajna i zadatak za AI za slike) | Samo upute, program radi i bez njih. Ako nedostaju, nema predloška za zadatke AI-ju. | Vratite ih iz repozitorija. |
| `portal.py`, `portal_mail.py`, `plans.py`, `PORTAL_DB`, `PCL_SETUP_CODE` (cloud: portal sa čarobnjakom za podešavanje) | Bez `PCL_SECRET_KEY` (najmanje 32 znaka) portal se ne pokreće i to kaže u logu. Bez `PCL_SETUP_CODE` pri svakom pokretanju bez operatera stvara nasumičan kod u logu (`docker compose logs casorix-portal`). Ako baza `PORTAL_DB` (`/data/portal.db`) nedostaje, čarobnjak počinje ispočetka. Ako `plans.py` ili `portal_mail.py` nedostaje, portal se ne pokreće (ImportError u logu). | Standardno pokretanje: `docker compose --env-file .env -f deploy/cloud/docker-compose.yml up -d`, zatim otvorite port 8800 u pregledaču i prođite kroz čarobnjak. |
| `PCL_TELEGRAM` (Telegram uključen/isključen) | Lokalna verzija (Pi/laptop): Telegram je uključen kao i prije čim su postavljeni `TELEGRAM_BOT_TOKEN` i `TELEGRAM_CHAT_ID`. S `PCL_TELEGRAM=0` je isključen i skriven (nema bota, 🔑 unosa ni ☁️ usluge), poruke stižu samo u 📬 Mail. U cloud načinu (`PCL_CLOUD=1`) Telegram je isključen bez `PCL_TELEGRAM=1`. | Lokalno ne treba ništa raditi. U cloudu postavite `PCL_TELEGRAM=1` samo po potrebi i unesite oba Telegram ključa. |
| `TELEGRAM_CMD_CHAT_ID` (drugi chat samo za naredbe, neobavezno) | Bez njega: naredbe koje morate sami izvršiti stižu kao zasebna poruka „⌨️ COMMAND for you“ u isti chat kao pošta. Sama pošta ostaje kao i dosad. | Napravite grupu sa sobom i botom, ondje napišite `/start`, upišite navedeni ID, ponovno pokrenite. |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` (ispis e-poštom, cloud: pod 🔑 API keys › E-mail printing) | Bez njih nema ispisa e-poštom. Udaljeni pisači po adresi i CUPS host i dalje rade. Cloud: samo javni mail poslužitelji na portovima 25/465/587/2525. | Unesite podatke mail računa ([docs/cloud-modus.md](docs/cloud-modus.md)). |
| Python paket `cryptography` | Prozor 🔑 API keys javlja da paket nedostaje i ništa ne sprema. Ključevi u `.env` i dalje rade. | `./venv/bin/pip install -r requirements.txt` (Windows: `venv\Scripts\pip install -r requirements.txt`). |
| `growth.py` (programska datoteka) | CASORIX se ne pokreće (pogreška pri uvozu). | Ponovno pokrenite `git pull`, datoteka je dio programa. |
| Svijet projekta nikad nije odabran | Projekt prikazuje svijet svemira s njegovim razinama i pojmovima. | Ništa ne treba raditi. Svjetovi Svemir i Atom više se ne nude u izborniku grafike. |
| Datoteke logotipa u `static/logo/` (`casorix.svg` + PNG) | Bočna traka i stranica za prijavu prikazuju prazno polje za sliku, kartica preglednika nema ikonu. Ako nedostaje samo `casorix.svg`, preglednik koristi PNG ikonu. Sve ostalo radi normalno. | Ponovno pokrenuti `git pull`. PNG datoteke mogu se ponovno izraditi iz SVG-a s `node docs/logo/logo_png.js` ([upute](docs/logo-prompt.md), na njemačkom). |
| Raniji svijet (Ceh, Tycoon, Gizmo grad) spremljen u projektu | Projekt automatski prikazuje svemir. Bodovi, razina i rangovi ostaju isti, mijenjaju se samo nazivi i ikone. | Ništa ne treba raditi. |
| Danas nema poziva umjetne inteligencije (operativni centar, 💶 u traci) | Prikazuje 0 $ odnosno „no calls“. | Ništa nije potrebno. Troškovi su procjene, vlastite cijene putem `PCL_PRICES` u `.env`. |
| Tablica `firm_links` (starija `data.db`) | Pri pokretanju se automatski stvara prazna: u gradu i kozmosu još nema suradnje. | Ništa. |
| Postavka `coop:<projekt>` (prepuštanje) | Ako nedostaje, tvrtka smije primati i prepuštati naloge (oboje uključeno). | Isključi po tvrtki u prozoru 🤝 Collaboration. |
| Mape `partner/` i `input/from-<tvrtka>/` | Stvaraju se automatski pri prvom prepuštanju. Ako partnerska tvrtka nedostaje (obrisana), naručitelj nastavlja bez njezina izvješća; ako je naručitelj obrisan, nalog stiže partnerskoj tvrtki kao njezina pošta. | Ništa. |
| Postavka `public:<projekt>` (🌐 Website) | Ako nedostaje, tvrtka nema javnu web-stranicu ni obrazac za naloge. Bez imena, adrese i e-pošte CASORIX odbija objavljivanje. | U prozoru 🌐 Website unesi domenu i obvezne podatke. |
| Mape `www/` i `.public/` | Ako nedostaje `www/index.html`, ništa se ne objavljuje. Ako nedostaje `.public/` (obrisana), domena prikazuje „404“. | Neka tim izradi stranicu u `www/`, zatim ponovno „🌐 Publish“. |
| `PCL_PUBLIC_TARGET`, `PCL_PUBLIC_BASE`, `TRUST_PROXY` (.env) | Bez `PCL_PUBLIC_TARGET` prozor prikazuje samo opći DNS savjet, bez `PCL_PUBLIC_BASE` nema besplatne adrese `<tvrtka>.<osnova>`. Bez `TRUST_PROXY=1` iza Caddyja svi posjetitelji dijele jednu IP adresu, a time i ograničenje od 5 zahtjeva na sat. | Upiši ih u `kunde.env`. |
| `deploy/cloud/Caddyfile` | Bez Caddyja (ili drugog proxyja s HTTPS-om) domene kupaca nisu dostupne s interneta. | Kopiraj primjer, prilagodi adresu i port. |
| Čarobnjak „＋ New project“ i 🚀 Setup guide (`company_templates.KEYWORDS`, postavka `setup_hide:<projekt>`) | Ako nijedna riječ opisa ne odgovara predlošku, čarobnjak preporučuje „Service business“. Bez AI ključa tvrtka se stvara s „AI kasnije“, a vodič zatim vodi do ključa. Vodič provjerava svaki korak na stvarnim podacima i ne sprema ništa osim skrivanja. | Ništa. |
| 🧾 Taxes i 🧾 Billing profile (`steuer.py`, postavke `tax:<projekt>` i `billing_profile`, EU servis VIES) | Ako VIES nije dostupan, broj ostaje „pending“ i ponovno se provjerava svakih `PCL_TAX_RECHECK_HOURS` (6) sati. Bez unesene registracije agenti ne obračunavaju PDV i pišu „VAT to be confirmed by the owner“. Turski porezni brojevi provjeravaju se samo kontrolnom znamenkom. | Ništa, kasnije pritisni „🔄 Check again“. |
| 🏆 Company directory (`rangliste.py`, postavka `listing:<projekt>`, tablica portala `listings`, stranice `/ranking` i `/firm/…`) | Bez cloud načina ili bez `PCL_PORTAL_URL`/`PCL_LABEL` profil se ne može uključiti. Ako portal nije dostupan, stari unos ostaje, a prozor prikazuje pogrešku; ponovno se šalje pri sljedećem spremanju ili ponovnom pokretanju. Nevažeći logo (nije PNG/JPEG/WebP) jednostavno se izostavlja. | Ništa, kasnije ponovno pritisni „Save“. |
| `laender.py` (popis svih zemalja i jezika za imenik tvrtki) | Ako datoteka nedostaje, ne pokreće se ni instanca ni portal (pogreška pri uvozu). Nepoznate oznake zemalja ili jezika u profilu odbacuju se pri spremanju. |
| 📨 Requests (Portal `requests`/`request_blocks`, `/firm/…/request`, `/account/requests`, `/api/instance-requests/<label>`, token `lead-v1`, `PCL_REQUEST_MIN_DAYS`) | Bez cloud načina prozor prikazuje samo napomenu. Ako portal nije dostupan, prikazuje se pogreška i ništa se ne prosljeđuje. Bez poslužitelja e-pošte u portalu nema obavijesti e-poštom; upit se ipak vidi pod Account → Requests. Bez `PCL_REQUEST_MIN_DAYS` vrijedi 14 dana. Ako tvrtka nema voditelja, upit se ne može proslijediti. |
| 🏅 Mjesečno rangiranje (`wertung.py`, Portal `listing_stats`/`rank_months`/`rank_frozen`, `/ranking/how`) | Ako datoteka nedostaje, ne pokreće se ni instanca ni portal (pogreška pri uvozu). Ako instanca ne pošalje brojeve (portal nedostupan, stara verzija), tvrtka stoji bez mjesta pod „Not yet rated“. Zaključani mjeseci više se nikad ne mijenjaju. |
| 🏆 Mjesto i zvjezdice u traci (`GET /api/instance-listing/<label>`, token `listing-v1`, `PCL_PORTAL_PUBLIC`) | Bez cloud načina ili bez upisa u imenik oznaka se ne prikazuje, sve ostalo radi. Ako portal nije dostupan, ostaje posljednje poznato stanje (ili se ništa ne prikazuje); ponovno se pita najviše svakih 10 minuta. Bez `PCL_PORTAL_PUBLIC` (ili ako je ondje IP adresa) klik ne otvara stranicu. |
| 🧾 Ponuda, narudžba, račun (`auftrag.py`, Portal `orders`/`billing`, `/account/business`, `/account/iban-confirm`, `pypdf`) | Ako datoteka nedostaje, ne pokreće se ni instanca ni portal (pogreška pri uvozu). Bez podataka za račun tvrtka ne može slati ponude; bez podataka za naplatu kupac ne može naručiti. Bez `pypdf` portal odbija svaki račun (ne može ga provjeriti). Bez poslužitelja e-pošte novi IBAN vrijedi odmah, ali je 48 sati označen; s poslužiteljem tek nakon potvrde e-poštom. |
| ⭐ Ocjene kupaca (`bewertung.py`, Portal `ratings`/`rating_reports`, `/admin/ratings`) | Ako datoteka nedostaje, portal se ne pokreće (uvoz), instanca radi dalje. Bez AI-ja za provjeru (postavlja se pod „Design shop”) ocjene s tekstom pojavljuju se tek kada ih operater odobri pod `/admin/ratings`; same zvjezdice pojavljuju se odmah. Ocjenjivanje je moguće samo nakon „plaćeno”, 30 dana. |
| 📎 Datoteke uz narudžbu (`auftragsdateien.py`, Portal `order_files`, instanca `input/from-requests/`) | Ako datoteka nedostaje, ne pokreće se ni instanca ni portal (uvoz). Bez Pillowa ili pypdfa slike odnosno PDF-ovi se odbijaju, tekst i dalje radi. Dopušteni su samo PDF, PNG, JPEG, WebP, TXT, CSV, Markdown i JSON do 10 MB, 10 datoteka po strani; svaka se datoteka provjerava i ponovno zapisuje. Ako portal nije dostupan, „Get customer files”/„Send files” prijavljuju pogrešku, ništa se ne gubi. |
| Logotip tvrtke `.logo.png` / `.logo.jpg` / `.logo.webp` u mapi projekta | Tvrtka u gradu i kozmosu nema logotip, sve ostalo radi normalno. | U prozoru s informacijama o tvrtki (🏙/🌌, dodirni tvrtku) pod „Logo“ odaberi 🖼 Hochladen: PNG, JPEG ili WebP, najviše 2 MB. |
| Još nema projekta | Grad i kosmos prikazuju "No company yet". | Gumbom "＋ New project" s lijeve strane napravite tvrtku (praznu ili iz predloška). |
| Preglednik ništa ne sprema (privatni prozor) | Svijetlo/tamno, odabrana grafika (svemir, vrsta organigrama, atom, nacrt), pomaknute kartice organigrama, otvorene/zatvorene kategorije bočne trake (i popis projekata), pokreti i način pomoći pri svakom se učitavanju vraćaju na zadano. | Koristite običan prozor; podaci projekata nisu pogođeni. |
| Agenti u nacrtu leže jedan preko drugoga (npr. svi na istom mjestu) | Linije veza se ne vide. Pri otvaranju nacrta CASORIX ih jednom automatski razmješta i to javlja. | Ništa, ili pritisnite „🗂 Arrange“. |
| Povijest za gumb ← (prethodna grafika) | Povijest postoji samo u otvorenoj kartici. Nakon ponovnog učitavanja ili u novoj kartici ← je sivo dok ponovno ne promijenite grafiku. | Ništa. |
| Neki drugi jezik osim engleskog na nadzornoj ploči | Nadzorna ploča, upute agentima, predlošci i sustavski tekstovi su na engleskom. Ono što sami upisujete u polja ostaje na vašem jeziku, a agenti odgovaraju i izvještavaju na jeziku na kojem pišete. | Neka preglednik prevede (Chrome/Edge: desni klik → „Prevedi“). |
| Nema prave umjetne inteligencije u projektu (samo `mock` ili bez pružatelja) | Fiksne poruke u Telegramu i u poštanskom sandučiću (npr. „✅ Done“, napomene o odobrenju) ostaju na engleskom jer ih nema tko prevesti. Izvješća agenata ipak stižu na vašem jeziku čim agenti imaju umjetnu inteligenciju. | Dajte CEO-u (ili drugom agentu) pravu umjetnu inteligenciju; od tada ona automatski prevodi poruke. |
| `PCL_TRANSLATE` u `.env` (zadano `1`) | Uz `PCL_TRANSLATE=0` sve fiksne poruke ostaju na engleskom i nema dodatnih poziva umjetnoj inteligenciji za prijevode. Bez unosa se prevodi. | Uklonite redak ili postavite `PCL_TRANSLATE=1`, ponovno pokrenite CASORIX. |
| Vaš jezik još nije prepoznat (svježa instalacija ili samo kratke poruke poput „ok“) | Do vašeg prvog duljeg teksta (otprilike od 12 slova, ne naredba) fiksne poruke ostaju na engleskom. | Napišite zadatak ili poruku u chatu na svom jeziku. |
| `handover/assignment-<broj>.md` u mapi projekta | CASORIX stvara datoteku pri prvom koraku zadatka. Ako je izbrisana, zadatak se nastavlja, samo sljedeći model ne vidi dosadašnje stanje. | Ništa. S `PCL_HANDOVER=0` u `.env` datoteka se ne piše. |
| `handover/assignment-<broj>.state.json` u mapi projekta | CASORIX stvara datoteku čim agent prijavi svoje stanje rada (`progress`). Ako nedostaje, nasljednik dobiva samo zapisnik bez strukturiranog stanja (cilj, napravljeno, otvoreno, odluke, sljedeći korak). | Ništa, nastaje ponovno u sljedećem krugu. |
| Vještine (`.md`) agenta | Bez vještina agent radi kao i dosad prema svojim radnim uputama. Ako na vrhu datoteke nedostaje `name` ili `description`, CASORIX uzima prvi naslov i prvi odlomak. | Povucite datoteku pod „AI team → Skills“ ili u panel agenta. |
| Rezervna umjetna inteligencija (agent → postavke „Backup AI“ ili `PCL_TOKEN_FALLBACK`) | Bez unosa CASORIX ne prebacuje sam kada nestane tokena: zadatak čeka i nastavlja nakon 5, 10, 20 … minuta ili odmah nakon što promijeniš model. Unos bez ključa ili s pružateljem koji se ne nudi preskače se. | Po želji upiši `pružatelj/model`, npr. `openrouter/deepseek/deepseek-chat`. |
| `PCL_AUTO_RESUME`, `PCL_RETRY_MIN`, `PCL_RETRY_MAX` u `.env` | Zadano: uključeno, prvo čekanje 5 minuta (udvostručuje se, najviše 120), najviše 6 pokušaja. Nakon toga zadatak se smatra neuspješnim. S `PCL_AUTO_RESUME=0` zadaci kod pogreške i nakon ponovnog pokretanja odmah propadaju, kao prije. | Ništa, ili promijenite vrijednosti u `.env` i ponovno pokrenite CASORIX. |
| Stupci `retries` i `retry_at` (starija `data.db`) | Dodaju se automatski pri pokretanju. | Ništa. |
| Rust mapa za izgradnju `.rust/<ime>/target-<verzija>-<oznaka>` | Svaka verzija Rusta gradi u vlastitoj mapi, pa stari ostaci izgradnje više ne uzrokuju pogrešku E0514. Stara mapa `target/` ostaje i više se ne koristi. | Ništa. Ako vam treba prostor, sami izbrišite stare mape `.rust/*/target`. |
| Ollama, CLI agent ili Cloudflare Workers AI u Cloud verziji (`PCL_CLOUD=1`) | Cloud verzija nudi samo online API-je koje poznaje i Hermes Agent. Ovi pružatelji nedostaju na popisu, pozivi se prekidaju uz napomenu, a pogođeni agenti pojavljuju se pod „⚠ Models“. Cloudflare ostaje kao pružatelj slika. | Pod „⚠ Models“ prebacite agente na online pružatelja i unesite njegov ključ pod 🔑 API keys. |
| Pristup za AWS Bedrock (`AWS_BEARER_TOKEN_BEDROCK` ili `AWS_ACCESS_KEY_ID` + `AWS_SECRET_ACCESS_KEY`), `AWS_REGION` | Bez pristupa Bedrock nije postavljen, pozivi se prekidaju porukom „No API key“. Bez regije važi `us-east-1`, nevažeća regija prekida prije poziva. | Bedrock API ključ ili IAM par ključeva s pravom `bedrock:InvokeModel` upisati pod 🔑 API keys odnosno u `.env`. |
| `VERTEX_SERVICE_ACCOUNT_KEY`, `VERTEX_PROJECT_ID`, `VERTEX_REGION` (Google Vertex AI) | Bez ključa servisnog računa Vertex nije postavljen. Bez projekta CASORIX uzima projekt iz datoteke ključa, bez regije `global`. Nevažeći JSON ili pogrešan ključ prekida uz napomenu. `VERTEX_CREDENTIALS_PATH` (putanja do datoteke) važi samo lokalno, nikad u cloudu. | Izraditi servisni račun s ulogom „Vertex AI User“, preuzeti JSON ključ i cijeli ga kopirati u polje. |
| `AZURE_FOUNDRY_API_KEY` uz `AZURE_FOUNDRY_RESOURCE` (ili `AZURE_FOUNDRY_BASE_URL`) | Bez oba Azure nije postavljen. Adrese izvan Azurea (`*.openai.azure.com`, `*.services.ai.azure.com` …) se odbijaju. Bez modela (= naziv deploymenta) Azure javlja grešku. | Upisati naziv resursa i ključ iz Azure portala, `AZURE_FOUNDRY_API_STYLE=anthropic` samo za Claude deploymente, kod agenta kao model upisati naziv deploymenta. |
| Alibaba Coding Plan, Tencent TokenPlan, OpenCode Go u Cloud verziji | Prema uvjetima pružatelja ovi pretplatni planovi dopušteni su samo u alatima za programiranje, ne za pozive iz poslužiteljskih aplikacija ili automatizacije. Zato ih cloud ne nudi, pogođeni agenti pojavljuju se pod „⚠ Models“. | Koristiti pay-as-you-go ključ istog pružatelja (npr. Qwen Cloud/DashScope, Tencent TokenHub, OpenCode Zen) i prebaciti agente pod „⚠ Models“. |
| Datoteka `cloud_plattformen.py` | Bez datoteke CASORIX se ne pokreće (app.py je treba za Bedrock, Vertex i Azure). | Preuzeti kompletno ažuriranje (`git pull`). |
| `PCL_CLOUD_CLI` i `HS_AI_CLI` (Cloud verzija, zasad samo za testiranje) | Bez oba, „Claude (CLI)“ može se odabrati u Cloud verziji, ali se pozivi prekidaju uz napomenu. S oba radi samo ovaj program, uvijek bez vlastitih alata. „ChatGPT (Codex CLI)“, slobodna CLI naredba, radionica i shell ostaju zaključani u Cloud verziji. Kasnije će ponovno biti uklonjeno. | Izgradite image s `HS_AI_CLI=1`, upišite `PCL_CLOUD_CLI=1` u `.env` operatera. Claude: token iz `claude setup-token` unesite u instanci pod 🔑 API keys. |
| Ključ pružatelja slika ili videa (`IMAGE_PROVIDER` odnosno `VIDEO_PROVIDER`: xAI, Together, DeepInfra, Fireworks, Recraft, Seedream, MiniMax, Black Forest Labs, Ideogram, Stability AI, Runway, Luma, DashScope, fal, Replicate, Higgsfield, Vidu, PixVerse, LTX) | Alat za slike ili video javlja „… is missing“ i ništa ne stvara. Pružatelji bez referentnih slika odbijaju zadatke s referentnom slikom prije poziva, pa nema troškova. Testirano samo sa simuliranim odgovorima. | Unesite ključ pod 🔑 API keys (Cloud) odnosno u `.env`, odaberite pružatelja u `IMAGE_PROVIDER` odnosno `VIDEO_PROVIDER` (popis u `.env.example`). |
| `SEEDANCE_VIDEO_MODEL` (video pružatelj `seedance`) | Zadano je sada Seedance 2.0 (`dreamina-seedance-2-0-260128`, sa zvukom). Stariji modeli poput `seedance-1-0-pro-250528` i dalje rade ako se ovdje upišu. | Ništa, ili upišite drugi model. |
| Popis modela od pružatelja (`medien_modelle.py`, 🔑 API keys → „Models for images and video“, `<PRUŽATELJ>_IMAGE_MODEL`, `<PRUŽATELJ>_VIDEO_MODEL`, `<PRUŽATELJ>_I2V_MODEL`) | „🔄 Load models“ pita pružatelja za njegove trenutne modele (npr. nove verzije Seedancea poput 2.5). Ako ključ nedostaje, pružatelj ne nudi popis ili ne odgovara, prikazuje se poznati popis. Prazno polje = zadani model pružatelja. | Ništa, ili odaberite model s popisa odnosno upišite njegov naziv. |
| `PCL_MEDIA_MODELS_FILE` (neobavezno, JSON datoteka) | Sada se uživo pitaju i Runway i Black Forest Labs (iz njihovog javnog opisa API-ja, bez ključa), Cloudflare, Hugging Face, Fireworks, Alibaba DashScope i MiniMax. Za pružatelje bez popisa (Luma, Kling, Vidu, PixVerse, LTX, Recraft, Ideogram, Stability, NVIDIA, Higgsfield) vrijedi poznati popis plus modeli iz ove datoteke. Ako datoteka nedostaje ili je oštećena, preskače se. | Ništa, ili ondje upišite nove modele, npr. `{"video": {"luma": ["ray-3"]}}`. |
| Higgsfield modeli po tvrtki (`higgsfield_modelle.py`, izbornik „AI team“ → „Image & video models“, `HIGGSFIELD_API_KEY`, `HIGGSFIELD_IMAGE_MODEL`) | Ako su za tvrtku označeni modeli, njezini agenti stvaraju slike odnosno videozapise samo njima, a `IMAGE_PROVIDER` i `VIDEO_PROVIDER` ondje više ne vrijede. Ako ništa nije označeno, sve ostaje kao dosad. Ako nedostaje ključ ili jedna od njegove dvije polovice, alat javlja „The Higgsfield key is missing or incomplete“ i ne nastaju troškovi. Ako zadani model ne prima slike kao predložak, uskače označeni model koji to može. Bez datoteke CASORIX se ne pokreće. Testirano samo sa simuliranim odgovorima. | Unesite ključ pod 🔑 API keys kao `ID ključa:tajna` u jedno polje, zatim označite modele za svaku tvrtku. Ako datoteka nedostaje: preuzmite potpuno ažuriranje (`git pull`). |

## Pristup s interneta

Aplikacija namjerno sluša samo na `127.0.0.1`. Umjesto otvaranja porta koristite tunel.
Ovo je potrebno i ako vaš mobilni usmjerivač ne dopušta dolazne veze (CGNAT).

### Opcija A (preporučeno): Tailscale, privatno, samo za vaše uređaje

```bash
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up                    # otvorite poveznicu za prijavu u pregledniku
sudo tailscale serve --bg 8787       # HTTPS adresa samo u vašem tailnetu
```

Instalirajte Tailscale i na telefon/laptop, pa otvorite prikazanu adresu `https://dexter….ts.net`.
U `.env` dodajte: `TRUST_PROXY=1`, zatim ponovno pokrenite servis.
**Ne** koristite `tailscale funnel`, to bi aplikaciju stavilo na javni internet.

### Opcija B: Cloudflare Tunnel, javna adresa s vlastitom domenom

```bash
# instalirajte cloudflared (vidi developers.cloudflare.com/cloudflare-one/connections/connect-networks)
cloudflared tunnel login
cloudflared tunnel create casorix
cloudflared tunnel route dns casorix agents.vas-domen.de
# ~/.cloudflared/config.yml:  ingress: - hostname: agents.vas-domen.de  service: http://127.0.0.1:8787
cloudflared tunnel run casorix
```

Dodatno se snažno preporučuje: stavite ispred **Cloudflare Access** (prijava e-poštom).
U `.env`: `TRUST_PROXY=1`. Naredbe se mogu mijenjati; u sumnji vrijedi službena uputa.

S `TRUST_PROXY=1` aplikacija se pokreće samo ako `APP_TOKEN` ima najmanje 12 znakova.

## Rukovanje

| Radnja | Kako se radi |
|---|---|
| Napravite agenta | povucite stavku iz palete na površinu (ili kliknite na nju) |
| Povežite | povucite donju točku čvora na drugi čvor (= nadređeni → suradnik) |
| Prekinite vezu | kliknite na liniju veze |
| Pomicanje | povucite čvor; povlačenje pozadine = pomicanje prikaza; kotačić miša = zumiranje |
| Postavke | kliknite čvor → panel desno |
| Dodijelite zadatak | panel → kartica „Aufgaben“ (zadaci) |
| Odobravanje | bočna traka „Freigaben“ (odobrenja) |

## Kako tvrtka radi

Nadređeni dobiva zadatak i **planira** (raspoređuje podzadatke) ili ga sam obavlja. Čim su svi
suradnici gotovi, on se ponovno budi, **čita njihova izvješća**, vraća nedostatke uz povratnu informaciju ili
sažima sve i izvještava svog nadređenog. Tako se rezultat penje kroz koliko god razina.
Status „Waiting for team“ (čeka tim) znači: nadređeni čeka svoje ljude. U kartici zadataka vidite cijelo stablo.

## Svemir i rast

Svaki je projekt mali **svemir** koji raste sa svojim uspjesima. Svemir mijenja samo riječi, ikone i boje
sučelja. Agenti uvijek rade s jasnim pojmovima (zadatak, izvješće, tim), tako da njihova kvaliteta ostaje ista.

| U svemiru | Značenje u timu |
| --- | --- |
| ☀️ Sunce | najviše vodstvo (npr. CEO) |
| 🪐 Planet | odjel ili poslovođa, kruži oko Sunca |
| 🌙 Mjesec | zaposlenik, kruži oko svojeg planeta (tko je još niže, mali je mjesec mjeseca) |
| Razine | ☄️ Asteroid → 🪐 Planet → ☀️ Sunčev sustav → ✨ Zvjezdani skup → 🌌 Galaktika |
| Rangovi agenata | ☄️ Komet → 🌙 Mjesec → 🪐 Planet → ⭐ Zvijezda |

Bodovi se zovu zvjezdana prašina, zadaci se zovu misije. Raniji svjetovi Ceh, Tycoon i Gizmo grad više ne postoje; postojeći projekti automatski prikazuju svemir, bodovi i razine ostaju sačuvani. Sučelje prikazuje nazive na njemačkom.

**Svijet Atom:** Napomena: prikazi Svemir i Atom više se ne nude u izborniku grafike (samo Classic i Modern); ovo opisuje crtež koji je još u kodu. Osim svemira postoji i drugi svijet. Ako u izboru grafike odabereš ⚛️ Atom, za projekt vrijedi svijet Atom, a s 🌌 Weltall ponovno svemir (i u traci rasta, pri proslavi i u Telegramu). Velika kugla = najviše vodstvo, srednje kugle = voditelji timova, male kugle = zaposlenici. Razine: ✴️ Kvark → ⚛️ Atom → 🧪 Molekula → 💎 Kristal → 🧬 Stanica; rangovi: · Neutrino → ⚡ Elektron → 🔴 Proton → 💠 Nukleon (sučelje prikazuje njemačke nazive). Bodovi se zovu energija, zadaci pokusi. Bodovi i granice razina isti su u oba svijeta. Organigram i nacrt zadržavaju posljednji odabrani svijet.

**Upotreba:** Traka iznad površine prikazuje razinu, napredak do sljedeće razine i najvažnije brojeve. Desno prebacujete između svijetlog i tamnog prikaza (🌓) i s ⓘ otvarate pregled razina, bodova i rangova. Rang svakog agenta prikazan je kao ikona na njegovoj kartici.

**Sunčev sustav:** Padajući gumb desno u traci (npr. “Org chart: Tree ▾”) bira grafiku: tri organigrama, nacrt (uređivač čvorova) ili pod Modern sve tvrtke kao grad, kosmos ili molekule. Svemir je nacrtan detaljno: sunce sa zrakama i pjegama, planeti s noćnom stranom, oblacima ili pojasevima, mjeseci s kraterima, pojas asteroida, daleke galaktike i Mliječni put. Planeti i mjeseci polako kruže, a planeti i sunce pritom se okreću i oko vlastite osi (oblaci, pojasevi i sunčeve pjege klize preko površine, sunčev vijenac zraka kruži), a u fazi galaktike okreće se i spirala u pozadini; kad mišem pokažete na jedan od njih, sve se zaustavi da biste ga lako pogodili. Plavi prsten koji pulsira znači "radi", žuti prsten "čeka vaše odobrenje", crveni prsten "pogreška", ljubičasti isprekidani prsten "čeka svoj tim". Dodir na Sunce ili planet prikazuje tim i radnje, dodir na mjesec otvara agenta. Sa svakom razinom nebo je punije, od zvjezdanog skupa svijetle maglice, a kao galaktika pojavljuje se spirala. Svemir ostaje taman i u svijetlom prikazu. Na telefonu se umjesto karte prikazuje popis: Sunce, ispod njega svaki planet sa svojim mjesecima. Pokreti se isključuju kad uređaj traži „smanji pokrete“.

**Organigram:** prikazuje tim u tri vrste, svaka je zasebna stavka u izboru grafike: ⬇ Baum (stablo odozgo prema dolje, zaposlenici bez vlastitog tima stoje jedan ispod drugoga), ➡ Gliederung (jedan redak po agentu, uvučeno po razini, najbolje za telefon) i ◎ Kreis (krug, vodstvo u sredini, svaka razina jedan prsten). Boja pokazuje stanje: zeleno spremno, plavo radi, žuto čeka vaše odobrenje, crveno pogreška, ljubičasto čeka tim, sivo pauzirano. Dodir otvara agenta. Kartice se mogu povlačiti, linije ih prate; uređaj to pamti po projektu i vrsti, „↺ Reset layout“ vraća raspored. Ako karticu spustite na drugu (ili u nacrtu agenta na drugog agenta), CASORIX najprije pita i tek ga onda stavlja u taj tim.

**Atom:** ⚛️ prikazuje tim kao molekularnu mrežu: sjajne kugle povezane štapićima. Velika plava kugla je najviše vodstvo, srednje šarene kugle su voditelji timova, male kugle zaposlenici. Svaka kugla je štapićem vezana za svog nadređenog, pa se hijerarhija vidi po veličini i vezama; sve je raspoređeno slobodno i prostorno kao model molekule, a ne u krutim redovima. Svaka tvrtka ima vlastitu molekulu: oblik i boje proizlaze iz tvrtke, velika kugla nosi boju projekta. U modernom prikazu ⚛️ Molekül prikazuje sve tvrtke kao molekule jednu pokraj druge; partnerske tvrtke povezane su svijetlećim štapićem između svojih vodstava, po kojem putuju iskre (više kad obje rade). Dodir uvećava molekulu, svaka kugla otvara odjel i agenta. Grafika miruje kako bi se mogla čitati na miru. Kao svijet, slika raste s razinom: kao kvark u jezgri svijetle tri kvarka, od molekule su susjedni atomi povezani vezama, od kristala u pozadini leži atomska rešetka, kao stanica dodaju se stanična stijenka i dvostruka spirala DNK. Stanje i dodir rade kao u organigramu.

**Tvrtke rade zajedno (prepuštanje poslova):** Ako tvrtka zapne na nekom nalogu ili njezinom timu nedostaje neka vještina, njezin glavni šef može dio predati drugoj tvrtki na istom poslužitelju (polje `outsource`). Šef druge tvrtke dobiva ga kao običan zadatak, planira ga sa svojim timom i javlja rezultat. Poslane datoteke tamo stižu u `input/from-<tvrtka>/task-<br>/`, gotove datoteke vraćaju se u `partner/<tvrtka>/task-<br>/`. Naručitelj provjerava izvješće kao izvješće zaposlenika i može ga vratiti na doradu. Partnerstvo (cesta ili ruta svemirskih brodova) nastaje automatski. U prozoru 🤝 Collaboration za svaku tvrtku biraš prima li naloge i smije li ih prepuštati (oboje zadano uključeno). Ako je „Approve the top boss's plan“ uključeno, i prepuštanje čeka tvoje odobrenje. Poslužitelj sprječava krugove (A → B → A). Suradnja postoji samo unutar jedne instalacije, cloud instance različitih kupaca ostaju odvojene.

**Prava web-stranica s vlastitom domenom:** U prozoru 🌐 Website (pod 📁 Files & connections) unosiš domenu tvrtke i obvezne podatke (ime, adresa, e-pošta). „🌐 Publish“ postavlja mapu `www/` na internet pod tom domenom, bez prijave za posjetitelje. CASORIX dodaje impresum (`/impressum`), stranicu o privatnosti (`/datenschutz`), obrazac za naloge (`/auftrag`) i podnožje s napomenom da tvrtka radi s AI agentima. Zahtjevi posjetitelja stižu šefu kao nalog; tim priprema nacrt odgovora, ništa se ne šalje bez tebe. Obrazac ima zaštitu od spama (vremenski žig, zamka, ograničenje po IP adresi i tvrtki). Kod registra domena domena se CNAME/A zapisom usmjerava na poslužitelj, HTTPS osigurava Caddy (`deploy/cloud/Caddyfile`). Operater stranice je kupac i on odgovara za sadržaj i podatke. Detalji: `docs/webseiten.md`.

**Jednostavno postavljanje:** „＋ New project“ u četiri koraka vodi do tvrtke koja radi: ime, čime se tvrtka bavi i gdje, zatim tim (preporučuje se predložak prema opisu, „Service business“ odgovara gotovo uvijek), zatim AI (jedan za sve, zaseban za šefove i zaposlenike ili kasnije) i pregled. Nakon toga otvara se **🚀 Setup guide** (pod 📬 Daily business, s brojačem poput „2/7“): AI ključ, AI za svakog agenta, znanje tvrtke, prvi nalog, adresa stranice i stranica na mreži. Svaki korak otvara odgovarajući prozor i označava se tek kada je stvarno dovršen.

**PDV brojevi kao kod Shopifyja:** U 📁 Files & connections → **🧾 Taxes** za svaku tvrtku unosiš gdje je registrirana za PDV (zemlja, vrsta poput vlastite registracije, EU One-Stop-Shop ili turski VKN, broj). EU brojeve provjerava EU servis VIES (✅ verified, ⏳ pending, ❌ invalid), turske porezne brojeve kontrolna znamenka. Agenti obračunavaju PDV samo kupcima u tim zemljama i nikad ne izmišljaju broj; impresum prikazuje prvi provjereni broj. U 🤖 Team & AI → **🧾 Billing profile** unosiš tko plaća CASORIX: u Europi je obavezan PDV broj ili „I don't have one“. Prijava i plaćanje poreza ostaju tvoj posao; ovo nije porezni savjet.

**Englesko sučelje, natrag i mjeseci:** Nadzorna ploča je na međunarodnom engleskom; ostale jezike daje prevoditelj preglednika. Neki nazivi gumba u ovim uputama još su stari njemački (npr. Gumb **←** lijevo od izbornika grafike vraća na prethodnu grafiku, točno u dizajnu u kojem ste bili (i natrag u otvorenu tvrtku ili odjel). U info-kartici tvrtke više nema gumba „📐 Firma öffnen“; dodir na ime izravno otvara agenta, a grafika ostaje ista. U 🌌 Kozmosu suradnici su mjeseci koji kruže oko svog planeta (odjela); planeti i sunca se uz to okreću oko vlastite osi, a mjeseci samo kruže oko svog planeta.

**Sve na engleskom, komunikacija na vašem jeziku:** Sve što CASORIX sam piše sada je na engleskom: sučelje, savjeti pri prelasku mišem, poruke o pogreškama, pitanja za potvrdu, upute agentima, predlošci tvrtki, poruke alata i samotest. Ono što sami unosite (zadaci, chat, ciljevi, imena) ostaje na vašem jeziku. Agenti odgovaraju, izvještavaju i izrađuju datoteke za vas na jeziku na kojem pišete, bilo da je to njemački, turski, albanski, svahili, ruski ili kineski; zakazani zadaci i kontrolni obilazak također prate vaš posljednji jezik. Fiksne poruke u Telegramu i u poštanskom sandučiću umjetna inteligencija vašeg CEO-a automatski prevodi na vaš jezik (jednom po tekstu, zatim iz predmemorije). Telegram naredbe sada se zovu /new, /project, /file i /help (stare njemačke i dalje rade). U izborniku grafike grupa „Classic“ prikazuje samo tekst bez simbola („Org chart: Tree“, „Org chart: Outline“, „Org chart: Circle“, „Blueprint“). Mape i ključevi koje agenti već poznaju (npr. `wissen/`, `film/film.json` s njemačkim ključevima) ostali su isti. Rust paket sada sadrži `README.txt`, `TEST_REPORT.txt`, `source/` i `program/`.

**Operativni centar:** 🛰 u bočnoj traci (ili dodir na brojeve u traci rasta) na prvi pogled prikazuje što trenutačno radi i čeka, koja su odobrenja otvorena, što nije uspjelo u posljednjih 7 dana (s ↻ Neu), rasporede (s ▶ Jetzt), poruke o pogreškama i posljednje događaje. Uz to prikazuje procijenjene troškove umjetne inteligencije za danas i posljednjih 7 dana; današnji trošak stoji i kao 💶 u traci. Svi brojevi dolaze iz postojećih zadataka, odobrenja, rasporeda i povijesti, ništa nije izmišljeno.

**Napredovanje i upravljanje:** Kad projekt dosegne novi stupanj, pojavi se kratka proslava s novim stupnjem i sljedećim ciljem (Telegram šalje istu poruku). Kad agent napreduje u rangu, pojavi se kratka obavijest. Pod ⓘ u traci možete za ovaj uređaj isključiti pokrete i efekte proslave; ako uređaj traži „smanji pokrete“, sve ionako ostaje mirno. Svi se prozori zatvaraju tipkom Esc, Sunce, planeti i mjeseci u svemiru mogu se koristiti tipkama Tab i Enter.

**Upute i pomoć:** 📖 Guide na vrhu bočne trake otvara upute za uporabu izravno na nadzornoj ploči (poglavlja na rasklapanje, s pretraživanjem, bez preuzimanja, radi i izvanmrežno). ⓘ na vrhu prozora vodi do odgovarajućeg poglavlja. Svaki gumb prikazuje kratko objašnjenje kad mišem pokažete na njega. Na mobitelu u uputama uključite način pomoći: prvi dodir gumba ga objašnjava, drugi ga izvršava.

**Bodovi:** isporuka prihvaćena iz prve +10, nakon ispravka +5, zadatak označen kao završen u pošti +20,
neuspješno −3, zatražena dorada −5. Razine od 0 / 100 / 300 / 700 / 1500 bodova. Postojeći projekti automatski
dobivaju svoje dosadašnje uspjehe. Prelazak na višu razinu javlja se jednom putem Telegrama.

**Što razina ograničava:** samo koliko agenata uprava smije **sama** zaposliti (8 / 12 / 18 / 25 / neograničeno
u projektu) i koliko duboko (2 / 3 / 4 / 5 / puna dubina). Vi uvijek možete sve napraviti sami. Ograničenje se može
isključiti po projektu.

**Rangovi agenata** prema vlastitim prihvaćenim isporukama: od 0 / 5 / 20 / 60 (npr. šegrt, kalfa, majstor, veliki majstor).

## Mogućnosti agenata (internet, slike, datoteke)

Agenti rade u krugovima: traže alate, poslužitelj ih izvršava i vraća rezultate, sve dok nisu
gotovi (najviše `PCL_MAX_TOOL_STEPS`). Prava po agentu: **pretraga interneta**, **slike**, **čitanje datoteka projekta**
(i, kao ranije, pisanje datoteka).

| Alat | Što radi | Bez ključa |
|---|---|---|
| `web_search` | pretraga weba (zakoni, cijene, konkurencija …) | DuckDuckGo, zatim Tavily bez ključa; bolje: `SEARXNG_URL`, `BRAVE_API_KEY` ili `TAVILY_API_KEY` |
| `fetch_url` | čita web stranicu kao tekst | da |
| `browse_page` | otvara stranicu u pravom pregledniku (JavaScript radi), neobavezno sa snimkom zaslona koju agent vidi kao sliku | da, treba `./install.sh --browser` |
| `image_search` / `image_save` | traži slobodno licencirane fotografije i sprema ih u `assets/`, s autorom i licencom | Openverse; neobavezno `PEXELS_API_KEY` |
| `image_generate` | izrađuje AI sliku kao PNG, neobavezno s do 4 referentne slike iz projekta (isti likovi i stil kroz seriju), format kvadrat/okomito/vodoravno i ciljna putanja u `assets/`, `output/` ili `karten/`. Pravo **Slike** ili **Mediji** | Pollinations (bez ključa: bez referentnih slika; s `POLLINATIONS_API_KEY` i Pollen kreditom: model preko `POLLINATIONS_MODEL`, s referentnim slikama); `IMAGE_STYLE` postavlja fiksni stil crtanja; ostali: `nvidia` (FLUX preko build.nvidia.com), `cloudflare` (Workers AI, FLUX.2 klein s referentnim slikama), `hf` (Hugging Face), model svakoga preko `IMAGE_MODEL`; besplatno s referentnim slikama na vlastitom računalu: `IMAGE_PROVIDER=sdcpp` ([upute](docs/laptop-bildrechner.md)); bolje `IMAGE_PROVIDER=openai` s `OPENAI_API_KEY`, `gemini`, ili `openrouter` s `OPENROUTER_API_KEY` |
| `list_files` / `read_file` | čita datoteke u mapi projekta (npr. tekstove kolega) | da |

Sve što se napravi nalazi se pod `workspace/<id-projekta>/`. U bočnoj traci **📁 Dateien** prikazuju se datoteke, otvara se `index.html`
kao web stranica (izolirani sandbox) i preuzima sve kao ZIP. Poveznica sadrži tajni ključ.

**Projekti i prikazi:** U bočnoj traci ispod „Projekte“ veliki gumb „＋ New project“ otvara prozor: prazan projekt ili gotova tvrtka iz predloška. Ispod njega su stvorene tvrtke pod „🏢 Projects“; dodir na naslov zatvara ili otvara popis. Izbornik grafika gore desno ima dvije skupine: **Klassik** (tri organigrama stablo, pregled i krug te nacrt) i **Modern** (sve tvrtke kao grad, kozmos ili molekula). Svemir i molekula za pojedinačni projekt više ne postoje; tko ih je posljednji put imao otvorene, dolazi u organigram. Gornja traka s projektom i rastom ostaje i u gradu, kozmosu i molekuli, kao i traka „Add agent“ ispod nje (novi agenti idu u projekt odabran gore). Grad, kozmos i molekula mogu se okretati i naginjati: gumbi ⟲ ⟳ ⤵ ⤴ ⌂ dolje desno, povlačenje desnom tipkom miša ili dva prsta na mobitelu. Kad lijevo odabereš projekt, njegova tvrtka zasvijetli u gradu, kozmosu i molekuli, a ostale se povuku. U gradu je svaka tvrtka zgrada vlastitog stila, a svjetla se pale dok tvrtka radi; kad je otvoriš, svaka razina hijerarhije ima svoj kat, koliko god duboko tvrtka ide: na najvišem katu uprava, ispod voditelji odjela, pa svaka sljedeća razina; svaka osoba ima svoj ured, pa odjel s 4 osobe na jednoj razini ondje ima 4 ureda u svojoj boji; svaki kat slaže svoje urede centrirano i s jednakim razmacima, odjeli ostaju zajedno, a zgrada je široka koliko i njezin najpuniji kat, a desno je organigram. S uspjehom zgrada raste: više razina daje više katova, od razine 2 dolaze aneks i krovni vrt, od razine 3 antena, od razine 4 heliodrom. U kozmosu je svaka tvrtka Sunčev sustav (Sunce = uprava, planeti = odjeli); Sunce raste s razinom i timom, planeti kruže i na mobitelu i zaustave se ispod prsta, a imena ostaju čitljiva kad se prikaz udalji. Svaka tvrtka može u prozoru s informacijama pod „Logo“ dobiti vlastiti logotip (🖼 Hochladen, PNG/JPEG/WebP do 2 MB): u gradu stoji kao svijetleći znak na krovu, u kozmosu usred Sunca.

**Predlošci tvrtki** (gumb „＋ New project“): *Web agencija*, *Računovodstvo/porezni ured*, *Uvoz/izvoz trgovina* stvaraju projekt,
organigram, radne upute i prava u potpunosti. Vlastite tvrtke: napišite cilj projekta („vi ste …“, zemlja,
djelatnost), postavite agente i prava. Agenti dobivaju datum i cilj projekta i trebaju prvo istražiti stvari koje se mijenjaju (zakoni,
cijene) i navesti izvore.

**Sigurnost alata:** preuzimanje stranica ograničeno je na javne adrese (bez localhosta, LAN-a, Tailscalea,
metapodataka iz clouda; preusmjeravanja se provjeravaju pojedinačno). Za agente sadržaj weba vrijedi kao nepouzdan podatak,
ali pripremljena stranica ipak može utjecati na model: ne dajte agentima s pristupom internetu shell i provjeravajte rezultate.
Agenti namjerno **nemaju** alate za kupnje, narudžbe, plaćanja ili slanje e-pošte; daju nacrte i preporuke.
Licence za slike (CC) često traže navođenje autora; urednik slika to upisuje u `bildnachweis.md`.

## Mediji, dokumenti i vlastite datoteke

Uz pravo **izrade medija i dokumenata** (i `ffmpeg`/fontovi na Pi-ju, vidi `install.sh`):

| Alat | Što može |
|---|---|
| `video_edit` | reže video (`trim`), spaja (`concat`), **animaciju slideshowa sa zumom** iz slika (`slideshow`, neobavezno sa zvukom), dodaje tekst/titlove/logo, mijenja ili miješa zvuk, mijenja brzinu, pretvara u GIF/WebM/MP3, izvlači nepomičan kadar |
| `speak` | pretvara tekst u glas govornika (espeak-ng offline; bolje: Piper; neobavezno Edge glasovi ili glasovi iz oblaka ElevenLabs/OpenAI preko `TTS_ENGINE`), uz `voice`, `pitch`, `rate` za različite glasove |
| `film` | **animirani film uz Blender**: scenarij kao JSON, likovi (pas, mačka, zec, medvjed, miš, čovjek, vlastite slike ili `.blend` likovi), glasovi s pokretima usta, pokreti, kamera, slika pregleda, renderiranje scenu po scenu, montaža s titlovima ([upute](docs/filmstudio.md)) |
| `write_file` | uz pravo **pisanje datoteka**: odmah izrađuje poglavlja, HTML, CSV itd., tako da se u istom zadatku od njih može napraviti PDF/DOCX/EPUB |
| `make_document` | iz Markdown poglavlja **PDF, DOCX, EPUB ili HTML** (A4/A5, naslovna stranica, slike, dijakritici i turski znakovi); s `html` PDF slobodnog rasporeda iz **HTML+CSS** (izrada predložaka, preko WeasyPrinta, učitava samo datoteke iz projekta) |
| `video_generate` | **AI video isječak** iz teksta ili početne slike preko 12 pružatelja: Google Veo/Omni, OpenAI Sora, OpenRouter, Runway, Luma, **Kling**, **MiniMax Hailuo**, **Wan**, Seedance, **Higgsfield** (zadano MiniMax H3), fal.ai, Replicate. Zadano isključeno, uključuje se s `VIDEO_PROVIDER=…` + ključ, više njih odvojenih zarezom. **Naplaćuje se po isječku** kod pružatelja, pretplate na aplikacije se uglavnom ne računaju ([upute](docs/videodienste.md), na njemačkom) |
| `site_macro` | **MagicLight, Google Flow i druge stranice sa vašim računom**: robot u pregledniku (Playwright) koristi stranicu, čeka video i stavlja ga u `output/`. Zadano isključeno (`PCL_MACROS=1`), makroe jednom sami snimite ([macros/README.md](macros/README.md)). Rizik: može kršiti uvjete korištenja i prestaje raditi kad se stranica promijeni |
| `video_ai` | AI obrada preko fal.ai: **povećanje razlučivosti** videa, **sinkronizacija usana** sa snimkom glasa, **zvučni efekti** za nijemi video. Uključuje se s `VIDEO_AI=fal` + `FAL_KEY`. Bez `FAL_KEY` dovoljno je `VIDEO_AI=auto`: povećanje pomoću ffmpega i zvukovi preko ElevenLabsa rade, sinkronizacija usana ne |
| `sound_generate` | **zvučni efekti ili glazba** iz opisa (ElevenLabs ili fal.ai), uključuje se s `AUDIO_PROVIDER` |
| `media_info` | trajanje, rezolucija, kodeci |
| `download_file` | preuzima PDF, EPUB, Office, audio, video, ZIP s interneta u `downloads/` |
| `read_file` | čita tekst, Markdown, HTML, **PDF, DOCX, EPUB**, i duge datoteke po dijelovima |
| `view_image` | **vidi** slike, snimke zaslona, karte, rasporede i stranice skeniranih PDF-ova (treba model s razumijevanjem slika, npr. Claude, GPT-4o, Gemini) |

**Samokontrola:** kada agent napravi PDF, poslužitelj ga nakon toga prikaže kao sliku (pregled svih stranica + 1. stranica uvećano) i pošalje
mu uz obvezu da provjeri svaki zahtjev zadatka i ispravi pogreške prije nego što javi (`PCL_SELF_CHECKS`, zadano 1, 0 = isključeno).

**Vlastite datoteke** (video za obradu, PDF-ovi, slike, rasporedi, tekstovi) otpremate u „📁 Files of this project“ ili ih šaljete
izravno u **💬 Chat** s agentom (gumb 📎, povucite ih ili zalijepite sliku, više odjednom). Završe u
`input/` (ime se čisti, postojeće datoteke se nikada ne prepisuju nego postaju `name-1.png` …, granica `PCL_MAX_UPLOAD_MB`; ZIP datoteke odmah se raspakiraju u `input/<ime>/` kako bi agenti mogli čitati sadržaj);
u chatu agent dobiva **sadržaj** izravno uz poruku (tekstovi, PDF-ovi, Word kao tekst, slike kao slike, ako model razumije slike;
inače prepoznavanje teksta). S **📂 aus input/** dodajete datoteke koje već stoje tamo, ili jednostavno upišete ime datoteke u poruku, a „Give as task“ (pošalji kao zadatak) to prosljeđuje timu; gotovi rezultati su u `output/`, slike u `assets/`. Iskrena ograničenja: bez `video_generate` **nema AI generiranja videa** (tekst u video);
„animacija“ tada znači: scene kao slike uz AI slike + zum/pomicanje + govornik + montaža, ili prava animacija likova uz Blender preko alata `film`. Uz `video_generate` nastaju
kratki isječci; duži filmovi se sastavljaju s `video_edit op=concat`. MagicLight i Flow nemaju API: sa `site_macro` robot u pregledniku ih koristi sa vašim računom, inače videe napravljene tamo otpremite u `input/`. Model iza Flow-a (Veo 3.1) dostupan je i preko fal: `FAL_VIDEO_MODEL=fal-ai/veo3.1/fast`. Na Raspberry Pi-ju
ffmpeg radi sporo (jedna minuta 720p videa može trajati nekoliko minuta), vremensko ograničenje `PCL_FFMPEG_TIMEOUT` (zadano 1 sat po koraku).

**Skenirani PDF-ovi i slike (OCR):** `read_file` automatski čita skenove preko `tesseracta` (`sudo apt install tesseract-ocr tesseract-ocr-deu poppler-utils`). To je sporo (oko 5–15 s po stranici na Pi-ju, granica `PCL_OCR_MAX_PAGES`) i može sadržavati pogreške.

**Dobar glas govornika:** `./install.sh --piper` postavlja Piper s njemačkim glasom; nakon toga se automatski koristi za njemačke tekstove (ostali jezici: espeak-ng).

## Chat i predlošci

- **💬 Chat kartica** (u panelu agenta): slobodan razgovor sa svakim agentom, npr. s voditeljem *Gedankenwerkstatt*-a, za filozofiranje,
  razvijanje ideja i preispitivanje. „📋 Give as task“ prosljeđuje razgovor agentu i njegovom timu; rezultat se vraća kao objava.
  Chat radi bez alata.
- **Predlošci tvrtki** (🏢): Web agencija, Računovodstvo/porezni ured, Uvoz/izvoz trgovina, **Animacijska agencija**, **Nakladnička kuća/agencija sadržaja**,
  **Radionica ideja**, **Istraživački ured** (pronalazi i čita PDF-ove). Pri osnivanju birate model za voditelja i suradnike.

## Pošta i Telegram

Čim je **zadatak na vrhu** (onaj koji ste dali agentu, obično CEO-u) gotov, neuspješan ili
blokiran, pošta je spremna za vas: u bočnoj traci „📬 Mail“ i, ako je postavljeno, poruka na Telegramu s
vrstom, zadatkom, brojevima tima i rezultatom. Lanac prava i izvješća ispod radi kao i prije.
U pošti možete označiti poruke (pojedinačno ili „Select all“) i ukloniti ih sa „🗑 Delete selected“;
„🧹 Empty mailbox“ nakon potvrde briše sve. Briše se samo pošta, zadaci, datoteke i povijest ostaju.
Bočna traka je podijeljena u kategorije koje se otvaraju i zatvaraju (Tagesgeschäft, Team & KI, Dateien & Verbindungen, Auswertung, Projekte).
I popis stvorenih tvrtki pod „🏢 Projects (broj)“ može se zatvoriti; „＋ New project“ uvijek ostaje vidljiv.
Svaki uređaj pamti koje su kategorije otvorene.

**Postavljanje Telegrama (oko 2 minute):**
1. U Telegramu `@BotFather` → `/newbot` → kopirajte token → `.env`: `TELEGRAM_BOT_TOKEN=…`
2. `sudo systemctl restart casorix`, novom botu pošaljite `/start` → on vam kaže vaš ID chata.
3. `.env`: upišite `TELEGRAM_CHAT_ID=…`, ponovno pokrenite servis. Na webu pod „Post“ postoji probna poruka.
4. Neobavezno drugi chat samo za naredbe: u Telegramu napravite grupu sa sobom i botom, ondje napišite `/start`, navedeni ID upišite kao `TELEGRAM_CMD_CHAT_ID=…`, ponovno pokrenite. Svaka naredba iz pošte (blokovi koda `bash`/`powershell` i polje agenata `owner_commands`) tada stiže ondje pojedinačno, spremna za kopiranje. Bez ovog retka naredbe stižu kao zasebna poruka „⌨️“ u običan chat. Chat za naredbe ničim ne upravlja.

**Rad u Telegramu:**

| Vi radite | Rezultat |
|---|---|
| Samo napišete tekst | novi zadatak nadređenom odabranog projekta (`@Ime Tekst` = određeni agent) |
| **Odgovorite** na poruku pošte | zadatak se ponovno obrađuje s vašim tekstom kao uputom |
| Gumb ✅ ili odgovor „ok“ | zadatak se označava kao završen |
| Pošaljete datoteku, fotografiju, album, video ili glasovnu poruku | završi u `input/` odabranog projekta; natpis postaje zadatak (kao odgovor na objavu: za doradu), bez teksta datoteka ide vašem sljedećem zadatku. Telegram botovi smiju preuzeti datoteke do 20 MB, veće otpremite preko weba |
| `/post`, `/status`, `/ok <Br.>`, `/neu <Tekst>`, `/projekt [Br.]` | pregled odnosno kratke naredbe |
| `/datei [riječ za pretraživanje]` | šalje vam datoteku iz odabranog projekta (najnovije kao gumbi, jedini pogodak stiže odmah; do 50 MB) |

Aplikacija Telegram samo pita izvana, ne otvara se nijedan port (radi i iza CGNAT-a). Samo ID chata iz
`.env` smije davati naredbe; koristite privatni chat, ne grupu. Odobrenja za shell naredbe namjerno
**ne** idu preko Telegrama; tamo stiže samo napomena.

## Prava po agentu

- **Delegiranje**: smije dodjeljivati zadatke *neposrednim* suradnicima (do `PCL_MAX_DEPTH` razina, zadano 8).
  Neobavezno se sami pokreću, inače ih pokrećete sami.
- **Ocjenjivanje rezultata**: nadređeni smije vratiti posao s povratnom informacijom na doradu (najviše 2 kruga po suradniku).
- **Čitanje**: nadređeni uvijek vide izvješća svojih suradnika; za to nije potrebno posebno pravo.
- **Pisanje datoteka**: samo u `workspace/<id-projekta>/`; putanje izvan toga se odbijaju.
- **Pokretanje koda** (zadano isključeno): `run_code` pokreće Python, JavaScript, Bash, Ruby, PHP ili Lua u sandboxu, vidi dolje.
  Tu spada i `rust_project`: gradi i testira Rust programe i isporučuje gotov paket ([Rust programi](#-potpuna-izrada-rust-programa)).
- **Prijenos u oblak** (zadano isključeno): gotove datoteke na GitHub, Google Drive, OneDrive ili vama preko Telegrama, uvijek tek nakon vašeg odobrenja ([☁️ Prijenos u oblak](#️-prijenos-u-oblak-github-google-drive-onedrive-telegram)).
- **Upravljanje YouTubeom** (zadano isključeno): priprema naslove, opise, ključne riječi, hashtagove i raspored kao datoteke te analizira CSV izvoze iz YouTube Studija. Svaki se video prenosi tek nakon vašeg odobrenja ([docs/youtube.md](docs/youtube.md)).
- **Predlaganje shella**: samo ako poslužitelj ima `PCL_ALLOW_SHELL=1`, i tada uvijek tek nakon odobrenja.
- **Radionica** (zadano isključena, samo uz `PCL_ALLOW_WERKSTATT=1`): radi sa stvarnim naredbama u mapi projekta i preko CEO-a traži od vas programe koji nedostaju ([docs/werkstatt.md](docs/werkstatt.md), na njemačkom). CEO ovo pravo ne može prenijeti dalje.
- **Pauza**: blokira sve nove zadatke agenta.

Prava se provjeravaju **na poslužitelju**. Ako model u svom odgovoru napiše nedopuštenu radnju, ona se zanemaruje i bilježi u povijesti.

## Pružatelji AI-ja i izbor modela

Za svakog agenta birate **pružatelja i model** (panel → Postavke). Aplikacija modele uživo preuzima od pružatelja;
sa **▶ Test** odmah provjeravate ključ i model. Tako postavljate odgovarajući model po ulozi: najjači za nadređene
(planiranje, provjera, razmišljanje), dobri modeli za tekst ili kod za suradnike, brzi i jeftini za jednostavan posao.

| Pružatelj | Ključ u `.env` | Napomena |
|---|---|---|
| Claude (Anthropic) | `ANTHROPIC_API_KEY` | Sonnet, Haiku, Opus … bira se po agentu |
| ChatGPT (OpenAI) | `OPENAI_API_KEY` | |
| OpenRouter | `OPENROUTER_API_KEY` | jedan ključ za stotine modela (Claude, GPT, Gemini, DeepSeek, Qwen, Llama …) |
| Groq, Gemini, DeepSeek, Qwen | `GROQ_API_KEY`, `GEMINI_API_KEY`, … | više ključeva odvojenih zarezom = rotacija kada se dostigne limit |
| Mistral, NVIDIA NIM, Together, Perplexity | `MISTRAL_API_KEY`, `NVIDIA_API_KEY`, `TOGETHER_API_KEY`, `PERPLEXITY_API_KEY` | Perplexity modeli (`sonar`) sami pretražuju web |
| Hugging Face, Cloudflare Workers AI | `HF_TOKEN` odnosno `CF_ACCOUNT_ID` + `CF_API_TOKEN` | male besplatne kvote |
| Dodatni online pružatelji kao u Hermes Agentu: xAI, Z.AI (GLM), Kimi/Moonshot, MiniMax, Alibaba Coding Plan, StepFun, Xiaomi MiMo, Tencent TokenHub/TokenPlan, Nous Portal, Fireworks, NovitaAI, Nebius, DeepInfra, GMI Cloud, Arcee, Upstage, Cohere, Vercel AI Gateway, Kilo Code, OpenCode Zen/Go, CommandCode, Actual, Ollama Cloud, Ramp Router, Meta Model API | `XAI_API_KEY`, `GLM_API_KEY`, `KIMI_API_KEY`, … (svi u `.env.example`) | u Cloud verziji unesite ih pod 🔑 API keys; Ramp Router i Meta koriste Responses API, MiniMax i Tencent TokenPlan Claude sučelje |
| Cloud platforme i varijante kao u Hermes Agentu: AWS Bedrock, Google Vertex AI, Azure AI Foundry, Qwen Cloud/DashScope Kina, CommandCode (Claude) | Bedrock: `AWS_BEARER_TOKEN_BEDROCK` / `AWS_ACCESS_KEY_ID` + `AWS_SECRET_ACCESS_KEY`, `AWS_REGION`; Vertex: `VERTEX_SERVICE_ACCOUNT_KEY` (+ `VERTEX_PROJECT_ID`, `VERTEX_REGION`); Azure: `AZURE_FOUNDRY_API_KEY` + `AZURE_FOUNDRY_RESOURCE`; Alibaba: `DASHSCOPE_API_KEY`; CommandCode: `COMMANDCODE_API_KEY` | Bedrock modeli imaju prefiks profila (`us.anthropic.…`), Vertex modeli `google/`, na Azureu je model naziv deploymenta. Testirano samo sa simuliranim odgovorima |
| Ollama | – | lokalni modeli na Pi-ju |
| Claude (CLI, vaša pretplata) / ChatGPT (Codex CLI, vaša pretplata) | – | ugrađeno: `claude -p --tools "" --strict-mcp-config --no-session-persistence` (Claude bez vlastitih alata i konektora, samo tekst; radne upute zamjenjuju sistemski prompt Claude Codea) odnosno `codex exec --skip-git-repo-check --ephemeral -` (Codex sam radi u sandboxu samo za čitanje), model u padajućem izborniku (Claude: sonnet/opus/haiku); treba `PCL_ALLOW_CLI=1` i prijavljen program na Pi-ju |
| CLI agent | – | naredba koja čita prompt sa stdin-a, npr. `claude -p --model sonnet`; treba `PCL_ALLOW_CLI=1` |

**Važno:** web prijava (OAuth, „pretplata“) kod ChatGPT-a ili Claudea ne može se čisto koristiti kao API; preuzimanje
web sesija krši uvjete korištenja. Putovi: **API ključ** pružatelja (naplata po potrošnji, ne chat pretplata) ili
**CLI agent** sa službenim CLI-jem, jednom prijavljenim. Aplikacija nema proračun: kod plaćenih API-ja i mnogo krugova s alatima
mogu nastati troškovi; bilancu po agentu vidite na čvoru.

## Sigurnost

- Stranica za prijavu s potpisanim kolačićem (7 dana, `HttpOnly`, `SameSite=Strict`, `Secure` iza HTTPS-a).
- Nakon 5 pogrešnih lozinki zaključavanje od 10 minuta po IP adresi; svi pokušaji su u dnevniku revizije.
- Pišući API pozivi moraju imati vlastito zaglavlje (CSRF zaštita), uz CSP i dodatna zaglavlja.
- Shell i CLI agenti su zadano **isključeni**. Tko zna lozinku i ima postavljeno `PCL_ALLOW_SHELL=1`,
  može odobriti naredbe s pravima korisnika aplikacije. `workspace/` je radni direktorij, ali **nije sandbox**.
- `.env`, baza podataka i radne mape su u `.gitignore`. Ključevi nikada ne pripadaju repozitoriju.
- Kod botova za trgovanje (NEXUS) agentima nikada ne dopustite trgovinu bez ljudskog odobrenja.

## Znanje tvrtke i pamćenje

- **🧠 Znanje tvrtke** (bočna traka): ono što svi agenti projekta uvijek trebaju znati (tvrtka, klijenti, stil, cijene, pravila). Stoji u
  `wissen/firmenwissen.md` u mapi projekta. Svi `.md`/`.txt` datoteke u `wissen/` idu uz svaki zadatak i u chat (zajedno do
  `PCL_KNOWLEDGE_CHARS`, zadano 8000 znakova); ostale dokumente tamo (PDF, Word …) agenti vide kao popis i čitaju po potrebi.
- **🧩 Skills (vještine)** (bočna traka „AI team → Skills“ i u panelu agenta): pisane upute za jednu vrstu posla, npr. „Kako pišemo
  ponude“. Jedna vještina = jedna `.md` datoteka. Na polje „Drop .md files here“ možete povući više datoteka odjednom (i `.zip`): u panelu
  agenta samo za tog agenta, u prozoru „Skills“ za sve. Tamo vještine možete i sami napisati ili zalijepiti, dodijeliti, isključiti i
  izvesti (pojedinačno kao `.md`, sve kao ZIP). Na vrhu datoteke, između dva retka `---`, mogu stajati polja `name` i `description`.
  Kratke vještine idu uz svaki zadatak (zajedno do `PCL_SKILLS_CHARS`, zadano 8000 znakova), dulje agent otvara po potrebi.
  Vještine ne daju dodatna prava i agenti ih ne mogu mijenjati. Iz ZIP-a se preuzimaju samo `.md` datoteke.
- **Pamćenje po agentu**: agent na kraju zadatka može zapamtiti najviše 5 trajnih činjenica (preference, odluke, klijenti,
  što je radilo). One se prikazuju u panelu agenta pod „🧠 Memory“ (pamćenje); možete ih mijenjati ili brisati. Granica `PCL_MEMORY_CHARS`
  (4000); najstariji unosi prvi ispadaju. Svaka nova bilješka je u dnevniku revizije.

## Ciljevi, odobrenja, upotreba

- **🎯 Ciljevi**: ciljevi i podciljevi po projektu. Pri dodjeljivanju zadatka neobavezno birate cilj; delegirani zadaci ga nasljeđuju.
  Nadređeni vide ciljeve s napretkom u promptu, a CEO-ov kontrolni obilazak to izvješćuje. Označeno = ostvareno.
- **Prvo pitaj** (prozor ✋ Approvals, po projektu, zadano isključeno): *Odobri plan najvišeg nadređenog* zadržava novi zadatak
  dok ne odobrite plan raspodjele; *Odobri izmjene tima* („Teamänderungen freigeben“) zadržava CEO-ovo zapošljavanje, otpuštanje i mijenjanje suradnika. Odobravanje/odbijanje i preko
  Telegram gumba. Odbijeno = zadatak završi kao ❌ u pošti; vaš odgovor na to tjera nadređenog da ponovno planira.
  Odobrenja za shell i dalje idu samo preko weba.
- **📊 Upotreba i troškovi**: pozivi, tokeni i procijenjeni troškovi po projektu, agentu i modelu (danas, 7, 30 dana). Bez limita.
  Pretplatni CLI-ji i Ollama broje se kao 0 $; od `PCL_ABO_WARN_5H` pretplatnih poziva u 5 sati (zadano 150, 0 = isključeno) stiže upozorenje na Telegramu.
  Cijene su grube procjene; vlastite zadajte preko `PCL_PRICES='{"sonnet": 5}'` (US$ po 1 milijun tokena, dio naziva modela).

## Testovi

```bash
./venv/bin/pip install pytest && ./venv/bin/python -m pytest -q tests
```
Radi bez interneta i bez ključeva (pružatelj `mock`, vlastita baza).

## 🔌 Veze (webhookovi)

- **Izlaz:** u prozoru 🔌 Connections unosite adrese (n8n, Zapier, Make, vlastita usluga; i `http://127.0.0.1:…` na Pi-ju),
  s opisom za agente i neobaveznim zaglavljima. Tajne pripadaju `.env` i koriste se kao `${NAME}`.
  Agenti s pravom **„May use connections“** (smije koristiti veze) zovu ih alatom `call_connection`; agent ne može mijenjati
  adresu ni zaglavlja, samo šalje podatke. **„Only call after my approval“** (samo nakon mog odobrenja, zadano uključeno) svaki poziv prvo stavlja pod ✋ Approvals.
  **„Bei Post benachrichtigen“** (obavijesti u pošti) šalje svaki gotov rezultat zadatka na vrhu kao JSON na adresu. Vremensko ograničenje `PCL_CONN_TIMEOUT` (30 s).
- **Ulaz:** uključite „Aufträge von außen“ (zadaci izvana), zatim `POST /hook/<projekt>/<ključ>` s `{"text": "…", "agent": "neobavezno"}`
  prima zadatak za nadređenog (npr. iz n8n, iOS prečaca ili DEXTER-a). Bez prijave; štiti ga samo ključ u adresi.
  „New key“ (novi ključ) poništava staru adresu. Dostupna je samo onoliko koliko je dostupan i sam CASORIX (npr. samo u tailnetu).

## ☁️ Prijenos u oblak (GitHub, Google Drive, OneDrive, Telegram)

- **Postavljanje:** pristupni podaci u `.env` (`GITHUB_UPLOAD_TOKEN` + `GITHUB_UPLOAD_REPO`, `GDRIVE_CLIENT_ID` + `GDRIVE_CLIENT_SECRET`,
  `ONEDRIVE_CLIENT_ID`), korak po korak u [docs/cloud.md](docs/cloud.md) (na njemačkom). Kod Googlea i Microsofta se zatim prijavljujete u prozoru
  **☁️ Cloud**: prikazuje kod koji na mobitelu unesete na stranici Googlea odnosno Microsofta (radi bez HTTPS-a).
  Prijava se čuva u `tokens/` pokraj `.env`, nikad u bazi podataka.
- **Ciljna mapa:** po projektu i usluzi u prozoru ☁️ Cloud (zadano `CASORIX/<ime projekta>`). Agenti smiju odabrati samo
  podmapu ispod nje, npr. kada je navedete u zadatku.
- **Sami prenesite:** 📁 Datoteke → ☁️ pokraj datoteke → odaberite cilj i mapu. Dobivate poveznicu.
- **Agenti:** pravo **„Smije prenositi u oblak”** (postavljate samo vi). Alat `cloud_upload`; svaki prijenos čeka pod ✋ Odobrenja,
  uz to stiže Telegram poruka. Nakon prijenosa poveznica stoji u zadatku.
- **Postavljanje s CEO-om:** pitajte glavnog šefa u 💬 Chatu, npr. „Pomozi mi postaviti GitHub”. On zna trenutačno stanje svake usluge i upute te vas vodi korak po korak. Tokene nikad ne pišete u chat, nego ih sami unosite u `.env`.
- **Telegram:** `/datei` vam šalje datoteke do 50 MB na mobitel, samo kada kliknete ili odobrite.
- GitHub: do 50 MB kao datoteka u repozitoriju, veće kao privitak izdanju `casorix-files` (do 2 GB). Google Drive: samo mape i datoteke koje je
  CASORIX sam napravio (pravo `drive.file`). OneDrive: bilo koja mapa. Testirano samo na simuliranim uslugama.

## ▶️ YouTube kanal

- **Što CASORIX radi:** agent s pravom **„May manage YouTube“** ispunjava `youtube/kanal.json` (naslov, opis, ključne riječi, hashtagovi po epizodi i jeziku) i iz toga izrađuje po jedan paket za svaki video u `youtube/packages/`, raspored `youtube/schedule.csv` i popis za provjeru `youtube/REVIEW.md`. Na početku 2 do 3 epizode tjedno.
- **Prijenos:** samo preko službenog YouTube Data API-ja i samo nakon vašeg odobrenja **za svaki video** (✋ Approvals). Uvijek privatno, YouTube ga u zakazano vrijeme čini javnim. Bez skripte u pregledniku, bez automatske prijave.
- **Što vi radite:** izrađujete kanale, Google Cloud projekt s `YOUTUBE_CLIENT_ID`/`YOUTUBE_CLIENT_SECRET` i jednom po kanalu `python youtube_channel.py login de|en|tr`. U testnom načinu prijava istječe nakon 7 dana.
- **Analiza:** prenesite CSV izvoz iz YouTube Studija, agent piše `youtube/reports/analysis-<datum>.md`. CASORIX nikada sam ne dohvaća brojke i ne preuzima tuđe videozapise.
- Upute s izvorima i ograničenjima: [docs/youtube.md](docs/youtube.md) (na njemačkom). Testirano samo sa simuliranim odgovorima.

## 🖨 Ispis večernjih izvještaja

👑 Kontrolni obilazak CEO-a na kraju radnog dana piše večernji izvještaj. U 📬 pošti i u zadacima CEO-a nalazi se gumb **🖨 Print**: jedan klik, kratka potvrda, zatim ide na pisač. Pisač birate pod **🖨 Printer** u bočnoj traci (Pi: mrežni pisač preko CUPS-a, `./install.sh --print`; Windows: dijeljeni pisač pod Pisači i skeneri). U istom prozoru CEO dopušta ili zabranjuje ispis (pravo „May print evening reports”). **Testdrucker (Datei)** samo sprema ispis kao tekstualnu datoteku u `workspace/.druck/`. Upute: [docs/drucken.md](docs/drucken.md) (na njemačkom).

**Pravi pisač?** U prozoru 🖨 Printer odaberite pisač i kliknite **🧾 Testseite drucken** (ispiši probnu stranicu). Stranica navodi pisač, računalo i vrijeme i sadrži posebna slova. Ako izađe na pravom pisaču, kliknite **Speichern** (spremi). Sama probna stranica ništa ne sprema i ne treba joj pravo CEO-a na ispis.

## 🌐 Pravi preglednik i ▶ pokretanje koda

- **Preglednik** (`./install.sh --browser`, instalira Playwright + Chromium, oko 400 MB, samo 64-bitni sustav): agenti s pravom
  „Internet recherchieren“ (istraživanje interneta) dobivaju `browse_page`. Stranica radi uz JavaScript; agent dobiva vidljivi tekst, poveznice i
  po želji snimku zaslona (vidi je kao kod `view_image`; `save` je sprema u `assets/screenshots/`). Svaki zahtjev stranice
  (skripte, okviri, XHR, WebSocketi) mora ići na javnu adresu; LAN/localhost je blokiran, WebRTC i preuzimanja su isključeni.
  Samo jedan preglednik u isto vrijeme (RAM), vremensko ograničenje `PCL_BROWSER_TIMEOUT` (30 s). Vlastiti Chromium: `PCL_BROWSER_PATH`, isključeno: `PCL_BROWSER=0`.
- **Pokretanje koda** (`./install.sh --run`, instalira bubblewrap): pravo „May run code“ (smije pokretati kod, zadano isključeno) daje `run_code`.
  Skripta radi izolirano: **bez interneta**, vidljivi su samo `/usr` i mapa projekta (samo za čitanje pod `/projekt`),
  bez `.env`-a, bez baze, bez kućne mape. Ono što skripta upiše u svoj radni direktorij završi u `output/run/<vrijeme>/`
  (najviše 50 datoteka/50 MB). Granice: `PCL_RUN_TIMEOUT` (60 s), `PCL_RUN_MEM_MB` (1024). Pokreće Python/Node sustava,
  dakle samo pakete instalirane preko apta (npr. `sudo apt install python3-pandas python3-matplotlib`). Globalno isključeno: `PCL_ALLOW_RUN=0`.
  Provjera: `python3 selftest.py run browser`.

## 🦀 Potpuna izrada Rust programa

Agentu s pravima **„May program“**, **„May write files“** i **„May run code“** (smije programirati, pisati datoteke, pokretati kod) dajte zadatak kao
„Napiši mi Rust program koji …, s testovima, i isporuči gotov paket“. Agent tada radi od A do Ž:

1. Pomoću `write_code` pravi Cargo projekt, npr. `rust/rechner/Cargo.toml` i `rust/rechner/src/main.rs` s testovima (`#[test]`).
2. `rust_project` s `op=test` preuzima ovisnosti s crates.io, gradi program i pokreće testove.
   Greške se vraćaju s datotekom i redom, agent ih ispravlja i ponovno testira.
3. `op=package` još jednom testira, gradi release verziju i sprema **`output/<ime>.zip`**. Unutra: `program/` (gotov
   program), `source/` (izvorni kod s `Cargo.lock`), `TEST_REPORT.txt` i `README.txt`. Paket nastaje samo ako svi testovi prođu.

Paket dobivate u pošti ili pod **📁 Dateien** (pojedinačno ili u ZIP-u projekta). Ostale naredbe: `op=build`, `op=run` (s `args`, `stdin`).

- **Za koji sustav?** Program u `program/` odgovara računalu na kojem radi CASORIX: s Pi-ja Linux program (ARM),
  s Windows laptopa `.exe`. Za drugi sustav sami pokrenite `cargo build --release` u mapi `source/`.
- **Izolacija (Pi/Linux):** Izrada, testiranje i pokretanje idu u bubblewrapu kao `run_code`: bez interneta, bez `.env`, bez home mape,
  upisiva je samo mapa za izradu `.rust/` projekta. Internet ima samo `cargo fetch` (preuzima ovisnosti, ništa ne pokreće).
  Cargo postavke (`.cargo/`) i `rust-toolchain` datoteke iz projekta se ne koriste.
- **Windows:** Bez bubblewrapa alat ostaje isključen. S `PCL_CARGO_UNSAFE=1` u `.env` laptop gradi **bez izolacije**: kod agenata
  (testovi, `build.rs`) tada radi s vašim pravima i mogao bi čitati ili mijenjati datoteke na laptopu. API ključeve ne dobiva u
  okruženju. Uključite samo ako vjerujete agentima i njihovim modelima.
- **Instalacija Rusta:** Pi `curl https://sh.rustup.rs -sSf | sh` (novije od `apt install cargo`), Windows `winget install Rustlang.Rustup`
  i u instalaciji uzmite i „Visual Studio Build Tools (C++)“. Zatim ponovno pokrenite CASORIX i izvršite `selftest.py rust`.
- **Granice:** `PCL_CARGO_TIMEOUT` (900 s po koraku), `PCL_CARGO_MEM_MB` (3072, samo Linux), `PCL_CARGO_JOBS` (2), uvijek samo jedna
  Rust izrada istovremeno. Prva izrada na Pi-ju traje dugo, nakon toga cargo ponovno gradi samo ono što se promijenilo. Agent ima
  `PCL_MAX_TOOL_STEPS` (zadano 6) krugova alata po pokretanju; za veće programe pomaže veća vrijednost, npr. 12. Isključeno: `PCL_CARGO=0`.

## 🛠 Radionica: agenti se sami nadograđuju

S pravom **„Radionica”** agent radi kao na stvarnom računalu, za svaku AI i u svakoj tvrtki. Claude (CLI uz pretplatu) dobiva svoje
Claude Code alate u mapi projekta, Codex svoje, a sve API AI i Ollama alat `befehl`. Ako program nedostaje, agent podnosi
**zahtjev za nadogradnju**: CEO ga provjerava, vi potvrđujete Telegram gumbom ili pod ✋ Odobrenja, zatim poslužitelj instalira točno tu
naredbu i zadatak se nastavlja. Ono što je instalirano navedeno je u `wissen/werkzeuge.md`.

- **Uključivanje:** `PCL_ALLOW_WERKSTATT=1` u `.env`, ponovno pokrenite, kod agenta označite polje i odaberite razinu.
- **Razine:** 1 = svaka naredba pita, 2 = rad u projektu je slobodan, instalacije i brisanje pitaju (zadano), 3 = sve slobodno
  (samo uz `PCL_WERKSTATT_FREI=1`). Pristupni podaci (`.env`, tokeni, ključevi) uvijek su blokirani.
- **Pozor:** naredbe se izvršavaju bez izolacije s vašim korisničkim pravima. Razina 2 prepoznaje instalacije po obliku, to nije sandbox.
- Sve ostalo, uključujući Remotion i probleme: [docs/werkstatt.md](docs/werkstatt.md) (na njemačkom).

## Paralelni rad

Istodobno može raditi do `PCL_WORKERS` zadataka (zadano 2, najviše 6), npr. više suradnika jednog nadređenog ili zadaci
različitih projekata. Agent nikada ne radi na dva zadatka odjednom, a istodobno radi najviše jedan Ollama zadatak
(RAM na Pi-ju). Kod pretplatnih CLI-ja (Claude, Codex) paralelni pozivi brže dostižu limit pretplate; tada postavite `PCL_WORKERS=1`.

## Granice ove verzije

- Nema automatskog heartbeata po rasporedu (zadaci se pokreću ručno ili delegiranjem).
- Nema AI za tekst u video, nema OCR za skenirane/slikovne PDF-ove; CEO sam ne zapošljava nove agente (organigram izrađujete vi).
- Pravi preglednik (`browse_page`) čita stranice, ali ne klikće i ne popunjava obrasce (bez prijava, bez kupnji). Pretraga DuckDuckGo-a bez ključa može biti ograničena ili promijenjena.
- Nema proračuna: tokeni i procijenjeni troškovi se samo prikazuju (📊). Limiti krugova (dorade, provjere, dubina) sprječavaju beskonačne petlje.
- Sesije su jednostavni potpisani kolačići; jedan uređaj ne može se posebno odjaviti
  (promjena lozinke poništava sve sesije).


## Samoprovjera

Nakon instalacije i unosa ključeva `python3 selftest.py` provjerava sve stvarne stvari koje se bez interneta nisu mogle testirati:
web pretragu, čitanje stranica, pretragu slika i generator slika, SSRF zaštitu, svakog AI pružatelja mini zahtjevom (uključujući Ollama),
Telegram (token bota i probna poruka na vaš ID chata), ffmpeg, glasovni izlaz, PDF s dijakriticima, OCR. Pojedinačne skupine:
`selftest.py web | llm | telegram | media | ocr | rust | film`. Svaki redak prikazuje OK, MISSING (neobavezno) ili ERROR s konkretnom napomenom.

## Ollama (lokalni modeli)

Pružatelj „Ollama (lokal)“: ključ nije potreban, popis modela dolazi izravno iz Ollama (`ollama pull qwen2.5:1.5b`). U dijalogu „Firma aus Vorlage“ (tvrtka iz predloška)
postoje gumbi „Everything local (Ollama)“ (sve lokalno) i „Only employees local (Ollama)“ (samo suradnici lokalno); inače Ollamu birate po agentu. Ako Ollama radi na drugom računalu
(npr. laptopu), postavite `OLLAMA_URL` na njegovu adresu. Mali modeli (3B) su na Pi-ju spori i često loše drže protokol alata;
za nadređene jak model, lokalno prije svega za jednostavne suradnike ili chat.

**Dugi odgovori (Pi):** CASORIX pita Ollamu streamingom. Dok model piše, ništa se ne prekida, čak i ako odgovor traje sat vremena.
`OLLAMA_TIMEOUT` (zadano 1800 s) je samo vrijeme čekanja **bez novih podataka**, npr. dok Ollama učitava model i čita zadatak;
`OLLAMA_MAX_TIME` (zadano 7200 s, 0 = bez granice) ograničava ukupno vrijeme. Prekinuti Ollama zahtjev se ne ponavlja.
Dok AI piše, nadzorna ploča dolje lijevo prikazuje „⏳ Agent · Ollama · 4:12 min · 380 Zeichen“. Chat čeka u pozadini,
prozor možete zatvoriti; odgovor je poslije u povijesti.

**Malo RAM-a (≈ 2 GB slobodno):** `qwen2.5:3b` s kontekstom treba oko 2,5 GB i ne staje. Dobro staje `qwen2.5:1.5b`
(preuzimanje ≈ 1 GB, u RAM-u ≈ 1,3–1,6 GB, razumije njemački, turski i engleski); još manji `gemma3:1b` (≈ 0,8 GB preuzimanje, ≈ 1,1 GB RAM).
Za samu Ollamu (`sudo systemctl edit ollama`): `Environment="OLLAMA_CONTEXT_LENGTH=4096"`, `"OLLAMA_NUM_PARALLEL=1"`, `"OLLAMA_MAX_LOADED_MODELS=1"`.
Na Pi 4 računajte s nekoliko riječi u sekundi i nekoliko minuta do prve riječi (dugi sustavski promptovi).

## Claude i ChatGPT preko vaše pretplate (CLI umjesto API ključa)

U `.env`: `PCL_ALLOW_CLI=1`. Programe sami instalirate i jednom prijavljujete na Pi-ju (upute proizvođača:
Claude Code `claude`, OpenAI Codex `codex`; prijava s vašom pretplatom). Nakon toga se „Claude (CLI, your subscription)“ i „ChatGPT (Codex CLI, your subscription)“
pojavljuju u svim popisima pružatelja. Poslužitelj ih poziva bez shella, u praznoj mapi i **bez naših API ključeva u okruženju**
(inače bi `claude` naplaćivao API ključ umjesto pretplate). Ograničenja: sporije od API-ja (pokretanje programa po odgovoru), vrijede limiti pretplate
(mnogo agenata = brzo do limita), a CLI programi imaju vlastite alate; po potrebi prilagodite naredbu preko `PCL_CLI_CLAUDE` / `PCL_CLI_CODEX`.

## Model nestao? Prebacite agente

CASORIX svakih 6 sati (`PCL_MODEL_CHECK_HOURS`) provjerava postoje li modeli agenata još kod pružatelja i primjećuje i kada poziv javi „Modell nicht gefunden“ (model nije pronađen). Tada stiže Telegram poruka, zadatak pada uz jasnu napomenu, a u izborniku **⚠ Models** sve pogođene agente prebacujete na drugi model jednim klikom.

## Veliki timovi

Nadređeni može imati koliko god želite suradnika. U panelu nadređenog (Postavke) pod **Direct reports** (podređeni suradnici) označite sve potvrdnim poljima i spremite dodjelu. Alternativno: povucite donju točku nadređenog na suradnika. Gumb **🗂 Arrange** (poredaj) izrađuje cijeli organigram (skupine od 6 i više suradnika u redovima po 5).

## CEO sam sastavlja svoj tim

CEO iz palete ima pravo **„May build its own team“** (smije sam sastaviti svoj tim, `recruit`). Ako još nema suradnike i dobije zadatak, analizira ga i stvara suradnike s ulogom, radnim uputama i linijama izvješćivanja (do 20, uključujući voditelje odjela s vlastitim timom). Novi suradnici **još nemaju AI**: dodjeljujete ih u izborniku **⚠ Models** (svi odjednom) ili po agentu u postavkama, pa odgovorite u **Pošti** na zadatak (npr. „Weiter“ = nastavi). Nakon toga CEO raspoređuje posao kao i obično. CEO novim suradnicima može dati samo web, slike, čitanje/pisanje datoteka, medije i programiranje, nikada shell.

**I kada tim već postoji**, CEO s ovim pravom smije pri svakom zadatku prilagoditi svoj tim vašim zadacima i uvjetima:
- **Zapošljavanje**: dodatni suradnici, kao gore bez AI. Dobivate poruku na Telegramu i dodjeljujete im AI. Posao dobivaju tek od sljedećeg zadatka ili nakon vašeg „Weiter“.
- **Otpuštanje**: samo suradnici ispod njega, nikada on sam niti agenti izvan njegova tima. Ljudi otpuštenoga pomiču se razinu više. Tko još ima otvoren zadatak, ne biva otpušten.
- **Izmjena**: uloga, radne upute i prava (samo gore navedena) suradnika ispod njega.

**Prava prema ulozi**: CEO treba svakome dati točno ona prava koja mu posao traži. Ako neka zaboravi, sustav ih dodaje na temelju imena, uloge i radnih uputa, npr. istraživanje → *web*, slike/ilustracije/grafika/dizajn → *slike* + *pisanje datoteka*, video/zvuk/glas/PDF/prijelom → *mediji* + *pisanje datoteka*, autor/tekst/lektura → *pisanje datoteka*, programiranje/web-stranica → *programiranje* + *pisanje datoteka*. Ako promijeni ulogu suradnika, prava se ponovno postavljaju prema njoj. Shell, izvršavanje koda, veze i objavljivanje nikada ne daje; to označavate samo vi.

Ako želite unaprijed vidjeti svaku izmjenu tima, označite u prozoru **Freigaben** *Teamänderungen freigeben* (odobri izmjene tima). Bez označene opcije kod CEO-a ne smije ništa od ovoga. Dnevni zadaci (raspored, kontrolni obilazak) nikada ne mijenjaju tim.

## Predaja: nastavak nakon prekida ili promjene modela
Svaki zadatak dobiva datoteku `handover/assignment-<broj>.md` u mapi projekta. Nakon svakog koraka CASORIX u nju upisuje tko je radio (agent, pružatelj, model), koji su alati radili i s kojim rezultatom, rezultat i sljedeći korak (`next_step`). Na vrhu piše gdje se radi: mapa projekta, Git repozitoriji u njoj s adresom i postojeće datoteke `STAND.md` ili `HANDOVER.md`.

- Ako se rad prekine pogreškom (kvota potrošena, pružatelj nedostupan, rušenje), zadatak ostaje otvoren i nastavlja se automatski: nakon 5, 10, 20 … minuta, najviše 6 puta. Telegram to javlja jednom.
- Ako agentu postavite drugi model (agent → postavke, „⚠ Models“ ili promjena za grupu), rad se odmah nastavlja. Tada se ponovno preuzimaju i neuspješni glavni zadaci iz posljednjih 7 dana.
- Nakon ponovnog pokretanja CASORIX-a prekinuti zadaci odmah se nastavljaju.
- Sljedeći model dobiva stanje iz datoteke s uputom da nastavi odande i ništa ne radi dvaput. CEO kontrolni obilazak prikazuje zadatke koji čekaju pod „STOPPED BY AN ERROR“.
- **Kada nestane tokena:** agent u svakom krugu piše kratku bilješku za primopredaju (`progress`: cilj, plan, napravljeno, otvoreno, odluke, datoteke, sljedeći korak). Ona stoji u odjeljku „Current state“ iste datoteke (i u `handover/assignment-<broj>.state.json`). Ako je kvota ili kredit umjetne inteligencije potrošen ili je kontekst pun, poslužitelj upisuje razlog i model. Sljedeći model, od bilo kojeg pružatelja, dobiva bilješku na samom vrhu zadatka s uputom da razumije što je prethodnik namjeravao, da nastavi od sljedećeg koraka i da ništa ne radi dvaput.
- **Rezervna umjetna inteligencija:** pod agent → postavke „Backup AI when the tokens run out“ (ili za sve s `PCL_TOKEN_FALLBACK` u `.env`) upišeš npr. `openrouter/deepseek/deepseek-chat`. Tada CASORIX sam prebacuje agenta kada nestane tokena i rad se odmah nastavlja. Model koji je na ovom zadatku već ostao bez tokena ne bira se ponovno (nema tamo-amo).
- Savjet: ako je u mapi projekta repozitorij s vlastitom `STAND.md` (npr. `git clone https://github.com/KhungFu/swarm` u mapi tvrtke), on se navodi na vrhu datoteke i agenti ga prvo čitaju.

## Radno vrijeme i dnevni zadaci

Bočna traka **🕘 Schedule** (raspored): za svaki projekt postavite početak rada, kraj rada i radne dane. Za svakog suradnika možete napraviti **dnevne zadatke** (fiksno vrijeme, na početku ili na kraju rada, na odabranim danima u tjednu), npr. „svaki dan u 15:00 provjeri web stranicu“. Rezultat stiže u prikaz „Post“ kao svaka objava (i preko Telegrama). Ako je posljednji zadatak nekog rasporeda još u tijeku, ne pokreće se dvaput; ako je Pi u to vrijeme bio isključen, nadoknađuje se do 6 sati. Svaki se raspored može promijeniti preko **✏️ Edit**: suradnik, vrijeme, dani, naslov i tekst (do 6.000 znakova, brojač je ispod polja). „Show the whole text“ prikazuje sve što je spremljeno; predugačak tekst odbija se uz poruku i nikada se ne skraćuje prešutno.
Na početku rada tvrtka ponovno preuzima zadatke koji su ostali nedovršeni (nepokrenuti se pokreću, neuspješni zadaci na vrhu ponavljaju se do `PCL_MAX_RESUMES`=2 puta). Neobavezno tvrtka potpuno miruje izvan radnog vremena. Vrijeme je ono s Pi-ja; ako nije točno, u `.env` postavite `PCL_TZ=Europe/Vienna`.

## CEO kontrolni obilazak

U prozoru **🕘 Schedule** **👑 Set up CEO inspection** (CEO kontrolni obilazak) postavlja se dnevni kontrolni obilazak najvišeg nadređenog (zadano: na kraju rada; ostala vremena preko „New daily task“ + potvrdno polje *Kontrollgang*). Sustav mu prilaže **statusno izvješće** s činjenicama: po suradniku danas započeto/završeno/neuspješno/otvoreno, početci rada izvan radnog vremena, otvoreni zadaci bez početka rada, suradnici bez AI, nedovršeni zadaci i jesu li dnevni zadaci izvršeni. CEO to procjenjuje, po potrebi raspoređuje naredne zadatke svom timu i u pošti piše kontrolno izvješće. „📋 View status report“ (pogledaj statusno izvješće) prikazuje činjenice bez CEO-a.

## Projektna mapa

Svaki projekt ima **mapu sa svojim imenom** pod `workspace/` (npr. `workspace/Buchverlag-Content-Agentur/`, njemački znakovi se transkribiraju). Ostaje ista kada se projekt preimenuje i **nikada se ne briše kada se projekt obriše**. Ako napravite novi projekt istog imena, preuzima postojeću mapu s datotekama. Stare mape s brojevima (`workspace/1`, `workspace/2` …) se pri pokretanju automatski preimenuju po imenu projekta.

## Objavljivanje web stranice

U prozoru **📁 Files of this project** datoteke su poredane po mapama (`input/`, `output/`, `www/`, `wissen/` …). Svaka datoteka ima kućicu za označavanje, svaka mapa jednu za „sve u njoj“, a gore postoji „Select all“; **🗑 Delete selected** nakon pitanja briše sve označene datoteke (podmape koje ostanu prazne, npr. od raspakiranog ZIP-a, također nestaju). **🧹 Empty folder** pokraj svake mape nakon pitanja briše sve u njoj; sama mapa ostaje. Skrivene mape (`.rust/`, `.tmp-*`) nikad se ne diraju. Obrisane datoteke trajno su nestale.

U prozoru **📁 Files of this project** postoji **🚀 Publish website** (objavi). Objavljuje se **samo mapa `www/` u mapi projekta** (`www/index.html`, uz CSS, slike … s relativnim putanjama); sve ostalo u projektu (bilješke, `output/`, `input/`, datoteke s točkom, simboličke veze prema vanjskome) ostaje nevidljivo. Ako nema mape `www/`, isporučuje se, kao i prije, `index.html` iz mape projekta (bez `input/` i skrivenih datoteka). Stranica trajno radi na vlastitom portu (od 8800, `PCL_SITE_PORT_BASE`), zadano samo na samom Pi-ju: `http://127.0.0.1:8800/`. Za pristup u mreži u `.env` postavite `PCL_SITE_HOST=0.0.0.0`. Agenti s pravom „May propose the website for publishing“ (smije predložiti web stranicu za objavu) mogu zatražiti odobrenje za „veröffentlichen“; stranicu na mreži tek vaš klik pod **Freigaben** pušta online. Promjene agenata su odmah vidljive; nakon ponovnog pokretanja stranica se sama ponovno pokreće. Za otvoreni internet ispred mora stajati obrnuti proxy s HTTPS-om (npr. Caddy), a ne mali poslužitelj.
