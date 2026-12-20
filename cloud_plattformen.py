"""KI ueber die grossen Cloud-Plattformen wie bei Hermes Agent (Wunsch ABI 2026-12-13): AWS Bedrock, Google Vertex AI, Azure AI Foundry.

Quellen (NousResearch/hermes-agent, Stand 2026-12-13):
- plugins/model-providers/bedrock, agent/bedrock_adapter.py: Converse-API, Anmeldung per AWS-Schluesselpaar oder
  Bedrock-API-Schluessel (AWS_BEARER_TOKEN_BEDROCK), Region AWS_REGION, keine Modellliste per REST.
- plugins/model-providers/vertex, agent/vertex_adapter.py: OpenAI-kompatibler Vertex-Endpunkt
  https://<region>-aiplatform.googleapis.com/v1beta1/projects/<p>/locations/<r>/endpoints/openapi (global = ohne Regionsvorsatz),
  Zugang = kurzlebiges OAuth2-Token aus einem Dienstkonto (Scope cloud-platform), Modelle mit Vorsatz google/.
- plugins/model-providers/azure-foundry, hermes_cli/azure_detect.py: Adresse des eigenen Foundry-Endpunkts + AZURE_FOUNDRY_API_KEY,
  Kopfzeilen api-key UND Authorization: Bearer.

Hier ohne boto3/google-auth: SigV4 und das Dienstkonto-JWT (RS256) rechnen wir selbst (nur hashlib/hmac/cryptography).
Alle Adressen werden aus festen Mustern gebaut bzw. streng geprueft (kein SSRF ueber Schluesselfelder).
"""
import base64
import datetime
import hashlib
import hmac
import json
import os
import re
import threading
import time
from urllib.parse import quote, urlparse

import requests

REGION_RE = re.compile(r"^[a-z]{2}(-[a-z]+)+-\d{1,2}$")          # AWS: us-east-1, eu-central-1, ap-southeast-2
GCP_REGION_RE = re.compile(r"^(global|[a-z]+-[a-z]+\d{1,2})$")    # Vertex: global, europe-west4, us-central1
GCP_PROJECT_RE = re.compile(r"^[a-z][a-z0-9-]{4,61}[a-z0-9]$")
MODEL_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/@+-]{0,199}$")
GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"           # fest, nie die token_uri aus der Datei
# Azure-Endpunkte (Foundry, Azure OpenAI, AI Services). Nur diese Hosts, nur https, ohne Port/Zugangsdaten.
AZURE_HOST_SUFFIXES = (".openai.azure.com", ".services.ai.azure.com", ".cognitiveservices.azure.com",
                       ".models.ai.azure.com", ".inference.ai.azure.com")
AZURE_RESOURCE_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,62}$")       # Ressourcenname (Cloud-Fenster: keine freien Adressen)
AZURE_ANTHROPIC_VERSION = "2025-04-15"  # wie hermes agent/anthropic_adapter.py fuer .../anthropic


class PlatformError(RuntimeError):
    pass


def _env(name, default=""):
    return (os.environ.get(name) or default).strip()


# ------------------------------------------------------------------ AWS Bedrock
def aws_region():
    r = _env("AWS_REGION") or _env("AWS_DEFAULT_REGION") or "us-east-1"
    if not REGION_RE.match(r):
        raise PlatformError(f"AWS_REGION “{r[:40]}” is not a valid AWS region (e.g. us-east-1).")
    return r


def aws_ready():
    return bool(_env("AWS_BEARER_TOKEN_BEDROCK") or (_env("AWS_ACCESS_KEY_ID") and _env("AWS_SECRET_ACCESS_KEY")))


def bedrock_url(model, region=None):
    if not MODEL_ID_RE.match(model or ""):
        raise PlatformError("Bedrock needs a model ID, e.g. us.anthropic.claude-sonnet-4-6.")
    return f"https://bedrock-runtime.{region or aws_region()}.amazonaws.com/model/{quote(model, safe='')}/converse"


def _hmac(key, msg):
    return hmac.new(key, msg.encode("utf-8"), hashlib.sha256).digest()


