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
        return {"State": {"Status": s["state"]}, "Config": {"Env": s["spec"]["Env"], "Labels": s["spec"]["Labels"]},
                "HostConfig": {"PortBindings": s["spec"]["HostConfig"].get("PortBindings", {})}} if s else None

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

    def wait(self, name, timeout=900):
        self.log.append(("wait", name))
        return self.code if hasattr(self, "code") else 0

    def ensure_volume(self, n): self.log.append(("volume", n))
    def ensure_network(self, n): pass
    def ensure_instance_network(self, label):
        self.log.append(("net", label))
        return "hs-net-" + label
    def connect(self, net, c): self.log.append(("connect", net, c))
    def disconnect(self, net, c): self.log.append(("disconnect", net, c))
    def remove_network(self, net): self.log.append(("rmnet", net))
    def remove_volume(self, n):
        D.VOLUME_RE.fullmatch(n) or (_ for _ in ()).throw(ValueError("invalid instance volume name"))
        self.log.append(("rmvol", n))
    def list_managed(self): return [(n, s["state"]) for n, s in self.c.items()]


@pytest.fixture
def V(monkeypatch):
    monkeypatch.setenv("PCL_SECRET_KEY", "m" * 40)
    sys.modules.pop("verwalter", None)
    v = importlib.import_module("verwalter")
    f = FakeDocker()
    for n in ("inspect", "create", "start", "stop", "remove", "ensure_network", "ensure_instance_network", "connect", "disconnect", "remove_network", "list_managed", "wait", "ensure_volume", "remove_volume"):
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
    assert hc["NetworkMode"] == "hs-net-c7" and list(spec["NetworkingConfig"]["EndpointsConfig"]) == ["hs-net-c7"]  # eigenes Netz je Instanz
    env = dict(e.split("=", 1) for e in spec["Env"])
    assert env["PCL_CLOUD"] == "1" and env["PCL_PLAN_KEY"] == "starter" and "EVIL" not in env and "PCL_OWNER_USER" not in env
    assert env["PCL_PLAN"] == "active" and "PCL_MAIL_HOST" not in env  # Betreiber-Mailzugang nie in der Instanz (I-2)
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
    monkeypatch.setattr(p.IN, "set_plan", lambda cid, plan, firms=None: calls["plan"].append((cid, plan)) or {"state": "running"})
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
    assert 'href="/open"' in h and "Open Hyperstead" in h
    r = c.get("/open")
    assert r.status_code == 302 and r.headers["Location"].startswith(f"https://c{cid}.apps.example.com/sso?t=")
    c.get("/account")
    assert len(PP.calls["create"]) == 1  # laeuft schon: nicht nochmal


def test_instanz_fehler_bleibt_pending_und_wird_spaeter_wiederholt(PP, monkeypatch):
    def boom(*a):
        raise RuntimeError("Verwalter down")
    monkeypatch.setattr(PP.IN, "create", boom)
    c = kunde_login(PP)
    h = c.get("/account").get_data(as_text=True)
    assert "could not be started yet" in h and "Verwalter down" not in h  # Grund nur fuer den Betreiber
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
    PP.ex("INSERT INTO operator(username,email,pw,created) VALUES('boss','b@example.com',?,0)", (__import__("konten").hash_password("correct horse battery"),))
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


# ---------- Backups ----------
def test_backup_spec_ist_streng(V):
    s = V.backup_spec("c7")
    hc = s["HostConfig"]
    assert hc["NetworkMode"] == "none" and hc["ReadonlyRootfs"] and hc["CapDrop"] == ["ALL"] and hc["CapAdd"] == ["DAC_READ_SEARCH"] and hc["Privileged"] is False
    data = [m for m in hc["Mounts"] if m["Target"] == "/data"][0]
    assert data["Source"] == "hs-data-c7" and data["ReadOnly"] is True
    assert "c7-" in s["Cmd"][0] and "tail -n +8" in s["Cmd"][0]


def test_backup_haelt_instanz_an_und_startet_sie_wieder(V):
    c = V.app.test_client()
    c.post("/instances", json={"label": "c1", "plan": "trial"}, headers=H(V))
    assert V.backup_all() is True
    assert V.LAST["results"] == {"c1": "ok"}
    assert V.fake.c["hs-c1"]["state"] == "running"  # wieder gestartet
    assert "hs-backup-c1" not in V.fake.c  # Hilfs-Container weg
    assert ("volume", "hs-backups") in V.fake.log


def test_backup_fehler_einer_instanz_stoppt_die_anderen_nicht(V):
    c = V.app.test_client()
    for lbl in ("c1", "c2"):
        c.post("/instances", json={"label": lbl, "plan": "trial"}, headers=H(V))
    V.fake.code = 1
    V.backup_all()
    assert all(v.startswith("error") for v in V.LAST["results"].values()) and len(V.LAST["results"]) == 2
    assert V.fake.c["hs-c1"]["state"] == "running" and V.fake.c["hs-c2"]["state"] == "running"


