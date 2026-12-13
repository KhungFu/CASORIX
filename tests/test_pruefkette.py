"""Pruefkette fuer Welten/Designs (Wunsch ABI 2026-12-13): KI 1 prueft, eine ZWEITE, ANDERE KI bestaetigt, Betreiber bekommt Nachricht
„alles gruen“, veroeffentlicht wird nur mit seinem OK. Dazu die Verwaltungsseite: beide KIs eintragen, selbst Welten einstellen, Berichte je KI."""
import io
import json
import re
import time
import zipfile

import pytest

import design_review as DR
from test_designs import P, GOOD, kunde, operator, upload, tok  # noqa: F401

A = {"provider": "anthropic", "model": "claude-x", "key": "k"}
B = {"provider": "openai", "model": "gpt-y", "key": "k2", "base_url": "https://ai2.example.com/v1"}


def _fake(monkeypatch, verdicts):
    seen = []

    def fake(design, cfg, timeout=90, system=DR.SYSTEM, user=None):
        seen.append((cfg["model"], "safety" if system == DR.SYSTEM else "false"))
        return {"verdict": verdicts.pop(0), "findings": ["x"]}
    monkeypatch.setattr(DR, "review", fake)
    return seen


def test_kette_alles_gruen_braucht_beide_kis(monkeypatch):
    seen = _fake(monkeypatch, ["pass", "pass", "pass"])
    r = DR.review_chain({}, A, B)
    assert r["verdict"] == "pass"
    assert seen == [("claude-x", "safety"), ("gpt-y", "safety"), ("gpt-y", "false")]
    assert any(f.startswith("AI 1 (claude-x") for f in r["findings"]) and any(f.startswith("AI 2 (gpt-y") for f in r["findings"])


def test_kette_ki2_nur_nach_pass_von_ki1(monkeypatch):
    seen = _fake(monkeypatch, ["fail"])
    assert DR.review_chain({}, A, B)["verdict"] == "fail" and len(seen) == 1
    seen = _fake(monkeypatch, ["unknown"])
    assert DR.review_chain({}, A, B)["verdict"] == "unknown" and len(seen) == 1


@pytest.mark.parametrize("b1,b2,want", [("fail", "pass", "fail"), ("pass", "fail", "fail"), ("unknown", "pass", "unknown")])
def test_kette_ki2_kann_ablehnen(monkeypatch, b1, b2, want):
    _fake(monkeypatch, ["pass", b1, b2])
    assert DR.review_chain({}, A, B)["verdict"] == want


def test_kette_gleiche_ki_zaehlt_nicht(monkeypatch):
    _fake(monkeypatch, ["pass"] * 3)
    with pytest.raises(DR.ReviewError):
        DR.review_chain({}, A, dict(A, model="Claude-X"))


def test_ohne_zweite_ki_kein_gruen(P):
    P.put("review2_provider", "")
    upload(P, kunde(P, "dora"))
    time.sleep(0.2)
    d = P.q1("SELECT * FROM designs")
    assert d["status"] == "needs_ai" and "two different AIs" in d["report"]


def test_gruen_schickt_eine_mail_an_den_betreiber(P, monkeypatch):
    sent = []
    k = kunde(P, "dora")
    operator(P)
    monkeypatch.setattr(P, "cfg_send", lambda: {"host": "smtp.example.com"})
    monkeypatch.setattr(P.PM, "send", lambda cfg, to, subj, body: sent.append((to, subj, body)))
    upload(P, k)
    for _ in range(40):
        if len(sent) >= 2:
            break
        time.sleep(0.05)
    ops = [m for m in sent if m[0] == "b@example.com"]
    assert len(ops) == 1 and "All green" in ops[0][1] and ops[0][2].rstrip().endswith("/admin")  # Link aufs Dashboard
    assert len(sent) == 2  # dazu genau eine Nachricht an den Designer (Stand, ohne KI-Bericht)
    did = P.q1("SELECT id FROM designs")["id"]
    P.run_review(did)  # erneute Pruefung ohne Wechsel: keine weitere Mail
    assert len(sent) == 2
    assert P.q1("SELECT status FROM designs")["status"] == "ai_pass"  # gruen heisst NICHT veroeffentlicht


