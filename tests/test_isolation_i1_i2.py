"""Pakete I-1 und I-2 (Isolation): CF-Connecting-IP, Sperre je Konto, kein Mailzugang und kein gemeinsamer Proxy-Schluessel in der Instanz.
Alles hermetisch (kein Docker, kein Netz, kein SMTP)."""
import importlib
import re
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
MASTER = "M" * 48


# ------------------------------------------------------------------ I-1: CF-Connecting-IP
def _app(monkeypatch):
    import app as A
    monkeypatch.setattr(A, "TRUST_PROXY", True)
    monkeypatch.setenv("PCL_PROXY_KEY", "geheim-geheim-1234")
    monkeypatch.delenv("PCL_TRUST_CF", raising=False)
    return A


H = {"X-PCL-Proxy": "geheim-geheim-1234", "X-Forwarded-For": "203.0.113.7", "CF-Connecting-IP": "6.6.6.6"}


def test_cf_kopf_wird_standardmaessig_ignoriert(monkeypatch):
    A = _app(monkeypatch)
    with A.app.test_request_context("/", headers=H):
        assert A.client_ip() == "203.0.113.7"


def test_cf_kopf_nur_mit_ausdruecklicher_einstellung(monkeypatch):
    A = _app(monkeypatch)
    monkeypatch.setenv("PCL_TRUST_CF", "1")
    with A.app.test_request_context("/", headers=H):
        assert A.client_ip() == "6.6.6.6"
    monkeypatch.setenv("PCL_TRUST_CF", "0")
    with A.app.test_request_context("/", headers=H):
        assert A.client_ip() == "203.0.113.7"


def test_cf_kopf_ohne_proxy_vertrauen_nie(monkeypatch):
    A = _app(monkeypatch)
    monkeypatch.setenv("PCL_TRUST_CF", "1")
    h = dict(H, **{"X-PCL-Proxy": "falsch"})  # direkter Zugriff auf den Instanz-Port
    with A.app.test_request_context("/", headers=h, environ_base={"REMOTE_ADDR": "10.0.0.9"}):
        assert A.client_ip() == "10.0.0.9"


@pytest.mark.parametrize("name", ["Caddyfile", "Caddyfile.simple", "Caddyfile.portal"])
def test_caddy_entfernt_cf_connecting_ip(name):
    txt = (ROOT / "deploy" / "cloud" / name).read_text(encoding="utf-8")
    assert "header_up -CF-Connecting-IP" in txt
    # jeder reverse_proxy-Block zu einer Instanz bzw. zum Portal entfernt den Kopf
    assert txt.count("reverse_proxy") == txt.count("header_up -CF-Connecting-IP")


# ------------------------------------------------------------------ I-1: Sperre je Konto
def _konto(monkeypatch, name="victim"):
    import app as A
    monkeypatch.setattr(A, "CLOUD", True)
    monkeypatch.setattr(A, "ACCOUNTS", True)
    monkeypatch.setattr(A, "TRUST_PROXY", False)
    A._fails.clear()
    A.ex("DELETE FROM accounts")
    for n in (name, "other"):
        A.ex("INSERT INTO accounts(username,email,pw,verified,created) VALUES(?,?,?,1,?)",
             (n, f"{n}@example.com", A.KO.hash_password("correct horse battery"), time.time()))
    A.app.testing = True
    return A


def _login(A, user, pw, ip):
    return A.app.test_client().post("/login", data={"user": user, "password": pw}, environ_base={"REMOTE_ADDR": ip})


def test_konto_wird_ueber_viele_adressen_gesperrt(monkeypatch):
    A = _konto(monkeypatch)
    for i in range(A.ACCT_FAILS):  # jeder Versuch von einer anderen Adresse: die IP-Sperre (5) greift nie
        assert "Wrong user name" in _login(A, "victim", "falsch", f"10.1.0.{i + 1}").get_data(as_text=True)
    r = _login(A, "victim", "correct horse battery", "10.1.9.9")  # auch das richtige Passwort kommt nicht durch
    assert "Too many attempts" in r.get_data(as_text=True) and "Set-Cookie" not in r.headers
    assert "Set-Cookie" in _login(A, "other", "correct horse battery", "10.1.9.9").headers  # andere Konten bleiben frei


