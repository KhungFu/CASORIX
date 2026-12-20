"""Platz und Sterne aus dem Firmenverzeichnis in der Leiste der Instanz (Paket F6, Wunsch ABI 2026-12-04):
das Portal nennt einer Instanz nur den Stand IHRER Firmen, die Instanz zeigt ihn aus dem Zwischenspeicher."""
import importlib
import json
import sys
import time

import pytest

import rangliste as RL
import wertung as WT
from conftest import A

GOOD = {"on": True, "name": "Firma", "sectors": ["web"], "about": "Ads.", "services": ["Websites"], "langs": ["de"], "country": "AT"}


@pytest.fixture
def P(tmp_path, monkeypatch):
    monkeypatch.setenv("PORTAL_DB", str(tmp_path / "p.db"))
    monkeypatch.setenv("PCL_SECRET_KEY", "k" * 40)
    monkeypatch.setenv("VERWALTER", "0")
    sys.modules.pop("portal", None)
    p = importlib.import_module("portal")
    p.init_db()
    p.put("setup_done", "1")
    p.app.testing = True
    return p


def tok(P, label):
    return {"Authorization": "Bearer " + RL.listing_token(P.IN.instance_key(label))}


def melden(P, label, firms):
    return P.app.test_client().post(f"/api/instance-listing/{label}", json={"firms": firms}, headers=tok(P, label))


def test_portal_nennt_nur_eigene_firmen(P):
    for cid in (1, 2):
        P.ex("INSERT INTO customers(id,username,email,pw,verified,plan,created) VALUES(?,?,?,?,1,'pro',0)", (cid, f"u{cid}", f"u{cid}@example.com", "x"))
    cur = WT.month_key()
    st = lambda n: {cur: {"accepted": n, "clean": n, "failed": 0}}
    melden(P, "c1", [{"pid": 1, "profile": {**GOOD, "name": "Alpha"}, "stats": st(9)}, {"pid": 2, "profile": {**GOOD, "name": "Neu"}, "stats": st(1)}])
    melden(P, "c2", [{"pid": 5, "profile": {**GOOD, "name": "Fremd", "sectors": ["web", "media"]}, "stats": st(20)}])
    for i, s in enumerate((5, 4)):
        P.ex("INSERT INTO ratings(request_id,rater,to_label,to_pid,to_customer,stars,status,created) VALUES(?,?,?,?,?,?,?,?)",
             (10 + i, 2, "c1", 1, 1, s, "published", time.time()))
    P.ex("INSERT INTO ratings(request_id,rater,to_label,to_pid,to_customer,stars,status,created) VALUES(20,2,'c1',1,1,1,'held',?)", (time.time(),))
    c = P.app.test_client()
    assert c.get("/api/instance-listing/c1").status_code == 401
    assert c.get("/api/instance-listing/c1", headers=tok(P, "c2")).status_code == 401  # fremdes Token
    assert c.get("/api/instance-listing/x1", headers=tok(P, "c1")).status_code == 404
    d = c.get("/api/instance-listing/c1", headers=tok(P, "c1")).get_json()
    assert set(d["firms"]) == {"1", "2"}  # nie die Firmen anderer Kunden
    a, n = d["firms"]["1"], d["firms"]["2"]
    assert a["place"] == 2 and a["of"] == 2 and a["listed"] == 3
    assert a["sectors"] == [{"name": RL.SECTORS["web"], "place": 2, "of": 2}]
    assert a["stars"] == 4.5 and a["ratings"] == 2  # zurueckgehaltene Bewertung zaehlt nicht
    assert a["path"] == "/firm/c1/1"
    assert n["place"] is None and n["ratings"] == 0 and d["min_accepted"] == WT.MIN_ACCEPTED
    assert "Fremd" not in json.dumps(d)


def test_instanz_zeigt_stand_aus_dem_zwischenspeicher(client, monkeypatch):
    pid = client.post("/api/projects", json={"name": "Leiste"}).get_json()["id"]
    assert client.get(f"/api/projects/{pid}/growth").get_json()["directory"] is None  # lokal: nichts
    monkeypatch.setattr(A, "CLOUD", True)
    monkeypatch.setenv("PCL_PORTAL_URL", "http://portal.test")
    monkeypatch.setenv("PCL_LABEL", "c7")
    monkeypatch.setenv("PCL_PORTAL_PUBLIC", "https://hyperstead.example")
    calls = []

    class R:
        status_code = 200
        headers = {"content-type": "application/json"}

        @staticmethod
        def json():
            return {"min_accepted": 3, "firms": {str(pid): {"place": 3, "of": 12, "listed": 20, "stars": 4.5, "ratings": 6, "medals": "🥇 1×",
                                                            "sectors": [{"name": "Web <b>", "place": 1, "of": 4}], "path": f"/firm/c7/{pid}"},
                                                 "999": {"place": 1, "of": 12, "path": "/firm/c7/999"}}}

    def fake_get(url, **kw):
        calls.append((url, kw))
        return R()
    monkeypatch.setattr(A.requests, "get", fake_get)
    monkeypatch.setattr(A.threading, "Thread", lambda target, daemon=None: type("T", (), {"start": staticmethod(target)})())
    monkeypatch.setitem(A._listing_status, "t", 0.0)
    monkeypatch.setitem(A._listing_status, "data", None)
    monkeypatch.setitem(A._listing_status, "busy", False)
    assert client.get(f"/api/projects/{pid}/growth").get_json()["directory"] is None  # nicht eingetragen: kein Abruf
    assert calls == []
    A.set_setting(f"listing:{pid}", json.dumps({**GOOD, "name": "Leiste"}))
    d = client.get(f"/api/projects/{pid}/growth").get_json()["directory"]
    assert d["place"] == 3 and d["of"] == 12 and d["stars"] == 4.5 and d["ratings"] == 6
    assert d["url"] == f"https://hyperstead.example/firm/c7/{pid}" and d["sectors"][0] == {"name": "Web <b>", "place": 1, "of": 4}
    assert calls[0][0] == "http://portal.test/api/instance-listing/c7" and calls[0][1]["allow_redirects"] is False
    assert calls[0][1]["headers"]["Authorization"].startswith("Bearer ")
    client.get(f"/api/projects/{pid}/growth")
    assert len(calls) == 1  # Zwischenspeicher: nicht bei jedem Blick fragen


def test_instanz_traut_dem_portal_nicht_blind(client, monkeypatch):
    pid = client.post("/api/projects", json={"name": "Vorsicht"}).get_json()["id"]
    monkeypatch.setattr(A, "CLOUD", True)
    monkeypatch.setenv("PCL_PORTAL_URL", "http://portal.test")
    monkeypatch.setenv("PCL_LABEL", "c7")
    monkeypatch.setenv("PCL_PORTAL_PUBLIC", "http://10.0.0.5:8900")  # IP-Adresse: nie zeigen
    A.set_setting(f"listing:{pid}", json.dumps({**GOOD, "name": "Vorsicht"}))
    monkeypatch.setitem(A._listing_status, "t", time.time())
    monkeypatch.setitem(A._listing_status, "data", {"firms": {str(pid): {"place": "1; drop", "of": True, "stars": "5", "ratings": None,
                                                                          "path": "javascript:alert(1)", "medals": "x‮" * 100}}})
    d = client.get(f"/api/projects/{pid}/growth").get_json()["directory"]
    assert d["place"] is None and d["of"] is None and d["stars"] is None and d["ratings"] == 0
    assert d["url"] == "" and len(d["medals"]) <= 120 and "‮" not in d["medals"]
