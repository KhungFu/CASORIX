"""Verbindung des Portals zum Verwalter (verwalter.py): Instanz je Kunde anlegen, Stufe aendern, Status abfragen.
Das Token ist aus PCL_SECRET_KEY abgeleitet, beide Dienste lesen dieselbe .env. Ohne Verwalter (kein Docker) bleibt der Status 'pending'."""
import hashlib
import hmac
import os
import secrets
import time

import requests

URL = os.environ.get("VERWALTER_URL", "http://hyperstead-verwalter:8790").rstrip("/")


def token():
    s = os.environ.get("PCL_SECRET_KEY", "").strip()
    if len(s) < 32:
        raise RuntimeError("PCL_SECRET_KEY is missing or shorter than 32 characters.")
    return hmac.new(s.encode(), b"verwalter-v1", hashlib.sha256).hexdigest()


def instance_key(lbl):
    """Hauptschluessel einer Kunden-Instanz: aus dem Hauptschluessel des Betreibers abgeleitet, je Kunde anders (Verwalter und Portal rechnen gleich)."""
    s = os.environ.get("PCL_SECRET_KEY", "").strip()
    if len(s) < 32:
        raise RuntimeError("PCL_SECRET_KEY is missing or shorter than 32 characters.")
    return hmac.new(s.encode(), b"instance:" + lbl.encode(), hashlib.sha256).hexdigest()


def design_token(inst_key):
    """Token, mit dem eine Instanz ihr aktives Design beim Portal abholt (nur lesen). Die Instanz kennt ihren eigenen Schluessel, das Portal rechnet ihn nach."""
    return hmac.new(inst_key.encode(), b"design-v1", hashlib.sha256).hexdigest()


def mail_token(inst_key):
    """Token, mit dem eine Instanz beim Portal Mail an IHREN Besitzer anfordert (I-2: kein Mailzugang in der Instanz). Anderer Zweck als design_token."""
    return hmac.new(inst_key.encode(), b"mail-v1", hashlib.sha256).hexdigest()


def sso_make(inst_key, ttl=120):
    """Einmal-Ticket fuer die Anmeldung in der eigenen Instanz: exp.nonce.sig (Schluessel = Schluessel der Instanz)."""
    exp, nonce = int(time.time()) + ttl, secrets.token_hex(8)
    return f"{exp}.{nonce}." + hmac.new(inst_key.encode(), f"sso-v1|{exp}|{nonce}".encode(), hashlib.sha256).hexdigest()


def sso_check(inst_key, tok):
    """Nonce des Tickets, wenn Signatur stimmt und es nicht abgelaufen ist, sonst None (Einmaligkeit prueft der Aufrufer)."""
    try:
        exp, nonce, sig = (tok or "").split(".", 2)
        good = hmac.new(inst_key.encode(), f"sso-v1|{int(exp)}|{nonce}".encode(), hashlib.sha256).hexdigest()
        return nonce if int(exp) > time.time() and hmac.compare_digest(sig, good) else None
    except (ValueError, TypeError):
        return None


def enabled():
    return os.environ.get("VERWALTER", "1") != "0"


def label(customer_id):
    return f"c{int(customer_id)}"


def _req(method, path, body=None):
    r = requests.request(method, URL + path, json=body, headers={"Authorization": "Bearer " + token()}, timeout=60)
    if r.status_code >= 400:
        try:
            msg = r.json().get("error") or r.text[:120]
        except Exception:
            msg = r.text[:120]
        raise RuntimeError(f"Verwalter {r.status_code}: {msg}")
    return r.json()


def create(customer_id, plan, env):
    return _req("POST", "/instances", {"label": label(customer_id), "plan": plan, "env": env})


def status(customer_id):
    return _req("GET", f"/instances/{label(customer_id)}")


def set_plan(customer_id, plan, firms=None):
    return _req("POST", f"/instances/{label(customer_id)}/plan", {"plan": plan, "firms": firms})


def purge(customer_id, no_backup=False, drop_backups=False):
    """Instanz endgueltig entfernen (Container, Netz, Volumen mit Datenbank). Vorher Sicherung, ausser no_backup=True.
    drop_backups=True entfernt zusaetzlich alle Sicherungen dieses Kunden (ausdruecklich, ohne neue Sicherung)."""
    lbl = label(customer_id)
    return _req("POST", f"/instances/{lbl}/purge", {"confirm": lbl, "no_backup": bool(no_backup), "drop_backups": bool(drop_backups)})


def port_base():
    """Test ohne Domain (Heimnetz): Instanz c<N> ist am Rechner unter Port PCL_INSTANCE_PORT_BASE + N erreichbar. 0 = aus."""
    v = os.environ.get("PCL_INSTANCE_PORT_BASE", "").strip()
    return int(v) if v.isdigit() and 1024 <= int(v) <= 64000 else 0


def instance_port(customer_id):
    b = port_base()
    return b + int(customer_id) if b and 0 < int(customer_id) < 1000 else 0


def tls_port(customer_id):
    """Instanz ohne eigene Domain, aber mit HTTPS ueber Caddy: https://<Portal-Adresse>:<PCL_INSTANCE_TLS_BASE + N>. 0 = aus."""
    v = os.environ.get("PCL_INSTANCE_TLS_BASE", "").strip()
    return int(v) + int(customer_id) if v.isdigit() and 1024 <= int(v) <= 64000 and 0 < int(customer_id) < 10 else 0


def instance_url(base_domain, customer_id):
    return f"https://{label(customer_id)}.{base_domain}" if base_domain else ""


def backups():
    """Stand der Sicherungen der Kundenvolumen: {time, running, results{label: ok|error...}}."""
    return _req("GET", "/backups")


def backup_run():
    return _req("POST", "/backups/run", {})


def capacity():
    """Ueberwachung: Speicher des Servers, Update-Stand, haengende Instanzen, Sicherungen (Verwalter /capacity)."""
    return _req("GET", "/capacity")
