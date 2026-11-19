"""Tests Paket A: getrenntes Docker-Netz je Instanz, gegen eine Attrappe (kein echtes Docker)."""
import pytest

import docker_api as D
import netz


class Fake:
    def __init__(self):
        self.calls = []
        self.nets = set()
        self.fail = {}

    def __call__(self, method, path, body=None, ok=(200, 201, 204, 304), timeout=60):
        self.calls.append((method, path, body))
        key = (method, path)
        if key in self.fail:
            raise self.fail[key]
        if method == "GET" and path.startswith("/networks/"):
            if path.rsplit("/", 1)[1] not in self.nets:
                raise D.DockerError(404, "no such network")
            return {}
        if method == "POST" and path == "/networks/create":
            self.nets.add(body["Name"])
        return None


@pytest.fixture
def fake(monkeypatch):
    f = Fake()
    monkeypatch.setattr(D, "call", f)
    monkeypatch.setenv("PCL_PORTAL_CONTAINER", "hyperstead-portal")
    monkeypatch.setenv("PCL_PROXY_CONTAINER", "hyperstead-caddy")
    return f


def test_network_name_from_label():
    assert D.network_name("c7") == "hs-net-c7"
    assert D.network_name("c7") != D.network_name("c8")


@pytest.mark.parametrize("bad", ["", "c", "c1; rm", "../c1", "C1", "c1234567890", "hs-c1", "c1\n", None, 5])
def test_network_name_rejects_bad_labels(bad):
    with pytest.raises(ValueError):
        D.network_name(bad)


def test_ensure_instance_network_creates_plain_bridge(fake):
    assert D.ensure_instance_network("c3") == "hs-net-c3"
    create = [c for c in fake.calls if c[1] == "/networks/create"]
    assert len(create) == 1
    body = create[0][2]
    assert body["Name"] == "hs-net-c3" and body["Driver"] == "bridge" and body["Internal"] is False


def test_ensure_instance_network_is_idempotent(fake):
    D.ensure_instance_network("c3")
    D.ensure_instance_network("c3")
    assert len([c for c in fake.calls if c[1] == "/networks/create"]) == 1


def test_remove_network_ignores_404(fake):
    fake.fail[("DELETE", "/networks/hs-net-c3")] = D.DockerError(404, "gone")
    D.remove_network("hs-net-c3")


def test_remove_network_raises_other_errors(fake):
    fake.fail[("DELETE", "/networks/hs-net-c3")] = D.DockerError(403, "active endpoints")
    with pytest.raises(D.DockerError):
        D.remove_network("hs-net-c3")


@pytest.mark.parametrize("bad", ["bridge", "host", "hyperstead-instances", "hs-net-c1/../x", "hs-net-"])
def test_remove_network_only_instance_networks(fake, bad):
    with pytest.raises(ValueError):
        D.remove_network(bad)
    assert not fake.calls


def test_connect_and_disconnect_validate_names(fake):
    with pytest.raises(ValueError):
        D.connect("bridge", "hyperstead-portal")
    with pytest.raises(ValueError):
        D.connect("hs-net-c1", "x; rm -rf /")
    with pytest.raises(ValueError):
        D.disconnect("hs-net-c1", "")
    assert not fake.calls


def test_connect_ignores_already_connected(fake):
    fake.fail[("POST", "/networks/hs-net-c1/connect")] = D.DockerError(403, "endpoint with name x already exists in network")
    D.connect("hs-net-c1", "hyperstead-portal")


def test_connect_raises_other_errors(fake):
    fake.fail[("POST", "/networks/hs-net-c1/connect")] = D.DockerError(500, "boom")
    with pytest.raises(D.DockerError):
        D.connect("hs-net-c1", "hyperstead-portal")


def test_disconnect_ignores_missing(fake):
    fake.fail[("POST", "/networks/hs-net-c1/disconnect")] = D.DockerError(404, "no such container")
    D.disconnect("hs-net-c1", "hyperstead-portal")


def _spec():
    return {"HostConfig": {"NetworkMode": "hyperstead-instances", "Privileged": False, "CapDrop": ["ALL"], "ReadonlyRootfs": True}}


def test_apply_spec_only_own_network():
    s = netz.apply_spec(_spec(), "c5")
    assert s["HostConfig"]["NetworkMode"] == "hs-net-c5"
    assert list(s["NetworkingConfig"]["EndpointsConfig"]) == ["hs-net-c5"]


