"""Monatswertung des Firmenverzeichnisses (Paket F3): Rohzahlen aus der Instanz, Portal prueft und rechnet selbst,
Platz 1..N nur fuer gewertete Firmen, Festschreiben nach Monatsende, Medaillenbilanz."""
import calendar
import importlib
import sys
import time

import pytest

import rangliste as RL
import wertung as WT
from conftest import A, make_agent

GOOD = {"on": True, "name": "Firma", "sectors": ["web"], "about": "Ads.", "services": ["Websites"], "langs": ["de"], "country": "AT"}


# ---------- reine Rechnung ----------
def test_monate():
    assert WT.prev_month("2027-01") == "2026-12" and WT.prev_month("2026-12") == "2026-11"
    assert WT.month_end("2026-12") == calendar.timegm((2027, 1, 1, 0, 0, 0))
    assert WT.valid_month("2026-12") and not WT.valid_month("2026-13") and not WT.valid_month("x")


def test_zaehlen_doppelt_und_tagesgrenze():
    a = WT.month_start("2026-12") + 3600
    closed = [(a + i, i, "same title") for i in range(5)] + [(a + 100 + i, 100 + i, f"t{i}") for i in range(20)]
    st = WT.count_month(closed, {101, 102}, [(a, 7), (a, 7), (WT.month_start("2026-11"), 8)], "2026-12")
    assert st["accepted"] == WT.PER_DAY  # gleicher Titel nur einmal, hoechstens 10 je Tag
    assert st["clean"] == WT.PER_DAY - 2 and st["failed"] == 1


def test_portal_begrenzt_zahlen():
    assert WT.clean_stats({"accepted": 10 ** 9, "clean": 10 ** 9, "failed": -5}, "2026-02") == {"accepted": 280, "clean": 280, "failed": 0}
    assert WT.clean_stats({"accepted": "x", "clean": [1]}, "2026-02") == {"accepted": 0, "clean": 0, "failed": 0}
    assert WT.clean_stats({"accepted": 3, "clean": 9}, "2026-02")["clean"] == 3


def test_wert_und_reihenfolge():
    good = {"accepted": 20, "clean": 20, "failed": 0}
    rework = {"accepted": 20, "clean": 10, "failed": 0}
    assert WT.score(good) > WT.score(rework)
    assert WT.score(good, reaction=1.0) == pytest.approx(WT.score(good))  # fehlende Teile werden verteilt
    assert WT.score(good, reaction=0.0) < WT.score(good)
    assert WT.reaction_share([]) is None
    now = 10 ** 6
    assert WT.reaction_share([(now - 50 * 3600, now - 49 * 3600), (now - 50 * 3600, 0), (now - 3600, 0)], now) == 0.5
    es = [{"key": 1, "stats": rework, "created": 1, "sectors": ["web"]}, {"key": 2, "stats": good, "created": 2, "sectors": ["web", "media"]},
          {"key": 3, "stats": {"accepted": 2, "clean": 2, "failed": 0}, "created": 0, "sectors": ["web"]}]
    r = WT.rank(es)
    assert [x["key"] for x in r] == [2, 1, 3] and [x["place"] for x in r] == [1, 2, None]
    assert r[0]["sector_places"] == {"web": 1, "media": 1} and r[2]["sector_places"] == {}
    assert WT.tally([1, 1, 3, 12, None]) == {"gold": 2, "silver": 0, "bronze": 1, "top10": 3, "best": 1, "months": 4}


# ---------- Portal ----------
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


def melden(P, label, firms):
    return P.app.test_client().post(f"/api/instance-listing/{label}", json={"firms": firms},
                                    headers={"Authorization": "Bearer " + RL.listing_token(P.IN.instance_key(label))})


