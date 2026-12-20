"""AWS Bedrock, Google Vertex AI, Azure AI Foundry und Alibaba-/CommandCode-Varianten wie bei Hermes Agent (Wunsch ABI 2026-12-13).
Nur gegen nachgebaute Antworten getestet, echte Schluessel gab es nicht."""
import base64
import datetime
import json

import pytest

import app as A
import cloud_plattformen as CP
import schluessel as KS

NEU = ("alibaba_cn", "commandcode_anthropic",
       "bedrock", "vertex", "azure")
AGENT = {"model": "", "id": 0, "name": "T", "perms": "{}"}
PLATFORM_ENV = ("AWS_BEARER_TOKEN_BEDROCK", "AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_SESSION_TOKEN", "AWS_REGION",
                "AWS_DEFAULT_REGION", "VERTEX_SERVICE_ACCOUNT_KEY", "VERTEX_CREDENTIALS_PATH", "VERTEX_PROJECT_ID", "VERTEX_REGION",
                "AZURE_FOUNDRY_API_KEY", "AZURE_FOUNDRY_BASE_URL",
                "AZURE_FOUNDRY_RESOURCE", "AZURE_FOUNDRY_API_STYLE")


@pytest.fixture(autouse=True)
def leer(monkeypatch):
    for n in PLATFORM_ENV:
        monkeypatch.delenv(n, raising=False)
    CP._vx_cache.clear()


class R:
    def __init__(self, body, status=200):
        self.status_code, self._b, self.text, self.headers = status, body, json.dumps(body), {}

    def json(self):
        return self._b


def test_neue_anbieter_angeboten_mit_schluessel_im_fenster():
    for pid in NEU:
        cfg = A.PROVIDERS[pid]
        assert cfg["url"].startswith("https://") and cfg["key_env"] in KS.NAMES, pid
        assert A.provider_offered(pid)
    for n in ("AWS_ACCESS_KEY_ID", "AWS_SECRET_ACCESS_KEY", "AWS_REGION", "VERTEX_PROJECT_ID", "VERTEX_REGION",
              "AZURE_FOUNDRY_RESOURCE"):
        assert n in KS.NAMES


def test_sigv4_wie_botocore():
    # Wert einmal mit botocore 1.x (SigV4Auth) berechnet: gleiche Anfrage, gleicher Zeitpunkt
    now = datetime.datetime(2026, 12, 13, 8, 0, 0, tzinfo=datetime.timezone.utc)
    url = CP.bedrock_url("us.anthropic.claude-haiku-4-5-20251001-v1:0", "eu-central-1")
    assert url.endswith("/model/us.anthropic.claude-haiku-4-5-20251001-v1%3A0/converse")
    h = CP.sigv4_headers("POST", url, b'{"messages":[{"x":1}]}', "eu-central-1", "bedrock", "AKIDEXAMPLE",
                         "wJalrXUtnFEMI/K7MDENG+bPxRfiCYEXAMPLEKEY", now=now)
    assert h["Authorization"].endswith("Signature=b49b8e8e0368b147d57a0cf7fc4e9db2cf018c85c03fd9be478693244c4e97fc")
    assert h["X-Amz-Date"] == "20261213T080000Z"


