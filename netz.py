"""Netz je Kundeninstanz (Paket A). Reine Hilfsfunktionen fuer den Verwalter; sie sprechen nur ueber docker_api mit Docker.
Jede Instanz haengt in einem eigenen Bridge-Netz hs-net-<label>. Nur Portal und Proxy (feste Containernamen aus der
Umgebung, nie aus Portal-Eingaben) werden zusaetzlich in dieses Netz gehaengt. Instanzen sehen sich untereinander nicht.
Kein Privileged, kein Docker-Socket in Instanzen: daran aendert dieses Modul nichts."""
import os
import re

import docker_api as D

_NAME_RE = re.compile(r"^hs-(c[0-9]{1,9})$")


def peers():
    """Containernamen von Portal und Proxy (leer = nicht verbinden). ASSUMPTION: Standardnamen wie in docker-compose.yml."""
    out = []
    for var, default in (("PCL_PORTAL_CONTAINER", "hyperstead-portal"), ("PCL_PROXY_CONTAINER", "hyperstead-caddy")):
        v = os.environ.get(var, default).strip()
        if v and v not in out:
            out.append(v)
    return out


def apply_spec(spec, label):
    """Setzt das Instanznetz in die Container-Einstellungen (NetworkMode + NetworkingConfig). Aendert sonst nichts."""
    net = D.network_name(label)
    spec["HostConfig"]["NetworkMode"] = net
    spec["NetworkingConfig"] = {"EndpointsConfig": {net: {}}}
    return spec


def prepare(label):
    """Vor dem Anlegen des Containers: Netz anlegen. -> Netzname."""
    return D.ensure_instance_network(label)


def connect_peers(label):
    """Nach dem Start: Portal und Proxy ins Instanznetz haengen. -> {containername: 'ok' | Fehlertext}."""
    net = D.network_name(label)
    res = {}
    for p in peers():
        try:
            D.connect(net, p)
            res[p] = "ok"
        except (D.DockerError, ValueError) as e:
            res[p] = str(e)
    return res


def failed(res):
    """Peers (Containernamen), deren Verbindung scheiterte. res = Ergebnis von connect_peers. Leer = alles in Ordnung."""
    return [p for p, v in (res or {}).items() if v != "ok"]


def proxy_name():
    """Containername des Proxys (Caddy) aus der Umgebung, '' = nicht konfiguriert."""
    return os.environ.get("PCL_PROXY_CONTAINER", "hyperstead-caddy").strip()


def reconnect_all():
    """Haengt Portal und Proxy erneut in die Netze ALLER LAUFENDEN verwalteten Instanzen (gestoppte werden uebersprungen).
    Noetig nach einem Neustart/Neuanlegen von Caddy oder Portal: Docker haengt einen neu angelegten Container nicht von selbst in die
    hs-net-<label>-Netze. Schon verbundene Peers sind in Ordnung (docker_api.connect). Wirft nie. -> {label: {peer: 'ok' | Fehlertext}}."""
    out = {}
    try:
        items = D.list_managed()
    except (D.DockerError, ValueError, OSError):
        return out
    for name, state in items:
        m = _NAME_RE.match(name or "")
        if not m or state != "running":
            continue
        out[m.group(1)] = connect_peers(m.group(1))
    return out


def release(label):
    """Nach dem Entfernen des Containers: Portal/Proxy loesen, dann das Netz entfernen. -> Netzname."""
    net = D.network_name(label)
    for p in peers():
        try:
            D.disconnect(net, p)
        except (D.DockerError, ValueError):
            pass
    D.remove_network(net)
    return net


def networks_of(inspect_data):
    """Netznamen, in denen ein inspizierter Container haengt."""
    return sorted(((inspect_data or {}).get("NetworkSettings", {}).get("Networks") or {}).keys())


def needs_migration(inspect_data, label):
    """True, wenn die Instanz noch nicht (nur) im eigenen Netz haengt. Das alte Netz wird NIE automatisch geloescht."""
    return networks_of(inspect_data) != [D.network_name(label)]