def test_festschreiben_medaillen_und_nie_mehr_aendern(P):
    for cid in (1, 2):
        P.ex("INSERT INTO customers(id,username,email,pw,verified,plan,created) VALUES(?,?,?,?,1,'pro',0)", (cid, f"u{cid}", f"u{cid}@example.com", "x"))
    cur = WT.month_key()
    prev = WT.prev_month(cur)
    st = lambda n, c: {prev: {"accepted": n, "clean": c, "failed": 0}, cur: {"accepted": 5, "clean": 5, "failed": 0}}
    melden(P, "c1", [{"pid": 1, "profile": {**GOOD, "name": "Alpha"}, "stats": st(20, 20)}, {"pid": 2, "profile": {**GOOD, "name": "Beta"}, "stats": st(20, 5)}])
    melden(P, "c2", [{"pid": 1, "profile": {**GOOD, "name": "Gamma"}, "stats": st(1, 1)}])
    later = WT.month_start(cur) + WT.FREEZE_GRACE + 10
    if time.time() < later:  # frueh im Monat: noch nicht festschreiben
        assert not P.rank_freeze_due(WT.month_start(cur) + 60)
    assert P.rank_freeze_due(max(later, time.time()))
    got = {(r["label"], r["pid"]): r["place"] for r in P.q_all("SELECT * FROM rank_months WHERE month=?", (prev,))}
    assert got == {("c1", 1): 1, ("c1", 2): 2, ("c2", 1): None}
    assert not P.rank_freeze_due(max(later, time.time()))  # nur einmal
    # spaetere Meldung fuer den festgeschriebenen Monat aendert nichts
    melden(P, "c1", [{"pid": 1, "profile": {**GOOD, "name": "Alpha"}, "stats": st(0, 0)}, {"pid": 2, "profile": {**GOOD, "name": "Beta"}, "stats": st(30, 30)}])
    assert P.q1("SELECT data FROM listing_stats WHERE label='c1' AND pid=1 AND month=?", (prev,))["data"].startswith('{"accepted": 20')
    h = P.app.test_client().get("/firm/c1/1").get_data(as_text=True)
    assert "🥇 1×" in h and "best place 1" in h
    assert "🥈 1×" in P.app.test_client().get("/ranking").get_data(as_text=True)
    h = P.app.test_client().get("/ranking/how").get_data(as_text=True)
    assert "40 %" in h and "Work accepted without rework" in h
    P.anonymize_customer(1)
    assert P.q_all("SELECT * FROM rank_months WHERE customer=1") == [] and P.q_all("SELECT * FROM listing_stats WHERE label='c1'") == []


def test_reaktion_auf_anfragen_zaehlt(P):
    P.ex("INSERT INTO customers(id,username,email,pw,verified,plan,created) VALUES(1,'u1','u1@example.com','x',1,'pro',0)")
    cur = WT.month_key()
    s = {cur: {"accepted": 10, "clean": 10, "failed": 0}}
    melden(P, "c1", [{"pid": 1, "profile": {**GOOD, "name": "Schnell"}, "stats": s}, {"pid": 2, "profile": {**GOOD, "name": "Langsam"}, "stats": s}])
    t = time.time() - 72 * 3600 if time.time() - 72 * 3600 >= WT.month_start(cur) else WT.month_start(cur)
    for pid, ans in ((1, t + 3600), (2, 0)):
        P.ex("INSERT INTO requests(sender,from_name,to_label,to_pid,to_customer,to_name,subject,body,status,created,updated,answered) VALUES(9,'x','c1',?,1,'y','s','b','new',?,?,?)",
             (pid, t, t, ans))
    rows = P._listing_rows(now=t + 50 * 3600)
    assert [x["name"] for x in rows] == ["Schnell", "Langsam"]


# ---------- Instanz ----------
def test_instanz_meldet_nur_zahlen_echter_ki(client, monkeypatch):
    pid = client.post("/api/projects", json={"name": "Zahl"}).get_json()["id"]
    real = make_agent(pid, "CEO", provider="openai")
    mock = make_agent(pid, "Mock")
    now = time.time()
    def task(agent, title, parent=None):
        return A.ex("INSERT INTO tasks(project_id,agent_id,parent_task_id,title,status,created,updated) VALUES(?,?,?,?,?,?,?)",
                    (pid, agent, parent, title, "done", now, now))
    t1, t2, t3 = task(real, "Geheimer Titel A"), task(real, "B"), task(mock, "C")
    kid = task(real, "Kind", t1)
    for t in (t1, t2, t3, kid):
        A.log("inbox_closed", "x", pid, real, t)
    A.log("inbox_rework", "x", pid, real, t2)
    A.log("task_failed", "x", pid, real, task(real, "F"))
    st = A.listing_stats(pid)[WT.month_key()]
    assert st == {"accepted": 2, "clean": 1, "failed": 1}
    monkeypatch.setattr(A, "CLOUD", True)
    monkeypatch.setenv("PCL_PORTAL_URL", "http://portal.test")
    monkeypatch.setenv("PCL_LABEL", "c7")
    A.set_setting(f"listing:{pid}", '{"on": true, "name": "Zahl", "sectors": ["web"], "about": "a", "services": ["b"], "langs": ["de"], "country": "AT"}')
    body = A.listing_payload()
    assert body["firms"][0]["stats"][WT.month_key()]["accepted"] == 2
    assert "Geheimer Titel" not in str(body)  # nur Zahlen, nie Titel