def test_konto_sperre_endet_und_erfolg_setzt_zurueck(monkeypatch):
    A = _konto(monkeypatch)
    for i in range(A.ACCT_FAILS - 1):
        _login(A, "victim", "falsch", f"10.2.0.{i + 1}")
    assert "Set-Cookie" in _login(A, "victim", "correct horse battery", "10.2.9.9").headers  # unter der Grenze: Erfolg setzt zurueck
    assert "u:victim" not in A._fails
    for i in range(A.ACCT_FAILS):
        _login(A, "victim", "falsch", f"10.3.0.{i + 1}")
    A._fails["u:victim"][2] = time.time() - 1  # Sperre abgelaufen
    assert "Set-Cookie" in _login(A, "victim", "correct horse battery", "10.3.9.9").headers


def test_konto_sperre_speicher_begrenzt(monkeypatch):
    A = _konto(monkeypatch)
    monkeypatch.setattr(A, "LOCK_MAX_KEYS", 20)
    now = time.time()
    for i in range(200):
        A._acct_fail(f"erfunden{i}", now)
    assert len(A._fails) <= 21  # erfundene Namen fuellen den Speicher nicht endlos


def test_einzelpasswort_hat_globale_kontosperre(monkeypatch):
    import app as A
    monkeypatch.setattr(A, "CLOUD", False)
    monkeypatch.setattr(A, "ACCOUNTS", False)
    monkeypatch.setattr(A, "TOKEN", "richtiges-passwort-123")
    monkeypatch.setattr(A.time, "sleep", lambda s: None)
    A._fails.clear()
    A.app.testing = True
    for i in range(A.ACCT_FAILS):
        A.app.test_client().post("/login", data={"password": "x"}, environ_base={"REMOTE_ADDR": f"10.4.0.{i + 1}"})
    r = A.app.test_client().post("/login", data={"password": "richtiges-passwort-123"}, environ_base={"REMOTE_ADDR": "10.4.9.9"})
    assert r.status_code == 429


# ------------------------------------------------------------------ I-2: Proxy-Vertrauen ueber die Adresse statt gemeinsamen Schluessel
def test_cloud_instanz_traut_nur_der_adresse_des_proxy(monkeypatch):
    import app as A
    monkeypatch.setattr(A, "TRUST_PROXY", True)
    monkeypatch.setattr(A, "CLOUD", True)
    monkeypatch.delenv("PCL_PROXY_KEY", raising=False)
    monkeypatch.setenv("PCL_PROXY_HOST", "hyperstead-caddy")
    monkeypatch.setattr(A, "_proxy_addrs", lambda host: frozenset({"172.20.0.2"}) if host == "hyperstead-caddy" else frozenset())
    h = {"X-Forwarded-For": "203.0.113.7", "X-Forwarded-Proto": "https"}
    with A.app.test_request_context("/", headers=h, environ_base={"REMOTE_ADDR": "172.20.0.2"}):
        assert A.client_ip() == "203.0.113.7" and A.is_https()  # echter Caddy
    with A.app.test_request_context("/", headers=h, environ_base={"REMOTE_ADDR": "172.20.0.1"}):
        assert A.client_ip() == "172.20.0.1" and not A.is_https()  # Host-Gateway/direkter Zugriff
    with A.app.test_request_context("/", headers=h, environ_base={"REMOTE_ADDR": "172.20.0.3"}):
        assert A.client_ip() == "172.20.0.3"  # irgendein anderer Container
    monkeypatch.delenv("PCL_PROXY_HOST")
    with A.app.test_request_context("/", headers=h, environ_base={"REMOTE_ADDR": "172.20.0.2"}):
        assert A.client_ip() == "172.20.0.2"  # ohne Proxy-Namen im Cloud-Modus: fail-closed


def test_proxy_adressen_werden_zwischengespeichert_und_fehler_vertrauen_nie(monkeypatch):
    import socket
    import app as A
    calls = []

    def fake(host, port, *a, **k):
        calls.append(host)
        if host == "weg":
            raise socket.gaierror("kein DNS")
        return [(2, 1, 6, "", ("172.20.0.2", 0))]
    monkeypatch.setattr(socket, "getaddrinfo", fake)
    A._proxy_ips.update(t=0, v=frozenset(), h="")
    assert A._proxy_addrs("caddy") == {"172.20.0.2"} and A._proxy_addrs("caddy") == {"172.20.0.2"} and calls == ["caddy"]
    assert A._proxy_addrs("weg") == frozenset()


