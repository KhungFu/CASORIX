# CASORIX

🌐 Diller: [Deutsch](README.md) · [English](README.en.md) · **Türkçe** · [Srpski](README.sr.md) · [Bosanski](README.bs.md) · [Hrvatski](README.hr.md)

**A WORLD OF POSSIBILITIES** · The operating system for intelligent companies.

Düğüm editörü olarak bir yapay zekâ ajan ekibi; kendi sunucunuzda çalışır ve Raspberry Pi için yeterince hafiftir.
Proje oluşturun, ajanları sürükleyip alana bırakın, bağlayın (patron → çalışan), her düğüm için yapay zekâ sağlayıcısını, çalışma talimatını ve yetkileri ayarlayın ve görev atayın.

> `docs/` klasöründeki ayrıntılı kılavuzlar şu an yalnızca Almanca yazılmıştır. Uygulamadaki düğme ve menü adları Almanca olarak kalır.

## Kurulum

CASORIX bir Python programıdır (Flask + SQLite) ve birçok sistemde çalışır. Birden çok kurulum
paralel çalışabilir; her birinin kendi şirketleri ve verileri vardır.

| Sistem | Durum | Kılavuz |
| --- | --- | --- |
| Raspberry Pi / Linux (Debian, Ubuntu) | ana sistem, tam özellik kapsamı | aşağıda |
| Windows 10/11 | çalışır, `run_code` olmadan, Rust derleme yalnızca bir anahtarla yalıtımsız, bazı özellikler ek programlar gerektirir | [docs/windows.md](docs/windows.md) |
| macOS | test edildi (çalışıyor) | aşağıda (elle) |
| Kendi görüntü bilgisayarı (ör. ekran kartı olmayan eski bir dizüstü) | referans görselleriyle ücretsiz görseller | [docs/laptop-bildrechner.md](docs/laptop-bildrechner.md) |

Bir bilgisayardan diğerine taşıma: CASORIX'i durdurun ve `data.db`, `workspace/` klasörünü ve `.env` dosyasını kopyalayın
([Pi → Windows örneği](docs/windows.md)).

### Raspberry Pi / Linux

```bash
git clone https://github.com/KhungFu/CASORIX casorix && cd casorix
./install.sh --service     # venv, bağımlılıklar, rastgele şifreli .env, systemd hizmeti
nano .env                  # API anahtarlarını girin, ardından: sudo systemctl restart casorix
```

