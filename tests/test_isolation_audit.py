"""Isolationspruefung (QA-Security, 2026-11-20): Kunde zu Kunde und Instanz zu Verwalter, beide Richtungen.
Alles hermetisch: kein Docker, kein Netz, kein Server. Docker ist ein Aufzeichner auf der untersten Ebene (docker_api.call),
damit auch die echten URLs/Pfade geprueft werden, die der Verwalter an Docker schickt.

Zwei Gruppen:
1. Gewaehrleistungen, die HEUTE gelten (normale Tests, muessen gruen bleiben).
2. Bekannte Luecken als ``xfail(strict=True)``: Der Test beschreibt das SICHERE Verhalten und scheitert heute. Wird die Luecke
   behoben, schlaegt ``strict`` an (XPASS) und das Zeichen muss entfernt werden. Das ist kein Abschalten: der Fund bleibt in der
   Testliste sichtbar und kann nicht still verschwinden. Beschreibung der Funde: TEST_REPORT.md.
"""
import hashlib
import hmac
import importlib
import json
import os
import re
import subprocess
import sys
import time
import urllib.parse
from pathlib import Path

import pytest

import docker_api as D

ROOT = Path(__file__).resolve().parent.parent
MASTER = "M" * 48  # Hauptschluessel des Betreibers im Test (kein echter)


# ------------------------------------------------------------------ Docker-Aufzeichner (unterste Ebene)
class DockerRec:
    """Ersetzt docker_api.call. Merkt sich jede Anfrage und simuliert Container und Netze in einem Dict."""

    def __init__(self):
        self.calls = []
        self.containers = {}   # name -> {"spec":..., "state": ...}
        self.networks = {}     # name -> body

    def __call__(self, method, path, body=None, ok=(200, 201, 204, 304), timeout=60):
        self.calls.append((method, path, body))
        u = urllib.parse.urlparse(path)
        p = u.path
        m = re.fullmatch(r"/containers/([^/]+)/json", p)
        if m and method == "GET":
            c = self.containers.get(m.group(1))
            if not c:
                raise D.DockerError(404, "no such container")
            s = c["spec"]
            return {"State": {"Status": c["state"]}, "Config": {"Env": s["Env"], "Labels": s["Labels"]},
                    "HostConfig": {"PortBindings": s["HostConfig"].get("PortBindings", {})}, "NetworkSettings": {"Networks": {}}}
        if p == "/containers/create" and method == "POST":
            name = urllib.parse.parse_qs(u.query)["name"][0]
            self.containers[name] = {"spec": body, "state": "created"}
            return {"Id": "x"}
        m = re.fullmatch(r"/containers/([^/]+)/(start|stop)", p)
        if m and method == "POST":
            self.containers[m.group(1)]["state"] = "running" if m.group(2) == "start" else "exited"
            return None
        m = re.fullmatch(r"/containers/([^/]+)", p)
        if m and method == "DELETE":
            self.containers.pop(m.group(1), None)
            return None
        if p == "/containers/json":
            return [{"Names": ["/" + n], "State": c["state"]} for n, c in self.containers.items()]
        m = re.fullmatch(r"/networks/([^/]+)", p)
        if m and method == "GET":
            if m.group(1) not in self.networks:
                raise D.DockerError(404, "no such network")
            return {"Name": m.group(1), "Internal": bool(self.networks[m.group(1)].get("Internal")), "Containers": {}}
        if p == "/networks/create":
            self.networks[body["Name"]] = body
            return {"Id": "n"}
        m = re.fullmatch(r"/networks/([^/]+)", p)
        if m and method == "DELETE":
            self.networks.pop(m.group(1), None)
            return None
        return None  # connect/disconnect/volumes: nur aufgezeichnet

    def paths(self):
        return [p for _m, p, _b in self.calls]


@pytest.fixture
def V(monkeypatch):
    monkeypatch.setenv("PCL_SECRET_KEY", MASTER)
    monkeypatch.delenv("PCL_PROXY_KEY", raising=False)
    sys.modules.pop("verwalter", None)
    v = importlib.import_module("verwalter")
    rec = DockerRec()
    monkeypatch.setattr(D, "call", rec)
    v.rec = rec
    v.app.testing = True
    return v


def hdr():
    import instances
    return {"Authorization": "Bearer " + instances.token()}


def env_of(spec):
    return dict(e.split("=", 1) for e in spec["Env"])


