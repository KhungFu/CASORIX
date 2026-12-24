"""Modelle der Bild- und Videoanbieter: live beim Anbieter abfragen, sonst bekannte Liste (Wunsch ABI 2026-12-12).

Der Kunde waehlt unter 🔑 API keys je Anbieter ein Modell aus der Liste (oder tippt einen Namen ein).
- Nur feste https-Adressen der Anbieter, keine Weiterleitungen, Antwort max. MAX_BYTES, Zeitlimit TIMEOUT.
- Modellnamen werden streng geprueft (NAME_RE), Liste max. MAX_MODELS, Zwischenspeicher CACHE_S je Anbieter + Schluessel.
- Wo der Anbieter keine Liste anbietet, gilt KNOWN (Stand 2026-12-12, von Hand gepflegt).
"""
import hashlib
import os
import re
import threading
import time

import requests

import higgsfield_modelle as HF

NAME_RE = re.compile(r"^@?[A-Za-z0-9][A-Za-z0-9._:/@+-]{0,199}$")  # @ vorn fuer Cloudflare (@cf/...)
MAX_MODELS = 400
MAX_BYTES = 8 * 1024 * 1024
TIMEOUT = 20
CACHE_S = 600
_cache = {}
_lock = threading.Lock()

# Bekannte Modelle (das erste ist der Standard im Code). Live-Listen kommen davor, doppelte fallen weg.
KNOWN = {
    "image": {
        "pollinations": ["black-forest-labs/flux.2-klein-4b", "google/gemini-2.5-flash-image"],
        "openai": ["gpt-image-1", "gpt-image-1-mini", "dall-e-3"],
        "gemini": ["gemini-2.5-flash-image", "gemini-nano-banana-2.1", "imagen-4.0-generate-001"],
        "openrouter": ["google/gemini-2.5-flash-image"],
        "nvidia": ["black-forest-labs/flux.1-schnell", "black-forest-labs/flux.1-kontext-dev"],
        "cloudflare": ["@cf/black-forest-labs/flux-2-klein-4b", "@cf/black-forest-labs/flux-1-schnell"],
        "hf": ["black-forest-labs/FLUX.1-schnell"],
        "xai": ["grok-imagine-image-2.0"],
        "higgsfield": HF.ids("image"),
        "together": ["black-forest-labs/FLUX.1-schnell"],
        "deepinfra": ["black-forest-labs/FLUX-1-schnell"],
        "fireworks": ["flux-1-schnell-fp8", "flux-1-dev-fp8", "flux-kontext-pro", "flux-kontext-max"],
        "recraft": ["recraftv3", "recraftv4_1", "recraftv4_1_pro", "recraftv4_1_utility", "recraftv2"],
        "seedream": ["seedream-4-0-250828"],
        "minimax": ["image-01"],
        "bfl": ["flux-2-pro", "flux-2-flex", "flux-kontext-pro", "flux-kontext-max", "flux-pro-1.1-ultra", "flux-pro-1.1"],
        "ideogram": ["ideogram-v3"],
        "stability": ["core", "ultra", "sd3"],
        "runway": ["gen4_image", "gen4_image_turbo"],
        "luma": ["photon-1", "photon-flash-1"],
        "dashscope": ["wan2.2-t2i-flash", "wan2.2-t2i-plus"],
        "fal": ["fal-ai/flux/schnell"],
        "replicate": ["black-forest-labs/flux-schnell"],
    },
    "video": {
        "gemini": ["gemini-omni-1.1-flash", "veo-3.1-generate-001", "veo-3.1-fast-generate-001"],
        "openai": ["sora-2", "sora-2-pro"],
        "openrouter": ["google/veo-3.1", "minimax/hailuo-3", "alibaba/wan-2.7", "bytedance/seedance-2.0"],
        "runway": ["gen4.5", "gen4_turbo", "veo3.1"],
        "luma": ["ray-2", "ray-flash-2"],
        "kling": ["kling-v2-5-turbo", "kling-v3", "kling-v3-omni", "kling-video-o1", "kling-v2-6", "kling-v2-1-master", "kling-v2-1"],
        "minimax": ["MiniMax-Hailuo-2.3", "MiniMax-Hailuo-02"],
        "wan": ["wan2.2-t2v-plus", "wan2.2-i2v-plus"],
        "seedance": ["dreamina-seedance-2-0-260128", "dreamina-seedance-2-5-flash-261115", "dreamina-seedance-2-0-fast-260128",
                     "dreamina-seedance-2-0-mini-260615", "seedance-1-0-pro-250528"],
        "higgsfield": HF.ids("video"),
        "fal": ["minimax/h3-max/text-to-video", "fal-ai/wan/v2.2-a14b/image-to-video", "fal-ai/veo3.1/fast"],
        "replicate": ["wan-video/wan-2.2-t2v-fast", "wan-video/wan-2.2-i2v-fast"],
        "xai": ["grok-imagine-video-1.5"],
        "vidu": ["viduq3-turbo", "viduq3-pro", "viduq2-pro"],
        "pixverse": ["v6-max", "v5"],
        "ltx": ["ltx-2-3-fast", "ltx-2-3-pro"],
    },
}
# Bildanbieter -> Schluessel (gleiche Namen wie agent_tools.IMAGE_MORE bzw. die alten Anbieter)
IMAGE_KEY = {"pollinations": "POLLINATIONS_API_KEY", "openai": "OPENAI_API_KEY", "gemini": "GEMINI_API_KEY",
             "openrouter": "OPENROUTER_API_KEY", "nvidia": "NVIDIA_API_KEY", "cloudflare": "CF_API_TOKEN", "hf": "HF_TOKEN",
             "xai": "XAI_API_KEY", "together": "TOGETHER_API_KEY", "deepinfra": "DEEPINFRA_API_KEY", "fireworks": "FIREWORKS_API_KEY",
             "recraft": "RECRAFT_API_KEY", "seedream": "ARK_API_KEY", "minimax": "MINIMAX_API_KEY", "bfl": "BFL_API_KEY",
             "ideogram": "IDEOGRAM_API_KEY", "stability": "STABILITY_API_KEY", "runway": "RUNWAYML_API_SECRET",
             "luma": "LUMAAI_API_KEY", "dashscope": "DASHSCOPE_API_KEY", "fal": "FAL_KEY", "replicate": "REPLICATE_API_TOKEN",
             "higgsfield": "HIGGSFIELD_API_KEY"}
