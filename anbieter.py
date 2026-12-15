"""Anbieterliste der KIs (reine Daten), gemeinsam fuer app.py und das Portal (Pruef-KIs im Design-Shop, Wunsch ABI 2026-12-13).
Wird von app.py NACH load_env() importiert, weil einige Eintraege (Cloudflare, Ollama) Umgebungswerte lesen."""
import os

# Alle Anbieter sprechen das OpenAI-kompatible Chat-Format.
# Modellnamen aendern sich oft -> im Agenten-Panel frei editierbar.
# "kind": openai = OpenAI-kompatibles Chat-Format, anthropic = native Claude-API. "models_url" = Liste der Modelle (live).
def _oa(label, base, key_env, model, kind="openai", models=None, key_alt=(), models_url=None, models_auth=None, not_chat=(),
        auth=None, models_prefix=None):
    """Eintrag fuer einen Online-Anbieter: base = Adresse ohne /chat/completions bzw. /v1/messages bzw. /responses.
    models_url = eigene Modellliste trotz fester `models` (die dann nur Ersatz sind), models_auth="bearer" = Bearer statt x-api-key."""
    url = {"anthropic": base + "/v1/messages", "responses": base + "/responses"}.get(kind, base + "/chat/completions")
    if not models_url:
        models_url = None if models else base + ("/v1/models" if kind == "anthropic" else "/models")
    cfg = {"label": label, "url": url, "models_url": models_url, "key_env": key_env, "model": model}
    if models_auth:
        cfg["models_auth"] = models_auth
    if not_chat:
        cfg["not_chat"] = tuple(not_chat)
    if auth:
        cfg["auth"] = auth  # bearer = Authorization: Bearer statt x-api-key (Anthropic-Format)
    if models_prefix:
        cfg["models_prefix"] = models_prefix  # Live-Liste nur mit diesem Anfang (CommandCode Claude: "claude-")
    if kind != "openai":
        cfg["kind"] = kind
    if models:
        cfg["models"] = list(models)
    if key_alt:
        cfg["key_alt"] = tuple(key_alt)
    return cfg


