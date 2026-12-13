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
        if sent:
            break
        time.sleep(0.05)
    assert len(sent) == 1 and sent[0][0] == "b@example.com" and "All green" in sent[0][1] and "/admin/designs" in sent[0][2]
    did = P.q1("SELECT id FROM designs")["id"]
    P.run_review(did)  # erneute Pruefung ohne Wechsel: keine zweite Mail
    assert len(sent) == 1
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
