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
    monkeypatch.setenv("VERWALTER", "0")  # ohne Verwalter; eigene Tests schalten ihn mit Fake ein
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


# ---------- Schritt 2: Seite, Registrierung, Abos ----------
def fertig(P, c):
    """Betreiber + Adresse + Mail (Fake) + Empfang fertig."""
    make_operator(P, c)
    t = tokens(P, c)
    c.post("/setup", data={"_csrf": t, "step": "address", "base": "https://hs.example.com"})
    c.post("/setup", data={"_csrf": t, "step": "send", "host": "smtp.example.com", "port": "587", "user": "me@example.com", "password": "pw", "to": "boss@example.com"})
    FakeIMAP.subjects = [f"Hyperstead test {P.get('test_code')}"]
    c.post("/setup", data={"_csrf": t, "step": "recv", "host": "imap.example.com", "port": "993"})
    assert P.get("setup_done") == "1"


def kunde(P, mail=True, user="anna", plan="business"):
    P._reg_limit.h.clear()
    P._reg_made.h.clear()
    c = P.app.test_client()
    t = tokens(P, c, "/register")
    return c, c.post("/register", data={"_csrf": t, "user": user, "email": f"{user}@example.com", "password": "correct horse battery", "plan": plan})


def test_landing_zeigt_alle_stufen(P):
    c = P.app.test_client()
    fertig(P, c)
    h = P.app.test_client().get("/").get_data(as_text=True)
    for w in ("Trial", "Starter", "Business", "Pro", "5 companies", "Unlimited companies", "Printing", "30 days"):
        assert w in h
    assert "subdomain" not in h.lower()


def test_registrierung_mit_mailbestaetigung(P):
    fertig(P, P.app.test_client())
    FakeSMTP.sent.clear()
    c, r = kunde(P)
    assert r.status_code == 200 and "Check your e-mail" in r.get_data(as_text=True)
    link = re.search(r"/verify\?t=([\w-]+)", FakeSMTP.sent[-1].get_content()).group(1)
    assert c.get("/account").status_code == 302  # noch nicht angemeldet
    assert c.get("/verify?t=" + link).status_code == 200
    t = tokens(P, c, "/login")
    assert c.post("/login", data={"_csrf": t, "user": "anna", "password": "correct horse battery"}).status_code == 302
    h = c.get("/account").get_data(as_text=True)
    assert "30 of 30 days left" in h and "You asked for Business" in h


def test_registrierung_ohne_mailkonto_meldet_sofort_an(P):
    c0 = P.app.test_client()
    fertig(P, c0)
    for k in ("mail_host",):
        P.put(k, "")  # Mailkonto weg
    c, r = kunde(P, user="bert")
    assert r.status_code == 302 and c.get("/account").status_code == 200


def test_registrierung_schutz(P):
    fertig(P, P.app.test_client())
    c = P.app.test_client()
    assert c.post("/register", data={"user": "x"}).status_code == 403  # ohne CSRF
    t = tokens(P, c, "/register")
    r = c.post("/register", data={"_csrf": t, "user": "carl", "email": "c@example.com", "password": "correct horse battery", "website": "spam"})
    assert r.status_code == 400 and P.q1("SELECT id FROM customers") is None  # Honigtopf
    r = c.post("/register", data={"_csrf": t, "user": "carl", "email": "c@example.com", "password": "kurz"})
    assert r.status_code == 400


def test_doppelter_name_und_limit(P):
    fertig(P, P.app.test_client())
    kunde(P, user="dora")
    c, r = kunde(P, user="dora")
    assert r.status_code == 400 and "already registered" in r.get_data(as_text=True)
    P._reg_limit.h.clear()
    P._reg_made.h.clear()
    c = P.app.test_client()
    t = tokens(P, c, "/register")
    bodies = [c.post("/register", data={"_csrf": t, "user": f"user{i}", "email": f"u{i}@example.com", "password": "correct horse battery"}).get_data(as_text=True) for i in range(8)]
    assert any("Too many accounts" in b for b in bodies)


