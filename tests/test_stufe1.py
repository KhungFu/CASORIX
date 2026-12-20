"""Stufe-1-Paket (Wunsch ABI 2026-12-14): Speichergrenze statt fester Kundenzahl, Docker-Netze, Update in Stufen,
Portal-Sicherung, Ueberwachung mit Mail, richtiger Webserver, Benachrichtigung ueber das Postfach des Kunden. Docker ist ein Fake."""
import importlib
import sys
import types

import pytest

import docker_api as D
from test_verwalter import FakeDocker, H, PP  # noqa: F401  (PP ist eine Fixture)

NAMES = ("inspect", "create", "start", "stop", "remove", "ensure_network", "ensure_instance_network", "connect", "disconnect",
         "remove_network", "list_managed", "wait", "ensure_volume", "remove_volume")


@pytest.fixture
def V(monkeypatch, tmp_path):
    monkeypatch.setenv("PCL_SECRET_KEY", "m" * 40)
    sys.modules.pop("verwalter", None)
    v = importlib.import_module("verwalter")
    f = FakeDocker()
    for n in NAMES:
        monkeypatch.setattr(D, n, getattr(f, n))
    mi = tmp_path / "meminfo"
    mi.write_text("MemTotal:       16000000 kB\nMemFree:  100 kB\nMemAvailable:   8000000 kB\n")
    monkeypatch.setattr(v, "MEMINFO", str(mi))
    monkeypatch.setattr(v, "_sleep", lambda s: None)
    v.fake, v.meminfo = f, mi
    v.app.testing = True
    return v


def test_speicher_wird_gelesen_und_keine_feste_obergrenze(V):
    assert V.MAX_INSTANCES == 0
    cap = V.capacity()
    assert cap["used_pct"] == 50 and cap["full"] is False and cap["max_pct"] == 80 and cap["mem_total_gb"] > 15
    for n in range(1, 61):  # frueher war bei 50 Schluss
        V.provision(f"c{n}", "trial", {})
    assert len(V.fake.c) == 60


def test_voller_server_nimmt_keine_neuen_kunden(V):
    V.meminfo.write_text("MemTotal: 1000 kB\nMemAvailable: 150 kB\n")
    c = V.app.test_client()
    r = c.post("/instances", json={"label": "c1", "plan": "trial"}, headers=H(V))
    assert r.status_code == 507 and "server is full" in r.get_json()["error"]
    assert not V.fake.c
    # ohne lesbares /proc/meminfo (Docker Desktop) gibt es keine Speichergrenze
    V.MEMINFO = "/nicht/da"
    assert V.capacity()["full"] is False


def test_docker_ohne_freie_netze_sagt_was_zu_tun_ist(V, monkeypatch):
    def voll(label):
        raise D.DockerError(400, "could not find an available, non-overlapping IPv4 address pool among the defaults to assign to the network")
    monkeypatch.setattr(D, "ensure_instance_network", voll)
    with pytest.raises(D.DockerError) as e:
        V.provision("c40", "trial", {})
    assert e.value.status == 507 and "docker-netze.sh" in e.value.msg
    assert V.net_pool_exhausted(D.DockerError(400, "all predefined address pools have been fully subnetted"))
    assert not V.net_pool_exhausted(D.DockerError(500, "something else"))


def test_stufen_fuer_updates():
    import verwalter as V
    assert V._batches([]) == []
    assert V._batches(["c1"]) == [["c1"]]
    b = V._batches([f"c{i}" for i in range(1, 32)])
    assert b[0] == ["c1"] and all(len(x) <= 3 for x in b[1:]) and sum(len(x) for x in b) == 31


def _alte_images(V, monkeypatch, n, health=None):
    for i in range(1, n + 1):
        V.provision(f"c{i}", "trial", {})
    img = {f"hs-c{i}": "sha256:alt" for i in range(1, n + 1)}
    orig = V.fake.inspect

    def insp(name):
        i = orig(name)
        if not i:
            return i
        i = dict(i, Image=img.get(name, "sha256:neu"))
        if health and name in health:
            i["State"] = dict(i["State"], Health={"Status": health[name]})
        return i
    monkeypatch.setattr(D, "inspect", insp)
    monkeypatch.setattr(D, "image_id", lambda name: "sha256:neu")
    V.fake.log.clear()
    return img


