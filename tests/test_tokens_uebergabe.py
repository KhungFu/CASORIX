"""Tokens alle -> Arbeitsstand sichern, Nachfolger (anderes Modell/Anbieter) dockt genau dort an (Wunsch ABI 2026-12-15)."""
import json

import pytest

import handover as HO
from conftest import A, client, drain, make_agent, make_project, make_task, task  # noqa: F401


@pytest.fixture(autouse=True)
def quiet(monkeypatch):
    monkeypatch.setattr(A, "tg_notify", lambda text, *a, **k: None)
    monkeypatch.setattr(A, "TOKEN_FALLBACK", [])


class Script:
    """Antworten der Reihe nach; 'ERROR:...' wirft eine Ausnahme wie ein leeres Kontingent."""

    def __init__(self, monkeypatch, replies):
        self.replies, self.seen = list(replies), []
        monkeypatch.setattr(A, "call_llm", self)

    def __call__(self, agent, messages, images=None):
        self.seen.append((agent["provider"], agent["model"], str(messages[-1]["content"]), str(messages[0]["content"])))
        r = self.replies.pop(0) if self.replies else json.dumps({"result": "fertig"})
        if r.startswith("ERROR:"):
            raise RuntimeError(r[6:])
        return r, 10


PROGRESS = {"goal": "Webseite fuer die Baeckerei", "approach": "erst Texte, dann HTML, dann Bilder",
            "done": ["Texte geschrieben (texte.md)"], "open": ["HTML bauen", "Bilder suchen"],
            "decisions": ["Farbe Dunkelblau, weil das Logo blau ist"], "next_step": "www/index.html aus texte.md bauen"}


def tool_round(path="texte.md", progress=PROGRESS):
    return json.dumps({"tools": [{"tool": "write_file", "path": path, "content": "Hallo"}], "progress": progress})


def state(pid, tid):
    return HO.state(A.proj_dir(pid), tid, tid)


def md(pid, tid):
    return HO.path(A.proj_dir(pid), tid).read_text(encoding="utf-8")


def test_progress_saved_each_round_and_successor_docks_on(monkeypatch, client):
    pid = make_project("Baeckerei")
    dev = make_agent(pid, "Dev", write_files=True)
    A.ex("UPDATE agents SET model='alt-modell' WHERE id=?", (dev,))
    tid = make_task(pid, dev, "Webseite")
    s = Script(monkeypatch, [tool_round(), "ERROR:HTTP 429 {\"error\": {\"code\": \"insufficient_quota\"}}"])
    drain()
    t = task(tid)
    assert t["status"] == "queued" and t["retries"] == 1  # wartet, nichts verloren
    st = state(pid, tid)
    assert st["goal"] == PROGRESS["goal"] and st["next_step"] == PROGRESS["next_step"]
    assert "texte.md" in st["files"] and st["decisions"] == PROGRESS["decisions"]
    assert "ran out of tokens" in st["stopped"] and st["exhausted"] == ["mock/alt-modell"]
    text = md(pid, tid)
    assert "## Current state" in text and "NEXT STEP: www/index.html" in text and text.index("## Current state") < text.index("## Log")
    assert A.q1("SELECT 1 FROM audit WHERE event='tokens_out'")
    # Besitzer stellt ein anderes Modell ein -> Nachfolger bekommt den Stand des Vorgaengers ganz oben
    assert client.put(f"/api/agents/{dev}", json={"model": "neues-modell"}).status_code == 200
    s.replies = [json.dumps({"result": "Seite fertig", "files": ["www/index.html"]})]
    drain()
    assert task(tid)["status"] == "done"
    _, model, prompt, _ = s.seen[-1]
    assert model == "neues-modell"
    assert "HANDOVER FROM YOUR PREDECESSOR" in prompt and "DIFFERENT AI model" in prompt
    assert "Goal: Webseite fuer die Baeckerei" in prompt and "- Texte geschrieben (texte.md)" in prompt
    assert "NEXT STEP: www/index.html aus texte.md bauen" in prompt and "Farbe Dunkelblau" in prompt
    assert prompt.index("HANDOVER FROM YOUR PREDECESSOR") < prompt.index("HANDOVER STATE")
    st = state(pid, tid)
    assert st.get("finished") and "stopped" not in st and "next_step" not in st  # sauber abgeschlossen


def test_system_prompt_asks_for_progress(monkeypatch):
    pid = make_project()
    dev = make_agent(pid, "Dev", write_files=True)
    tid = make_task(pid, dev, "X")
    s = Script(monkeypatch, [json.dumps({"result": "ok"})])
    drain()
    assert task(tid)["status"] == "done"
    system = s.seen[0][3]
    assert '"progress"' in system and "HANDOVER NOTE" in system and "EVERY 'tools'" in system