def test_apply_spec_keeps_container_rights_tight():
    s = netz.apply_spec(_spec(), "c5")
    h = s["HostConfig"]
    assert h["Privileged"] is False and h["CapDrop"] == ["ALL"] and h["ReadonlyRootfs"] is True
    assert "Binds" not in h and "docker.sock" not in repr(s)


def test_apply_spec_rejects_bad_label():
    with pytest.raises(ValueError):
        netz.apply_spec(_spec(), "c1;x")


def test_two_instances_get_different_networks():
    a = netz.apply_spec(_spec(), "c1")
    b = netz.apply_spec(_spec(), "c2")
    assert a["HostConfig"]["NetworkMode"] != b["HostConfig"]["NetworkMode"]


def test_connect_peers_connects_only_portal_and_proxy(fake):
    res = netz.connect_peers("c4")
    assert res == {"hyperstead-portal": "ok", "hyperstead-caddy": "ok"}
    conns = [c for c in fake.calls if c[1].endswith("/connect")]
    assert [c[2]["Container"] for c in conns] == ["hyperstead-portal", "hyperstead-caddy"]
    assert all(c[1] == "/networks/hs-net-c4/connect" for c in conns)


def test_connect_peers_reports_failure_without_raising(fake):
    fake.fail[("POST", "/networks/hs-net-c4/connect")] = D.DockerError(500, "boom")
    res = netz.connect_peers("c4")
    assert all(v != "ok" for v in res.values())


def test_peers_from_environment(monkeypatch):
    monkeypatch.setenv("PCL_PORTAL_CONTAINER", "my-portal")
    monkeypatch.setenv("PCL_PROXY_CONTAINER", "")
    assert netz.peers() == ["my-portal"]


def test_release_disconnects_then_removes_network(fake):
    assert netz.release("c4") == "hs-net-c4"
    kinds = [(c[0], c[1].rsplit("/", 1)[1] if c[0] == "POST" else "delete") for c in fake.calls]
    assert kinds == [("POST", "disconnect"), ("POST", "disconnect"), ("DELETE", "delete")]
    assert fake.calls[-1][1] == "/networks/hs-net-c4"


def test_needs_migration_from_shared_network():
    old = {"NetworkSettings": {"Networks": {"hyperstead-instances": {}}}}
    new = {"NetworkSettings": {"Networks": {"hs-net-c9": {}}}}
    assert netz.needs_migration(old, "c9") is True
    assert netz.needs_migration(new, "c9") is False
    assert netz.needs_migration({}, "c9") is True


def test_old_shared_network_is_never_removed_by_migration(fake):
    # Umstieg: nur das neue Netz anlegen, nichts am alten loeschen.
    netz.prepare("c9")
    assert not [c for c in fake.calls if c[0] == "DELETE"]


# ---- F-A1: connect_peers auswerten, Caddy/Portal nach Neustart wieder verbinden -------------------------------------

import verwalter as V  # noqa: E402


class FakeManaged(Fake):
    """Attrappe mit Container-Liste und Inspect, damit der Verwalter-Ablauf ohne Docker laeuft."""

    def __init__(self, managed=None):
        super().__init__()
        self.managed = managed or []

    def __call__(self, method, path, body=None, ok=(200, 201, 204, 304), timeout=60):
        if method == "GET" and path.startswith("/containers/json"):
            self.calls.append((method, path, body))
            return [{"Names": ["/" + n], "State": st} for n, st in self.managed]
        return super().__call__(method, path, body, ok, timeout)


def _connects(f, net):
    return [c[2]["Container"] for c in f.calls if c[0] == "POST" and c[1] == f"/networks/{net}/connect"]


def test_failed_lists_only_peers_with_error():
    assert netz.failed({"a": "ok", "b": "boom"}) == ["b"]
    assert netz.failed({"a": "ok"}) == []
    assert netz.failed({}) == []


def test_provision_proxy_failure_is_hard_error(fake, monkeypatch):
    monkeypatch.setattr(V, "build_spec", lambda *a, **k: {"HostConfig": {}})
    monkeypatch.setattr(D, "inspect", lambda name: None)
    monkeypatch.setattr(D, "list_managed", lambda: [])
    monkeypatch.setattr(D, "create", lambda *a, **k: None)
    monkeypatch.setattr(D, "start", lambda *a, **k: None)
    monkeypatch.setattr(netz, "connect_peers", lambda label: {"hyperstead-portal": "ok", "hyperstead-caddy": "boom"})
    with pytest.raises(D.DockerError) as e:
        V.provision("c5", "trial", {})
    assert e.value.status == 502 and "proxy not connected" in str(e.value)