Hizmet olmadan: `./install.sh` ve sonra `./venv/bin/python app.py` → http://127.0.0.1:8787.
Giriş şifresi `.env` içindedir (`APP_TOKEN`). Güncelleme, yeniden başlatma, yedekleme: [İşletim](#işletim-kim-neyi-nerede-ne-zaman-nasıl-yapar).
Daha fazla özellik (video, OCR, derleyiciler, tarayıcı): `./install.sh --all`.

### Windows

CASORIX klasöründe PowerShell:

```powershell
git clone https://github.com/KhungFu/CASORIX casorix; cd casorix
powershell -ExecutionPolicy Bypass -File install.ps1
notepad .env
deploy\windows\casorix-start.bat
```

`install.ps1` ardından tüm gereksinimleri denetler (video, ses, tarayıcı, OCR, film stüdyosu, görüntü sunucusu, Rust, derleyiciler), eksik her parçayı komutu ve boyutuyla gösterir ve **her kurulumdan önce sorar** (j/n = evet/hayır, a = sonrakilerin hepsine evet, x = sonrakilerin hepsine hayır). “j” olmadan hiçbir şey kurulmaz. `casorix-start.bat` her başlatmada yeniden denetler ve 20 saniye süreli tek bir soru sorar; yanıt gelmezse CASORIX yine başlar (otomatik başlatma asla takılmaz). Yalnızca göstermek için: `venv\Scripts\python.exe voraussetzungen.py --liste`.

Windows'ta eksik olanlar, otomatik başlatma ve Pi ile paralel çalışma: [docs/windows.md](docs/windows.md).
Sonradan güncelleme: `git pull`, ardından yeniden başlatın.

### macOS (test edildi)

```bash
git clone https://github.com/KhungFu/CASORIX casorix && cd casorix
python3 -m venv venv && ./venv/bin/pip install -r requirements.txt
cp .env.example .env       # APP_TOKEN=<uzun şifre> girin, API anahtarlarını ekleyin
./venv/bin/python app.py   # http://127.0.0.1:8787
```

`install.sh` Debian/Ubuntu için yapılmıştır (apt), bu yüzden macOS'ta yukarıdaki gibi elle kurun. Ek programlar Homebrew ile
(`brew install ffmpeg tesseract poppler`). `run_code` yalnızca Linux'ta vardır.

### Kendi bilgisayarınızda görseller

Ev ağındaki bir bilgisayar (ekran kartı olmasa bile en az 8 GB RAM ile) CASORIX için referans görselleriyle
ücretsiz görseller üretebilir. `.env` dosyasında tam olarak bu iki satırı etkin bırakın (`#` olmadan yalnızca bir `IMAGE_PROVIDER=` satırı):

```
IMAGE_PROVIDER=sdcpp
SDCPP_URL=http://<görsel bilgisayarının IP'si>:1234    # görsel bilgisayarının kendisinde: http://127.0.0.1:1234
```

Kurulum: [docs/laptop-bildrechner.md](docs/laptop-bildrechner.md).

### Blender ile animasyon filmleri

CASORIX'in çalıştığı bilgisayarda Blender kuruluysa, ajanlar çizgi film çeker: kendi sesi ve ağız hareketi olan karakterler,
sahneler, kamera, altyazı, sesli bitmiş film (`film` aracı, „🐶 Animationsstudio“ şirket şablonu).
CASORIX Blender'ı kendisi bulamazsa `.env` dosyasına ekleyin:

```
BLENDER_PATH=C:\Program Files\Blender Foundation\Blender 4.2\blender.exe
```

Kılavuz ve senaryo biçimi (Almanca): [docs/filmstudio.md](docs/filmstudio.md).

## İşletim: kim neyi, nerede, ne zaman, nasıl yapar

**Kim:** Bunların hepsini bilgisayarın sahibi (siz) yapar, ajanlar değil. Komutlar CASORIX klasöründe çalışır: Pi'de terminalde (`cd ~/casorix`), Windows'ta PowerShell'de
(`cd $HOME\casorix`, ya da klasörü nereye koyduysanız orada).

### Kısa genel bakış

| Ne | Ne zaman | Raspberry Pi / Linux (hizmetle) | Windows |
| --- | --- | --- | --- |
| Başlatma | kurulumdan sonra, otomatik başlatma olmadan yeniden başlatmadan sonra | `sudo systemctl start casorix` | `deploy\windows\casorix-start.bat` dosyasına çift tıklayın (pencereyi açık bırakın) |
| Durdurma | taşımadan, yedeklemeden, güncellemeden önce | `sudo systemctl stop casorix` | başlatma penceresini kapatın (ya da içinde Ctrl+C) |
| Yeniden başlatma | `.env` her değiştiğinde, güncellemeden sonra | `sudo systemctl restart casorix` | başlatma penceresini kapatın, `casorix-start.bat` dosyasını yeniden çalıştırın |
| Çalışıyor mu? | sorun olduğunda | `systemctl status casorix` | başlatma penceresi açık mı? Tarayıcı: <http://127.0.0.1:8787> |
| Günlüğe bakma | hatalarda | `journalctl -u casorix -f` (Ctrl+C ile çıkılır) | başlatma penceresinde görünür |
| Güncelleme | yeni bir sürüm olduğunda (ör. birleştirilmiş bir pull request'ten sonra) | aşağıya bakın | aşağıya bakın |
| Kontrol | kurulumdan, güncellemeden, yeni anahtarlardan sonra | `python3 selftest.py` | `python selftest.py` |
| Anahtarlar / ayarlar | yeni anahtar, başka görsel sağlayıcısı | `nano .env`, sonra yeniden başlatın | `notepad .env`, sonra yeniden başlatın |
| Yedekleme | düzenli olarak, taşımadan ve büyük güncellemelerden önce | `data.db`, `workspace/`, `.env` kopyalayın (önce durdurun) | CASORIX klasöründe aynısı |

### Güncelleme (yeni sürümü alma)

**Raspberry Pi / Linux**, terminalde:

```bash
cd ~/casorix
git pull
./install.sh               # yalnızca requirements.txt değiştiyse gerekir; .env değişmez
sudo systemctl restart casorix
python3 selftest.py llm     # yapay zekâ sağlayıcılarının yanıt verdiğini kısaca kontrol edin
```

**Windows**, PowerShell'de:

1. `cd $HOME\casorix`
2. `git pull`
3. Yalnızca paketler değiştiyse (ya da emin değilseniz): `powershell -ExecutionPolicy Bypass -File install.ps1`
   (mevcut `.env` değişmez).
4. CASORIX'in siyah başlatma penceresini kapatın.
5. `deploy\windows\casorix-start.bat` dosyasını yeniden başlatın (çift tıklayın ya da PowerShell'e yazın).
6. Kontrol: `python selftest.py llm`

`git pull` „local changes would be overwritten“ diyorsa, programın bir dosyasını kendiniz değiştirmişsiniz demektir.
`git stash` değişikliği kenara koyar, ardından `git pull` komutunu tekrarlayın. Verileriniz (`data.db`, `workspace/`, `.env`)
bundan asla etkilenmez, çünkü Git bunları bilmez.

### Otomatik başlatma

- **Pi:** `./install.sh --service` hizmeti kurar; böylece her açılışta kendiliğinden başlar.
- **Windows:** Win+R tuşlarına basın, `shell:startup` yazın ve oraya `deploy\windows\casorix-start.bat` dosyasının bir kısayolunu koyun
  (kullanıyorsanız `bildrechner-start.bat` dosyasının da). Bunun için Windows'un kendiliğinden oturum açması gerekir
  ([docs/windows.md](docs/windows.md), bölüm 4).

### `.env` ayarlarını değiştirme

- Her ayar tam olarak bir kez, başında `#` olmadan yazılır. `#` ile başlayan satırlar kapalıdır. Yinelenen satırlarda
  ilki geçerlidir.
- Her değişiklikten sonra CASORIX'i yeniden başlatın, yoksa eski durum geçerli kalır.
- Anahtarları asla sohbetlere, ekran görüntülerine ya da depoya kopyalamayın. Bir anahtar bir yere yanlışlıkla düştüyse: sağlayıcıda iptal edin ve yenisini girin.
- Sonra `selftest.py` ile kontrol edin. Tek tek alanlar: `selftest.py llm`, `web`, `telegram`, `media`, `ocr`, `code`.
- Eksik ayarların hepsini tek seferde ekleyin (SSH ile de): `python3 env_sync.py` yalnızca `.env` dosyasında şablona göre neyin eksik olduğunu gösterir (yalnızca adlar, asla değerler). `python3 env_sync.py --write` önce `.env.bak-<zaman>` yedeğini oluşturur, sonra eksik satırları sona ekler. Mevcut satırlar değişmez, isteğe bağlı satırlar `#` ile kapalı kalır, anahtarlar ve parolalar her zaman boş eklenir. Şablonu (`.env.example` ya da bulut sunucusunda `deploy/cloud/env.example`) betik kendisi seçer; sabitlemek için `--template local` ya da `--template cloud`.

### Selbsttest sonuçlarını okumak

- **OK:** çalışıyor.
- **MISSING (eksik):** isteğe bağlıdır; satır, eklemek için komutu verir (Windows'ta Windows komutunu).
  Yalnızca ajanlarınız bunu kullanıyorsa gerekir (ör. video, sesli okuma, taranmış PDF'ler).
- **ERROR (hata):** girdiğiniz bir şey çalışmıyor; çoğu zaman geçersiz ya da süresi dolmuş bir anahtar ya da çalışmayan bir hizmet
  (ör. görsel bilgisayarı). Satır nedenini gösterir.
- Bir web hizmetinde tek bir zaman aşımı (Timeout) genellikle geçicidir: daha sonra yeniden deneyin.

### Görsel bilgisayarı (kullanılıyorsa)

- **Nerede:** görselleri üreten bilgisayarda (ör. dizüstü), klasör `C:\bildrechner`.
- **Ne zaman:** ajanların görsel üretmesi gerektiği sürece çalışmalı.
- **Nasıl:** Kurulum bir kez yapılır: CASORIX klasöründe PowerShell içinde
  `powershell -ExecutionPolicy Bypass -File deploy\windows\bildrechner-einrichten.ps1` (program ve modelleri indirir).
- **Nasıl çalıştırılır:** `C:\bildrechner\bildrechner-start.bat` dosyasını başlatın, pencereyi açık bırakın. CASORIX'in `.env` dosyasında
  `IMAGE_PROVIDER=sdcpp` ve `SDCPP_URL=...` ([kılavuz](docs/laptop-bildrechner.md)), ardından CASORIX'i yeniden başlatın.

### Film stüdyosu (kullanılıyorsa)

- **Nerede:** Blender'ın kurulu olduğu bilgisayarda (ör. dizüstü). `film` aracını kullanan şirket **bu** CASORIX kurulumunda çalışmalıdır.
- **Ne zaman:** Blender'ın açık olması gerekmez, CASORIX onu her sahne için arka planda başlatır ve yeniden kapatır.
- **Kontrol:** `python selftest.py film` (Windows) ya da `python3 selftest.py film`.
- **Ne kadar sürer:** 640×360 ve saniyede 12 karede, dizüstüne göre 10 saniyelik film başına yaklaşık 1 ila 5 dakika. Blender hiçbir zaman görsel bilgisayarıyla aynı anda çalışmaz.

### Taşınma (ör. Pi → dizüstü)

Adım adım [docs/windows.md](docs/windows.md) dosyasında, „Phase 2 – Umzug“ bölümünde (Almanca). Kısaca: ikisini de durdurun, `data.db`,
`workspace/` ve `.env` dosyalarını kopyalayın, yeni bilgisayarda başlatıp kontrol edin ve ancak ondan sonra eskisini kapatın.
Telegram'ı yalnızca tek bir bilgisayarda kaydedin.

### Bir şey eksik olduğunda ne olur

Bu liste programda her değişiklikle genişletilir. Her satır sistemin ne yaptığını ve sizin ne yapmanız gerektiğini söyler.

| Eksik | Sistem ne yapar | Siz ne yaparsınız |
| --- | --- | --- |
| `.env` | CASORIX anahtarsız ve şifresiz başlar; yalnızca bu bilgisayardan erişilebilir. `HOST=0.0.0.0` ile `APP_TOKEN` boş olduğu sürece başlatma iptal edilir. | `./install.sh` (Pi) ya da `install.ps1` (Windows) rastgele şifreli bir tane oluşturur. |
| Şifre (`APP_TOKEN`) yok ve adres `localhost` ya da `127.0.0.1` değil | CASORIX “Without a password …” (403) yanıtını verir. Böylece yabancı bir web sitesi tarayıcı üzerinden uygulamaya gizlice erişemez (DNS rebinding). Bulut hesapları ve şifreli kurulumlar etkilenmez. | `http://localhost:8787` adresini açın ya da `.env` içinde `APP_TOKEN` (en az 12 karakter) belirleyip yeniden başlatın. |
| `.env` içindeki bir ayar (satır yok ya da `#` ile kapalı) | CASORIX varsayılan değeri kullanır. Tüm ayarlar açıklamaları ve varsayılan değerleriyle `.env.example` dosyasında (gerçek değerler olmadan) yer alır; güncelleme mevcut bir `.env` dosyasının üzerine yazmaz. | İstediğiniz satırı `.env.example` dosyasından `.env` dosyasına kopyalayın, değeri girin, yeniden başlatın. |
| Arama anahtarı (`TAVILY_API_KEY`, `BRAVE_API_KEY`) ya da `SEARXNG_URL` | Web araması önce DuckDuckGo'ya, sonra anahtarsız Tavily'ye sorar. İkisi de otomatik istekleri zaman zaman engeller. Hiçbir hizmet yanıt vermezse araç, her hizmetin nedeniyle birlikte `ERROR: the web search is NOT working` bildirir, asla „No results“ demez. Kayıtlı bir anahtar geçersizse ya da kotası bittiyse sıradaki hizmet devreye girer ve neden sonuçta yazar. `SEARXNG_URL` ile hiçbir istek sorulmadan DuckDuckGo'ya ya da anahtarsız Tavily'ye gitmez. | tavily.com adresinden ücretsiz bir anahtar alın ve 🔑 API anahtarları bölümünde „Arama“ grubuna girin (hemen geçerlidir) ya da `.env` dosyasına yazın. |
| `env_sync.py` için şablon (`.env.example` ya da `deploy/cloud/env.example`) | `env_sync.py` `ERROR: template not found` bildirir ve hiçbir şeyi değiştirmez. `--write` olmadan betik hiçbir şeyi değiştirmez; `--write` ile önce her zaman `.env.bak-<zaman>` oluşturulur (yalnızca sizin okuyabileceğiniz). | Depoyu güncelleyin (`git pull`) ya da şablonu `--template <yol>` ile belirtin. |
| Windows ek programları (ffmpeg, Piper/edge-tts, tarayıcı, Tesseract + diller, Poppler, Blender, görüntü sunucusu, Rust + Build Tools, Node/TypeScript, Java, Go, GCC, Git Bash, Ruby, PHP, Lua) | `install.ps1` ve `casorix-start.bat` listeyi komutlarla gösterir ve her kurulumdan önce sorar. “n” ile reddedilenler `.voraussetzungen-nein` dosyasında tutulur: başlatma artık sormaz, `install.ps1` yeniden sorar. `requirements.txt` son kurulumdan beri değiştiyse başlatma `pip install` önerir. Yeni kurulan programlar yeni pencere açmadan bulunur (PATH başlangıçta genişletilir). Görüntü sunucusu çalışmıyorsa (`IMAGE_PROVIDER=sdcpp`, yerel) başlatma onu çalıştırmayı önerir. | Pencerede “j” ile yanıtlayın ya da `powershell -ExecutionPolicy Bypass -File install.ps1` çalıştırın. Bir kurulum olmazsa, elle yapmak için komut çıktıda yazar. |
| `data.db` | Boş olarak yeniden oluşturulur. Şirketler, görevler ve gönderiler kaybolur. | Önce yedekleyin (İşletim bölümüne bakın). Yalnızca bir yedekten geri kopyalayın. |
| `.env` içindeki API anahtarı | Sağlayıcı selbsttest'te MISSING olarak gösterilir ve ajanlar kullanmaz. Girilmiş ama geçersizse: HTTP 401 ile ERROR. | Anahtarı girin ya da satırı `#` ile kapatın. |
| Ollama erişilemiyor veya model çok büyük | Görev „Ollama not reachable“ ya da „Not enough RAM for this model“ ile başarısız olur; eksik model „`ollama pull …`“ bildirir. Ollama `OLLAMA_TIMEOUT` saniye boyunca hiçbir şey göndermezse istek bu uyarıyla, tekrarlanmadan durur. | `systemctl status ollama`, daha küçük bir model çekin (`ollama pull qwen2.5:1.5b`) ve ajanda seçin ya da `OLLAMA_TIMEOUT` değerini artırın. |
| Yapay zekânın kendi bağlantısı (ör. Claude aboneliğinden Canva, kendi MCP sunucusu) | CASORIX durumu her Claude çağrısında okur. Bir bağlantı çalışmazsa („FAILED“, „NEEDS SIGN-IN“, „NOT AVAILABLE“) ya da `tokens/claude-mcp.json` hatalıysa, bu kayda geçer (`ai_link_failed`), Telegram en fazla 6 saatte bir bildirir ve CEO kullanmış gibi davranmak yerine bunu size dürüstçe söyler. Kurulum yoksa her şey eskisi gibi, yalnızca bağlantısız çalışır. | [docs/ki-verbindungen.md](docs/ki-verbindungen.md) (Almanca): `.env` içinde `PCL_CLAUDE_CONNECTORS=Canva` ya da `tokens/claude-mcp.json` içinde sunucular, ardından `python selftest.py links`. |
| `PCL_CLAUDE_CONNECTORS` ile normal Claude oturumu (`~/.claude`, `claude` → `/login`) | `claude setup-token` ile alınan uzun süreli token, claude.ai bağlayıcılarını yüklemez. Bu yüzden bağlayıcılar tanımlıysa ve normal oturum varsa CASORIX `claude` programını tokensiz başlatır (`PCL_CLAUDE_AUTH=auto`). Normal oturum yoksa her şey token ile çalışmaya devam eder, Canva o zaman „NOT AVAILABLE“ gösterir ve `selftest.py links` nedeni „Claude sign-in“ satırında söyler. Oturumun süresi dolmuşsa çağrı bir kez token ile tekrarlanır (kayıt `claude_login_fallback`). | CASORIX kullanıcısıyla `claude` başlatın, `/login`, `/exit`, CASORIX'i yeniden başlatın, bkz. [docs/ki-verbindungen.md](docs/ki-verbindungen.md) (Almanca). `PCL_CLAUDE_AUTH=token` eski davranışı zorlar. |
| `.env` içindeki `PIPER_MODEL` olmayan bir dosyayı gösteriyor | CASORIX sesi `models/piper/` klasöründen alır, `selftest.py media` bunu „Piper“ satırında söyler. `~`, tırnak işaretleri ve CASORIX klasörüne göre yollar kabul edilir. Orada da ses yoksa öz test nedeni söyler (`piper` programı yok ya da `.onnx` dosyası yok). | `PIPER_MODEL` satırını düzeltin ya da silin, yoksa `./install.sh`. |
| Çalışma tasarımı olmadan Canva üzerinden görseller (`IMAGE_PROVIDER=canva` ya da Canva bağlayıcısı, `PCL_CANVA_DESIGN` yok) | CASORIX o zaman kendisi görsel üretmez. Bir Claude CLI ajanı referans görseli `canva_upload` ile Canva'ya yükler ve görseli orada üretir. Canva bağlayıcısı yoksa `image_generate` „not connected“ bildirir. Başka bir görsel sağlayıcısı başarısız olursa hata Canva yolunu gösterir ve referans görseller varken artık referanssız ücretsiz yedek görsel üretilmez. | [docs/ki-verbindungen.md](docs/ki-verbindungen.md) (Almanca): `PCL_CLAUDE_CONNECTORS=Canva`, Claude (CLI) sağlayıcılı ve `images` yetkili ajan. Canva „NOT AVAILABLE“ gösterirse: Canva'yı `claude mcp add --scope user canva https://mcp.canva.com/mcp` ile kaydedin (kılavuzdaki bölüm). |
| Tüm ajanlar için Canva (`IMAGE_PROVIDER=canva` + `PCL_CANVA_DESIGN`) | Gemini veya Codex kullananlar dahil her ajan, görselleri sizin Canva hesabınızda üretir (referans görsellerle de) ve tam boyutta alır. Sunucu bunun için Claude CLI kullanır, her çağrı Claude aboneliğinizden sayılır. Canva'daki veya Claude aboneliğindeki kota dolarsa `IMAGE_FALLBACK=openrouter` devreye girer (kredi harcar) ve Canva'ya bir saat boyunca yeniden sorulmaz. Diğer hatalarda ücretli yedek görsel üretilmez, nedeni belirten bir mesaj gelir. Canva'daki çalışma tasarımı yoksa hiçbir görsel üretilemez. | Canva'daki çalışma tasarımını silmeyin, `selftest.py links` çalıştırın, bkz. [docs/ki-verbindungen.md](docs/ki-verbindungen.md). |
| Senaryodaki ses efekti dosyası (film stüdyosunda `geraeusche`) | Senaryo denetimi eksik ya da uygun olmayan her dosyayı sahne ve numarasıyla bildirir, hiçbir şey kaydedilmez. Bir ses, var olmayan bir diyalog satırına bağlıysa yalnızca o ses atlanır. | Dosyayı `sound_generate` ile üretin (`AUDIO_PROVIDER=elevenlabs`) ya da kendi dosyanızı `film/geraeusche/` içine koyun, bkz. [docs/filmstudio.md](docs/filmstudio.md) (Almanca). |
| Senaryoda atmo veya müzik (film stüdyosunda `atmo`, `musik`, `ducken`) | Dosya eksikse senaryo denetimi sahneyi ve alanı bildirir, hiçbir şey kaydedilmez. Atmo, müzik ve ses efekti yoksa `op=check` sessiz sahneleri listeler, film yine de oluşturulur. Müzik ve atmo konuşma sırasında otomatik olarak kısılır. | Dosyayı `sound_generate` ile üretin (`kind` sfx veya music) ya da kendiniz koyun; `"ducken": false` kısmayı kapatır, bkz. [docs/filmstudio.md](docs/filmstudio.md). |
| `SDCPP_URL` (`IMAGE_PROVIDER=sdcpp` ile) | Görsel istekleri „SDCPP_URL is missing“ (eksik) hatasıyla başarısız olur. `IMAGE_FALLBACK=pollinations` ile referanssız, ücretsiz bir yedek görsel üretilir ve sonuçta bir not yer alır. | `.env` dosyasına satırı ekleyin, CASORIX'i yeniden başlatın. |
| Görsel bilgisayarına ulaşılamıyor (dizüstü kapalı, güvenlik duvarı, yanlış IP) | Yukarıdaki gibi: „ConnectionError“ (erişilemiyor) hatası; yedekle bir yedek görsel. | Dizüstünü açın, `bildrechner-start.bat` dosyasını başlatın, IP'yi ve güvenlik duvarını kontrol edin. |
| Yedek olarak görsel bilgisayarı (`IMAGE_FALLBACK=sdcpp`) | Ana sağlayıcı başarısız olursa (ör. Gemini veya OpenRouter kredisi bitti, kota doldu), CASORIX görseli aynı referans görsellerle kendi görsel bilgisayarınızdan ister ve sonuçta bir not yer alır. Görsel bilgisayarı kapalıysa veya `SDCPP_URL` eksikse listedeki sonraki yedek kullanılır (ör. `IMAGE_FALLBACK=sdcpp,pollinations`), yoksa iki nedeni de belirten bir hata gelir. Windows'ta başlatma, görsel bilgisayarını başlatmayı önerir. | `SDCPP_URL` ayarlayın, `bildrechner-start.bat` başlatın, bkz. [docs/laptop-bildrechner.md](docs/laptop-bildrechner.md). |
| `sd-server.exe` (Windows, görsel bilgisayarı) | `bildrechner-start.bat` „sd-server.exe fehlt“ (eksik) gösterir ve hiçbir şey başlatmaz. | `deploy\windows\bildrechner-einrichten.ps1` dosyasını çalıştırın. |
| Model dosyası (Windows, görsel bilgisayarı) | Başlatma dosyası eksik dosyayı adıyla belirtir ve başlamaz. Yalnızca büyük dil modeli (`Qwen3-4B-Q4_K_M.gguf`) eksikse ve daha küçüğü varsa, onu kullanır. | Kurulum betiğini yeniden çalıştırın; yalnızca eksik dosyayı indirir. |
| Windows çalışma zamanı `VCOMP140.DLL` | `sd-server.exe` „VCOMP140.DLL nicht gefunden“ (bulunamadı) bildirir ve kapanır. | Kurulum betiğini yeniden çalıştırın (3. adım çalışma zamanını kurar), sonra başlatma dosyasını açın. |
| Port 1234 için güvenlik duvarı kuralı (Windows) | Yalnızca Pi görsel bilgisayarına ulaşamaz. Dizüstünün kendisi çalışmaya devam eder. | [docs/laptop-bildrechner.md](docs/laptop-bildrechner.md) dosyasındaki 4. bölümden komutu yönetici olarak çalıştırın. |
| `macros/` içinde makro veya `macros/<site>.json` oturumu (`PCL_MACROS=1` ile) | Makro yoksa `site_macro` aracı görünmez. Kayıtlı oturum yoksa makro bir uyarıyla durur. MagicLight veya Flow sayfasını değiştirirse `site_macro` ERROR verir ve `output/` içine `<site>-fehler.png` koyar. Kendi denetimi (`browser`) MISSING gösterir. | Makroyu [macros/README.md](macros/README.md) açıklamasına göre (yeniden) kaydedin. |
| `makro_aufnehmen.py` (programlamadan makro kaydetme) | Dosya yoksa makroları şablondan elle oluşturmanız gerekir. Ekran veya Playwright yoksa kayıt başlamaz. | `git pull`, masaüstünde çalıştırın, bkz. [macros/README.md](macros/README.md). |
| `FAL_KEY` olmadan `VIDEO_AI=auto` | `video_ai` videoları yalnızca ffmpeg ile büyütür (yeni ayrıntı eklemez) ve sesleri `AUDIO_PROVIDER` üzerinden ekler. Dudak senkronu `FAL_KEY` eksik olduğunu bildirir. Anahtar girilince her şey hemen fal.ai üzerinden çalışır (ücretli). | `FAL_KEY` değerini 🔑 API keys penceresine girin. |
| Açılmış ZIP (`input/<ad>/`) | Yüklemede CASORIX her ZIP'i güvenli şekilde `input/<ad>/` klasörüne açar (`..` yolları, bağlantılar ve `__MACOSX` olmadan). ZIP bozuksa veya açılınca `PCL_UNZIP_MAX_MB` (varsayılan 2000) sınırından büyükse yalnızca ZIP kalır, kayıtta `file_unzip_failed` görünür. Bir ajan klasörü olmayan bir ZIP okursa (örn. güncellemeden önce yüklenmiş), `read_file` onu o zaman açar. | Hiçbir şey. Çok büyük ZIP'lerde `PCL_UNZIP_MAX_MB` artır veya parça parça yükle. `PCL_UNZIP_UPLOADS=0` açmayı kapatır. |
| `ffmpeg`, `tesseract`, `pdftoppm`, sesli çıktı | İşlev eksiktir. Bunu kullanması gereken ajanlar hatayı sonuçta bildirir. Selbsttest ERROR (Pi) ya da MISSING (Windows) gösterir. | Programı kurun (komutlar selbsttest'te ve [docs/windows.md](docs/windows.md) dosyasında). |
| Blender (`film` aracı) | `save`, `check`, `voices` ve `assemble` yine çalışır. `preview` ve `render`, `BLENDER_PATH` ipucuyla „Blender was not found“ (Blender bulunamadı) bildirir. Selbsttest MISSING gösterir. | Blender'ı kurun (`winget install BlenderFoundation.Blender`) ya da `.env` içinde `BLENDER_PATH` ayarlayın, yeniden başlatın. |
| `film/film.json` (senaryo) | `film`, „film/film.json is missing“ (eksik) bildirir ve önce `op=save` ile bir senaryo kaydedilmesini ister. Hatalı bir senaryo kaydedilmez, yanıt tüm hataları listeler. | Hiçbir şey, ajanlar onu kendileri oluşturur. Elle de yazabilirsiniz ([docs/filmstudio.md](docs/filmstudio.md)). |
| Senaryoda adı geçen görsel, müzik ya da `.blend` dosyası | Kontrol sahneyi, karakteri ve yolu bildirir, hiçbir şey render edilmez. | Dosyayı `assets/` ya da `input/` klasörüne koyun veya senaryodaki yolu düzeltin. |
| Bir sahnenin klibi (`film/clips/`) | `assemble` eksik sahneleri bildirir ve kurgu yapmaz. `render` yarıda kalırsa (zaman sınırı), biten kareler korunur ve sonraki çağrı oradan devam eder. | Hiçbir şey, ajanlar `render` komutunu yeniden çağırır. |
| Film için sesli okuma | `voices`/`render`, „No speech output available“ (sesli okuma yok) ile durur. Hiç diyaloğu olmayan sahneler yine çalışır. | Yukarıdaki „sesli okuma“ satırındaki gibi (Windows'ta `edge-tts` + `TTS_ENGINE=edge`). |
| `cargo` (Rust, `rust_project` aracı) | Araç ajanlara gösterilmez; `rustc` varsa `check_code` `.rs` dosyalarını denetlemeye devam eder. Selbsttest (`selftest.py rust`) kurulum komutuyla MISSING gösterir. | Rust kurun: Pi `curl https://sh.rustup.rs -sSf \| sh`, Windows `winget install Rustlang.Rustup`. Ardından CASORIX'i yeniden başlatın. |
| `~/.cargo/bin` `PATH` içinde değil (servis, `~/.profile` olmayan kabuk) | CASORIX başlangıçta `~/.cargo/bin` ve `~/.local/bin` klasörlerini `PATH`'e kendisi ekler (`win_pfade.py`), cargo ve rustc bulunur. Yanlış bir `PCL_CARGO_PATH` atlanır, normal arama devam eder. | Yapılacak bir şey yok. cargo başka bir yerdeyse: `.env` içinde `PCL_CARGO_PATH` değerini tam yola ayarlayın. |
| Rust derlerken bubblewrap (Pi/Linux) | `rust_project`, tıpkı `run_code` gibi gizli kalır. | `./install.sh --run` |
| `PCL_CARGO_UNSAFE=1` (Windows) | Windows'ta yalıtım yoktur, bu yüzden anahtar olmadan `rust_project` gizli kalır. Anahtarla dizüstü bilgisayar yalıtımsız derler. | Yalnızca riski biliyorsanız ayarlayın ([Rust programları](#-rust-programlarını-eksiksiz-derleme)), sonra yeniden başlatın. |
| Rust klasöründe `Cargo.toml` | `rust_project` "Cargo.toml is missing in …" bildirir ve ajanın önce oluşturması gereken dosyaları adlandırır. | Hiçbir şey, ajan bunları `write_code` ile oluşturur. |
| Rust bağımlılıkları için internet (crates.io) | `cargo fetch` başarısız olur, hiçbir şey derlenmez, ajan hata mesajını alır. Daha önce indirilen bağımlılıklar `.rust/cargo-home` içinde kalır ve çalışmaya devam eder. | İnternet bağlantısını kontrol edin ve görevi yeniden başlatın. |
| Rust paketi için geçen testler | Paket **oluşturulmaz** ("NO PACKAGE"); ajan hataları satır numarasıyla alır ve düzeltmek zorundadır. Test yoksa paket, sonuçta bir WARNING ile oluşturulur. | Hiçbir şey, ajan düzeltir ve yeniden derler. Vazgeçerse şef üzerinden geri gönderin. |
| Projede `.rust/` klasörü (derleme klasörü) | Bir sonraki derlemede yeniden oluşturulur, o zaman daha uzun sürer (her şey yeniden indirilir ve derlenir). Gizlidir ve ZIP indirmesine dahil değildir. | Hiçbir şey. Yer kalmazsa silebilirsiniz. |
| Telegram belirteci ya da sohbet kimliği | Telegram kapalı kalır, diğer her şey çalışır. Selbsttest MISSING gösterir. | Yalnızca mesajları telefonunuza almak istiyorsanız gerekir. |
| Projede bir klasör ya da dosya (`wissen/`, `input/`) | Var olmayan klasörler boş sayılır. Ajanlar şirket bilgisi olmadan çalışmaya devam eder. | Projede dosyayı ya da klasörü oluşturun veya yükleyin. |
| Silinen dosya veya boşaltılan klasör (dosya görünümü, „🗑 Delete selected“ / „🧹 Empty folder“) | Dosyalar kalıcı olarak gider, çöp kutusu yoktur. Klasörün kendisi kalır, ajanlar çalışmaya devam eder ve eksik dosyaları yukarıdaki gibi ele alır. Silinen dosya senaryoda geçiyorsa veya görevde adı geçiyorsa, ajan onu eksik olarak bildirir. | Dosyalara hâlâ ihtiyacınız varsa önce „⬇ Everything as ZIP“ ile indirin, aksi halde dosyayı yeniden yükleyin. |
| Bir video sağlayıcısının anahtarı (ör. `KLING_SECRET_KEY`, `HIGGSFIELD_API_KEY_SECRET`) | `video_generate` „VIDEO_PROVIDER=…, but … is missing in .env“ (eksik) der ve hiçbir şey üretmez; listedeki diğer sağlayıcılar çalışmaya devam eder. Öz test sağlayıcıyı MISSING olarak gösterir. | Anahtarı girin ([docs/videodienste.md](docs/videodienste.md)) ya da sağlayıcıyı `VIDEO_PROVIDER` satırından silin, yeniden başlatın. |
| Video sağlayıcısındaki bakiye | Sağlayıcı bir hatayla yanıt verir (çoğunlukla HTTP 402/429 ya da „insufficient balance“), ajan bu metni sonucunda görür. Yerine başka bir sağlayıcı devreye girmez. | Bakiye yükleyin ya da `provider` ile veya `VIDEO_PROVIDER` içinde başka bir sağlayıcı seçin. |
| `FAL_KEY` (`VIDEO_PROVIDER=fal`, `VIDEO_AI=fal` ya da `AUDIO_PROVIDER=fal` ile) | `video_generate`, `video_ai` ya da `sound_generate` „FAL_KEY is missing“ der ve hiçbir şey üretmez. | fal.ai anahtarını girin ya da `VIDEO_AI`/`AUDIO_PROVIDER` satırını kaldırın. |
| `ELEVENLABS_API_KEY` (gerektiğinde daha iyi sesler) | Her şey yerel seslerle eskisi gibi çalışır. Yine de `engine: elevenlabs` ya da `TTS_ENGINE=elevenlabs` kullanılırsa veya ElevenLabs/OpenAI başarısız olursa (anahtar, bakiye, internet), yerel ses konuşur ve sonuç “NOTE: … nicht genutzt” ve nedeniyle başlar. Filmde satır bir sonraki `voices` çağrısında bulut sesiyle yeniden denenir. `TTS_FALLBACK=0` ile görev bunun yerine durur. | elevenlabs.io anahtarını `.env` dosyasına yazın ve yeniden başlatın. Kılavuz: 📖 → “🎙 Voices and ElevenLabs”. |
| ElevenLabs'te bakiye veya internet ya da `OPENAI_API_KEY` (`TTS_ENGINE=openai`) | Yerel ses devreye girer, sonuçta HTTP koduyla bir NOTE bulunur. Filmde satır, bir sonraki `voices` çağrısında yeniden bulut sesiyle denenir. `TTS_FALLBACK=0` ile görev bunun yerine iptal edilir. Yerel ses de yoksa `speak` "No speech output available" bildirir. | Bakiyeyi yükleyin veya anahtarı kontrol edin. Yedek ses için espeak-ng ya da Piper kurun. |
| CEO'nun yeni aldığı çalışanın yapay zekâsı | Yeni çalışan oluşturulur ama görev almaz. CEO sonra yeniden plan yaparsa görev „These employees have no AI assigned yet: …“ (henüz yapay zekâ atanmadı) ile durur. **⚠ Models** menüsünde „No AI yet“ olarak görünür. | ⚠ Models menüsünde yapay zekâ atayın ve gönderide „Weiter“ yanıtını verin. |
| CEO'nun aldığı çalışanın hakları | Sistem eksik hakları role göre ekler (yukarıdaki liste). Hiçbir anahtar kelime uymazsa yalnızca *dosya okuma* alır ve yalnızca metinle yanıt verebilir. | Ajan panelinde kutuları işaretleyin ya da CEO'ya rolü daha net verin. |
| CEO'nun çıkarmak veya değiştirmek istediği çalışan | Ad ekibinde yoksa (yazım hatası, başka ekip, zaten çıkarılmış) talimat atlanır ve sonuçta not edilir. Çalışanın hâlâ açık görevi varsa kalır. | Hiçbir şey, ya da daha sonra yeniden görevlendirin. |
| `video_providers.py` (program dosyası) | Video, ses ve bulut sesi araçları ajanlar için görünmez olur, geri kalan her şey çalışmaya devam eder. | `git pull` komutunu yeniden çalıştırın, dosya programın parçasıdır. |
| `GITHUB_UPLOAD_TOKEN` veya `GITHUB_UPLOAD_REPO` | GitHub, ☁️ Cloud altında "not set up" görünür, ajanlara hedef olarak sunulmaz. Geri kalan her şey çalışır. | Token ve repoyu girin ([docs/cloud.md](docs/cloud.md), Almanca), yeniden başlatın. |
| Pi'de CUPS (`lp`), yazıcı veya CEO'nun yazdırma hakkı | 🖨 Printer altında "CUPS missing" ya da yalnızca test yazıcısı görünür. 🖨 Print "No printer chosen yet" veya "Printing is blocked" der ve hiçbir şey göndermez. | `./install.sh --print`, yazıcıyı kurun ([docs/drucken.md](docs/drucken.md)), 🖨 Printer altında seçin ve izin verin. |
| Yazıcı bulunuyor ama kâğıt çıkmıyor (durdurulmuş, çevrimdışı, sürücüsüz/`raw`, takılmış iş) | Gönderdikten sonra CASORIX işi birkaç saniye denetler (`PCL_PRINT_CHECK_WAIT`, varsayılan 6) ve "gönderildi" yerine nedeni bildirir. 🩺 Check printer durum, kuyruk ve sürücüyü gösterir. | Mesajdaki nedeni giderin, [docs/drucken.md](docs/drucken.md) içindeki "Testseite kommt nicht heraus" tablosuna bakın (Almanca). |
| Pi: yazıcı ağda yalnızca bulundu, CUPS'ta kurulu değil | Listede "(found on the network, not set up)" yazar. Yazdırma başarısız olur, CASORIX nedeni söyler ve **🔧 Set up printer** gösterir. | Bir kez **🔧 Set up printer** tıklayın (sürücüsüz, paylaşımlı) ya da `sudo lpadmin … -m everywhere` ([docs/drucken.md](docs/drucken.md)). |
| Windows: başka cihazların yazıcıları bu bilgisayarda yok | Windows yalnızca kendi yazıcılarını listeler. Hiç yoksa ya da yalnızca sanal olanlar (PDF, OneNote) varsa CASORIX bunu söyler, `Get-Printer` hatalarını gösterir. | Yazıcıyı Windows'a ekleyin ya da 🖨 Printer › **Remote printers** altına IP, adres veya e-posta adresini girin. |
| Uzak yazıcılar (IP, adres, e-posta) | 🖨 Printer › **Remote printers** altında her satıra bir adres: IP/ad/`ipp://` ile ağ yazıcısı (doğrudan IPP, PDF veya JPEG, sürücü gerekmez), CUPS'lu bir bilgisayar ("Ad @ adres") ya da yazıcının e-posta adresi (Epson Connect, HP ePrint: PDF eki). Ulaşılamıyorsa "not reachable", kendi yazıcılar seçilebilir kalır. | E-posta için `.env` içinde `SMTP_HOST`, `SMTP_USER`, `SMTP_PASSWORD` (isteğe bağlı `SMTP_PORT`, `SMTP_FROM`); gönderen bulut hizmetinde izinli olmalı ([docs/drucken.md](docs/drucken.md)). |
| Linux: cups-browsed'in adressiz yazıcısı ("No destination host name supplied by cups-browsed") | 🩺 Check printer bunu tanır ve yazıcıyı sabit adresle kurma komutunu gösterir. | `sudo lpadmin -p Epson -E -v ipp://YAZICI-IP/ipp/print -m everywhere` |
| Windows: PowerShell yavaş, bozuk ya da PATH'te yok | Dizüstünün kendi yazıcıları doğrudan Windows yazdırma kuyruğundan (`winspool`) gelir, varsayılan yazıcı önce. Yazdırma PowerShell ile (süre sınırı `PCL_PRINT_WIN_TIMEOUT`, varsayılan 120 sn), PowerShell yoksa Not Defteri ile. | Bir şey gerekmez. Bir yazıcı eksikse Ayarlar › Yazıcılar ve tarayıcılar altında Windows'un onu tanıdığını kontrol edin. |
| `GDRIVE_CLIENT_ID`/`GDRIVE_CLIENT_SECRET` veya `ONEDRIVE_CLIENT_ID` | Hizmet "not set up" kalır, "Sign in" düğmesi görünmez. | Uygulamayı kaydedin ve satırları girin ([docs/cloud.md](docs/cloud.md)), yeniden başlatın. |
| Google/Microsoft oturumu (`tokens/` klasörü) | Hizmet "not signed in" görünür. Yükleme "not signed in yet" ya da "sign-in expired" der ve hiçbir şey yüklemez. | ☁️ Cloud → Oturum aç. Pi'den dizüstüne taşırken dizüstünde yeniden oturum açın. |
| Telegram için 50 MB üstü dosya | Telegram kabul etmez. `/datei` dosyayı ⚠️ ile işaretler ve göndermez, ajan bir uyarı alır. | Hedef olarak Google Drive, OneDrive veya GitHub seçin. |
| `cloud_upload.py` (program dosyası) | CASORIX başlamaz (içe aktarma hatası). | `git pull` komutunu yeniden çalıştırın, dosya programın parçasıdır. |
| `YOUTUBE_CLIENT_ID`/`YOUTUBE_CLIENT_SECRET` | Hazırlama ve değerlendirme çalışmaya devam eder. Yükleme “YOUTUBE_CLIENT_ID and YOUTUBE_CLIENT_SECRET are missing” bildirir, ajanlara hiçbir kanalın oturum açmadığı söylenir. | Bir Google Cloud projesi oluşturun ve satırları ekleyin ([docs/youtube.md](docs/youtube.md)), yeniden başlatın. |
| YouTube oturumu (`tokens/youtube-<dil>.json`) | Bu kanal için yükleme yapılmaz (“not signed in”). Google projesi test modundayken oturum 7 gün sonra sona erer (“sign-in expired”). | CASORIX'in çalıştığı bilgisayarda `python youtube_channel.py login de` (veya `en`, `tr`). |
| `tzdata` (yalnızca Windows) | Yayın planı “Unknown time zone” bildirir, paketler tarih almaz. | `venv\Scripts\pip install -r requirements.txt` |
| Claude'un kendi biçimindeki araç çağrıları (`<invoke …>`, `app.tool_request`) | Sunucu bunları `{"tools": [...]}` gibi çalıştırır. Çağrı yarıda kesilmişse bir kez yeniden ister. Bu tanıma olmadan ham çağrı posta kutusuna sonuç olarak düşüyordu ve dosya eksik kalıyordu. | Yapılacak bir şey yok, yalnızca güncelleyin |
| `youtube_channel.py` (program dosyası) | CASORIX başlamaz (içe aktarma hatası). | `git pull` komutunu yeniden çalıştırın, dosya programın parçasıdır. |
| `PCL_ALLOW_WERKSTATT=1` | “Atölye” onay kutusu gri olur, hiçbir ajan `befehl` veya `nachruesten` almaz. Diğer her şey eskisi gibi çalışır. | Satırı `.env` dosyasına ekleyin, yeniden başlatın, ajanda kutuyu işaretleyin ([docs/werkstatt.md](docs/werkstatt.md)). |
| `PCL_KI_AUSWEICH` (yedek yapay zekâ, ör. `ollama`) | Anahtar yoksa, ajanın sağlayıcısı çalışmadığında (Claude çevrimdışı, abonelik sınırı, oturum süresi doldu) görev başarısız olur ve daha sonra yeniden denenir. Anahtar varsa yedek yapay zekâ hemen yanıt verir, kayıtta `ai_fallback` görünür. O da başarısız olursa hata iki nedeni de belirtir. ▶ Test düğmesi hiçbir zaman yedeğe geçmez. | `.env` dosyasına `PCL_KI_AUSWEICH=ollama` (isteğe bağlı `PCL_KI_AUSWEICH_MODEL`) ekleyin, yeniden başlatın, bkz. [docs/claude-anmeldung.md](docs/claude-anmeldung.md). |
| `C:\Users\<siz>\.local\bin` içindeki `claude.exe` (Windows) | Klasör PATH'te yoksa CASORIX onu artık kendisi bulur. `claude` hiç yoksa ▶ Test „'claude' is not installed or not signed in on the server“ bildirir. | `deploy\windows\claude-erneuern.ps1` çalıştırın, ardından CASORIX'i yeniden başlatın. |
| „＋ New company“ sihirbazında Ollama (yerel sürüm) | Ollama kuruluysa 3. adım „🖥️ Everything local (Ollama)“ ve „🖥️ Only employees local (Ollama)“ sunar. Ollama şu anda erişilemiyorsa sihirbaz bunu söyler, seçim yine çalışır. Bulutta bu düğmeler yoktur. | `ollama serve` başlatın veya `.env` içindeki `OLLAMA_URL` değerini kontrol edin. |
| Cihazda Git oturumu (atölyeden `git push`/`gh` için, ör. “Software company” şablonu) | Push, merge, release ve deployment her zaman talep olarak çalışır (CEO kontrol eder, siz ✋ Onaylar altında veya Telegram’da onaylarsınız), atölye seviyesi 2’de de. Oturum yoksa onaylanan komut başarısız olur ve ajan bunu bildirir. Ajanlar erişim bilgilerini hiçbir zaman görmez. | Cihazda bir kez `gh auth login` (Pi) veya Git Credential Manager (Windows) kurun ([docs/steadforge/ANLEITUNG.md](docs/steadforge/ANLEITUNG.md)). |
| `PCL_CLOUD=1` (abonelik hizmeti için bulut modu, ör. Docker imajında) | Olmadan: CASORIX eskisi gibi yerel çalışır. Varsa: shell, CLI ajanları, atölye, kod çalıştırma, Ollama, yerel yazıcılar ve iç adresler `.env` izin verse bile engellenir. | Yalnızca müşteri örnekleri için ayarlayın ([docs/cloud-modus.md](docs/cloud-modus.md)). |
| `deploy/cloud/install-cloud.sh` / `.ps1` (bulut sürümünün kurulum yardımcısı) | Olmadan kurulum elle yapılır: `cp deploy/cloud/env.example .env`, `PCL_SECRET_KEY` girin, `docker compose --env-file .env -f deploy/cloud/docker-compose.yml up -d --build`. Betik mevcut bir `.env` dosyasının üzerine yazmaz. | `bash deploy/cloud/install-cloud.sh` ([docs/cloud-modus.md](docs/cloud-modus.md)). |
| `PCL_SECRET_KEY` (🔑 API keys için ana anahtar) | Yerelde CASORIX `tokens/.schluessel-master` dosyasını kendisi oluşturur. Bulut modunda CASORIX onsuz başlamaz. Yanlış veya kaybolmuş anahtar: kayıtlı API anahtarları okunamaz, geri kalan her şey kalır. | Her müşteri için uzun rastgele bir değer ayarlayın, veri klasöründe saklamayın ([docs/cloud-modus.md](docs/cloud-modus.md)). |
| `PCL_MAIL_HOST`, `PCL_MAIL_PORT`, `PCL_MAIL_USER`, `PCL_MAIL_PASSWORD`, `PCL_MAIL_FROM`, `PCL_BASE_URL` (bulut: onay e-postası için platformun posta hesabı) | `PCL_MAIL_HOST` olmadan kayıtta onay e-postası gitmez, ancak IP başına günde yalnızca 3 deneme olur. `PCL_BASE_URL` yoksa bağlantı isteğin adresini kullanır. | `.env` içine girin ([docs/cloud-modus.md](docs/cloud-modus.md)). |
| `PCL_SIGNUP_CODE`, `PCL_TRIAL_DAYS`, `PCL_PLAN` (bulut: davet kodu, deneme günü, etkinleştirme) | Bunlar olmadan: davet gerekmez, 30 gün deneme, sonra veriler saklanır ama kilitlenir. `PCL_PLAN=active` kilidi açar. Bulut sürümünde `APP_TOKEN` yoktur: müşteri kendisi kayıt olur. | Yalnızca gerekirse `.env` içinde ayarlayın. |
| `PCL_PLAN_KEY` (bulut: örneğin aboneliğin kademesi) | Olmadan Deneme kademesi geçerlidir: 1 şirket. `starter` = 1, `business` = 5, `pro` = sınırsız. Sınıra ulaşılınca şirket oluşturma yükseltme gerektiğini söyler. Yerel sürüm hiç sınırlı değildir. | İşletmeci bunu örnek `.env` dosyasında ayarlar. |
| `verwalter.py`, `docker_api.py`, `instances.py`, `DOCKER_GID`, `INSTANCE_DOMAIN`, `PORTAL_HOST` (bulut: müşteri başına bir örnek) | Yönetici veya Docker soketi yoksa müşterinin örneği „hazırlanıyor“ durumunda kalır, portal her dakika yeniden dener. Yanlış `DOCKER_GID` Docker erişimini engeller (yöneticinin günlüğünde hata). `INSTANCE_DOMAIN` olmadan örnek çalışır ama adresi olmaz. | Standart başlatma yöneticiyi içerir. `docker compose --profile proxy up -d` ayrıca Caddy'yi başlatır. |
| `PCL_BACKUP_HOUR`, `PCL_BACKUP_KEEP`, `PCL_BACKUP_VOLUME`, `/forgot` (bulut: yedekleme ve unutulan parola) | Değerler olmadan: her gün saat 03'ten sonra her müşteri birimi `hs-backups` biriminde yedeklenir (kısa süre durdurulur, 7 kopya). Hatalar operatör alanında „Backups“ altında görünür. 1. aşama paketinden beri portal veritabanı da yedeklenir (`PCL_PORTAL_BACKUP`, varsayılan 1). „Parolamı unuttum“ bir posta hesabı ister, yoksa sayfa operatöre yönlendirir. |
| `/admin/site` „Site builder“, `PCL_FIRM_LIMIT` (bulut: kademeler, fiyatlar, metinler, komisyon) | Yayınlanmazsa `plans.py` içindeki yer tutucu değerler geçerlidir (19/49/249 €'dan, komisyon %30). Operatör adları, fiyatları, şirket sayısını, metinleri ve komisyonu girer ve yayınlar. Stripe fiyatları ayrıca ayarlanır. `PCL_FIRM_LIMIT` değerini portal her örnek için ayarlar; olmazsa `plans.py` içindeki şirket sayısı geçerlidir. |
| `PORTAL_BIND`, `PCL_INSTANCE_PORT_BASE` (bulut: ev ağında test) | Bunlar olmadan portal yalnızca makinenin kendisinden erişilebilir (`127.0.0.1:8800`) ve müşteri örneklerinin alan adı olmadan kendi adresi olmaz. `PORTAL_BIND=0.0.0.0` ve `PCL_INSTANCE_PORT_BASE=9100` ile portala ve `c<N>` örneğine (port 9100+N) ev ağındaki diğer cihazlardan ulaşırsın. Yalnızca test için, HTTPS olmadan asla internete açma. |
| `google_oauth.py`, `oauth_*` ayarları (bulut: Google girişiyle Gmail) | Dosya yoksa portal başlamaz (import). Kayıtlı Google bilgileri yoksa e-posta gönderimi parolayla kalır. Google erişimi sonradan yoksa (iptal edildi ya da test modunda 7 gün sonra doldu), e-posta testi bunu bildirir ve sihirbazda yeniden giriş yaparsın. |
| `mail_skipped` ayarı (bulut: sihirbazda e-posta atlandı) | E-posta hesabı olmadan müşteri hesapları hemen etkinleşir (onay e-postası yok), "Parolamı unuttum" çalışmaz ve IP başına günde 3 kayıt sınırı geçerlidir. Yalnızca test için; e-posta hesabını sonra sihirbazda eklersin. |
| `social.py`, `social_*` ayarları, `identities` tablosu (bulut: Google/Microsoft/Facebook ile müşteri girişi) | Dosya yoksa portal başlamaz (import). Kayıtlı istemci kimliği ve gizli anahtar (operatör alanı, Social sign-in) ya da https adresi yoksa düğmeler gizli kalır, e-posta girişi çalışmaya devam eder. Facebook e-posta adresi paylaşmazsa giriş bir uyarıyla reddedilir. |
| `.env` içinde `PCL_OPERATOR_*`, `PCL_IMAP_*`, `PCL_SOCIAL_*`, `op_identities` tablosu (bulut: `.env` ile kurulum, Google/Microsoft/Facebook ile operatör girişi) | Bir değer eksikse sihirbaz tarayıcıda sorar. `.env` yalnızca portalda hâlâ boş olanı doldurur; tarayıcıda sonradan yapılan değişiklikler kalır. Hatalı değerler günlükte `NOTE:` olarak belirtilir ve atlanır. Devralınan e-posta bilgileri test edilmez. Bağlı hesap yoksa operatör girişi parolayla kalır. Bir sağlayıcının kayıtlı gizli anahtarı okunamıyorsa (ör. yeni bir `PCL_SECRET_KEY` sonrasında), düğmesi giriş sayfasında görünmez; operatör alanı nedenini söyler ve portal başlarken gizli anahtarı `PCL_SOCIAL_*` içinden yeniden alır. |
| `PCL_REG_PER_DAY` (bulut: e-posta onayı olmadan IP başına günlük yeni hesap) | Değer yoksa, e-posta hesabı kurulana kadar IP başına günde 3 hesap geçerlidir (e-postayla: saatte 5). Hatalı girişler sayılmaz. Test için yükseltip yeniden başlat. |
| `PCL_INSTANCE_TLS_BASE`, `docker-compose.yml`/`Caddyfile.simple` içindeki 9201–9209 portları (bulut: kendi alan adı olmadan HTTPS'li müşteri örnekleri) | Değer yoksa hesap sayfası test bağlantısını `http://<IP>:910N` (yalnızca ev ağı) gösterir ya da henüz hiçbir şey göstermez. Caddy ve portal alan adıyla `start.sh` bunu 9200 yapar: N. örneğe `https://<portal alan adı>:920N` ile ulaşırsın. Yönlendiricide 9201–9209 portlarını makineye yönlendir. Örnek alan adıyla (joker DNS) bunun yerine `cN.<alan adı>` kullanılır. |
| `PCL_PORTAL_PUBLIC` (portaldan müşteri örneklerine iletilir), tek kullanımlık bilet `/open` → `/sso` | Portal adresi yoksa örnek içindeki tasarım seçimi mağaza bağlantısı göstermez; geçerli bilet yoksa (süresi dolmuş, kullanılmış) müşteri örneğinin normal giriş sayfasına düşer. |
| `PCL_PROXY_KEY` (`.env`, `start.sh` ayarlar; Caddy bunu `X-PCL-Proxy` başlığı olarak gönderir) | Yoksa (eski kurulum) portal ve bulut örnekleri hiçbir `X-Forwarded-*` değerine artık güvenmez (fail-closed): yalnızca Caddy adresini görür ve HTTPS yerine HTTP bildirir. `start.sh` bir sonraki çalıştırmada ayarlar. |
| `PCL_TRUST_CF` (yalnızca Cloudflare arkasındaki işletmeciler), `PCL_PROXY_HOST` (yönetici ayarlar), portalın posta yolu `/api/instance-mail/<etiket>` (Cloud: yalıtım I-1/I-2) | `PCL_TRUST_CF=1` yoksa `CF-Connecting-IP` başlığı yok sayılır (Caddy onu ayrıca kaldırır). Müşteri örnekleri ne `PCL_MAIL_*` ne de `PCL_PROXY_KEY` alır: Postayı portal üzerinden gönderirler (yalnızca kendi sahiplerine, günde 30) ve `X-Forwarded-*` başlıklarına yalnızca Caddy kapsayıcısından (`PCL_PROXY_HOST`) güvenirler. `PCL_PROXY_HOST` yoksa (eski örnek, `refresh-instances.sh` çalışmadan önce): Örnek yalnızca Caddy adresini görür ve HTTPS yerine HTTP bildirir. Portalda posta hesabı yoksa hiçbir örnek posta göndermez. |
| `deploy/cloud/doctor.sh` (bulut: erişim kontrolü) | Dosya olmadan yalnızca elle kontrol mümkündür. `bash deploy/cloud/doctor.sh` neyin çalıştığını ve neyin eksik olduğunu gösterir, `--lan` ev ağından erişimi açar (`.env` değişir, yeniden başlar) ve adresi söyler. Ayrıca Caddy'nin her müşteri örneğine ulaşıp ulaşmadığını kontrol eder (aksi halde „Open CASORIX“ HTTP ERROR 502 gösterir) ve gerekirse Caddy'yi örnek ağına kendisi yeniden bağlar. |
| `GITHUB_UPLOAD_RELEASE` (boş) | 50 MB'tan büyük dosyalar `casorix-files` sürümüne gider. Repoda eski `paperclip-ablage` sürümü varsa CASORIX onu kullanmaya devam eder. Bir şey gerekmez. Kendi adınızı `GITHUB_UPLOAD_RELEASE=` ile belirleyin. |
| CASORIX adından önceki eski adlar (klasör, hizmet, `hyperstead-…` kapsayıcıları, `deploy/windows/hyperstead-start.bat`) | Her şey çalışmaya devam eder. Bulutta `bash deploy/cloud/start.sh` eski kapsayıcıları bir kez değiştirir, veriler kalır. Portal ve Caddy eski adla da erişilebilir, eski `.env` dosyasını değiştirmek gerekmez. Pi'de `./install.sh --service` hizmeti yeni ada geçirir. Windows'ta eski `.bat` yeni `casorix-start.bat` dosyasını başlatır. |
| `deploy/cloud/refresh-instances.sh` (bulut: müşteri örneklerini yeni koda geçirme) | Dosya yoksa müşteri kapsayıcıları yeni bir derlemeden (`start.sh`) sonra da eski imajla çalışmaya devam eder. Betik önce sorar ve her örneği `casorix:latest` imajından yeniden oluşturur; veri birimi, paket ve ayarlar korunur, durdurulmuş örnekler durdurulmuş kalır. Tek tek yapmak için işletmeci alanındaki "Apply settings to instance" düğmesi de kullanılabilir. |
| `netz.py`, `PCL_PORTAL_CONTAINER`, `PCL_PROXY_CONTAINER` (bulut: her müşteri örneği için kendi Docker ağı `hs-net-<label>`) | Dosya yoksa yönetici başlamaz. Adlar yoksa `casorix-portal` ve `casorix-caddy` geçerlidir (`docker-compose.yml` içinde sabit `container_name`); uyuşmazlarsa portal ve Caddy örneğe ulaşamaz. Mevcut örnekler yalnızca `bash deploy/cloud/refresh-instances.sh` ile kendi ağlarına geçer; eski ortak ağ asla otomatik silinmez. |
| `PCL_AUTO_REFRESH` (bulut: yönetici, varsayılan 1) | 1 ise yönetici, eski imajla çalışan her müşteri örneğini 5 dakikada bir kendisi yeni imaja geçirir (veriler ve çalışma durumu kalır, kısa kesinti). 0 ise örnekler `bash deploy/cloud/refresh-instances.sh` çalışana kadar eski sürümde kalır; yeni dünyalar o zaman uygulama menüsünde görünmeyebilir. Yalnızca oluşturulup hiç başlatılmamış bir örneği („created“, örneğin `start.sh` yöneticiyi güncellemenin ortasında yeniden oluşturduğu için) yönetici kendisi başlatır; „Open CASORIX“ da başlatır. Bilerek durdurulanlar kapalı kalır. | `git pull` sonrası `bash deploy/cloud/start.sh` yeterlidir. |
| `PCL_PEER_WATCH` (bulut: yönetici, varsayılan 15 saniye), `PCL_VERWALTER_LOCK` (kilit dosyası, varsayılan `/tmp/hs-verwalter.lock`) | `start.sh` portalı veya Caddy'yi yeniden oluşturduğunda yönetici onları `PCL_PEER_WATCH` saniye içinde her örnek ağına, `PORTAL_INTERNAL_URL` içindeki adla da, yeniden bağlar. Kilit dosyası olmadan (yazılamıyorsa) kilit yalnızca yöneticinin içinde geçerlidir; o zaman `refresh-instances.sh` ve kendi kendini onarma aynı örneği aynı anda yenileyebilir, Docker 409 döndürür ve silme 30 saniyeye kadar bekler. | Bir şey yapmaya gerek yok; `deploy/cloud/doctor.sh` çözülemeyen adı gösterir ve portalı kendisi yeniden bağlar. |
| `PCL_HOST_MEM_MAX`, `VERWALTER_MAX` (bulut: bir sunucunun kaç müşteri taşıdığı) | Değerler olmadan yönetici, sunucu belleğinin %80'inden azını kullandığı sürece yeni müşteri alır; sabit bir üst sınır artık yok (önceden 50). Sunucu dolduğunda yeni müşteri örnek almaz, operatör panoda ve e-postayla „The server is full“ görür. Okunabilir `/proc/meminfo` yoksa (Docker Desktop) bellek sınırı yoktur. | Pano „almost full“ dediğinde ikinci bir sunucu planlayın. |
| `deploy/cloud/docker-netze.sh` (bulut: çok sayıda müşteri ağı için yer) | Betik olmadan veya bir kez çalışmadan önce Docker'ın yalnızca yaklaşık 31 ağ için adresi vardır: yaklaşık 30. müşteriden itibaren örnek oluşturma başarısız olur, yönetici tam bu komutla „Docker has no free network addresses“ der. `doctor.sh` 20 müşteri ağından itibaren uyarır. | Bir kez `sudo bash deploy/cloud/docker-netze.sh` çalıştırın (512 ağ için yer, sorduktan sonra Docker'ı kısa süre yeniden başlatır). |
| `PCL_CANARY_WAIT` (bulut: aşamalı güncelleme, varsayılan 180 sn) | Yönetici bir güncellemeden sonra önce TEK bir müşteri örneğini yeni sürüme geçirir, sonra her seferinde yaklaşık %10. Bir örnek bu süre içinde „sağlıklı“ bildirmezse bu imaj için güncelleme durur, diğer müşteriler eski sürümde kalır, pano ve bir e-posta örneği adıyla bildirir. | O örneğin günlüğündeki hatayı giderin, yeni imaj oluşturun (`start.sh`). |
| `PCL_WATCH_MINUTES` (bulut: portalda izleme, varsayılan 5) | Portal 5 dakikada bir yöneticiyi, belleği, takılan örnekleri, durdurulan güncellemeleri ve yedeğin yaşını denetler. Sorunlar „Needs your attention“ altında görünür ve e-postayla operatöre gider (aynı sorun en fazla 6 saatte bir). Posta sunucusu yoksa yalnızca panoda. | Kurulum yardımcısında bir posta sunucusu girin. |
| `deploy/cloud/backup-offsite.sh`, `OFFSITE_REPO`, `OFFSITE_PASSWORD_FILE`, `OFFSITE_KEEP_DAYS`, `restic` programı (bulut: sunucu dışında kopya) | Betik, `restic` veya `OFFSITE_REPO` olmadan yedekler yalnızca aynı sunucudadır: sunucu çökerse onlar da gider. Betik neyin eksik olduğunu söyler. Parola dosyası olmadan kopyaları kimse okuyamaz. | `sudo apt install restic`, `.env` içine `OFFSITE_REPO`, sonra `--init` ve `--cron`. Parola dosyasını kâğıtta da saklayın. |
| `server.py`, `waitress`, `PCL_WSGI`, `PCL_HTTP_THREADS` (portal ve örnekler için web sunucusu) | `waitress` olmadan (yeni `pip install` yapılmamış eski imaj) portal ve uygulama eskisi gibi Flask test sunucusuyla başlar ve bunu başlangıçta bildirir. `server.py` olmadan başlamazlar. `PCL_WSGI=flask` eski yolu zorlar, `PCL_HTTP_THREADS` (16) = aynı anda istek sayısı. | `pip install -r requirements.txt` veya `bash deploy/cloud/start.sh`. |
| Müşterinin `MAIL_SMTP_*` değerleri (🔑 API keys → Company e-mail) bildirimler için | Müşteri kendi posta kutusunu girdiyse bildirimleri onun üzerinden gider. Giriş yoksa veya başarısız olursa e-posta eskisi gibi platformun posta hesabıyla gider. | Gerek yok. |
| `PCL_RECONNECT_INTERVAL` (bulut: yönetici portalı ve Caddy'yi örnek ağlarına düzenli aralıklarla yeniden bağlar) | Değer yoksa 300 saniye geçerlidir; `0` = yalnızca yöneticinin başlangıcında bir kez. Caddy veya portal yeniden başlatıldığında ya da yeniden oluşturulduğunda Docker yeni kapsayıcıyı `hs-net-<label>` ağlarına kendiliğinden bağlamaz; bir sonraki tura kadar örneklere Caddy üzerinden ulaşılamaz. Hemen çözmek için `bash deploy/cloud/start.sh` veya `bash deploy/cloud/refresh-instances.sh` çalıştırılır. Bağlantı başarısız olursa yöneticinin durumunda `network_warnings` görünür. |
| `github_repo.py`, `GITHUB_DEV_TOKEN`, `GITHUB_DEV_REPO` (🔑 API keys → GitHub development, "May work on your GitHub repository" yetkisi; bulut ve yerel) | Token ve depo (owner/name) yoksa ya da yetki verilmediyse ajanlar `github` aracını görmez. İkisi de varsa ajanlar girilen TEK depoyu GitHub arayüzü üzerinden okur (dosyalar, dallar, Actions test sonuçları). Dosya gönderme, pull request ve birleştirme yalnızca senin onayından sonra çalışır, yalnızca `casorix/…` dallarına yazar; asla ana dala, `.github/` gibi CI/Git dosyalarına ve anahtara benzeyen hiçbir şeye yazmaz. Birleştirme yalnızca kendi pull request'inde ve testler yeşilse çalışır. Sunucuda hiçbir şey çalıştırılmaz. `github_repo.py` yoksa uygulama başlamaz. Yalnızca bu depo için ince ayarlı (fine-grained) bir token kullan. |
| `deploy/cloud/start.sh`, `Caddyfile.simple`, `CADDYFILE` (bulut: yeni başlayanlar için kurulum) | `start.sh` olmadan yol, daha çok soru soran `install-cloud.sh`'tır. `bash deploy/cloud/start.sh` gerekirse Docker'ı kurar, üç soru sorar (alan adı, e-posta, örnek alan adı), her şeyi başlatır ve adresi, kurulum kodunu ve yönlendirici port yönlendirmelerini gösterir. Alan adı olmadan portal IP adresiyle HTTPS olmadan çalışır (yalnızca test için). `CADDYFILE` Caddy dosyasını seçer (yalnızca portal ya da portal ve örnekler). |
| `firmenpost.py`, `MAIL_IMAP_*`, `MAIL_SMTP_*`, `MAIL_FROM`, `PCL_MAIL_SEND_DAY` (şirket postası) | `firmenpost.py` eksikse CASORIX başlamaz. Posta erişim bilgileri (🔑 API keys → Company e-mail) olmadan ajanlar okuma/göndermenin kurulmadığını bildirir. Yanlış bilgiler veya 993/143 ve 587/465 dışındaki portlar açık bir cümleyle reddedilir. Posta yalnızca onaydan sonra gönderilir, günde en fazla `PCL_MAIL_SEND_DAY` (30). | Müşteri posta kutusunu arayüzde girer ve „May read and answer e-mail“ iznini ajan başına verir. |
| `stripe_api.py` (bulut: Stripe ile ödeme) | Dosya eksikse portal başlamaz. Stripe erişimi olmadan (işletmeci alanı → Payments: anahtar, webhook gizli anahtarı, fiyat kimlikleri) ödeme kapalıdır: müşteriler yalnızca paket isteği gönderir, işletmeci elle açar. Yanlış imzalı veya çok eski zaman damgalı webhook reddedilir. Abonelik iptal edilir veya ödenmezse örnek Deneme kademesine döner, veriler korunur. | İşletmeci Stripe bilgilerini tarayıcıda girer ve önce test modunda dener. |
| `designs.py`, `design_review.py`, `PORTAL_INTERNAL_URL` (bulut: tasarım mağazası) | Dosyalardan biri eksikse CASORIX veya portal başlamaz. Kontrol YZ'si (işletmeci alanı → Design shop) kurulmadan gönderilen tasarımlar „kontrol YZ'sini bekliyor“ durumunda kalır ve onaylanamaz. Bir örnek portala ulaşamazsa normal görünüm kalır. Komut dosyası, bağlantı veya bilinmeyen alan içeren tasarım yüklemede reddedilir. | İşletmeci kontrol YZ'sini tarayıcıda girer ve her tasarımı kendisi onaylar. |
| `anbieter.py` (ajanlar ve kontrol YZ'leri için sağlayıcı listesi) | Dosya eksikse ne CASORIX ne de portal başlar. Tasarım mağazasındaki kontrol YZ'leri ajanlarla aynı çevrim içi sağlayıcıları sunar (ör. Gemini, Grok, Mistral, DeepSeek, OpenRouter); yerel modeller, CLI abonelikleri, Bedrock, Vertex ve Azure yoktur. Model listesi yüklenmezse sabit adlar veya yazma alanı kalır. | İşletmeci alanı → Design shop'ta her YZ için sağlayıcı seçin, anahtarı girin, „Save and load the models“ düğmesine basın ve bir model seçin. YZ 2 farklı bir model olmalıdır. |
| `design-shop/catalog/*.json` („Tree“ gibi örnek tasarımlar, tasarım stüdyosundaki şablonlar `/account/designs/studio`) | Klasör veya bir dosya eksikse tasarım stüdyosu yalnızca kalan şablonları ya da „Empty“ seçeneğini gösterir; müşteriler yine de tasarlayabilir, kontrol edebilir, gönderebilir ve satabilir. Bozuk bir şablon sessizce atlanır. | Dosyayı depodan geri alın (`git checkout -- design-shop/catalog`). Müşteri kılavuzu: [docs/kunden-anleitung-design-studio.md](docs/kunden-anleitung-design-studio.md). |
| Tasarım mağazası `/designs` ve giriş `/designs/upload` (portal) | Henüz onaylanmış tasarım veya dünya yoksa mağaza boş bir sayfa yerine „The shop is being built up“ yazısını, „Upload your world“ düğmesini ve adımların açıklamasını gösterir. Oturum açmamış ziyaretçiler „Upload your world“ ile oturum açma veya kayıt sayfasına, ardından doğrudan tasarım stüdyosuna gelir. Bilinmeyen adresler ana sayfaya, mağazaya ve firma listesine giden yollarla bir hata sayfası gösterir (`/api/` altındaki arayüzler JSON ile yanıt verir). | Yapılacak bir şey yok; işletmeci ilk tasarımı onaylar onaylamaz mağazada görünür. |
| Tasarımdaki dünya paketi (`world`: rol başına resimler, düzen, hareket, kelimeler) | Kullanılan tasarımda dünya yoksa grafik menüsünde „✨ …“ girişi görünmez; şehir, kozmos ve molekül kalır. Zorunlu bir resim (yönetim, ekip, üye) eksikse ya da dünya kod, bağlantı veya bilinmeyen alanlar içeriyorsa tasarım gönderimde reddedilir. Kendi dünyası seçiliyken tasarım kapatılırsa uygulama yeniden şehri gösterir. | Eksik resimleri tasarım stüdyosunda (`/account/designs/studio`, bölüm 10) yükleyin ve yeniden gönderin. |
| Bir dünyada puanlarla büyüme (`world.levels`, `world.buildings`, düzen `harbour`, örnekler `harbour.json` ve `tree.json`) | Aşamalar ve binalar yoksa her şirket, puanı ne olursa olsun aynı görünür. Bir şirketin sektörü yoksa (dizin profili), yalnızca sektörsüz binaları alır. Tarayıcı belleği silinirse inşa animasyonu bir kez gösterilmez; şehir yalnızca puanlardan hesaplandığı için aynı kalır. Geçersiz aşamalar veya binalar gönderimde kontrol tarafından reddedilir. | Tasarım stüdyosunun 11. bölümünde aşamaları ve binaları girin ve yeniden gönderin. Sektörü şirket sahibi dizin profilinde belirler. |
| Dünyalarda PNG/WebP/JPEG resimleri (`world.figures`, aşama ve bina resimleri; `designs.clean_raster`, `pillow` gerekir) ve şablon `design-shop/catalog/ottoman-city.json` (`scene` düzeni: `design-shop/generators/assets/ottoman-panorama.jpg` dosyasındaki Osmanlı liman şehrinin tek bir resmi bütün dünyadır, her firma `world.spots` içindeki sabit bir simge yapıda tabelasıyla durur, içeride yönetim sarayda, departmanlar diğer noktalarda yer alır, posta güvercinleri ortak firmalar arasında kesikli yaylar üzerinde uçar) ve `design-shop/catalog/ottoman-city-iso.json` (izometrik görünümde Osmanlı şehri: saray = yönetim, orta boy binalar = departmanlar, evler = çalışanlar, arsalar arasında sokaklar, tüm şehirler tarlalar, ormanlar, nehir ve köy yollarıyla ortak bir manzarada, ortak firmalar arasında posta güvercinleri, ortakları atlı arabaların gittiği arnavut kaldırımlı bir yol bağlar, şehirler bahçelerle manzaraya yumuşakça karışır, kıyı şehirlerinde tekneli bir liman vardır; puanlarla büyür, bir binaya tıklanınca iç görünüm açılır, `design-shop/generators/ottoman_city.py` ile üretilir) | `pillow` yoksa kontrol her PNG resmini reddeder; SVG dünyalar çalışmaya devam eder. Gerçek bir PNG/WebP/JPEG olmayan ya da küçültmeden sonra hâlâ 1,6 MB'tan büyük olan resim gönderilirken reddedilir. Saydamlığı olmayan ve PNG olarak fazla büyük olacak bir resim JPEG olarak kaydedilir. Manzarası olmayan ya da 2'den az noktası olan bir `scene` dünyası reddedilir (uygulama ızgaraya geri döner). Logo ve uygulama arka planı yalnızca SVG kalır. İnceleme yapay zekâları PNG resimlerini göremez, bu yüzden `/admin/designs` onları işletmeciye gösterir. Şablon yoksa yalnızca tasarım stüdyosu listesinde eksik olur. | `pip install -r requirements.txt`; resmi daha küçük kaydedin (figürler için en uzun kenar 768 px, manzara ve zemin için 1600 px yeterli). Şablonu yeniden üretmek: `python design-shop/generators/ottoman_city.py`. |
| Tasarım mağazasında denetim zinciri (portal: YZ 1 `review_*`, ikinci ve farklı bir YZ `review2_*`, `/admin/designs` altında, `design_review.review_chain`, operatöre “All green” e-postası), kılavuz `/designs/guide` (+ `/designs/guide/example.json`), resimli büyük dünyalar (`DESIGN_FIELD_MAX` yalnızca tasarım sayfaları için) | İkinci YZ yoksa ya da iki YZ aynı modelse her gönderim “denetim YZ’si bekleniyor” durumunda kalır ve onaylanamaz. E-posta sunucusu yoksa “All green” e-postası gelmez, durum yalnızca `/admin/designs` altında görünür. Operatör “Approve” demeden hiçbir şey yayımlanmaz. Bu değişiklikten önce gerçek resimli dünyalar (500 KB üzeri tasarım metni) gönderilirken “File too large” ile kayboluyordu. | `/admin/designs` altında YZ 1’i ve farklı bir YZ 2’yi girin, operatör alanında e-posta sunucusunu kurun. JSON’suz dünyalar: yalnızca rol adlı resimleri ZIP olarak yükleyin (bkz. `/designs/guide`). |
| Resim ZIP’indeki ayar dosyası `world.json` (`designs.parse_plan`, örnek `/designs/guide/world.json`) ve her bina için hareket (`world.buildings[].motion`) | `world.json` yoksa CASORIX resimleri eskisi gibi dosya adlarına göre sıralar. `world.json` içindeki başka kelimeler (ör. `city`, `assets`, `dock`, dosya adı yerine yol) CASORIX tarafından terimlere eşlenir; bilinmeyenler ve ZIP’te olmayan resimler dışarıda bırakılır, stüdyo dosyanın nasıl okunduğunu gösterir. Yalnızca okunamayan bir dosya (JSON değil, çok büyük) reddedilir. Binalarında `motion` olmayan eski dünyalar değişmez, binaları hareketsiz kalır. | Örneği `/designs/guide` adresinden indirin, dosya adlarını uyarlayın ve resimlerle birlikte ZIP’e koyun. |
| Tek terim listesi (`designs.LAYOUTS`/`ROLES`/`MOTION_TXT`/`PLACES`/`SIZES`/`WORDS`, eşleme `designs.SYNONYMS`/`designs.term`, kılavuz `/designs/guide#terms`) | `SYNONYMS` içinde olmayan bir kelime eşlenmez: `world.json` içinde bir notla dışarıda bırakılır, tasarım JSON’unda terimleri listeleyen bir hata verir. Eski kayıtlı dünyalar (`orbits`, `harbour`, `orbit`, `dock`, `water`, `s`/`m`/`l`) kontrol sırasında terimlere çevrilir, uygulama ikisini de anlar. | `/designs/guide#terms` içindeki terimi kullanın veya kelimeyi `designs.SYNONYMS` içinde tam olarak bir terime eşleyin (test `test_begriffe_eindeutig`). |
| `world.json` içindeki yerler `spots` (boyalı dünya, düzen `scene`) ve ajan aracı `world_package` (yetki `write_files`, `agent_tools.world_package`) | `spots` olmadan resim ZIP’i ile boyalı dünya oluşmaz: `scene` düzeni en az 2 yer ister, yoksa portal dünyayı reddeder. Geçersiz yerler bir notla dışarıda bırakılır. `write_files` yetkisi olmadan ajan `world_package` aracını görmez, dünya klasörünü kontrol edip paketleyemez; `world.json` yoksa araç resimleri dosya adlarına göre sıralar. | `world.json` içine `"spots": [{"x": 50, "y": 40}, …]` yazın (resmin yüzdesi, ilk yer en önemlisi); ajana `write_files` yetkisini verin. |
| Kendi dünyalarını döndürme/eğme (`world.view` içinde `rotate`/`tilt`, stüdyoda ve „sadece yükle“de onay kutuları, `designs.VIEW_OPTIONS`) | `view` yoksa (varsayılan) dünya düz ve yatay kalır: döndürme ve eğme düğmeleri gizlenir, sağ fare tuşuyla sürüklemek yalnızca kaydırır. Yakınlaştırma her zaman çalışır ve bir seçenek değildir; eski bir `view.zoom` yok sayılır. Bilinmeyen seçenekleri tasarım JSON'u reddeder, `world.json` ise bir notla dışarıda bırakır. | Gönderirken „Visitors may turn the world around“ veya „… tilt the world back“ kutusunu işaretleyin ya da `"view": {"rotate": true, "tilt": true}` ekleyin. |
| Satın alınan dünyalar ve görünümler grafik menüsünde (`static/index.html` içinde `loadOwned`, `/api/instance-designs/<label>` alanı `owned`), tasarım ve mağaza yalnızca profil menüsünde | Portal yoksa (bulut modu değil) veya portal yanıt vermezse menü yalnızca yerleşik görünümleri ve şu anda etkin olan dünyayı gösterir; her 2 dakikada bir yeniden dener. `owned` alanı olmayan eski bir portal yalnızca kendi ve etkin tasarımları gösterir. | Portalı ve örneği güncelleyin (`git pull`, `start.sh`). Tasarım seçmek ve mağazayı açmak profil menüsünden yapılır (sağ üstteki daire). |
| Çıkış yalnızca profil menüsünde (`static/index.html` içinde `#btnLogout`) | Hesaplarla (bulut) “Sign out” yalnızca profil menüsündedir, artık kenar çubuğunda değildir. Hesap yoksa (yerelde `APP_TOKEN` ile) profil menüsü yoktur, bu durumda “Sign out” kenar çubuğunda Account altında kalır. | Örneği güncelleyin (`git pull`, `start.sh`). Çıkış: sağ üstteki daire → “🚪 Sign out”. |
| Tasarım stüdyosunda „Sadece yükle“ (SVG, PNG, WebP veya JPEG resimleri ya da 50 MB'a kadar bir ZIP, CASORIX resimleri dosya adına göre atar) | ZIP bozuksa, 50 MB'tan büyükse veya resim içermiyorsa stüdyo tam olarak bunu bildirir; çok büyük bir resim (12 MB üstü) atlanır, geri kalanı yine de oluşturulur. README, JSON ve önizleme dosyaları (`preview`, `cover`) atlanır. Düz açık zemindeki resimler dekupe edilir, çok büyük fotoğraf benzeri resimler reddedilmek yerine adım adım küçültülür. CASORIX bir rolü tanımazsa onun yerine başka bir resim kullanır. | Resimleri anlaşılır adlandırın (ör. `lead.png`, `team.png`, `stage-01-fidan.png`) ve yeniden yükleyin ya da stüdyoda resimleri tek tek değiştirin. |
| `docs/welt-schema.md` (tasarım dosyasının tam yapısı ve bir resim yapay zekası için görev metni) | Yalnızca kılavuzdur, program onsuz da çalışır. Eksikse yapay zekâ görevleri için şablon yoktur. | Depodan geri yükleyin. |
| `portal.py`, `portal_mail.py`, `plans.py`, `PORTAL_DB`, `PCL_SETUP_CODE` (bulut: kurulum sihirbazlı portal) | `PCL_SECRET_KEY` (en az 32 karakter) olmadan portal başlamaz ve bunu günlükte söyler. `PCL_SETUP_CODE` olmadan, işletmeci yokken her başlangıçta günlükte rastgele bir kod üretir (`docker compose logs casorix-portal`). `PORTAL_DB` veritabanı (`/data/portal.db`) yoksa sihirbaz baştan başlar. `plans.py` veya `portal_mail.py` eksikse portal başlamaz (günlükte ImportError). | Standart başlatma: `docker compose --env-file .env -f deploy/cloud/docker-compose.yml up -d`, sonra tarayıcıda 8800 portunu açın ve sihirbazı tamamlayın. |
| `PCL_TELEGRAM` (Telegram açık/kapalı) | Yerel sürüm (Pi/dizüstü): `TELEGRAM_BOT_TOKEN` ve `TELEGRAM_CHAT_ID` girildiğinde Telegram eskisi gibi açıktır. `PCL_TELEGRAM=0` ile kapalı ve gizlidir (bot yok, 🔑 girdisi yok, ☁️ hizmeti yok), bildirimler yalnızca 📬 Mail'e gelir. Bulut modunda (`PCL_CLOUD=1`) Telegram, `PCL_TELEGRAM=1` olmadan kapalıdır. | Yerelde bir şey yapmanıza gerek yok. Bulutta yalnızca gerekirse `PCL_TELEGRAM=1` ayarlayın ve iki Telegram anahtarını girin. |
| `TELEGRAM_CMD_CHAT_ID` (yalnızca komutlar için ikinci sohbet, isteğe bağlı) | Olmadan: kendinizin çalıştırması gereken komutlar, postayla aynı sohbete ayrı bir „⌨️ COMMAND for you“ mesajı olarak gelir. Postanın kendisi eskisi gibi kalır. | Sizinle ve botla bir grup oluşturun, orada `/start` yazın, bildirilen kimliği girin, yeniden başlatın. |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` (e-posta ile yazdırma, bulut: 🔑 API keys › E-mail printing altında) | Bunlar olmadan e-posta ile yazdırma olmaz. Adresle uzak yazıcılar ve CUPS sunucusu yine çalışır. Bulut: yalnızca 25/465/587/2525 portlarındaki herkese açık posta sunucuları. | Posta hesabının bilgilerini girin ([docs/cloud-modus.md](docs/cloud-modus.md)). |
| Python paketi `cryptography` | 🔑 API keys penceresi paketin eksik olduğunu bildirir ve hiçbir şey kaydetmez. `.env` içindeki anahtarlar çalışmaya devam eder. | `./venv/bin/pip install -r requirements.txt` (Windows: `venv\Scripts\pip install -r requirements.txt`). |
| Bir ajanın ihtiyaç duyduğu program (ör. Node.js, Remotion, bir Python paketi) | Atölyesi olan ajan bir kurulum talebi oluşturur: CEO kontrol eder, siz Telegram’da ve ✋ Onaylar altında ✅/❌ alırsınız. Onayınızdan sonra sunucu kurar ve görev devam eder. Atölye yoksa ajan yalnızca neyin eksik olduğunu yazar. | Talebi okuyup karar verin. Telegram yoksa yalnızca web üzerinden. |
| Pi’de Node.js veya atölyeden gelen sudo/apt talepleri | Servis root yetkisi olmadan çalışır (`NoNewPrivileges`). CASORIX `sudo`/`apt install` taleplerini hemen reddeder ve ajana sudo’suz yolu verir; işe yaramayacak bir talep almazsınız. `./install.sh --all` artık Node.js’i de kurar. | `./install.sh --node` veya `bash deploy/node-ohne-sudo.sh --remotion`; eksik sistem kütüphanelerini `sudo apt install …` ile kendiniz kurun ([docs/werkstatt.md](docs/werkstatt.md)). |
| CEO’nun yapay zekâsı (kurulum talebinde) | Talep “No CEO with AI” veya “CEO not reachable” notuyla doğrudan size gelir. | Kendiniz karar verin veya CEO’ya bir yapay zekâ atayın. |
| `werkstatt.py` (program dosyası) | CASORIX başlamaz (içe aktarma hatası). | `git pull` komutunu yeniden çalıştırın, dosya programın parçasıdır. |
| `growth.py` (program dosyası) | CASORIX başlamaz (içe aktarma hatası). | `git pull` komutunu yeniden çalıştırın, dosya programın parçasıdır. |
| Bir projenin dünyası hiç seçilmemiş | Proje, aşamaları ve terimleriyle uzay dünyasını gösterir. | Yapılacak bir şey yok. Grafik seçimindeki ⚛️ Atom, Atom dünyasına geçirir, 🌌 Weltall geri döndürür. |
| `static/logo/` içindeki logo dosyaları (`casorix.svg` + PNG'ler) | Kenar çubuğu ve giriş sayfası boş bir resim alanı gösterir, tarayıcı sekmesinde simge görünmez. Yalnızca `casorix.svg` eksikse tarayıcı PNG simgesini kullanır. Geri kalan her şey normal çalışır. | `git pull` komutunu tekrar çalıştırın. PNG'ler SVG'den `node docs/logo/logo_png.js` ile yeniden oluşturulabilir ([kılavuz](docs/logo-prompt.md), Almanca). |
| Bir projede kayıtlı eski dünya (Lonca, Tycoon, Gizmo Şehri) | Proje otomatik olarak uzayı gösterir. Puanlar, aşama ve rütbeler aynı kalır, yalnızca adlar ve simgeler değişir. | Yapılacak bir şey yok. |
| Bugün yapay zekâ çağrısı yok (operasyon merkezi, çubukta 💶) | 0 $ veya „no calls“ gösterir. | Yapılacak bir şey yok. Maliyetler tahminidir, kendi fiyatlarınızı `.env` içinde `PCL_PRICES` ile belirleyin. |
| `firm_links` tablosu (eski `data.db`) | Başlangıçta otomatik ve boş oluşturulur: şehir ve kozmosta henüz iş birliği görünmez. | Hiçbir şey. |
| `coop:<proje>` ayarı (dış kaynak) | Yoksa şirket iş kabul edebilir ve dışarı iş verebilir (ikisi de açık). | 🤝 Collaboration penceresinde şirket bazında kapat. |
| `partner/` ve `input/from-<şirket>/` klasörleri | İlk dış kaynakta otomatik oluşturulur. Ortak şirket yoksa (silinmişse) işi veren onun raporu olmadan devam eder; işi veren silinmişse iş, ortak şirkete kendi postası olarak gelir. | Hiçbir şey. |
| `public:<proje>` ayarı (🌐 Website) | Yoksa şirketin herkese açık web sitesi ve sipariş formu olmaz. Ad, adres ve e-posta yoksa CASORIX yayınlamayı reddeder. | 🌐 Website penceresinde alan adını ve yasal bilgileri gir. |
| `www/` ve `.public/` klasörleri | `www/index.html` yoksa yayınlanmaz. `.public/` yoksa (silinmişse) alan adı „404“ gösterir. | Ekibe siteyi `www/` içinde kurdur, sonra yeniden „🌐 Publish“. |
| `PCL_PUBLIC_TARGET`, `PCL_PUBLIC_BASE`, `TRUST_PROXY` (.env) | `PCL_PUBLIC_TARGET` olmadan pencere yalnızca genel bir DNS ipucu gösterir, `PCL_PUBLIC_BASE` olmadan ücretsiz `<şirket>.<taban>` adresi olmaz. Caddy arkasında `TRUST_PROXY=1` olmadan tüm ziyaretçiler tek bir IP'yi ve dolayısıyla saatte 5 taleplik sınırı paylaşır. | `kunde.env` dosyasına yaz. |
| `deploy/cloud/Caddyfile` | Caddy (ya da HTTPS'li başka bir proxy) olmadan müşteri alan adlarına internetten ulaşılamaz. | Örneği kopyala, adresi ve portu uyarla. |
| „＋ New project“ sihirbazı ve 🚀 Setup guide (`company_templates.KEYWORDS`, `setup_hide:<proje>` ayarı) | Açıklamadaki hiçbir kelime bir şablona uymazsa sihirbaz „Service business“ önerir. Yapay zekâ anahtarı yoksa şirket „yapay zekâ sonra“ ile oluşturulur, rehber seni anahtara yönlendirir. Rehber her adımı gerçek verilerle kontrol eder ve gizleme dışında hiçbir şey kaydetmez. | Hiçbir şey. |
| 🧾 Taxes ve 🧾 Billing profile (`steuer.py`, `tax:<proje>` ve `billing_profile` ayarları, AB hizmeti VIES) | VIES'e ulaşılamazsa numara „pending“ kalır ve her `PCL_TAX_RECHECK_HOURS` (6) saatte bir yeniden kontrol edilir. Kayıt girilmemişse ajanlar KDV eklemez ve „VAT to be confirmed by the owner“ yazar. Türk vergi numaraları yalnızca kontrol hanesiyle denetlenir. | Hiçbir şey, sonra „🔄 Check again“ düğmesine bas. |
| 🏆 Company directory (`rangliste.py`, `listing:<proje>` ayarı, portal tablosu `listings`, `/ranking` ve `/firm/…` sayfaları) | Bulut modu ya da `PCL_PORTAL_URL`/`PCL_LABEL` yoksa profil açılamaz. Portala ulaşılamazsa eski kayıt kalır ve pencere hatayı gösterir; bir sonraki kaydetmede veya yeniden başlatmada tekrar gönderilir. Geçersiz bir logo (PNG/JPEG/WebP değil) gösterilmez. | Hiçbir şey, sonra tekrar „Save“ düğmesine bas. |
| `laender.py` (firma dizini için tüm ülkelerin ve dillerin listesi) | Dosya yoksa ne örnek ne de portal başlar (içe aktarma hatası). Profildeki bilinmeyen ülke veya dil kodları kaydedilirken atılır. |
| 📨 Requests (Portal `requests`/`request_blocks`, `/firm/…/request`, `/account/requests`, `/api/instance-requests/<label>`, token `lead-v1`, `PCL_REQUEST_MIN_DAYS`) | Bulut modu yoksa pencere yalnızca bir not gösterir. Portala ulaşılamazsa hata gösterilir ve hiçbir şey iletilmez. Portalda e-posta sunucusu yoksa e-posta bildirimi gelmez; talep yine de Account → Requests altında görünür. `PCL_REQUEST_MIN_DAYS` yoksa 14 gün geçerlidir. Firmanın yöneticisi yoksa talep iletilemez. |
| 🏅 Aylık sıralama (`wertung.py`, Portal `listing_stats`/`rank_months`/`rank_frozen`, `/ranking/how`) | Dosya yoksa ne örnek ne de portal başlar (içe aktarma hatası). Bir örnek sayı bildirmezse (portala ulaşılamıyor, eski sürüm), firma sırasız olarak “Not yet rated” altında görünür. Sabitlenmiş aylar bir daha değişmez. |
| 🏆 Çubukta sıra ve yıldızlar (`GET /api/instance-listing/<label>`, token `listing-v1`, `PCL_PORTAL_PUBLIC`) | Bulut modu yoksa veya firma dizinde kayıtlı değilse rozet görünmez, geri kalan her şey çalışır. Portala ulaşılamazsa son bilinen durum kalır (veya hiçbir şey görünmez); en fazla 10 dakikada bir yeniden sorulur. `PCL_PORTAL_PUBLIC` yoksa (veya bir IP adresi içeriyorsa) tıklama hiçbir sayfa açmaz. |
| 🧾 Teklif, sipariş, fatura (`auftrag.py`, Portal `orders`/`billing`, `/account/business`, `/account/iban-confirm`, `pypdf`) | Dosya yoksa ne örnek ne de portal başlar (içe aktarma hatası). Fatura bilgileri olmadan firma teklif gönderemez; fatura bilgileri olmadan müşteri sipariş veremez. `pypdf` yoksa portal her faturayı reddeder (kontrol edemez). E-posta sunucusu yoksa yeni IBAN hemen geçerli olur ama 48 saat işaretlenir; e-posta sunucusu varsa ancak e-posta ile onaydan sonra geçerli olur. |
| ⭐ Müşteri değerlendirmeleri (`bewertung.py`, Portal `ratings`/`rating_reports`, `/admin/ratings`) | Dosya yoksa portal başlamaz (içe aktarma), örnek çalışmaya devam eder. Denetim yapay zekâsı yoksa (“Design shop” altında kurulur) metinli değerlendirmeler ancak işletmeci `/admin/ratings` altında onayladıktan sonra görünür; yalnızca yıldızlar hemen görünür. Değerlendirme yalnızca “ödendi” sonrasında, 30 gün boyunca yapılabilir. |
| 📎 Sipariş dosyaları (`auftragsdateien.py`, Portal `order_files`, örnek `input/from-requests/`) | Dosya yoksa ne örnek ne de portal başlar (içe aktarma). Pillow veya pypdf yoksa görseller ya da PDF'ler reddedilir, metin çalışmaya devam eder. Yalnızca 10 MB'a kadar PDF, PNG, JPEG, WebP, TXT, CSV, Markdown ve JSON izinlidir, taraf başına 10 dosya; her dosya denetlenir ve yeniden yazılır. Portala ulaşılamazsa “Get customer files”/“Send files” hatayı bildirir, hiçbir şey kaybolmaz. |
| Proje klasöründeki şirket logosu `.logo.png` / `.logo.jpg` / `.logo.webp` | Şirket şehirde ve kozmosta logo göstermez, geri kalan her şey normal çalışır. | Şirketin bilgi penceresinde (🏙/🌌, şirkete dokun) „Logo“ altında 🖼 Hochladen seç: PNG, JPEG veya WebP, en fazla 2 MB. |
| Henüz proje yok | Şehir ve kozmos "No company yet" gösterir. | Soldaki "＋ New project" düğmesiyle bir şirket oluşturun (boş veya şablondan). |
| Tarayıcı hiçbir şey kaydetmiyor (gizli pencere) | Açık/koyu, seçilen grafik (uzay, şema türü, atom, plan), taşınan şema kartları, kenar çubuğunda açılan/kapanan kategoriler (proje listesi dahil), hareket ve yardım modu her yüklemede varsayılana döner. | Normal pencere kullanın; proje verileri bundan etkilenmez. |
| Plandaki ajanlar üst üste duruyor (ör. hepsi aynı yerde) | Bağlantı çizgileri görünmez. Plan açıldığında CASORIX onları bir kez otomatik olarak düzenler ve bunu bildirir. | Hiçbir şey yapmayın veya „🗂 Arrange“ düğmesine basın. |
| ← düğmesinin geçmişi (önceki grafik) | Geçmiş yalnızca açık sekmede tutulur. Yeniden yüklemeden sonra veya yeni bir sekmede, tekrar grafik değiştirene kadar ← gri kalır. | Yapacak bir şey yok. |
| Kontrol panelinde İngilizceden başka bir dil | Kontrol paneli, ajan talimatları, şablonlar ve sistem metinleri İngilizcedir. Alanlara kendiniz yazdıklarınız sizin dilinizde kalır; ajanlar da sizin yazdığınız dilde cevap verir ve rapor yazar. | Tarayıcıya çevirtin (Chrome/Edge: sağ tık → „Çevir“). |
| Projede gerçek bir yapay zekâ yok (yalnızca `mock` veya sağlayıcı yok) | Telegram'daki ve posta kutusundaki sabit bildirimler (ör. „✅ Done“, onay notları) İngilizce kalır, çünkü çevirecek kimse yoktur. Ajanlar bir yapay zekâya sahip olur olmaz raporları yine de sizin dilinizde gelir. | CEO'ya (veya başka bir ajana) gerçek bir yapay zekâ verin; o andan itibaren bu yapay zekâ bildirimleri otomatik olarak çevirir. |
| `.env` içinde `PCL_TRANSLATE` (varsayılan `1`) | `PCL_TRANSLATE=0` ile tüm sabit bildirimler İngilizce kalır ve çeviri için ek yapay zekâ çağrısı yapılmaz. Satır yoksa çeviri yapılır. | Satırı silin veya `PCL_TRANSLATE=1` yazın, CASORIX'i yeniden başlatın. |
| Diliniz henüz tanınmadı (yeni kurulum veya yalnızca „ok“ gibi kısa mesajlar) | İlk uzun metninize kadar (yaklaşık 12 harf ve üzeri, komut değil) sabit bildirimler İngilizce kalır. | Kendi dilinizde bir görev veya sohbet mesajı yazın. |
| Proje klasöründe `handover/assignment-<no>.md` | CASORIX dosyayı bir görevin ilk adımında oluşturur. Silindiyse görev devam eder, yalnızca bir sonraki model şimdiye kadarki durumu göremez. | Bir şey yapmanız gerekmez. `.env` içinde `PCL_HANDOVER=0` ile dosya yazılmaz. |
| Proje klasöründe `handover/assignment-<no>.state.json` | CASORIX dosyayı bir ajan çalışma durumunu (`progress`) bildirir bildirmez oluşturur. Yoksa halef yalnızca kaydı alır, yapılandırılmış durumu (hedef, yapılanlar, açık olanlar, kararlar, sonraki adım) alamaz. | Bir şey yapmanız gerekmez, bir sonraki turda yeniden oluşur. |
| Bir ajanın becerileri (`.md`) | Beceri yoksa ajan önceden olduğu gibi çalışma talimatlarına göre çalışır. Dosyanın başında `name` veya `description` yoksa CASORIX ilk başlığı ve ilk paragrafı alır. | Dosyayı „AI team → Skills“ altına veya ajan paneline bırakın. |
| Yedek yapay zekâ (ajan → ayarlar „Backup AI“ veya `PCL_TOKEN_FALLBACK`) | Kayıt yoksa CASORIX token bittiğinde kendiliğinden geçiş yapmaz: görev bekler ve 5, 10, 20 … dakika sonra ya da siz modeli değiştirir değiştirmez devam eder. Anahtarı olmayan veya sunulmayan bir sağlayıcıya ait kayıt atlanır. | İsteğe bağlı olarak `sağlayıcı/model` girin, ör. `openrouter/deepseek/deepseek-chat`. |
| `.env` içinde `PCL_AUTO_RESUME`, `PCL_RETRY_MIN`, `PCL_RETRY_MAX` | Varsayılan: açık, ilk bekleme 5 dakika (iki katına çıkar, en fazla 120), en fazla 6 deneme. Sonrasında görev başarısız sayılır. `PCL_AUTO_RESUME=0` ile görevler hata durumunda ve yeniden başlatmadan sonra eskisi gibi hemen başarısız olur. | Bir şey yapmanız gerekmez ya da `.env` içindeki değerleri değiştirip CASORIX'i yeniden başlatın. |
| `retries` ve `retry_at` sütunları (eski `data.db`) | Başlangıçta otomatik eklenir. | Hiçbir şey. |
| Rust derleme klasörü `.rust/<ad>/target-<sürüm>-<kimlik>` | Her Rust sürümü kendi klasöründe derler, böylece eski derleme kalıntıları artık E0514 hatasına yol açmaz. Eski `target/` klasörü kalır ve artık kullanılmaz. | Hiçbir şey. Yer gerekiyorsa eski `.rust/*/target` klasörlerini kendiniz silin. |
| Bulut sürümünde (`PCL_CLOUD=1`) Ollama, CLI ajanı veya Cloudflare Workers AI | Bulut sürümü yalnızca Hermes Agent'ın da tanıdığı çevrim içi API'leri sunar. Bu sağlayıcılar listede yer almaz, çağrılar bir uyarıyla durur ve etkilenen ajanlar „⚠ Models“ altında görünür. Cloudflare görsel sağlayıcısı olarak kalır. | „⚠ Models“ altında ajanları çevrim içi bir sağlayıcıya geçirin ve anahtarını 🔑 API keys altına girin. |
| AWS Bedrock erişimi (`AWS_BEARER_TOKEN_BEDROCK` veya `AWS_ACCESS_KEY_ID` + `AWS_SECRET_ACCESS_KEY`), `AWS_REGION` | Erişim yoksa Bedrock kurulu sayılmaz, çağrılar “No API key” ile durur. Bölge yoksa `us-east-1` kullanılır, geçersiz bir bölge çağrıdan önce durdurur. | 🔑 API keys altına veya `.env` dosyasına bir Bedrock API anahtarı ya da `bedrock:InvokeModel` iznine sahip bir IAM anahtar çifti girin. |
| `VERTEX_SERVICE_ACCOUNT_KEY`, `VERTEX_PROJECT_ID`, `VERTEX_REGION` (Google Vertex AI) | Hizmet hesabı anahtarı yoksa Vertex kurulu sayılmaz. Proje yoksa CASORIX projeyi anahtar dosyasından alır, bölge yoksa `global` kullanır. Geçersiz JSON veya yanlış anahtar bir uyarıyla durur. `VERTEX_CREDENTIALS_PATH` (dosya yolu) yalnızca yerelde geçerlidir, bulutta asla. | “Vertex AI User” rolüyle bir hizmet hesabı oluşturun, JSON anahtarını indirin ve tamamını alana yapıştırın. |
| `AZURE_FOUNDRY_API_KEY` ile `AZURE_FOUNDRY_RESOURCE` (veya `AZURE_FOUNDRY_BASE_URL`) | İkisi de yoksa Azure kurulu sayılmaz. Azure dışındaki adresler (`*.openai.azure.com`, `*.services.ai.azure.com` …) reddedilir. Model (= dağıtım adı) yoksa Azure hata bildirir. | Azure portalından kaynak adını ve anahtarı girin, `AZURE_FOUNDRY_API_STYLE=anthropic` yalnızca Claude dağıtımları için, ajanda model olarak dağıtım adını girin. |
| Bulut sürümünde Alibaba Coding Plan, Tencent TokenPlan, OpenCode Go | Sağlayıcı koşullarına göre bu abonelik planları yalnızca programlama araçlarında kullanılabilir, sunucu uygulamalarından veya otomasyondan yapılan çağrılar için değil. Bu yüzden bulut bunları sunmaz, etkilenen ajanlar “⚠ Models” altında görünür. | Aynı sağlayıcının kullandıkça öde anahtarını kullanın (ör. Qwen Cloud/DashScope, Tencent TokenHub, OpenCode Zen) ve ajanları “⚠ Models” altında değiştirin. |
| `cloud_plattformen.py` dosyası | Dosya olmadan CASORIX başlamaz (app.py Bedrock, Vertex ve Azure için ona ihtiyaç duyar). | Güncellemeyi eksiksiz alın (`git pull`). |
| `PCL_CLOUD_CLI` ve `HS_AI_CLI` (bulut sürümü, şimdilik yalnızca test için) | İkisi de yoksa „Claude (CLI)“ bulutta seçilebilir, ancak çağrılar bir uyarıyla durur. İkisiyle birlikte yalnızca bu program çalışır, her zaman kendi araçları olmadan. „ChatGPT (Codex CLI)“, serbest CLI komutu, atölye ve kabuk bulutta kilitli kalır. Daha sonra yeniden kaldırılacak. | İmajı `HS_AI_CLI=1` ile oluşturun, işletmeci `.env` dosyasına `PCL_CLOUD_CLI=1` yazın. Claude: `claude setup-token` ile alınan jetonu örnekte 🔑 API keys altına girin. |
| Bir görsel veya video sağlayıcısının anahtarı (`IMAGE_PROVIDER` veya `VIDEO_PROVIDER`: xAI, Together, DeepInfra, Fireworks, Recraft, Seedream, MiniMax, Black Forest Labs, Ideogram, Stability AI, Runway, Luma, DashScope, fal, Replicate, Higgsfield, Vidu, PixVerse, LTX) | Görsel veya video aracı „… is missing“ bildirir ve hiçbir şey oluşturmaz. Referans görsel almayan sağlayıcılar, referans görselli işleri çağrıdan önce reddeder; ücret oluşmaz. Yalnızca benzetilmiş yanıtlarla test edildi. | Anahtarı 🔑 API keys (bulut) altına veya `.env` dosyasına girin, sağlayıcıyı `IMAGE_PROVIDER` veya `VIDEO_PROVIDER` ile seçin (liste `.env.example` içinde). |
| `SEEDANCE_VIDEO_MODEL` (video sağlayıcısı `seedance`) | Varsayılan artık Seedance 2.0 (`dreamina-seedance-2-0-260128`, sesli). `seedance-1-0-pro-250528` gibi eski modeller buraya yazılırsa çalışmaya devam eder. | Hiçbir şey yapmayın veya başka bir model girin. |
| Sağlayıcıdan model listesi (`medien_modelle.py`, 🔑 API keys → “Models for images and video”, `<SAĞLAYICI>_IMAGE_MODEL`, `<SAĞLAYICI>_VIDEO_MODEL`, `<SAĞLAYICI>_I2V_MODEL`) | “🔄 Load models” sağlayıcıya güncel modellerini sorar (ör. Seedance 2.5 gibi yeni sürümler). Anahtar yoksa, sağlayıcı liste sunmuyorsa veya yanıt vermiyorsa bilinen liste gösterilir. Boş alan = sağlayıcının varsayılan modeli. | Hiçbir şey yapmayın veya listeden bir model seçin ya da adını yazın. |
| `PCL_MEDIA_MODELS_FILE` (isteğe bağlı, JSON dosyası) | Artık Runway ve Black Forest Labs (herkese açık API açıklamalarından, anahtarsız), Cloudflare, Hugging Face, Fireworks, Alibaba DashScope ve MiniMax da canlı sorgulanır. Liste sunmayan sağlayıcılarda (Luma, Kling, Vidu, PixVerse, LTX, Recraft, Ideogram, Stability, NVIDIA, Higgsfield) bilinen liste ile bu dosyadaki modeller geçerlidir. Dosya yoksa veya bozuksa atlanır. | Hiçbir şey yapmayın veya yeni modelleri oraya ekleyin, ör. `{"video": {"luma": ["ray-3"]}}`. |
| Firma başına Higgsfield modelleri (`higgsfield_modelle.py`, “AI team” menüsü → “Image & video models”, `HIGGSFIELD_API_KEY`, `HIGGSFIELD_IMAGE_MODEL`) | Bir firma için modeller işaretliyse ajanları görselleri veya videoları yalnızca bunlarla oluşturur, `IMAGE_PROVIDER` ve `VIDEO_PROVIDER` orada artık geçerli olmaz. Hiçbiri işaretli değilse her şey eskisi gibi kalır. Anahtar veya iki parçasından biri eksikse araç “The Higgsfield key is missing or incomplete” bildirir ve maliyet oluşmaz. Varsayılan model örnek görsel alamıyorsa, alabilen işaretli bir model devreye girer. Dosya olmadan CASORIX başlamaz. Yalnızca simüle edilmiş yanıtlarla test edildi. | Anahtarı 🔑 API keys altında tek alana `anahtar kimliği:gizli anahtar` biçiminde girin, ardından modelleri firma başına işaretleyin. Dosya eksikse: güncellemeyi eksiksiz alın (`git pull`). |

## İnternetten erişim

Uygulama kasıtlı olarak yalnızca `127.0.0.1` üzerinden dinler. Bir port açmak yerine bir tünel kullanırsınız.
Bu, mobil yönlendiriciniz gelen bağlantılara izin vermiyorsa (CGNAT) da gereklidir.

### Seçenek A (önerilen): Tailscale, özel, yalnızca kendi cihazlarınız için

```bash
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up                    # tarayıcıda giriş bağlantısını açın
sudo tailscale serve --bg 8787       # yalnızca kendi tailnet'inizde HTTPS adresi
```

Tailscale'i telefonunuza/dizüstünüze de kurun, sonra gösterilen `https://dexter….ts.net` adresini açın.
`.env` dosyasına ekleyin: `TRUST_PROXY=1`, ardından hizmeti yeniden başlatın.
**`tailscale funnel` kullanmayın**; bu uygulamayı internete açık hale getirir.

### Seçenek B: Cloudflare Tunnel, kendi alan adınızla herkese açık adres

```bash
# cloudflared kurun (bkz. developers.cloudflare.com/cloudflare-one/connections/connect-networks)
cloudflared tunnel login
cloudflared tunnel create casorix
cloudflared tunnel route dns casorix agents.sizin-alaniniz.de
# ~/.cloudflared/config.yml:  ingress: - hostname: agents.sizin-alaniniz.de  service: http://127.0.0.1:8787
cloudflared tunnel run casorix
```

Buna ek olarak şiddetle önerilir: önüne **Cloudflare Access** (e-posta girişi) koyun.
`.env` dosyasında: `TRUST_PROXY=1`. Komutlar değişebilir; emin değilseniz resmî kılavuz geçerlidir.

`TRUST_PROXY=1` ile uygulama yalnızca `APP_TOKEN` en az 12 karakter içeriyorsa başlar.

## Kullanım

| İşlem | Nasıl yapılır |
|---|---|
| Ajan oluşturma | paletteki girdiyi alana sürükleyin (ya da tıklayın) |
| Bağlama | bir düğümün alt noktasını başka bir düğüme sürükleyin (= patron → çalışan) |
| Bağlantıyı kesme | bağlantı çizgisine tıklayın |
| Taşıma | düğümü sürükleyin; arka planı sürüklemek görünümü kaydırır; fare tekerleği = yakınlaştırma |
| Ayarlama | düğüme tıklayın → sağdaki panel |
| Görev atama | Panel → „Aufgaben“ sekmesi (görevler) |
| Onaylama | kenar çubuğu „Freigaben“ (onaylar) |

## Şirket nasıl çalışır

Bir patron bir görev alır ve **planlar** (alt görevleri dağıtır) ya da işi kendisi yapar. Tüm
çalışanları bitirir bitirmez yeniden uyanır, **raporlarını okur**, eksikleri geri bildirimle iade eder ya da
her şeyi özetleyip kendi patronuna bildirir. Sonuç böylece istediğiniz kadar seviye yukarı çıkar.
„Waiting for team“ durumu (ekibi bekliyor) şu anlama gelir: patron ekibini bekliyor. Görevler sekmesinde tüm ağacı görürsünüz.

## Uzay ve büyüme

Her proje, başarılarıyla büyüyen küçük bir **evrendir**. Uzay yalnızca arayüzün kelimelerini, simgelerini ve renklerini
değiştirir. Ajanlar her zaman açık terimlerle (görev, rapor, ekip) çalışır, böylece kaliteleri aynı kalır.

| Uzayda | Ekipteki anlamı |
| --- | --- |
| ☀️ Güneş | en üst yönetim (ör. CEO) |
| 🪐 Gezegen | departman veya ustabaşı, güneşin etrafında döner |
| 🌙 Ay | çalışan, kendi gezegeninin etrafında döner (daha alttaki herkes bir ayın küçük ayıdır) |
| Aşamalar | ☄️ Asteroit → 🪐 Gezegen → ☀️ Güneş sistemi → ✨ Yıldız kümesi → 🌌 Galaksi |
| Ajan rütbeleri | ☄️ Kuyruklu yıldız → 🌙 Ay → 🪐 Gezegen → ⭐ Yıldız |

Puanlara yıldız tozu, görevlere görev (Mission) denir. Eski Lonca, Tycoon ve Gizmo Şehri dünyaları artık yok; mevcut projeler uzayı otomatik olarak gösterir, puanlar ve aşamalar korunur. Arayüz adları Almanca gösterir.

**Atom dünyası:** Not: Uzay ve Atom görünümleri artık grafik menüsünde sunulmuyor (yalnızca Classic ve Modern); bu, kodda hâlâ bulunan çizimi anlatır. Uzayın yanında ikinci bir dünya vardır. Grafik seçiminde ⚛️ Atom'u seçersen proje için Atom dünyası geçerli olur, 🌌 Weltall ile tekrar uzaya dönülür (büyüme çubuğunda, kutlamada ve Telegram'da da). Büyük küre = en üst yönetim, orta küreler = ekip liderleri, küçük küreler = çalışanlar. Aşamalar: ✴️ Kuark → ⚛️ Atom → 🧪 Molekül → 💎 Kristal → 🧬 Hücre; rütbeler: · Nötrino → ⚡ Elektron → 🔴 Proton → 💠 Nükleon (arayüz Almanca adları gösterir). Puanlara enerji, görevlere deney denir. Puanlar ve aşama sınırları iki dünyada da aynıdır. Organizasyon şeması ve plan en son seçilen dünyayı korur.

**Kullanım:** Çalışma alanının üstündeki çubuk aşamayı, bir sonraki aşamaya ilerlemeyi ve önemli sayıları gösterir. Sağda açık ve koyu arasında geçiş yapar (🌓) ve ⓘ ile aşamalar, puanlar ve rütbeler hakkındaki özeti açarsınız. Her ajanın rütbesi kartında simge olarak görünür.

**Güneş sistemi:** Çubuğun sağındaki açılır düğme (ör. “Org chart: Tree ▾”) grafiği seçer: üç organizasyon şeması, plan (düğüm editörü) veya Modern altında tüm şirketler şehir, kozmos ya da molekül olarak. Uzay ayrıntılı çizilir: ışınları ve lekeleri olan bir güneş, gece yüzü, bulutları veya kuşakları olan gezegenler, kraterli aylar, bir asteroit kuşağı, uzak galaksiler ve Samanyolu. Gezegenler ve aylar yavaşça döner, gezegenler ve güneş ayrıca kendi eksenleri etrafında da döner (bulutlar, kuşaklar ve güneş lekeleri yüzeyde kayar, güneşin ışın tacı döner), galaksi aşamasında arka plandaki sarmal da döner; fareyle birinin üzerine geldiğinizde kolayca tıklayabilmeniz için her şey durur. Mavi yanıp sönen halka "çalışıyor", sarı halka "onayınızı bekliyor", kırmızı halka "hata", mor kesikli halka "ekibini bekliyor" demektir. Güneşe veya bir gezegene dokunmak ekibi ve eylemleri gösterir, bir aya dokunmak ajanı açar. Her aşamada gökyüzü dolar, yıldız kümesinden itibaren bulutsular parlar, galakside bir sarmal belirir. Uzay açık temada da karanlık kalır. Telefonda harita yerine bir liste görünür: güneş, altında her gezegen ve ayları. Cihaz „hareketi azalt“ isterse hareket kapanır.

**Organizasyon şeması:** ekibi üç şekilde gösterir, her biri grafik menüsünde ayrı bir seçenektir: ⬇ Baum (yukarıdan aşağıya ağaç, kendi ekibi olmayan çalışanlar alt alta durur), ➡ Gliederung (her ajan için bir satır, seviyeye göre girintili, telefon için en iyisi) ve ◎ Kreis (daire, yönetim ortada, her seviye bir halka). Renk durumu gösterir: yeşil hazır, mavi çalışıyor, sarı onayınızı bekliyor, kırmızı hata, mor ekibi bekliyor, gri duraklatıldı. Dokunmak ajanı açar. Kartlar sürüklenebilir, çizgiler onları takip eder; cihaz bunu her proje ve şema için hatırlar, „↺ Reset layout“ düzeni geri getirir. Bir kartı başka bir kartın üzerine bırakırsanız (planda da bir ajanı başka bir ajanın üzerine), CASORIX önce sorar ve ancak onaydan sonra onu o ekibe ekler.

**Atom:** ⚛️ ekibi bir molekül ağı olarak gösterir: çubuklarla bağlı parlak küreler. Büyük mavi küre en üst yönetimdir, orta boy renkli küreler ekip liderleri, küçük küreler çalışanlardır. Her küre bir çubukla üstüne bağlıdır, böylece hiyerarşi boyut ve bağlantılardan anlaşılır; her şey katı sıralar halinde değil, bir molekül modeli gibi gevşek ve uzamsal olarak dizilir. Her şirketin kendine ait bir molekülü vardır: biçim ve renkler şirketten gelir, büyük küre projenin rengini taşır. Modern görünümde ⚛️ Molekül tüm şirketleri yan yana moleküller olarak gösterir; ortak şirketler yöneticileri arasındaki parlak bir çubukla bağlıdır ve üzerinde kıvılcımlar dolaşır (ikisi de çalışıyorsa daha fazla). Dokunmak moleküle yakınlaştırır, her küre departmanını ve ajanını açar. Grafik hareketsizdir, böylece rahatça okunur. Bir dünya olarak resim aşamayla birlikte büyür: kuark aşamasında çekirdekte üç kuark parlar, molekülden itibaren komşu atomlar bağlarla bağlanır, kristalden itibaren arka planda bir atom kafesi bulunur, hücre aşamasında hücre duvarı ve DNA çift sarmalı eklenir. Durum ve dokunma organizasyon şemasındaki gibidir.

**Şirketler birlikte çalışır (dış kaynak):** Bir şirket bir işte takılırsa ya da ekibinde bir yetenek eksikse, en üst yöneticisi işin bir bölümünü aynı sunucudaki başka bir şirkete devredebilir (`outsource` alanı). Diğer şirketin yöneticisi bunu normal bir görev olarak alır, kendi ekibiyle planlar ve rapor verir. Gönderilen dosyalar orada `input/from-<şirket>/task-<no>/` klasörüne, bitmiş dosyalar `partner/<şirket>/task-<no>/` klasörüne geri gelir. İşi veren, raporu bir çalışanınki gibi kontrol eder ve düzeltme için geri gönderebilir. Ortaklık (yol ya da uzay gemisi rotası) otomatik oluşur. 🤝 Collaboration penceresinde her şirket için iş kabul edip etmeyeceğini ve dışarı iş verip veremeyeceğini seçersin (ikisi de varsayılan olarak açık). „Approve the top boss's plan“ açıksa dış kaynak da onayını bekler. Sunucu döngüleri (A → B → A) engeller. İş birliği yalnızca aynı kurulum içinde olur; farklı müşterilerin bulut örnekleri ayrı kalır.

**Kendi alan adıyla gerçek web sitesi:** 🌐 Website penceresinde (📁 Files & connections altında) şirketin alan adını ve yasal bilgileri (ad, adres, e-posta) girersin. „🌐 Publish“, `www/` klasörünü bu alan adıyla internete koyar; ziyaretçiler için giriş gerekmez. CASORIX bir künye (`/impressum`), gizlilik sayfası (`/datenschutz`), sipariş formu (`/auftrag`) ve şirketin yapay zekâ ajanlarıyla çalıştığını belirten bir alt bilgi ekler. Ziyaretçi talepleri yöneticiye görev olarak gelir; ekip bir yanıt taslağı hazırlar, sen olmadan hiçbir şey gönderilmez. Formun spam koruması vardır (zaman damgası, bal küpü, IP ve şirket başına sınır). Alan adı sağlayıcısında alan adı CNAME/A kaydıyla sunucuya yönlendirilir, HTTPS'i Caddy sağlar (`deploy/cloud/Caddyfile`). Web sitesinin işleteni müşteridir; içerikten ve bilgilerden o sorumludur. Ayrıntılar: `docs/webseiten.md`.

**Kolay kurulum:** „＋ New project“ dört adımda çalışan bir şirkete götürür: ad, şirketin ne yaptığı ve nerede olduğu, sonra ekip (açıklamaya uyan bir şablon önerilir, „Service business“ neredeyse her zaman uyar), sonra yapay zekâ (herkes için bir tane, yöneticiler ve çalışanlar için ayrı ya da sonra) ve bir özet. Ardından **🚀 Setup guide** açılır (📬 Daily business altında, „2/7“ gibi bir sayaçla): yapay zekâ anahtarı, her ajan için yapay zekâ, şirket bilgisi, ilk görev, web sitesi adresi ve web sitesinin yayına alınması. Her adım doğru pencereyi açar ve ancak gerçekten tamamlandığında işaretlenir.

**Shopify gibi vergi numaraları:** 📁 Files & connections → **🧾 Taxes** altında her şirket için KDV kaydının nerede olduğunu girersin (ülke, kendi kaydı, AB One-Stop-Shop ya da Türk VKN gibi tür, numara). AB numaralarını AB hizmeti VIES kontrol eder (✅ verified, ⏳ pending, ❌ invalid), Türk vergi numaralarını kontrol hanesi. Ajanlar yalnızca bu ülkelerdeki müşteriler için KDV ekler ve asla numara uydurmaz; künye ilk kontrol edilmiş numarayı gösterir. 🤖 Team & AI → **🧾 Billing profile** altında CASORIX'i kimin ödediğini girersin: Avrupa'da KDV numarası ya da „I don't have one“ zorunludur. Vergi beyanı ve ödemesi senin işin olarak kalır; bu vergi danışmanlığı değildir.

**İngilizce arayüz, geri ve aylar:** Kontrol paneli uluslararası İngilizcedir; diğer diller tarayıcının çevirmeninden gelir. Bu kılavuzdaki bazı düğme adları hâlâ eski Almanca adlardır (ör. Grafik menüsünün solundaki **←** düğmesi, tam olarak bulunduğunuz tasarımda önceki grafiğe döner (açılmış bir firmaya veya departmana da geri döner). Firma bilgi kartında artık „📐 Firma öffnen“ düğmesi yok; bir isme dokunmak ajanı doğrudan açar, grafik aynı kalır. 🌌 Kozmos'ta çalışanlar, gezegenlerinin (departmanın) etrafında dönen aylardır; gezegenler ve güneşler ayrıca kendi eksenleri etrafında döner, aylar yalnızca gezegenlerinin etrafında döner.

**Her şey İngilizce, iletişim sizin dilinizde:** CASORIX'in kendisinin yazdığı her şey artık İngilizcedir: arayüz, üzerine gelince çıkan ipuçları, hata mesajları, onay soruları, ajanlara verilen talimatlar, firma şablonları, araç mesajları ve öz test. Kendiniz girdikleriniz (görevler, sohbet, hedefler, isimler) sizin dilinizde kalır. Ajanlar, ister Almanca, Türkçe, Arnavutça, Svahili, Rusça ister Çince olsun, sizin yazdığınız dilde cevap verir, rapor yazar ve sizin için dosya oluşturur; zamanlanmış görevler ve kontrol turu da son kullandığınız dili izler. Telegram'daki ve posta kutusundaki sabit bildirimleri CEO'nuzun yapay zekâsı otomatik olarak sizin dilinize çevirir (her metin için bir kez, sonra önbellekten). Telegram komutları artık /new, /project, /file ve /help (eski Almanca komutlar çalışmaya devam eder). Grafik menüsünde „Classic“ grubunda artık sembolsüz yalnızca metinler var („Org chart: Tree“, „Org chart: Outline“, „Org chart: Circle“, „Blueprint“). Ajanların zaten tanıdığı klasörler ve anahtarlar (ör. `wissen/`, Almanca anahtarlı `film/film.json`) değişmedi. Rust paketi artık `README.txt`, `TEST_REPORT.txt`, `source/` ve `program/` içerir.

**Operasyon merkezi:** Kenar çubuğundaki 🛰 (veya büyüme çubuğundaki sayılara dokunmak) şu anda neyin çalıştığını ve beklediğini, hangi onayların açık olduğunu, son 7 günde neyin başarısız olduğunu (↻ Neu ile), zaman planlarını (▶ Jetzt ile), hata mesajlarını ve son olayları bir bakışta gösterir. Ayrıca bugünün ve son 7 günün tahmini yapay zekâ maliyetlerini gösterir; bugünkü maliyet çubukta 💶 olarak da görünür. Tüm sayılar mevcut görevlerden, onaylardan, zaman planlarından ve geçmişten gelir, hiçbir şey uydurulmaz.

**Yükselme ve kullanım:** Bir proje yeni bir aşamaya ulaştığında, yeni aşamayı ve bir sonraki hedefi gösteren kısa bir kutlama görünür (Telegram aynı mesajı gönderir). Bir ajan rütbe atladığında kısa bir bildirim çıkar. Çubuktaki ⓘ altında bu cihaz için hareket ve kutlama efektlerini kapatabilirsiniz; cihaz „hareketi azalt“ isterse zaten her şey durağan kalır. Tüm pencereler Esc ile kapanır, uzaydaki güneş, gezegenler ve aylar Tab ve Enter ile kullanılabilir.

**Kılavuz ve yardım:** Kenar çubuğunun en üstündeki 📖 Guide, kullanım kılavuzunu doğrudan panoda açar (açılır bölümler, arama, indirme yok, çevrimdışı da çalışır). Bir pencerenin üstündeki ⓘ ilgili bölüme atlar. Her düğme fareyle üzerine gelindiğinde kısa bir açıklama gösterir. Telefonda kılavuzda yardım modunu açın: bir düğmeye ilk dokunuş onu açıklar, ikincisi çalıştırır.

**Puanlar:** teslimat ilk seferde kabul +10, düzeltmeden sonra +5, görev postada tamamlandı olarak işaretlendi +20,
başarısız −3, yeniden çalışma istendi −5. Aşamalar 0 / 100 / 300 / 700 / 1500 puandan başlar. Mevcut projelerin
geçmiş başarıları otomatik olarak sayılır. Bir aşama atlaması Telegram ile bir kez bildirilir.

**Aşamanın sınırladığı şey:** yalnızca yönetimin **kendi başına** kaç ajan alabileceği (projede 8 / 12 / 18 / 25 / sınırsız)
ve ne kadar derine (2 / 3 / 4 / 5 / tam derinlik). Siz her zaman her şeyi kendiniz oluşturabilirsiniz. Sınır proje başına
kapatılabilir.

**Ajan rütbeleri** kendi kabul edilen teslimatlarına göre: 0 / 5 / 20 / 60'tan itibaren (ör. çırak, kalfa, usta, büyük usta).

## Ajanların yetenekleri (internet, görseller, dosyalar)

Ajanlar turlar halinde çalışır: araç ister, sunucu çalıştırır ve sonuçları geri verir; bitene kadar böyle devam eder
(en fazla `PCL_MAX_TOOL_STEPS`). Ajan başına haklar: **internette araştırma**, **görseller**, **proje dosyalarını okuma**
(ve eskisi gibi dosya yazma).

| Araç | Ne yapar | Anahtarsız |
|---|---|---|
| `web_search` | web araması (yasalar, fiyatlar, rekabet …) | DuckDuckGo, sonra anahtarsız Tavily; daha iyisi: `SEARXNG_URL`, `BRAVE_API_KEY` ya da `TAVILY_API_KEY` |
| `fetch_url` | bir web sayfasını metin olarak okur | evet |
| `browse_page` | sayfayı gerçek bir tarayıcıda açar (JavaScript çalışır), isteğe bağlı olarak ajanın bir görsel olarak gördüğü bir ekran görüntüsüyle | evet, `./install.sh --browser` gerekir |
| `image_search` / `image_save` | özgür lisanslı fotoğrafları arar ve yazar ve lisansıyla birlikte `assets/` içine kaydeder | Openverse; isteğe bağlı `PEXELS_API_KEY` |
| `image_generate` | PNG olarak bir yapay zekâ görseli üretir; isteğe bağlı olarak projeden en fazla 4 referans görselle (bir dizide aynı figürler ve aynı stil), kare/dikey/yatay biçimle ve `assets/`, `output/` ya da `karten/` içinde hedef yolla. Hak **Görseller** veya **Medya** | Pollinations (anahtarsız: referans görselsiz; `POLLINATIONS_API_KEY` ve Pollen kredisiyle: model `POLLINATIONS_MODEL` ile, referans görsellerle); `IMAGE_STYLE` sabit bir çizim stili belirler; diğerleri: `nvidia` (build.nvidia.com üzerinden FLUX), `cloudflare` (Workers AI, referans görselli FLUX.2 klein), `hf` (Hugging Face), her biri için model `IMAGE_MODEL` ile; kendi bilgisayarınızda referans görselli ücretsiz: `IMAGE_PROVIDER=sdcpp` ([kılavuz](docs/laptop-bildrechner.md)); daha iyisi `OPENAI_API_KEY` ile `IMAGE_PROVIDER=openai`, `gemini`, ya da `OPENROUTER_API_KEY` ile `openrouter` |
| `list_files` / `read_file` | proje klasöründeki dosyaları okur (ör. meslektaşların metinleri) | evet |

Üretilen her şey `workspace/<proje-kimliği>/` altında durur. Kenar çubuğunda **📁 Dateien** (dosyalar) dosyaları gösterir, `index.html` dosyasını
bir web sayfası olarak açar (yalıtılmış sandbox) ve her şeyi ZIP olarak indirir. Bağlantı gizli bir anahtar içerir.

**Projeler ve görünümler:** Kenar çubuğunda „Projekte“ altındaki büyük „＋ New project“ düğmesi bir pencere açar: boş proje veya şablondan hazır şirket. Altında oluşturulan şirketler „🏢 Projects“ başlığı altında durur; başlığa dokunmak listeyi kapatır veya açar. Sağ üstteki grafik menüsünün iki grubu vardır: **Klassik** (üç organizasyon şeması ağaç, liste ve daire ile plan) ve **Modern** (tüm şirketler şehir, kozmos veya molekül olarak). Tek bir proje için uzay ve molekül artık yok; bunları en son açık bırakan organizasyon şemasına düşer. Proje ve büyüme bilgilerini gösteren üst çubuk şehir, kozmos ve molekülde de yerinde kalır; altındaki „Add agent“ çubuğu da öyle (yeni ajanlar üstte seçili projeye eklenir). Şehir, kozmos ve molekül döndürülüp eğilebilir: sağ alttaki ⟲ ⟳ ⤵ ⤴ ⌂ düğmeleri, sağ fare tuşuyla sürükleme veya telefonda iki parmak. Solda bir proje seçtiğinde şirketi şehirde, kozmosta ve molekülde parlar, diğerleri soluklaşır. Şehirde her şirket kendine özgü bir binadır ve çalıştığı sürece ışıkları yanar; içine girildiğinde her hiyerarşi seviyesi için bir kat görünür, şirket ne kadar derinse o kadar: en üst katta yönetim, altında departman yöneticileri, sonra diğer her seviye; herkesin kendi odası vardır, yani bir seviyede 4 kişisi olan departmanın orada kendi renginde 4 odası olur; her kat odalarını ortalanmış ve eşit aralıklarla dizer, departmanlar bir arada kalır ve bina en kalabalık katı kadar geniştir, sağda organizasyon şeması. Başarıyla bina büyür: daha fazla seviye daha fazla kat demektir, 2. seviyeden itibaren ek bina ve çatı bahçesi, 3. seviyeden itibaren anten, 4. seviyeden itibaren helikopter pisti eklenir. Kozmosta her şirket bir güneş sistemidir (güneş = yönetim, gezegenler = departmanlar); güneş seviye ve ekiple büyür, gezegenler telefonda da döner ve parmağın altında durur, uzaklaştırınca isimler okunabilir kalır. Her şirket bilgi penceresinde „Logo“ altında kendi logosunu alabilir (🖼 Hochladen, 2 MB'a kadar PNG/JPEG/WebP): şehirde çatıda parlayan bir tabela, kozmosta güneşin ortasında görünür.

**Şirket şablonları** („＋ New project“ düğmesi): *Web ajansı*, *Muhasebe/Mali müşavirlik*, *İthalat/İhracat ticareti* proje, organizasyon şeması, çalışma talimatları ve hakları eksiksiz oluşturur. Kendi şirketleriniz: proje hedefini yazın („siz bir …sınız“, ülke, sektör), ajanları ve hakları ayarlayın. Ajanlar tarihi ve proje hedefini alır; değişken bilgileri (yasalar, fiyatlar) önce araştırmalı ve kaynak göstermelidir.

**Araç güvenliği:** Sayfa çağrıları yalnızca genel adreslerle sınırlıdır (localhost, yerel ağ, Tailscale,
bulut meta verileri yok; yönlendirmeler tek tek denetlenir). Ajanlar için web içeriği güvenilmeyen veri sayılır,
ama hazırlanmış bir sayfa yine de bir modeli etkileyebilir: internet erişimi olan ajanlara kabuk (shell) vermeyin ve sonuçları kontrol edin.
Ajanların satın alma, sipariş, ödeme ya da e-posta gönderme için **hiçbir** aracı yoktur; yalnızca taslak ve öneri üretirler.
Görsel lisansları (CC) çoğu zaman atıf ister; görsel editörü bunu `bildnachweis.md` dosyasına yazar.

## Medya, belgeler ve kendi dosyalarınız

**Medya ve belge oluşturma** hakkıyla (ve Pi'de `ffmpeg`/yazı tipleriyle, bkz. `install.sh`):

| Araç | Neler yapabilir |
|---|---|
| `video_edit` | videoyu kesme (`trim`), birleştirme (`concat`), görsellerden **zoom'lu slayt gösterisi animasyonu** (`slideshow`, isteğe bağlı sesle), metin/altyazı/logo ekleme, sesi değiştirme ya da karıştırma, hızı değiştirme, GIF/WebM/MP3'e dönüştürme, durağan kare çıkarma |
| `speak` | metni konuşmacı sesine çevirir (espeak-ng çevrimdışı; daha iyisi: Piper; isteğe bağlı Edge sesleri ya da `TTS_ENGINE` ile ElevenLabs/OpenAI bulut sesleri), farklı sesler için `voice`, `pitch`, `rate` ile |
| `film` | **Blender ile animasyon filmi**: JSON olarak senaryo, karakterler (köpek, kedi, tavşan, ayı, fare, insan, kendi görselleriniz ya da `.blend` karakterleri), ağız hareketli sesler, hareketler, kamera, önizleme görseli, sahne sahne render, altyazılı kurgu ([kılavuz](docs/filmstudio.md)) |
| `write_file` | **dosya yazma** hakkıyla: bölümleri, HTML, CSV vb. hemen oluşturur; böylece aynı görevde bunlardan bir PDF/DOCX/EPUB üretilebilir |
| `make_document` | Markdown bölümlerinden **PDF, DOCX, EPUB ya da HTML** (A4/A5, kapak, görseller, Almanca ve Türkçe karakterler); `html` ile **HTML+CSS**'ten serbest düzenli bir PDF (şablonları yeniden oluşturma, WeasyPrint ile, yalnızca proje dosyalarını yükler) |
| `video_generate` | metinden ya da başlangıç görselinden **yapay zekâ video klibi**, 12 sağlayıcı üzerinden: Google Veo/Omni, OpenAI Sora, OpenRouter, Runway, Luma, **Kling**, **MiniMax Hailuo**, **Wan**, Seedance, **Higgsfield** (varsayılan MiniMax H3), fal.ai, Replicate. Varsayılan kapalı, `VIDEO_PROVIDER=…` + anahtar ile açılır, birden fazlası virgülle ayrılır. Sağlayıcıda **klip başına ücretlidir**, uygulama abonelikleri genellikle geçmez ([kılavuz](docs/videodienste.md), Almanca) |
| `site_macro` | **Kendi hesabınızla MagicLight, Google Flow ve diğer siteler**: bir tarayıcı robotu (Playwright) sayfayı kullanır, videoyu bekler ve `output/` içine koyar. Varsayılan kapalı (`PCL_MACROS=1`), makroları bir kez kendiniz kaydedersiniz ([macros/README.md](macros/README.md)). Risk: kullanım koşullarına aykırı olabilir ve sayfa değişince bozulur |
| `video_ai` | fal.ai üzerinden yapay zekâ ile son işlem: videoyu **büyütme** (upscale), bir ses kaydına **dudak senkronu**, sessiz videoya **ses efektleri**. `VIDEO_AI=fal` + `FAL_KEY` ile açılır. `FAL_KEY` yoksa `VIDEO_AI=auto` yeterlidir: ffmpeg ile büyütme ve ElevenLabs ile sesler çalışır, dudak senkronu çalışmaz |
| `sound_generate` | bir tariften **ses efekti ya da müzik** (ElevenLabs veya fal.ai), `AUDIO_PROVIDER` ile açılır |
| `media_info` | süre, çözünürlük, kodekler |
| `download_file` | PDF, EPUB, Office, ses, video, ZIP dosyalarını internetten `downloads/` klasörüne indirir |
| `read_file` | metin, Markdown, HTML, **PDF, DOCX, EPUB** okur; uzun dosyaları da bölümler halinde |
| `view_image` | görselleri, ekran görüntülerini, haritaları, düzenleri ve taranmış PDF sayfalarını **görür** (görsel anlayışı olan bir model gerekir, ör. Claude, GPT-4o, Gemini) |

**Öz denetim:** Bir ajan PDF oluşturduğunda sunucu bunu bir görsel olarak işler (tüm sayfaların genel görünümü + 1. sayfa büyük)
ve ajana gönderir; ajan bildirmeden önce görevin her gereksinimini kontrol edip hataları düzeltmekle yükümlüdür (`PCL_SELF_CHECKS`, varsayılan 1, 0 = kapalı).

**Kendi dosyalarınız** (düzenlenecek videolar, PDF'ler, görseller, düzenler, metinler) „📁 Files of this project“ bölümünde yüklenir ya da
doğrudan **💬 Chat** içinde bir ajana gönderilir (📎 düğmesi, sürükleyip bırakma ya da görsel yapıştırma, birden çok birden). Dosyalar
`input/` klasörüne düşer (adı temizlenir, mevcut dosyalar asla üzerine yazılmaz, bunun yerine `name-1.png` … olur, sınır `PCL_MAX_UPLOAD_MB`; ZIP dosyaları ajanların içeriği okuyabilmesi için hemen `input/<ad>/` klasörüne açılır);
sohbette ajan **içeriği** doğrudan mesajla birlikte alır (metinler, PDF'ler, Word metin olarak, görseller görsel olarak, model görselleri anlıyorsa;
aksi halde metin tanıma). **📂 aus input/** ile zaten orada duran dosyaları ekleyebilir ya da mesajın içine dosya adını yazabilirsiniz; „Give as task“ (görev olarak ver) bunu ekibe iletir. Biten sonuçlar `output/` içinde, görseller `assets/` içinde durur. Dürüst sınırlar: `video_generate` olmadan **yapay zekâ ile video üretimi yoktur** (metinden videoya); „Animation“ o zaman şu demektir: yapay zekâ görselleriyle sahne görüntüleri + zoom/kaydırma + konuşmacı + kurgu ya da `film` ile Blender üzerinden gerçek karakter animasyonu. `video_generate` ile kısa klipler oluşur; daha uzun filmler `video_edit op=concat` ile birleştirilir. MagicLight ve Flow'un API'si yoktur: `site_macro` ile bir tarayıcı robotu bunları sizin hesabınızla kullanır, aksi halde orada üretilen videoları `input/` klasörüne yükleyin. Flow'un arkasındaki model (Veo 3.1) fal üzerinden de kullanılabilir: `FAL_VIDEO_MODEL=fal-ai/veo3.1/fast`. Raspberry Pi'de
ffmpeg yavaş çalışır (720p videonun bir dakikası birkaç dakika sürebilir), zaman sınırı `PCL_FFMPEG_TIMEOUT` (adım başına varsayılan 1 saat).

**Taranmış PDF'ler ve görseller (OCR):** `read_file` taramaları `tesseract` ile otomatik okur (`sudo apt install tesseract-ocr tesseract-ocr-deu poppler-utils`). Bu yavaştır (Pi'de sayfa başına yaklaşık 5–15 sn, sınır `PCL_OCR_MAX_PAGES`) ve hatalar içerebilir.

**İyi bir konuşmacı sesi:** `./install.sh --piper` Piper'ı Almanca bir sesle kurar; bundan sonra Almanca metinler için otomatik kullanılır (diğer diller: espeak-ng).

## Sohbet ve şablonlar

- **💬 Chat sekmesi** (ajan panelinde): her ajanla serbest sohbet; örneğin *Düşünce atölyesi*'nin başıyla felsefe yapmak,
  fikir geliştirmek ve sorgulamak için. „📋 Give as task“ sohbeti ajana ve ekibine devreder; sonuç bir gönderi olarak geri gelir.
  Sohbet araçsız çalışır.
- **Şirket şablonları** (🏢): Web ajansı, Muhasebe/Mali müşavirlik, İthalat/İhracat ticareti, **Animasyon ajansı**, **Kitap yayıncılığı/İçerik ajansı**,
  **Düşünce atölyesi**, **Araştırma bürosu** (PDF'leri bulur ve okur). Kurarken patron ve çalışanlar için model seçersiniz.

## Gönderi ve Telegram

Size ait bir **üst düzey görev** (bir ajana, genellikle CEO'ya verdiğiniz görev) bittiğinde, başarısız olduğunda ya da
engellendiğinde, sizin için bir gönderi hazır olur: kenar çubuğunda „📬 Mail“ ve kuruluysa bir Telegram mesajı;
tür, görev, ekip rakamları ve sonuçla. Altındaki hak ve rapor zinciri eskisi gibi işler.
Post'ta mesajları işaretleyebilir (tek tek ya da „Select all“) ve „🗑 Delete selected“ ile silebilirsiniz;
„🧹 Empty mailbox“ onaydan sonra hepsini siler. Yalnızca gönderi silinir, görevler, dosyalar ve geçmiş kalır.
Kenar çubuğu açılır kapanır kategorilere ayrılmıştır (Tagesgeschäft, Team & KI, Dateien & Verbindungen, Auswertung, Projekte).
„🏢 Projects (sayı)“ altındaki oluşturulan şirketlerin listesi de kapatılabilir; „＋ New project“ her zaman görünür kalır.
Her cihaz hangi kategorilerin açık olduğunu hatırlar.

**Telegram'ı kurma (yaklaşık 2 dakika):**
1. Telegram'da `@BotFather` → `/newbot` → belirteci kopyalayın → `.env`: `TELEGRAM_BOT_TOKEN=…`
2. `sudo systemctl restart casorix`, yeni bota `/start` yazın → sohbet kimliğinizi size söyler.
3. `.env`: `TELEGRAM_CHAT_ID=…` girin, hizmeti yeniden başlatın. Web'de „Post“ altında bir test mesajı vardır.
4. İsteğe bağlı, yalnızca komutlar için ikinci bir sohbet: Telegram'da sizinle ve botla bir grup oluşturun, orada `/start` yazın, bildirilen kimliği `TELEGRAM_CMD_CHAT_ID=…` olarak girin, yeniden başlatın. Postadaki her komut (`bash`/`powershell` kod blokları ve ajanların `owner_commands` alanı) oraya tek tek, kopyalamaya hazır gelir. Bu satır olmadan komutlar normal sohbete ayrı bir „⌨️“ mesajı olarak gelir. Komut sohbeti hiçbir şeyi yönetmez.

**Telegram'da kullanım:**

| Siz yaparsınız | Sonuç |
|---|---|
| Yalnızca metin yazın | seçilen projenin patronuna yeni görev (`@Name Text` = belirli bir ajan) |
| Bir gönderi mesajına **yanıt verin** | görev, metninizi talimat olarak alıp yeniden işlenir |
| ✅ düğmesi ya da „ok“ yanıtı | görev tamamlandı olarak işaretlenir |
| Dosya, fotoğraf, albüm, video ya da sesli mesaj gönderin | seçilen projenin `input/` klasörüne düşer; resim altyazısı görev olur (bir gönderiye yanıt olarak: düzeltme için), metin yoksa dosya bir sonraki göreviniz için beklenir. Telegram botları yalnızca 20 MB'a kadar dosya indirebilir; daha büyüklerini web'den yükleyin |
| `/post`, `/status`, `/ok <No>`, `/neu <Metin>`, `/projekt [No]` | genel bakış ya da kısa komutlar |
| `/datei [arama kelimesi]` | seçili projeden size bir dosya gönderir (en yeniler düğme olarak, tek eşleşme hemen gelir; 50 MB'a kadar) |

Uygulama Telegram'ı yalnızca dışarıdan yoklar; hiçbir port açılmaz (CGNAT arkasında da çalışır). Yalnızca
`.env` içindeki sohbet kimliği komut verebilir; özel bir sohbet kullanın, grup değil. Kabuk komutları için onaylar bilerek
Telegram üzerinden **geçmez**; orada yalnızca bir uyarı gelir.

## Ajan başına haklar

- **Devretme**: görevleri *doğrudan* çalışanlara dağıtabilir (`PCL_MAX_DEPTH` seviyeye kadar, varsayılan 8).
  İsteğe bağlı olarak otomatik başlarlar; yoksa onları siz başlatırsınız.
- **Sonuçları değerlendirme**: patron işi geri bildirimle revizyona gönderebilir (çalışan başına en fazla 2 tur).
- **Okuma**: patronlar çalışanlarının raporlarını her zaman görür; bunun için ayrı bir hak gerekmez.
- **Dosya yazma**: yalnızca `workspace/<proje-kimliği>/` içinde; dışarıdaki yollar reddedilir.
- **Kod çalıştırma** (varsayılan kapalı): `run_code` bir sandbox'ta Python, JavaScript, Bash, Ruby, PHP ya da Lua başlatır, aşağıya bakın.
  Buna `rust_project` de dahildir: Rust programlarını derler, test eder ve bitmiş paket olarak teslim eder ([Rust programları](#-rust-programlarını-eksiksiz-derleme)).
- **Buluta yükleme** (varsayılan kapalı): bitmiş dosyaları GitHub, Google Drive, OneDrive'a ya da Telegram ile size gönderir, her zaman ancak sizin onayınızdan sonra ([☁️ Bulut yükleme](#️-bulut-yükleme-github-google-drive-onedrive-telegram)).
- **YouTube yönetimi** (varsayılan kapalı): başlıkları, açıklamaları, anahtar kelimeleri, hashtag'leri ve yayın planını dosya olarak hazırlar, YouTube Studio'dan alınan CSV dışa aktarımlarını değerlendirir. Her video ancak sizin onayınızdan sonra yüklenir ([docs/youtube.md](docs/youtube.md)).
- **Kabuk önerme**: yalnızca sunucuda `PCL_ALLOW_SHELL=1` varsa ve ancak onaydan sonra.
- **Atölye** (varsayılan olarak kapalı, yalnızca `PCL_ALLOW_WERKSTATT=1` ile): proje klasöründe gerçek komutlarla çalışır ve eksik programları CEO üzerinden sizden ister ([docs/werkstatt.md](docs/werkstatt.md), Almanca). CEO bu yetkiyi başkasına veremez.
- **Duraklatma**: ajanın tüm yeni görevlerini engeller.

Haklar **sunucuda** denetlenir. Bir model yanıtına izin verilmeyen bir eylem yazarsa, bu yok sayılır ve geçmişte kaydedilir.

## Yapay zekâ sağlayıcıları ve model seçimi

Ajan başına **sağlayıcı ve model** seçersiniz (panel → Ayarlar). Uygulama model listesini sağlayıcıdan canlı olarak çeker;
**▶ Test** ile anahtarı ve modeli hemen kontrol edersiniz. Her rol için doğru modeli böyle ayarlarsınız: patronlar için en güçlüsü
(planlama, kontrol, düşünme), çalışanlar için iyi metin ya da kod modelleri, basit işler için hızlı ve ucuz olanlar.

| Sağlayıcı | `.env` içinde anahtar | Not |
|---|---|---|
| Claude (Anthropic) | `ANTHROPIC_API_KEY` | Sonnet, Haiku, Opus … ajan başına seçilebilir |
| ChatGPT (OpenAI) | `OPENAI_API_KEY` | |
| OpenRouter | `OPENROUTER_API_KEY` | yüzlerce model için tek anahtar (Claude, GPT, Gemini, DeepSeek, Qwen, Llama …) |
| Groq, Gemini, DeepSeek, Qwen | `GROQ_API_KEY`, `GEMINI_API_KEY`, … | virgülle ayrılmış birden çok anahtar = sınıra gelince döndürme |
| Mistral, NVIDIA NIM, Together, Perplexity | `MISTRAL_API_KEY`, `NVIDIA_API_KEY`, `TOGETHER_API_KEY`, `PERPLEXITY_API_KEY` | Perplexity modelleri (`sonar`) webde kendileri arar |
| Hugging Face, Cloudflare Workers AI | `HF_TOKEN` ya da `CF_ACCOUNT_ID` + `CF_API_TOKEN` | küçük ücretsiz kotalar |
| Hermes Agent'taki gibi diğer çevrim içi sağlayıcılar: xAI, Z.AI (GLM), Kimi/Moonshot, MiniMax, Alibaba Coding Plan, StepFun, Xiaomi MiMo, Tencent TokenHub/TokenPlan, Nous Portal, Fireworks, NovitaAI, Nebius, DeepInfra, GMI Cloud, Arcee, Upstage, Cohere, Vercel AI Gateway, Kilo Code, OpenCode Zen/Go, CommandCode, Actual, Ollama Cloud, Ramp Router, Meta Model API | `XAI_API_KEY`, `GLM_API_KEY`, `KIMI_API_KEY`, … (hepsi `.env.example` içinde) | bulut sürümünde 🔑 API keys altına girin; Ramp Router ve Meta, Responses API'yi, MiniMax ve Tencent TokenPlan ise Claude arayüzünü kullanır |
| Hermes Agent'taki gibi bulut platformları ve türevleri: AWS Bedrock, Google Vertex AI, Azure AI Foundry, Qwen Cloud/DashScope Çin, CommandCode (Claude) | Bedrock: `AWS_BEARER_TOKEN_BEDROCK` / `AWS_ACCESS_KEY_ID` + `AWS_SECRET_ACCESS_KEY`, `AWS_REGION`; Vertex: `VERTEX_SERVICE_ACCOUNT_KEY` (+ `VERTEX_PROJECT_ID`, `VERTEX_REGION`); Azure: `AZURE_FOUNDRY_API_KEY` + `AZURE_FOUNDRY_RESOURCE`; Alibaba: `DASHSCOPE_API_KEY`; CommandCode: `COMMANDCODE_API_KEY` | Bedrock modelleri profil ön ekiyle (`us.anthropic.…`), Vertex modelleri `google/` ile yazılır, Azure'da model = dağıtım (deployment) adı. Yalnızca benzetilmiş yanıtlarla test edildi |
| Ollama | – | Pi üzerindeki yerel modeller |
| Claude (CLI, aboneliğiniz) / ChatGPT (Codex CLI, aboneliğiniz) | – | yerleşik: `claude -p --tools "" --strict-mcp-config --no-session-persistence` (Claude kendi araçları ve bağlayıcıları olmadan, yalnızca metin; çalışma talimatı Claude Code sistem istemini değiştirir) ya da `codex exec --skip-git-repo-check --ephemeral -` (Codex kendi başına salt okunur bir sandbox'ta çalışır), model açılır listede (Claude: sonnet/opus/haiku); `PCL_ALLOW_CLI=1` ve Pi'de oturumu açılmış program gerekir |
| CLI ajanı | – | istemi stdin'den okuyan bir komut, ör. `claude -p --model sonnet`; `PCL_ALLOW_CLI=1` gerekir |

**Önemli:** ChatGPT ya da Claude'un web girişi (OAuth, „abonelik“) temiz bir API olarak kullanılamaz; web oturumlarını ele geçirmek
kullanım koşullarını ihlal eder. Yollar: sağlayıcının **API anahtarı** (kullanıma göre faturalandırılır, sohbet aboneliği değil) ya da
bir kez oturum açılmış resmî CLI ile **CLI ajanı**. Uygulamada bütçe yoktur: ücretli API'lerde ve çok araç turunda
maliyet doğabilir; belirteçleri düğümde ajan başına görürsünüz.

## Güvenlik

- İmzalı çerezli giriş sayfası (7 gün, `HttpOnly`, `SameSite=Strict`, HTTPS arkasında `Secure`).
- 5 yanlış şifreden sonra IP başına 10 dakikalık kilit; tüm denemeler denetim günlüğünde durur.
- Yazma yapan API çağrılarının kendi başlığı olmalıdır (CSRF koruması), ayrıca CSP ve diğer başlıklar.
- Kabuk ve CLI ajanları varsayılan olarak **kapalıdır**. Şifreyi bilen ve `PCL_ALLOW_SHELL=1` ayarlayan biri,
  komutları uygulama kullanıcısının haklarıyla onaylayabilir. `workspace/` çalışma dizinidir, ama **sandbox değildir**.
- `.env`, veritabanı ve çalışma klasörleri `.gitignore` içindedir. Anahtarlar asla depoya ait değildir.
- Ticaret botlarında (NEXUS) ajanlara asla insan onayı olmadan işlem yaptırmayın.

## Şirket bilgisi ve hafıza

- **🧠 Şirket bilgisi** (kenar çubuğu): bir projenin tüm ajanlarının her zaman bilmesi gerekenler (şirket, müşteriler, stil, fiyatlar, kurallar). Projenin
  `wissen/firmenwissen.md` dosyasında durur. `wissen/` içindeki tüm `.md`/`.txt` dosyaları her görevde ve sohbette yer alır (toplam
  `PCL_KNOWLEDGE_CHARS` sınırına, varsayılan 8000 karaktere kadar); oradaki diğer belgeleri (PDF, Word …) ajanlar bir liste olarak görür ve gerektiğinde okur.
- **🧩 Skills (beceriler)** (kenar çubuğunda „AI team → Skills“ ve ajan panelinde): belirli bir iş türü için yazılı kılavuzlar, örneğin „Teklifleri
  nasıl yazarız“. Bir beceri = bir `.md` dosyası. „Drop .md files here“ alanına aynı anda birden fazla dosya (`.zip` de olur) bırakabilirsiniz:
  ajan panelinde yalnızca o ajan için, „Skills“ penceresinde herkes için. Orada becerileri kendiniz yazabilir veya yapıştırabilir, atayabilir,
  kapatabilir ve dışa aktarabilirsiniz (tek tek `.md`, hepsi ZIP olarak). Dosyanın başında iki `---` satırı arasında `name` ve `description`
  alanları yer alabilir. Kısa beceriler her göreve eklenir (toplam `PCL_SKILLS_CHARS` sınırına, varsayılan 8000 karaktere kadar), uzun olanları ajan
  gerektiğinde açar. Beceriler ek yetki vermez ve ajanlar bunları değiştiremez. ZIP dosyasından yalnızca `.md` dosyaları alınır.
- **Ajan başına hafıza**: bir ajan bir görevin sonunda en fazla 5 kalıcı bilgiyi hatırlayabilir (tercihler, kararlar, müşteriler,
  işe yarayan şeyler). Bunlar ajan panelinde „🧠 Memory“ altında görünür; değiştirebilir ya da temizleyebilirsiniz. Sınır `PCL_MEMORY_CHARS`
  (4000); en eski kayıtlar önce çıkar. Her yeni not denetim günlüğündedir.

## Hedefler, onaylar, kullanım

- **🎯 Hedefler**: proje başına hedefler ve alt hedefler. Bir görev atarken isteğe bağlı olarak hedefi seçersiniz; devredilen görevler onu devralır.
  Patronlar hedefleri ilerlemeyle birlikte istemde görür, CEO'nun kontrol turu bunu raporlar. İşaretlenmesi = ulaşıldı.
- **Önce sorun** (✋ Approvals penceresi, proje başına, varsayılan kapalı): *En üst patronun planını onayla* yeni bir görevi,
  siz dağıtım planını onaylayana kadar bekletir; *Ekip değişikliklerini onayla* („Teamänderungen freigeben“) CEO'nun çalışan almasını, çıkarmasını ve değiştirmesini bekletir. Onaylama/reddetme Telegram düğmesiyle de yapılır.
  Reddedilen görev gönderide ❌ olarak düşer; ona yanıtınız patronun yeniden planlamasını sağlar.
  Kabuk onayları yalnızca web'de yapılır.
- **📊 Kullanım ve maliyetler**: proje, ajan ve model başına çağrılar, belirteçler ve tahmini maliyetler (bugün, 7, 30 gün). Sınır yoktur.
  Abonelik CLI'leri ve Ollama 0 $ sayılır; `PCL_ABO_WARN_5H` değerinden (varsayılan 150, 0 = kapalı) itibaren 5 saatte abonelik çağrıları için Telegram uyarısı gelir.
  Fiyatlar kabaca tahmindir; kendi fiyatlarınızı `PCL_PRICES='{"sonnet": 5}'` ile girebilirsiniz (1 milyon belirteç başına US$, model adının parçası).

## Testler

```bash
./venv/bin/pip install pytest && ./venv/bin/python -m pytest -q tests
```
İnternet ve anahtar olmadan çalışır (sağlayıcı `mock`, kendi veritabanı).

## 🔌 Bağlantılar (webhook'lar)

- **Çıkış:** 🔌 Connections penceresinde adresleri girersiniz (n8n, Zapier, Make, kendi hizmetiniz; Pi'de `http://127.0.0.1:…` de dahil),
  ajanlar için bir açıklama ve isteğe bağlı başlıklarla. Gizli bilgiler `.env` içinde durur ve `${NAME}` olarak kullanılır.
  **„May use connections“** (bağlantıları kullanabilir) hakkı olan ajanlar bunları `call_connection` aracıyla çağırır; ajan adresi
  ya da başlıkları değiştiremez, yalnızca veri gönderir. **„Only call after my approval“** (yalnızca benim onayımdan sonra, varsayılan açık) her çağrıyı önce ✋ Approvals altına koyar.
  **„Bei Post benachrichtigen“** (gönderide bildir), üst düzey bir görevin her biten sonucunu JSON olarak adrese yollar. Zaman sınırı `PCL_CONN_TIMEOUT` (30 sn).
- **Giriş:** „Aufträge von außen“ (dışarıdan görevler) açılırsa `POST /hook/<proje>/<anahtar>` ile `{"text": "…", "agent": "isteğe bağlı"}` gönderilerek
  patron için bir görev kabul edilir (ör. n8n, iOS kısayollarından ya da DEXTER'dan). Giriş gerektirmez; yalnızca adresteki anahtarla korunur.
  „New key“ (yeni anahtar) eski adresi geçersiz kılar. Adrese yalnızca CASORIX'in kendisi kadar erişilebilir (ör. yalnızca tailnet içinde).

## ☁️ Bulut yükleme (GitHub, Google Drive, OneDrive, Telegram)

- **Kurulum:** erişim bilgileri `.env` içinde (`GITHUB_UPLOAD_TOKEN` + `GITHUB_UPLOAD_REPO`, `GDRIVE_CLIENT_ID` + `GDRIVE_CLIENT_SECRET`,
  `ONEDRIVE_CLIENT_ID`), adım adım [docs/cloud.md](docs/cloud.md) içinde (Almanca). Google ve Microsoft için ardından **☁️ Cloud**
  penceresinde oturum açarsınız: bir kod gösterir, bu kodu telefonunuzda Google ya da Microsoft sayfasına girersiniz (HTTPS olmadan çalışır).
  Oturum `.env` dosyasının yanındaki `tokens/` klasöründe durur, asla veritabanında değil.
- **Hedef klasör:** ☁️ Cloud penceresinde proje ve hizmet başına (varsayılan `CASORIX/<proje adı>`). Ajanlar yalnızca bunun altında
  bir alt klasör seçebilir, örneğin siz görevde bir klasör adı verdiğinizde.
- **Kendiniz yükleme:** 📁 Dosyalar → dosyanın yanındaki ☁️ → hedef ve klasör seçin. Bağlantıyı alırsınız.
- **Ajanlar:** **"Buluta yükleyebilir"** yetkisi (yalnızca siz verirsiniz). Araç `cloud_upload`; her yükleme ✋ Onaylar altında bekler,
  ayrıca bir Telegram mesajı gelir. Yüklemeden sonra bağlantı görevde yer alır.
- **CEO ile kurulum:** 💬 Sohbet'te en üst yöneticiye sorun, örneğin "GitHub'ı kurmama yardım et". Her hizmetin güncel durumunu ve kılavuzu bilir, sizi adım adım yönlendirir. Token'ları asla sohbete yazmazsınız, kendiniz `.env` dosyasına girersiniz.
- **Telegram:** `/datei` 50 MB'a kadar dosyaları telefonunuza gönderir, yalnızca siz tıkladığınızda ya da onayladığınızda.
- GitHub: 50 MB'a kadar repoda dosya olarak, daha büyükler `casorix-files` sürümüne ek olarak (2 GB'a kadar). Google Drive: yalnızca
  CASORIX'in kendisinin oluşturduğu klasör ve dosyalar (`drive.file` yetkisi). OneDrive: her klasör. Yalnızca taklit hizmetlere karşı test edildi.

## ▶️ YouTube kanalı

- **CASORIX ne yapar:** **“May manage YouTube”** yetkisine sahip ajan `youtube/kanal.json` dosyasını doldurur (her bölüm ve dil için başlık, açıklama, anahtar kelimeler, hashtag'ler) ve buradan `youtube/packages/` içinde her video için bir paket, `youtube/schedule.csv` yayın listesini ve `youtube/REVIEW.md` kontrol listesini oluşturur. Başlangıçta haftada 2 ila 3 bölüm.
- **Yükleme:** yalnızca resmi YouTube Data API üzerinden ve yalnızca **her video için** sizin onayınızdan sonra (✋ Approvals). Her zaman gizli yüklenir, YouTube videoyu planlanan zamanda herkese açık yapar. Tarayıcı betiği yok, otomatik oturum açma yok.
- **Sizin yaptıklarınız:** kanalları oluşturmak, `YOUTUBE_CLIENT_ID`/`YOUTUBE_CLIENT_SECRET` ile bir Google Cloud projesi, her kanal için bir kez `python youtube_channel.py login de|en|tr`. Test modunda oturum 7 gün sonra sona erer.
- **Değerlendirme:** YouTube Studio'dan bir CSV dışa aktarımı yükleyin, ajan `youtube/reports/analysis-<tarih>.md` yazar. CASORIX hiçbir zaman rakamları kendisi çekmez ve başkalarının videolarını indirmez.
- Kaynaklar ve sınırlarla kılavuz: [docs/youtube.md](docs/youtube.md) (Almanca). Yalnızca simüle edilmiş yanıtlara karşı test edildi.

## 🖨 Akşam raporlarını yazdırma

👑 CEO denetimi mesai bitiminde bir akşam raporu yazar. 📬 Mail'ta ve CEO'nun görevlerinde **🖨 Print** düğmesi bulunur: bir tıklama, kısa bir onay, ardından yazıcıya gider. Yazıcıyı kenar çubuğundaki **🖨 Printer** altında seçin (Pi: CUPS üzerinden ağ yazıcısı, `./install.sh --print`; Windows: Yazıcılar ve tarayıcılar altında paylaşılan yazıcı). Aynı pencerede CEO yazdırmaya izin verir veya engeller ("May print evening reports" hakkı). **Testdrucker (Datei)** çıktıyı yalnızca `workspace/.druck/` içine metin dosyası olarak kaydeder. Kılavuz: [docs/drucken.md](docs/drucken.md) (Almanca).

**Doğru yazıcı mı?** 🖨 Printer penceresinde bir yazıcı seçin ve **🧾 Testseite drucken** (test sayfası yazdır) düğmesine tıklayın. Sayfada yazıcı, bilgisayar ve saat yazar, özel harfler de vardır. Doğru yazıcıdan çıkarsa **Speichern** (kaydet) düğmesine tıklayın. Test sayfası tek başına hiçbir şey kaydetmez ve CEO'nun yazdırma hakkını gerektirmez.

## 🌐 Gerçek tarayıcı ve ▶ kod çalıştırma

- **Tarayıcı** (`./install.sh --browser`, Playwright + Chromium kurar, yaklaşık 400 MB, yalnızca 64 bit sistem): „Internet recherchieren“ (internette araştırma) hakkı olan ajanlar `browse_page` aracını alır.
  Sayfa JavaScript ile çalışır; ajan görünür metni, bağlantıları ve isteğe bağlı bir ekran görüntüsünü alır (`view_image` gibi bir görsel olarak görür; `save` onu `assets/screenshots/` içine kaydeder).
  Sayfanın her isteği (betikler, çerçeveler, XHR, WebSocket'ler) genel bir adrese gitmelidir; LAN/localhost engellenir, WebRTC ve indirmeler kapalıdır.
  Aynı anda yalnızca bir tarayıcı (RAM), zaman sınırı `PCL_BROWSER_TIMEOUT` (30 sn). Kendi Chromium'unuz: `PCL_BROWSER_PATH`; kapalı: `PCL_BROWSER=0`.
- **Kod çalıştırma** (`./install.sh --run`, bubblewrap kurar): „May run code“ (kod çalıştırabilir, varsayılan kapalı) hakkı `run_code` aracını verir.
  Betik yalıtılmış çalışır: **internet yok**, yalnızca `/usr` ve proje klasörü görünür (`/projekt` altında salt okunur),
  `.env` yok, veritabanı yok, ev klasörü yok. Betiğin çalışma dizinine yazdığı her şey `output/run/<zaman>/` içine düşer
  (en fazla 50 dosya/50 MB). Sınırlar: `PCL_RUN_TIMEOUT` (60 sn), `PCL_RUN_MEM_MB` (1024). Sistemin Python/Node'unu çalıştırır,
  yani yalnızca apt ile kurulmuş paketler (ör. `sudo apt install python3-pandas python3-matplotlib`). Genel olarak kapatmak: `PCL_ALLOW_RUN=0`.
  Kontrol: `python3 selftest.py run browser`.

## 🦀 Rust programlarını eksiksiz derleme

**„May program“**, **„May write files“** ve **„May run code“** (programlama yapabilir, dosya yazabilir, kod çalıştırabilir) haklarına sahip bir ajana
"Bana …, testleriyle birlikte bir Rust programı yaz ve bitmiş paketi teslim et" gibi bir görev verin. Ajan işi baştan sona yapar:

1. `write_code` ile bir Cargo projesi oluşturur, ör. testleriyle (`#[test]`) `rust/rechner/Cargo.toml` ve `rust/rechner/src/main.rs`.
2. `op=test` ile `rust_project` bağımlılıkları crates.io'dan indirir, programı derler ve testleri çalıştırır.
   Hatalar dosya ve satırla geri gelir, ajan düzeltir ve yeniden test eder.
3. `op=package` bir kez daha test eder, sürüm (release) hâlini derler ve **`output/<ad>.zip`** dosyasını kaydeder. İçinde: `program/` (bitmiş
   program), `source/` (`Cargo.lock` ile kaynak kod), `TEST_REPORT.txt` ve `README.txt`. Paket yalnızca tüm testler geçerse oluşturulur.

Paketi gelen kutusunda ya da **📁 Dateien** altında (tek dosya ya da proje ZIP'inde) alırsınız. Diğer komutlar: `op=build`, `op=run` (`args`, `stdin` ile).

- **Hangi sistem için?** `program/` içindeki program, CASORIX'in çalıştığı bilgisayara uyar: Pi'den bir Linux programı (ARM),
  Windows dizüstünden bir `.exe`. Başka bir sistem için `source/` klasöründe kendiniz `cargo build --release` çalıştırın.
- **Yalıtım (Pi/Linux):** Derleme, test ve çalıştırma `run_code` gibi bubblewrap içinde olur: internet yok, `.env` yok, ev klasörü yok,
  yalnızca projenin derleme klasörü `.rust/` yazılabilir. Yalnızca `cargo fetch` (bağımlılıkları indirir, hiçbir şey çalıştırmaz) internete erişir.
  Projedeki Cargo ayarları (`.cargo/`) ve `rust-toolchain` dosyaları kullanılmaz.
- **Windows:** bubblewrap olmadan araç kapalı kalır. `.env` içinde `PCL_CARGO_UNSAFE=1` ile dizüstü **yalıtımsız** derler: Ajanların
  kodu (testler, `build.rs`) o zaman sizin haklarınızla çalışır ve dizüstündeki dosyaları okuyabilir ya da değiştirebilir. Ortamında API anahtarlarını
  almaz. Yalnızca ajanlara ve modellerine güveniyorsanız açın.
- **Rust kurulumu:** Pi `curl https://sh.rustup.rs -sSf | sh` (`apt install cargo`'dan daha yeni), Windows `winget install Rustlang.Rustup`
  ve kurulumda "Visual Studio Build Tools (C++)" seçeneğini de alın. Ardından CASORIX'i yeniden başlatın ve `selftest.py rust` çalıştırın.
- **Sınırlar:** `PCL_CARGO_TIMEOUT` (adım başına 900 sn), `PCL_CARGO_MEM_MB` (3072, yalnızca Linux), `PCL_CARGO_JOBS` (2), aynı anda yalnızca
  bir Rust derlemesi. Pi'deki ilk derleme uzun sürer, sonra cargo yalnızca değişenleri yeniden derler. Bir ajanın çalışma başına `PCL_MAX_TOOL_STEPS`
  (varsayılan 6) araç turu vardır; büyük programlar için daha yüksek bir değer, ör. 12, yardımcı olur. Kapatmak: `PCL_CARGO=0`.

## 🛠 Atölye: ajanlar kendilerini donatır

**“Atölye”** yetkisiyle bir ajan, her yapay zekâ için ve her şirkette gerçek bir bilgisayardaymış gibi çalışır. Claude (abonelik CLI)
proje klasöründe kendi Claude Code araçlarını, Codex kendi araçlarını, tüm API yapay zekâları ve Ollama `befehl` aracını alır. Bir program
eksikse ajan bir **kurulum talebi** oluşturur: CEO kontrol eder, siz Telegram düğmesiyle veya ✋ Onaylar altında onaylarsınız, ardından
sunucu tam olarak bu komutu çalıştırır ve görev devam eder. Kurulanlar `wissen/werkzeuge.md` dosyasında listelenir.

- **Açma:** `.env` içine `PCL_ALLOW_WERKSTATT=1`, yeniden başlatın, ajanda kutuyu işaretleyip bir seviye seçin.
- **Seviyeler:** 1 = her komut sorar, 2 = proje içindeki işler serbest, kurulum ve silme sorar (varsayılan), 3 = her şey serbest
  (yalnızca `PCL_WERKSTATT_FREI=1` ile). Erişim bilgileri (`.env`, token’lar, anahtarlar) her zaman engellidir.
- **Dikkat:** Komutlar yalıtım olmadan sizin kullanıcı haklarınızla çalışır. Seviye 2 kurulumları biçimlerinden tanır, bir sanal alan (sandbox) değildir.
- Diğer her şey, Remotion ve sorunlar dahil: [docs/werkstatt.md](docs/werkstatt.md) (Almanca).

## Paralel çalışma

Aynı anda en fazla `PCL_WORKERS` görev çalışır (varsayılan 2, en fazla 6); örneğin bir patronun birden çok çalışanı ya da
farklı projelerin görevleri. Bir ajan asla aynı anda iki görev üzerinde çalışmaz ve aynı anda en fazla bir Ollama görevi çalışır
(Pi'deki RAM). Abonelik CLI'lerinde (Claude, Codex) paralel çağrılar abonelik sınırına daha hızlı ulaşır; bu durumda `PCL_WORKERS=1` ayarlayın.

## Bu sürümün sınırları

- Zamanlamaya göre otomatik bir heartbeat yoktur (görevler elle ya da devretmeyle başlar).
- Metinden videoya yapay zekâ yoktur, taranmış/görsel PDF'ler için OCR yoktur; CEO kendi başına yeni ajan işe almaz (organizasyon şemasını siz oluşturursunuz).
- Gerçek tarayıcı (`browse_page`) sayfaları okur ama tıklamaz ve form doldurmaz (giriş yok, satın alma yok). Anahtarsız DuckDuckGo araması sınırlı olabilir ya da değişebilir.
- Bütçe yoktur: belirteçler ve tahmini maliyetler yalnızca gösterilir (📊). Tur sınırları (revizyonlar, kontrol geçişleri, derinlik) sonsuz döngüleri önler.
- Oturumlar basit imzalı çerezlerdir; tek bir cihazın oturumu özel olarak kapatılamaz
  (şifre değiştirmek tüm oturumları geçersiz kılar).


## Selbsttest (öz test)

Kurulum ve anahtarların girilmesinden sonra `python3 selftest.py` internet olmadan test edilemeyen her gerçek şeyi kontrol eder:
web araması, sayfa okuma, görsel araması ve görsel üretici, SSRF koruması, her yapay zekâ sağlayıcısı mini bir istekle (Ollama dahil),
Telegram (bot belirteci ve sohbet kimliğinize test mesajı), ffmpeg, sesli çıktı, Almanca karakterli PDF, OCR. Tek tek gruplar:
`selftest.py web | llm | telegram | media | ocr | rust | film`. Her satır OK, MISSING (isteğe bağlı) ya da somut bir notla ERROR gösterir.

## Ollama (yerel modeller)

Sağlayıcı „Ollama (lokal)“: anahtar gerekmez, model listesi doğrudan Ollama'dan gelir (`ollama pull qwen2.5:1.5b`). „Firma aus Vorlage“ (şablondan şirket) penceresinde
„Everything local (Ollama)“ (her şey yerel) ve „Only employees local (Ollama)“ (yalnızca çalışanlar yerel) düğmeleri vardır; aksi halde Ollama'yı ajan başına seçersiniz. Ollama başka bir bilgisayarda
çalışıyorsa (ör. dizüstü) `OLLAMA_URL` değerini onun adresine ayarlayın. Küçük modeller (3B) Pi'de yavaştır ve araç protokolüne çoğu zaman zayıf uyar;
patronlar için güçlü bir model, yerel olarak daha çok basit çalışanlar ya da sohbet için uygundur.

**Uzun yanıtlar (Pi):** CASORIX Ollama'ya akış (streaming) ile sorar. Model yazdığı sürece hiçbir şey kesilmez, yanıt bir saat sürse bile.
`OLLAMA_TIMEOUT` (varsayılan 1800 sn) yalnızca **yeni veri gelmeden** beklenen süredir, ör. Ollama modeli yüklerken ve görevi okurken;
`OLLAMA_MAX_TIME` (varsayılan 7200 sn, 0 = sınırsız) toplam süreyi sınırlar. Kesilen bir Ollama isteği tekrarlanmaz.
Bir yapay zekâ yazarken panelin sol altında „⏳ Ajan · Ollama · 4:12 min · 380 Zeichen“ görünür. Sohbet arka planda bekler,
pencereyi kapatabilirsiniz; yanıt sonra geçmişte durur.

**Az RAM (≈ 2 GB boş):** `qwen2.5:3b` bağlamla birlikte yaklaşık 2,5 GB ister ve sığmaz. `qwen2.5:1.5b` iyi uyar
(indirme ≈ 1 GB, RAM'de ≈ 1,3–1,6 GB, Almanca, Türkçe ve İngilizce anlar); daha küçüğü `gemma3:1b` (≈ 0,8 GB indirme, ≈ 1,1 GB RAM).
Ollama'nın kendisi için (`sudo systemctl edit ollama`): `Environment="OLLAMA_CONTEXT_LENGTH=4096"`, `"OLLAMA_NUM_PARALLEL=1"`, `"OLLAMA_MAX_LOADED_MODELS=1"`.
Pi 4'te saniyede birkaç kelime ve ilk kelimeye kadar birkaç dakika bekleyin (uzun sistem istemleri).

## Claude ve ChatGPT aboneliğinizle (API anahtarı yerine CLI)

`.env` içinde: `PCL_ALLOW_CLI=1`. Programları Pi'de kendiniz kurup bir kez oturum açarsınız (üreticilerin kılavuzları:
Claude Code `claude`, OpenAI Codex `codex`; aboneliğinizle giriş). Bundan sonra „Claude (CLI, your subscription)“ ve „ChatGPT (Codex CLI, your subscription)“
tüm sağlayıcı listelerinde görünür. Sunucu bunları bir kabuk olmadan, boş bir klasörde ve **ortamda API anahtarlarımız olmadan** çağırır
(aksi halde `claude` aboneliği değil API anahtarını faturalandırırdı). Sınırlar: API'den yavaştır (her yanıtta program başlatma), abonelik sınırları geçerlidir
(çok ajan = hızla sınıra), ve CLI programlarının kendi araçları vardır; gerekirse komutu `PCL_CLI_CLAUDE` / `PCL_CLI_CODEX` ile uyarlayın.

## Model gitti mi? Ajanları değiştirin

CASORIX her 6 saatte bir (`PCL_MODEL_CHECK_HOURS`) ajanların modellerinin sağlayıcıda hâlâ var olup olmadığını kontrol eder ve bir çağrı „Modell nicht gefunden“ (model bulunamadı) bildirdiğinde de fark eder. O zaman bir Telegram mesajı gelir, görev açık bir notla başarısız olur ve **⚠ Models** (modeller) menüsünde etkilenen tüm ajanları tek tıkla başka bir modele çevirirsiniz.

## Büyük ekipler

Bir patronun istediği kadar çalışanı olabilir. Patronun panelinde (Ayarlar) **Direct reports** (bağlı çalışanlar) altında onay kutularıyla hepsini seçer ve atamayı kaydedersiniz. Alternatif olarak: patronun alt noktasını bir çalışanın üzerine sürükleyin. **🗂 Arrange** (düzenle) düğmesi her şeyi bir organizasyon şeması olarak oluşturur (6 ve üzeri çalışanlı gruplar, 5'erli sıralar halinde).

## CEO ekibini kendisi kurar

Palettedeki CEO, **„May build its own team“** (kendi ekibini kurabilir, `recruit`) hakkına sahiptir. Henüz çalışanı yoksa ve bir görev alırsa, görevi analiz eder ve rol, çalışma talimatı ve raporlama hatlarıyla çalışanlar oluşturur (20'ye kadar; kendi ekibi olan bölüm başkanları da dahil). Yeni çalışanların **henüz yapay zekâsı yoktur**: bunları **⚠ Models** menüsünde (hepsini birden) ya da ajan başına ayarlarda atarsınız; sonra görevin altındaki **Post**'a yanıt verirsiniz (ör. „Weiter“ = devam). Bundan sonra CEO işi her zamanki gibi dağıtır. CEO yeni çalışanlara yalnızca web, görseller, dosya okuma/yazma, medya ve programlama verebilir, asla kabuk vermez.

**Ekip zaten kurulmuş olsa bile**, bu hakka sahip bir CEO her görevde ekibini sizin görevlerinize ve koşullarınıza göre uyarlayabilir:
- **İşe alma**: ek çalışanlar, yukarıdaki gibi yapay zekâsız. Telegram mesajı alırsınız ve onlara yapay zekâ atarsınız. İş ancak bir sonraki görevden ya da sizin „Weiter“ yanıtınızdan sonra alırlar.
- **İşten çıkarma**: yalnızca altındaki çalışanlar; asla kendisi ya da ekibi dışındaki ajanlar değil. Çıkarılan kişinin çalışanları bir kademe yukarı çıkar. Hâlâ açık görevi olan biri çıkarılmaz.
- **Değiştirme**: altındaki çalışanların rolü, çalışma talimatı ve hakları (yalnızca yukarıda sayılanlar).

**Role uygun haklar**: CEO herkese tam olarak işinin gerektirdiği hakları vermelidir. Bazılarını unutursa sistem bunları ad, rol ve çalışma talimatına göre ekler, ör. araştırma → *web*, görsel/illüstrasyon/grafik/tasarım → *görseller* + *dosya yazma*, video/ses/seslendirme/PDF/mizanpaj → *medya* + *dosya yazma*, yazar/metin/redaksiyon → *dosya yazma*, programlama/web sitesi → *programlama* + *dosya yazma*. Bir çalışanın rolünü değiştirirse haklar yeniden role uygun ayarlanır. Kabuk, kod çalıştırma, bağlantılar ve yayınlama hakkını asla vermez; bunları yalnızca siz işaretlersiniz.

Her ekip değişikliğini önceden görmek istiyorsanız **Freigaben** penceresinde *Teamänderungen freigeben* (ekip değişikliklerini onayla) kutusunu işaretleyin. CEO'da bu işaret yoksa bunların hiçbirini yapamaz. Günlük görevler (zaman planı, denetim turu) ekibi asla değiştirmez.

## Devir: iptal veya model değişikliğinden sonra devam etme
Her görev proje klasöründe `handover/assignment-<no>.md` dosyasını alır. CASORIX her adımdan sonra buraya kimin çalıştığını (ajan, sağlayıcı, model), hangi araçların hangi sonuçla çalıştığını, sonucu ve bir sonraki adımı (`next_step`) yazar. En üstte işin nerede yapıldığı yazar: proje klasörü, içindeki Git depoları ve adresleri, varsa `STAND.md` veya `HANDOVER.md` dosyaları.

- Bir çalışma hatayla durursa (kota doldu, sağlayıcıya ulaşılamıyor, çökme) görev açık kalır ve otomatik olarak devam eder: 5, 10, 20 … dakika sonra, en fazla 6 kez. Telegram bunu bir kez bildirir.
- Ajana başka bir model atarsanız (ajan → ayarlar, „⚠ Models“ veya grup değişikliği) iş hemen devam eder. Son 7 günde başarısız olan üst görevler de yeniden ele alınır.
- CASORIX yeniden başlatıldıktan sonra yarıda kalan görevler hemen devam eder.
- Bir sonraki model, dosyadaki durumu oradan devam etme ve hiçbir şeyi iki kez yapmama talimatıyla alır. CEO kontrol turu bekleyen görevleri „STOPPED BY AN ERROR“ altında gösterir.
- **Token bittiğinde:** Ajan her turda kısa bir devir notu yazar (`progress`: hedef, plan, yapılanlar, açık olanlar, kararlar, dosyalar, sonraki adım). Not aynı dosyanın „Current state“ bölümünde (ve `handover/assignment-<no>.state.json` içinde) durur. Yapay zekânın kotası veya bakiyesi biterse ya da bağlam dolarsa sunucu nedeni ve modeli kaydeder. Hangi sağlayıcıdan olursa olsun bir sonraki model notu görevinin en üstünde alır; selefinin ne amaçladığını anlaması, sonraki adımdan devam etmesi ve hiçbir şeyi iki kez yapmaması istenir.
- **Yedek yapay zekâ:** Ajan → ayarlar „Backup AI when the tokens run out“ alanına (veya herkes için `.env` içinde `PCL_TOKEN_FALLBACK`) ör. `openrouter/deepseek/deepseek-chat` girin. Token bitince CASORIX ajanı kendisi değiştirir ve iş hemen devam eder. Bu görevde zaten tükenmiş bir model yeniden seçilmez (gidip gelme olmaz).
- İpucu: Proje klasöründe kendi `STAND.md` dosyası olan bir depo varsa (ör. firmanın klasöründe `git clone https://github.com/KhungFu/swarm`), dosyanın en üstünde adı geçer ve ajanlar önce onu okur.

## Çalışma saatleri ve günlük görevler

Kenar çubuğunda **🕘 Schedule** (zamanlama): proje başına iş başlangıcı, mesai bitişi ve çalışma günlerini belirleyin. Her çalışan için **günlük görevler** oluşturabilirsiniz (sabit saat, iş başlangıcında ya da mesai bitişinde, seçilebilir haftanın günlerinde), ör. „her gün 15:00'te web sitesini kontrol et“. Sonuç her gönderi gibi „Post“ görünümüne (ve Telegram'a) gelir. Bir zamanlamanın son görevi hâlâ çalışıyorsa tekrar başlatılmaz; saatte Pi kapalıysa 6 saate kadar telafi edilir. Her zamanlama **✏️ Edit** ile değiştirilebilir: çalışan, saat, günler, başlık ve metin (en fazla 6.000 karakter, sayaç alanın altındadır). „Show the whole text“ kaydedilen metnin tamamını gösterir; çok uzun metin bir mesajla reddedilir, hiçbir zaman sessizce kısaltılmaz.
İş başlangıcında şirket yarım kalan görevleri yeniden alır (başlamamış olanlar başlar, başarısız üst düzey görevler `PCL_MAX_RESUMES`=2 kereye kadar yeniden denenir). İsteğe bağlı olarak şirket çalışma saatleri dışında tamamen dinlenir. Saat Pi'nin saatidir; yanlışsa `.env` içine `PCL_TZ=Europe/Vienna` yazın.

## CEO kontrol turu

**🕘 Schedule** penceresinde **👑 Set up CEO inspection** (CEO kontrol turu) en üst patron için günlük bir kontrol turu kurar (varsayılan: mesai bitişinde; diğer saatler „New daily task“ + *Kontrollgang* onay kutusuyla). Sistem ona olgularla bir **durum raporu** ekler: çalışan başına bugün başlayan/biten/başarısız olan/açık kalan işler, çalışma saatleri dışındaki başlangıçlar, iş başlangıcı olmayan açık görevler, yapay zekâsı olmayan çalışanlar, yarım kalan görevler ve günlük görevlerin çalışıp çalışmadığı. CEO bunu değerlendirir, gerekirse ekibine takip görevleri dağıtır ve gönderiye bir kontrol raporu yazar. „📋 View status report“ (durum raporunu gör) CEO olmadan olguları gösterir.

## Proje klasörü

Her projenin `workspace/` altında **kendi adını taşıyan bir klasörü** vardır (ör. `workspace/Buchverlag-Content-Agentur/`, Almanca karakterler dönüştürülür). Proje yeniden adlandırıldığında aynı kalır ve bir proje silindiğinde **asla silinmez**. Aynı adla yeni bir proje oluşturursanız, mevcut klasörü dosyalarıyla birlikte devralır. Eski numara klasörleri (`workspace/1`, `workspace/2` …) başlangıçta otomatik olarak proje adına yeniden adlandırılır.

## Web sayfası yayınlama

**📁 Files of this project** penceresinde dosyalar klasörlere göre sıralanır (`input/`, `output/`, `www/`, `wissen/` …). Her dosyanın bir onay kutusu, her klasörün „içindeki her şey“ için bir kutusu vardır, en üstte „Select all“ bulunur; **🗑 Delete selected** işaretli tüm dosyaları önce sorarak siler (ör. açılmış bir ZIP'ten boş kalan alt klasörler de kaybolur). Her klasörün yanındaki **🧹 Empty folder** önce sorarak içindeki her şeyi siler; klasörün kendisi kalır. Gizli klasörlere (`.rust/`, `.tmp-*`) asla dokunulmaz. Silinen dosyalar kalıcı olarak gider.

**📁 Files of this project** penceresinde **🚀 Publish website** (yayınla) vardır. Yalnızca proje klasöründeki `www/` klasörü yayınlanır (`www/index.html`, bununla birlikte CSS, görseller … göreli yollarla); projedeki diğer her şey (notlar, `output/`, `input/`, nokta dosyaları, dışarıya simgesel bağlantılar) görünmez kalır. `www/` klasörü yoksa proje klasörünün `index.html` dosyası eskisi gibi sunulur (`input/` ve gizli dosyalar olmadan). Sayfa kendi bağlantı noktasında (8800'den itibaren, `PCL_SITE_PORT_BASE`) kalıcı olarak çalışır; varsayılan olarak yalnızca Pi'nin kendisinde: `http://127.0.0.1:8800/`. Ağdan erişim için `.env` içinde `PCL_SITE_HOST=0.0.0.0` ayarlayın. „May propose the website for publishing“ (web sayfasını yayınlamayı önerebilir) hakkına sahip ajanlar „veröffentlichen“ için bir onay isteyebilir; sayfayı çevrimiçi yapan yalnızca **Freigaben** altındaki tıklamanızdır. Ajanların değişiklikleri hemen görünür; yeniden başlatmadan sonra sayfa otomatik olarak yeniden çalışır. Açık internet için önüne HTTPS'li bir ters vekil (ör. Caddy) konmalıdır; küçük sunucunun kendisi değil.