VIDEO_KEY = {"gemini": "GEMINI_API_KEY", "openai": "OPENAI_API_KEY", "openrouter": "OPENROUTER_API_KEY",
             "runway": "RUNWAYML_API_SECRET", "luma": "LUMAAI_API_KEY", "kling": "KLING_ACCESS_KEY", "minimax": "MINIMAX_API_KEY",
             "wan": "DASHSCOPE_API_KEY", "seedance": "ARK_API_KEY", "higgsfield": "HIGGSFIELD_API_KEY", "fal": "FAL_KEY",
             "replicate": "REPLICATE_API_TOKEN", "xai": "XAI_API_KEY", "vidu": "VIDU_API_KEY", "pixverse": "PIXVERSE_API_KEY",
             "ltx": "LTX_API_KEY"}


class ModelsError(Exception):
    pass


def _key(name):
    return (os.environ.get(name) or "").split(",")[0].strip()


def _get(url, headers=None, params=None):
    """GET an eine feste Anbieter-Adresse: nur https, keine Weiterleitung, Groesse begrenzt."""
    if not url.startswith("https://"):
        raise ModelsError("only https")
    r = requests.get(url, headers=headers or {}, params=params, timeout=TIMEOUT, allow_redirects=False, stream=True)
    try:
        if r.status_code in (401, 403):
            raise ModelsError("key rejected")
        if r.status_code >= 300:
            raise ModelsError(f"HTTP {r.status_code}")
        buf = b""
        for chunk in r.iter_content(65536):
            buf += chunk
            if len(buf) > MAX_BYTES:
                raise ModelsError("answer too large")
    finally:
        r.close()
    import json
    try:
        return json.loads(buf.decode("utf-8", "replace"))
    except ValueError:
        raise ModelsError("answer is not JSON")


def _ids(items, field="id"):
    return [str(x.get(field) or "") for x in items if isinstance(x, dict)]


# --------------------------------------------------------------------------- Live-Abfragen je Anbieter
def _openai(kind, key):
    base = (os.environ.get("OPENAI_BASE_URL") or "https://api.openai.com/v1").rstrip("/")
    d = _get(base + "/models", {"Authorization": "Bearer " + key})
    pat = r"(gpt-image|dall-e|chatgpt-image)" if kind == "image" else r"sora"
    return [m for m in _ids(d.get("data") or []) if re.search(pat, m)]


