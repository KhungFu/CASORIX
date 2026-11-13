"""Baukasten: Betreiber stellt Stufen, Preise, Texte und Gebuehr ein und veroeffentlicht (Wunsch ABI 2026-11-13)."""
import importlib
import re
import sys

import pytest


@pytest.fixture
def P(tmp_path, monkeypatch):
    monkeypatch.setenv("PORTAL_DB", str(tmp_path / "p.db"))
    monkeypatch.setenv("PCL_SECRET_KEY", "k" * 40)
    monkeypatch.setenv("VERWALTER", "0")
    sys.modules.pop("portal", None)
    sys.modules.pop("plans", None)
    p = importlib.import_module("portal")
    p.init_db()
    p.put("setup_done", "1")
    p.app.testing = True
    return p


def tok(c, path):
    return re.search(r'name="_csrf" value="([0-9a-f]+)"', c.get(path).get_data(as_text=True)).group(1)


def operator(P):
    P.ex("INSERT INTO operator(username,email,pw,created) VALUES('abi','a@example.com','x',0)")
    c = P.app.test_client()
    op = P.q1("SELECT * FROM operator")
    P.op_cookie = getattr(P, "op_cookie", None)
    return c, op


def login(P, monkeypatch):
    monkeypatch.setattr(P, "op_from_cookie", lambda: True)
    return P.app.test_client()


def form(P, c, act, **kw):
    data = {"_csrf": tok(c, "/admin/site"), "act": act}
    data.update(kw)
    return c.post("/admin/site", data=data)


def test_normalize_prueft_alles():
    import plans as PL
    with pytest.raises(PL.ConfigError):
        PL.normalize({"plans": {"starter": {"price": "abc"}}})
    with pytest.raises(PL.ConfigError):
        PL.normalize({"plans": {"starter": {"price": "-5"}}})
    with pytest.raises(PL.ConfigError):
        PL.normalize({"plans": {"starter": {"name": ""}}})
    with pytest.raises(PL.ConfigError):
        PL.normalize({"fee_pct": "101"})
    with pytest.raises(PL.ConfigError):
        PL.normalize({"common": "\n".join("x" for _ in range(13))})
    ok = PL.normalize({"plans": {"business": {"price": "59", "firms": "10"}}})
    assert ok["plans"]["business"]["price"] == 59 and ok["plans"]["business"]["firms"] == 10
    assert ok["plans"]["trial"]["price"] == 0  # Test bleibt gratis


def test_entwurf_ist_nicht_oeffentlich_veroeffentlichen_schon(P, monkeypatch):
    c = login(P, monkeypatch)
    r = form(P, c, "save", starter_name="Solo", starter_price="25", price_note="Prices include VAT.")
    assert "Draft saved" in r.get_data(as_text=True)
    home = P.app.test_client().get("/").get_data(as_text=True)
    assert "Solo" not in home and "25 €" not in home
    r = form(P, c, "publish", starter_name="Solo", starter_price="25", price_note="Prices include VAT.", fee_pct="20")
    assert "Published" in r.get_data(as_text=True)
    home = P.app.test_client().get("/").get_data(as_text=True)
    assert "Solo" in home and "25 €" in home and "Prices include VAT." in home
    assert P.fee_pct() == 20


def test_veroeffentlicht_bleibt_nach_neustart(P, monkeypatch):
    c = login(P, monkeypatch)
    form(P, c, "publish", business_price="77", business_firms="8")
    import plans as PL
    PL.apply(PL.defaults())  # wie ein frischer Prozess
    assert PL.by_key("business")["price"] == 49
    P.init_db()
    assert PL.by_key("business")["price"] == 77 and PL.firm_limit("business") == 8


def test_fehler_zeigt_meldung_und_aendert_nichts(P, monkeypatch):
    c = login(P, monkeypatch)
    r = form(P, c, "publish", starter_price="viel")
    assert r.status_code == 400 and "must be a whole number" in r.get_data(as_text=True)
    assert P.q1("SELECT v FROM settings WHERE k='site_live'") is None


def test_zuruecksetzen(P, monkeypatch):
    c = login(P, monkeypatch)
    form(P, c, "publish", starter_price="30")
    form(P, c, "reset")
    import plans as PL
    assert PL.by_key("starter")["price"] == 19 and P.q1("SELECT v FROM settings WHERE k='site_live'") is None


def test_nur_betreiber(P):
    c = P.app.test_client()
    assert c.get("/admin/site").status_code == 302
    assert c.post("/admin/site", data={"act": "publish"}).status_code in (302, 401, 403)


def test_laufende_instanzen_bekommen_neue_firmenzahl(P, monkeypatch):
    monkeypatch.setattr(P.IN, "enabled", lambda: True)
    calls = []
    monkeypatch.setattr(P.IN, "set_plan", lambda cid, plan, firms=None: calls.append((cid, plan, firms)) or {})
    P.ex("INSERT INTO customers(username,email,pw,verified,plan,inst,created) VALUES('a','a@x.com','x',1,'business','running',0)")
    P.ex("INSERT INTO customers(username,email,pw,verified,plan,inst,created) VALUES('b','b@x.com','x',1,'starter','running',0)")
    c = login(P, monkeypatch)
    form(P, c, "publish", business_firms="10")
    assert calls == [(1, "business", 10)]  # Starter blieb gleich: nicht neu gestartet


def test_instanz_env_traegt_firmenzahl(P):
    P.ex("INSERT INTO customers(username,email,pw,verified,plan,created) VALUES('a','a@x.com','scrypt$x',1,'business',0)")
    env = P.instance_env(P.q1("SELECT * FROM customers"))
    assert env["PCL_FIRM_LIMIT"] == "5"
