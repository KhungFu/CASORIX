"""Verwalter (Cloud, Wunsch ABI 2026-11-12): startet je Kunde eine eigene, abgeschottete Hyperstead-Instanz als Docker-Container.
Eigener Dienst mit dem Docker-Socket, NUR im internen Netz erreichbar und nur mit Token. Er nimmt keine freien Docker-Befehle an: Image, Netz, Volumen,
Grenzen und Sicherheitsoptionen baut er selbst. Das Portal darf nur Label (c<Nummer>), Stufe und eine Liste erlaubter Werte schicken."""
import hashlib
import hmac
import os
import re

from flask import Flask, abort, jsonify, request

import docker_api as D
import instances
import plans as PL

app = Flask(__name__)
LABEL_RE = re.compile(r"^c[0-9]{1,9}$")
IMAGE = os.environ.get("PCL_INSTANCE_IMAGE", "hyperstead:latest")
NETWORK = os.environ.get("PCL_INSTANCE_NETWORK", "hyperstead-net")
MAX_INSTANCES = int(os.environ.get("VERWALTER_MAX", "50"))
# Nur diese Werte darf das Portal an die Instanz durchreichen (alles andere wird verworfen)
PASS_ENV = ("PCL_MAIL_HOST", "PCL_MAIL_PORT", "PCL_MAIL_USER", "PCL_MAIL_PASSWORD", "PCL_MAIL_FROM", "PCL_BASE_URL", "PCL_TZ",
            "PCL_OWNER_USER", "PCL_OWNER_EMAIL", "PCL_OWNER_PWHASH")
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
                "HOST": "0.0.0.0", "PORT": "8787", "PCL_LABEL": label,
                "PCL_PORTAL_URL": os.environ.get("PORTAL_INTERNAL_URL", "http://hyperstead-portal:8787")})
    return {
        "Image": IMAGE,
        "Env": [f"{k}={v}" for k, v in sorted(env.items())],
        "Labels": {"hyperstead.managed": "1", "hyperstead.label": label, "hyperstead.plan": plan["key"]},
        "HostConfig": {
            "Mounts": [{"Type": "volume", "Source": "hs-data-" + label, "Target": "/data"}],
            "Memory": res["mem"], "MemorySwap": res["mem"], "NanoCpus": int(res["cpu"] * 1e9), "PidsLimit": res["pids"],
            "ReadonlyRootfs": True, "CapDrop": ["ALL"], "SecurityOpt": ["no-new-privileges:true"],
            "Tmpfs": {"/tmp": "size=512m"}, "RestartPolicy": {"Name": "unless-stopped"}, "NetworkMode": NETWORK,
            "Privileged": False,
        },
    }


def status(label):
    i = D.inspect(cname(label))
    if not i:
        return {"label": label, "state": "missing"}
    return {"label": label, "state": i["State"].get("Status", "unknown"), "plan": i["Config"].get("Labels", {}).get("hyperstead.plan", "")}


def provision(label, plan_key, env_in):
    if D.inspect(cname(label)):
        return status(label)
    if len(D.list_managed()) >= MAX_INSTANCES:
        raise D.DockerError(429, "The maximum number of instances is reached.")
    D.ensure_network(NETWORK)
    D.create(cname(label), build_spec(label, plan_key, env_in))
    D.start(cname(label))
    return status(label)


def change_plan(label, plan_key):
    """Neue Stufe: Container mit gleichen Werten neu anlegen, das Datenvolumen bleibt."""
    i = D.inspect(cname(label))
    if not i:
        raise D.DockerError(404, "no such instance")
    env = dict(e.split("=", 1) for e in i["Config"].get("Env", []) if "=" in e)
    keep = {k: v for k, v in env.items() if k in PASS_ENV}
    try:
        D.stop(cname(label))
    except D.DockerError:
        pass
    D.remove(cname(label))
    D.create(cname(label), build_spec(label, plan_key, keep))
    D.start(cname(label))
    return status(label)


@app.before_request
def auth():
    got = (request.headers.get("Authorization") or "").removeprefix("Bearer ").strip()
    if not got or not hmac.compare_digest(got, token()):
        abort(401)


def _label(label):
    if not LABEL_RE.match(label):
        abort(400, "bad label")
    return label


@app.errorhandler(D.DockerError)
def docker_err(e):
    return jsonify({"error": str(e)}), (e.status if e.status in (404, 429) else 502)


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
    return jsonify(change_plan(_label(label), p))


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
    D.remove(cname(_label(label)))  # Daten bleiben im Volumen, bis der Betreiber sie loescht
    return jsonify({"label": label, "state": "missing"})


def main():
    master()
    app.run(host=os.environ.get("HOST", "0.0.0.0"), port=int(os.environ.get("PORT", "8790")), threaded=False)


if __name__ == "__main__":
    main()