def test_bedrock_api_schluessel_und_schluesselpaar(monkeypatch):
    assert not A.provider_configured("bedrock")
    seen = []

    def post(url, data=None, headers=None, **kw):
        seen.append((url, headers, json.loads(data)))
        return R({"output": {"message": {"role": "assistant", "content": [{"text": "hello"}]}}, "stopReason": "end_turn",
                  "usage": {"inputTokens": 4, "outputTokens": 2, "totalTokens": 6}})
    monkeypatch.setattr(CP.requests, "post", post)
    monkeypatch.setenv("AWS_BEARER_TOKEN_BEDROCK", "brk")
    monkeypatch.setenv("AWS_REGION", "eu-west-1")
    msgs = [{"role": "system", "content": "Be short."}, {"role": "user", "content": "Hi"}, {"role": "user", "content": "again"}]
    assert A._call_llm(dict(AGENT, provider="bedrock"), msgs) == ("hello", 6)
    url, headers, body = seen[-1]
    assert url == "https://bedrock-runtime.eu-west-1.amazonaws.com/model/us.anthropic.claude-sonnet-5/converse"
    assert headers["Authorization"] == "Bearer brk"
    assert body["system"] == [{"text": "Be short."}]
    assert body["messages"] == [{"role": "user", "content": [{"text": "Hi"}, {"text": "again"}]}]  # Rollen zusammengelegt
    monkeypatch.delenv("AWS_BEARER_TOKEN_BEDROCK")
    assert not A.provider_configured("bedrock")
    monkeypatch.setenv("AWS_ACCESS_KEY_ID", "AKID")
    monkeypatch.setenv("AWS_SECRET_ACCESS_KEY", "secret")
    assert A.provider_configured("bedrock")
    A._call_llm(dict(AGENT, provider="bedrock", model="amazon.nova-pro-v1:0"), msgs)
    assert seen[-1][1]["Authorization"].startswith("AWS4-HMAC-SHA256 Credential=AKID/")
    assert "%3A0/converse" in seen[-1][0]
    monkeypatch.setenv("AWS_REGION", "evil.example.com#")
    with pytest.raises(RuntimeError):
        A._call_llm(dict(AGENT, provider="bedrock"), msgs)


def test_bedrock_bilder():
    body = CP.converse_body(A._with_images({"label": "x"}, [{"role": "user", "content": "look"}], [("image/png", "QUJD")]), 100)
    assert body["messages"][0]["content"][1] == {"image": {"format": "png", "source": {"bytes": "QUJD"}}}


def _sa():
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    k = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    pem = k.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()).decode()
    return k, {"type": "service_account", "project_id": "my-proj-123", "private_key_id": "kid1", "private_key": pem,
               "client_email": "bot@my-proj-123.iam.gserviceaccount.com", "token_uri": "https://evil.example/token"}


def test_vertex_dienstkonto_token_und_adresse(monkeypatch):
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import padding
    key, sa = _sa()
    assert not A.provider_configured("vertex")
    # aus der Datei kopiert, auch mit Zeilenumbruechen; Base64 geht ebenso
    monkeypatch.setenv("VERTEX_SERVICE_ACCOUNT_KEY", KS.check_value("VERTEX_SERVICE_ACCOUNT_KEY", json.dumps(sa, indent=2)))
    assert A.provider_configured("vertex")
    calls = []

    def post(url, headers=None, json=None, data=None, **kw):
        calls.append(url)
        if url == CP.GOOGLE_TOKEN_URL:
            head, claims, sig = data["assertion"].split(".")
            pad = lambda s: base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))
            key.public_key().verify(pad(sig), f"{head}.{claims}".encode(), padding.PKCS1v15(), hashes.SHA256())
            c = __import__("json").loads(pad(claims))
            assert c["scope"] == "https://www.googleapis.com/auth/cloud-platform" and c["iss"] == sa["client_email"]
            return R({"access_token": f"tok{len(calls)}", "expires_in": 3600})
        if headers["Authorization"] == "Bearer tok1" and len(calls) == 2:
            return R({"error": "expired"}, 401)  # einmal abgelaufen -> neues Token
        calls.append(json["model"])
        return R({"choices": [{"message": {"content": "vx"}, "finish_reason": "stop"}], "usage": {"total_tokens": 5}})
    monkeypatch.setattr(A.requests, "post", post)
    monkeypatch.setattr(CP.requests, "post", post)
    assert A._call_llm(dict(AGENT, provider="vertex", model="gemini-3.8-flash"), [{"role": "user", "content": "x"}])[0] == "vx"
    assert "https://evil.example/token" not in calls  # token_uri aus der Datei wird nie benutzt
    assert calls.count(CP.GOOGLE_TOKEN_URL) == 2 and calls[-1] == "google/gemini-3.8-flash"
    assert ("https://aiplatform.googleapis.com/v1beta1/projects/my-proj-123/locations/global/endpoints/openapi/chat/completions"
            in calls)
    monkeypatch.setenv("VERTEX_REGION", "europe-west4")
    monkeypatch.setenv("VERTEX_SERVICE_ACCOUNT_KEY", base64.b64encode(json.dumps(sa).encode()).decode())
    assert A._platform_cfg(A.PROVIDERS["vertex"])["url"].startswith(
        "https://europe-west4-aiplatform.googleapis.com/v1beta1/projects/my-proj-123/locations/europe-west4/")
    monkeypatch.setenv("VERTEX_REGION", "x.evil.com/")
    with pytest.raises(RuntimeError):
        A._platform_cfg(A.PROVIDERS["vertex"])