def test_backup_api_braucht_token(V):
    c = V.app.test_client()
    assert c.get("/backups").status_code == 401 and c.post("/backups/run").status_code == 401
    assert c.get("/backups", headers=H(V)).get_json()["running"] is False


def test_portal_zeigt_backupstand(PP, monkeypatch):
    monkeypatch.setattr(PP.IN, "backups", lambda: {"time": 1700000000, "running": False, "results": {"c1": "ok", "c2": "error: boom"}})
    got = []
    monkeypatch.setattr(PP.IN, "backup_run", lambda: got.append(1))
    with PP.app.test_request_context("/"):
        h = PP.backup_box()
    assert "2 instance(s), 1 failed" in h and "c2: error: boom" in h


def test_stufe_aendern_mit_eingestellter_firmenzahl(V):
    c = V.app.test_client()
    c.post("/instances", json={"label": "c1", "plan": "starter", "env": {"PCL_FIRM_LIMIT": "1"}}, headers=H(V))
    r = c.post("/instances/c1/plan", json={"plan": "business", "firms": 7}, headers=H(V))
    assert r.status_code == 200
    assert "PCL_FIRM_LIMIT=7" in V.fake.c["hs-c1"]["spec"]["Env"]
    c.post("/instances/c1/plan", json={"plan": "pro"}, headers=H(V))  # ohne Zahl: alter Wert faellt weg
    assert not any(x.startswith("PCL_FIRM_LIMIT") for x in V.fake.c["hs-c1"]["spec"]["Env"])
    assert c.post("/instances/c1/plan", json={"plan": "pro", "firms": -1}, headers=H(V)).status_code == 400


def test_instanz_port_nur_mit_einstellung(V, monkeypatch):
    c = V.app.test_client()
    c.post("/instances", json={"label": "c1", "plan": "trial"}, headers=H(V))
    assert "PortBindings" not in V.fake.c["hs-c1"]["spec"]["HostConfig"]  # Standard: kein Port nach aussen
    monkeypatch.setenv("PCL_INSTANCE_PORT_BASE", "9100")
    monkeypatch.setenv("PORTAL_BIND", "0.0.0.0")
    c.post("/instances", json={"label": "c7", "plan": "trial"}, headers=H(V))
    pb = V.fake.c["hs-c7"]["spec"]["HostConfig"]["PortBindings"]["8787/tcp"][0]
    assert pb == {"HostIp": "0.0.0.0", "HostPort": "9107"}


def test_portal_zeigt_testadresse_im_heimnetz(PP, monkeypatch):
    monkeypatch.setenv("PCL_INSTANCE_PORT_BASE", "9100")
    PP.put("instance_domain", "")
    kunde_login(PP)
    cu = dict(PP.q1("SELECT * FROM customers"))
    cu["inst"] = "running"
    PP.put("base_url", "")
    with PP.app.test_request_context("/", headers={"Host": "192.168.1.20:8800"}):
        assert PP.instance_link(cu) == f"http://192.168.1.20:{9100 + cu['id']}"  # ohne eingetragene Adresse: aus dem Host-Kopf
    PP.put("base_url", "http://192.168.1.20:8800")
    with PP.app.test_request_context("/", headers={"Host": "boese.example.net"}):
        assert PP.instance_link(cu) == f"http://192.168.1.20:{9100 + cu['id']}"  # mit eingetragener Adresse zaehlt ein erfundener Host-Kopf nicht
    monkeypatch.delenv("PCL_INSTANCE_PORT_BASE")
    with PP.app.test_request_context("/", headers={"Host": "192.168.1.20:8800"}):
        assert PP.instance_link(cu) == "" and "address will be shown" in PP.inst_html(cu)


def test_betreiber_kann_instanz_neu_versuchen(PP, monkeypatch):
    import re as _re
    monkeypatch.setattr(PP.IN, "create", lambda *a: (_ for _ in ()).throw(RuntimeError("Verwalter 500: no such image")))
    c = kunde_login(PP)
    c.get("/account")
    op = PP.app.test_client()
    PP.ex("INSERT OR IGNORE INTO operator(username,email,pw,created) VALUES('boss','b@example.com',?,0)", (__import__("konten").hash_password("correct horse battery"),))
    PP.put("setup_done", "1")
    t = _re.search(r'name="_csrf" value="([0-9a-f]+)"', op.get("/admin/login").get_data(as_text=True)).group(1)
    op.post("/admin/login", data={"_csrf": t, "user": "boss", "password": "correct horse battery"})
    h = op.get("/admin").get_data(as_text=True)
    assert "no such image" in h and "Retry instance" in h
    monkeypatch.setattr(PP.IN, "create", lambda *a: {"state": "running"})
    t = _re.search(r'name="_csrf" value="([0-9a-f]+)"', h).group(1)
    cid = PP.q1("SELECT id FROM customers")["id"]
    assert op.post("/admin/retry", data={"_csrf": t, "id": cid}).status_code == 302
    assert PP.q1("SELECT inst FROM customers")["inst"] == "running"


