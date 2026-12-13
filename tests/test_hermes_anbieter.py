"""Cloud-Version: nur Online-APIs wie bei Hermes Agent, keine lokalen Modelle (Wunsch ABI 2026-12-12)."""
import app as A
import schluessel as KS

HERMES = ("anthropic", "openai", "openrouter", "groq", "gemini", "deepseek", "qwen", "mistral", "nvidia", "together",
          "perplexity", "huggingface", "xai", "zai", "kimi", "kimi_cn", "minimax", "minimax_cn", "alibaba_coding", "stepfun",
          "xiaomi", "tencent_tokenhub", "tencent_tokenplan", "nous", "fireworks", "novita", "nebius", "deepinfra", "gmi",
          "arcee", "upstage", "cohere", "ai_gateway", "kilocode", "opencode_zen", "opencode_go", "commandcode", "actual",
          "ollama_cloud", "router", "meta")


class R:
    def __init__(self, body, status=200):
        self.status_code, self._b, self.text, self.headers = status, body, str(body), {}

    def json(self):
        return self._b


def test_alle_online_anbieter_mit_https_und_schluessel():
    for pid in HERMES:
        cfg = A.PROVIDERS[pid]
        assert cfg["url"].startswith("https://"), pid
        assert cfg["key_env"], pid
        if pid in A.CLOUD_PLAN_ONLY_TOOLS:  # Abo nur fuer Programmierwerkzeuge: in der Cloud nicht angeboten
            continue
        assert cfg["key_env"] in KS.NAMES, pid  # Kunde kann den Schluessel in der Oberflaeche eintragen
        assert A.provider_offered(pid)


def test_cloud_bietet_keine_lokalen_und_keinen_freien_cli_befehl(client, monkeypatch):
    monkeypatch.setattr(A, "CLOUD", True)
    ids = {p["id"] for p in client.get("/api/providers").json}
    assert not ids & {"ollama", "cli", "cloudflare", "codex_cli"}  # Codex-CLI seit 2026-12-13 raus (Wunsch ABI)
    assert "claude_cli" in ids  # vorlaeufig zum Testen (Wunsch ABI 2026-12-12)
    assert set(HERMES) - set(A.CLOUD_PLAN_ONLY_TOOLS) <= ids
    assert not A.provider_configured("ollama")
    pid = A.ex("INSERT INTO projects(name,goal,created) VALUES('P','',0)")
    aid = A.ex("INSERT INTO agents(project_id,name,provider) VALUES(?,?,?)", (pid, "A", "mock"))
    assert client.put(f"/api/agents/{aid}", json={"provider": "ollama"}, headers={"X-PCL": "1"}).status_code == 400
    assert client.post("/api/models/assign", json={"provider": "cli", "agent_ids": [aid]},
                       headers={"X-PCL": "1"}).status_code == 400
    # Altes lokales Agentenmodell erscheint unter "⚠ Models", damit der Kunde umstellen kann
    A.ex("UPDATE agents SET provider='ollama' WHERE id=?", (aid,))
    rows = [r for r in A.model_health(cached_only=True) if r["agent_id"] == aid]
    assert rows and "cloud" in rows[0]["reason"]
    try:
        A._call_llm({"provider": "ollama", "model": "", "id": aid, "name": "A", "perms": "{}"}, [{"role": "user", "content": "x"}])
        assert False
    except RuntimeError as e:
        assert "cloud" in str(e)
    r = client.post("/api/models/replace", json={"provider": "ollama", "from_model": "", "to_provider": "mock"},
                    headers={"X-PCL": "1"})
    assert r.status_code == 200 and A.q1("SELECT provider FROM agents WHERE id=?", (aid,))["provider"] == "mock"


def test_lokal_bleibt_ollama():
    assert A.provider_offered("ollama") and A.provider_offered("cloudflare")


def test_ersatz_schluesselname(monkeypatch):
    for n in ("GLM_API_KEY", "ZAI_API_KEY", "Z_AI_API_KEY", "QWEN_API_KEY", "DASHSCOPE_API_KEY"):
        monkeypatch.delenv(n, raising=False)
    assert not A.provider_configured("zai")
    monkeypatch.setenv("ZAI_API_KEY", "z1")
    assert A.provider_keys("zai") == ["z1"] and A.provider_configured("zai")
    monkeypatch.setenv("DASHSCOPE_API_KEY", "d1")
    assert A.provider_keys("qwen") == ["d1"]
    monkeypatch.setenv("QWEN_API_KEY", "q1")
    assert A.provider_keys("qwen") == ["q1"]  # eigener Name zuerst