# ================================================================== (2) Volumen und Mounts
def test_spec_hat_kein_docker_socket_keine_hostpfade_nur_das_eigene_volumen(V):
    for label in ("c1", "c2", "c999999999"):
        spec = V.build_spec(label, "pro", {"PCL_MAIL_HOST": "smtp.example.com"})
        hc = spec["HostConfig"]
        txt = json.dumps(spec)
        assert "docker.sock" not in txt and "/var/run" not in txt
        assert "Binds" not in hc and "Devices" not in hc and "VolumesFrom" not in hc and "PidMode" not in hc and "IpcMode" not in hc
        assert hc.get("Privileged") is False and hc["CapDrop"] == ["ALL"] and "CapAdd" not in hc
        assert hc.get("UsernsMode", "") != "host" and hc.get("NetworkMode") != "host"
        assert len(hc["Mounts"]) == 1
        mt = hc["Mounts"][0]
        assert mt["Type"] == "volume" and mt["Source"] == "hs-data-" + label and mt["Target"] == "/data"  # nie bind, nie fremdes Volumen
        assert hc["ReadonlyRootfs"] is True and "no-new-privileges:true" in hc["SecurityOpt"]


def test_zwei_kunden_teilen_weder_volumen_noch_netz_noch_container_noch_schluessel(V):
    a, b = V.build_spec("c1", "trial", {}), V.build_spec("c2", "trial", {})
    assert a["HostConfig"]["Mounts"][0]["Source"] != b["HostConfig"]["Mounts"][0]["Source"]
    assert a["HostConfig"]["NetworkMode"] != b["HostConfig"]["NetworkMode"]
    assert list(a["NetworkingConfig"]["EndpointsConfig"]) == ["hs-net-c1"]
    assert env_of(a)["PCL_SECRET_KEY"] != env_of(b)["PCL_SECRET_KEY"]
    assert V.cname("c1") != V.cname("c2")


def test_hauptschluessel_des_betreibers_steht_in_keiner_instanz(V):
    spec = V.build_spec("c3", "business", {"PCL_MAIL_HOST": "smtp.example.com"})
    assert MASTER not in json.dumps(spec)
    e = env_of(spec)
    assert e["PCL_SECRET_KEY"] != MASTER and len(e["PCL_SECRET_KEY"]) == 64
    for k in e:  # nur erwartete Namen, keine Docker-/Stripe-/GitHub-/Portal-Geheimnisse
        assert not k.startswith(("DOCKER", "STRIPE", "GITHUB", "PORTAL_DB", "VERWALTER", "PCL_SETUP", "PCL_OPERATOR", "PCL_SOCIAL"))


def test_umgebungswerte_aus_dem_portal_koennen_gesperrte_werte_nicht_ueberschreiben(V):
    evil = {"PCL_CLOUD": "0", "PCL_SECRET_KEY": "x" * 40, "PCL_LABEL": "c1", "PCL_ALLOW_SHELL": "1", "PCL_ALLOW_WERKSTATT": "1",
            "PCL_PORTAL_URL": "http://169.254.169.254", "HOST": "127.0.0.1", "PCL_PLAN": "active", "PCL_PLAN_KEY": "pro",
            "LD_PRELOAD": "/x", "PATH": "/x", "TRUST_PROXY": "0"}
    e = env_of(V.build_spec("c9", "trial", evil))
    assert e["PCL_CLOUD"] == "1" and e["PCL_LABEL"] == "c9" and e["PCL_PLAN_KEY"] == "trial" and e["TRUST_PROXY"] == "1"
    assert e["PCL_SECRET_KEY"] == V.instance_key("c9") and "PCL_ALLOW_SHELL" not in e and "PCL_ALLOW_WERKSTATT" not in e
    assert "LD_PRELOAD" not in e and "PATH" not in e and e["PCL_PORTAL_URL"].startswith("http://hyperstead-portal")
    assert "PCL_PLAN" not in e  # trial: nie freigeschaltet, auch wenn das Portal es schickt


def test_umgebungswerte_mit_zeilenumbruch_werden_verworfen(V):
    e = env_of(V.build_spec("c1", "trial", {"PCL_MAIL_HOST": "a\nPCL_CLOUD=0", "PCL_TZ": "x\ry"}))
    assert "PCL_MAIL_HOST" not in e and "PCL_TZ" not in e and e["PCL_CLOUD"] == "1"


def test_oeffentliche_webseite_phase_cloud_site_start_ist_gesperrt(monkeypatch):
    import app as A
    monkeypatch.setattr(A, "CLOUD", True)
    ok, msg = A.site_start(1)
    assert ok is False and "domain" in msg.lower()