def test_aboWunsch_und_betreiber_schaltet_frei(P):
    op = P.app.test_client()
    fertig(P, op)
    c, _ = kunde(P, user="emil", plan="starter")
    cid = P.q1("SELECT id FROM customers WHERE username='emil'")["id"]
    ex = P.ex
    ex("UPDATE customers SET verified=1")
    t = tokens(P, c, "/login")
    c.post("/login", data={"_csrf": t, "user": "emil", "password": "correct horse battery"})
    t = tokens(P, c, "/account")
    c.post("/account/plan", data={"_csrf": t, "plan": "pro"})
    assert P.q1("SELECT wanted FROM customers WHERE id=?", (cid,))["wanted"] == "pro"
    c.post("/account/plan", data={"_csrf": t, "plan": "trial"})  # kostenlose/unbekannte Stufe wird ignoriert
    assert P.q1("SELECT wanted FROM customers WHERE id=?", (cid,))["wanted"] == "pro"
    # Kunde darf den Plan nicht selbst setzen und nicht die Admin-Route nutzen
    assert c.post("/admin/activate", data={"_csrf": t, "id": cid, "plan": "pro"}).status_code == 401
    assert P.q1("SELECT plan FROM customers WHERE id=?", (cid,))["plan"] == "trial"
    t = tokens(P, op, "/admin")
    assert "emil" in op.get("/admin").get_data(as_text=True)
    assert op.post("/admin/activate", data={"_csrf": t, "id": cid, "plan": "pro"}).status_code == 302
    assert P.q1("SELECT plan, wanted FROM customers WHERE id=?", (cid,)) ["plan"] == "pro"
    assert P.q1("SELECT wanted FROM customers WHERE id=?", (cid,))["wanted"] == ""


def test_firmenlimit_je_stufe():
    import plans as PL
    assert [PL.firm_limit(k) for k in ("trial", "starter", "business", "pro")] == [1, 1, 5, 0]
    assert PL.firm_limit("unbekannt") == 1


def test_passwort_vergessen(P):
    fertig(P, P.app.test_client())
    FakeSMTP.sent.clear()
    c, r = kunde(P)
    link = re.search(r"/verify\?t=([\w-]+)", FakeSMTP.sent[-1].get_content()).group(1)
    c.get("/verify?t=" + link)
    c.post("/login", data={"_csrf": tokens(P, c, "/login"), "user": "anna", "password": "correct horse battery"})
    assert c.get("/account").status_code == 200
    FakeSMTP.sent.clear()
    c2 = P.app.test_client()
    # unbekannte Adresse: gleiche Antwort, keine Mail
    r1 = c2.post("/forgot", data={"_csrf": tokens(P, c2, "/forgot"), "email": "nobody@example.com"})
    assert "If an account" in r1.get_data(as_text=True) and not FakeSMTP.sent
    r2 = c2.post("/forgot", data={"_csrf": tokens(P, c2, "/forgot"), "email": "anna@example.com"})
    assert r2.get_data(as_text=True) == r1.get_data(as_text=True) or "If an account" in r2.get_data(as_text=True)
    t = re.search(r"/reset\?t=([\w-]+)", FakeSMTP.sent[-1].get_content()).group(1)
    assert c2.get("/reset?t=bogus").status_code == 400
    assert "New password" in c2.get("/reset?t=" + t).get_data(as_text=True)
    assert c2.post("/reset", data={"_csrf": tokens(P, c2, "/reset?t=" + t), "t": t, "password": "short"}).status_code == 400
    ok = c2.post("/reset", data={"_csrf": tokens(P, c2, "/reset?t=" + t), "t": t, "password": "a brand new long password"})
    assert ok.status_code == 200 and "Password changed" in ok.get_data(as_text=True)
    assert c.get("/account").status_code == 302  # alte Sitzung beendet
    assert c2.get("/reset?t=" + t).status_code == 400  # Link nur einmal
    assert c2.post("/login", data={"_csrf": tokens(P, c2, "/login"), "user": "anna", "password": "a brand new long password"}).status_code == 302