def test_instanz_link_mit_https_ueber_caddy_ohne_domain(PP, monkeypatch):
    monkeypatch.setenv("PCL_INSTANCE_TLS_BASE", "9200")
    PP.put("instance_domain", "")
    PP.put("base_url", "https://assis.example.com")
    c = kunde_login(PP)
    h = c.get("/account").get_data(as_text=True)
    cid = PP.q1("SELECT id FROM customers")["id"]
    assert 'href="/open"' in h
    assert c.get("/open").headers["Location"].startswith(f"https://assis.example.com:{9200 + cid}/sso?t=")
    # Caddyfile und Compose kennen genau diese Ports
    cf = open("deploy/cloud/Caddyfile.simple", encoding="utf-8").read()
    assert f"{{$PORTAL_HOST}}:{9200 + cid}" in cf and "import inst" in cf
    assert "9201-9209:9201-9209" in open("deploy/cloud/docker-compose.yml", encoding="utf-8").read()


def test_bestehende_instanz_wird_bei_neuem_port_zugang_neu_angelegt(V, monkeypatch):
    monkeypatch.setenv("PCL_INSTANCE_PORT_BASE", "9100")
    monkeypatch.setenv("PORTAL_BIND", "127.0.0.1")
    c = V.app.test_client()
    c.post("/instances", json={"label": "c1", "plan": "trial", "env": {"PCL_FIRM_LIMIT": "3"}}, headers=H(V))
    assert V.fake.c["hs-c1"]["spec"]["HostConfig"]["PortBindings"]["8787/tcp"][0]["HostIp"] == "127.0.0.1"
    n = len(V.fake.log)
    c.post("/instances", json={"label": "c1", "plan": "trial", "env": {"PCL_FIRM_LIMIT": "3"}}, headers=H(V))
    assert len(V.fake.log) == n  # unveraendert: nichts neu angelegt
    monkeypatch.setenv("PORTAL_BIND", "0.0.0.0")  # doctor.sh --lan
    c.post("/instances", json={"label": "c1", "plan": "trial", "env": {"PCL_FIRM_LIMIT": "3"}}, headers=H(V))
    spec = V.fake.c["hs-c1"]["spec"]
    assert spec["HostConfig"]["PortBindings"]["8787/tcp"][0] == {"HostIp": "0.0.0.0", "HostPort": "9101"}
    assert "PCL_FIRM_LIMIT=3" in spec["Env"] and V.fake.c["hs-c1"]["state"] == "running"


def test_betreiber_aendert_oeffentliche_adresse(PP):
    import re as _re
    op = PP.app.test_client()
    PP.ex("INSERT OR IGNORE INTO operator(username,email,pw,created) VALUES('boss','b@example.com',?,0)", (__import__("konten").hash_password("correct horse battery"),))
    PP.put("setup_done", "1")
    PP.put("base_url", "http://192.168.0.150:8800")
    t = _re.search(r'name="_csrf" value="([0-9a-f]+)"', op.get("/admin/login").get_data(as_text=True)).group(1)
    op.post("/admin/login", data={"_csrf": t, "user": "boss", "password": "correct horse battery"})
    h = op.get("/admin").get_data(as_text=True)
    t = _re.search(r'name="_csrf" value="([0-9a-f]+)"', h).group(1)
    assert op.post("/admin/address", data={"_csrf": t, "base": "ftp://x"}).status_code == 400
    assert op.post("/admin/address", data={"_csrf": t, "base": "https://assis.example.com/"}).status_code == 302
    assert PP.get("base_url") == "https://assis.example.com"


def test_image_aktualisieren_behaelt_stufe_einstellungen_und_zustand(V):
    c = V.app.test_client()
    c.post("/instances", json={"label": "c1", "plan": "business", "env": {"PCL_FIRM_LIMIT": "7"}}, headers=H(V))
    c.post("/instances", json={"label": "c2", "plan": "starter"}, headers=H(V))
    V.fake.c["hs-c2"]["state"] = "exited"
    V.fake.log.clear()
    assert V.refresh_image("c1")["state"] == "running"
    assert V.refresh_image("c2")["state"] != "running"  # gestoppt bleibt gestoppt
    assert ("remove", "hs-c1") in V.fake.log and ("create", "hs-c1") in V.fake.log
    spec = V.fake.c["hs-c1"]["spec"]
    assert "PCL_FIRM_LIMIT=7" in spec["Env"] and spec["Labels"]["hyperstead.plan"] == "business"
    assert any(m["Source"] == "hs-data-c1" for m in spec["HostConfig"]["Mounts"])  # Datenvolumen bleibt
    with pytest.raises(D.DockerError):
        V.refresh_image("c9")