def test_verwaltung_zeigt_kette_und_beide_kis(P):
    op = operator(P)
    h = op.get("/admin/designs").get_data(as_text=True)
    assert "AI 1 (guard)" in h and "AI 2 (confirms" in h and "Nothing is published until you press" in h
    assert 'name="provider2"' in h and 'href="/designs/guide"' in h
    d = {"_csrf": tok(op, "/admin/designs"), "act": "config", "provider": "anthropic", "model": "m", "provider2": "anthropic", "model2": "m", "key2": "x", "fee": "20"}
    h = op.post("/admin/designs", data=d).get_data(as_text=True)
    assert "same model as AI 1" in h


def test_betreiber_stellt_welt_selbst_ein(P):
    op = operator(P)
    r = op.post("/admin/designs", data={"_csrf": tok(op, "/admin/designs"), "act": "add", "json": json.dumps(GOOD)}, content_type="multipart/form-data")
    assert "Added as #" in r.get_data(as_text=True)
    buf = io.BytesIO()
    svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><circle cx="5" cy="5" r="4" fill="#c00"/></svg>'
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("lead.svg", svg)
        z.writestr("team.svg", svg)
    buf.seek(0)
    r = op.post("/admin/designs", data={"_csrf": tok(op, "/admin/designs"), "act": "add", "q_name": "Admin World", "q_motion": "1", "q_files": (buf, "w.zip")},
                content_type="multipart/form-data")
    assert "Added as #" in r.get_data(as_text=True)
    time.sleep(0.2)
    rows = P.q_all("SELECT owner, status, name FROM designs ORDER BY id")
    assert [x["owner"] for x in rows] == [0, 0] and rows[1]["name"] == "Admin World"
    assert all(x["status"] == "ai_pass" for x in rows)  # gleiche Kette wie bei Kunden, live erst nach Approve
    h = op.get("/admin/designs").get_data(as_text=True)
    assert "by Hyperstead" in h and 'value="approve"' in h
    r = op.post("/admin/designs", data={"_csrf": tok(op, "/admin/designs"), "act": "add", "json": '{"name": "x", "evil": 1}'}, content_type="multipart/form-data")
    assert "Not accepted" in r.get_data(as_text=True)


def test_bericht_je_ki_eigene_zeile(P):
    h = P.design_report("PASS: AI 1 (m, safety): ok; AI 2 (m2, confirms safety): ok; AI 2 (m2, false statements): none")
    assert h.count("<small>") == 3


# --- Pruef-KIs aus derselben Anbieterliste wie die Agenten (Wunsch ABI 2026-12-13: Gemini, Grok usw.) ---

def test_pruef_kis_alle_online_anbieter_ohne_lokale(P):
    ids = set(P.REVIEW_PROVIDERS)
    assert {"gemini", "xai", "mistral", "deepseek", "openrouter", "anthropic", "openai"} <= ids
    for bad in ("ollama", "claude_cli", "codex_cli", "cloudflare", "bedrock", "vertex", "azure", "mock", "alibaba_coding"):
        assert bad not in ids
    h = operator(P).get("/admin/designs").get_data(as_text=True)
    assert ">xAI (Grok)<" in h and ">Gemini<" in h and "Other: own OpenAI-compatible address" in h


def _save(P, op, **kw):
    d = {"_csrf": tok(op, "/admin/designs"), "act": "config", "fee": "20"}
    d.update(kw)
    return op.post("/admin/designs", data=d).get_data(as_text=True)


def test_gemini_und_grok_speichern(P):
    op = operator(P)
    _save(P, op, provider="gemini", model="gemini-3-flash", key="g", provider2="xai", model2="grok-4", key2="x")
    c1, c2 = P.review_cfg(1), P.review_cfg(2)
    assert c1["url"] == P.AN.PROVIDERS["gemini"]["url"] and c1["kind"] == "gemini" and c1["key"] == "g"
    assert c2["url"] == "https://api.x.ai/v1/chat/completions" and c2["model"] == "grok-4"
    _save(P, op, provider="minimax", model="MiniMax-M2", key="mm", provider2="xai", model2="grok-4")
    assert P.review_cfg(1)["kind"] == "anthropic" and P.review_cfg(2)["key"] == "x"  # KI 2 behaelt ihren Schluessel
    _save(P, op, provider="mistral", model="mistral-large", provider2="xai", model2="grok-4")
    assert P.review_cfg(1) is None  # anderer Anbieter ohne neuen Schluessel: alter Schluessel ist weg
    assert "Unknown provider" in _save(P, op, provider="ollama", model="x", key="k")


