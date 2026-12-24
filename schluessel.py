"""Eigene API-Schluessel in der Oberflaeche, verschluesselt gespeichert (Wunsch ABI 2026-11-12, Cloud-Modus fuer den Abo-Dienst).

- Nur Namen aus NAMES (Geheimnisse) und CHOICES (Auswahl mit festen Werten) sind erlaubt, nie PCL_*-Schalter oder Adressen.
- Gespeichert in <PCL_TOKENS_DIR>/schluessel.json, jeder Wert einzeln mit Fernet (AES-128-CBC + HMAC) verschluesselt.
- Hauptschluessel: PCL_SECRET_KEY (mind. 32 Zeichen, im Cloud-Modus Pflicht, liegt NICHT im Datenordner).
  Lokal ohne PCL_SECRET_KEY: zufaelliger Schluessel in <tokens>/.schluessel-master (chmod 600).
- Werte werden nie zurueckgegeben (status zeigt nur gesetzt/nicht gesetzt und Herkunft).
"""
import base64
import hashlib
import json
import os
import re
import secrets
import threading
from pathlib import Path

BASE = Path(__file__).resolve().parent
_lock = threading.Lock()

# Gruppe -> [(Name, Beschriftung)]; Reihenfolge = Reihenfolge in der Oberflaeche
GROUPS = [
    ("AI providers", [
        ("ANTHROPIC_API_KEY", "Anthropic (Claude)"), ("OPENAI_API_KEY", "OpenAI (ChatGPT)"), ("GEMINI_API_KEY", "Google Gemini"),
        ("OPENROUTER_API_KEY", "OpenRouter"), ("GROQ_API_KEY", "Groq"), ("DEEPSEEK_API_KEY", "DeepSeek"), ("QWEN_API_KEY", "Qwen"),
        ("MISTRAL_API_KEY", "Mistral"), ("NVIDIA_API_KEY", "NVIDIA"), ("TOGETHER_API_KEY", "Together"),
        ("PERPLEXITY_API_KEY", "Perplexity"), ("HF_TOKEN", "Hugging Face"),
        # Weitere Online-Anbieter wie bei Hermes Agent (Wunsch ABI 2026-12-12); MiniMax/DashScope stehen unter Bilder/Video
        ("XAI_API_KEY", "xAI (Grok)"), ("GLM_API_KEY", "Z.AI (GLM)"), ("KIMI_API_KEY", "Kimi / Moonshot"),
        ("KIMI_CN_API_KEY", "Kimi / Moonshot (China)"), ("MINIMAX_CN_API_KEY", "MiniMax (China)"),
        ("STEPFUN_API_KEY", "StepFun Step Plan"),
        ("XIAOMI_API_KEY", "Xiaomi MiMo"), ("TOKENHUB_API_KEY", "Tencent TokenHub"),
        ("NOUS_API_KEY", "Nous Portal"), ("FIREWORKS_API_KEY", "Fireworks AI"), ("NOVITA_API_KEY", "NovitaAI"),
        ("NEBIUS_API_KEY", "Nebius Token Factory"), ("DEEPINFRA_API_KEY", "DeepInfra"), ("GMI_API_KEY", "GMI Cloud"),
        ("ARCEEAI_API_KEY", "Arcee AI"), ("UPSTAGE_API_KEY", "Upstage (Solar)"), ("COHERE_API_KEY", "Cohere"),
        ("AI_GATEWAY_API_KEY", "Vercel AI Gateway"), ("KILOCODE_API_KEY", "Kilo Code Gateway"),
        ("OPENCODE_ZEN_API_KEY", "OpenCode Zen"), ("COMMANDCODE_API_KEY", "CommandCode"),
        ("ACTUAL_API_KEY", "Actual Computer"), ("OLLAMA_API_KEY", "Ollama Cloud (ollama.com)"),
        ("RAMP_ROUTER_API_KEY", "Ramp Router"), ("MODEL_API_KEY", "Meta Model API")]),
    # Wie bei Hermes Agent (Wunsch ABI 2026-12-13). Adressen nur in fester Form, geprueft in check_value + cloud_plattformen.py
    ("Cloud platforms (AWS, Google, Azure)", [
        ("AWS_BEARER_TOKEN_BEDROCK", "AWS Bedrock API key"), ("AWS_ACCESS_KEY_ID", "AWS access key ID (instead of a Bedrock API key)"),
        ("AWS_SECRET_ACCESS_KEY", "AWS secret access key"), ("AWS_SESSION_TOKEN", "AWS session token (only for temporary keys)"),
        ("AWS_REGION", "AWS region for Bedrock (e.g. us-east-1)"),
        ("VERTEX_SERVICE_ACCOUNT_KEY", "Google Vertex AI: service-account key (paste the whole JSON file)"),
        ("VERTEX_PROJECT_ID", "Google Cloud project ID (empty = from the key file)"), ("VERTEX_REGION", "Vertex region (empty = global)"),
        ("AZURE_FOUNDRY_API_KEY", "Azure AI Foundry API key"),
        ("AZURE_FOUNDRY_RESOURCE", "Azure resource name (the <name> in <name>.openai.azure.com)")]),
    ("Search", [("BRAVE_API_KEY", "Brave Search"), ("TAVILY_API_KEY", "Tavily"), ("PEXELS_API_KEY", "Pexels (photos)")]),
    ("Images, video, voice", [
        ("POLLINATIONS_API_KEY", "Pollinations"), ("ELEVENLABS_API_KEY", "ElevenLabs"), ("FAL_KEY", "fal.ai"),
        ("REPLICATE_API_TOKEN", "Replicate"), ("LUMAAI_API_KEY", "Luma"), ("MINIMAX_API_KEY", "MiniMax (AI and video)"),
        ("DASHSCOPE_API_KEY", "Alibaba DashScope (Qwen and Wan)"), ("CF_API_TOKEN", "Cloudflare token (images)"),
        ("CF_ACCOUNT_ID", "Cloudflare account ID (images)"), ("ARK_API_KEY", "BytePlus (Seedance)"), ("HIGGSFIELD_API_KEY", "Higgsfield (key ID:secret)"),
        ("KLING_ACCESS_KEY", "Kling access key"), ("KLING_SECRET_KEY", "Kling secret key"),
        # Weitere Bild-/Videoanbieter (Wunsch ABI 2026-12-12); xAI, Together, DeepInfra, Fireworks stehen unter AI providers
        ("RUNWAYML_API_SECRET", "Runway"), ("BFL_API_KEY", "Black Forest Labs (FLUX)"), ("IDEOGRAM_API_KEY", "Ideogram"),
        ("RECRAFT_API_KEY", "Recraft"), ("STABILITY_API_KEY", "Stability AI"), ("VIDU_API_KEY", "Vidu"),
        ("PIXVERSE_API_KEY", "PixVerse"), ("LTX_API_KEY", "LTX (Lightricks)")]),
    # Vorlaeufig zum Testen (Wunsch ABI 2026-12-12): Langzeit-Token aus "claude setup-token", wirkt nur mit PCL_CLOUD_CLI=1
    ("AI subscriptions (test)", [("CLAUDE_CODE_OAUTH_TOKEN", "Claude subscription token (claude setup-token)")]),
    ("Telegram", [("TELEGRAM_BOT_TOKEN", "Bot token"), ("TELEGRAM_CHAT_ID", "Your chat ID"), ("TELEGRAM_CMD_CHAT_ID", "Second chat only for commands (optional)")]),
    ("Cloud upload", [("GITHUB_UPLOAD_TOKEN", "GitHub token"), ("GITHUB_UPLOAD_REPO", "GitHub repository (owner/repo)"),
                      ("GDRIVE_CLIENT_ID", "Google Drive client ID"), ("GDRIVE_CLIENT_SECRET", "Google Drive client secret"),
                      ("ONEDRIVE_CLIENT_ID", "OneDrive client ID")]),
    ("GitHub development", [("GITHUB_DEV_TOKEN", "GitHub token (fine-grained, one repository)"), ("GITHUB_DEV_REPO", "GitHub repository (owner/repo)")]),
    ("Company e-mail", [("MAIL_IMAP_HOST", "Incoming mail server (IMAP host)"), ("MAIL_IMAP_PORT", "IMAP port (993 or 143)"),
                        ("MAIL_IMAP_USER", "IMAP user name"), ("MAIL_IMAP_PASSWORD", "IMAP password"),
                        ("MAIL_SMTP_HOST", "Outgoing mail server (SMTP host)"), ("MAIL_SMTP_PORT", "SMTP port (587 or 465)"),
                        ("MAIL_SMTP_USER", "SMTP user name (empty = IMAP user)"), ("MAIL_SMTP_PASSWORD", "SMTP password (empty = IMAP password)"),
                        ("MAIL_FROM", "Sender address")]),
    ("E-mail printing", [("SMTP_HOST", "Mail server (SMTP host)"), ("SMTP_PORT", "Mail server port (587 or 465)"),
                         ("SMTP_USER", "Mail user name"), ("SMTP_PASSWORD", "Mail password"), ("SMTP_FROM", "Sender address")]),
]
NAMES = {n: lbl for _, items in GROUPS for n, lbl in items}
# Nicht geheime Auswahl, nur feste Werte (keine Adressen: sonst koennte man interne Dienste ansprechen)
CHOICES = {
    "IMAGE_PROVIDER": ("pollinations", "openai", "gemini", "openrouter", "nvidia", "cloudflare", "hf", "xai", "together", "deepinfra",
                       "fireworks", "recraft", "seedream", "minimax", "bfl", "ideogram", "stability", "runway", "luma", "dashscope",
                       "fal", "replicate", "higgsfield", "canva"),
    "TTS_ENGINE": ("auto", "piper", "espeak", "elevenlabs", "openai"),
    "AUDIO_PROVIDER": ("elevenlabs", "fal"),
    "AZURE_FOUNDRY_API_STYLE": ("openai", "anthropic"),  # openai = .../openai/v1, anthropic = Claude unter .../anthropic
}
VIDEO_CHOICES = ("gemini", "openai", "openrouter", "runway", "luma", "kling", "minimax", "wan", "seedance", "higgsfield", "fal", "replicate",
                 "xai", "vidu", "pixverse", "ltx")