def test_vertex_pfad_nur_lokal(monkeypatch, tmp_path):
    _, sa = _sa()
    f = tmp_path / "sa.json"
    f.write_text(json.dumps(sa))
    monkeypatch.setenv("VERTEX_CREDENTIALS_PATH", str(f))
    assert A.provider_configured("vertex") and CP.vertex_credentials()["project_id"] == "my-proj-123"
    monkeypatch.setenv("PCL_CLOUD", "1")
    assert not CP.vertex_ready() and CP.vertex_credentials() is None


def test_azure_nur_azure_adressen(monkeypatch):
    monkeypatch.setenv("AZURE_FOUNDRY_API_KEY", "az")
    assert not A.provider_configured("azure")
    for bad in ("http://r.openai.azure.com/openai/v1", "https://openai.azure.com", "https://r.openai.azure.com.evil.com/v1",
                "https://user:pw@r.openai.azure.com/openai/v1", "https://r.openai.azure.com:8443/openai/v1",
                "https://127.0.0.1/openai/v1"):
        monkeypatch.setenv("AZURE_FOUNDRY_BASE_URL", bad)  # Betreiber-.env: auch dort nur Azure-Adressen
        with pytest.raises(CP.PlatformError):
            CP.azure_base()
    monkeypatch.delenv("AZURE_FOUNDRY_BASE_URL")
    for bad in ("evil.com/x", "a.b", "https://x", "my res"):  # 🔑-Fenster: nur der Ressourcenname
        with pytest.raises(KS.KeysError):
            KS.check_value("AZURE_FOUNDRY_RESOURCE", bad)
    monkeypatch.setenv("AZURE_FOUNDRY_RESOURCE", "myres")
    assert A.provider_configured("azure")
    assert CP.azure_base() == ("https://myres.openai.azure.com/openai/v1", "openai")
    monkeypatch.setenv("AZURE_FOUNDRY_API_STYLE", "anthropic")
    assert CP.azure_base() == ("https://myres.services.ai.azure.com/anthropic", "anthropic")
    monkeypatch.delenv("AZURE_FOUNDRY_RESOURCE")
    monkeypatch.setenv("AZURE_FOUNDRY_BASE_URL", "https://myres.openai.azure.com/openai/v1/")
    seen = {}

    def post(url, headers=None, json=None, **kw):
        seen.update(url=url, headers=headers, model=json["model"], redirects=kw.get("allow_redirects"))
        if url.endswith("/v1/messages?api-version=2025-04-15"):
            return R({"content": [{"type": "text", "text": "claude"}], "usage": {"input_tokens": 1, "output_tokens": 1}})
        return R({"choices": [{"message": {"content": "gpt"}, "finish_reason": "stop"}], "usage": {"total_tokens": 2}})
    monkeypatch.setattr(A.requests, "post", post)
    assert A._call_llm(dict(AGENT, provider="azure", model="my-deploy"), [{"role": "user", "content": "x"}])[0] == "gpt"
    assert seen["url"] == "https://myres.openai.azure.com/openai/v1/chat/completions" and seen["model"] == "my-deploy"
    assert seen["headers"]["api-key"] == "az" and seen["headers"]["Authorization"] == "Bearer az" and seen["redirects"] is False
    monkeypatch.setenv("AZURE_FOUNDRY_BASE_URL", "https://myres.services.ai.azure.com/anthropic")
    assert A._call_llm(dict(AGENT, provider="azure", model="claude-x"), [{"role": "user", "content": "x"}])[0] == "claude"
    assert seen["url"] == "https://myres.services.ai.azure.com/anthropic/v1/messages?api-version=2025-04-15"
    assert "x-api-key" not in seen["headers"] and seen["headers"]["api-key"] == "az"
    got = {}
    monkeypatch.setenv("AZURE_FOUNDRY_BASE_URL", "https://myres.openai.azure.com/openai/v1")
    monkeypatch.setattr(A.requests, "get", lambda url, headers=None, **kw: got.update(url=url, h=headers) or
                        R({"data": [{"id": "my-deploy"}, {"id": "text-embedding-3"}]}))
    A._models_cache.pop("azure", None)
    r = A.list_models("azure", force=True)
    assert r["live"] and r["models"] == ["my-deploy"] and got["url"] == "https://myres.openai.azure.com/openai/v1/models"
    assert got["h"]["api-key"] == "az"
    A._models_cache.pop("azure", None)


