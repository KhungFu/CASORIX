"""Canva fuer alle Agenten (canva_bruecke): Bild in voller Groesse, Ausweichen auf OpenRouter nur bei leerem Kontingent. Nur Attrappen."""
import json

import pytest

import agent_tools as T
import canva_bruecke as C

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
URL = "https://export-download.canva.com/x/0001.png?sig=1"


def stream(*steps, final="ok", bad=False):
    out = [json.dumps({"type": "system", "subtype": "init"})]
    for i, (name, inp, text, err) in enumerate(steps):
        out.append(json.dumps({"type": "assistant", "message": {"content": [{"type": "tool_use", "id": f"t{i}", "name": C.PRE + name, "input": inp}]}}))
        out.append(json.dumps({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": f"t{i}", "is_error": err,
                                                                          "content": [{"type": "text", "text": text}]}]}}))
    out.append(json.dumps({"type": "result", "result": final, "is_error": bad}))
    return "\n".join(out)


GEN = ("generate-image", {"prompt": "x"}, '{"jobId":"J"}', False)
JOB = ("get-generate-image-job", {"jobId": "J"}, '{"status":"SUCCESS","result":{"results":[{"type":"MEDIA","id":"MAneu","version":"1"}]}}', False)
SET = ("edit-design-v2", {"code": "return [set_background({page_id:'P', media_id:'MAneu'})];"}, '{"status":"edits_unverified"}', False)
COMMIT = ("edit-design-v2", {"finalize": "commit"}, '{"status":"committed"}', False)
EXPORT = ("export-design", {}, json.dumps({"job": {"status": "success", "urls": [URL]}}), False)


@pytest.fixture
def canva(monkeypatch, tmp_path):
    monkeypatch.setenv("PCL_CLAUDE_CONNECTORS", "Canva")
    monkeypatch.setenv("IMAGE_PROVIDER", "canva")
    monkeypatch.setenv("IMAGE_FALLBACK", "openrouter")
    monkeypatch.setenv("PCL_CANVA_DESIGN", "DAAAAAAAAAA")
    monkeypatch.delenv("IMAGE_STYLE", raising=False)
    monkeypatch.setattr(C, "_empty_until", 0.0)
    monkeypatch.setattr(T, "check_public", lambda host: None)
    monkeypatch.setattr(T, "safe_get", lambda url, mx: (None, PNG, False))
    paid = []
    monkeypatch.setattr(T, "_gen_openrouter", lambda p, refs, f, c: paid.append(refs) or PNG)
    (tmp_path / "input").mkdir()
    (tmp_path / "input/ref.png").write_bytes(PNG)
    return paid


def run_with(monkeypatch, *outs):
    seen, outs = [], list(outs)

    def run(prompt, tools):
        seen.append((prompt, tools))
        o = outs.pop(0)
        if isinstance(o, Exception):
            raise o
        return o
    monkeypatch.setattr(C, "RUN", run)
    return seen


def test_bild_ueber_canva(canva, tmp_path, monkeypatch):
    seen = run_with(monkeypatch, stream(GEN, JOB, SET, COMMIT, EXPORT))
    out = T.image_generate(tmp_path, {"prompt": "Fuchs", "format": "landscape", "path": "output/f.png"})
    assert "output/f.png" in out and (tmp_path / "output/f.png").read_bytes() == PNG and canva == []
    assert "LANDSCAPE_3_2" in seen[0][0] and '"pages":[3]' in seen[0][0]
    assert all(t.startswith(C.PRE) for t in seen[0][1]) and len(seen[0][1]) == 5


def test_referenzbild_wird_hochgeladen(canva, tmp_path, monkeypatch):
    up = ("create-upload-url", {}, '{"uploadUrl":"https://www.canva.com/_blob/u?_sat=1"}', False)
    seen = run_with(monkeypatch, stream(up), stream(GEN, JOB, SET, COMMIT, EXPORT))

    class R:
        status_code, text = 201, '{"mediaId":"MABCDEFGHIJ"}'
    posts = []
    monkeypatch.setattr(T.requests, "post", lambda url, **k: posts.append((url, k)) or R())
    T.image_generate(tmp_path, {"prompt": "Fuchs", "refs": ["input/ref.png"]})
    assert posts[0][1]["data"] == PNG and posts[0][1]["allow_redirects"] is False
    assert '"id": "MABCDEFGHIJ"' in seen[1][0]