def _gemini(kind, key):
    d = _get("https://generativelanguage.googleapis.com/v1beta/models", {"x-goog-api-key": key}, {"pageSize": 1000})
    names = [n.split("/", 1)[-1] for n in _ids(d.get("models") or [], "name")]
    pat = r"(image|imagen)" if kind == "image" else r"(veo|omni)"
    return [n for n in names if re.search(pat, n) and "embedding" not in n]


def _openrouter(kind, key):
    d = _get("https://openrouter.ai/api/v1/models", {"Authorization": "Bearer " + key} if key else {},
             {"output_modalities": kind})
    out = []
    for m in d.get("data") or []:
        mods = ((m.get("architecture") or {}).get("output_modalities") or []) if isinstance(m, dict) else []
        if kind in mods:
            out.append(str(m.get("id") or ""))
    return out


def _xai(kind, key):
    base = (os.environ.get("XAI_BASE_URL") or "https://api.x.ai/v1").rstrip("/")
    d = _get(f"{base}/{kind}-generation-models", {"Authorization": "Bearer " + key})
    return _ids(d.get("models") or d.get("data") or [])


def _together(kind, key):
    d = _get("https://api.together.xyz/v1/models", {"Authorization": "Bearer " + key})
    items = d if isinstance(d, list) else (d.get("data") or [])
    return [str(m.get("id") or "") for m in items if isinstance(m, dict) and m.get("type") == kind]


def _deepinfra(kind, key):
    d = _get("https://api.deepinfra.com/models/list", {"Authorization": "Bearer " + key})
    want = "text-to-image" if kind == "image" else "text-to-video"
    return [str(m.get("model_name") or "") for m in (d if isinstance(d, list) else []) if isinstance(m, dict) and m.get("type") == want]


def _fal(kind, key):
    out = []
    for cat in (("text-to-image", "image-to-image") if kind == "image" else ("text-to-video", "image-to-video")):
        cursor = ""
        for _ in range(3):  # fal erlaubt max. 100 je Seite
            params = {"category": cat, "limit": 100, "status": "active"}
            if cursor:
                params["cursor"] = cursor
            d = _get("https://api.fal.ai/v1/models", {"Authorization": "Key " + key} if key else {}, params)
            out += _ids(d.get("models") or [], "endpoint_id")
            cursor = str(d.get("next_cursor") or "") if d.get("has_more") else ""
            if not cursor:
                break
    return out


def _replicate(kind, key):
    d = _get(f"https://api.replicate.com/v1/collections/text-to-{kind}", {"Authorization": "Bearer " + key})
    return [f"{m.get('owner')}/{m.get('name')}" for m in d.get("models") or [] if isinstance(m, dict) and m.get("owner") and m.get("name")]


def _ark(kind, key):
    """BytePlus ModelArk (Seedance/Seedream): OpenAI-aehnliche Modellliste."""
    base = (os.environ.get("ARK_BASE_URL") or "https://ark.ap-southeast.bytepluses.com/api/v3").rstrip("/")
    d = _get(base + "/models", {"Authorization": "Bearer " + key})
    pat = r"seedream" if kind == "image" else r"seedance"
    return [m for m in _ids(d.get("data") or []) if re.search(pat, m)]


def _pollinations(kind, key):
    d = _get("https://gen.pollinations.ai/image/models", {"Authorization": "Bearer " + key} if key else {})
    items = d if isinstance(d, list) else (d.get("data") or d.get("models") or [])
    out = []
    for m in items:
        if isinstance(m, str):
            out.append(m)
        elif isinstance(m, dict):
            outs = m.get("output_modalities") or [m.get("category") or "image"]
            if kind in outs:
                out.append(str(m.get("id") or m.get("name") or ""))
    return out


def _spec_models(node, out):
    """Sammelt in einer OpenAPI-Beschreibung alle const/enum-Werte unter Eigenschaften namens "model"."""
    if isinstance(node, dict):
        props = node.get("properties")
        if isinstance(props, dict) and isinstance(props.get("model"), dict):
            _spec_values(props["model"], out)
        for v in node.values():
            _spec_models(v, out)
    elif isinstance(node, list):
        for v in node:
            _spec_models(v, out)


