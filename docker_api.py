"""Kleiner Docker-Engine-Client ueber den Unix-Socket (nur Standardbibliothek). Wird NUR vom Verwalter benutzt (verwalter.py).
Der Verwalter baut die Container-Einstellungen selbst, hier steht keine Eingabe von aussen drin."""
import http.client
import json
import os
import re
import socket

SOCK = os.environ.get("DOCKER_SOCKET", "/var/run/docker.sock")
LABEL_RE = re.compile(r"^c[0-9]{1,9}$")  # gleiche Regel wie im Verwalter
NET_PREFIX = "hs-net-"
NET_RE = re.compile(r"^hs-net-c[0-9]{1,9}$")
VOLUME_RE = re.compile(r"^hs-data-c[0-9]{1,9}$")
CONTAINER_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,62}$")


class DockerError(Exception):
    def __init__(self, status, msg):
        super().__init__(f"Docker {status}: {msg}")
        self.status = status
        self.msg = msg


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


# --- Netz je Instanz (Paket A) ---------------------------------------------------------------------------------
def network_name(label):
    """Netzname je Instanz, streng aus dem Label abgeleitet: hs-net-c<Nummer>. Alles andere -> ValueError."""
    if not isinstance(label, str) or not LABEL_RE.fullmatch(label):
        raise ValueError("invalid instance label")
    return NET_PREFIX + label


def _check_net(name):
    if not isinstance(name, str) or not NET_RE.fullmatch(name):
        raise ValueError("invalid instance network name")
    return name


def _check_container(name):
    if not isinstance(name, str) or not CONTAINER_RE.fullmatch(name):
        raise ValueError("invalid container name")
    return name


def ensure_instance_network(label):
    """Legt das eigene Bridge-Netz der Instanz an (falls fehlt). Bewusst NICHT Internal: die Instanz braucht Ausgang
    zu den KI-Anbietern. Docker trennt verschiedene Bridge-Netze untereinander. -> Netzname."""
    name = network_name(label)
    try:
        call("GET", f"/networks/{name}")
    except DockerError as e:
        if e.status != 404:
            raise
        call("POST", "/networks/create", {
            "Name": name, "Driver": "bridge", "Internal": False, "CheckDuplicate": True,
            "Labels": {"hyperstead.managed": "1", "hyperstead.label": label},
        })
    return name


def remove_network(name):
    """Entfernt ein Instanznetz. Fehlt es (404), ist das in Ordnung. Nur Namen hs-net-c<Nummer> sind erlaubt."""
    _check_net(name)
    try:
        call("DELETE", f"/networks/{name}")
    except DockerError as e:
        if e.status != 404:
            raise


def remove_volume(name):
    """Entfernt das Datenvolumen EINER Instanz (Daten + Datenbank unwiderruflich). Nur Namen hs-data-c<Nummer>, nie Platzhalter. Fehlt es (404): in Ordnung."""
    if not isinstance(name, str) or not VOLUME_RE.fullmatch(name):
        raise ValueError("invalid instance volume name")
    try:
        call("DELETE", f"/volumes/{name}")
    except DockerError as e:
        if e.status != 404:
            raise


def connect(net, container):
    """Haengt einen Container (Portal/Proxy) in ein Instanznetz. Schon verbunden ist in Ordnung."""
    _check_net(net)
    _check_container(container)
    try:
        call("POST", f"/networks/{net}/connect", {"Container": container})
    except DockerError as e:
        if e.status == 403 and "already exists" in (e.msg or "").lower():
            return
        raise


def disconnect(net, container):
    """Loest einen Container vom Instanznetz. Netz oder Container fehlt / nicht verbunden: in Ordnung."""
    _check_net(net)
    _check_container(container)
    try:
        call("POST", f"/networks/{net}/disconnect", {"Container": container, "Force": True})
    except DockerError as e:
        if e.status == 404 or (e.status in (400, 403) and "not connected" in (e.msg or "").lower()):
            return
        raise


def image_id(name):
    """ID des lokalen Images (z. B. hyperstead:latest) oder "" wenn es fehlt."""
    import urllib.parse
    try:
        return (call("GET", "/images/" + urllib.parse.quote(name, safe="") + "/json") or {}).get("Id", "")
    except DockerError as e:
        if e.status == 404:
            return ""
        raise


def list_managed():
    """Namen aller vom Verwalter angelegten Container (Label hyperstead.managed=1), auch gestoppte."""
    flt = json.dumps({"label": ["hyperstead.managed=1"]})
    import urllib.parse
    res = call("GET", "/containers/json?all=1&filters=" + urllib.parse.quote(flt)) or []
    return [(c["Names"][0].lstrip("/"), c.get("State", "")) for c in res]