def test_anmeldeseite_hat_passwort_vergessen_link(P):
    fertig(P, P.app.test_client())
    c = P.app.test_client()
    r = c.get("/login")
    assert r.status_code == 200
    seite = r.get_data(as_text=True)
    assert '<a href="/forgot">Forgot your password?</a>' in seite
    # der Link fuehrt zum bestehenden Formular
    ziel = c.get("/forgot")
    assert ziel.status_code == 200 and "Forgot your password?" in ziel.get_data(as_text=True)


def test_passwort_vergessen_abgelaufen_und_ohne_mail(P):
    fertig(P, P.app.test_client())
    c, r = kunde(P)
    P.ex("UPDATE customers SET verified=1, rtoken=?, rexp=? WHERE username='anna'", (P.KO.token_hash("abc"), 1))
    assert P.app.test_client().get("/reset?t=abc").status_code == 400
    P.put("mail_host", "")
    assert "not set up" in P.app.test_client().get("/forgot").get_data(as_text=True)


# ---------- Gmail per Google-Anmeldung ----------
def test_google_anmeldung_ablauf(P, monkeypatch):
    import google_oauth as GO
    calls = []

    def fake_post(url, data):
        calls.append((url, dict(data)))
        if data["grant_type"] == "authorization_code":
            import base64, json
            pl = base64.urlsafe_b64encode(json.dumps({"email": "me@gmail.com"}).encode()).decode().rstrip("=")
            return {"refresh_token": "RT1", "id_token": "x." + pl + ".y"}
        return {"access_token": "AT1", "expires_in": 3600}
    monkeypatch.setattr(GO, "_post", fake_post)
    GO._cache.clear()
    c = P.app.test_client()
    make_operator(P, c)
    t = tokens(P, c)
    c.post("/setup", data={"_csrf": t, "step": "address", "base": "https://hs.example.com"})
    r = c.post("/setup", data={"_csrf": t, "step": "google", "client_id": "cid", "client_secret": "csec"})
    assert r.status_code == 302 and r.headers["Location"].startswith("https://accounts.google.com/")
    state = P.get("oauth_pending").split("|")[0]
    assert "redirect_uri=https%3A%2F%2Fhs.example.com%2Foauth%2Fgoogle" in r.headers["Location"]
    # falscher state wird abgelehnt (und verbraucht den Vorgang)
    assert c.get("/oauth/google?state=falsch&code=c").status_code == 400
    P.put("oauth_pending", f"{state}|{int(__import__('time').time())}")
    seen = {}

    class S(FakeSMTP):
        def auth(self, mech, obj, initial_response_ok=True):
            seen["mech"], seen["resp"] = mech, obj()
    monkeypatch.setattr(PM.smtplib, "SMTP", S)
    r = c.get(f"/oauth/google?state={state}&code=abc")
    assert r.status_code == 200 and "me@gmail.com" in r.get_data(as_text=True)
    assert seen["mech"] == "XOAUTH2" and seen["resp"] == "user=me@gmail.com\x01auth=Bearer AT1\x01\x01"
    assert P.get("mail_auth") == "oauth" and P.get("mail_host") == "smtp.gmail.com" and P.get("send_ok") == "1"
    assert P.dec(P.get("oauth_refresh")) == "RT1" and "RT1" not in P.get("oauth_refresh")
    # Vorgang ist einmalig
    assert c.get(f"/oauth/google?state={state}&code=abc").status_code == 400
    # Instanzen bekommen KEINE Mail-Zugangsdaten mehr (I-2): Mail geht ueber /api/instance-mail/<label> des Portals
    env = P.instance_env({"username": "u", "email": "u@x.de", "pw": "h", "id": 1, "plan": "trial"})
    assert not [k for k in env if k.startswith("PCL_MAIL")] and "RT1" not in str(env)


def test_google_braucht_https(P):
    c = P.app.test_client()
    make_operator(P, c)
    t = tokens(P, c)
    c.post("/setup", data={"_csrf": t, "step": "address", "base": "http://192.168.0.150:8800"})
    r = c.post("/setup", data={"_csrf": t, "step": "google", "client_id": "cid", "client_secret": "s"})
    assert r.status_code == 400 and "https" in r.get_data(as_text=True)