# Modell je Bild-/Videoanbieter (Wunsch ABI 2026-12-12): Auswahl aus der Liste des Anbieters (medien_modelle.py) oder frei eingetippt.
MODEL_RE = re.compile(r"^@?[A-Za-z0-9][A-Za-z0-9._:/@+-]{0,199}$")


def image_model_name(prov):
    return "POLLINATIONS_MODEL" if prov == "pollinations" else f"{prov.upper()}_IMAGE_MODEL"


MODELS = {image_model_name(p): ("image", p) for p in CHOICES["IMAGE_PROVIDER"] if p != "canva"}  # Canva hat keine Modellwahl
MODELS.update({f"{p.upper()}_VIDEO_MODEL": ("video", p) for p in VIDEO_CHOICES})
MODELS.update({f"{p.upper()}_I2V_MODEL": ("video", p) for p in VIDEO_CHOICES})
def _platform_checks():
    """Adressen/Regionen nur in fester, gepruefter Form (kein Zugriff auf beliebige Hosts ueber das Schluesselfenster)."""
    import cloud_plattformen as CP

    def rx(pat, msg):
        def chk(v):
            if not pat.match(v):
                raise ValueError(msg)
        return chk

    return {"AWS_REGION": rx(CP.REGION_RE, "not an AWS region (e.g. us-east-1)"),
            "VERTEX_REGION": rx(CP.GCP_REGION_RE, "global or a region like europe-west4"),
            "VERTEX_PROJECT_ID": rx(CP.GCP_PROJECT_RE, "not a Google Cloud project ID"),
            "AZURE_FOUNDRY_RESOURCE": rx(CP.AZURE_RESOURCE_RE, "only the resource name, e.g. my-foundry")}