def test_azure_cloud_nur_oeffentliche_ziele(monkeypatch):
    monkeypatch.setattr(A, "CLOUD", True)
    monkeypatch.setenv("AZURE_FOUNDRY_API_KEY", "az")
    monkeypatch.setenv("AZURE_FOUNDRY_BASE_URL", "https://myres.openai.azure.com/openai/v1")

    def privat(host):
        raise A.tools.ToolError("Access to local/private addresses is blocked")
    monkeypatch.setattr(A.tools, "check_public", privat)
    with pytest.raises(RuntimeError, match="private"):
        A._call_llm(dict(AGENT, provider="azure", model="d"), [{"role": "user", "content": "x"}])


def test_commandcode_claude_bearer_und_nur_claude_modelle(monkeypatch):
    monkeypatch.setenv("COMMANDCODE_API_KEY", "cc")
    seen = {}

    def post(url, headers=None, json=None, **kw):
        seen.update(url=url, headers=headers)
        return R({"content": [{"type": "text", "text": "ok"}], "usage": {"input_tokens": 1, "output_tokens": 1}})
    monkeypatch.setattr(A.requests, "post", post)
    assert A._call_llm(dict(AGENT, provider="commandcode_anthropic"), [{"role": "user", "content": "x"}])[0] == "ok"
    assert seen["url"] == "https://api.commandcode.ai/provider/v1/messages"
    assert seen["headers"]["Authorization"] == "Bearer cc" and "x-api-key" not in seen["headers"]
    monkeypatch.setattr(A.requests, "get", lambda *a, **k: R({"data": [{"id": "claude-opus-4-7"}, {"id": "deepseek/deepseek-v4-pro"}]}))
    A._models_cache.pop("commandcode_anthropic", None)
    assert A.list_models("commandcode_anthropic", force=True)["models"] == ["claude-opus-4-7"]
    A._models_cache.pop("commandcode_anthropic", None)


def test_abo_plaene_nur_fuer_programmierwerkzeuge_nicht_in_der_cloud(monkeypatch, client):
    """Coding/Token-Plaene verbieten Aufrufe aus Server-Anwendungen (Wunsch ABI 2026-12-13: keine Abmahnung riskieren)."""
    monkeypatch.setattr(A, "CLOUD", True)
    ids = {p["id"] for p in client.get("/api/providers").json}
    for pid in ("alibaba_coding", "tencent_tokenplan", "opencode_go", "alibaba_coding_cn", "alibaba_token_plan"):
        assert pid not in ids and not A.provider_offered(pid)
    assert {"alibaba_cn", "qwen", "opencode_zen", "bedrock", "vertex", "azure"} <= ids
    for n in ("ALIBABA_CODING_PLAN_API_KEY", "TOKENPLAN_API_KEY", "OPENCODE_GO_API_KEY", "ALIBABA_TOKEN_PLAN_API_KEY"):
        assert n not in KS.NAMES
    assert "temporary test" in A.PROVIDERS["claude_cli"]["label"]  # Claude-/Codex-CLI bleiben vorerst zum Testen


def test_dashscope_china_schluessel(monkeypatch):
    monkeypatch.setenv("DASHSCOPE_API_KEY", "d")
    assert A.provider_keys("alibaba_cn") == ["d"]
    assert A.PROVIDERS["alibaba_cn"]["url"] == "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"