def test_mail_ueberspringen(P):
    c = P.app.test_client()
    make_operator(P, c)
    t = tokens(P, c)
    # vor dem Mail-Schritt (Adresse fehlt noch) wirkt es nicht
    c.post("/setup", data={"_csrf": t, "step": "skip"})
    assert P.get("setup_done") != "1"
    c.post("/setup", data={"_csrf": t, "step": "address", "base": "https://hs.example.com"})
    assert "Skip e-mail for now" in c.get("/setup").get_data(as_text=True)
    assert c.post("/setup", data={"_csrf": t, "step": "skip"}).status_code == 302
    assert P.get("setup_done") == "1" and P.cfg_send() is None
    # Registrierung geht ohne Mail (Konto sofort bestaetigt)
    r = c.post("/register", data={"_csrf": tokens(P, c, "/register"), "user": "kunde", "email": "k@example.com", "password": "correct horse battery"})
    assert r.status_code == 302 and r.headers["Location"].endswith("/open")


# ---------- Kunden-Anmeldung mit Google / Microsoft / Facebook ----------
def _social_setup(P, monkeypatch, ident):
    import social as SO
    monkeypatch.setattr(SO, "identity", lambda prov, cid, sec, code, redirect: dict(ident))
    c = P.app.test_client()
    make_operator(P, c)
    t = tokens(P, c)
    c.post("/setup", data={"_csrf": t, "step": "address", "base": "https://hs.example.com"})
    c.post("/setup", data={"_csrf": t, "step": "skip"})
    return c, t


def _social_login(c, prov):
    r = c.get(f"/social/{prov}/start")
    assert r.status_code == 302
    state = c.get_cookie("pcl_oas").value.split("|")[1]
    return c.get(f"/social/{prov}/callback?state={state}&code=abc")


def test_social_knoepfe_nur_mit_zugang(P, monkeypatch):
    c, t = _social_setup(P, monkeypatch, {"id": "1", "email": "a@x.de", "verified": True, "name": "A"})
    assert "Continue with" not in c.get("/login").get_data(as_text=True)
    assert c.get("/social/facebook/start").status_code == 404
    c.post("/admin/social", data={"_csrf": tokens(P, c, "/admin/social"), "facebook_id": "fid", "facebook_secret": "fsec"})
    page_ = c.get("/login").get_data(as_text=True)
    assert "Continue with Facebook" in page_ and "Continue with Google" not in page_
    assert P.dec(P.get("social_facebook_secret")) == "fsec"


def test_social_neues_konto_und_wiederkehr(P, monkeypatch):
    c, t = _social_setup(P, monkeypatch, {"id": "g1", "email": "neu@x.de", "verified": True, "name": "Neu Kunde"})
    c.post("/admin/social", data={"_csrf": tokens(P, c, "/admin/social"), "google_id": "gid", "google_secret": "gsec"})
    r = _social_login(c, "google")
    assert r.status_code == 200 and "url=/open" in r.get_data(as_text=True) and "pcl_cu=" in r.headers.get("Set-Cookie", "")  # Seite statt Redirect (Strict-Cookie)
    cu = P.q1("SELECT * FROM customers WHERE email='neu@x.de'")
    assert cu and cu["verified"] == 1 and cu["username"] == "neukunde"
    assert _social_login(c, "google").status_code == 200  # zweites Mal: gleiche Identitaet, kein neues Konto
    assert P.q1("SELECT COUNT(*) n FROM customers WHERE email='neu@x.de'")["n"] == 1


def test_social_falscher_state_und_fremde_adresse(P, monkeypatch):
    c, t = _social_setup(P, monkeypatch, {"id": "m1", "email": "boss@example.com", "verified": False, "name": "M"})
    c.post("/admin/social", data={"_csrf": tokens(P, c, "/admin/social"), "microsoft_id": "i", "microsoft_secret": "s"})
    c.get("/social/microsoft/start")
    assert c.get("/social/microsoft/callback?state=falsch&code=abc").status_code == 400
    # bestehendes Passwort-Konto + ungepruefte Adresse -> kein Uebernehmen
    P.ex("INSERT INTO customers(username,email,pw,verified,created) VALUES('boss1','boss@example.com','x',1,0)")
    r = _social_login(c, "microsoft")
    assert r.status_code == 400 and "exists already" in r.get_data(as_text=True)
    assert P.q1("SELECT COUNT(*) n FROM identities")["n"] == 0


