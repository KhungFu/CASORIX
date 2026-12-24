"""Verwalter (Cloud, Wunsch ABI 2026-11-12): startet je Kunde eine eigene, abgeschottete CASORIX-Instanz als Docker-Container.
Eigener Dienst mit dem Docker-Socket, NUR im internen Netz erreichbar und nur mit Token. Er nimmt keine freien Docker-Befehle an: Image, Netz, Volumen,
Grenzen und Sicherheitsoptionen baut er selbst. Das Portal darf nur Label (c<Nummer>), Stufe und eine Liste erlaubter Werte schicken."""
import hmac
import os
import re
import threading
import time

from flask import Flask, abort, jsonify, request

import docker_api as D
import instances
import netz
import plans as PL

app = Flask(__name__)
LABEL_RE = re.compile(r"^c[0-9]{1,9}$")
IMAGE = os.environ.get("PCL_INSTANCE_IMAGE", "casorix:latest")
if IMAGE == "hyperstead:latest":  # alter Standardwert in der .env: dieses Image wird nicht mehr gebaut
    IMAGE = "casorix:latest"
MAX_INSTANCES = int(os.environ.get("VERWALTER_MAX", "0") or 0)  # feste Obergrenze, 0 = keine (Stufe 1: Grenze ist der Speicher, PCL_HOST_MEM_MAX)
# Neue Kunden nur, solange der Server weniger als so viel Prozent seines Arbeitsspeichers belegt (Wunsch ABI 2026-12-14: neuer Server erst, wenn der Speicher voll ist). 0 = aus.
HOST_MEM_MAX = max(0, min(99, int(os.environ.get("PCL_HOST_MEM_MAX", "80") or 0)))
MEMINFO = "/proc/meminfo"  # zeigt im Container den Speicher des ganzen Rechners (kein lxcfs)
NET_FULL = ("Docker has no free network addresses for a new customer. Run deploy/cloud/docker-netze.sh on the server once "
            "(adds room for 512 customer networks), then try again.")
# Nur diese Werte darf das Portal an die Instanz durchreichen (alles andere wird verworfen)
PASS_ENV = ("PCL_BASE_URL", "PCL_TZ", "PCL_OWNER_USER", "PCL_OWNER_EMAIL", "PCL_OWNER_PWHASH", "PCL_FIRM_LIMIT", "PCL_PORTAL_PUBLIC", "PCL_TRUST_CF")
# Bewusst NICHT durchgereicht (I-2): Betreiber-Mailzugang (PCL_MAIL_*) und der gemeinsame PCL_PROXY_KEY. Mail geht ueber das Portal,
# dem Proxy traut die Instanz ueber seine Adresse im eigenen Instanznetz (PCL_PROXY_HOST, siehe build_spec).
GB = 1024 ** 3
RES = {"shared": {"mem": 1 * GB, "cpu": 0.5, "pids": 256}, "dedicated": {"mem": 4 * GB, "cpu": 2.0, "pids": 512}}


def master():
    s = os.environ.get("PCL_SECRET_KEY", "").strip()
    if len(s) < 32:
        raise RuntimeError("PCL_SECRET_KEY is missing or shorter than 32 characters.")
    return s.encode()


def token():
    return instances.token()


def instance_key(label):
    """Hauptschluessel der Instanz: aus dem Hauptschluessel des Betreibers abgeleitet, je Kunde anders."""
    return instances.instance_key(label)


def cname(label):
    return "hs-" + label