@pytest.fixture
def V(monkeypatch):
    monkeypatch.setenv("PCL_SECRET_KEY", MASTER)
    monkeypatch.delenv("PCL_PROXY_KEY", raising=False)
    monkeypatch.delenv("PCL_PROXY_CONTAINER", raising=False)
    sys.modules.pop("verwalter", None)
    v = importlib.import_module("verwalter")
    v.app.testing = True
    return v


def _env(spec):
    return dict(e.split("=", 1) for e in spec["Env"])


def test_instanz_env_ohne_mailzugang_und_ohne_proxy_schluessel(V):
    e = _env(V.build_spec("c1", "trial", {"PCL_MAIL_HOST": "smtp.example.com", "PCL_MAIL_USER": "u", "PCL_MAIL_PASSWORD": "pw", "PCL_MAIL_FROM": "f@x",
                                          "PCL_MAIL_PORT": "587", "PCL_MAIL_OAUTH_CLIENT_ID": "i", "PCL_MAIL_OAUTH_CLIENT_SECRET": "s",
                                          "PCL_MAIL_OAUTH_REFRESH": "r", "PCL_PROXY_KEY": "k" * 20, "PCL_TZ": "Europe/Berlin"}))
    assert not [k for k in e if k.startswith("PCL_MAIL")] and "PCL_PROXY_KEY" not in e
    assert e["PCL_TZ"] == "Europe/Berlin" and e["PCL_PROXY_HOST"] == "hyperstead-caddy" and e["TRUST_PROXY"] == "1"


def test_proxy_host_kommt_aus_dem_betreiber_nicht_aus_portal_eingaben(V, monkeypatch):
    e = _env(V.build_spec("c1", "trial", {"PCL_PROXY_HOST": "evil.example"}))
    assert e["PCL_PROXY_HOST"] == "hyperstead-caddy"
    monkeypatch.setenv("PCL_PROXY_CONTAINER", "mein-caddy")
    assert _env(V.build_spec("c1", "trial", {}))["PCL_PROXY_HOST"] == "mein-caddy"


def test_trust_cf_wird_nur_durchgereicht_wenn_gesetzt(V):
    assert "PCL_TRUST_CF" not in _env(V.build_spec("c1", "trial", {}))
    assert _env(V.build_spec("c1", "trial", {"PCL_TRUST_CF": "1"}))["PCL_TRUST_CF"] == "1"


def test_refresh_nimmt_alte_geheimnisse_nicht_mit(V, monkeypatch):
    """refresh_image/change_plan lesen die Umgebung des alten Containers und filtern mit PASS_ENV: alte Instanzen verlieren Mailzugang und Schluessel."""
    old = {"Config": {"Env": ["PCL_MAIL_PASSWORD=pw", "PCL_PROXY_KEY=" + "k" * 20, "PCL_TZ=Europe/Berlin", "PCL_OWNER_USER=anna"], "Labels": {}},
           "State": {"Status": "running"}}
    made = {}
    monkeypatch.setattr(V.D, "inspect", lambda n: old)
    for fn in ("stop", "remove", "start"):
        monkeypatch.setattr(V.D, fn, lambda *a, **k: None)
    monkeypatch.setattr(V.D, "create", lambda n, spec: made.update(spec=spec))
    monkeypatch.setattr(V.netz, "prepare", lambda l: None)
    monkeypatch.setattr(V, "_peers_after_start", lambda l: None)
    monkeypatch.setattr(V, "status", lambda l: {})
    V.refresh_image("c1")
    e = _env(made["spec"])
    assert "PCL_MAIL_PASSWORD" not in e and "PCL_PROXY_KEY" not in e and e["PCL_OWNER_USER"] == "anna"