def test_public_resolve_bricht_nie_aus_dem_schnappschuss_aus(tmp_path):
    import public_sites as PS
    proj = tmp_path / "proj"
    snap = proj / PS.PUBLIC_DIR
    snap.mkdir(parents=True)
    (snap / "index.html").write_text("ok")
    (snap / ".geheim").write_text("x")
    (tmp_path / "aussen.txt").write_text("fremd")
    (proj / "privat.txt").write_text("projekt")
    try:
        os.symlink(tmp_path / "aussen.txt", snap / "link.txt")
        os.symlink(tmp_path, snap / "dir")
    except OSError:
        pytest.skip("Symlinks nicht moeglich (Dateisystem)")
    assert PS.resolve(proj, "/") == (snap / "index.html").resolve()
    for bad in ("/../privat.txt", "/..%2fprivat.txt", "/.geheim", "/link.txt", "/dir/aussen.txt", "/a/../../privat.txt", "/\x00", "/..\\privat.txt"):
        assert PS.resolve(proj, bad) is None, bad


def test_file_link_token_gilt_nur_fuer_das_eigene_projekt_und_bricht_nicht_aus(client, tmp_path):
    import app as A
    r = client.post("/api/projects", json={"name": "Iso A", "goal": "x"})
    pid = r.get_json()["id"]
    root = A.proj_dir(pid)
    root.mkdir(parents=True, exist_ok=True)
    (root / "seite.html").write_text("<p>hi</p>")
    (tmp_path / "fremd.txt").write_text("FREMD")
    tok = A.file_token(pid)
    assert client.get(f"/files/{pid}/{tok}/seite.html").status_code == 200
    assert client.get(f"/files/{pid}/{'0' * 24}/seite.html").status_code == 404  # falsches Token
    assert client.get(f"/files/{pid + 1}/{tok}/seite.html").status_code == 404  # Token eines anderen Projekts
    for bad in ("../fremd.txt", "..%2ffremd.txt", "%2e%2e/fremd.txt", "a/../../fremd.txt"):
        assert client.get(f"/files/{pid}/{tok}/{bad}").status_code in (400, 404), bad
    assert client.get(f"/files/{pid}/{tok}/seite.html").headers["Content-Security-Policy"].startswith("sandbox")


# ================================================================== (5) Verwalter-API: IDOR, Pfad-/Namensinjektion
BAD_LABELS = ["c1;rm", "c1/../c2", "..%2fc2", "C1", "c", "c1234567890", "c١", "c1 ", "c1%0a", "hs-c1", "c1.c2", "c-1", " c1", "c1\n", "c0x1"]


@pytest.mark.parametrize("label", BAD_LABELS)
def test_verwalter_lehnt_boese_labels_auf_allen_routen_ab_und_ruehrt_docker_nicht_an(V, label):
    c = V.app.test_client()
    enc = urllib.parse.quote(label, safe="")
    for method, path, body in (("get", f"/instances/{enc}", None), ("post", f"/instances/{enc}/stop", {}), ("post", f"/instances/{enc}/start", {}),
                               ("post", f"/instances/{enc}/plan", {"plan": "trial"}), ("delete", f"/instances/{enc}", None)):
        r = getattr(c, method)(path, headers=hdr(), **({"json": body} if body is not None else {}))
        assert r.status_code in (400, 404, 405), (method, path, r.status_code)
    r = c.post("/instances", headers=hdr(), json={"label": label, "plan": "trial"})
    assert r.status_code == 400
    assert V.rec.calls == []  # nichts ging an Docker


def test_verwalter_loeschen_betrifft_nur_die_gewaehlte_instanz(V):
    c = V.app.test_client()
    for lbl in ("c1", "c2"):
        assert c.post("/instances", headers=hdr(), json={"label": lbl, "plan": "trial"}).status_code == 200
    V.rec.calls.clear()
    assert c.delete("/instances/c1", headers=hdr()).status_code == 200
    assert "hs-c2" in V.rec.containers and "hs-c1" not in V.rec.containers
    touched = " ".join(V.rec.paths())
    assert "hs-c1" in touched and "hs-net-c1" in touched
    assert "c2" not in touched  # weder Container noch Netz der anderen Instanz
    assert "hs-net-c2" in V.rec.networks  # Netz des anderen Kunden bleibt


def test_verwalter_stop_start_plan_betreffen_nur_das_eigene_label(V):
    c = V.app.test_client()
    for lbl in ("c1", "c2"):
        c.post("/instances", headers=hdr(), json={"label": lbl, "plan": "trial"})
    V.rec.calls.clear()
    c.post("/instances/c1/stop", headers=hdr())
    c.post("/instances/c1/start", headers=hdr())
    c.post("/instances/c1/plan", headers=hdr(), json={"plan": "starter"})
    assert "c2" not in " ".join(V.rec.paths())
    assert V.rec.containers["hs-c2"]["state"] == "running"