def test_nur_angelegte_instanz_wird_gestartet(V):
    """ABI 2026-12-19: hs-c4 stand auf "created" (start.sh legte den Verwalter mitten im Update neu an) -> 502 bei Open Hyperstead."""
    c = V.app.test_client()
    for lbl in ("c1", "c2", "c3"):
        c.post("/instances", json={"label": lbl, "plan": "trial"}, headers=H(V))
    V.fake.c["hs-c1"]["state"] = "created"
    V.fake.c["hs-c2"]["state"] = "exited"
    assert V.refresh_image("c1")["state"] == "running"  # created bleibt nicht aus
    assert V.refresh_image("c2")["state"] != "running"  # bewusst gestoppt bleibt gestoppt (Docker: "created" mit Label)
    V.fake.c["hs-c3"]["state"] = "created"
    assert V.start_stuck() == ["c3"] and V.fake.c["hs-c3"]["state"] == "running"
    assert V.fake.c["hs-c2"]["state"] != "running"
    assert c.post("/instances", json={"label": "c2", "plan": "trial"}, headers=H(V)).get_json()["state"] != "running"
    V.fake.c["hs-c3"]["state"] = "created"  # Portal fragt beim Oeffnen erneut an: vorhandene created-Instanz wird gestartet
    assert c.post("/instances", json={"label": "c3", "plan": "trial"}, headers=H(V)).get_json()["state"] == "running"


def test_instanz_bekommt_eigenes_netz_und_portal_proxy_werden_verbunden(V, monkeypatch):
    monkeypatch.setenv("PCL_PORTAL_CONTAINER", "hyperstead-portal")
    monkeypatch.setenv("PCL_PROXY_CONTAINER", "hyperstead-caddy")
    c = V.app.test_client()
    c.post("/instances", json={"label": "c4", "plan": "starter"}, headers=H(V))
    c.post("/instances", json={"label": "c5", "plan": "starter"}, headers=H(V))
    assert V.fake.c["hs-c4"]["spec"]["HostConfig"]["NetworkMode"] == "hs-net-c4"
    assert V.fake.c["hs-c5"]["spec"]["HostConfig"]["NetworkMode"] == "hs-net-c5"  # getrennt von c4
    conns = [x for x in V.fake.log if x[0] == "connect"]
    assert ("connect", "hs-net-c4", "hyperstead-portal") in conns and ("connect", "hs-net-c4", "hyperstead-caddy") in conns
    assert not any(x[1] == "hs-net-c4" and x[2] == "hs-c5" for x in conns)  # keine Instanz sieht die andere
    V.fake.log.clear()
    assert c.delete("/instances/c4", headers=H(V)).get_json()["state"] == "missing"
    assert ("rmnet", "hs-net-c4") in V.fake.log and ("disconnect", "hs-net-c4", "hyperstead-portal") in V.fake.log


def test_stufe_und_image_aktualisieren_ziehen_ins_eigene_netz_um(V):
    c = V.app.test_client()
    c.post("/instances", json={"label": "c6", "plan": "starter"}, headers=H(V))
    V.fake.log.clear()
    V.refresh_image("c6")
    V.change_plan("c6", "business")
    assert [x for x in V.fake.log if x[0] == "net"] == [("net", "c6"), ("net", "c6")]
    assert V.fake.c["hs-c6"]["spec"]["HostConfig"]["NetworkMode"] == "hs-net-c6"


def test_loeschen_scheitert_nicht_am_netz(V, monkeypatch):
    monkeypatch.setattr(D, "remove_network", lambda n: (_ for _ in ()).throw(D.DockerError(409, "network has active endpoints")))
    c = V.app.test_client()
    c.post("/instances", json={"label": "c8", "plan": "starter"}, headers=H(V))
    assert c.delete("/instances/c8", headers=H(V)).get_json()["state"] == "missing"


# ---------- Paket UI-Fixes: Kunde endgueltig entfernen ----------
def test_entfernen_sichert_dann_loescht_nur_diese_instanz(V):
    c = V.app.test_client()
    for lbl in ("c1", "c2"):
        c.post("/instances", json={"label": lbl, "plan": "starter"}, headers=H(V))
    V.fake.log.clear()
    r = c.post("/instances/c2/purge", json={"confirm": "c2"}, headers=H(V))
    assert r.status_code == 200 and r.get_json() == {"label": "c2", "state": "missing", "backup": True, "backups_dropped": False}
    log = V.fake.log
    assert ("create", "hs-backup-c2") in log and log.index(("create", "hs-backup-c2")) < log.index(("remove", "hs-c2"))  # erst Sicherung
    assert ("rmnet", "hs-net-c2") in log and ("rmvol", "hs-data-c2") in log
    assert "hs-c1" in V.fake.c  # andere Instanz unberuehrt
    assert not [x for x in log if "c1" in str(x)]


def test_entfernen_ohne_token_und_ohne_bestaetigung_verboten(V):
    c = V.app.test_client()
    c.post("/instances", json={"label": "c4", "plan": "starter"}, headers=H(V))
    assert c.post("/instances/c4/purge", json={"confirm": "c4"}).status_code == 401
    assert c.post("/instances/c4/purge", json={"confirm": "c5"}, headers=H(V)).status_code == 400
    assert c.post("/instances/c4/purge", json={}, headers=H(V)).status_code == 400
    assert c.post("/instances/c4;x/purge", json={"confirm": "c4;x"}, headers=H(V)).status_code in (400, 404)
    assert "hs-c4" in V.fake.c