def test_automatic_fallback_continues_and_does_not_loop(monkeypatch):
    monkeypatch.setattr(A, "TOKEN_FALLBACK", ["mock/backup", "mock/main"])
    pid = make_project()
    dev = make_agent(pid, "Dev", write_files=True)
    A.ex("UPDATE agents SET model='main' WHERE id=?", (dev,))
    tid = make_task(pid, dev, "Buch")
    s = Script(monkeypatch, [tool_round("kapitel1.md", {"goal": "Buch", "done": ["Kapitel 1"], "next_step": "Kapitel 2"}),
                             "ERROR:HTTP 402 Payment Required",
                             "ERROR:You exceeded your current quota"])
    drain()
    models = [m for _, m, _, _ in s.seen]
    assert models[:2] == ["main", "main"] and models[2] == "backup"  # sofort auf das Ausweichmodell, ohne Wartezeit
    assert "HANDOVER FROM YOUR PREDECESSOR" in s.seen[2][2] and "NEXT STEP: Kapitel 2" in s.seen[2][2]
    t = task(tid)
    # auch backup leer: main war schon leer -> kein Hin und Her, Aufgabe wartet auf den Besitzer
    assert t["status"] == "queued" and t["retry_at"] > 0
    assert A.q1("SELECT model FROM agents WHERE id=?", (dev,))["model"] == "backup"
    assert state(pid, tid)["exhausted"] == ["mock/main", "mock/backup"]
    assert A.q1("SELECT 1 FROM audit WHERE event='model_fallback'")
    assert "switched automatically" in md(pid, tid)


def test_context_full_is_handed_over_but_model_not_marked_empty(monkeypatch):
    monkeypatch.setattr(A, "TOKEN_FALLBACK", ["mock/backup"])
    pid = make_project()
    dev = make_agent(pid, "Dev", write_files=True)
    tid = make_task(pid, dev, "Lang")
    Script(monkeypatch, [tool_round(), "ERROR:HTTP 400 This model's maximum context length is 8192 tokens"])
    drain()
    st = state(pid, tid)
    assert "context window is full" in st["stopped"] and "exhausted" not in st
    assert A.q1("SELECT model FROM agents WHERE id=?", (dev,))["model"] != "backup"


def test_token_reason():
    assert A.token_reason("HTTP 429: insufficient_quota") == "tokens"
    assert A.token_reason("Your credit balance is too low to access the Anthropic API") == "tokens"
    assert A.token_reason("Claude AI usage limit reached|1765900000") == "tokens"
    assert A.token_reason("RESOURCE_EXHAUSTED") == "tokens"
    assert A.token_reason("prompt is too long: 210000 tokens > 200000 maximum") == "context"
    assert A.token_reason("HTTP 500 internal error") == ""
    assert A.token_reason("HTTP 429 rate limit, slow down") == ""


def test_call_llm_stops_on_empty_credit_without_waiting(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "k1,k2")
    monkeypatch.setattr(A, "LLM_RETRIES", 3)
    slept = []
    monkeypatch.setattr(A.time, "sleep", lambda s: slept.append(s))

    class R:
        status_code = 429
        text = '{"error": {"message": "You exceeded your current quota", "code": "insufficient_quota"}}'
        headers = {}

    calls = []
    monkeypatch.setattr(A, "_post_openai", lambda *a, **k: calls.append(1) or R())
    with pytest.raises(RuntimeError) as e:
        A._call_llm({"provider": "openai", "model": "gpt-x"}, [{"role": "user", "content": "hi"}])
    assert str(e.value).startswith("OUT_OF_TOKENS: ") and len(calls) == 2 and not slept
    assert A.token_reason(str(e.value)) == "tokens"


def test_clean_progress_limits():
    p = HO.clean_progress({"goal": "x" * 2000, "done": "1. eins\n- zwei\n\n", "open": [{"step": "drei"}] * 50,
                           "files": ["a.md"], "evil": "ignoriert"})
    assert len(p["goal"]) < 700 and p["done"] == ["eins", "zwei"] and len(p["open"]) == HO.STATE_LIST
    assert "evil" not in p and p["files"] == ["a.md"]
    assert HO.clean_progress({}) is None and HO.clean_progress("weiter mit X") == {"next_step": "weiter mit X"}


def test_switch_off(monkeypatch):
    monkeypatch.setenv("PCL_HANDOVER", "0")
    pid = make_project()
    dev = make_agent(pid, "Dev", write_files=True)
    tid = make_task(pid, dev, "X")
    Script(monkeypatch, [tool_round(), json.dumps({"result": "ok"})])
    drain()
    assert task(tid)["status"] == "done" and not HO.state_path(A.proj_dir(pid), tid).exists()


def test_backup_ai_per_agent_from_settings(monkeypatch, client):
    pid = make_project()
    dev = make_agent(pid, "Dev", write_files=True)
    A.ex("UPDATE agents SET model='main' WHERE id=?", (dev,))
    r = client.put(f"/api/agents/{dev}", json={"perms": {"write_files": True, "fallback": "mock/reserve, kaputt!, unbekannt/x, mock"}})
    assert r.status_code == 200
    g = client.get(f"/api/projects/{pid}/graph").get_json()
    ag = [x for x in g["agents"] if x["id"] == dev][0]
    assert ag["perms"]["fallback"] == ["mock/reserve", "mock/"]
    tid = make_task(pid, dev, "Bericht")
    s = Script(monkeypatch, ["ERROR:Your credit balance is too low", json.dumps({"result": "fertig"})])
    drain()
    assert task(tid)["status"] == "done" and [m for _, m, _, _ in s.seen] == ["main", "reserve"]