def test_verwalter_schickt_nie_freie_docker_befehle_nur_feste_pfade(V):
    c = V.app.test_client()
    c.post("/instances", headers=hdr(), json={"label": "c4", "plan": "pro", "env": {"x": 1}, "Image": "evil:latest", "HostConfig": {"Privileged": True, "Binds": ["/:/host"]},
                                                  "Cmd": ["sh"], "Entrypoint": ["sh"], "NetworkMode": "host"})
    spec = V.rec.containers["hs-c4"]["spec"]
    assert spec["Image"] == V.IMAGE and "Cmd" not in spec and "Entrypoint" not in spec and "User" not in spec
    assert spec["HostConfig"].get("Privileged") is False and "Binds" not in spec["HostConfig"]
    assert spec["HostConfig"]["NetworkMode"] == "hs-net-c4"
    allowed = (r"/containers/hs-c4(/json|/start|/stop)?(\?.*)?", r"/containers/create\?name=hs-c4", r"/containers/json\?.*",
               r"/networks/hs-net-c4(/connect|/disconnect)?", r"/networks/create")
    for p in V.rec.paths():
        assert any(re.fullmatch(a, p) for a in allowed), p


def test_verwalter_api_braucht_token_auf_jeder_route(V):
    c = V.app.test_client()
    for method, path in (("get", "/instances/c1"), ("post", "/instances"), ("post", "/instances/c1/stop"), ("post", "/instances/c1/start"),
                         ("post", "/instances/c1/plan"), ("delete", "/instances/c1"), ("get", "/backups"), ("post", "/backups/run"), ("get", "/nirgendwo")):
        assert getattr(c, method)(path).status_code == 401, path
        assert getattr(c, method)(path, headers={"Authorization": "Bearer " + "0" * 64}).status_code == 401, path
        assert getattr(c, method)(path, headers={"Authorization": "bearer " + hdr()["Authorization"][7:]}).status_code in (401, 404)  # kleines "bearer" zaehlt nicht
    assert V.rec.calls == []


def test_instanz_schluessel_kann_nicht_als_verwaltertoken_dienen(V):
    """Eine Instanz kennt ihren eigenen Schluessel (PCL_SECRET_KEY der Instanz). Damit darf sie den Verwalter nicht ansprechen."""
    import instances
    ik = instances.instance_key("c1")
    c = V.app.test_client()
    for tok in (ik, instances.design_token(ik), hmac.new(ik.encode(), b"verwalter-v1", hashlib.sha256).hexdigest()):
        assert c.get("/instances/c1", headers={"Authorization": "Bearer " + tok}).status_code == 401


def test_docker_api_prueft_namen_streng():
    for bad in ("c1/../c2", "c1;x", "hs-net-c1", "C1", "c", "", None, 5, "c1\n"):
        with pytest.raises(ValueError):
            D.network_name(bad)
    for bad in ("hs-net-c1/../x", "hs-net-c1?x", "bridge", "host", "hyperstead-net", "hs-net-c", "hs-net-c1\n"):
        with pytest.raises(ValueError):
            D.remove_network(bad)
        with pytest.raises(ValueError):
            D.connect(bad, "hyperstead-portal")
    for bad in ("../x", "a b", "a/b", "a?b", "", "-x", "a" * 80):
        with pytest.raises(ValueError):
            D.connect("hs-net-c1", bad)


def test_portal_leitet_das_label_nur_aus_der_kunden_id_der_sitzung_ab():
    """Code-Beleg: in portal.py bekommen IN.create/status/set_plan/label nur cu["id"] (Kunde aus dem Sitzungscookie) oder cid (Datenbank/Betreiber), nie request.*."""
    src = (ROOT / "portal.py").read_text(encoding="utf-8")
    calls = re.findall(r"IN\.(?:create|status|set_plan|label)\(\s*([^,)]*)", src)
    assert calls, "keine Aufrufe gefunden (Test veraltet?)"
    for first in calls:
        assert first.strip() in ('cu["id"]', "cid", "cu['id']"), first
        assert "request" not in first


# ================================================================== (4) Einmal-Ticket, Sitzung, Cookie
def test_sso_ticket_ist_an_den_instanzschluessel_gebunden(monkeypatch):
    import instances as I
    monkeypatch.setenv("PCL_SECRET_KEY", MASTER)
    k1, k2 = I.instance_key("c1"), I.instance_key("c2")
    t = I.sso_make(k1)
    assert I.sso_check(k1, t) and I.sso_check(k2, t) is None  # Ticket von c1 gilt nicht in c2
    exp, nonce, sig = t.split(".")
    assert I.sso_check(k1, f"{int(exp) + 3600}.{nonce}.{sig}") is None  # Ablauf nicht verlaengerbar
    assert I.sso_check(k1, f"{exp}.{nonce}x.{sig}") is None and I.sso_check(k1, "") is None and I.sso_check(k1, None) is None
    assert I.sso_check(k1, "1.2.3.4") is None and I.sso_check(k1, "a.b.c") is None