def test_entfernen_bricht_ab_wenn_sicherung_scheitert(V):
    c = V.app.test_client()
    c.post("/instances", json={"label": "c5", "plan": "starter"}, headers=H(V))
    V.fake.code = 1  # Sicherung scheitert
    V.fake.log.clear()
    r = c.post("/instances/c5/purge", json={"confirm": "c5"}, headers=H(V))
    assert r.status_code == 502 and "backup failed" in r.get_json()["error"]
    assert "hs-c5" in V.fake.c and not [x for x in V.fake.log if x[0] in ("rmvol", "rmnet")]
    r = c.post("/instances/c5/purge", json={"confirm": "c5", "no_backup": True}, headers=H(V))  # nur ausdruecklich ohne Sicherung
    assert r.status_code == 200 and r.get_json()["backup"] is False and ("rmvol", "hs-data-c5") in V.fake.log


def test_entfernen_verweigert_fremden_container(V):
    c = V.app.test_client()
    V.fake.c["hs-c9"] = {"state": "running", "spec": {"Env": [], "Labels": {"hyperstead.managed": "1", "hyperstead.label": "c7"}, "HostConfig": {}}}
    assert c.post("/instances/c9/purge", json={"confirm": "c9"}, headers=H(V)).status_code in (409, 502)
    assert "hs-c9" in V.fake.c


def test_volumenname_streng():
    for bad in ("hs-data-", "hs-data-c1;rm", "hs-backups", "*", "hs-data-c1/../x", "hs-data-cx", ""):
        with pytest.raises(ValueError):
            D.remove_volume(bad)


def _op_login(P):
    op = P.app.test_client()
    P.ex("INSERT OR IGNORE INTO operator(username,email,pw,created) VALUES('boss','b@example.com',?,0)", (__import__("konten").hash_password("correct horse battery"),))
    t = re.search(r'name="_csrf" value="([0-9a-f]+)"', op.get("/admin/login").get_data(as_text=True)).group(1)
    op.post("/admin/login", data={"_csrf": t, "user": "boss", "password": "correct horse battery"})
    return op


def test_betreiber_entfernt_kunde_mit_bestaetigung_und_audit(PP, monkeypatch):
    purged = []
    monkeypatch.setattr(PP.IN, "purge", lambda cid, no_backup=False, drop_backups=False: purged.append((cid, no_backup)) or {})
    c = kunde_login(PP)
    c.get("/account")
    cid = PP.q1("SELECT id FROM customers")["id"]
    op = _op_login(PP)
    h = op.get("/admin").get_data(as_text=True)
    assert "Delete customer" in h and "anna@example.com" in h
    t = re.search(r'name="_csrf" value="([0-9a-f]+)"', h).group(1)
    # ohne Anmeldung: 401, ohne Schluessel: 403, falscher Name: nichts passiert
    assert PP.app.test_client().post("/admin/delete", data={"id": cid, "confirm_name": "anna"}).status_code == 401
    assert op.post("/admin/delete", data={"id": cid, "confirm_name": "anna"}).status_code == 403
    assert op.post("/admin/delete", data={"_csrf": t, "id": cid, "confirm_name": "nope"}).status_code == 400
    assert PP.q1("SELECT id FROM customers WHERE deleted=0") and not purged
    assert op.post("/admin/delete", data={"_csrf": t, "id": cid, "confirm_name": "anna"}).status_code == 302
    assert purged == [(cid, False)]
    row = PP.q1("SELECT * FROM customers WHERE id=?", (cid,))
    assert row["deleted"] == 1 and row["username"] == f"~deleted-{cid}" and row["email"] == f"deleted-{cid}" and row["pw"] == "" and row["inst"] == ""  # anonymisiert, nicht gelöscht
    a = PP.q1("SELECT who,event,detail FROM audit ORDER BY id DESC")
    assert a["event"] == "customer_deleted" and a["who"] == "boss" and "password" not in a["detail"].lower()
    assert c.get("/account").status_code == 302  # Sitzung des Kunden ist tot


def test_betreiber_entfernen_scheitert_dann_bleibt_kunde(PP, monkeypatch):
    monkeypatch.setattr(PP.IN, "purge", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("Verwalter 502: backup failed")))
    c = kunde_login(PP)
    c.get("/account")
    cid = PP.q1("SELECT id FROM customers")["id"]
    op = _op_login(PP)
    t = re.search(r'name="_csrf" value="([0-9a-f]+)"', op.get("/admin").get_data(as_text=True)).group(1)
    r = op.post("/admin/delete", data={"_csrf": t, "id": cid, "confirm_name": "anna"})
    assert r.status_code == 502 and "unchanged" in r.get_data(as_text=True)
    row = PP.q1("SELECT * FROM customers WHERE id=?", (cid,))
    assert row["deleted"] == 0 and row["deleting"] == 0 and row["username"] == "anna" and row["pw"]  # unverändert, Sperre wieder weg
    assert c.get("/account").status_code == 200  # der Kunde kann sich weiter anmelden
    assert PP.q1("SELECT event FROM audit ORDER BY id DESC")["event"] == "customer_delete_failed"