def test_alte_openai_adresse_wird_eigene_adresse(P):
    P.put("review_provider", "openai")
    P.put("review_base", "https://ai.example.com/v1")
    P.put("review_model", "m")
    P.put("review_key", P.enc("k"))
    c = P.review_cfg(1)
    assert c["provider"] == "custom" and c["url"] == "https://ai.example.com/v1/chat/completions"


def test_gleiches_modell_ueber_anbieter_abgelehnt(P):
    op = operator(P)
    h = _save(P, op, provider="openrouter", model="openai/gpt-4o", key="a", provider2="openai", model2="gpt-4o", key2="b")
    assert "same model as AI 1" in h
    assert DR.same_ai({"model": "claude-haiku-4-5-20251001"}, {"model": "us.anthropic.claude-haiku-4-5"})
    assert not DR.same_ai({"model": "gpt-4o"}, {"model": "gpt-4o-mini"}) and not DR.same_ai({"model": ""}, {"model": ""})


class _R:
    def __init__(self, data, code=200):
        self.data, self.status_code = data, code
        self.raw = io.BytesIO(json.dumps(data).encode())
        self.raw.read = (lambda f: lambda n, decode_content=True: f(n))(self.raw.read)

    def raise_for_status(self):
        pass

    def json(self):
        return self.data


def test_review_je_art(monkeypatch):
    seen = []
    answers = {"a": {"content": [{"type": "text", "text": '{"verdict":"pass","findings":[]}'}]},
               "r": {"output": [{"content": [{"text": '{"verdict":"fail","findings":["x"]}'}]}]},
               "o": {"choices": [{"message": {"content": '{"verdict":"pass","findings":[]}'}}]}}
    monkeypatch.setattr(DR.requests, "post", lambda url, **kw: seen.append((url, kw)) or _R(answers[kw["json"].get("max_tokens") and ("a" if "system" in kw["json"] else "o") or "r"]))
    v = DR.review({}, {"provider": "minimax", "kind": "anthropic", "url": "https://api.minimax.io/anthropic/v1/messages", "key": "k", "model": "m", "auth": "bearer"})
    assert v["verdict"] == "pass" and seen[-1][1]["headers"]["Authorization"] == "Bearer k" and seen[-1][1]["allow_redirects"] is False
    assert DR.review({}, {"provider": "x", "kind": "responses", "url": "https://r.example/v1/responses", "key": "k", "model": "m"})["verdict"] == "fail"
    assert DR.review({}, {"provider": "gemini", "kind": "openai", "url": "https://g.example/chat/completions", "key": "k", "model": "m"})["verdict"] == "pass"
    with pytest.raises(DR.ReviewError):
        DR.review({}, {"provider": "x", "kind": "openai", "url": "http://plain.example/chat", "key": "k", "model": "m"})


def test_modellliste_wie_im_agentenfenster(monkeypatch):
    seen = {}
    data = {"data": [{"id": "models/gemini-3-flash"}, {"id": "imagen-4"}, {"id": "gemini-3-pro"}, {"id": "bad name!"}]}
    monkeypatch.setattr(DR.requests, "get", lambda url, **kw: seen.update(url=url, **kw) or _R(data))
    names, hint = DR.list_models({"models_url": "https://g.example/models", "not_chat": ("imagen",)}, "k")
    assert names == ["gemini-3-flash", "gemini-3-pro"] and not hint and seen["allow_redirects"] is False
    monkeypatch.setattr(DR.requests, "get", lambda url, **kw: _R({}, 500))
    assert DR.list_models({"models_url": "https://g.example/models", "models": ["fix-1"]}, "k")[0] == ["fix-1"]
    assert DR.list_models({"models_url": "http://g.example/models"}, "k")[0] == []