def build_spec(label, plan_key, env_in):
    plan = PL.by_key(plan_key) or PL.by_key(PL.TRIAL_KEY)
    res = RES["dedicated" if plan["dedicated"] else "shared"]
    env = {k: str(v)[:600] for k, v in (env_in or {}).items() if k in PASS_ENV and "\n" not in str(v) and "\r" not in str(v)}
    if plan["paid"]:
        env["PCL_PLAN"] = "active"  # bezahlte Stufe: kein Testende (die Zahlung prueft der Betreiber)
    env.update({"PCL_CLOUD": "1", "PCL_PLAN_KEY": plan["key"], "PCL_SECRET_KEY": instance_key(label), "TRUST_PROXY": "1",
                "HOST": "0.0.0.0", "PORT": "8787", "PCL_LABEL": label, "PCL_PROXY_HOST": netz.proxy_name(),
                "PCL_PORTAL_URL": os.environ.get("PORTAL_INTERNAL_URL", "http://casorix-portal:8787")})
    if os.environ.get("PCL_CLOUD_CLI", "0") == "1":  # vorlaeufig zum Testen: Claude-/Codex-CLI in den Instanzen (Wunsch ABI 2026-12-12)
        env["PCL_CLOUD_CLI"] = "1"
    port = instances.instance_port(int(label[1:]))
    bind = os.environ.get("PORTAL_BIND", "").strip() or "127.0.0.1"
    spec = {
        "Image": IMAGE,
        "Env": [f"{k}={v}" for k, v in sorted(env.items())],
        "Labels": {"casorix.managed": "1", "casorix.label": label, "casorix.plan": plan["key"]},
        "HostConfig": {
            "Mounts": [{"Type": "volume", "Source": "hs-data-" + label, "Target": "/data"}],
            "Memory": res["mem"], "MemorySwap": res["mem"], "NanoCpus": int(res["cpu"] * 1e9), "PidsLimit": res["pids"],
            "ReadonlyRootfs": True, "CapDrop": ["ALL"], "SecurityOpt": ["no-new-privileges:true"],
            "Tmpfs": {"/tmp": "size=512m"}, "RestartPolicy": {"Name": "unless-stopped"}, "NetworkMode": D.network_name(label),
            "Privileged": False,
        },
    }
    if port:  # Test ohne Domain: Instanz zusaetzlich am Rechner erreichbar (Heimnetz, wenn PORTAL_BIND=0.0.0.0)
        spec["ExposedPorts"] = {"8787/tcp": {}}
        spec["HostConfig"]["PortBindings"] = {"8787/tcp": [{"HostIp": bind, "HostPort": str(port)}]}
    netz.apply_spec(spec, label)  # eigenes Netz hs-net-<label> (Paket A)
    return spec


# Letzte Netz-Warnungen je Instanz (Portal/Proxy konnte nicht ins Instanznetz gehaengt werden). Nur Namen und Docker-Meldung, keine Zugangsdaten.
NET_WARN = {}


def _net_check(label, res):
    """Wertet das Ergebnis von netz.connect_peers aus: loggt Fehler und merkt sie fuer status(label). -> Liste der Warnungen (leer = ok)."""
    bad = netz.failed(res)
    warns = [f"{p}: {str(res[p])[:200]}" for p in bad]
    if warns:
        NET_WARN[label] = warns
        print(f"WARNING: network {D.network_name(label)}: not connected: " + "; ".join(warns), flush=True)
    else:
        NET_WARN.pop(label, None)
    return warns


def status(label):
    i = D.inspect(cname(label))
    if not i:
        return {"label": label, "state": "missing", "network_warnings": []}
    return {"label": label, "state": i["State"].get("Status", "unknown"), "plan": D.label_of(i["Config"].get("Labels"), "plan", ""),
            "network_warnings": list(NET_WARN.get(label, []))}


def _peers_after_start(label, strict=False):
    """connect_peers + Auswertung. strict=True (neu angelegte Instanz): Scheitert der PROXY, ist die Instanz von aussen nicht erreichbar -> harter Fehler
    (DockerError 502). Scheitert nur das PORTAL, laeuft die Instanz weiter und der Betreiber sieht eine Warnung (reconnect_peers heilt sie spaeter)."""
    res = netz.connect_peers(label)
    _net_check(label, res)
    px = netz.proxy_name()
    if strict and px and px in netz.failed(res):
        raise D.DockerError(502, "proxy not connected to instance network")


def host_memory(path=None):
    """(gesamt, verfuegbar) in Bytes aus /proc/meminfo, (0, 0) wenn nicht lesbar (z. B. Windows/Mac-Docker-Desktop: dann keine Speichergrenze)."""
    try:
        vals = {}
        with open(path or MEMINFO, encoding="utf-8") as f:
            for line in f:
                k, _, rest = line.partition(":")
                if k in ("MemTotal", "MemAvailable"):
                    vals[k] = int(rest.split()[0]) * 1024
        return vals.get("MemTotal", 0), vals.get("MemAvailable", 0)
    except (OSError, ValueError, IndexError):
        return 0, 0


def capacity():
    """Wie voll ist dieser Server? used_pct = belegter Arbeitsspeicher, full = keine neuen Kunden mehr (PCL_HOST_MEM_MAX)."""
    total, avail = host_memory()
    used = round(100 * (total - avail) / total) if total else 0
    try:
        n = len(D.list_managed())
    except D.DockerError:
        n = -1
    return {"mem_total_gb": round(total / GB, 1), "used_pct": used, "max_pct": HOST_MEM_MAX, "instances": n,
            "full": bool(HOST_MEM_MAX and total and used >= HOST_MEM_MAX), "warn": bool(HOST_MEM_MAX and total and used >= HOST_MEM_MAX - 10)}


