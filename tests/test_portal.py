"""Portal-Einrichtungsassistent (Schritt 1): Betreiber-Konto, Adresse, Mail senden/empfangen. Mailserver sind Fakes."""
import importlib
import os
import re
import sys

import pytest

import portal_mail as PM


@pytest.fixture
def P(tmp_path, monkeypatch):
    monkeypatch.setenv("PORTAL_DB", str(tmp_path / "portal.db"))
    monkeypatch.setenv("PCL_SECRET_KEY", "k" * 40)
    monkeypatch.setenv("PCL_SETUP_CODE", "")
    sys.modules.pop("portal", None)
    p = importlib.import_module("portal")
    p.init_db()
    p.start_setup_token()
    p.app.testing = True
    p._setup_limit.h.clear()
    return p


def csrf(c):
    return None


def tokens(P, c, path="/setup"):
    r = c.get(path)
    m = re.search(r'name="_csrf" value="([0-9a-f]+)"', r.get_data(as_text=True))
    return m.group(1) if m else ""


class FakeSMTP:
    sent = []
    fail = None

    def __init__(self, host, port, timeout=0):
        if FakeSMTP.fail:
            raise FakeSMTP.fail

    def starttls(self): pass
    def login(self, u, p):
        if p == "bad":
            import smtplib
            raise smtplib.SMTPAuthenticationError(535, b"no")
    def send_message(self, m): FakeSMTP.sent.append(m)
    def quit(self): pass


class FakeIMAP:
    subjects = []

    def __init__(self, host, port, timeout=0): pass
    def login(self, u, p): return "OK", []
    def select(self, box, readonly=True): return "OK", [str(len(FakeIMAP.subjects)).encode()]
    def search(self, _c, _k, q):
        hit = [i for i, s in enumerate(FakeIMAP.subjects) if q.strip('"') in s]
        return "OK", [b" ".join(str(i + 1).encode() for i in hit)]
    def logout(self): pass


@pytest.fixture(autouse=True)
def fakes(monkeypatch):
    FakeSMTP.sent, FakeSMTP.fail, FakeIMAP.subjects = [], None, []
    monkeypatch.setattr(PM.smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(PM.imaplib, "IMAP4_SSL", FakeIMAP)


def make_operator(P, c):
    P._setup_limit.h.clear()
    t = tokens(P, c)
    r = c.post("/setup", data={"_csrf": t, "step": "operator", "code": P.SETUP_TOKEN["v"], "user": "boss", "email": "boss@example.com",
                               "password": "correct horse battery"})
    assert r.status_code == 302
    return r


def test_start_leitet_zum_assistenten(P):
    c = P.app.test_client()
    assert c.get("/").headers["Location"].endswith("/setup")


def test_betreiber_braucht_einrichtungscode(P):
    c = P.app.test_client()
    t = tokens(P, c)
    r = c.post("/setup", data={"_csrf": t, "step": "operator", "code": "falsch", "user": "boss", "email": "b@example.com", "password": "correct horse battery"})
    assert r.status_code == 403 and P.operator() is None


def test_ohne_csrf_verboten(P):
    c = P.app.test_client()
    assert c.post("/setup", data={"step": "operator"}).status_code == 403


def test_schwaches_passwort_abgelehnt(P):
    c = P.app.test_client()
    t = tokens(P, c)
    r = c.post("/setup", data={"_csrf": t, "step": "operator", "code": P.SETUP_TOKEN["v"], "user": "boss", "email": "b@example.com", "password": "kurz"})
    assert r.status_code == 400 and P.operator() is None


def test_ganzer_ablauf(P):
    c = P.app.test_client()
    make_operator(P, c)
    assert P.SETUP_TOKEN["v"] == ""  # Code ist verbraucht
    t = tokens(P, c)
    assert c.post("/setup", data={"_csrf": t, "step": "address", "base": "https://hs.example.com/"}).status_code == 302
    assert P.get("base_url") == "https://hs.example.com"
    r = c.post("/setup", data={"_csrf": t, "step": "send", "host": "smtp.example.com", "port": "587", "user": "me@example.com",
                               "password": "geheim", "from": "", "to": "boss@example.com"})
    assert r.status_code == 302 and len(FakeSMTP.sent) == 1
    code = P.get("test_code")
    assert code in FakeSMTP.sent[0]["Subject"]
    assert "geheim" not in P.get("mail_pass") and P.dec(P.get("mail_pass")) == "geheim"  # verschluesselt gespeichert
    # Empfang: Testmail ist noch nicht da
    r = c.post("/setup", data={"_csrf": t, "step": "recv", "host": "imap.example.com", "port": "993"})
    assert "not there yet" in r.get_data(as_text=True) and P.get("setup_done") != "1"
    FakeIMAP.subjects = [f"Hyperstead test {code}"]
    assert c.post("/setup", data={"_csrf": t, "step": "recv", "host": "imap.example.com", "port": "993"}).status_code == 302
    assert P.get("setup_done") == "1"
    assert c.get("/").status_code == 200
    assert "boss" in c.get("/admin").get_data(as_text=True)


def test_falsches_mailpasswort_klare_meldung(P):
    c = P.app.test_client()
    make_operator(P, c)
    t = tokens(P, c)
    c.post("/setup", data={"_csrf": t, "step": "address", "base": "https://hs.example.com"})
    r = c.post("/setup", data={"_csrf": t, "step": "send", "host": "smtp.example.com", "port": "587", "user": "me@example.com",
                               "password": "bad", "to": "boss@example.com"})
    assert r.status_code == 400 and "password is wrong" in r.get_data(as_text=True)
    assert P.get("send_ok") != "1"


def test_ungueltige_adresse(P):
    c = P.app.test_client()
    make_operator(P, c)
    t = tokens(P, c)
    for bad in ("javascript:alert(1)", "https://x.com/pfad", "ftp://x.com", "https://u:p@x.com"):
        assert c.post("/setup", data={"_csrf": t, "step": "address", "base": bad}).status_code == 400


def test_setup_ohne_sitzung_nach_betreiber(P):
    c = P.app.test_client()
    make_operator(P, c)
    c2 = P.app.test_client()
    assert c2.get("/setup").headers["Location"].endswith("/admin/login")
    assert c2.get("/admin").status_code == 302


def test_login_und_sperre(P):
    c = P.app.test_client()
    make_operator(P, c)
    c2 = P.app.test_client()
    t = tokens(P, c2, "/admin/login")
    assert c2.post("/admin/login", data={"_csrf": t, "user": "boss", "password": "falsch"}).status_code == 401
    assert c2.post("/admin/login", data={"_csrf": t, "user": "boss", "password": "correct horse battery"}).status_code == 302


def test_start_ohne_schluessel_bricht_ab(P, monkeypatch):
    monkeypatch.setenv("PCL_SECRET_KEY", "kurz")
    with pytest.raises(RuntimeError):
        P.secret()