def test_social_google_verknuepft_bestehendes_konto(P, monkeypatch):
    c, t = _social_setup(P, monkeypatch, {"id": "g9", "email": "alt@x.de", "verified": True, "name": "Alt"})
    P.ex("INSERT INTO customers(username,email,pw,verified,created) VALUES('alt','alt@x.de','x',0,0)")
    c.post("/admin/social", data={"_csrf": tokens(P, c, "/admin/social"), "google_id": "gid", "google_secret": "gsec"})
    assert _social_login(c, "google").status_code == 200
    assert P.q1("SELECT verified FROM customers WHERE email='alt@x.de'")["verified"] == 1
    assert P.q1("SELECT COUNT(*) n FROM identities")["n"] == 1


def test_social_facebook_ohne_mail(P, monkeypatch):
    c, t = _social_setup(P, monkeypatch, {"id": "f1", "email": "", "verified": False, "name": "F"})
    c.post("/admin/social", data={"_csrf": tokens(P, c, "/admin/social"), "facebook_id": "i", "facebook_secret": "s"})
    r = _social_login(c, "facebook")
    assert r.status_code == 400 and "did not share an e-mail" in r.get_data(as_text=True)


def test_social_unlesbares_geheimnis_wird_erklaert_und_aus_env_geholt(P, monkeypatch):
    """Hauptschluessel geaendert -> Geheimnis unlesbar -> Knopf weg (ABI 2026-12-09). Betreiber sieht den Grund, .env repariert es."""
    c, t = _social_setup(P, monkeypatch, {"id": "1", "email": "a@x.de", "verified": True, "name": "A"})
    c.post("/admin/social", data={"_csrf": tokens(P, c, "/admin/social"), "google_id": "gid", "google_secret": "gsec"})
    assert "Continue with Google" in c.get("/login").get_data(as_text=True)
    P.put("social_google_secret", "gAAAA-nicht-mehr-lesbar")  # wie nach einem neuen PCL_SECRET_KEY
    assert "Continue with Google" not in c.get("/login").get_data(as_text=True)
    assert "PCL_SECRET_KEY" in c.get("/admin/social").get_data(as_text=True)
    assert "Sign-in button hidden: Google" in c.get("/admin").get_data(as_text=True)
    monkeypatch.setenv("PCL_SOCIAL_GOOGLE_ID", "gid")
    monkeypatch.setenv("PCL_SOCIAL_GOOGLE_SECRET", "gsec")
    notes = P.seed_from_env()
    assert any("could not be read" in n for n in notes)
    assert "Continue with Google" in c.get("/login").get_data(as_text=True)
    assert "Sign-in button hidden" not in c.get("/admin").get_data(as_text=True)


# ---------- Werte aus der .env ----------
def test_env_wird_uebernommen_aber_ueberschreibt_nichts(P, monkeypatch):
    for k, v in (("PCL_OPERATOR_USER", "boss"), ("PCL_OPERATOR_EMAIL", "boss@example.com"), ("PCL_OPERATOR_PASSWORD", "correct horse battery"),
                 ("PCL_BASE_URL", "https://hs.example.com/"), ("PCL_MAIL_HOST", "smtp.example.com"), ("PCL_MAIL_USER", "me@example.com"),
                 ("PCL_MAIL_PASSWORD", "geheim"), ("PCL_SOCIAL_GOOGLE_ID", "gid"), ("PCL_SOCIAL_GOOGLE_SECRET", "gsec")):
        monkeypatch.setenv(k, v)
    notes = P.seed_from_env()
    assert any("operator account" in n for n in notes)
    assert P.operator()["username"] == "boss" and P.get("base_url") == "https://hs.example.com"
    assert P.dec(P.get("mail_pass")) == "geheim" and P.get("imap_host") == "imap.example.com"
    assert P.dec(P.get("social_google_secret")) == "gsec" and "gsec" not in P.get("social_google_secret")
    assert P.state()["done"] and P.get("setup_done") == "1"
    # zweiter Start mit anderer .env: bereits eingetragene Werte bleiben
    monkeypatch.setenv("PCL_MAIL_HOST", "smtp.other.com")
    monkeypatch.setenv("PCL_BASE_URL", "https://other.example.com")
    P.seed_from_env()
    assert P.get("mail_host") == "smtp.example.com" and P.get("base_url") == "https://hs.example.com"
    # ohne Setup-Code: Betreiber kann sich direkt anmelden
    c = P.app.test_client()
    r = c.post("/admin/login", data={"_csrf": tokens(P, c, "/admin/login"), "user": "boss", "password": "correct horse battery"})
    assert r.status_code == 302 and r.headers["Location"].endswith("/admin")