# ------------------------------------------------------------------ I-2: Mailweg ueber das Portal
@pytest.fixture
def PO(tmp_path, monkeypatch):
    monkeypatch.setenv("PORTAL_DB", str(tmp_path / "p.db"))
    monkeypatch.setenv("PCL_SECRET_KEY", "k" * 40)
    monkeypatch.setenv("VERWALTER", "0")
    monkeypatch.delenv("PCL_TRUST_CF", raising=False)
    sys.modules.pop("portal", None)
    p = importlib.import_module("portal")
    p.init_db()
    p.put("setup_done", "1")
    p.put("base_url", "https://hs.example.com")
    p.app.testing = True
    c = p.app.test_client()
    tok = re.search(r'name="_csrf" value="([0-9a-f]+)"', c.get("/register").get_data(as_text=True)).group(1)
    c.post("/register", data={"_csrf": tok, "user": "anna", "email": "anna@example.com", "password": "correct horse battery"})
    p.sent = []
    monkeypatch.setattr(p, "cfg_send", lambda: {"host": "smtp.example.com", "port": 587, "user": "u", "password": "pw", "from": "hs@example.com"})
    monkeypatch.setattr(p.PM, "send", lambda cfg, to, subject, text: p.sent.append((to, subject, text)))
    p.cid = p.q1("SELECT id FROM customers WHERE username='anna'")["id"]
    p.label = f"c{p.cid}"
    p.auth = {"Authorization": "Bearer " + p.IN.mail_token(p.IN.instance_key(p.label))}
    return p


def _post(P, body, label=None, headers=None):
    return P.app.test_client().post(f"/api/instance-mail/{label or P.label}", json=body, headers=headers if headers is not None else P.auth)


GOOD = {"to": "anna@example.com", "subject": "Hello", "text": "Body"}


def test_instanz_env_des_portals_hat_weder_mail_noch_schluessel(PO, monkeypatch):
    monkeypatch.setenv("PCL_PROXY_KEY", "k" * 20)
    cu = PO.q1("SELECT * FROM customers WHERE id=?", (PO.cid,))
    env = PO.instance_env(cu)
    assert not [k for k in env if k.startswith("PCL_MAIL")] and "PCL_PROXY_KEY" not in env
    assert env["PCL_OWNER_EMAIL"] == "anna@example.com"


def test_portal_mail_endpunkt_sendet_an_den_eigenen_besitzer(PO):
    r = _post(PO, GOOD)
    assert r.status_code == 200 and PO.sent == [("anna@example.com", "Hello", "Body")]


def test_portal_mail_endpunkt_schmal(PO):
    assert _post(PO, GOOD, headers={}).status_code == 401
    assert _post(PO, GOOD, headers={"Authorization": "Bearer " + PO.IN.design_token(PO.IN.instance_key(PO.label))}).status_code == 401  # Design-Token zaehlt nicht
    assert _post(PO, GOOD, label="c999").status_code == 401  # fremdes Label: Token passt nicht
    assert _post(PO, GOOD, label="evil").status_code == 404
    assert _post(PO, dict(GOOD, to="victim@example.com")).status_code == 403  # nie an Dritte
    assert _post(PO, dict(GOOD, subject="a\nBcc: x@y")).status_code == 400  # Kopfzeilen-Einschleusung
    assert _post(PO, dict(GOOD, text="x" * 4001)).status_code == 400
    assert _post(PO, dict(GOOD, subject="")).status_code == 400
    assert PO.sent == []


def test_portal_mail_endpunkt_tageslimit_und_fehler(PO, monkeypatch):
    for _ in range(30):
        assert _post(PO, GOOD).status_code == 200
    assert _post(PO, GOOD).status_code == 429
    PO._inst_mail_limit.h.clear()

    def boom(cfg, to, subject, text):
        raise PO.PM.MailError("kaputt")
    monkeypatch.setattr(PO.PM, "send", boom)
    r = _post(PO, GOOD)
    assert r.status_code == 502 and "kaputt" not in r.get_data(as_text=True)  # keine Innereien nach aussen
    monkeypatch.setattr(PO, "cfg_send", lambda: None)
    assert _post(PO, GOOD).status_code == 404


