"""Kleiner Docker-Engine-Client ueber den Unix-Socket (nur Standardbibliothek). Wird NUR vom Verwalter benutzt (verwalter.py).
Der Verwalter baut die Container-Einstellungen selbst, hier steht keine Eingabe von aussen drin."""
import http.client
import json
import os
import socket

SOCK = os.environ.get("DOCKER_SOCKET", "/var/run/docker.sock")


class DockerError(Exception):
    def __init__(self, status, msg):
        super().__init__(f"Docker {status}: {msg}")
        self.status = status


class _Conn(http.client.HTTPConnection):
    def __init__(self, path, timeout=60):
        super().__init__("localhost", timeout=timeout)
        self.path = path

    def connect(self):
        s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        s.settimeout(self.timeout)
        s.connect(self.path)
        self.sock = s


def call(method, path, body=None, ok=(200, 201, 204, 304), timeout=60):
    c = _Conn(SOCK, timeout)
    try:
        data = json.dumps(body).encode() if body is not None else None
        c.request(method, path, body=data, headers={"Content-Type": "application/json"} if data else {})
        r = c.getresponse()
        raw = r.read()
        if r.status not in ok:
            try:
                msg = json.loads(raw).get("message", "")
            except Exception:
                msg = raw[:200].decode("utf-8", "replace")
            raise DockerError(r.status, msg)
        return json.loads(raw) if raw and r.getheader("Content-Type", "").startswith("application/json") else None
    except OSError as e:
        raise DockerError(0, f"cannot reach Docker ({e.__class__.__name__})")
    finally:
        c.close()


def inspect(name):
    try:
        return call("GET", f"/containers/{name}/json")
    except DockerError as e:
        if e.status == 404:
            return None
        raise


def create(name, spec):
    return call("POST", f"/containers/create?name={name}", spec)


def start(name):
    call("POST", f"/containers/{name}/start")


def stop(name):
    call("POST", f"/containers/{name}/stop?t=15", timeout=40)


def remove(name):
    call("DELETE", f"/containers/{name}?force=1")  # Volumen bleibt (Daten des Kunden)


def wait(name, timeout=900):
    """Wartet, bis der Container endet. -> Exit-Code."""
    r = call("POST", f"/containers/{name}/wait", timeout=timeout)
    return int((r or {}).get("StatusCode", 1))


def ensure_volume(name):
    call("POST", "/volumes/create", {"Name": name})


def ensure_network(name):
    try:
        call("GET", f"/networks/{name}")
    except DockerError as e:
        if e.status != 404:
            raise
        call("POST", "/networks/create", {"Name": name, "Driver": "bridge", "Internal": False})


def list_managed():
    """Namen aller vom Verwalter angelegten Container (Label hyperstead.managed=1), auch gestoppte."""
    flt = json.dumps({"label": ["hyperstead.managed=1"]})
    import urllib.parse
    res = call("GET", "/containers/json?all=1&filters=" + urllib.parse.quote(flt)) or []
    return [(c["Names"][0].lstrip("/"), c.get("State", "")) for c in res]