def test_sso_ticket_laeuft_nach_zwei_minuten_ab(monkeypatch):
    import instances as I
    monkeypatch.setenv("PCL_SECRET_KEY", MASTER)
    k = I.instance_key("c1")
    t = I.sso_make(k)  # Standard-TTL
    real = time.time()
    assert int(t.split(".")[0]) - real <= 121 and I.sso_check(k, t)
    monkeypatch.setattr(I.time, "time", lambda: real + 125)
    assert I.sso_check(k, t) is None  # nach 2 Minuten abgelaufen


def _sso_instanz(monkeypatch, label="c5", key="i" * 40):
    import app as A
    monkeypatch.setattr(A, "CLOUD", True)
    monkeypatch.setattr(A, "ACCOUNTS", True)
    monkeypatch.setenv("PCL_SECRET_KEY", key)
    monkeypatch.setenv("PCL_LABEL", label)
    A.ex("INSERT OR IGNORE INTO accounts(username,email,pw,verified,created) VALUES('owner','o@example.com','x',1,?)", (time.time(),))
    A.app.testing = True
    A._sso_used.clear()
    return A


def test_sso_einmal_ticket_cookie_ohne_domain_strict_httponly(monkeypatch):
    import instances as I
    A = _sso_instanz(monkeypatch)
    c = A.app.test_client()
    r = c.get("/sso?t=" + I.sso_make("i" * 40))
    sc = r.headers.get("Set-Cookie", "")
    assert sc.startswith("pcl=") and "HttpOnly" in sc and "SameSite=Strict" in sc
    assert "Domain=" not in sc  # host-only: kein gemeinsames Cookie ueber *.apps.example.com
    assert "Referrer" not in r.get_data(as_text=True) and r.headers["Referrer-Policy"] == "no-referrer"
    assert A.app.test_client().get("/sso?t=" + I.sso_make("i" * 40)).status_code == 200  # neues Ticket geht
    t = I.sso_make("i" * 40)
    assert A.app.test_client().get("/sso?t=" + t).status_code == 200
    assert A.app.test_client().get("/sso?t=" + t).headers["Location"].endswith("/login")  # zweites Mal nicht


def test_sso_ticket_einer_anderen_instanz_wird_abgelehnt(monkeypatch):
    import instances as I
    A = _sso_instanz(monkeypatch, "c5", "a" * 40)
    other = I.sso_make("b" * 40)  # Ticket mit dem Schluessel von Kunde B
    r = A.app.test_client().get("/sso?t=" + other)
    assert r.status_code == 302 and r.headers["Location"].endswith("/login") and "Set-Cookie" not in r.headers


def test_sitzungscookie_einer_instanz_gilt_nicht_in_einer_anderen(monkeypatch):
    import app as A
    A.app.testing = True
    monkeypatch.setattr(A, "CLOUD", True)
    monkeypatch.setattr(A, "ACCOUNTS", True)
    acc = {"id": 1, "pw": "scrypt$x", "username": "owner"}
    monkeypatch.setenv("PCL_SECRET_KEY", "a" * 40)
    cookie_a = A.acc_cookie(acc)
    monkeypatch.setenv("PCL_SECRET_KEY", "b" * 40)
    assert A.acc_from_cookie(cookie_a) is None


def test_schreibende_api_ohne_csrf_kopf_wird_abgelehnt(monkeypatch):
    A = _sso_instanz(monkeypatch)
    c = A.app.test_client()
    import instances as I
    c.get("/sso?t=" + I.sso_make("i" * 40))
    assert c.post("/api/projects", json={"name": "x", "goal": "y"}).status_code == 403  # ohne X-PCL
    assert c.post("/api/projects", json={"name": "x", "goal": "y"}, headers={"X-PCL": "1"}).status_code in (200, 201, 402)


def test_portal_cookies_ohne_domain_attribut():
    src = (ROOT / "portal.py").read_text(encoding="utf-8")
    sets = re.findall(r"set_cookie\([^\n]*", src)
    assert sets and all("domain=" not in s.lower() and ("httponly=True" in s) and ("samesite=" in s.lower()) for s in sets), sets
    asrc = (ROOT / "app.py").read_text(encoding="utf-8")
    asets = re.findall(r"set_cookie\([^\n]*", asrc)
    assert asets and all("domain=" not in s.lower() and "httponly=True" in s and "samesite=" in s.lower() for s in asets), asets