def _spec_values(node, out):
    if isinstance(node, dict):
        if isinstance(node.get("const"), str):
            out.append(node["const"])
        for v in node.get("enum") or []:
            if isinstance(v, str):
                out.append(v)
        for k in ("oneOf", "anyOf", "allOf"):
            for v in node.get(k) or []:
                _spec_values(v, out)


def _runway(kind, key):
    """Runway hat keine Modellliste, aber eine oeffentliche OpenAPI-Beschreibung mit allen Modellnamen je Endpunkt."""
    d = _get("https://docs.dev.runwayml.com/openapi.json")
    paths = d.get("paths") or {}
    out = []
    for p in (("/v1/text_to_image",) if kind == "image" else ("/v1/text_to_video", "/v1/image_to_video")):
        body = (((paths.get(p) or {}).get("post") or {}).get("requestBody") or {})
        _spec_models(body, out)
    return out


def _bfl(kind, key):
    """Black Forest Labs: jedes Modell ist ein eigener Endpunkt /v1/<modell> in der oeffentlichen OpenAPI-Beschreibung."""
    d = _get("https://api.bfl.ai/openapi.json")
    out = []
    for p, ops in (d.get("paths") or {}).items():
        name = p[4:] if p.startswith("/v1/") else ""
        if (name.startswith("flux-") and "/" not in name and isinstance(ops, dict) and "post" in ops
                and not re.search(r"video|fill|expand|finetun|tools", name)):
            out.append(name)
    return sorted(out, reverse=True)


def _cloudflare(kind, key):
    acc = (os.environ.get("CF_ACCOUNT_ID") or "").strip()
    if not re.fullmatch(r"[0-9a-fA-F]{32}", acc):
        raise ModelsError("CF_ACCOUNT_ID is missing")
    d = _get(f"https://api.cloudflare.com/client/v4/accounts/{acc}/ai/models/search",
             {"Authorization": "Bearer " + key}, {"task": "Text-to-Image", "per_page": 100})
    return _ids(d.get("result") or [], "name")


def _hf(kind, key):
    sub = (os.environ.get("HF_IMAGE_PROVIDER") or "hf-inference").strip().strip("/") or "hf-inference"
    if not re.fullmatch(r"[a-z0-9-]{1,40}", sub):
        raise ModelsError("HF_IMAGE_PROVIDER is not valid")
    d = _get("https://huggingface.co/api/models", {"Authorization": "Bearer " + key} if key else {},
             {"inference_provider": sub, "pipeline_tag": "text-to-image", "sort": "trendingScore", "limit": 200})
    return _ids(d if isinstance(d, list) else [])


def _fireworks(kind, key):
    out, token = [], ""
    for _ in range(5):  # max. 1000 Eintraege
        params = {"pageSize": 200}
        if token:
            params["pageToken"] = token
        d = _get("https://api.fireworks.ai/v1/accounts/fireworks/models", {"Authorization": "Bearer " + key}, params)
        for n in _ids(d.get("models") or [], "name"):
            short = n.rsplit("/", 1)[-1]
            if re.search(r"flux|stable-diffusion|sdxl|playground|kontext|japanese-stable", short):
                out.append(short)
        token = str(d.get("nextPageToken") or "")
        if not token:
            break
    return out


def _dashscope(kind, key):
    base = (os.environ.get("DASHSCOPE_BASE_URL") or "https://dashscope-intl.aliyuncs.com").rstrip("/")
    d = _get(base + "/compatible-mode/v1/models", {"Authorization": "Bearer " + key})
    pat = r"(t2i|text2image|qwen-image|wanx.*image)" if kind == "image" else r"(t2v|i2v|wanx.*video)"
    return [m for m in _ids(d.get("data") or []) if re.search(pat, m)]


def _minimax(kind, key):
    base = (os.environ.get("MINIMAX_BASE_URL") or "https://api.minimax.io").rstrip("/")
    d = _get(base + "/v1/models", {"Authorization": "Bearer " + key})
    pat = r"image" if kind == "image" else r"(hailuo|video)"
    return [m for m in _ids(d.get("data") or []) if re.search(pat, m, re.I)]


