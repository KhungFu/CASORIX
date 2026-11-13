"""Verwalter (Instanz je Kunde) und Anbindung des Portals. Docker ist ein Fake."""
import importlib
import re
import sys

import pytest

import docker_api as D


class FakeDocker:
    def __init__(self):
        self.c = {}
        self.log = []

    def inspect(self, name):
        s = self.c.get(name)
        return {"State": {"Status": s["state"]}, "Config": {"Env": s["spec"]["Env"], "Labels": s["spec"]["Labels"]}} if s else None

    def create(self, name, spec):
        self.log.append(("create", name))
        self.c[name] = {"spec": spec, "state": "created"}

    def start(self, name):
        self.c[name]["state"] = "running"

    def stop(self, name):
        self.c[name]["state"] = "exited"

    def remove(self, name):
        self.log.append(("remove", name))
        self.c.pop(name)

    def ensure_network(self, n): pass
    def list_managed(self): return [(n, s["state"]) for n, s in self.c.items()]


@pytest.fixture
def V(monkeypatch):
    monkeypatch.setenv("PCL_SECRET_KEY", "m" * 40)
    sys.modules.pop("verwalter", None)
    v = importlib.import_module("verwalter")
    f = FakeDocker()
    for n in ("inspect", "create", "start", "stop", "remove", "ensure_network", "list_managed"):
        monkeypatch.setattr(D, n, getattr(f, n))
    v.fake = f
    v.app.testing = True
    return v


def H(V):
    import instances
    return {"Authorization": "Bearer " + instances.token()}


def test_ohne_token_verboten(V):
    c = V.app.test_client()
    assert c.post("/instances", json={"label": "c1", "plan": "trial"}).status_code == 401
    assert c.post("/instances", json={"label": "c1", "plan": "trial"}, headers={"Authorization": "Bearer falsch"}).status_code == 401
    assert V.fake.c == {}


def test_spec_ist_abgeschottet(V):
    spec = V.build_spec("c7", "starter", {"PCL_MAIL_HOST": "smtp.x.com", "EVIL": "1", "PCL_CLOUD": "0", "PCL_OWNER_USER": "a\nb"})
    hc = spec["HostConfig"]
    assert hc["ReadonlyRootfs"] and hc["CapDrop"] == ["ALL"] and hc["Privileged"] is False
    assert "no-new-privileges:true" in hc["SecurityOpt"] and hc["Memory"] == 1024 ** 3
    assert "Binds" not in hc and hc["Mounts"][0]["Source"] == "hs-data-c7"  # nur das eigene Volumen
    env = dict(e.split("=", 1) for e in spec["Env"])
    assert env["PCL_CLOUD"] == "1" and env["PCL_PLAN_KEY"] == "starter" and "EVIL" not in env and "PCL_OWNER_USER" not in env
    assert env["PCL_PLAN"] == "active" and env["PCL_MAIL_HOST"] == "smtp.x.com"
    assert len(env["PCL_SECRET_KEY"]) >= 32


def test_testkunde_nicht_freigeschaltet_und_schluessel_je_kunde(V):
    env = dict(e.split("=", 1) for e in V.build_spec("c1", "trial", {})["Env"])
    assert "PCL_PLAN" not in env
    assert V.instance_key("c1") != V.instance_key("c2") and V.instance_key("c1") == V.instance_key("c1")


def test_pro_hat_mehr_leistung(V):
    assert V.build_spec("c1", "pro", {})["HostConfig"]["Memory"] > V.build_spec("c1", "business", {})["HostConfig"]["Memory"]


def test_anlegen_status_stufe_aendern(V):
    c = V.app.test_client()
    r = c.post("/instances", json={"label": "c3", "plan": "trial", "env": {"PCL_OWNER_USER": "anna"}}, headers=H(V))
    assert r.status_code == 200 and r.get_json()["state"] == "running"
    assert c.post("/instances", json={"label": "c3", "plan": "trial"}, headers=H(V)).status_code == 200  # nochmal = nichts doppelt
    assert [x for x in V.fake.log if x[0] == "create"] == [("create", "hs-c3")]
    r = c.post("/instances/c3/plan", json={"plan": "business"}, headers=H(V))
    assert r.get_json()["state"] == "running" and r.get_json()["plan"] == "business"
    env = dict(e.split("=", 1) for e in V.fake.c["hs-c3"]["spec"]["Env"])
    assert env["PCL_PLAN_KEY"] == "business" and env["PCL_PLAN"] == "active" and env["PCL_OWNER_USER"] == "anna"
    assert c.post("/instances/c3/plan", json={"plan": "gold"}, headers=H(V)).status_code == 400
    assert c.delete("/instances/c3", headers=H(V)).get_json()["state"] == "missing"


def test_ungueltiges_label_und_limit(V, monkeypatch):
    c = V.app.test_client()
    for bad in ("x1", "c", "c1;rm", "../etc", "C1"):
        assert c.post("/instances", json={"label": bad, "plan": "trial"}, headers=H(V)).status_code == 400
    monkeypatch.setattr(V, "MAX_INSTANCES", 1)
    assert c.post("/instances", json={"label": "c1", "plan": "trial"}, headers=H(V)).status_code == 200
    assert c.post("/instances", json={"label": "c2", "plan": "trial"}, headers=H(V)).status_code == 429


