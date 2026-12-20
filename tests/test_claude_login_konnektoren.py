"""claude.ai-Konnektoren (Canva) laden nur mit der normalen Claude-Anmeldung, nicht mit dem Langzeit-Token aus 'claude setup-token'
(Pi 2026-12-20). PCL_CLAUDE_AUTH=auto|token|login, Rueckfall aufs Token, wenn die normale Anmeldung abgelaufen ist."""
import json

import pytest

import ai_links as AL
from conftest import A  # noqa: F401
from test_claude_anmeldung import R, agent, cli  # noqa: F401

INIT = json.dumps({"type": "system", "subtype": "init", "mcp_servers": [{"name": "claude.ai Canva", "status": "connected"}]})
DONE = json.dumps({"type": "result", "is_error": False, "result": "ready"})


@pytest.fixture
def setup(cli, monkeypatch, tmp_path):  # noqa: F811
    home = tmp_path / "claude-home"
    home.mkdir()
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(home))
    monkeypatch.setenv("PCL_CLAUDE_MCP", str(tmp_path / "keine.json"))
    monkeypatch.delenv("PCL_CLAUDE_AUTH", raising=False)
    (cli["dir"] / "claude-oauth-token.txt").write_text("sk-ant-oat01-abc\n")
    cli["state"]["r"] = R(0, INIT + "\n" + DONE + "\n")
    cli["home"] = home
    return cli


def env_of(c):
    return c["runs"][-1][1]["env"]


def test_ohne_konnektoren_bleibt_token(setup, monkeypatch):
    monkeypatch.delenv("PCL_CLAUDE_CONNECTORS", raising=False)
    (setup["home"] / ".credentials.json").write_text("{}")
    A._call_llm(agent(), [{"role": "user", "content": "hi"}])
    assert env_of(setup)["CLAUDE_CODE_OAUTH_TOKEN"] == "sk-ant-oat01-abc"


def test_konnektoren_mit_anmeldung_ohne_token(setup, monkeypatch):
    monkeypatch.setenv("PCL_CLAUDE_CONNECTORS", "Canva")
    (setup["home"] / ".credentials.json").write_text("{}")
    A._call_llm(agent(), [{"role": "user", "content": "hi"}])
    argv, env = setup["runs"][-1][0], env_of(setup)
    assert "CLAUDE_CODE_OAUTH_TOKEN" not in env and "--strict-mcp-config" not in argv
    assert AL.AUTH["used"] == "login" and AL.STATE["claude_cli"]["servers"]["Canva (claude.ai connector)"] == "connected"


def test_konnektoren_ohne_anmeldung_nimmt_token(setup, monkeypatch):
    monkeypatch.setenv("PCL_CLAUDE_CONNECTORS", "Canva")
    assert not AL.use_login()
    A._call_llm(agent(), [{"role": "user", "content": "hi"}])
    assert env_of(setup)["CLAUDE_CODE_OAUTH_TOKEN"] == "sk-ant-oat01-abc" and AL.AUTH["used"] == "token"


@pytest.mark.parametrize("mode,conn,login_file,want", [("token", "Canva", True, True), ("login", "", False, False)])
def test_modus_erzwingen(setup, monkeypatch, mode, conn, login_file, want):
    monkeypatch.setenv("PCL_CLAUDE_AUTH", mode)
    monkeypatch.setenv("PCL_CLAUDE_CONNECTORS", conn)
    if login_file:
        (setup["home"] / ".credentials.json").write_text("{}")
    A._call_llm(agent(), [{"role": "user", "content": "hi"}])
    assert ("CLAUDE_CODE_OAUTH_TOKEN" in env_of(setup)) is want


def test_abgelaufene_anmeldung_faellt_aufs_token_zurueck(setup, monkeypatch):
    monkeypatch.setenv("PCL_CLAUDE_CONNECTORS", "Canva")
    (setup["home"] / ".credentials.json").write_text("{}")
    ok = R(0, json.dumps({"type": "system", "subtype": "init", "mcp_servers": []}) + "\n" + DONE + "\n")
    seq = [R(1, "", "OAuth token has expired. Please run /login"), ok]

    def fake_run(argv, **kw):
        setup["runs"].append((argv, kw))
        return seq.pop(0)
    monkeypatch.setattr(A.subprocess, "run", fake_run)
    out, _ = A._call_llm(agent(), [{"role": "user", "content": "hi"}])
    assert out == "ready" and len(setup["runs"]) == 2
    assert "CLAUDE_CODE_OAUTH_TOKEN" not in setup["runs"][0][1]["env"]
    assert setup["runs"][1][1]["env"]["CLAUDE_CODE_OAUTH_TOKEN"] == "sk-ant-oat01-abc"
    assert AL.AUTH["used"].startswith("token") and not any("claude-erneuern" in t for t in setup["sent"])
    assert A.q1("SELECT 1 FROM audit WHERE event='claude_login_fallback'")


def test_piper_modell_aus_env_mit_tilde_oder_fehlend(monkeypatch, tmp_path):
    import agent_tools as T
    here = tmp_path
    monkeypatch.setattr(T.shutil, "which", lambda b: "/usr/bin/piper" if b == "piper" else None)
    voice = tmp_path / "stimme.onnx"
    voice.write_text("x")
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("PIPER_MODEL", '"~/stimme.onnx"')
    exe, model, why = T._piper_info()
    assert exe and model == str(voice) and not why
    monkeypatch.setenv("PIPER_MODEL", "/gibt/es/nicht.onnx")
    exe, model, why = T._piper_info()
    models = sorted((T.Path(T.__file__).resolve().parent / "models" / "piper").glob("*.onnx"))
    if models:
        assert exe and "missing file" in why
    else:
        assert exe is None and "missing file" in why and T._piper() == (None, None)
    assert here