def test_portal_design_token_ist_an_das_label_gebunden(tmp_path, monkeypatch):
    monkeypatch.setenv("PORTAL_DB", str(tmp_path / "p.db"))
    monkeypatch.setenv("PCL_SECRET_KEY", MASTER)
    monkeypatch.setenv("VERWALTER", "0")
    sys.modules.pop("portal", None)
    P = importlib.import_module("portal")
    P.init_db()
    P.put("setup_done", "1")
    P.app.testing = True
    import instances as I
    c = P.app.test_client()
    t1 = {"Authorization": "Bearer " + I.design_token(I.instance_key("c1"))}
    assert c.get("/api/instance-designs/c1", headers=t1).status_code in (200, 404)  # 404 = kein Kunde 1 in dieser Test-DB, Token war ok
    assert c.get("/api/instance-designs/c1", headers=t1).status_code != 401
    for other in ("c2", "c0001", "c01", "c1x", "C1", "c1/../c2"):
        assert c.get(f"/api/instance-designs/{other}", headers=t1).status_code in (401, 404), other
        assert c.post(f"/api/instance-designs/{other}/select", headers=t1, json={"id": 0}).status_code in (401, 404), other
    assert c.get("/api/instance-designs/c1").status_code == 401
    assert c.get("/api/instance-designs/c1", headers={"Authorization": "Bearer " + I.instance_key("c1")}).status_code == 401  # Instanzschluessel selbst ist kein Token


# ================================================================== (6) Agenten: Rechte, SSRF
def test_cloud_modus_sperrt_shell_cli_werkstatt_ausfuehren_auch_gegen_env(tmp_path):
    code = ("import app as A, os, json;"
            "print(json.dumps({'shell':A.ALLOW_SHELL,'cli':A.ALLOW_CLI,'cloud':A.CLOUD,"
            "'env':{k:os.environ.get(k) for k in ('PCL_ALLOW_SHELL','PCL_ALLOW_CLI','PCL_ALLOW_WERKSTATT','PCL_WERKSTATT_FREI','PCL_ALLOW_RUN','PCL_CARGO','PCL_CARGO_UNSAFE','PCL_MACROS','PCL_BROWSER','PCL_CLAUDE_MCP','PCL_CLAUDE_CONNECTORS')}}))")
    env = {"PATH": os.environ["PATH"], "PCL_CLOUD": "1", "PCL_SECRET_KEY": "s" * 40, "PCL_DB": str(tmp_path / "d.db"), "PCL_WORKSPACE": str(tmp_path / "w"),
           "PCL_TOKENS_DIR": str(tmp_path / "t"), "PCL_WORKERS": "0", "HOME": str(tmp_path),
           "PCL_ALLOW_SHELL": "1", "PCL_ALLOW_CLI": "1", "PCL_ALLOW_WERKSTATT": "1", "PCL_WERKSTATT_FREI": "1", "PCL_ALLOW_RUN": "1",
           "PCL_CARGO": "1", "PCL_CARGO_UNSAFE": "1", "PCL_MACROS": "1", "PCL_BROWSER": "1", "PCL_CLAUDE_MCP": "/x", "PCL_CLAUDE_CONNECTORS": "Canva"}
    out = subprocess.run([sys.executable, "-I", "-c", f"import sys; sys.path.insert(0, {str(ROOT)!r}); " + code], env=env, capture_output=True, text=True, timeout=120, cwd=str(tmp_path))
    assert out.returncode == 0, out.stderr[-400:]
    res = json.loads(out.stdout.strip().splitlines()[-1])
    assert res["cloud"] is True and res["shell"] is False and res["cli"] is False
    assert res["env"] == {"PCL_ALLOW_SHELL": "0", "PCL_ALLOW_CLI": "0", "PCL_ALLOW_WERKSTATT": "0", "PCL_WERKSTATT_FREI": "0", "PCL_ALLOW_RUN": "0", "PCL_CARGO": "0",
                          "PCL_CARGO_UNSAFE": "0", "PCL_MACROS": "0", "PCL_BROWSER": "0", "PCL_CLAUDE_MCP": "", "PCL_CLAUDE_CONNECTORS": ""}


def test_api_schluessel_der_oberflaeche_koennen_keine_schalter_oder_adressen_setzen(tmp_path, monkeypatch):
    import schluessel as KS
    monkeypatch.setenv("PCL_TOKENS_DIR", str(tmp_path))
    monkeypatch.setenv("PCL_SECRET_KEY", "k" * 40)
    monkeypatch.setenv("PCL_CLOUD", "1")
    for name in ("PCL_CLOUD", "PCL_ALLOW_SHELL", "PCL_ALLOW_WERKSTATT", "PCL_PORTAL_URL", "VERWALTER_URL", "TRUST_PROXY", "PCL_PROXY_KEY", "PATH", "LD_PRELOAD",
                 "OPENAI_BASE_URL", "OLLAMA_URL", "SDCPP_URL", "PCL_SECRET_KEY", "IMAGE_PROVIDER_URL", "HOME", "PCL_TOKENS_DIR"):
        with pytest.raises(KS.KeysError):
            KS.save({name: "x"})
    assert not any(n.startswith("PCL_") or n.endswith("_URL") for n in KS.NAMES)  # keine Adressen, keine Schalter in der erlaubten Liste
    assert not (set(KS.NAMES) & {"PCL_SECRET_KEY", "TRUST_PROXY", "HOME", "PATH"})