def test_modelle_laden_knopf(P, monkeypatch):
    monkeypatch.setattr(P.DR, "list_models", lambda ent, key: (["grok-4", "grok-4-fast"], ""))
    op = operator(P)
    h = _save(P, op, provider="xai", model="grok-4", key="x", load="1")
    assert "2 models of xAI (Grok) for AI 1" in h and 'name="pick"' in h and ">grok-4-fast<" in h
    _save(P, op, provider="xai", model="grok-4", pick="grok-4-fast")
    assert P.get("review_model") == "grok-4-fast"
    _save(P, op, provider="xai", model="grok-5", pick="grok-4-fast")
    assert P.get("review_model") == "grok-5"  # neu getippt gilt, wenn die Auswahl nur das alte Modell zeigt


# --- Rueckmeldung auf /admin/designs (Wunsch ABI 2026-12-13: Werte bleiben sichtbar, Schluessel maskiert, Pruefung sagt, was geschah) ---

def test_gespeichertes_bleibt_sichtbar_schluessel_maskiert(P):
    op = operator(P)
    secret = "AIzaSyVERYSECRETKEY1234567890"
    h = _save(P, op, provider="gemini", model="gemini-3-flash", key=secret, provider2="xai", model2="grok-4", key2="xai-ANOTHERSECRET987654")
    assert secret not in h and "ANOTHERSECRET" not in h
    assert "AIzaSy•••" in h and "xai-AN•••" in h
    assert "AI 1: Gemini, model gemini-3-flash" in h and "ready" in h
    assert h.index('class="ok" role="status"') < h.index('name="provider"')  # Meldung oben, nicht unter dem Formular
    h = op.get("/admin/designs").get_data(as_text=True)  # nach dem Neuladen weiter da
    assert 'value="gemini-3-flash"' in h and 'value="gemini" selected' in h and "AIzaSy•" in h and secret not in h
    assert P.masked("short") == "•" * 8 and P.masked("") == ""


def test_pruefung_meldet_ergebnis(P):
    c = kunde(P, "anna")
    upload(P, c)
    did = P.q1("SELECT id FROM designs")["id"]
    op = operator(P)
    P.verdict["v"] = "fail"
    r = op.post("/admin/designs", data={"_csrf": tok(op, "/admin/designs"), "act": "review", "id": str(did)}).get_data(as_text=True)
    assert f"AI check of #{did}" in r and "Did not pass the AI check" in r and f'id="d{did}" style=' in r
    P.verdict["v"] = "pass"
    r = op.post("/admin/designs", data={"_csrf": tok(op, "/admin/designs"), "act": "review", "id": str(did)}).get_data(as_text=True)
    assert "All green" in r and "Press “Approve”" in r


def test_zeitueberschreitung_nennt_die_ki(monkeypatch):
    def post(url, **kw):
        if "slow" in url:
            raise DR.requests.exceptions.ReadTimeout()
        return _R({"choices": [{"message": {"content": '{"verdict":"pass","findings":[]}'}}]})
    monkeypatch.setattr(DR.requests, "post", post)
    a = {"provider": "gemini", "kind": "openai", "url": "https://fast.example/c", "key": "k", "model": "gemini-x"}
    b = {"provider": "nvidia", "kind": "openai", "url": "https://slow.example/c", "key": "k", "model": "nemotron-big"}
    with pytest.raises(DR.ReviewError) as e:
        DR.review_chain({}, a, b)
    assert "AI 2 (nemotron-big)" in str(e.value) and "ReadTimeout" in str(e.value)


def test_http_fehler_mit_grund_ohne_schluessel(monkeypatch):
    class Bad(_R):
        def raise_for_status(self):
            raise DR.requests.HTTPError(response=self)
    key = "AQ.Ab8SECRETSECRETSECRET"
    monkeypatch.setattr(DR.requests, "post", lambda url, **kw: Bad([{"error": {"code": 404, "message": f"models/gemini-3.8-flash is not found for key {key}"}}], 404))
    a = {"provider": "gemini", "kind": "openai", "url": "https://g.example/c", "key": key, "model": "gemini-flash-latest"}
    with pytest.raises(DR.ReviewError) as e:
        DR.review_chain({}, a, dict(a, model="gemini-3.8-flash"))
    t = str(e.value)
    assert t.startswith("AI 1 (gemini-flash-latest)") and "HTTP 404" in t and "does not exist" in t and "gemini-3.8-flash is not found" in t
    assert "SECRET" not in t