def test_instanz_sendet_mail_ueber_das_portal(monkeypatch):
    import konten as KO
    import instances as IN
    import requests
    for k in ("PCL_MAIL_HOST", "PCL_MAIL_PASSWORD"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("PCL_CLOUD", "1")
    monkeypatch.setenv("PCL_PORTAL_URL", "http://hyperstead-portal:8787")
    monkeypatch.setenv("PCL_LABEL", "c7")
    monkeypatch.setenv("PCL_SECRET_KEY", "i" * 40)
    assert KO.mail_cfg() is None and KO.mail_available()
    seen = {}

    class R:
        status_code = 200
    monkeypatch.setattr(requests, "post", lambda url, json=None, timeout=0, headers=None: seen.update(url=url, json=json, headers=headers) or R())
    KO.send_mail("anna@example.com", "Hi", "Text")
    assert seen["url"] == "http://hyperstead-portal:8787/api/instance-mail/c7" and seen["json"]["to"] == "anna@example.com"
    assert seen["headers"]["Authorization"] == "Bearer " + IN.mail_token("i" * 40)
    R.status_code = 403
    with pytest.raises(KO.AccountError):
        KO.send_mail("x@y.z", "Hi", "Text")
    monkeypatch.setattr(requests, "post", lambda *a, **k: (_ for _ in ()).throw(requests.ConnectionError("down")))
    with pytest.raises(KO.AccountError):
        KO.send_mail("x@y.z", "Hi", "Text")


def test_ohne_portal_oder_lokal_kein_mailweg(monkeypatch):
    import konten as KO
    monkeypatch.delenv("PCL_MAIL_HOST", raising=False)
    monkeypatch.setenv("PCL_PORTAL_URL", "http://hyperstead-portal:8787")
    monkeypatch.setenv("PCL_LABEL", "c7")
    monkeypatch.setenv("PCL_SECRET_KEY", "i" * 40)
    monkeypatch.setenv("PCL_CLOUD", "0")
    assert not KO.mail_available()  # lokal ohne Mailkonto: wie bisher keine Mail
    with pytest.raises(KO.AccountError):
        KO.send_mail("x@y.z", "Hi", "Text")
    monkeypatch.setenv("PCL_CLOUD", "1")
    monkeypatch.setenv("PCL_MAIL_HOST", "smtp.example.com")
    assert KO.relay_cfg() is None  # eigenes Mailkonto vorhanden (lokal/Betreiber): kein Umweg


# ------------------------------------------------------------------ N-1: kein Proxy-Schluessel zu Instanzen
def _reverse_proxies(text):
    """Liefert (Ziel, Blockinhalt) je reverse_proxy-Direktive (Klammern werden gezaehlt)."""
    out = []
    for m in re.finditer(r"^[ \t]*reverse_proxy\s+(\S+)", text, re.M):
        body, rest = "", text[m.end():]
        nl = rest.find("\n")
        first = rest[:nl] if nl >= 0 else rest
        if "{" in first and not first.strip().startswith("#"):
            depth, i = 1, rest.index("{") + 1
            while depth and i < len(rest):
                depth += {"{": 1, "}": -1}.get(rest[i], 0)
                i += 1
            body = rest[:i]
        out.append((m.group(1), body))
    return out


def _caddyfiles():
    files = sorted((ROOT / "deploy" / "cloud").glob("Caddyfile*"))
    assert files, "keine Caddyfiles gefunden"
    return files


def test_caddyfiles_schicken_instanzen_keinen_proxy_schluessel():
    gefunden = 0
    for f in _caddyfiles():
        for ziel, body in _reverse_proxies(f.read_text(encoding="utf-8")):
            if ziel.startswith("hyperstead-portal"):
                continue  # nur das Portal selbst glaubt dem Schluessel (portal.py)
            gefunden += 1
            assert "X-PCL-Proxy" not in body and "PCL_PROXY_KEY" not in body, f"{f.name}: Instanz-Block {ziel} schickt den Proxy-Schluessel"
    assert gefunden >= 2  # portal- und simple-Datei haben Instanz-Bloecke


def test_caddyfiles_instanzbloecke_entfernen_cf_kopf():
    for f in _caddyfiles():
        for ziel, body in _reverse_proxies(f.read_text(encoding="utf-8")):
            assert "header_up -CF-Connecting-IP" in body, f"{f.name}: {ziel} entfernt CF-Connecting-IP nicht"


def test_caddyfiles_schluessel_nur_zum_portal():
    """Der Schluessel darf in keiner Datei ausserhalb eines Portal-Blocks stehen (auch nicht in Snippets)."""
    for f in _caddyfiles():
        text = f.read_text(encoding="utf-8")
        code = "\n".join(l for l in text.splitlines() if not l.strip().startswith("#"))
        mit = sum(1 for l in code.splitlines() if re.search(r"X-PCL-Proxy|PCL_PROXY_KEY", l))
        portal = sum(1 for ziel, body in _reverse_proxies(text) if ziel.startswith("hyperstead-portal") and "X-PCL-Proxy" in body)
        assert mit == portal, f"{f.name}: Schluessel ausserhalb des Portal-Blocks"