def test_env_fehlerhafte_werte_werden_gemeldet(P, monkeypatch):
    monkeypatch.setenv("PCL_BASE_URL", "ftp://x")
    monkeypatch.setenv("PCL_OPERATOR_USER", "boss")
    monkeypatch.setenv("PCL_OPERATOR_EMAIL", "boss@example.com")
    monkeypatch.setenv("PCL_OPERATOR_PASSWORD", "kurz")
    notes = P.seed_from_env()
    assert any("PCL_BASE_URL" in n for n in notes) and any("PCL_OPERATOR" in n for n in notes)
    assert P.operator() is None and P.get("base_url") == ""


# ---------- Betreiber-Anmeldung mit Google & Co ----------
def test_betreiber_social_verknuepfen_und_anmelden(P, monkeypatch):
    import social as SO
    monkeypatch.setattr(SO, "identity", lambda prov, cid, sec, code, redirect: {"id": "op-1", "email": "boss@example.com", "verified": True, "name": "B"})
    c = P.app.test_client()
    make_operator(P, c)
    t = tokens(P, c)
    c.post("/setup", data={"_csrf": t, "step": "address", "base": "https://hs.example.com"})
    c.post("/setup", data={"_csrf": t, "step": "skip"})
    c.post("/admin/social", data={"_csrf": tokens(P, c, "/admin/social"), "google_id": "gid", "google_secret": "gsec"})
    # Verknuepfen geht nur angemeldet
    assert P.app.test_client().get("/social/google/start?as=link").status_code == 403
    r = c.get("/social/google/start?as=link")
    assert r.status_code == 302
    state = c.get_cookie("pcl_oas").value.split("|")[1]
    assert "Linked" in c.get(f"/social/google/callback?state={state}&code=x").get_data(as_text=True)
    assert P.q1("SELECT COUNT(*) n FROM op_identities")["n"] == 1
    assert c.get(f"/social/google/callback?state={state}&code=x").status_code == 400  # einmalig
    # Anmelden ohne Sitzung
    c2 = P.app.test_client()
    assert "Operator sign-in with Google" in c2.get("/admin/login").get_data(as_text=True)
    assert c2.get("/social/google/start?as=op").status_code == 302
    st2 = c2.get_cookie("pcl_oas").value.split("|")[1]
    r = c2.get(f"/social/google/callback?state={st2}&code=x")
    assert r.status_code == 200 and c2.get("/admin").status_code == 200
    # fremde Identitaet kommt nicht rein
    monkeypatch.setattr(SO, "identity", lambda *a: {"id": "other", "email": "x@x.de", "verified": True, "name": ""})
    c3 = P.app.test_client()
    c3.get("/social/google/start?as=op")
    st3 = c3.get_cookie("pcl_oas").value.split("|")[1]
    assert c3.get(f"/social/google/callback?state={st3}&code=x").status_code == 400


def test_fehlversuche_zaehlen_nicht_gegen_tageslimit(P):
    c = P.app.test_client()
    make_operator(P, c)
    t = tokens(P, c)
    c.post("/setup", data={"_csrf": t, "step": "address", "base": "https://hs.example.com"})
    c.post("/setup", data={"_csrf": t, "step": "skip"})
    for i in range(6):  # zu kurzes Passwort: Fehlermeldung, aber kein Konto und kein Tageslimit
        r = c.post("/register", data={"_csrf": tokens(P, c, "/register"), "user": f"abi{i}", "email": f"abi{i}@x.de", "password": "kurz"})
        assert r.status_code == 400 and "at least" in r.get_data(as_text=True)
    ok = [c.post("/register", data={"_csrf": tokens(P, c, "/register"), "user": f"abi{i}", "email": f"abi{i}@x.de", "password": "Qwertz12345!"}).status_code
          for i in range(4)]
    assert ok[:3] == [302, 302, 302] and ok[3] == 400  # viertes Konto: erklaerende Meldung statt leerer Sperrseite
    assert "at most 3 accounts per day" in c.post("/register", data={"_csrf": tokens(P, c, "/register"), "user": "x1y", "email": "z@x.de",
                                                                  "password": "Qwertz12345!"}).get_data(as_text=True)


