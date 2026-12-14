"""Freigegebene Welt aussuchen (Wunsch ABI 2026-12-13: „Ich kann es nicht aussuchen“): eigene Welt immer waehlbar,
Shop sagt „Use this world“ und wo die Welt in der App steht, Auswahl in der Instanz ist wieder da."""
import pytest
import json
import re
from pathlib import Path

from test_designs import P, GOOD, kunde, operator, upload, tok, approve  # noqa: F401

HTML = (Path(__file__).resolve().parent.parent / "static" / "index.html").read_text(encoding="utf-8")


def _welt(P, des, op):
    upload(P, des, P.GUIDE_EXAMPLE)
    did = P.q1("SELECT id FROM designs ORDER BY id DESC LIMIT 1")["id"]
    approve(P, op, did)
    assert P.q1("SELECT status FROM designs WHERE id=?", (did,))["status"] == "approved"
    return did


def test_shop_sagt_use_this_world_und_wo_sie_steht(P):
    des, op = kunde(P, "dora"), operator(P)
    did = _welt(P, des, op)
    h = des.get(f"/designs/{did}").get_data(as_text=True)
    assert "Use this world" in h and "Only one design or world is active" in h
    r = des.post(f"/designs/{did}/use", data={"_csrf": tok(des, f"/designs/{did}")})
    assert r.status_code == 302 and r.headers["Location"].endswith(f"/designs/{did}")
    h = des.get(f"/designs/{did}").get_data(as_text=True)
    assert "This is your active world." in h and "MODERN → ✨ Harbour Town (all companies)" in h
    # reines Farbdesign bleibt „Use this design“
    upload(P, des)
    plain = P.q1("SELECT id FROM designs WHERE name='Forest Calm'")["id"]
    approve(P, op, plain)
    assert "Use this design" in des.get(f"/designs/{plain}").get_data(as_text=True)


def test_eigene_welt_auch_im_starter_tarif(P):
    des, op, fremd = kunde(P, "dora", "starter"), operator(P), kunde(P, "nick", "starter")
    did = _welt(P, des, op)
    assert "Use this world" in des.get(f"/designs/{did}").get_data(as_text=True)
    assert des.post(f"/designs/{did}/use", data={"_csrf": tok(des, f"/designs/{did}")}).status_code == 302
    assert P.q1("SELECT design FROM customers WHERE username='dora'")["design"] == did
    # fremder Starter-Kunde: weiter nur gegen Aufpreis
    assert fremd.post(f"/designs/{did}/use", data={"_csrf": tok(fremd, "/account")}).status_code == 403


def test_instanz_liste_nennt_welt_und_eigene(P):
    des, op = kunde(P, "dora", "starter"), operator(P)
    did = _welt(P, des, op)
    cid = P.q1("SELECT id FROM customers WHERE username='dora'")["id"]
    h = {"Authorization": "Bearer " + P.IN.design_token(P.IN.instance_key(f"c{cid}"))}
    c = P.app.test_client()
    x = {d["id"]: d for d in c.get(f"/api/instance-designs/c{cid}", headers=h).get_json()["designs"]}[did]
    assert x["world"] == "Harbour Town" and x["mine"] and x["allowed"]
    assert c.post(f"/api/instance-designs/c{cid}/select", headers=h, json={"id": did}).status_code == 200
    assert json.loads(P.q1("SELECT live FROM designs WHERE id=?", (did,))["live"])["world"]


def test_kundenbereich_verlinkt_zum_aussuchen(P):
    des, op = kunde(P, "dora"), operator(P)
    did = _welt(P, des, op)
    h = des.get("/account/designs").get_data(as_text=True)
    assert f'href="/designs/{did}">Open it in the shop and use it' in h


def test_auswahl_in_der_app_ist_da():
    assert "async function showDesigns()" in HTML and "$('#btnDesign').onclick=showDesigns;" in HTML
    assert re.search(r"cloud_mode && \$\('#btnDesign'\)\) \$\('#btnDesign'\)\.style\.display=''", HTML)
    assert "'Use this world'" in HTML and "visibilitychange" in HTML


HAFEN = Path("/mnt/project-files/hyperstead/osmanische-stadt/ottoman-city-png.json")