def test_responses_api(monkeypatch):
    monkeypatch.setenv("MODEL_API_KEY", "m1")
    seen = {}

    def post(url, headers=None, json=None, **kw):
        seen.update(url=url, headers=headers, body=json)
        return R({"output": [{"type": "message", "content": [{"type": "output_text", "text": "ready"}]}],
                  "usage": {"input_tokens": 5, "output_tokens": 2}})
    monkeypatch.setattr(A.requests, "post", post)
    text, tok = A._call_llm({"provider": "meta", "model": "muse-spark", "id": 0, "name": "T", "perms": "{}"},
                            [{"role": "system", "content": "Be short."}, {"role": "user", "content": "Hi"}])
    assert text == "ready" and tok == 7
    assert seen["url"] == "https://api.meta.ai/v1/responses"
    assert seen["body"]["instructions"] == "Be short." and seen["body"]["input"] == [{"role": "user", "content": "Hi"}]
    assert seen["headers"]["Authorization"] == "Bearer m1"


def test_minimax_ueber_anthropic_schnittstelle(monkeypatch):
    monkeypatch.setenv("MINIMAX_API_KEY", "mm")
    seen = {}

    def post(url, headers=None, json=None, **kw):
        seen.update(url=url, headers=headers)
        return R({"content": [{"type": "text", "text": "ok"}], "usage": {"input_tokens": 1, "output_tokens": 1}})
    monkeypatch.setattr(A.requests, "post", post)
    text, _ = A._call_llm({"provider": "minimax", "model": "", "id": 0, "name": "T", "perms": "{}"},
                          [{"role": "user", "content": "Hi"}])
    assert text == "ok" and seen["url"] == "https://api.minimax.io/anthropic/v1/messages" and seen["headers"]["x-api-key"] == "mm"
    got = {}

    def get(url, headers=None, **kw):
        got.update(url=url, headers=headers)
        return R({"data": [{"id": "MiniMax-M5"}, {"id": "MiniMax-Hailuo-3"}, {"id": "speech-3-hd"}]})
    monkeypatch.setattr(A.requests, "get", get)
    A._models_cache.pop("minimax", None)
    r = A.list_models("minimax", force=True)
    assert r["live"] and r["models"] == ["MiniMax-M5"]  # Modellliste live, Video/Sprache aussortiert
    assert got["url"] == "https://api.minimax.io/v1/models" and got["headers"]["Authorization"] == "Bearer mm"
    A._models_cache.pop("minimax", None)
    monkeypatch.setattr(A.requests, "get", lambda *a, **k: R({"error": "x"}, 500))
    assert "MiniMax-M3" in A.list_models("minimax", force=True)["models"]  # Ersatzliste
    A._models_cache.pop("minimax", None)


def test_openai_kompatibel_xai(monkeypatch):
    monkeypatch.setenv("XAI_API_KEY", "x")
    seen = {}

    def post(url, headers=None, json=None, **kw):
        seen["url"] = url
        return R({"choices": [{"message": {"content": "hi"}, "finish_reason": "stop"}], "usage": {"total_tokens": 3}})
    monkeypatch.setattr(A.requests, "post", post)
    monkeypatch.setattr(A, "list_models", lambda pid, force=False: {"models": ["grok-4.3"], "live": True})
    assert A._call_llm({"provider": "xai", "model": "", "id": 0, "name": "T", "perms": "{}"},
                       [{"role": "user", "content": "x"}])[0] == "hi"
    assert seen["url"] == "https://api.x.ai/v1/chat/completions"


def test_cloud_cli_zum_testen_nur_feste_startzeile(monkeypatch):
    """Claude-CLI in der Cloud (Wunsch ABI 2026-12-12): nur mit PCL_CLOUD_CLI=1, immer ohne eigene Werkzeuge.
    Codex-CLI ist seit 2026-12-13 in der Cloud gesperrt (Wunsch ABI: nur Claude zum Testen)."""
    monkeypatch.setattr(A, "CLOUD", True)
    monkeypatch.setattr(A, "ALLOW_CLI", False)
    agent = {"provider": "claude_cli", "model": "", "id": 1, "name": "A", "perms": "{}", "project_id": 1}
    msgs = [{"role": "user", "content": "hallo"}]
    try:
        A._call_llm(agent, msgs)
        assert False
    except RuntimeError as e:
        assert "PCL_CLOUD_CLI" in str(e)
    monkeypatch.setattr(A, "ALLOW_CLI", True)
    monkeypatch.setattr(A.shutil, "which", lambda b: "/usr/bin/" + b)
    monkeypatch.setenv("PCL_CLI_CODEX", "codex exec --dangerously-bypass-approvals-and-sandbox -")
    monkeypatch.setenv("PCL_CLI_CLAUDE", "claude -p --tools Bash")
    seen = []
    monkeypatch.setattr(A, "_run_cli", lambda argv, prompt, **kw: seen.append(argv) or "ok")
    assert A._call_llm(agent, msgs)[0] == "ok"
    assert seen[-1][seen[-1].index("--tools") + 1] == "" and "Bash" not in seen[-1]
    assert not A.provider_offered("codex_cli")
    n = len(seen)
    try:
        A._call_llm(dict(agent, provider="codex_cli"), msgs)
        assert False
    except RuntimeError:
        pass
    assert len(seen) == n  # Codex startet in der Cloud nie
    assert not A.provider_offered("cli")
    assert "CLAUDE_CODE_OAUTH_TOKEN" in KS.NAMES  # Abo-Token traegt der Kunde unter 🔑 API keys ein