def test_recruit_perms_enthalten_keine_gefaehrlichen_rechte():
    import app as A
    for p in ("werkstatt", "shell", "run_code", "connect", "upload", "youtube", "publish", "github", "recruit", "delegate", "judge", "auto_run"):
        assert p not in A.RECRUIT_PERMS, p


@pytest.fixture
def dns(monkeypatch):
    import agent_tools as T
    table = {}

    def fake(host, *a, **k):
        if host in table:
            return [(2, 1, 6, "", (ip, 0)) for ip in table[host]]
        raise OSError("nxdomain")
    monkeypatch.setattr(T.socket, "getaddrinfo", fake)
    return table


PRIVATE = ["127.0.0.1", "10.0.0.5", "10.192.1.2", "172.17.0.2", "172.18.0.3", "192.168.1.1", "169.254.169.254", "100.64.0.1", "0.0.0.0", "::1", "fd00::1",
           "fe80::1", "::ffff:10.0.0.1", "::ffff:169.254.169.254", "fc00::1", "192.0.0.1", "198.18.0.1"]


@pytest.mark.parametrize("ip", PRIVATE)
def test_ssrf_check_public_blockt_interne_und_dockeradressen(dns, ip):
    import agent_tools as T
    dns["intern.test"] = [ip]
    with pytest.raises(T.ToolError):
        T.check_public("intern.test")


def test_ssrf_docker_interne_namen_und_mischantworten(dns):
    """Docker-Namen (hyperstead-portal, hyperstead-caddy, hs-c2, hyperstead-verwalter) loesen auf private Adressen auf; eine Mischantwort (oeffentlich + privat) zaehlt als privat."""
    import agent_tools as T
    for name, ip in (("hyperstead-portal", "172.19.0.2"), ("hyperstead-caddy", "172.19.0.3"), ("hs-c2", "172.20.0.2"), ("hyperstead-verwalter", "172.18.0.4")):
        dns[name] = [ip]
        with pytest.raises(T.ToolError):
            T.check_public(name)
    dns["mix.test"] = ["93.184.216.34", "10.0.0.1"]
    with pytest.raises(T.ToolError):
        T.check_public("mix.test")
    dns["ok.test"] = ["93.184.216.34"]
    T.check_public("ok.test")  # oeffentliche Adresse bleibt erlaubt
    for bad in ("", None, "unbekannt.test"):
        with pytest.raises(T.ToolError):
            T.check_public(bad)


def test_ssrf_weiterleitung_auf_interne_adresse_wird_geblockt(dns, monkeypatch):
    import agent_tools as T
    dns["ok.test"] = ["93.184.216.34"]
    dns["metadata.test"] = ["169.254.169.254"]
    seen = []

    class R:
        status_code = 302
        headers = {"Location": "http://metadata.test/latest/meta-data/"}
        def close(self): pass
    monkeypatch.setattr(T.requests, "get", lambda url, **kw: seen.append(url) or R())
    with pytest.raises(T.ToolError):
        T.safe_get("http://ok.test/", 1000)
    assert seen == ["http://ok.test/"]  # die interne Adresse wurde nie angefragt


def test_ssrf_verbindungen_im_cloud_modus_nur_oeffentlich(dns, monkeypatch):
    import app as A
    monkeypatch.setattr(A, "CLOUD", True)
    calls = []
    monkeypatch.setattr(A.requests, "request", lambda *a, **k: calls.append(a) or (_ for _ in ()).throw(AssertionError("darf nicht aufgerufen werden")))
    for url, ip in (("http://hyperstead-portal:8787/admin", "172.19.0.2"), ("http://169.254.169.254/latest", None), ("http://127.0.0.1:8790/", None), ("file:///etc/passwd", None)):
        if ip:
            dns[urllib.parse.urlparse(url).hostname] = [ip]
        c = {"name": "x", "url": url, "method": "GET", "headers": "{}"}
        ok, msg = A.conn_request(c, {})
        assert ok is False and "blocked" in msg, (url, msg)
    assert calls == []


# ================================================================== (1)/(3)/(4) BEKANNTE LUECKEN (xfail strict, Beschreibung in TEST_REPORT.md)
LUECKE = "Bekannte Luecke, siehe TEST_REPORT.md. Entfernen, sobald behoben (strict: sonst schlaegt der Test beim Beheben an)."