def test_update_erst_probe_dann_alle(V, monkeypatch):
    _alte_images(V, monkeypatch, 12)
    done = V.auto_refresh()
    assert done == [f"c{i}" for i in range(1, 13)]
    assert V.ROLLOUT["blocked"] == "" and V.ROLLOUT["left"] == 0


def test_kranke_probe_stoppt_das_update(V, monkeypatch):
    _alte_images(V, monkeypatch, 5, health={"hs-c1": "unhealthy"})
    assert V.auto_refresh() == ["c1"]
    assert V.ROLLOUT["blocked"] == "sha256:neu" and V.ROLLOUT["failed"] == "c1"
    assert ("remove", "hs-c2") not in V.fake.log
    assert V.auto_refresh() == []  # dasselbe Image wird nicht noch einmal verteilt
    c = V.app.test_client()
    d = c.get("/capacity", headers=H(V)).get_json()
    assert d["rollout"]["failed"] == "c1" and "c1" in d["unhealthy"] and "used_pct" in d
    assert c.get("/capacity").status_code == 401


def test_portal_datenbank_wird_mitgesichert(V, monkeypatch):
    V.provision("c1", "trial", {})
    orig = V.fake.inspect
    V.fake.c["hyperstead-portal"] = {"spec": {"Env": [], "Labels": {}, "HostConfig": {}}, "state": "running"}
    monkeypatch.setattr(D, "inspect", lambda n: dict(orig(n), Mounts=[{"Type": "volume", "Name": "cloud_portal-data", "Destination": "/data"}])
                        if n == "hyperstead-portal" else orig(n))
    specs = []
    real_create = V.fake.create
    monkeypatch.setattr(D, "create", lambda n, s: (specs.append((n, s)), real_create(n, s)))
    assert V.backup_all() is True
    assert V.LAST["results"] == {"c1": "ok", "portal": "ok"}
    src = {n: s["HostConfig"]["Mounts"][0]["Source"] for n, s in specs if n.startswith("hs-backup-")}
    assert src == {"hs-backup-c1": "hs-data-c1", "hs-backup-portal": "cloud_portal-data"}
    assert V.fake.c["hyperstead-portal"]["state"] == "running"  # nach der Sicherung wieder gestartet
    # ein Volumenname, der nicht passt, wird nie benutzt
    monkeypatch.setattr(D, "inspect", lambda n: dict(orig(n), Mounts=[{"Type": "volume", "Name": "x;rm -rf /", "Destination": "/data"}])
                        if n == "hyperstead-portal" else orig(n))
    assert V.portal_volume() == ""


def test_ueberwachung_meldet_stoerungen_einmal_per_mail(PP, monkeypatch):  # noqa: F811
    P = PP
    sent = []
    cap = {"used_pct": 85, "max_pct": 80, "full": True, "warn": True, "instances": 3, "unhealthy": ["c2"],
           "rollout": {"blocked": "sha256:x", "failed": "c1"}, "backups": {"time": 0, "results": {}, "running": False}}
    monkeypatch.setattr(P.IN, "capacity", lambda: cap)
    monkeypatch.setattr(P, "operator", lambda: {"email": "op@example.com", "username": "op"})
    monkeypatch.setattr(P, "cfg_send", lambda: {"host": "x"})
    monkeypatch.setattr(P.PM, "send", lambda cfg, to, subj, body: sent.append((to, subj, body)))
    new = P.watch_tick(now=1_000_000)
    assert set(new) == {"memory_full", "rollout", "unhealthy", "backup_old"}
    assert len(sent) == 1 and sent[0][0] == "op@example.com" and "c2" in sent[0][2] and "/admin" in sent[0][2]
    assert P.watch_tick(now=1_000_000 + 600) == [] and len(sent) == 1  # nicht alle 5 Minuten neu
    assert len(P.watch_tick(now=1_000_000 + 7 * 3600)) == 4  # nach 6 Stunden noch einmal
    # behoben -> vergessen; Verwalter weg -> eigene Meldung
    monkeypatch.setattr(P.IN, "capacity", lambda: (_ for _ in ()).throw(RuntimeError("down")))
    assert P.watch_tick(now=2_000_000) == ["verwalter"]
    assert list(P.watch_now()) == ["verwalter"]
    html = P.watch_problems({"used_pct": 75, "max_pct": 80, "warn": True, "instances": 0, "backups": {}})
    assert list(html) == ["memory_warn"]