# ---------- Paket UI-Fixes: Logo, Profil-Links ----------
def test_logo_fuehrt_zur_startseite(PP):
    c = PP.app.test_client()
    assert '<a href="/" title="Home" aria-label="Home"' in c.get("/").get_data(as_text=True)
    assert '<a href="/" title="Home" aria-label="Home"' in c.get("/login").get_data(as_text=True)
    assert '<a href="/" title="Home" aria-label="Home"' in c.get("/register").get_data(as_text=True)
    op = _op_login(PP)
    assert '<a href="/admin" title="Home"' in op.get("/admin").get_data(as_text=True)
    assert '<a href="/admin" title="Home"' in op.get("/admin/login").get_data(as_text=True)


def test_login_next_nur_feste_portalseiten(PP):
    for good in ("/account", "/designs", "/designs/3", "/account/designs"):
        assert PP.safe_next(good) == good
    for bad in ("//evil.com", "https://evil.com", "/\\evil.com", "/admin", "/open?x", "javascript:1", "/account\r\nX: y", ""):
        assert PP.safe_next(bad) == "", bad
    c = kunde_login(PP)
    r = c.get("/login?next=/account")  # schon angemeldet
    assert r.status_code == 302 and r.headers["Location"] == "/account"
    r = c.get("/login?next=//evil.com")  # fremdes Ziel: keine Weiterleitung dorthin, nur die Anmeldeseite (oder /open)
    assert "evil" not in r.headers.get("Location", "")
    assert PP.app.test_client().get("/login?next=//evil.com").status_code == 200
    anon = PP.app.test_client()
    anon.get("/login?next=//evil.com")
    assert anon.get_cookie("pcl_next") is None  # kein fremdes Ziel gemerkt


def test_login_mit_next_landet_auf_der_profilseite(PP):
    kunde_login(PP)  # Konto anlegen
    c = PP.app.test_client()
    c.get("/login?next=/account")
    t = re.search(r'name="_csrf" value="([0-9a-f]+)"', c.get("/login").get_data(as_text=True))
    assert t, "login form has no form token"
    r = c.post("/login", data={"_csrf": t.group(1), "user": "anna@example.com", "password": "correct horse battery"})
    assert r.status_code == 302 and r.headers["Location"] == "/account"
    # ohne next: wie bisher direkt in die Instanz
    c2 = PP.app.test_client()
    t2 = re.search(r'name="_csrf" value="([0-9a-f]+)"', c2.get("/login").get_data(as_text=True)).group(1)
    r2 = c2.post("/login", data={"_csrf": t2, "user": "anna@example.com", "password": "correct horse battery"})
    assert r2.status_code == 302 and r2.headers["Location"] == "/open"


# ---------- N1 / N2 / N3: Entfernen anonymisiert, Sperre waehrend des Entfernens, Rest-Netze, Sicherungen ----------
def _delete(PP, op, cid, name, **extra):
    t = re.search(r'name="_csrf" value="([0-9a-f]+)"', op.get("/admin").get_data(as_text=True)).group(1)
    return op.post("/admin/delete", data={"_csrf": t, "id": cid, "confirm_name": name, **extra})


def test_n1_neuer_kunde_erbt_nichts_und_nummer_wird_nicht_wiederverwendet(PP, monkeypatch):
    monkeypatch.setattr(PP.IN, "purge", lambda *a, **k: {})
    c = kunde_login(PP)
    c.get("/account")
    cid = PP.q1("SELECT id FROM customers")["id"]
    did = PP.ex("INSERT INTO designs(owner,name,descr,price,data,status,created,updated) VALUES(?,?,?,?,?,?,0,0)", (cid, "Alt", "x", 500, "{}", "approved"))
    PP.ex("INSERT INTO licenses(customer,design,source,ts) VALUES(?,?,?,0)", (cid, did, "buy"))
    PP.ex("INSERT INTO design_sales(design,designer,buyer,amount,fee,ts,session) VALUES(?,?,?,?,?,0,'s1')", (did, cid, cid, 500, 100))
    PP.ex("UPDATE customers SET stripe_sub='sub_123', stripe_cus='cus_1', design=? WHERE id=?", (did, cid))
    assert _delete(PP, _op_login(PP), cid, "anna").status_code == 302
    row = PP.q1("SELECT * FROM customers WHERE id=?", (cid,))
    assert row["deleted"] == 1 and row["stripe_sub"] == "" and row["stripe_cus"] == "" and row["design"] == 0 and row["wanted"] == ""
    assert PP.q1("SELECT COUNT(*) n FROM licenses")["n"] == 0
    assert PP.q1("SELECT status FROM designs WHERE id=?", (did,))["status"] == "withdrawn"
    assert PP.q1("SELECT COUNT(*) n FROM design_sales")["n"] == 1  # Buchhaltung bleibt
    assert "sub_123" in PP.q1("SELECT detail FROM audit ORDER BY id DESC")["detail"]  # damit der Betreiber das Abo in Stripe beenden kann
    # derselbe Mensch registriert sich neu: neue Nummer, also neues Label, nichts Altes
    c2 = kunde_login(PP)
    c2.get("/account")
    new = PP.q1("SELECT * FROM customers WHERE deleted=0")
    assert new["id"] != cid and new["id"] > cid and new["username"] == "anna" and new["design"] == 0
    assert PP.calls["create"][-1][0] == new["id"]
    assert PP.q1("SELECT COUNT(*) n FROM licenses WHERE customer=?", (new["id"],))["n"] == 0
    assert PP.q1("SELECT COUNT(*) n FROM designs WHERE owner=?", (new["id"],))["n"] == 0
    assert PP.q1("SELECT COUNT(*) n FROM design_sales WHERE buyer=? OR designer=?", (new["id"], new["id"]))["n"] == 0