def net_pool_exhausted(e):
    """Docker meldet: keine freien Adressen fuer ein neues Netz (ab Werk nur ca. 31 Netze)."""
    m = (getattr(e, "msg", "") or str(e)).lower()
    return "address pool" in m or "fully subnetted" in m or "non-overlapping" in m


def _bindings(pb):
    return {k: sorted((b.get("HostIp", ""), str(b.get("HostPort", ""))) for b in (v or [])) for k, v in (pb or {}).items()}


def provision(label, plan_key, env_in):
    i = D.inspect(cname(label))
    if i:
        # Aendert sich der Port-Zugang (z. B. PORTAL_BIND nach doctor.sh --lan), wird der Container neu angelegt; das Datenvolumen bleibt.
        want = build_spec(label, plan_key, env_in)["HostConfig"].get("PortBindings")
        if _bindings(i.get("HostConfig", {}).get("PortBindings")) != _bindings(want):
            fl = (env_in or {}).get("PCL_FIRM_LIMIT")
            return change_plan(label, plan_key, int(fl) if str(fl or "").isdigit() else None)
        if (i.get("State") or {}).get("Status") == "created" and should_run(i):  # angelegt, aber nie gestartet (siehe should_run)
            with instance_lock():
                D.start(cname(label))
                _peers_after_start(label)
        return status(label)
    if MAX_INSTANCES and len(D.list_managed()) >= MAX_INSTANCES:
        raise D.DockerError(429, "The maximum number of instances is reached.")
    cap = capacity()
    if cap["full"]:
        raise D.DockerError(507, f"This server is full: {cap['used_pct']}% of its memory is in use (limit {HOST_MEM_MAX}%). "
                                 "Add a second server before taking new customers.")
    try:
        netz.prepare(label)
    except D.DockerError as e:
        if net_pool_exhausted(e):
            raise D.DockerError(507, NET_FULL)
        raise
    D.create(cname(label), build_spec(label, plan_key, env_in))
    D.start(cname(label))
    _peers_after_start(label, strict=True)
    return status(label)


# Eine Instanz wird nie von zwei Stellen gleichzeitig neu aufgesetzt (ABI 2026-12-14: refresh-instances.sh und die Selbstreparatur des
# Verwalters liefen gleichzeitig -> Docker 409 "removal ... already in progress"). Sperre innerhalb des Prozesses (Threads) UND ueber
# eine Sperrdatei fuer andere Prozesse im selben Container (refresh-instances.sh laeuft per "docker exec" im Verwalter-Container).
LOCK_FILE = os.environ.get("PCL_VERWALTER_LOCK", "/tmp/hs-verwalter.lock")
_inst_lock = threading.RLock()
_lock_depth = threading.local()


class instance_lock:
    def __enter__(self):
        _inst_lock.acquire()
        d = getattr(_lock_depth, "n", 0)
        _lock_depth.n = d + 1
        self.fh = None
        if d == 0:
            try:
                import fcntl
                self.fh = open(LOCK_FILE, "a")
                fcntl.flock(self.fh, fcntl.LOCK_EX)
            except (OSError, ImportError):  # ohne Sperrdatei (Windows/Tests ohne /tmp) bleibt die Sperre innerhalb des Prozesses
                self.fh = None
        return self

    def __exit__(self, *a):
        _lock_depth.n -= 1
        if self.fh:
            self.fh.close()  # gibt die flock-Sperre frei
        _inst_lock.release()
        return False


# "created" = angelegt, aber nie gestartet. Das passiert, wenn start.sh den Verwalter mitten in einer Erneuerung neu anlegt (zwischen
# create und start). So eine Instanz soll laufen, sie wurde nie bewusst gestoppt (das waere "exited"). Sonst blieb sie fuer immer aus und
# "Open CASORIX" zeigte HTTP ERROR 502 (ABI 2026-12-19, hs-c4).
# Eine gestoppte Instanz ist nach dem Erneuern bei Docker ebenfalls "created"; sie traegt darum das Label STOPPED_LABEL und bleibt aus.
STOPPED_LABEL = "casorix.stopped"


def should_run(i):
    i = i or {}
    st = (i.get("State") or {}).get("Status")
    if st == "created":
        return D.label_of((i.get("Config") or {}).get("Labels"), "stopped") != "1"
    return st in ("running", "restarting")