def test_betreiber_setzt_kundenpasswort(P):
    c = P.app.test_client()
    fertig(P, c)
    cid = P.ex("INSERT INTO customers(username,email,pw,verified,created) VALUES('kunde','k@x.de',?,1,0)", (P.KO.hash_password("alt-passwort-123"),))
    t = tokens(P, c, "/admin/login")
    c.post("/admin/login", data={"_csrf": t, "user": "boss", "password": "correct horse battery"})
    bad = c.post("/admin/setpw", data={"_csrf": tokens(P, c, "/admin"), "id": cid, "password": "kurz"})
    assert bad.status_code == 400
    assert c.post("/admin/setpw", data={"_csrf": tokens(P, c, "/admin"), "id": cid, "password": "Qwertz12345!"}).status_code == 302
    c2 = P.app.test_client()
    r = c2.post("/login", data={"_csrf": tokens(P, c2, "/login"), "user": "kunde", "password": "Qwertz12345!"})
    assert r.status_code == 302


def test_anmeldung_ein_formular_erst_mail_dann_passwort_oder_registrieren(P):
    fertig(P, P.app.test_client())
    P.put("mail_host", "")
    c = P.app.test_client()
    h = c.get("/login").get_data(as_text=True)
    assert "Sign in or register" in h and 'name="email"' in h and 'class="or"' not in h  # ohne soziale Anbieter keine Trennlinie
    assert c.get("/register").get_data(as_text=True) == c.get("/register").get_data(as_text=True) and "Sign in or register" in c.get("/register").get_data(as_text=True)
    t = tokens(P, c, "/login")
    # neue Adresse -> Registrierung nur mit Passwort, Benutzername entsteht aus der Adresse
    r = c.post("/auth/email", data={"_csrf": t, "email": "Neu.Kunde@Example.com"})
    assert "Create your account" in r.get_data(as_text=True) and "neu.kunde@example.com" in r.get_data(as_text=True)
    r = c.post("/register", data={"_csrf": tokens(P, c, "/login"), "user": "", "email": "neu.kunde@example.com", "password": "correct horse battery"})
    assert r.status_code == 302 and r.headers["Location"].endswith("/open")
    assert P.q1("SELECT username FROM customers WHERE email='neu.kunde@example.com'")["username"] == "neu.kunde"
    # bekannte Adresse -> Passwortschritt, falsches Passwort bleibt dort
    c2 = P.app.test_client()
    t2 = tokens(P, c2, "/login")
    r = c2.post("/auth/email", data={"_csrf": t2, "email": "neu.kunde@example.com"})
    assert "Welcome back" in r.get_data(as_text=True)
    r = c2.post("/login", data={"_csrf": tokens(P, c2, "/login"), "user": "neu.kunde@example.com", "password": "falsch"})
    assert r.status_code == 401 and "Welcome back" in r.get_data(as_text=True) and "Wrong e-mail address or password" in r.get_data(as_text=True)
    r = c2.post("/auth/email", data={"_csrf": t2, "email": "kaputt"})
    assert r.status_code == 400
    assert c2.post("/auth/email", data={"email": "a@b.de"}).status_code == 403


def test_tarife_trial_ohne_website_pro_letzter_punkt(P):
    import plans as PL
    feats = lambda k: PL.COMMON + PL.EXTRAS.get(k, [])
    assert "Your own website and domain" not in feats("trial") and "Your own website and domain" in feats("business")
    assert PL.EXTRAS["pro"][-1] == "Full performance of a dedicated server"