def test_webserver_waitress_oder_flask(monkeypatch):
    import server
    calls = []
    fake_app = types.SimpleNamespace(run=lambda **k: calls.append(("flask", k)))
    monkeypatch.setitem(sys.modules, "waitress", types.SimpleNamespace(serve=lambda app, **k: calls.append(("waitress", k))))
    monkeypatch.delenv("PCL_WSGI", raising=False)
    assert server.serve(fake_app, "0.0.0.0", 8787) == "waitress"
    k = calls[-1][1]
    assert k["clear_untrusted_proxy_headers"] is False and k["threads"] == 16 and k["port"] == 8787
    monkeypatch.setenv("PCL_WSGI", "flask")
    assert server.serve(fake_app, "0.0.0.0", 8787) == "flask"
    monkeypatch.delenv("PCL_WSGI")
    monkeypatch.setitem(sys.modules, "waitress", None)  # nicht installiert -> alter Weg, kein Absturz
    assert server.serve(fake_app, "0.0.0.0", 8787) == "flask"


def test_benachrichtigung_ueber_eigenes_postfach(monkeypatch):
    import app as A
    sent = {"own": [], "platform": []}

    class SyncThread:
        def __init__(self, target, daemon=None):
            self.t = target

        def start(self):
            self.t()
    monkeypatch.setattr(A, "threading", types.SimpleNamespace(Thread=SyncThread))
    monkeypatch.setattr(A, "ACCOUNTS", True)
    monkeypatch.setattr(A, "acc_first", lambda: {"email": "owner@example.com", "verified": 1})
    monkeypatch.setattr(A, "_notify_limit", A.KO.Limiter())
    monkeypatch.setattr(A.FM, "can_send", lambda c=None: True)
    monkeypatch.setattr(A.FM, "send", lambda to, s, b, in_reply_to="", c=None, public=None: sent["own"].append(to))
    monkeypatch.setattr(A.KO, "mail_available", lambda: True)
    monkeypatch.setattr(A.KO, "send_mail", lambda to, s, b: sent["platform"].append(to))
    A.notify_mail("Task done")
    assert sent == {"own": ["owner@example.com"], "platform": []}
    # eigenes Postfach scheitert -> Plattform springt ein
    monkeypatch.setattr(A.FM, "send", lambda *a, **k: (_ for _ in ()).throw(A.FM.MailError("login")))
    A.notify_mail("Task done")
    assert sent["platform"] == ["owner@example.com"]
    # ohne eigenes Postfach wie bisher ueber die Plattform
    monkeypatch.setattr(A.FM, "can_send", lambda c=None: False)
    A.notify_mail("Other")
    assert sent["platform"] == ["owner@example.com"] * 2


def test_dashboard_zeigt_stoerungen(PP, monkeypatch):  # noqa: F811
    import json
    from test_verwalter import _op_login
    P = PP
    monkeypatch.setattr(P.IN, "backups", lambda: {"time": 0, "results": {}, "running": False})
    P.put("watch_now", json.dumps({"memory_full": "The server is full (91% memory in use, limit 80%)."}))
    html = _op_login(P).get("/admin").get_data(as_text=True)
    assert "The server is full (91% memory in use" in html and "portal database" in html