def _instanz(monkeypatch, antwort):
    import app as A
    monkeypatch.setattr(A, "CLOUD", True)
    monkeypatch.setenv("PCL_PORTAL_URL", "http://portal.test")
    monkeypatch.setenv("PCL_LABEL", "c5")
    monkeypatch.setenv("PCL_SECRET_KEY", "i" * 40)
    calls = []

    class R:
        status_code = 200
        def __init__(self, d): self.d = d; self.content = json.dumps(d).encode()
        def json(self): return self.d
    monkeypatch.setattr(A.requests, "get", lambda url, **kw: calls.append(url) or R(antwort["v"]))
    A.app.testing = True
    A._design_cache.update(t=0, v={}, sig="", err="")
    return A, A.app.test_client(), calls


def test_ganzer_weg_portal_instanz_menue(P, monkeypatch):
    """Echte Welt (Hafenstadt-JSON, falls vorhanden, sonst Beispiel) vom Portal bis zu den Feldern, die ownSet fuers Menue braucht."""
    des, op = kunde(P, "dora"), operator(P)
    design = json.loads(HAFEN.read_text()) if HAFEN.exists() else P.GUIDE_EXAMPLE
    design = dict(design, name="Osmanische Hafenstadt")
    upload(P, des, design)
    did = P.q1("SELECT id FROM designs ORDER BY id DESC LIMIT 1")["id"]
    approve(P, op, did)
    des.post(f"/designs/{did}/use", data={"_csrf": tok(des, f"/designs/{did}")})
    # Shop nennt denselben Namen wie das Menue
    h = des.get(f"/designs/{did}").get_data(as_text=True)
    assert "MODERN → ✨ Osmanische Hafenstadt (all companies)" in h
    cid = P.q1("SELECT id FROM customers WHERE username='dora'")["id"]
    h = {"Authorization": "Bearer " + P.IN.design_token(P.IN.instance_key(f"c{cid}"))}
    live = P.app.test_client().get(f"/api/instance-design/c{cid}", headers=h).get_json()
    assert live["design"]["name"] == "Osmanische Hafenstadt"
    A, c, calls = _instanz(monkeypatch, {"v": live})
    r = c.get("/api/design")
    d = r.get_json()
    w = d["world"]
    # genau die Bedingungen aus ownSet (index.html): Anordnung bekannt, lead/team/member vorhanden
    assert w["layout"] in ("circle", "grid", "tree", "network", "row") and all(w["figures"].get(k) for k in ("lead", "team", "member"))
    assert d["name"] == "Osmanische Hafenstadt"
    # Browser bekommt bei gleichem Stand nur 304 (Welten mit PNGs sind gross)
    assert c.get("/api/design", headers={"If-None-Match": r.headers["ETag"]}).status_code == 304
    assert c.get("/api/design/state").get_json() == {"name": "Osmanische Hafenstadt", "world": True, "error": ""}


def test_instanz_meldet_fehler_statt_still(monkeypatch):
    A, c, _ = _instanz(monkeypatch, {"v": {"design": {"name": "X", "colors": {"accent": "red;}body{display:none"}}}})
    assert c.get("/api/design").get_json() == {}
    st = c.get("/api/design/state").get_json()
    assert st["error"].startswith("The active design does not fit this version of Hyperstead")
    assert "⚠ Your active design could not be loaded" in HTML


