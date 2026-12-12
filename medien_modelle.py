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

NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/@+-]{0,199}$")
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
        "together": ["black-forest-labs/FLUX.1-schnell"],
        "deepinfra": ["black-forest-labs/FLUX-1-schnell"],
        "fireworks": ["flux-1-schnell-fp8", "flux-1-dev-fp8", "flux-kontext-pro", "flux-kontext-max"],
        "recraft": ["recraftv3", "recraftv2"],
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
        "kling": ["kling-v2-5-turbo", "kling-v2-1-master", "kling-v2-1"],
        "minimax": ["MiniMax-Hailuo-2.3", "MiniMax-Hailuo-02"],
        "wan": ["wan2.2-t2v-plus", "wan2.2-i2v-plus"],
        "seedance": ["dreamina-seedance-2-0-260128", "dreamina-seedance-2-5-flash-261115", "dreamina-seedance-2-0-fast-260128",
                     "dreamina-seedance-2-0-mini-260615", "seedance-1-0-pro-250528"],
        "higgsfield": ["minimax/h3/text-to-video", "minimax/h3/image-to-video"],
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
             "luma": "LUMAAI_API_KEY", "dashscope": "DASHSCOPE_API_KEY", "fal": "FAL_KEY", "replicate": "REPLICATE_API_TOKEN"}
VIDEO_KEY = {"gemini": "GEMINI_API_KEY", "openai": "OPENAI_API_KEY", "openrouter": "OPENROUTER_API_KEY",
             "runway": "RUNWAYML_API_SECRET", "luma": "LUMAAI_API_KEY", "kling": "KLING_ACCESS_KEY", "minimax": "MINIMAX_API_KEY",
             "wan": "DASHSCOPE_API_KEY", "seedance": "ARK_API_KEY", "higgsfield": "HIGGSFIELD_API_KEY_ID", "fal": "FAL_KEY",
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
        d = _get("https://api.fal.ai/v1/models", {"Authorization": "Key " + key} if key else {},
                 {"category": cat, "limit": 200, "status": "active"})
        out += _ids(d.get("models") or [], "endpoint_id")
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
            outs = m.get("output_modalities") or ["image"]
            if kind in outs:
                out.append(str(m.get("id") or m.get("name") or ""))
    return out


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
}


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
        ck = (kind, prov, hashlib.sha256(key.encode()).hexdigest()[:16])
        with _lock:
            hit = _cache.get(ck)
        if hit and time.time() - hit[0] < CACHE_S:
            live = hit[1]
        else:
            try:
                live = clean(fn[0](kind, key))
                with _lock:
                    _cache[ck] = (time.time(), live)
            except (ModelsError, requests.RequestException, ValueError, AttributeError, TypeError) as e:
                note = f"Could not load the list from the provider ({str(e)[:120]}), known models are shown."
    return {"models": clean(live + known), "live": bool(live), "default": known[0], "note": note}
