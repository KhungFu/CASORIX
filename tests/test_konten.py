"""Cloud-Version: Konten (Benutzername + Passwort), Registrierung mit Schutz, E-Mail-Bestaetigung, 30 Tage Test (Wunsch ABI 2026-11-12)."""
import re
import time

import pytest

import app as A
import konten as KO

GOOD = {"user": "kunde1", "email": "kunde@example.com", "password": "Sehr-sicheres-Passwort-1"}


@pytest.fixture
def acc(client, monkeypatch):
    monkeypatch.setattr(A, "ACCOUNTS", True)
    monkeypatch.setattr(A, "CLOUD", True)
    for n in ("PCL_MAIL_HOST", "PCL_SIGNUP_CODE", "PCL_PLAN"):
        monkeypatch.delenv(n, raising=False)
    A.ex("DELETE FROM accounts")
    for L in (A._reg_limit, A._login_limit, A._resend_limit):
        L.h.clear()
    A._fails.clear()
    yield client
    A.ex("DELETE FROM accounts")


def test_passwortregeln():
    for bad in ("kurz", "passwort123", "aaaaaaaaaaaa", "kunde1kunde1"[:9]):
        with pytest.raises(KO.AccountError):
            KO.check_password(bad, "kunde1")
    with pytest.raises(KO.AccountError):
        KO.check_password("kunde1.example", "x", "kunde1.example")
    assert KO.check_password("Sehr-sicheres-Passwort-1", "kunde1")
    h = KO.hash_password("geheimgeheim")
    assert "geheimgeheim" not in h and KO.verify_password("geheimgeheim", h) and not KO.verify_password("falsch", h)


def test_ohne_anmeldung_gesperrt(acc):
    assert acc.get("/api/projects").status_code == 401
    assert acc.get("/").status_code == 302
    assert acc.get("/register").status_code == 200


def test_registrieren_ohne_mail_und_zweite_gesperrt(acc):
    r = acc.post("/register", data=GOOD)
    assert r.status_code == 302 and acc.get("/api/projects").status_code == 200
    row = A.q1("SELECT * FROM accounts")
    assert row["pw"].startswith("scrypt$") and GOOD["password"] not in row["pw"] and row["verified"] == 1
    st = acc.get("/api/account").json
    assert st["trial_days"] == 30 and st["trial_days_left"] == 30 and not st["locked"]
    fresh = A.app.test_client()
    assert fresh.post("/register", data=dict(GOOD, user="zweiter", email="b@example.com")).status_code == 403
    assert "kunde1" not in str([dict(x) for x in A.q("SELECT * FROM audit")])  # Audit ohne Namen


def test_registrierung_schutz(acc):
    assert acc.post("/register", data=dict(GOOD, password="kurz")).status_code == 400
    assert acc.post("/register", data=dict(GOOD, email="keine-mail")).status_code == 400
    assert acc.post("/register", data=dict(GOOD, website="http://spam")).status_code == 400  # Honigtopf
    assert A.q1("SELECT * FROM accounts") is None
    # ohne Mailbestaetigung nur 3 Versuche je IP und Tag, auch erfolglose zaehlen
    assert acc.post("/register", data=dict(GOOD)).status_code == 429
    assert A.q1("SELECT * FROM accounts") is None


def test_limit_mit_mail_ist_groesser(acc, monkeypatch):
    monkeypatch.setenv("PCL_MAIL_HOST", "mail.example.com")
    for _ in range(5):
        assert acc.post("/register", data=dict(GOOD, password="kurz")).status_code == 400
    assert acc.post("/register", data=dict(GOOD, password="kurz")).status_code == 429


def test_einladungscode(acc, monkeypatch):
    monkeypatch.setenv("PCL_SIGNUP_CODE", "geheim-code")
    assert acc.post("/register", data=dict(GOOD, code="falsch")).status_code == 400
    assert acc.post("/register", data=dict(GOOD, code="geheim-code")).status_code == 302


def test_anmelden_und_sperre(acc):
    acc.post("/register", data=GOOD)
    other = A.app.test_client()
    assert other.post("/login", data={"user": "kunde1", "password": "falsch"}).status_code == 401
    assert other.post("/login", data={"user": "KUNDE@example.com", "password": GOOD["password"]}).status_code == 302
    assert other.get("/api/projects").status_code == 200
    bad = A.app.test_client()
    for _ in range(5):
        bad.post("/login", data={"user": "kunde1", "password": "falsch"})
    r = bad.post("/login", data={"user": "kunde1", "password": GOOD["password"]})
    assert r.status_code == 401 and b"Too many attempts" in r.data  # Sperre gilt auch fuer das richtige Passwort


def test_test_zeit_abgelaufen_sperrt_daten_bleiben(acc, monkeypatch):
    acc.post("/register", data=GOOD)
    A.ex("UPDATE accounts SET created=?", (time.time() - 31 * 86400,))
    assert acc.get("/api/projects").status_code == 402
    st = acc.get("/api/account").json
    assert st["locked"] and st["trial_days_left"] == 0
    assert acc.get("/api/info").status_code == 200
    monkeypatch.setenv("PCL_PLAN", "active")
    assert acc.get("/api/projects").status_code == 200


def test_passwort_aendern_beendet_alte_sitzung(acc):
    acc.post("/register", data=GOOD)
    old = A.app.test_client()
    old.post("/login", data={"user": "kunde1", "password": GOOD["password"]})
    assert acc.post("/api/account/password", json={"current": "falsch", "new": "Ein-ganz-neues-Passwort"}).status_code == 400
    assert acc.post("/api/account/password", json={"current": GOOD["password"], "new": "kurz"}).status_code == 400
    assert acc.post("/api/account/password", json={"current": GOOD["password"], "new": "Ein-ganz-neues-Passwort"}).status_code == 200
    assert acc.get("/api/projects").status_code == 200  # diese Sitzung bekommt ein neues Cookie
    assert old.get("/api/projects").status_code == 401