PLATFORM_CHECKS = _platform_checks()
RESTART = {"TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID", "TELEGRAM_CMD_CHAT_ID"}  # liest app.py nur beim Start
MAX_LEN = 4000


def tokens_dir():
    return Path(os.environ.get("PCL_TOKENS_DIR") or str(BASE / "tokens"))


def store_file():
    return tokens_dir() / "schluessel.json"


def cloud():
    return os.environ.get("PCL_CLOUD", "0") == "1"


class KeysError(Exception):
    pass


def _fernet():
    try:
        from cryptography.fernet import Fernet
    except ImportError:
        raise KeysError("The Python package 'cryptography' is missing (pip install cryptography).")
    sec = os.environ.get("PCL_SECRET_KEY", "").strip()
    if not sec:
        if cloud():
            raise KeysError("PCL_SECRET_KEY is missing (required in cloud mode, at least 32 characters).")
        f = tokens_dir() / ".schluessel-master"
        if not f.exists():
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(secrets.token_urlsafe(48), encoding="utf-8")
            try:
                os.chmod(f, 0o600)
            except OSError:
                pass
        sec = f.read_text(encoding="utf-8").strip()
    if len(sec) < 32:
        raise KeysError("PCL_SECRET_KEY is too short (at least 32 characters).")
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(b"hyperstead-keys-v1:" + sec.encode()).digest()))


def ready():
    """-> (ok, Fehlertext)"""
    try:
        _fernet()
        return True, ""
    except KeysError as e:
        return False, str(e)