def test_n1_alte_zugangsdaten_und_sitzung_sind_tot(PP, monkeypatch):
    monkeypatch.setattr(PP.IN, "purge", lambda *a, **k: {})
    c = kunde_login(PP)
    c.get("/account")
    cid = PP.q1("SELECT id FROM customers")["id"]
    assert _delete(PP, _op_login(PP), cid, "anna").status_code == 302
    assert c.get("/account").status_code == 302 and c.get("/open").status_code == 302  # alte Sitzung
    anon = PP.app.test_client()
    t = re.search(r'name="_csrf" value="([0-9a-f]+)"', anon.get("/login").get_data(as_text=True)).group(1)
    for ident in ("anna", "anna@example.com", f"deleted-{cid}", f"~deleted-{cid}"):
        r = anon.post("/login", data={"_csrf": t, "user": ident, "password": "correct horse battery"})
        assert r.status_code in (400, 401) and "Location" not in r.headers and anon.get_cookie("pcl_cu") is None, ident
    assert "anna@example.com" not in _op_login(PP).get("/admin").get_data(as_text=True)  # Liste zeigt nur lebende Kunden


def test_n1_anonymisierte_werte_sind_nicht_eingebbar(PP):
    import konten as KO
    with pytest.raises(KO.AccountError):
        KO.check_username("~deleted-1")  # beginnt mit ~
    with pytest.raises(KO.AccountError):
        KO.check_email("deleted-1")  # kein @


def test_n2_keine_inline_skripte_im_betreiberbereich(PP):
    c = kunde_login(PP)
    c.get("/account")
    h = _op_login(PP).get("/admin").get_data(as_text=True)
    assert "Delete customer" in h
    assert not re.search(r"\son(submit|click|change|load)\s*=", h, re.I) and "confirm(" not in h
    assert not re.search(r"<script(?![^>]*\bsrc=)", h, re.I)  # kein Inline-Skript (externe Skripte mit src sind erlaubt)
    assert re.search(r'<details[^>]*>\s*<summary>Delete customer', h) and 'name="confirm_name"' in h and " required" in h  # Bestätigung per getipptem Namen, ohne Skript
    assert "drop_backups" in h and "no_backup" in h
    assert "script-src" not in PP.app.test_client().get("/admin/login").headers["Content-Security-Policy"]  # default-src 'self': Inline-Handler wären blockiert


def test_n3_open_ist_gesperrt_waehrend_der_kunde_entfernt_wird(PP, monkeypatch):
    c = kunde_login(PP)
    c.get("/account")
    cid = PP.q1("SELECT id FROM customers")["id"]
    seen = {}
    made = []
    monkeypatch.setattr(PP.IN, "sso_make", lambda k: made.append(k) or "tok")

    def purge(cid_, no_backup=False, drop_backups=False):
        seen["row"] = PP.q1("SELECT deleting, deleted FROM customers WHERE id=?", (cid_,))
        r = c.get("/open")  # genau in dem Moment, in dem die Instanz entfernt wird
        seen["open"] = (r.status_code, r.headers.get("Location", ""))
        seen["account"] = c.get("/account").status_code
        n = len(PP.calls["create"])
        PP.ex("UPDATE customers SET inst='' WHERE id=?", (cid_,))
        PP.ensure_instance(PP.q1("SELECT * FROM customers WHERE id=?", (cid_,)))
        seen["recreated"] = len(PP.calls["create"]) - n
        return {}

    monkeypatch.setattr(PP.IN, "purge", purge)
    assert _delete(PP, _op_login(PP), cid, "anna").status_code == 302
    assert seen["row"]["deleting"] == 1 and seen["row"]["deleted"] == 0
    assert seen["open"] == (302, "/login") and seen["account"] == 302 and not made  # kein Ticket
    assert seen["recreated"] == 0  # auch keine neue Instanz während des Entfernens
    assert PP.q1("SELECT inst, deleting, deleted FROM customers WHERE id=?", (cid,))["inst"] == ""