# (Art, Anbieter) -> Abfrage; True = geht auch ohne Schluessel
LIVE = {
    ("image", "openai"): (_openai, False), ("video", "openai"): (_openai, False),
    ("image", "gemini"): (_gemini, False), ("video", "gemini"): (_gemini, False),
    ("image", "openrouter"): (_openrouter, True), ("video", "openrouter"): (_openrouter, True),
    ("image", "xai"): (_xai, False), ("video", "xai"): (_xai, False),
    ("image", "together"): (_together, False),
    ("image", "deepinfra"): (_deepinfra, False),
    ("image", "fal"): (_fal, True), ("video", "fal"): (_fal, True),
    ("image", "replicate"): (_replicate, False), ("video", "replicate"): (_replicate, False),
    ("image", "seedream"): (_ark, False), ("video", "seedance"): (_ark, False),
    ("image", "pollinations"): (_pollinations, True),
    ("image", "runway"): (_runway, True), ("video", "runway"): (_runway, True),
    ("image", "bfl"): (_bfl, True),
    ("image", "cloudflare"): (_cloudflare, False),
    ("image", "hf"): (_hf, True),
    ("image", "fireworks"): (_fireworks, False),
    ("image", "dashscope"): (_dashscope, False), ("video", "wan"): (_dashscope, False),
    ("image", "minimax"): (_minimax, False), ("video", "minimax"): (_minimax, False),
}
# Ohne Modellliste und ohne oeffentliche Beschreibung (Stand 2026-12-12): nur KNOWN + Betreiber-Datei.
NO_LIST = ("nvidia", "recraft", "ideogram", "stability", "luma", "kling", "higgsfield", "vidu", "pixverse", "ltx")


def extra_models(kind, prov):
    """Vom Betreiber gepflegte Zusatzliste PCL_MEDIA_MODELS_FILE (JSON {"image": {"luma": [...]}, "video": {...}}), max. 1 MB."""
    path = (os.environ.get("PCL_MEDIA_MODELS_FILE") or "").strip()
    if not path:
        return []
    try:
        st = os.stat(path)
        if st.st_size > 1024 * 1024:
            return []
        ck = ("file", path, st.st_mtime, st.st_size)
        with _lock:
            data = _cache.get(ck)
        if data is None:
            import json
            with open(path, encoding="utf-8") as fh:
                data = json.load(fh)
            with _lock:
                _cache[ck] = data
        names = ((data or {}).get(kind) or {}).get(prov) or []
        return [str(n) for n in names] if isinstance(names, list) else []
    except (OSError, ValueError, AttributeError):
        return []


def clean(names):
    out, seen = [], set()
    for n in names:
        n = str(n or "").strip()
        if n and NAME_RE.match(n) and n not in seen:
            seen.add(n)
            out.append(n)
        if len(out) >= MAX_MODELS:
            break
    return out


def models(kind, prov):
    """-> {"models": [...], "live": bool, "default": str, "note": str}. Live-Liste zuerst, dann bekannte Modelle."""
    if kind not in KNOWN or prov not in KNOWN[kind]:
        raise ModelsError("unknown provider")
    known = KNOWN[kind][prov]
    keyname = (IMAGE_KEY if kind == "image" else VIDEO_KEY).get(prov, "")
    key = _key(keyname) if keyname else ""
    live, note = [], ""
    fn = LIVE.get((kind, prov))
    if not fn:
        note = "This provider has no model list API, known models are shown."
    elif not key and not fn[1]:
        note = f"Enter {keyname} first to load the provider's current models."
    else:
        ctx = "|".join([key, os.environ.get("CF_ACCOUNT_ID", ""), os.environ.get("HF_IMAGE_PROVIDER", ""),
                        os.environ.get("DASHSCOPE_BASE_URL", ""), os.environ.get("MINIMAX_BASE_URL", "")])
        ck = (kind, prov, hashlib.sha256(ctx.encode()).hexdigest()[:16])
        with _lock:
            hit = _cache.get(ck)
        if hit and time.time() - hit[0] < CACHE_S:
            live = hit[1]
            if not live:
                note = "The provider's list had no matching models, known models are shown."
        else:
            try:
                live = clean(fn[0](kind, key))
                with _lock:
                    _cache[ck] = (time.time(), live)
            except (ModelsError, requests.RequestException, ValueError, AttributeError, TypeError) as e:
                note = f"Could not load the list from the provider ({str(e)[:120]}), known models are shown."
            else:
                if not live:
                    note = "The provider's list had no matching models, known models are shown."
    return {"models": clean(live + extra_models(kind, prov) + known), "live": bool(live), "default": known[0], "note": note}