def start_stuck():
    """Instanzen im Zustand "created" starten und Portal/Caddy in ihr Netz haengen. Wirft nie. -> gestartete Labels."""
    done = []
    try:
        for name, state in D.list_managed():
            m = re.fullmatch(r"hs-(c[0-9]{1,9})", name or "")
            if not m or state != "created" or not should_run(D.inspect(name)):
                continue
            try:
                with instance_lock():
                    D.start(name)
                    _peers_after_start(m.group(1))
                done.append(m.group(1))
                print(f"NOTE: instance {m.group(1)} was created but never started; started it now", flush=True)
            except Exception as e:
                print(f"WARNING: start of {m.group(1)} failed: {e.__class__.__name__}", flush=True)
    except Exception as e:  # Hintergrundarbeit darf den Verwalter nie stoppen
        print(f"WARNING: start check failed: {e.__class__.__name__}", flush=True)
    return done


def refresh_image(label):
    """Ersetzt eine Instanz durch das lokal gebaute Image (neuer Code). Datenvolumen, Stufe, Einstellungen und
    Laufzustand bleiben: eine gestoppte Instanz bleibt gestoppt."""
    with instance_lock():
        return _refresh_image(label)


def _refresh_image(label):
    i = D.inspect(cname(label))
    if not i:
        raise D.DockerError(404, "no such instance")
    labels = i["Config"].get("Labels") or {}
    plan_key = D.label_of(labels, "plan") or PL.TRIAL_KEY
    env = dict(e.split("=", 1) for e in i["Config"].get("Env", []) if "=" in e)
    keep = {k: v for k, v in env.items() if k in PASS_ENV}
    was_running = should_run(i)
    try:
        D.stop(cname(label))
    except D.DockerError:
        pass
    D.remove(cname(label))
    netz.prepare(label)
    spec = build_spec(label, plan_key, keep)
    if not was_running:
        spec["Labels"][STOPPED_LABEL] = "1"  # bleibt gestoppt, auch wenn Docker sie nur als "created" fuehrt
    D.create(cname(label), spec)
    if was_running:
        D.start(cname(label))
        _peers_after_start(label)  # nur laufende Instanzen verbinden; Warnung, kein Abbruch (Instanz existiert bereits)
    return status(label)


def change_plan(label, plan_key, firms=None):
    """Neue Stufe: Container mit gleichen Werten neu anlegen, das Datenvolumen bleibt."""
    with instance_lock():
        return _change_plan(label, plan_key, firms)


def _change_plan(label, plan_key, firms=None):
    i = D.inspect(cname(label))
    if not i:
        raise D.DockerError(404, "no such instance")
    env = dict(e.split("=", 1) for e in i["Config"].get("Env", []) if "=" in e)
    keep = {k: v for k, v in env.items() if k in PASS_ENV and k != "PCL_FIRM_LIMIT"}
    if firms is not None:
        keep["PCL_FIRM_LIMIT"] = str(int(firms))  # Firmenzahl der Stufe, wie der Betreiber sie eingestellt hat
    try:
        D.stop(cname(label))
    except D.DockerError:
        pass
    D.remove(cname(label))
    netz.prepare(label)
    D.create(cname(label), build_spec(label, plan_key, keep))
    D.start(cname(label))
    _peers_after_start(label)
    return status(label)


def reconnect_peers():
    """Nach Neustart von Caddy/Portal: Peers in alle laufenden Instanznetze haengen und Warnungen aktualisieren. Wirft nie."""
    try:
        for label, res in netz.reconnect_all().items():
            _net_check(label, res)
    except Exception as e:  # Hintergrundarbeit darf den Verwalter nie stoppen
        print(f"WARNING: reconnect failed: {e.__class__.__name__}", flush=True)


# Portal/Caddy werden bei start.sh (docker compose up) NEU angelegt. Ein neuer Container haengt nicht in den hs-net-<label>-Netzen, die
# Instanzen kennen den Namen "casorix-portal" dann nicht mehr ("Name or service not known", ABI 2026-12-14). Der Verwalter startet
# dabei oft VOR dem neuen Portal (kein depends_on). Darum schaut er alle PCL_PEER_WATCH Sekunden nach, ob Portal oder Proxy eine neue
# Container-ID haben, und haengt sie dann sofort wieder in alle Instanznetze. Kostet sonst nur zwei Docker-Abfragen.
PEER_WATCH = max(5, int(os.environ.get("PCL_PEER_WATCH", "15") or 15))
_peer_seen = {}


def peers_changed():
    """True, wenn Portal oder Proxy seit dem letzten Aufruf eine andere Container-ID haben (neu angelegt/neu gestartet). Wirft nie."""
    changed = False
    for p in netz.peers():
        try:
            i = D.inspect(p) or {}
        except (D.DockerError, ValueError, OSError):
            continue
        cur = (i.get("Id") or "") + "|" + ((i.get("State") or {}).get("StartedAt") or "")
        if i and _peer_seen.get(p) != cur:
            _peer_seen[p] = cur
            changed = True
    return changed