def test_mailbestaetigung(acc, monkeypatch):
    sent = []
    monkeypatch.setenv("PCL_MAIL_HOST", "mail.example.com")
    monkeypatch.setattr(KO, "send_mail", lambda to, subj, text: sent.append((to, text)))
    r = acc.post("/register", data=GOOD)
    assert r.status_code == 200 and b"confirmation link" in r.data and acc.get("/api/projects").status_code == 401
    link = re.search(r"/verify\?t=([\w-]+)", sent[0][1]).group(1)
    assert link not in A.q1("SELECT vtoken FROM accounts")["vtoken"]  # nur der Hash steht in der Datenbank
    bad = A.app.test_client().post("/login", data={"user": "kunde1", "password": GOOD["password"]})
    assert bad.status_code == 403 and b"confirm your e-mail" in bad.data
    assert acc.get("/verify?t=falsch").status_code == 400
    assert acc.get("/verify?t=" + link).status_code == 200
    assert acc.get("/verify?t=" + link).status_code == 400  # nur einmal
    assert acc.post("/login", data={"user": "kunde1", "password": GOOD["password"]}).status_code == 302
    assert acc.get("/api/projects").status_code == 200


def test_mail_fehler_loescht_konto(acc, monkeypatch):
    monkeypatch.setenv("PCL_MAIL_HOST", "mail.example.com")

    def boom(*a):
        raise OSError("down")
    monkeypatch.setattr(KO, "send_mail", boom)
    assert acc.post("/register", data=GOOD).status_code == 400
    assert A.q1("SELECT * FROM accounts") is None


def test_alter_link_laeuft_ab(acc, monkeypatch):
    sent = []
    monkeypatch.setenv("PCL_MAIL_HOST", "mail.example.com")
    monkeypatch.setattr(KO, "send_mail", lambda to, subj, text: sent.append(text))
    acc.post("/register", data=GOOD)
    A.ex("UPDATE accounts SET vexp=?", (time.time() - 5,))
    link = re.search(r"t=([\w-]+)", sent[0]).group(1)
    assert acc.get("/verify?t=" + link).status_code == 400


def test_lokal_unveraendert(client, monkeypatch):
    monkeypatch.setattr(A, "ACCOUNTS", False)
    assert client.get("/register").status_code == 302
    assert client.get("/api/info").json["accounts"] is False


# ---------- Firmenlimit je Abo (Schritt 3) ----------
def test_firmenlimit_je_stufe(client, monkeypatch):
    monkeypatch.setattr(A, "CLOUD", True)
    for key, limit in (("", 1), ("starter", 1), ("business", 5), ("pro", 0)):
        monkeypatch.setenv("PCL_PLAN_KEY", key)
        A.ex("DELETE FROM projects")
        assert A.firm_limit() == limit
        n = 0
        while n < 7:
            r = client.post("/api/projects", json={"name": f"F{n}"})
            if r.status_code != 200:
                break
            n += 1
        assert n == (limit or 7)
        if limit:
            assert r.status_code == 403 and "Upgrade" in r.get_data(as_text=True)


def test_firmenlimit_auch_bei_vorlage(client, monkeypatch):
    monkeypatch.setattr(A, "CLOUD", True)
    monkeypatch.setenv("PCL_PLAN_KEY", "starter")
    A.ex("DELETE FROM projects")
    tpl = next(iter(A.company_templates.TEMPLATES))
    assert client.post("/api/projects/from_template", json={"template": tpl, "ai_later": True}).status_code == 200
    assert client.post("/api/projects/from_template", json={"template": tpl, "ai_later": True}).status_code == 403


def test_lokale_version_ohne_limit(client, monkeypatch):
    monkeypatch.setattr(A, "CLOUD", False)
    monkeypatch.setenv("PCL_PLAN_KEY", "starter")
    assert A.firm_limit() == 0


def test_unbekannte_stufe_wie_test(monkeypatch):
    monkeypatch.setattr(A, "CLOUD", True)
    monkeypatch.setenv("PCL_PLAN_KEY", "gold")
    assert A.plan_key() == "trial" and A.firm_limit() == 1


def test_send_mail_per_google_anmeldung(monkeypatch):
    import smtplib
    import google_oauth as GO
    import konten as KO
    for k, v in (("PCL_MAIL_HOST", "smtp.gmail.com"), ("PCL_MAIL_USER", "me@gmail.com"), ("PCL_MAIL_OAUTH_CLIENT_ID", "cid"),
                 ("PCL_MAIL_OAUTH_CLIENT_SECRET", "cs"), ("PCL_MAIL_OAUTH_REFRESH", "rt")):
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(GO, "access_token", lambda a, b, c: "AT")
    got = {}

    class S:
        def __init__(self, *a, **k): pass
        def starttls(self): pass
        def auth(self, mech, obj, initial_response_ok=True): got["a"] = (mech, obj())
        def send_message(self, m): got["sent"] = m["To"]
        def quit(self): pass
    monkeypatch.setattr(smtplib, "SMTP", S)
    KO.send_mail("x@y.de", "s", "t")
    assert got["a"] == ("XOAUTH2", "user=me@gmail.com\x01auth=Bearer AT\x01\x01") and got["sent"] == "x@y.de"