@pytest.mark.parametrize("kaputt", [
    stream(("generate-image", {}, "You have reached your AI usage limit. Upgrade your plan.", True), final="error"),
    stream(GEN, ("get-generate-image-job", {}, '{"status":"FAILURE","failureMessage":"quota exceeded"}', False), final="x"),
    stream(final="You've hit your session limit, resets 5pm", bad=True),
    RuntimeError("CLI error: Claude usage limit reached"),
])
def test_leeres_kontingent_nimmt_openrouter_und_macht_pause(canva, tmp_path, monkeypatch, kaputt):
    seen = run_with(monkeypatch, kaputt)
    out = T.image_generate(tmp_path, {"prompt": "Fuchs", "refs": []})
    assert "switched to OpenRouter" in out and len(canva) == 1
    T.image_generate(tmp_path, {"prompt": "Fuchs 2"})  # Pause: Canva wird nicht noch einmal gefragt
    assert len(seen) == 1 and len(canva) == 2


@pytest.mark.parametrize("kaputt", [
    stream(("generate-image", {}, "internal error", True), final="internal error"),
    stream(GEN, ("get-generate-image-job", {}, '{"status":"FAILURE","failureMessage":"content policy"}', False)),
    RuntimeError("CLI agent: time limit (420 s)"),
])
def test_anderer_fehler_kostet_kein_openrouter(canva, tmp_path, monkeypatch, kaputt):
    run_with(monkeypatch, kaputt)
    with pytest.raises(T.ToolError, match="No paid replacement"):
        T.image_generate(tmp_path, {"prompt": "a poster about usage limit reached"})  # Prompt zaehlt nicht als Kontingentfehler
    assert canva == []


@pytest.mark.parametrize("steps", [(GEN, JOB, EXPORT), (GEN, JOB, SET, EXPORT), (GEN, JOB, EXPORT, SET, COMMIT)])
def test_nie_ein_altes_bild(canva, tmp_path, monkeypatch, steps):
    run_with(monkeypatch, stream(*steps))
    with pytest.raises(T.ToolError):
        T.image_generate(tmp_path, {"prompt": "Fuchs"})


def test_export_nur_von_canva(canva, tmp_path, monkeypatch):
    evil = ("export-design", {}, '{"urls":["https://evil.example.com/x.png"]}', False)
    run_with(monkeypatch, stream(GEN, JOB, SET, COMMIT, evil))
    with pytest.raises(T.ToolError, match="unexpected host"):
        T.image_generate(tmp_path, {"prompt": "Fuchs"})


def test_ohne_arbeitsdesign_bleibt_die_anleitung(canva, tmp_path, monkeypatch):
    run_with(monkeypatch)
    monkeypatch.delenv("PCL_CANVA_DESIGN")
    with pytest.raises(T.ToolError, match="create-upload-url"):
        T.image_generate(tmp_path, {"prompt": "Fuchs"})


def test_werkzeug_canva_fuer_jede_ki(canva, tmp_path, monkeypatch):
    seen = run_with(monkeypatch, stream(("search-designs", {}, "{}", False), final="3 designs"))
    assert "canva" in T.available({"images": True}) and "canva" not in T.available({"web": True})
    assert T.run_tool({"tool": "canva", "request": "suche"}, tmp_path, {"images": True})[0] == "3 designs"
    assert not any(t.endswith(("edit-design-v2", "publish-brand-template", "move-item-to-folder")) for t in seen[0][1])
    monkeypatch.delenv("PCL_CLAUDE_CONNECTORS")
    assert "canva" not in T.available({"images": True})


@pytest.mark.parametrize("prov,system,erwartet", [("codex_cli", "x\nTOOLS (you may use them):\n canva", True), ("codex_cli", "nur Text", False),
                                                  ("claude_cli", "x\nTOOLS (you may use them):\n canva", False)])
def test_codex_bekommt_hinweis_auf_server_werkzeuge(monkeypatch, prov, system, erwartet):
    import app as A
    monkeypatch.setattr(A, "ALLOW_CLI", True)
    monkeypatch.setattr(A.shutil, "which", lambda n, **k: "/usr/bin/" + n)
    monkeypatch.delenv("PCL_CLAUDE_CONNECTORS", raising=False)
    prompts = []
    monkeypatch.setattr(A, "_run_cli", lambda argv, prompt, **k: prompts.append(prompt) or "ok")
    A._call_llm({"provider": prov, "model": "", "name": "D", "perms": "{}"}, [{"role": "system", "content": system}, {"role": "user", "content": "Bild"}])
    assert (A.CODEX_TOOLS_NOTE in prompts[0]) is erwartet