def test_n3_fehlschlag_hebt_sperre_auf_und_laesst_wiederholen(PP, monkeypatch):
    c = kunde_login(PP)
    c.get("/account")
    cid = PP.q1("SELECT id FROM customers")["id"]
    n = {"i": 0}

    def purge(*a, **k):
        n["i"] += 1
        if n["i"] == 1:
            raise RuntimeError("Verwalter 502: the instance network could not be removed")
        return {}

    monkeypatch.setattr(PP.IN, "purge", purge)
    op = _op_login(PP)
    assert _delete(PP, op, cid, "anna").status_code == 502
    row = PP.q1("SELECT * FROM customers WHERE id=?", (cid,))
    assert row["deleting"] == 0 and row["deleted"] == 0 and row["inst"] == "pending"
    assert _delete(PP, op, cid, "anna").status_code == 302  # wiederholen: auch mit inst='pending' wird erneut entfernt
    assert n["i"] == 2 and PP.q1("SELECT deleted FROM customers WHERE id=?", (cid,))["deleted"] == 1


def test_n3_optionen_gehen_bis_zum_verwalter(PP, monkeypatch):
    got = []
    monkeypatch.setattr(PP.IN, "purge", lambda cid, no_backup=False, drop_backups=False: got.append((no_backup, drop_backups)) or {})
    for user, extra, want in (("anna", {}, (False, False)), ("berta", {"no_backup": "1"}, (True, False)), ("carla", {"drop_backups": "1"}, (True, True))):
        c = kunde_login(PP, user)
        c.get("/account")
        cid = PP.q1("SELECT id FROM customers WHERE username=?", (user,))["id"]
        assert _delete(PP, _op_login(PP), cid, user, **extra).status_code == 302
        assert got[-1] == want
    ev = [r["detail"] for r in PP.db().execute("SELECT detail FROM audit WHERE event='customer_deleted' ORDER BY id")]
    assert [("backup=yes" in d, "backup=no" in d, "backup=dropped" in d) for d in ev] == [(True, False, False), (False, True, False), (False, False, True)]


def test_n3_rest_netz_wird_nicht_uebergangen(V, monkeypatch):
    c = V.app.test_client()
    c.post("/instances", json={"label": "c3", "plan": "starter"}, headers=H(V))
    monkeypatch.setattr(D, "remove_network", lambda n: (_ for _ in ()).throw(D.DockerError(409, "network has active endpoints")))
    V.fake.log.clear()
    r = c.post("/instances/c3/purge", json={"confirm": "c3", "no_backup": True}, headers=H(V))
    assert r.status_code == 502 and "network" in r.get_json()["error"] and "repeat" in r.get_json()["error"]
    assert not [x for x in V.fake.log if x[0] == "rmvol"]  # Daten bleiben, bis das Netz weg ist
    assert V.NET_WARN["c3"]  # gemerkt, nicht verschluckt
    monkeypatch.setattr(D, "remove_network", V.fake.remove_network)  # Netz wieder entfernbar: Wiederholung klappt
    r = c.post("/instances/c3/purge", json={"confirm": "c3", "no_backup": True}, headers=H(V))
    assert r.status_code == 200 and ("rmvol", "hs-data-c3") in V.fake.log and "c3" not in V.NET_WARN


def test_n3_sicherungen_bleiben_ausser_auf_ausdrueckliche_option(V):
    c = V.app.test_client()
    c.post("/instances", json={"label": "c1", "plan": "starter"}, headers=H(V))
    c.post("/instances", json={"label": "c2", "plan": "starter"}, headers=H(V))
    V.fake.log.clear()
    r = c.post("/instances/c1/purge", json={"confirm": "c1"}, headers=H(V))
    assert r.get_json()["backup"] is True and r.get_json()["backups_dropped"] is False
    assert ("create", "hs-backup-c1") in V.fake.log and not [x for x in V.fake.log if "backup-rm" in str(x)]  # Sicherung bleibt liegen
    V.fake.log.clear()
    r = c.post("/instances/c2/purge", json={"confirm": "c2", "drop_backups": True}, headers=H(V))
    j = r.get_json()
    assert j["backup"] is False and j["backups_dropped"] is True
    assert ("create", "hs-backup-c2") not in V.fake.log  # keine neue Sicherung, die gleich wieder weg müsste
    assert ("create", "hs-backup-rm-c2") in V.fake.log and ("remove", "hs-backup-rm-c2") in V.fake.log
    spec = V.backup_purge_spec("c2")
    assert spec["Cmd"] == ["rm -f /backup/c2-*.tgz"] and spec["HostConfig"]["NetworkMode"] == "none"
    assert [m["Source"] for m in spec["HostConfig"]["Mounts"]] == [V.BACKUP_VOLUME]  # nur das Sicherungsvolumen, kein Instanz-Volumen
    assert "c1" not in spec["Cmd"][0].replace("c2", "")


def test_n3_sicherungen_loeschen_scheitert_laut(V):
    c = V.app.test_client()
    c.post("/instances", json={"label": "c4", "plan": "starter"}, headers=H(V))
    V.fake.code = 1
    r = c.post("/instances/c4/purge", json={"confirm": "c4", "drop_backups": True}, headers=H(V))
    assert r.status_code == 502 and "backups" in r.get_json()["error"]