def watch_peers_once():
    """Ein Durchlauf der Peer-Wache: bei neuem Portal/Proxy sofort in alle laufenden Instanznetze haengen. -> True wenn verbunden wurde."""
    if peers_changed():
        reconnect_peers()
        return True
    return False


def _peer_loop():
    while True:
        time.sleep(PEER_WATCH)
        try:
            watch_peers_once()
        except Exception as e:  # Hintergrundarbeit darf den Verwalter nie stoppen
            print(f"WARNING: peer watch failed: {e.__class__.__name__}", flush=True)


RECONNECT_EVERY = int(os.environ.get("PCL_RECONNECT_INTERVAL", "300"))  # Sekunden, 0 = nur einmal beim Start


AUTO_REFRESH = os.environ.get("PCL_AUTO_REFRESH", "1") != "0"


CANARY_WAIT = max(10, int(os.environ.get("PCL_CANARY_WAIT", "180") or 180))  # Sekunden, die eine erneuerte Instanz bis "gesund" hat
ROLLOUT = {"image": "", "blocked": "", "failed": "", "done": 0, "left": 0, "time": 0}
_sleep = time.sleep


def healthy(label, wait=None):
    """Wartet, bis die Instanz laeuft und (falls das Image eine Gesundheitspruefung hat) "healthy" meldet. -> True/False."""
    end = time.time() + (CANARY_WAIT if wait is None else wait)
    while True:
        i = D.inspect(cname(label)) or {}
        st = i.get("State") or {}
        h = (st.get("Health") or {}).get("Status")
        if st.get("Status") in ("exited", "dead") or h == "unhealthy":
            return False
        if st.get("Status") == "running" and h in (None, "healthy"):
            return True
        if time.time() >= end:
            return False
        _sleep(3)