def test_verwalter_frischt_alte_instanzen_selbst_auf(monkeypatch):
    import importlib
    import sys
    import docker_api as D
    from test_verwalter import FakeDocker
    monkeypatch.setenv("PCL_SECRET_KEY", "m" * 40)
    sys.modules.pop("verwalter", None)
    V = importlib.import_module("verwalter")
    f = FakeDocker()
    for n in ("inspect", "create", "start", "stop", "remove", "ensure_network", "ensure_instance_network", "connect", "disconnect", "remove_network", "list_managed", "wait", "ensure_volume", "remove_volume"):
        monkeypatch.setattr(D, n, getattr(f, n))
    V.provision("c1", "trial", {})
    V.provision("c2", "trial", {})
    V.fake = f
    img = {"hs-c1": "sha256:alt", "hs-c2": "sha256:neu"}
    orig = f.inspect
    monkeypatch.setattr(D, "inspect", lambda n: (lambda i: i and dict(i, Image=img.get(n, "sha256:neu")))(orig(n)))
    monkeypatch.setattr(D, "image_id", lambda name: "sha256:neu")
    f.log.clear()
    assert V.auto_refresh() == ["c1"]
    assert ("remove", "hs-c1") in f.log and ("remove", "hs-c2") not in f.log
    assert f.c["hs-c1"]["state"] == "running"
    monkeypatch.setattr(V, "AUTO_REFRESH", False)
    img["hs-c2"] = "sha256:alt"
    assert V.auto_refresh() == []
    # kaputtes Docker stoppt den Verwalter nie
    monkeypatch.setattr(V, "AUTO_REFRESH", True)
    monkeypatch.setattr(D, "image_id", lambda name: (_ for _ in ()).throw(D.DockerError(0, "down")))
    assert V.auto_refresh() == []


def test_fehler_nennt_grund_statt_nur_not_reachable(monkeypatch):
    import requests
    import app as A
    monkeypatch.setattr(A, "CLOUD", True)
    monkeypatch.setenv("PCL_PORTAL_URL", "http://hyperstead-portal:8787")
    monkeypatch.setenv("PCL_LABEL", "c4")
    monkeypatch.setenv("PCL_SECRET_KEY", "i" * 40)
    A.app.testing = True
    c = A.app.test_client()
    fehler = {"e": requests.ConnectionError("HTTPConnectionPool: Failed to resolve 'hyperstead-portal' ([Errno -3] Temporary failure in name resolution)")}
    monkeypatch.setattr(A.requests, "request", lambda *a, **k: (_ for _ in ()).throw(fehler["e"]))
    r = c.get("/api/designs", headers={"X-PCL": "1"})
    msg = r.get_json()["error"]
    assert r.status_code == 502 and "hyperstead-portal" in msg and "not connected" in msg and "refresh-instances.sh" in msg
    fehler["e"] = requests.ConnectionError("[Errno 111] Connection refused")
    assert "refused" in c.get("/api/designs").get_json()["error"]
    fehler["e"] = requests.Timeout("Read timed out")
    assert "no answer in time" in c.get("/api/designs").get_json()["error"]

    class R:
        status_code = 401
        def json(self): return {"error": "unauthorized"}
    monkeypatch.setattr(A.requests, "request", lambda *a, **k: R())
    assert c.get("/api/designs").get_json()["error"] == "unauthorized"

    class H:
        status_code = 500
        def json(self): raise ValueError("no json")
    monkeypatch.setattr(A.requests, "request", lambda *a, **k: H())
    assert "HTTP 500" in c.get("/api/designs").get_json()["error"]


def test_verwalter_zieht_alte_instanz_ins_eigene_netz(monkeypatch):
    import importlib
    import sys
    import docker_api as D
    from test_verwalter import FakeDocker
    monkeypatch.setenv("PCL_SECRET_KEY", "m" * 40)
    sys.modules.pop("verwalter", None)
    V = importlib.import_module("verwalter")
    f = FakeDocker()
    for n in ("inspect", "create", "start", "stop", "remove", "ensure_network", "ensure_instance_network", "connect", "disconnect", "remove_network", "list_managed", "wait", "ensure_volume", "remove_volume"):
        monkeypatch.setattr(D, n, getattr(f, n))
    V.provision("c4", "trial", {})
    V.provision("c5", "trial", {})
    netze = {"hs-c4": "deploy_hsnet", "hs-c5": "hs-net-c5"}  # c4 noch im alten gemeinsamen Netz
    orig = f.inspect
    monkeypatch.setattr(D, "inspect", lambda n: (lambda i: i and dict(i, HostConfig=dict(i["HostConfig"], NetworkMode=netze[n])))(orig(n)))
    f.log.clear()
    assert V.repair_networks() == ["c4"]
    assert ("remove", "hs-c4") in f.log and ("remove", "hs-c5") not in f.log and f.c["hs-c4"]["state"] == "running"