def test_provision_portal_failure_is_only_a_warning(fake, monkeypatch):
    monkeypatch.setattr(V, "build_spec", lambda *a, **k: {"HostConfig": {}})
    state = {"made": False}
    monkeypatch.setattr(D, "inspect", lambda name: {"State": {"Status": "running"}, "Config": {"Labels": {"hyperstead.plan": "trial"}}} if state["made"] else None)
    monkeypatch.setattr(D, "list_managed", lambda: [])
    monkeypatch.setattr(D, "create", lambda *a, **k: state.update(made=True))
    monkeypatch.setattr(D, "start", lambda *a, **k: None)
    monkeypatch.setattr(netz, "connect_peers", lambda label: {"hyperstead-portal": "boom", "hyperstead-caddy": "ok"})
    st = V.provision("c5", "trial", {})
    assert st["network_warnings"] and "hyperstead-portal" in st["network_warnings"][0]
    assert "boom" in st["network_warnings"][0]
    assert V.status("c5")["network_warnings"] == st["network_warnings"]


def test_warnings_are_cleared_after_a_clean_connect(monkeypatch):
    V.NET_WARN["c6"] = ["old"]
    monkeypatch.setattr(D, "inspect", lambda name: {"State": {"Status": "running"}, "Config": {"Labels": {}}})
    assert V._net_check("c6", {"hyperstead-portal": "ok", "hyperstead-caddy": "ok"}) == []
    assert V.status("c6")["network_warnings"] == []


def test_reconnect_all_connects_running_and_skips_stopped(monkeypatch):
    f = FakeManaged([("hs-c1", "running"), ("hs-c2", "exited"), ("hs-c3", "running"), ("other", "running")])
    monkeypatch.setattr(D, "call", f)
    monkeypatch.setenv("PCL_PORTAL_CONTAINER", "hyperstead-portal")
    monkeypatch.setenv("PCL_PROXY_CONTAINER", "hyperstead-caddy")
    res = netz.reconnect_all()
    assert sorted(res) == ["c1", "c3"]
    assert _connects(f, "hs-net-c1") == ["hyperstead-portal", "hyperstead-caddy"]
    assert _connects(f, "hs-net-c3") == ["hyperstead-portal", "hyperstead-caddy"]
    assert _connects(f, "hs-net-c2") == []
    assert all(v == "ok" for r in res.values() for v in r.values())


def test_reconnect_all_already_connected_stays_ok(monkeypatch):
    f = FakeManaged([("hs-c1", "running")])
    f.fail[("POST", "/networks/hs-net-c1/connect")] = D.DockerError(403, "endpoint with name hs-c1 already exists in network hs-net-c1")
    monkeypatch.setattr(D, "call", f)
    monkeypatch.setenv("PCL_PORTAL_CONTAINER", "hyperstead-portal")
    monkeypatch.setenv("PCL_PROXY_CONTAINER", "hyperstead-caddy")
    res = netz.reconnect_all()
    assert res == {"c1": {"hyperstead-portal": "ok", "hyperstead-caddy": "ok"}}
    assert netz.failed(res["c1"]) == []


def test_reconnect_all_never_raises_when_docker_is_down(monkeypatch):
    def boom(*a, **k):
        raise D.DockerError(0, "cannot reach Docker (OSError)")
    monkeypatch.setattr(D, "call", boom)
    assert netz.reconnect_all() == {}


def test_reconnect_failure_is_recorded_as_warning(monkeypatch):
    f = FakeManaged([("hs-c1", "running")])
    f.fail[("POST", "/networks/hs-net-c1/connect")] = D.DockerError(500, "boom")
    monkeypatch.setattr(D, "call", f)
    monkeypatch.setenv("PCL_PORTAL_CONTAINER", "hyperstead-portal")
    monkeypatch.setenv("PCL_PROXY_CONTAINER", "hyperstead-caddy")
    monkeypatch.setattr(D, "inspect", lambda name: {"State": {"Status": "running"}, "Config": {"Labels": {}}})
    V.NET_WARN.pop("c1", None)
    V.reconnect_peers()
    assert V.status("c1")["network_warnings"]