def _batches(labels):
    """Stufen fuer ein Update: erst EINE Instanz (Probe), dann je etwa 10 %, mindestens eine."""
    if not labels:
        return []
    step = max(1, -(-(len(labels) - 1) // 10))
    rest = labels[1:]
    return [labels[:1]] + [rest[i:i + step] for i in range(0, len(rest), step)]


def auto_refresh():
    """Instanzen mit altem Image (nach git pull + start.sh) selbst auf das neue Image setzen (Wunsch ABI 2026-12-13: Welt erschien nicht,
    weil die Instanz noch alten Code hatte). Datenvolumen und Laufzustand bleiben (refresh_image).
    In Stufen (Stufe-1-Paket, ABI 2026-12-14): erst eine Instanz als Probe, dann je ca. 10 %. Wird eine laufende Instanz danach nicht gesund,
    stoppt das Update fuer dieses Image (ROLLOUT["blocked"]), die uebrigen Kunden bleiben auf der alten Version. Wirft nie. -> erneuerte Labels."""
    done = []
    if not AUTO_REFRESH:
        return done
    try:
        want = D.image_id(IMAGE)
        if not want or want == ROLLOUT["blocked"]:
            return done
        old, running = [], set()
        for name, _state in D.list_managed():
            m = re.fullmatch(r"hs-(c[0-9]{1,9})", name)
            i = D.inspect(name) if m else None
            if not i or not i.get("Image") or i["Image"] == want:
                continue
            old.append(m.group(1))
            if should_run(i):
                running.add(m.group(1))
        old.sort(key=lambda x: int(x[1:]))
        if old:
            ROLLOUT.update({"image": want, "failed": "", "done": 0, "left": len(old), "time": time.time()})
        for batch in _batches(old):
            for lbl in batch:
                try:
                    refresh_image(lbl)
                    done.append(lbl)
                    print(f"NOTE: instance {lbl} moved to the new program version", flush=True)
                except Exception as e:
                    print(f"WARNING: refresh of {lbl} failed: {e.__class__.__name__}", flush=True)
                    ROLLOUT.update({"blocked": want, "failed": lbl})
                    return done
            for lbl in batch:
                if lbl in running and not healthy(lbl):
                    ROLLOUT.update({"blocked": want, "failed": lbl})
                    print(f"WARNING: instance {lbl} is not healthy after the update; the update stops, the other customers keep the old version", flush=True)
                    return done
            ROLLOUT.update({"done": len(done), "left": len(old) - len(done)})
    except Exception as e:  # Hintergrundarbeit darf den Verwalter nie stoppen
        print(f"WARNING: auto refresh failed: {e.__class__.__name__}", flush=True)
    return done


def repair_networks():
    """Instanzen, die noch NICHT in ihrem eigenen Netz hs-net-<label> haengen (angelegt vor Paket A), neu aufsetzen. Sonst erreichen sie das
    Portal nicht ("The design service ... is not reachable", ABI 2026-12-14). Daten und Laufzustand bleiben (refresh_image). Wirft nie."""
    done = []
    try:
        for name, _state in D.list_managed():
            m = re.fullmatch(r"hs-(c[0-9]{1,9})", name)
            i = D.inspect(name) if m else None
            mode = ((i or {}).get("HostConfig") or {}).get("NetworkMode")
            if not mode or mode == D.network_name(m.group(1)):
                continue
            try:
                refresh_image(m.group(1))
                done.append(m.group(1))
                print(f"NOTE: instance {m.group(1)} moved into its own network (was {mode[:40]})", flush=True)
            except Exception as e:
                print(f"WARNING: network repair of {m.group(1)} failed: {e.__class__.__name__}", flush=True)
    except Exception as e:  # Hintergrundarbeit darf den Verwalter nie stoppen
        print(f"WARNING: network repair failed: {e.__class__.__name__}", flush=True)
    return done


def _reconnect_loop():
    while True:
        peers_changed()  # aktuellen Stand merken, die Peer-Wache meldet nur spaetere Wechsel
        reconnect_peers()  # zuerst: Portal/Caddy in alle Netze (dauert Sekunden, Updates koennen Minuten dauern)
        start_stuck()
        auto_refresh()
        repair_networks()
        reconnect_peers()
        if RECONNECT_EVERY <= 0:
            return
        time.sleep(RECONNECT_EVERY)


BACKUP_VOLUME = os.environ.get("PCL_BACKUP_VOLUME", "hs-backups")
BACKUP_KEEP = max(1, int(os.environ.get("PCL_BACKUP_KEEP", "7")))
BACKUP_HOUR = int(os.environ.get("PCL_BACKUP_HOUR", "3"))
LAST = {"time": 0, "results": {}, "running": False}
_bk_lock = threading.Lock()


PORTAL_BACKUP = os.environ.get("PCL_PORTAL_BACKUP", "1") != "0"
VOL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,127}$")


def portal_volume():
    """Name des Datenvolumens des Portals (Konten, Zahlungen, Designs), aus dem Portal-Container gelesen.
    None = kein Portal-Container auf diesem Rechner (nichts zu sichern), "" = Portal ohne Datenvolumen (Fehler)."""
    name = os.environ.get("PCL_PORTAL_CONTAINER", "casorix-portal").strip()
    i = D.inspect(name) if name else None
    if not i:
        return None
    for m in i.get("Mounts") or []:
        if m.get("Type") == "volume" and m.get("Destination") == "/data" and VOL_RE.fullmatch(m.get("Name") or ""):
            return m["Name"]
    return ""


def backup_spec(label, volume=None):
    """Hilfs-Container: liest das Datenvolumen NUR lesend, schreibt ein tar.gz ins Sicherungsvolumen, loescht aeltere Sicherungen. Kein Netz.
    Laeuft als root nur mit DAC_READ_SEARCH (Dateien des Instanz-Benutzers lesen), sonst keine Rechte."""
    cmd = (f'tar czf "/backup/{label}-$(date +%Y%m%d-%H%M%S).tgz" -C /data . && '
           f'ls -1t /backup/{label}-*.tgz | tail -n +{BACKUP_KEEP + 1} | xargs -r rm -f')
    return {
        "Image": IMAGE, "Entrypoint": ["sh", "-c"], "Cmd": [cmd], "User": "0",
        "Labels": {"casorix.backup": "1"},
        "HostConfig": {
            "Mounts": [{"Type": "volume", "Source": volume or "hs-data-" + label, "Target": "/data", "ReadOnly": True},
                       {"Type": "volume", "Source": BACKUP_VOLUME, "Target": "/backup"}],
            "NetworkMode": "none", "ReadonlyRootfs": True, "CapDrop": ["ALL"], "CapAdd": ["DAC_READ_SEARCH"],
            "SecurityOpt": ["no-new-privileges:true"], "Memory": 256 * 1024 * 1024, "PidsLimit": 64, "Privileged": False,
        },
    }


def backup_one(label, container=None, volume=None):
    """Sichert eine Instanz (oder mit container/volume das Portal). Laeuft sie, wird sie kurz angehalten (konsistente Datenbank) und danach wieder gestartet."""
    name, helper = container or cname(label), "hs-backup-" + label
    st = D.inspect(name)
    was_running = bool(st and st["State"].get("Running", st["State"].get("Status") == "running"))
    if was_running:
        D.stop(name)
    try:
        if D.inspect(helper):
            D.remove(helper)
        D.create(helper, backup_spec(label, volume))
        D.start(helper)
        code = D.wait(helper)
    finally:
        try:
            D.remove(helper)
        except D.DockerError:
            pass
        if was_running:
            D.start(name)
    if code != 0:
        raise D.DockerError(502, f"backup helper exited with {code}")


def backup_all():
    """Sichert alle Instanzen nacheinander. Nur ein Lauf gleichzeitig. Fehler einer Instanz stoppen die anderen nicht."""
    if not _bk_lock.acquire(blocking=False):
        return False
    try:
        LAST["running"], res = True, {}
        D.ensure_volume(BACKUP_VOLUME)
        for n, _s in D.list_managed():
            label = n[3:] if n.startswith("hs-") else n
            if not LABEL_RE.fullmatch(label):
                continue
            try:
                backup_one(label)
                res[label] = "ok"
            except Exception as err:
                res[label] = "error: " + str(err)[:120]
        if PORTAL_BACKUP:  # Portal-Datenbank (Konten, Zahlungen) mitsichern; vorher fehlte sie in den Sicherungen
            try:
                vol = portal_volume()
                if vol is None:
                    pass
                elif vol:
                    backup_one("portal", container=os.environ.get("PCL_PORTAL_CONTAINER", "casorix-portal").strip(), volume=vol)
                    res["portal"] = "ok"
                else:
                    res["portal"] = "error: portal volume not found"
            except Exception as err:
                res["portal"] = "error: " + str(err)[:120]
        LAST.update({"time": time.time(), "results": res})
    finally:
        LAST["running"] = False
        _bk_lock.release()
    return True


def _backup_loop():
    done_day = ""
    while True:
        lt = time.localtime()
        day = time.strftime("%Y-%m-%d", lt)
        if lt.tm_hour >= BACKUP_HOUR and day != done_day:
            done_day = day
            try:
                backup_all()
            except Exception:
                pass
        time.sleep(60)


@app.before_request
def auth():
    got = (request.headers.get("Authorization") or "").removeprefix("Bearer ").strip()
    if not got or not hmac.compare_digest(got, token()):
        abort(401)


def _label(label):
    if not LABEL_RE.fullmatch(label):
        abort(400, "bad label")
    return label


@app.errorhandler(D.DockerError)
def docker_err(e):
    return jsonify({"error": str(e)}), (e.status if e.status in (404, 429, 507) else 502)


@app.post("/instances")
def api_create():
    d = request.get_json(force=True) or {}
    return jsonify(provision(_label(str(d.get("label", ""))), str(d.get("plan", "")), d.get("env") or {}))


@app.get("/instances/<label>")
def api_status(label):
    return jsonify(status(_label(label)))


@app.post("/instances/<label>/plan")
def api_plan(label):
    p = str((request.get_json(force=True) or {}).get("plan", ""))
    if not PL.by_key(p):
        abort(400, "unknown plan")
    firms = (request.get_json(force=True) or {}).get("firms")
    if firms is not None and (not isinstance(firms, int) or isinstance(firms, bool) or not 0 <= firms <= 1000):
        abort(400, "bad firms")
    return jsonify(change_plan(_label(label), p, firms))


@app.post("/instances/<label>/stop")
def api_stop(label):
    D.stop(cname(_label(label)))
    return jsonify(status(label))


@app.post("/instances/<label>/start")
def api_start(label):
    D.start(cname(_label(label)))
    return jsonify(status(label))


@app.delete("/instances/<label>")
def api_delete(label):
    label = _label(label)
    D.remove(cname(label))  # Daten bleiben im Volumen, bis der Betreiber sie loescht
    try:
        netz.release(label)  # Portal/Proxy loesen, Instanznetz entfernen
    except (D.DockerError, ValueError):
        pass  # Netz bleibt notfalls liegen; die Loeschung der Instanz scheitert daran nicht
    return jsonify({"label": label, "state": "missing"})


def backup_purge_spec(label):
    """Hilfs-Container: loescht NUR die Sicherungen dieses einen Labels (Dateien <label>-*.tgz) im Sicherungsvolumen. Kein Netz, keine Rechte."""
    return {
        "Image": IMAGE, "Entrypoint": ["sh", "-c"], "Cmd": [f'rm -f /backup/{label}-*.tgz'], "User": "0",
        "Labels": {"casorix.backup": "1"},
        "HostConfig": {
            "Mounts": [{"Type": "volume", "Source": BACKUP_VOLUME, "Target": "/backup"}],
            "NetworkMode": "none", "ReadonlyRootfs": True, "CapDrop": ["ALL"], "CapAdd": ["DAC_OVERRIDE"],
            "SecurityOpt": ["no-new-privileges:true"], "Memory": 64 * 1024 * 1024, "PidsLimit": 16, "Privileged": False,
        },
    }


def drop_backups(label):
    """Entfernt alle Sicherungen eines gelöschten Kunden (nur auf ausdrückliche Anweisung)."""
    helper = "hs-backup-rm-" + label
    D.ensure_volume(BACKUP_VOLUME)
    if D.inspect(helper):
        D.remove(helper)
    D.create(helper, backup_purge_spec(label))
    try:
        D.start(helper)
        code = D.wait(helper)
    finally:
        try:
            D.remove(helper)
        except D.DockerError:
            pass
    if code != 0:
        raise D.DockerError(502, f"removing the backups failed (helper exited with {code})")


def purge(label, no_backup=False, drop_all_backups=False):
    """Instanz endgültig entfernen: (1) Sicherung ins Sicherungsvolumen (bleibt liegen), ohne Sicherung nur mit no_backup=True
    (drop_all_backups=True macht keine neue Sicherung und entfernt auch die alten), (2) Container, (3) Instanznetz, (4) Datenvolumen
    mit der Datenbank, (5) auf Wunsch alle Sicherungen. Betrifft nur Namen, die streng aus dem Label abgeleitet sind.
    Ein Rest-Netz wird NICHT übergangen: Das Entfernen bricht dann mit 502 ab, das Datenvolumen bleibt, und derselbe Aufruf kann wiederholt werden."""
    name, vol = cname(label), "hs-data-" + label
    i = D.inspect(name)
    if i:
        lab = i.get("Config", {}).get("Labels", {}) or {}
        if D.label_of(lab, "managed") != "1" or D.label_of(lab, "label") != label:
            raise D.DockerError(409, "container is not a managed instance with this label")
    if not no_backup and not drop_all_backups:
        try:
            D.ensure_volume(BACKUP_VOLUME)
            backup_one(label)
        except Exception as err:
            raise D.DockerError(502, "backup failed, nothing was deleted: " + str(err)[:120])
    if i or D.inspect(name):
        D.remove(name)
    try:
        netz.release(label)
    except (D.DockerError, ValueError) as err:
        NET_WARN[label] = ["network left over: " + str(err)[:120]]
        raise D.DockerError(502, "the instance network could not be removed (" + str(err)[:100] + "); the data volume is still there, repeat the removal")
    D.remove_volume(vol)
    NET_WARN.pop(label, None)
    if drop_all_backups:
        drop_backups(label)
    return {"label": label, "state": "missing", "backup": not (no_backup or drop_all_backups), "backups_dropped": bool(drop_all_backups)}


@app.post("/instances/<label>/purge")
def api_purge(label):
    label = _label(label)
    d = request.get_json(force=True) or {}
    if d.get("confirm") != label:
        abort(400, "confirm must equal the label")
    return jsonify(purge(label, no_backup=d.get("no_backup") is True, drop_all_backups=d.get("drop_backups") is True))


@app.post("/backups/run")
def api_backup_run():
    threading.Thread(target=backup_all, daemon=True).start()
    return jsonify({"started": True})


@app.get("/backups")
def api_backups():
    return jsonify(LAST)


def unhealthy():
    """Instanzen, die haengen: Gesundheitspruefung rot, Neustart-Schleife, tot oder wegen Speichermangel beendet. -> Labels."""
    out = []
    for name, _st in D.list_managed():
        m = re.fullmatch(r"hs-(c[0-9]{1,9})", name)
        st = ((D.inspect(name) or {}).get("State") or {}) if m else {}
        if m and ((st.get("Health") or {}).get("Status") == "unhealthy" or st.get("Status") in ("restarting", "dead") or st.get("OOMKilled")):
            out.append(m.group(1))
    return out


@app.get("/capacity")
def api_capacity():
    """Fuer die Ueberwachung im Portal: Speicher, Update-Stand, haengende Instanzen, Sicherungen."""
    try:
        bad = unhealthy()
    except D.DockerError:
        bad = None
    return jsonify({**capacity(), "rollout": dict(ROLLOUT), "unhealthy": bad, "backups": LAST})


def main():
    master()
    threading.Thread(target=_reconnect_loop, daemon=True).start()
    threading.Thread(target=_peer_loop, daemon=True).start()
    threading.Thread(target=_backup_loop, daemon=True).start()
    app.run(host=os.environ.get("HOST", "0.0.0.0"), port=int(os.environ.get("PORT", "8790")), threaded=False)


if __name__ == "__main__":
    main()
