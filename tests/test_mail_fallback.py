"""Mailtest im Einrichtungsassistenten: Schwesterport, klare Meldung, getippte Werte bleiben nach einem Fehler."""
import smtplib

import pytest

import portal_mail as PM


class Fake:
    log = []
    plan = {}

    def __init__(self, host, port, timeout=0):
        Fake.log.append((type(self).__name__, port))
        if Fake.plan.get((type(self).__name__, port)) == "disconnect":
            raise smtplib.SMTPServerDisconnected("Connection unexpectedly closed")

    def starttls(self): pass
    def login(self, u, p): pass
    def send_message(self, m): pass
    def quit(self): pass


class FakeSSL(Fake):
    pass


@pytest.fixture(autouse=True)
def fakes(monkeypatch):
    Fake.log, Fake.plan = [], {}
    monkeypatch.setattr(smtplib, "SMTP", Fake)
    monkeypatch.setattr(smtplib, "SMTP_SSL", FakeSSL)


def test_schwesterport_wird_probiert_und_gemerkt():
    Fake.plan = {("Fake", 587): "disconnect"}
    cfg = {"host": "mail.example.com", "port": 587, "user": "u", "password": "p"}
    s = PM.smtp_open(cfg)
    assert s and cfg["port"] == 465 and Fake.log == [("Fake", 587), ("FakeSSL", 465)]


def test_beide_ports_tot_gibt_klare_meldung():
    Fake.plan = {("Fake", 587): "disconnect", ("FakeSSL", 465): "disconnect"}
    with pytest.raises(PM.MailError) as e:
        PM.smtp_open({"host": "mail.example.com", "port": 587, "user": "u", "password": "p"})
    assert "closed the connection right away" in str(e.value) and "blocks outgoing mail ports" in str(e.value)


def test_anderer_port_bleibt_ohne_ausweichen():
    Fake.plan = {("Fake", 25): "disconnect"}
    with pytest.raises(PM.MailError):
        PM.smtp_open({"host": "mail.example.com", "port": 25})
    assert Fake.log == [("Fake", 25)]


def test_assistent_behaelt_getippte_werte_nach_fehler(tmp_path, monkeypatch):
    import importlib, re, sys
    monkeypatch.setenv("PORTAL_DB", str(tmp_path / "p.db"))
    monkeypatch.setenv("PCL_SECRET_KEY", "k" * 40)
    monkeypatch.setenv("VERWALTER", "0")
    sys.modules.pop("portal", None)
    p = importlib.import_module("portal")
    p.init_db()
    p.app.testing = True
    p.put("setup_done", "")
    p.ex("INSERT INTO operator(username,email,pw,created) VALUES('abi','a@example.com','x',0)")
    p.put("base_url", "https://x.example.com")
    monkeypatch.setattr(p, "op_from_cookie", lambda: True)
    Fake.plan = {("Fake", 587): "disconnect", ("FakeSSL", 465): "disconnect"}
    c = p.app.test_client()
    t = re.search(r'name="_csrf" value="([0-9a-f]+)"', c.get("/setup").get_data(as_text=True)).group(1)
    r = c.post("/setup", data={"_csrf": t, "step": "send", "host": "smtp.gmail.com", "port": "587", "user": "me@gmail.com", "password": "pw", "to": "a@example.com"})
    h = r.get_data(as_text=True)
    assert "closed the connection right away" in h
    assert 'value="smtp.gmail.com"' in h and 'value="me@gmail.com"' in h


def test_login_aufgelegt_gibt_passworthinweis(monkeypatch):
    class Hangup(Fake):
        def login(self, u, p):
            raise smtplib.SMTPServerDisconnected("Connection unexpectedly closed")
    monkeypatch.setattr(smtplib, "SMTP", Hangup)
    with pytest.raises(PM.MailError) as e:
        PM.smtp_open({"host": "smtp.gmail.com", "port": 587, "user": "u", "password": "normal"})
    assert "app password" in str(e.value) and "login" in str(e.value)


def test_assistent_verlangt_passwort(tmp_path, monkeypatch):
    import importlib, re, sys
    monkeypatch.setenv("PORTAL_DB", str(tmp_path / "p.db"))
    monkeypatch.setenv("PCL_SECRET_KEY", "k" * 40)
    monkeypatch.setenv("VERWALTER", "0")
    sys.modules.pop("portal", None)
    p = importlib.import_module("portal")
    p.init_db()
    p.app.testing = True
    p.ex("INSERT INTO operator(username,email,pw,created) VALUES('abi','a@example.com','x',0)")
    p.put("base_url", "https://x.example.com")
    monkeypatch.setattr(p, "op_from_cookie", lambda: True)
    c = p.app.test_client()
    t = re.search(r'name="_csrf" value="([0-9a-f]+)"', c.get("/setup").get_data(as_text=True)).group(1)
    h = c.post("/setup", data={"_csrf": t, "step": "send", "host": "smtp.gmail.com", "port": "587", "user": "me@gmail.com", "password": "", "to": "a@example.com"}).get_data(as_text=True)
    assert "Please enter the password" in h and Fake.log == []


def test_oserror_bekommt_klare_meldung():
    msg = PM._why(OSError(101, "Network is unreachable"))
    assert "could not be reached" in msg and "Network is unreachable" in msg and "doctor.sh" in msg