def _read_raw():
    f = store_file()
    if not f.exists():
        return {}
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def load():
    """Alle gespeicherten Werte entschluesselt (Name -> Wert). Unlesbare Eintraege werden uebersprungen."""
    raw = _read_raw()
    if not raw:
        return {}
    fe = _fernet()
    out = {}
    for k, v in raw.items():
        if k not in NAMES and k not in CHOICES and k not in MODELS and k != "VIDEO_PROVIDER":
            continue
        try:
            out[k] = fe.decrypt(str(v).encode()).decode()
        except Exception:  # falscher Hauptschluessel oder beschaedigt
            continue
    return out


def apply():
    """Beim Start: gespeicherte Werte in die Umgebung (ueberschreiben .env). Fehler werden still uebergangen."""
    try:
        vals = load()
    except KeysError:
        return 0
    os.environ.update(vals)
    return len(vals)


LONG = {"VERTEX_SERVICE_ACCOUNT_KEY": 12000}  # Dienstkonto-JSON (auch als Base64) ist laenger als ein Schluessel


def check_value(name, value):
    value = str(value or "").strip()
    if name == "VERTEX_SERVICE_ACCOUNT_KEY":
        value = re.sub(r"[\r\n]+", " ", value)  # aus der Datei kopiert: Zeilenumbrueche zwischen den Feldern sind egal
    if len(value) > LONG.get(name, MAX_LEN) or re.search(r"[\r\n\x00]", value):
        raise KeysError(f"{name}: invalid value")
    if value and name in PLATFORM_CHECKS:
        try:
            PLATFORM_CHECKS[name](value)
        except Exception as e:
            raise KeysError(f"{name}: {e}")
    if name in CHOICES and value and value.lower() not in CHOICES[name]:
        raise KeysError(f"{name}: allowed are {', '.join(CHOICES[name])}")
    if name in MODELS and value and not MODEL_RE.match(value):
        raise KeysError(f"{name}: not a valid model name")
    if name == "VIDEO_PROVIDER" and value:
        bad = [p for p in re.split(r"[\s,;]+", value.lower()) if p and p not in VIDEO_CHOICES]
        if bad:
            raise KeysError(f"VIDEO_PROVIDER: unknown {', '.join(bad)}")
    return value.lower() if (name in CHOICES or name == "VIDEO_PROVIDER") else value


def save(changes):
    """changes: {Name: Wert}; leerer Wert = loeschen. -> Liste der geaenderten Namen."""
    if not isinstance(changes, dict):
        raise KeysError("invalid data")
    clean = {}
    for k, v in changes.items():
        if k not in NAMES and k not in CHOICES and k not in MODELS and k != "VIDEO_PROVIDER":
            raise KeysError(f"{k} cannot be set here")
        clean[k] = check_value(k, v)
    fe = _fernet()
    with _lock:
        raw = _read_raw()
        for k, v in clean.items():
            if v:
                raw[k] = fe.encrypt(v.encode()).decode()
                os.environ[k] = v
            else:
                if k in raw:
                    raw.pop(k)
                    os.environ.pop(k, None)
        f = store_file()
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_suffix(".tmp")
        tmp.write_text(json.dumps(raw, indent=1, sort_keys=True), encoding="utf-8")
        try:
            os.chmod(tmp, 0o600)
        except OSError:
            pass
        os.replace(tmp, f)
    return sorted(clean)


def status():
    """Fuer die Oberflaeche: nur ob gesetzt und woher, nie der Wert."""
    raw = _read_raw()

    def one(n):
        src = "saved" if n in raw else ("server" if os.environ.get(n, "").strip() else "")
        return {"name": n, "set": bool(src), "source": src}
    ok, err = ready()
    return {"ready": ok, "error": err, "cloud": cloud(), "restart": sorted(RESTART),
            "groups": [{"title": t, "keys": [dict(one(n), label=l) for n, l in items]} for t, items in GROUPS
                       if t != "Telegram" or os.environ.get("PCL_TELEGRAM", "0" if os.environ.get("PCL_CLOUD", "0") == "1" else "1").strip() == "1"],
            "choices": [dict(one(n), label=n, options=[x for x in o if x != "canva" or not cloud()], value=os.environ.get(n, "")) for n, o in CHOICES.items()]
            + [dict(one("VIDEO_PROVIDER"), label="VIDEO_PROVIDER", options=list(VIDEO_CHOICES), value=os.environ.get("VIDEO_PROVIDER", ""))],
            "models": [dict(one(n), kind=k, provider=p, value=os.environ.get(n, ""),
                            label=f"{'Image' if k == 'image' else ('Video, start image' if n.endswith('_I2V_MODEL') else 'Video')} model for {p}")
                       for n, (k, p) in MODELS.items()]}