@pytest.mark.xfail(strict=True, reason="I-1: " + LUECKE)
def test_luecke_cf_connecting_ip_darf_hinter_caddy_nicht_geglaubt_werden(monkeypatch):
    """Caddy setzt X-Forwarded-For selbst, entfernt aber CF-Connecting-IP NICHT. Die Instanz zieht diesen Kopf vor: wer ihn schickt,
    waehlt seine IP frei und umgeht die Anmeldesperre (Brute Force)."""
    import app as A
    monkeypatch.setattr(A, "TRUST_PROXY", True)
    monkeypatch.setenv("PCL_PROXY_KEY", "geheim-geheim-1234")
    with A.app.test_request_context("/", headers={"X-PCL-Proxy": "geheim-geheim-1234", "X-Forwarded-For": "203.0.113.7", "CF-Connecting-IP": "6.6.6.6"}):
        assert A.client_ip() == "203.0.113.7"


@pytest.mark.xfail(strict=True, reason="I-2: " + LUECKE)
def test_luecke_betreiber_mailzugang_und_proxy_schluessel_stehen_nicht_in_der_instanz(V):
    """build_spec reicht PCL_MAIL_PASSWORD, OAuth-Secret/-Refresh des Betreibers und den gemeinsamen PCL_PROXY_KEY an JEDE Kunden-Instanz weiter."""
    e = env_of(V.build_spec("c1", "trial", {"PCL_MAIL_HOST": "smtp.example.com", "PCL_MAIL_PASSWORD": "pw", "PCL_MAIL_OAUTH_CLIENT_SECRET": "s",
                                            "PCL_MAIL_OAUTH_REFRESH": "r", "PCL_PROXY_KEY": "k" * 20}))
    for secret in ("PCL_MAIL_PASSWORD", "PCL_MAIL_OAUTH_CLIENT_SECRET", "PCL_MAIL_OAUTH_REFRESH", "PCL_PROXY_KEY"):
        assert secret not in e, secret


@pytest.mark.xfail(strict=True, reason="I-3: " + LUECKE)
def test_luecke_sso_ticket_ueberlebt_keinen_neustart_der_instanz(monkeypatch):
    """_sso_used liegt nur im Speicher. Nach Neustart/Stufenwechsel/refresh-instances innerhalb der 120 s gilt ein schon benutztes Ticket erneut."""
    import instances as I
    A = _sso_instanz(monkeypatch)
    t = I.sso_make("i" * 40)
    assert A.app.test_client().get("/sso?t=" + t).status_code == 200
    A._sso_used.clear()  # simuliert den Neustart des Prozesses
    r2 = A.app.test_client().get("/sso?t=" + t)
    assert r2.status_code == 302 and r2.headers.get("Location", "").endswith("/login")  # heute: 200 = Ticket nochmals eingeloest


@pytest.mark.xfail(strict=True, reason="I-4: " + LUECKE)
def test_luecke_instanznetz_ist_standardmaessig_gesperrt_oder_hat_nur_freigegebenen_ausgang(V):
    """Auf main ist das Instanznetz NICHT Internal: Instanz erreicht Internet, Host-Gateway und (bei Cloud-VPS) 169.254.169.254.
    Fix liegt auf fix/egress-lockdown (d234df3), aber ohne Egress-Proxy nimmt es den Instanzen die KI-Anbieter (Entscheidung ABI)."""
    V.netz.prepare("c1")
    assert V.rec.networks["hs-net-c1"]["Internal"] is True


@pytest.mark.xfail(strict=True, reason="I-5: " + LUECKE)
def test_luecke_base_url_haengt_nicht_vom_host_kopf_ab(monkeypatch):
    """Ohne PCL_BASE_URL (Test ohne Domain) baut die Instanz Bestaetigungslinks aus dem Host-Kopf der Anfrage (Link-Vergiftung)."""
    import app as A
    monkeypatch.delenv("PCL_BASE_URL", raising=False)
    with A.app.test_request_context("/", headers={"Host": "evil.example"}):
        assert "evil.example" not in A.base_url()


@pytest.mark.xfail(strict=True, reason="I-6: " + LUECKE)
def test_luecke_ticket_nonce_pruefung_ist_atomar(monkeypatch):
    """Pruefen und Merken des Tickets sind zwei Schritte ohne Sperre (Flask laeuft mit Threads): zwei gleichzeitige Anfragen koennen beide durchkommen."""
    src = (ROOT / "app.py").read_text(encoding="utf-8")
    block = src[src.index("def sso():"):src.index("def _portal_call")]
    assert "Lock" in block or "lock" in block or "INSERT" in block  # Sperre oder atomarer DB-Eintrag