def test_unbekanntes_modell_beim_speichern(P, monkeypatch):
    monkeypatch.setattr(P.DR, "list_models", lambda ent, key: (["gemini-flash-latest", "gemini-2.5-pro"], ""))
    op = operator(P)
    h = _save(P, op, provider="gemini", model="gemini-flash-latest", key="g", provider2="gemini", model2="gemini-3.8-flash", key2="g2")
    assert "AI 2: the model “gemini-3.8-flash” is not in the model list of Gemini" in h and "AI 1: the model" not in h
    assert P.get("review2_model") == "gemini-3.8-flash"  # gespeichert wird trotzdem, nur mit Hinweis


def test_gemini_eigene_schnittstelle_mit_aq_schluessel(monkeypatch):
    seen = {}
    ans = {"candidates": [{"content": {"parts": [{"text": "thinking", "thought": True}, {"text": '{"verdict":"pass","findings":[]}'}]}}]}
    monkeypatch.setattr(DR.requests, "post", lambda url, **kw: seen.update(url=url, **kw) or _R(ans))
    v = DR.review({}, {"provider": "gemini", "kind": "gemini", "url": "x", "key": "AQ.Ab8key", "model": "models/gemini-flash-latest"})
    assert v["verdict"] == "pass"
    assert seen["url"] == "https://generativelanguage.googleapis.com/v1beta/models/gemini-flash-latest:generateContent"
    assert seen["headers"] == {"x-goog-api-key": "AQ.Ab8key", "content-type": "application/json"} and seen["allow_redirects"] is False
    monkeypatch.setattr(DR.requests, "post", lambda url, **kw: _R({"candidates": [{"finishReason": "MAX_TOKENS", "content": {"parts": []}}]}))
    with pytest.raises(DR.ReviewError, match="MAX_TOKENS"):
        DR.review({}, {"provider": "gemini", "kind": "gemini", "url": "x", "key": "k", "model": "gemini-x"})
    got = {}
    data = {"models": [{"name": "models/gemini-flash-latest", "supportedGenerationMethods": ["generateContent"]},
                       {"name": "models/text-embedding-004", "supportedGenerationMethods": ["embedContent"]}]}
    monkeypatch.setattr(DR.requests, "get", lambda url, **kw: got.update(url=url, **kw) or _R(data))
    names, _ = DR.list_models({"models_url": "https://x/openai/models", "native": "gemini"}, "AQ.Ab8key")
    assert names == ["gemini-flash-latest"] and got["headers"] == {"x-goog-api-key": "AQ.Ab8key"} and "/v1beta/models" in got["url"]


def test_langsame_ki_bekommt_einen_zweiten_versuch(monkeypatch):
    """ABI 2026-12-13: ReadTimeout bei Gemini. Ein Zeitlimit fuehrt zu genau einem zweiten Versuch, nicht mehr."""
    import requests
    calls = []

    def slow(url, **kw):
        calls.append(kw.get("timeout"))
        raise requests.ReadTimeout("slow")
    monkeypatch.setattr(DR.requests, "post", slow)
    monkeypatch.setattr(DR, "RETRY_WAIT", 0)
    with pytest.raises(requests.ReadTimeout):
        DR._post("https://ai.example.com/v1/x", json={}, timeout=5)
    assert calls == [5, 5]
    ok = []
    monkeypatch.setattr(DR.requests, "post", lambda url, **kw: ok.append(1) or (_ for _ in ()).throw(requests.ReadTimeout()) if len(ok) < 1 else "fine")
    assert DR._post("https://ai.example.com/v1/x", timeout=5) == "fine"
    import inspect
    assert inspect.signature(DR.review_chain).parameters["timeout"].default >= 180