def test_neues_portal_kommt_sofort_wieder_ins_instanznetz(monkeypatch):
    """ABI 2026-12-14: nach start.sh kannte hs-c4 den Namen hyperstead-portal nicht mehr (Portal neu angelegt, nicht im Instanznetz).
    Die Peer-Wache merkt die neue Container-ID und haengt Portal/Proxy sofort wieder in alle laufenden Instanznetze."""
    import importlib
    import sys
    import docker_api as D
    from test_verwalter import FakeDocker
    monkeypatch.setenv("PCL_SECRET_KEY", "m" * 40)
    sys.modules.pop("verwalter", None)
    V = importlib.import_module("verwalter")
    f = FakeDocker()
    for n in ("inspect", "create", "start", "stop", "remove", "ensure_network", "ensure_instance_network", "connect", "disconnect", "remove_network", "list_managed", "wait", "ensure_volume", "remove_volume"):
        monkeypatch.setattr(D, n, getattr(f, n))
    V.provision("c4", "trial", {})
    ids = {"hyperstead-portal": "a1", "hyperstead-caddy": "b1"}
    orig = f.inspect
    monkeypatch.setattr(D, "inspect", lambda n: {"Id": ids[n], "State": {"StartedAt": "t"}} if n in ids else orig(n))
    assert V.watch_peers_once() is True  # erster Blick: verbinden
    f.log.clear()
    assert V.watch_peers_once() is False and f.log == []  # nichts geaendert: keine Docker-Arbeit
    ids["hyperstead-portal"] = "a2"  # start.sh hat das Portal neu angelegt
    assert V.watch_peers_once() is True
    assert ("connect", "hs-net-c4", "hyperstead-portal") in f.log


def test_entfernen_wartet_bei_409_statt_abzubrechen(monkeypatch):
    """refresh-instances.sh und Selbstreparatur gleichzeitig: Docker 409 "removal ... already in progress" -> warten, bis er weg ist."""
    import docker_api as D
    calls = {"n": 0}

    def call(method, path, *a, **k):
        if method == "DELETE":
            raise D.DockerError(409, "removal of container hs-c4 is already in progress")
        calls["n"] += 1
        if calls["n"] < 3:
            return {"Id": "x"}
        raise D.DockerError(404, "gone")
    monkeypatch.setattr(D, "call", call)
    monkeypatch.setattr(D.time, "sleep", lambda s: None)
    D.remove("hs-c4")  # wirft nicht
    assert calls["n"] == 3
    monkeypatch.setattr(D, "call", lambda m, p, *a, **k: (_ for _ in ()).throw(D.DockerError(500, "boom")))
    with pytest.raises(D.DockerError):
        D.remove("hs-c4")


def test_erneuern_nie_doppelt_gleichzeitig(monkeypatch, tmp_path):
    """Zwei gleichzeitige Erneuerungen derselben Instanz laufen nacheinander (Sperre in Threads und per Sperrdatei)."""
    import importlib
    import sys
    import threading
    import time as _t
    import docker_api as D
    from test_verwalter import FakeDocker
    monkeypatch.setenv("PCL_SECRET_KEY", "m" * 40)
    monkeypatch.setenv("PCL_VERWALTER_LOCK", str(tmp_path / "lock"))
    sys.modules.pop("verwalter", None)
    V = importlib.import_module("verwalter")
    f = FakeDocker()
    for n in ("inspect", "create", "start", "stop", "remove", "ensure_network", "ensure_instance_network", "connect", "disconnect", "remove_network", "list_managed", "wait", "ensure_volume", "remove_volume"):
        monkeypatch.setattr(D, n, getattr(f, n))
    V.provision("c4", "trial", {})
    inside, most = [0], [0]
    orig_remove = f.remove

    def slow_remove(name):
        inside[0] += 1
        most[0] = max(most[0], inside[0])
        _t.sleep(0.05)
        orig_remove(name)
        inside[0] -= 1
    monkeypatch.setattr(D, "remove", slow_remove)
    t = [threading.Thread(target=V.refresh_image, args=("c4",)) for _ in range(3)]
    [x.start() for x in t]
    [x.join() for x in t]
    assert most[0] == 1 and f.c["hs-c4"]["state"] == "running"
