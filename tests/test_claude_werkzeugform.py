"""Claudes eigene Werkzeug-Form <invoke ...> (ABI 2027-01-02: der Aufruf landete als fertiges Ergebnis beim Besitzer)."""
import json

import pytest

import app as A

OK = ["write_file", "list_files", "read_file"]
# gekuerzt aus der echten Antwort des CEO von Kompass 13
ABI = """<invoke name="write_file">
<parameter name="path">projekte/register.md</parameter>
<parameter name="content"># Register {Kompass 13}

| 1 | Podcasts | offen |
</parameter>
</invoke>
{"tools":[{"tool":"write_file","path":"projekte/register.md","content":"x"}]}

Correction: that above was malformed; continuing properly.

<invoke name="list_files">
<parameter name="path">projekte</parameter>
</invoke>

```json
{"tools": [{"tool": "list_files", "path": "projekte"}], "progress": {"goal": "Runde", "done": ["Altdateien gelesen"]}}
```"""


def run(monkeypatch, root, antworten, perms=None):
    gesehen = []
    monkeypatch.setattr(A, "call_llm_img", lambda a, m, s: (gesehen.append(m[-1]["content"]) or antworten.pop(0), 1, ""))
    text, _, _ = A.run_with_tools({"id": 0, "project_id": 0, "provider": "x", "perms": "{}"}, perms or {"read_files": True, "write_files": True},
                                  [{"role": "user", "content": "los"}], False, root, (0, 0, 0))
    return text, gesehen


def test_echte_antwort_wird_ausgefuehrt(monkeypatch, tmp_path):
    calls, parsed = A.tool_request(ABI, OK)
    assert [c["tool"] for c in calls] == ["write_file", "list_files"]  # der Platzhalter "x" wird nie geschrieben
    assert parsed["progress"]["goal"] == "Runde"
    text, gesehen = run(monkeypatch, tmp_path, [ABI, '{"result": "fertig"}'])
    assert "fertig" in text and "TOOL RESULTS" in gesehen[1]
    assert "Podcasts" in (tmp_path / "projekte/register.md").read_text(encoding="utf-8")


def test_werte_und_erfundene_ergebnisse():
    t = ('<function_calls><invoke name="read_file"><parameter name="path">a.md</parameter><parameter name="page">2</parameter></invoke>'
         '</function_calls><function_results>erfunden</function_results><invoke name="write_file"><parameter name="path">b</parameter></invoke>')
    assert A.tool_request(t, OK)[0] == [{"tool": "read_file", "path": "a.md", "page": 2}]
    j = '<invoke name="write_file"><parameter name="path">a.json</parameter><parameter name="content">{"a": 1}</parameter></invoke>'
    assert A.tool_request(j, OK)[0][0]["content"] == '{"a": 1}'  # Datei-Inhalt bleibt Text


@pytest.mark.parametrize("text", [json.dumps({"result": 'Beispiel: <invoke name="write_file"><parameter name="path">a</parameter></invoke>'}),
                                  '{"result": "fertig"}'])
def test_fertige_antwort_bleibt_fertig(text):
    calls, parsed = A.tool_request(text, OK)
    assert calls == [] and parsed["result"]


def test_abgeschnittener_aufruf_wird_einmal_zurueckgegeben(monkeypatch, tmp_path):
    kaputt = '<invoke name="write_file"><parameter name="path">a.md'
    text, gesehen = run(monkeypatch, tmp_path, [kaputt, '{"result": "fertig"}'])
    assert "SERVER NOTE" in gesehen[1] and "fertig" in text
    assert len(run(monkeypatch, tmp_path, [kaputt, kaputt])[1]) == 2  # keine Schleife


def test_claude_bekommt_die_erinnerung(monkeypatch):
    prompts = []
    monkeypatch.setattr(A, "ALLOW_CLI", True)
    monkeypatch.setattr(A, "CLOUD", False)
    monkeypatch.setattr(A.shutil, "which", lambda n: "/usr/bin/" + n)
    monkeypatch.setattr(A, "_run_cli", lambda argv, prompt, **k: prompts.append(prompt) or "{}")
    ag = {"provider": "claude_cli", "model": "sonnet", "perms": "{}"}
    A._call_llm(ag, [{"role": "system", "content": "TOOLS (you may use them):"}, {"role": "user", "content": "los"}])
    A._call_llm(ag, [{"role": "system", "content": "Chat"}, {"role": "user", "content": "los"}])
    assert A.CLAUDE_TOOLS_NOTE in prompts[0] and A.CLAUDE_TOOLS_NOTE not in prompts[1]


def test_service_call_behaelt_arguments():
    c = {"tool": "service_call", "service": "Kasse", "function": "refund", "arguments": {"id": "1"}}
    assert A.tool_request(json.dumps({"tools": [c]}), ["service_call"])[0] == [c]
    x = ('<invoke name="service_call"><parameter name="service">Kasse</parameter><parameter name="function">refund</parameter>'
         '<parameter name="arguments">{"id": "1"}</parameter></invoke>')
    assert A.tool_request(x, ["service_call"])[0] == [c]