def sigv4_headers(method, url, body, region, service, access_key, secret_key, session_token="", now=None):
    """AWS Signature Version 4 (Kopfzeilen-Variante). body = bytes. Gibt die zu sendenden Kopfzeilen zurueck."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    amz_date = now.strftime("%Y%m%dT%H%M%SZ")
    day = now.strftime("%Y%m%d")
    u = urlparse(url)
    # Ausser S3 wird jeder Pfadteil fuer die kanonische Anfrage noch einmal kodiert (wie botocore)
    canon_uri = "/".join(quote(seg, safe="-_.~") for seg in (u.path or "/").split("/")) or "/"
    canon_qs = "&".join(sorted(f"{quote(k, safe='-_.~')}={quote(v, safe='-_.~')}" for k, _, v in
                               (p.partition("=") for p in u.query.split("&") if p)))
    payload_hash = hashlib.sha256(body or b"").hexdigest()
    hdrs = {"host": u.netloc, "x-amz-date": amz_date}
    if session_token:
        hdrs["x-amz-security-token"] = session_token
    signed = ";".join(sorted(hdrs))
    canon_headers = "".join(f"{k}:{hdrs[k].strip()}\n" for k in sorted(hdrs))
    canon_req = "\n".join([method, canon_uri, canon_qs, canon_headers, signed, payload_hash])
    scope = f"{day}/{region}/{service}/aws4_request"
    to_sign = "\n".join(["AWS4-HMAC-SHA256", amz_date, scope, hashlib.sha256(canon_req.encode()).hexdigest()])
    k = _hmac(_hmac(_hmac(_hmac(("AWS4" + secret_key).encode(), day), region), service), "aws4_request")
    sig = hmac.new(k, to_sign.encode(), hashlib.sha256).hexdigest()
    out = {"X-Amz-Date": amz_date, "Authorization":
           f"AWS4-HMAC-SHA256 Credential={access_key}/{scope}, SignedHeaders={signed}, Signature={sig}"}
    if session_token:
        out["X-Amz-Security-Token"] = session_token
    return out


def _data_url_image(url):
    m = re.match(r"^data:image/(png|jpe?g|gif|webp);base64,(.+)$", url or "", re.S)
    if not m:
        return None
    fmt = "jpeg" if m.group(1).startswith("jp") else m.group(1)
    return {"image": {"format": fmt, "source": {"bytes": m.group(2)}}}


def converse_body(messages, max_tokens, temperature=0.4):
    """Chat-Nachrichten (OpenAI-Form, evtl. mit image_url-Teilen) -> Bedrock-Converse-Body."""
    system = "\n\n".join(str(m["content"]) for m in messages if m["role"] == "system")
    out = []
    for m in messages:
        if m["role"] == "system":
            continue
        c = m["content"]
        if isinstance(c, list):
            parts = []
            for p in c:
                if p.get("type") == "text":
                    parts.append({"text": p.get("text", "") or " "})
                elif p.get("type") == "image_url":
                    img = _data_url_image((p.get("image_url") or {}).get("url", ""))
                    if img:
                        parts.append(img)
        else:
            parts = [{"text": str(c) or " "}]
        role = "assistant" if m["role"] == "assistant" else "user"
        if out and out[-1]["role"] == role:  # Converse verlangt abwechselnde Rollen
            out[-1]["content"] += parts
        else:
            out.append({"role": role, "content": parts})
    body = {"messages": out, "inferenceConfig": {"maxTokens": int(max_tokens), "temperature": temperature}}
    if system.strip():
        body["system"] = [{"text": system}]
    return body


def post_bedrock(key, model, messages, max_tokens):
    """key = Bedrock-API-Schluessel (Bearer) oder "sigv4" (AWS_ACCESS_KEY_ID/AWS_SECRET_ACCESS_KEY)."""
    region = aws_region()
    url = bedrock_url(model, region)
    data = json.dumps(converse_body(messages, max_tokens)).encode("utf-8")
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    if key == "sigv4":
        headers.update(sigv4_headers("POST", url, data, region, "bedrock", _env("AWS_ACCESS_KEY_ID"),
                                     _env("AWS_SECRET_ACCESS_KEY"), _env("AWS_SESSION_TOKEN")))
    else:
        headers["Authorization"] = f"Bearer {key}"
    return requests.post(url, data=data, headers=headers, timeout=300, allow_redirects=False)


def parse_converse(d):
    """-> (text, tokens, stop_reason)"""
    msg = ((d.get("output") or {}).get("message") or {})
    text = "".join(p.get("text", "") for p in (msg.get("content") or []) if isinstance(p, dict))
    u = d.get("usage") or {}
    tok = u.get("totalTokens") or ((u.get("inputTokens") or 0) + (u.get("outputTokens") or 0))
    return text, tok, d.get("stopReason")


# ------------------------------------------------------------------ Google Vertex AI
_vx_lock = threading.Lock()
_vx_cache = {}  # sha256(credentials) -> (token, ablauf)


def vertex_credentials():
    """Dienstkonto-JSON: VERTEX_SERVICE_ACCOUNT_KEY (Text oder Base64, auch aus dem 🔑-Fenster) oder lokal VERTEX_CREDENTIALS_PATH."""
    raw = _env("VERTEX_SERVICE_ACCOUNT_KEY")
    if not raw and _env("VERTEX_CREDENTIALS_PATH") and os.environ.get("PCL_CLOUD", "0") != "1":  # Dateipfad nur lokal, nie in der Cloud
        try:
            with open(_env("VERTEX_CREDENTIALS_PATH"), encoding="utf-8") as f:
                raw = f.read(64 * 1024)
        except OSError as e:
            raise PlatformError(f"VERTEX_CREDENTIALS_PATH cannot be read: {e}")
    if not raw:
        return None
    if not raw.lstrip().startswith("{"):
        try:
            raw = base64.b64decode(raw, validate=False).decode("utf-8")
        except (ValueError, UnicodeDecodeError):
            raise PlatformError("VERTEX_SERVICE_ACCOUNT_KEY is neither JSON nor Base64 JSON.")
    try:
        sa = json.loads(raw)
    except ValueError:
        raise PlatformError("VERTEX_SERVICE_ACCOUNT_KEY is not valid JSON (paste the whole service-account key file).")
    if not isinstance(sa, dict) or sa.get("type") != "service_account" or not sa.get("client_email") or not sa.get("private_key"):
        raise PlatformError("VERTEX_SERVICE_ACCOUNT_KEY must be a Google service-account key (type service_account).")
    return sa


def vertex_ready():
    return bool(_env("VERTEX_SERVICE_ACCOUNT_KEY") or (_env("VERTEX_CREDENTIALS_PATH") and os.environ.get("PCL_CLOUD", "0") != "1"))


def _b64url(b):
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def service_account_jwt(sa, now=None):
    """Signierte JWT-Anfrage (RS256) fuer das Token, Scope cloud-platform (wie hermes vertex_adapter)."""
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import padding
    now = int(now or time.time())
    head = {"alg": "RS256", "typ": "JWT"}
    if sa.get("private_key_id"):
        head["kid"] = sa["private_key_id"]
    claims = {"iss": sa["client_email"], "scope": "https://www.googleapis.com/auth/cloud-platform",
              "aud": GOOGLE_TOKEN_URL, "iat": now, "exp": now + 3600}
    signing = _b64url(json.dumps(head, separators=(",", ":")).encode()) + "." + _b64url(json.dumps(claims, separators=(",", ":")).encode())
    try:
        key = serialization.load_pem_private_key(sa["private_key"].encode(), password=None)
        sig = key.sign(signing.encode(), padding.PKCS1v15(), hashes.SHA256())
    except Exception as e:  # falscher Schluessel, abgeschnitten beim Einfuegen
        raise PlatformError(f"The private key in the service-account file cannot be read ({type(e).__name__}).")
    return signing + "." + _b64url(sig)


def vertex_token(sa):
    """Zugriffstoken (gecacht bis 5 Minuten vor Ablauf)."""
    ck = hashlib.sha256(json.dumps(sa, sort_keys=True).encode()).hexdigest()
    with _vx_lock:
        hit = _vx_cache.get(ck)
        if hit and hit[1] - 300 > time.time():
            return hit[0]
        r = requests.post(GOOGLE_TOKEN_URL, timeout=30, allow_redirects=False, data={
            "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion": service_account_jwt(sa)})
        if r.status_code != 200:
            raise PlatformError(f"Google sign-in for Vertex AI failed: HTTP {r.status_code}: {r.text[:200]}")
        d = r.json()
        tok = d.get("access_token")
        if not tok:
            raise PlatformError("Google sign-in for Vertex AI returned no access token.")
        _vx_cache[ck] = (tok, time.time() + int(d.get("expires_in") or 3600))
        return tok


def vertex_forget(sa):
    """Nach 401: Token verwerfen, beim naechsten Versuch neu holen (hermes macht das genauso)."""
    with _vx_lock:
        _vx_cache.pop(hashlib.sha256(json.dumps(sa, sort_keys=True).encode()).hexdigest(), None)


def vertex_base(sa):
    project = _env("VERTEX_PROJECT_ID") or str(sa.get("project_id") or "")
    region = _env("VERTEX_REGION", "global")
    if not GCP_PROJECT_RE.match(project):
        raise PlatformError("Vertex AI needs a Google Cloud project ID (VERTEX_PROJECT_ID or project_id in the key file).")
    if not GCP_REGION_RE.match(region):
        raise PlatformError(f"VERTEX_REGION “{region[:40]}” is not valid (global or e.g. europe-west4).")
    host = "aiplatform.googleapis.com" if region == "global" else f"{region}-aiplatform.googleapis.com"
    return f"https://{host}/v1beta1/projects/{project}/locations/{region}/endpoints/openapi"


def vertex_model(model):
    """Vertex verlangt den Vorsatz google/ (hermes model_setup_flows); ohne Vorsatz ergaenzen."""
    m = (model or "").strip()
    return m if "/" in m else "google/" + m


# ------------------------------------------------------------------ Azure AI Foundry
def azure_configured():
    return bool(_env("AZURE_FOUNDRY_BASE_URL") or _env("AZURE_FOUNDRY_RESOURCE"))


def azure_base():
    """Foundry-Adresse, nur https auf Azure-Hosts. -> (base, art) art = openai|anthropic.
    AZURE_FOUNDRY_BASE_URL (wie hermes, Betreiber-.env) oder im 🔑-Fenster nur Ressourcenname + Art (AZURE_FOUNDRY_RESOURCE/_API_STYLE)."""
    raw = _env("AZURE_FOUNDRY_BASE_URL").rstrip("/")
    if not raw and _env("AZURE_FOUNDRY_RESOURCE"):
        res = _env("AZURE_FOUNDRY_RESOURCE").lower()
        if not AZURE_RESOURCE_RE.match(res):
            raise PlatformError("AZURE_FOUNDRY_RESOURCE must be only the resource name, e.g. my-foundry.")
        raw = (f"https://{res}.services.ai.azure.com/anthropic" if _env("AZURE_FOUNDRY_API_STYLE").lower() == "anthropic"
               else f"https://{res}.openai.azure.com/openai/v1")
    if not raw:
        return None, None
    u = urlparse(raw)
    host = (u.hostname or "").lower()
    if (u.scheme != "https" or u.username or u.password or u.port not in (None, 443) or u.query or u.fragment
            or not any(host.endswith(s) and len(host) > len(s) for s in AZURE_HOST_SUFFIXES)):
        raise PlatformError("AZURE_FOUNDRY_BASE_URL must be your https Azure endpoint, e.g. "
                            "https://<resource>.openai.azure.com/openai/v1 or https://<resource>.services.ai.azure.com/anthropic")
    path = re.sub(r"/+", "/", u.path).rstrip("/")
    if ".." in path:
        raise PlatformError("AZURE_FOUNDRY_BASE_URL contains an invalid path.")
    kind = "anthropic" if path.lower().endswith("/anthropic") or path.lower().endswith("/anthropic/v1") else "openai"
    return f"https://{host}{path}", kind


def azure_urls():
    """-> (chat_url, models_url, art)"""
    base, kind = azure_base()
    if not base:
        raise PlatformError("AZURE_FOUNDRY_RESOURCE (or AZURE_FOUNDRY_BASE_URL) is missing.")
    if kind == "anthropic":
        b = re.sub(r"/v1$", "", base)
        return f"{b}/v1/messages?api-version={AZURE_ANTHROPIC_VERSION}", None, kind
    return base + "/chat/completions", base + "/models", kind


def azure_headers(key):
    return {"api-key": key, "Authorization": f"Bearer {key}"}