# ---------- Portal <-> Verwalter ----------
@pytest.fixture
def PP(tmp_path, monkeypatch):
    monkeypatch.setenv("PORTAL_DB", str(tmp_path / "p.db"))
    monkeypatch.setenv("PCL_SECRET_KEY", "k" * 40)
    monkeypatch.setenv("VERWALTER", "1")
    sys.modules.pop("portal", None)
    p = importlib.import_module("portal")
    p.init_db()
    p.put("setup_done", "1")
    p.put("base_url", "https://hs.example.com")
    p.put("instance_domain", "apps.example.com")
    calls = {"create": [], "plan": []}
    monkeypatch.setattr(p.IN, "create", lambda cid, plan, env: (calls["create"].append((cid, plan, env)) or {"state": "running"}))
    monkeypatch.setattr(p.IN, "set_plan", lambda cid, plan: calls["plan"].append((cid, plan)) or {"state": "running"})
    p.calls = calls
    p.app.testing = True
    return p


def kunde_login(P, user="anna"):
    c = P.app.test_client()
    r = c.get("/register")
    t = re.search(r'name="_csrf" value="([0-9a-f]+)"', r.get_data(as_text=True)).group(1)
    c.post("/register", data={"_csrf": t, "user": user, "email": f"{user}@example.com", "password": "correct horse battery", "plan": "trial"})
    return c


def test_konto_seite_legt_instanz_an_und_zeigt_link(PP):
    c = kunde_login(PP)
    h = c.get("/account").get_data(as_text=True)
    cid, plan, env = PP.calls["create"][0]
    assert plan == "trial" and env["PCL_OWNER_USER"] == "anna" and env["PCL_OWNER_PWHASH"].startswith("scrypt$")
    assert env["PCL_BASE_URL"] == f"https://c{cid}.apps.example.com"
    assert f"https://c{cid}.apps.example.com" in h and "Open Hyperstead" in h
    c.get("/account")
    assert len(PP.calls["create"]) == 1  # laeuft schon: nicht nochmal


def test_instanz_fehler_bleibt_pending_und_wird_spaeter_wiederholt(PP, monkeypatch):
    def boom(*a):
        raise RuntimeError("Verwalter down")
    monkeypatch.setattr(PP.IN, "create", boom)
    c = kunde_login(PP)
    h = c.get("/account").get_data(as_text=True)
    assert "being prepared" in h
    row = PP.q1("SELECT * FROM customers")
    assert row["inst"] == "pending" and "down" in row["inst_note"]
    # innerhalb einer Minute kein neuer Versuch
    n = []
    monkeypatch.setattr(PP.IN, "create", lambda *a: n.append(1) or {"state": "running"})
    c.get("/account")
    assert n == []
    PP.ex("UPDATE customers SET inst_try=0")
    c.get("/account")
    assert n == [1]


def test_stufe_aendern_geht_an_die_instanz(PP):
    op = PP.app.test_client()
    c = kunde_login(PP)
    c.get("/account")
    cid = PP.q1("SELECT id FROM customers")["id"]
    PP.ex("INSERT INTO operator(username,email,pw,created) VALUES('boss','b@example.com',?,0)", (PP.KO.hash_password("correct horse battery"),))
    op.set_cookie("pcl_op", PP.cookie_for(PP.operator()))
    t = re.search(r'name="_csrf" value="([0-9a-f]+)"', op.get("/admin").get_data(as_text=True)).group(1)
    assert op.post("/admin/activate", data={"_csrf": t, "id": cid, "plan": "business"}).status_code == 302
    assert PP.calls["plan"] == [(cid, "business")]


def test_domain_ok_fuer_caddy(PP):
    c = kunde_login(PP)
    c.get("/account")
    cid = PP.q1("SELECT id FROM customers")["id"]
    t = PP.app.test_client()
    assert t.get("/_domain_ok?domain=hs.example.com").status_code == 200
    assert t.get(f"/_domain_ok?domain=c{cid}.apps.example.com").status_code == 200
    for bad in ("c999.apps.example.com", "evil.com", f"c{cid}.apps.example.com.evil.com", ""):
        assert t.get("/_domain_ok?domain=" + bad).status_code == 404


def test_konto_wird_in_der_instanz_angelegt(monkeypatch, tmp_path):
    """Der Kunde meldet sich in seiner Instanz mit denselben Daten an (Hash aus dem Portal)."""
    import app as A
    import konten as KO
    h = KO.hash_password("correct horse battery")
    monkeypatch.setattr(A, "ACCOUNTS", True)
    monkeypatch.setenv("PCL_OWNER_USER", "anna")
    monkeypatch.setenv("PCL_OWNER_EMAIL", "anna@example.com")
    monkeypatch.setenv("PCL_OWNER_PWHASH", h)
    A.ex("DELETE FROM accounts")
    with A.closing(A.conn()) as c:
        A.seed_owner(c)
        A.seed_owner(c)  # zweites Mal: nichts doppelt
    rows = A.q("SELECT * FROM accounts") if hasattr(A, "q") else None
    acc = A.q1("SELECT * FROM accounts")
    assert acc["username"] == "anna" and acc["verified"] == 1 and KO.verify_password("correct horse battery", acc["pw"])
    assert A.q1("SELECT COUNT(*) AS n FROM accounts")["n"] == 1
    A.ex("DELETE FROM accounts")