PROVIDERS = {
    "anthropic": {
        "label": "Claude (Anthropic API)",
        "kind": "anthropic",
        "url": "https://api.anthropic.com/v1/messages",
        "models_url": "https://api.anthropic.com/v1/models?limit=100",
        "key_env": "ANTHROPIC_API_KEY",
        "model": "claude-sonnet-5-5",
    },
    "openai": {
        "label": "ChatGPT (OpenAI API)",
        "url": "https://api.openai.com/v1/chat/completions",
        "models_url": "https://api.openai.com/v1/models",
        "key_env": "OPENAI_API_KEY",
        "model": "gpt-4o-mini",
    },
    "openrouter": {
        "label": "OpenRouter (many models, 1 key)",
        "url": "https://openrouter.ai/api/v1/chat/completions",
        "models_url": "https://openrouter.ai/api/v1/models",
        "key_env": "OPENROUTER_API_KEY",
        "model": "openrouter/free",  # waehlt selbst ein gerade verfuegbares Gratis-Modell
    },
    "groq": {
        "label": "Groq",
        "url": "https://api.groq.com/openai/v1/chat/completions",
        "models_url": "https://api.groq.com/openai/v1/models",
        "key_env": "GROQ_API_KEY",
        "model": "openai/gpt-oss-120b",
    },
    "gemini": {
        "label": "Gemini",
        "url": "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
        "models_url": "https://generativelanguage.googleapis.com/v1beta/openai/models",
        "models_native": "gemini",  # Liste per x-goog-api-key (app.GEMINI_MODELS_URL), geht auch mit "AQ."-Schluesseln
        "key_env": "GEMINI_API_KEY",
        "key_alt": ("GOOGLE_API_KEY",),
        "model": "gemini-3.1-flash-lite",
    },
    "deepseek": {
        "label": "DeepSeek",
        "url": "https://api.deepseek.com/chat/completions",
        "models_url": "https://api.deepseek.com/models",
        "key_env": "DEEPSEEK_API_KEY",
        "model": "deepseek-chat",
    },
    "qwen": {
        "label": "Qwen (DashScope)",
        "url": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1/chat/completions",
        "models_url": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1/models",
        "key_env": "QWEN_API_KEY",
        "key_alt": ("DASHSCOPE_API_KEY",),  # Hermes nennt den Schluessel DASHSCOPE_API_KEY
        "model": "qwen-plus",
    },
    "mistral": {
        "label": "Mistral AI",
        "url": "https://api.mistral.ai/v1/chat/completions",
        "models_url": "https://api.mistral.ai/v1/models",
        "key_env": "MISTRAL_API_KEY",
        "model": "mistral-small-latest",
    },
    "nvidia": {
        "label": "NVIDIA NIM (build.nvidia.com)",
        "url": "https://integrate.api.nvidia.com/v1/chat/completions",
        "models_url": "https://integrate.api.nvidia.com/v1/models",
        "key_env": "NVIDIA_API_KEY",
        "model": "meta/llama-3.3-70b-instruct",
    },
    "together": {
        "label": "Together AI",
        "url": "https://api.together.xyz/v1/chat/completions",
        "models_url": "https://api.together.xyz/v1/models",
        "key_env": "TOGETHER_API_KEY",
        "model": "meta-llama/Llama-3.3-70B-Instruct-Turbo",
    },
    "perplexity": {
        "label": "Perplexity (with web search)",
        "url": "https://api.perplexity.ai/chat/completions",
        "models_url": None,  # Perplexity hat keine Modellliste per API
        "models": ["sonar", "sonar-pro", "sonar-reasoning-pro", "sonar-deep-research"],
        "key_env": "PERPLEXITY_API_KEY",
        "model": "sonar",
    },
    "huggingface": {
        "label": "Hugging Face (Inference Router)",
        "url": "https://router.huggingface.co/v1/chat/completions",
        "models_url": "https://router.huggingface.co/v1/models",
        "key_env": "HF_TOKEN",
        "model": "meta-llama/Llama-3.3-70B-Instruct",
    },
    "cloudflare": {
        "label": "Cloudflare Workers AI",
        "url": f"https://api.cloudflare.com/client/v4/accounts/{os.environ.get('CF_ACCOUNT_ID', '').strip()}/ai/v1/chat/completions",
        "models_url": None,
        "models": ["@cf/meta/llama-3.3-70b-instruct-fp8-fast", "@cf/meta/llama-3.1-8b-instruct",
                   "@cf/qwen/qwen2.5-coder-32b-instruct", "@cf/mistralai/mistral-small-3.1-24b-instruct"],
        "key_env": "CF_API_TOKEN",
        "needs_env": "CF_ACCOUNT_ID",
        "model": "@cf/meta/llama-3.3-70b-instruct-fp8-fast",
    },
    # --- Weitere Online-Anbieter, die auch Hermes Agent (Nous Research) fuehrt (Wunsch ABI 2026-12-12).
    # Adressen, Schluesselnamen und API-Art aus hermes_cli/auth.py + plugins/model-providers (Stand 2026-12-12).
    # "key_alt" = weitere Schluesselnamen (wie bei Hermes), "kind": responses = OpenAI-Responses-API (/responses).
    "xai": _oa("xAI (Grok)", "https://api.x.ai/v1", "XAI_API_KEY", "grok-4.3"),
    "zai": _oa("Z.AI (GLM)", "https://api.z.ai/api/paas/v4", "GLM_API_KEY", "glm-5.3", key_alt=("ZAI_API_KEY", "Z_AI_API_KEY")),
    "kimi": _oa("Kimi / Moonshot", "https://api.moonshot.ai/v1", "KIMI_API_KEY", "kimi-k3", key_alt=("KIMI_CODING_API_KEY",)),
    "kimi_cn": _oa("Kimi / Moonshot (China)", "https://api.moonshot.cn/v1", "KIMI_CN_API_KEY", "kimi-k3"),
    # MiniMax: Modellliste im OpenAI-Format unter /v1/models mit Bearer (Wunsch ABI 2026-12-13), feste Liste nur als Ersatz
    "minimax": _oa("MiniMax", "https://api.minimax.io/anthropic", "MINIMAX_API_KEY", "MiniMax-M3", kind="anthropic",
                   models=["MiniMax-M4", "MiniMax-M3", "MiniMax-M3.1-Flash", "MiniMax-M2.7"],
                   models_url="https://api.minimax.io/v1/models", models_auth="bearer", not_chat=("hailuo", "video", "music")),
    "minimax_cn": _oa("MiniMax (China)", "https://api.minimaxi.com/anthropic", "MINIMAX_CN_API_KEY", "MiniMax-M3", kind="anthropic",
                      models=["MiniMax-M4", "MiniMax-M3", "MiniMax-M3.1-Flash", "MiniMax-M2.7"],
                      models_url="https://api.minimaxi.com/v1/models", models_auth="bearer", not_chat=("hailuo", "video", "music")),
    "alibaba_coding": _oa("Alibaba Cloud Coding Plan", "https://coding-intl.dashscope.aliyuncs.com/v1", "ALIBABA_CODING_PLAN_API_KEY",
                          "qwen3-coder-plus", key_alt=("DASHSCOPE_API_KEY",)),
    "stepfun": _oa("StepFun Step Plan", "https://api.stepfun.ai/step_plan/v1", "STEPFUN_API_KEY", "step-3.7-flash"),
    "xiaomi": _oa("Xiaomi MiMo", "https://api.xiaomimimo.com/v1", "XIAOMI_API_KEY", "mimo-v2.6-flash"),
    "tencent_tokenhub": _oa("Tencent TokenHub", "https://tokenhub.tencentmaas.com/v1", "TOKENHUB_API_KEY", "hy3"),
    "tencent_tokenplan": _oa("Tencent TokenPlan", "https://api.lkeap.cloud.tencent.com/plan/anthropic", "TOKENPLAN_API_KEY", "hy3",
                             kind="anthropic", models=["hy3", "hy3-preview"]),
    "nous": _oa("Nous Portal (API key)", "https://inference-api.nousresearch.com/v1", "NOUS_API_KEY", "Hermes-4-405B"),
    "fireworks": _oa("Fireworks AI", "https://api.fireworks.ai/inference/v1", "FIREWORKS_API_KEY",
                     "accounts/fireworks/models/glm-5p2"),
    "novita": _oa("NovitaAI", "https://api.novita.ai/openai/v1", "NOVITA_API_KEY", "moonshotai/kimi-k2.5"),
    "nebius": _oa("Nebius Token Factory", "https://api.tokenfactory.nebius.com/v1", "NEBIUS_API_KEY",
                  "meta-llama/Llama-3.3-70B-Instruct", key_alt=("NEBIUS_TOKEN_FACTORY_API_KEY",)),
    "deepinfra": _oa("DeepInfra", "https://api.deepinfra.com/v1/openai", "DEEPINFRA_API_KEY", "meta-llama/Llama-3.3-70B-Instruct"),
    "gmi": _oa("GMI Cloud", "https://api.gmi-serving.com/v1", "GMI_API_KEY", "deepseek-ai/DeepSeek-V3.2"),
    "arcee": _oa("Arcee AI", "https://api.arcee.ai/api/v1", "ARCEEAI_API_KEY", "trinity-mini"),
    "upstage": _oa("Upstage (Solar)", "https://api.upstage.ai/v1", "UPSTAGE_API_KEY", "solar-pro3"),
    "cohere": _oa("Cohere", "https://api.cohere.ai/compatibility/v1", "COHERE_API_KEY", "command-a-03-2025"),
    "ai_gateway": _oa("Vercel AI Gateway", "https://ai-gateway.vercel.sh/v1", "AI_GATEWAY_API_KEY", "openai/gpt-5.4-mini"),
    "kilocode": _oa("Kilo Code Gateway", "https://api.kilo.ai/api/gateway", "KILOCODE_API_KEY", "openai/gpt-5.4"),
    "opencode_zen": _oa("OpenCode Zen", "https://opencode.ai/zen/v1", "OPENCODE_ZEN_API_KEY", "kimi-k3"),
    "opencode_go": _oa("OpenCode Go", "https://opencode.ai/zen/go/v1", "OPENCODE_GO_API_KEY", "kimi-k3"),
    "commandcode": _oa("CommandCode", "https://api.commandcode.ai/provider/v1", "COMMANDCODE_API_KEY", "", key_alt=("CMD_API_KEY",)),
    "actual": _oa("Actual Computer (hosted)", "https://api.actual.inc/v1", "ACTUAL_API_KEY", ""),
    "ollama_cloud": _oa("Ollama Cloud (ollama.com)", "https://ollama.com/v1", "OLLAMA_API_KEY", "gpt-oss:120b"),
    "router": _oa("Ramp Router", "https://api.router.com/v1", "RAMP_ROUTER_API_KEY", "", kind="responses",
                  key_alt=("ROUTER_API_KEY",)),
    "meta": _oa("Meta Model API", "https://api.meta.ai/v1", "MODEL_API_KEY", "muse-spark", kind="responses",
                key_alt=("META_API_KEY", "META_MODEL_API_KEY")),
    # --- Nachtrag 2026-12-13 (Wunsch ABI: Hermes vollstaendig ohne lokale LLMs). Quelle: hermes-agent plugins/model-providers/
    # alibaba, alibaba-coding-plan, commandcode, bedrock, vertex, azure-foundry und hermes_cli/auth.py (_REGISTRY_ROWS), Stand 84f9ea8.
    "alibaba_cn": _oa("Qwen Cloud / DashScope (China)", "https://dashscope.aliyuncs.com/compatible-mode/v1", "DASHSCOPE_API_KEY",
                      "qwen3.6-plus"),
    # CommandCode mit Claude-Modellen ueber die Anthropic-Schnittstelle (Bearer), gleicher Schluessel wie "commandcode"
    "commandcode_anthropic": _oa("CommandCode (Claude)", "https://api.commandcode.ai/provider", "COMMANDCODE_API_KEY",
                                 "claude-sonnet-4-6", kind="anthropic", key_alt=("CMD_API_KEY",), auth="bearer",
                                 models=["claude-sonnet-4-6", "claude-opus-4-7", "claude-haiku-4-5-20251001"],
                                 models_url="https://api.commandcode.ai/provider/v1/models", models_auth="bearer",
                                 models_prefix="claude-"),
    # Cloud-Plattformen (cloud_plattformen.py). url = nur Anzeige, die echte Adresse entsteht je Aufruf aus Region/Projekt/Endpunkt.
    "bedrock": {
        "label": "AWS Bedrock", "kind": "bedrock", "url": "https://bedrock-runtime.amazonaws.com", "models_url": None,
        # Bedrock-API-Schluessel; sonst AWS_ACCESS_KEY_ID + AWS_SECRET_ACCESS_KEY (SigV4), Region AWS_REGION
        "key_env": "AWS_BEARER_TOKEN_BEDROCK", "model": "us.anthropic.claude-sonnet-5",
        "models": ["us.anthropic.claude-sonnet-5", "us.anthropic.claude-opus-5-5", "us.anthropic.claude-sonnet-4-6",
                   "us.anthropic.claude-opus-4-6-v1", "us.anthropic.claude-haiku-4-5-20251001-v1:0",
                   "us.anthropic.claude-sonnet-4-5-20250929-v1:0", "us.amazon.nova-pro-v1:0", "us.amazon.nova-lite-v1:0",
                   "us.amazon.nova-micro-v1:0", "deepseek.v3.2", "us.meta.llama4-maverick-17b-instruct-v1:0",
                   "us.meta.llama4-scout-17b-instruct-v1:0"],
    },
    "vertex": {
        "label": "Google Vertex AI", "auth": "vertex", "url": "https://aiplatform.googleapis.com", "models_url": None,
        "key_env": "VERTEX_SERVICE_ACCOUNT_KEY", "model": "google/gemini-3.8-flash",  # Projekt/Region: VERTEX_PROJECT_ID, VERTEX_REGION
        "models": ["google/gemini-3.8-flash", "google/gemini-4-neon", "google/gemini-4-hydrogen", "google/gemini-4-carbon",
                   "google/gemini-4-argon", "google/gemini-3.7-flash", "google/gemini-3.1-pro-preview", "google/gemini-3-pro-preview",
                   "google/gemini-3.6-flash", "google/gemini-3.5-flash", "google/gemini-3.5-flash-lite",
                   "google/gemini-3-flash-preview", "google/gemini-3.1-flash-lite"],
    },
    "azure": {
        "label": "Azure AI Foundry (model = deployment name)", "auth": "azure", "url": "https://ai.azure.com", "models_url": None,
        "key_env": "AZURE_FOUNDRY_API_KEY", "model": "",  # Endpunkt: AZURE_FOUNDRY_RESOURCE (+ _API_STYLE) oder AZURE_FOUNDRY_BASE_URL
    },
    "ollama": {
        "label": "Ollama (lokal)",
        "url": os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434/v1/chat/completions"),
        "models_url": os.environ.get("OLLAMA_URL", "http://127.0.0.1:11434/v1/chat/completions").replace("/chat/completions", "/models"),
        "key_env": None,
        "model": os.environ.get("OLLAMA_MODEL", "qwen2.5:3b"),
    },
    "claude_cli": {
        "label": "Claude (CLI, your subscription, temporary test)",
        "kind": "cli", "url": None, "key_env": None, "model": "",
        "bin": "claude", "cmd_env": "PCL_CLI_CLAUDE", "cmd": 'claude -p --tools "" --strict-mcp-config --no-session-persistence', "model_flag": "--model",
        "models": ["sonnet", "opus", "haiku"],
    },
    "codex_cli": {
        "label": "ChatGPT (Codex CLI, your subscription)",
        "kind": "cli", "url": None, "key_env": None, "model": "",
        "bin": "codex", "cmd_env": "PCL_CLI_CODEX", "cmd": "codex exec --skip-git-repo-check --ephemeral -", "model_flag": "-m", "model_pos": 2,
        "models": [],
    },
    "cli": {
        "label": "CLI-Agent (z.B. claude -p)",
        "url": None,
        "key_env": None,
        "model": "",
    },
    "mock": {"label": "Mock (Test, kostenlos)", "url": None, "key_env": None, "model": "mock"},
}
# Cloud-Version (Wunsch ABI 2026-12-12): nur Online-APIs, die auch Hermes Agent fuehrt. Keine lokalen Modelle (Ollama auf dem
# Server, LM Studio, vLLM, llama.cpp), keine Programme auf dem Server (CLI-Abos) und kein Cloudflare Workers AI (fuehrt Hermes nicht;
# Cloudflare bleibt nur als Bildanbieter). Die Eintraege bleiben fuer die lokale Version im Code.
# Die Claude-CLI bleibt vorerst zum Testen angeboten (Wunsch ABI 2026-12-12), laeuft aber nur mit PCL_CLOUD_CLI=1.
# Die Codex-CLI ist seit 2026-12-13 in der Cloud nicht mehr dabei (Wunsch ABI: nur Claude zum Testen).
# Abo-Plaene, deren Bedingungen Aufrufe aus Server-Anwendungen/Automatik verbieten (Wunsch ABI 2026-12-13: keine Abmahnung riskieren):
# Alibaba Coding Plan ("must not be used for API calls in automated scripts", help.aliyun.com/en/model-studio/coding-plan-faq),
# Tencent TokenPlan ("must not be used via API calls in automated scripts, custom application backends", tencentcloud.com/document/product/1300/81315),
# OpenCode Go ("designed for OpenCode and other coding agents", opencode.ai/docs/go). Lokal bleiben sie fuer den eigenen Gebrauch im Code.
CLOUD_PLAN_ONLY_TOOLS = ("alibaba_coding", "tencent_tokenplan", "opencode_go")
CLOUD_EXCLUDED = ("ollama", "cli", "codex_cli", "cloudflare") + CLOUD_PLAN_ONLY_TOOLS

