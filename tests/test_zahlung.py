"""Zahlung mit Stripe: Webhook-Pruefung, Kasse, Stufenwechsel. Stripe ist ein Fake (kein Netz)."""
import hashlib
import hmac
import importlib
import json
import re
import sys
import time

import pytest

import stripe_api as SA

WH = "whsec_" + "a" * 30
KEY = "sk_test_" + "b" * 30


def sign(payload, secret=WH, t=None):
    t = int(time.time()) if t is None else t
    return f"t={t},v1=" + hmac.new(secret.encode(), str(t).encode() + b"." + payload, hashlib.sha256).hexdigest()


def test_signatur_pruefung():
    p = json.dumps({"id": "evt_1", "type": "x"}).encode()
    assert SA.verify(p, sign(p), WH)["id"] == "evt_1"
    with pytest.raises(SA.StripeError):
        SA.verify(p, sign(p, "whsec_" + "z" * 30), WH)  # falsches Geheimnis
    with pytest.raises(SA.StripeError):
        SA.verify(p + b" ", sign(p), WH)  # Text veraendert
    with pytest.raises(SA.StripeError):
        SA.verify(p, sign(p, t=int(time.time()) - 1000), WH)  # zu alt
    with pytest.raises(SA.StripeError):
        SA.verify(p, "", WH)
    with pytest.raises(SA.StripeError):
        SA.verify(p, "t=abc,v1=00", WH)
    # v0 zaehlt nicht, ein zweites v1 (Geheimnis-Wechsel) schon
    good = sign(p)
    t, v1 = good.split(",")
    assert SA.verify(p, f"{t},v0=deadbeef,v1=00,{v1}", WH)["type"] == "x"
    with pytest.raises(SA.StripeError):
        SA.verify(p, f"{t},v0=" + v1[3:], WH)


def test_formate():
    assert SA.valid_key("sk_live_" + "x" * 20) and not SA.valid_key("pk_live_" + "x" * 20) and not SA.valid_key("sk_test_ x")
    assert SA.valid_secret(WH) and not SA.valid_secret("abc")
    assert SA.valid_price("price_1ABCdef") and not SA.valid_price("prod_123456")
    assert SA.mode_of("sk_live_x") == "live" and SA.mode_of(KEY) == "test"


@pytest.fixture
def P(tmp_path, monkeypatch):
    monkeypatch.setenv("PORTAL_DB", str(tmp_path / "p.db"))
    monkeypatch.setenv("PCL_SECRET_KEY", "k" * 40)
    monkeypatch.setenv("VERWALTER", "1")
    sys.modules.pop("portal", None)
    p = importlib.import_module("portal")
    p.init_db()
    p.put("setup_done", "1")
    p.put("base_url", "https://hs.example.com")
    p.calls = {"plan": []}
    monkeypatch.setattr(p.IN, "create", lambda cid, plan, env: {"state": "running"})
    monkeypatch.setattr(p.IN, "set_plan", lambda cid, plan, firms=None: p.calls["plan"].append((cid, plan)) or {"state": "running"})
    p.app.testing = True
    return p


def konfig(P, price=True):
    P.put("stripe_key", P.enc(KEY))
    P.put("stripe_whsec", P.enc(WH))
    if price:
        P.put("stripe_price_starter", "price_starter123")
        P.put("stripe_price_business", "price_business123")


def kunde(P):
    c = P.app.test_client()
    t = re.search(r'name="_csrf" value="([0-9a-f]+)"', c.get("/register").get_data(as_text=True)).group(1)
    c.post("/register", data={"_csrf": t, "user": "anna", "email": "anna@example.com", "password": "correct horse battery"})
    c.get("/account")  # Instanz entsteht
    return c, P.q1("SELECT id FROM customers")["id"]


def hook(P, ev, header=None):
    body = json.dumps(ev).encode()
    return P.app.test_client().post("/stripe/webhook", data=body, headers={"Stripe-Signature": header or sign(body), "Content-Type": "application/json"})


def done_event(cid, plan="business", eid="evt_a"):
    return {"id": eid, "type": "checkout.session.completed", "data": {"object": {"mode": "subscription", "payment_status": "paid", "client_reference_id": str(cid),
            "customer": "cus_1", "subscription": "sub_1", "metadata": {"plan": plan}}}}


def test_webhook_ohne_konfiguration_oder_falsche_signatur(P):
    assert hook(P, {"id": "e", "type": "x"}).status_code == 404  # Zahlung aus
    konfig(P)
    assert hook(P, {"id": "e", "type": "x"}, header="t=1,v1=00").status_code == 400


def test_zahlung_schaltet_stufe_und_instanz(P):
    konfig(P)
    c, cid = kunde(P)
    assert hook(P, done_event(cid)).status_code == 200
    cu = P.q1("SELECT * FROM customers WHERE id=?", (cid,))
    assert cu["plan"] == "business" and cu["stripe_cus"] == "cus_1" and cu["stripe_sub"] == "sub_1"
    assert P.calls["plan"] == [(cid, "business")]
    # gleiches Ereignis nochmal: nichts doppelt
    assert hook(P, done_event(cid)).status_code == 200
    assert P.calls["plan"] == [(cid, "business")]


def test_unbezahlt_oder_unbekannte_stufe_aendert_nichts(P):
    konfig(P)
    c, cid = kunde(P)
    ev = done_event(cid, eid="e1")
    ev["data"]["object"]["payment_status"] = "unpaid"
    hook(P, ev)
    hook(P, done_event(cid, plan="pro", eid="e2"))  # pro hat keine Preis-Nummer
    hook(P, done_event(999, eid="e3"))  # unbekannter Kunde
    hook(P, done_event(cid, plan="trial", eid="e4"))  # kostenlose Stufe
    assert P.q1("SELECT plan FROM customers")["plan"] == "trial" and P.calls["plan"] == []


def test_kuendigung_und_zahlungsverzug(P):
    konfig(P)
    c, cid = kunde(P)
    hook(P, done_event(cid))
    sub = {"id": "evt_s1", "type": "customer.subscription.updated", "data": {"object": {"id": "sub_1", "status": "past_due", "items": {"data": [{"price": {"id": "price_business123"}}]}}}}
    hook(P, sub)
    cu = P.q1("SELECT * FROM customers")
    assert cu["plan"] == "business" and cu["pay_note"] == "payment overdue"
    # Wechsel auf Starter ueber das Kundenportal
    sub2 = {"id": "evt_s2", "type": "customer.subscription.updated", "data": {"object": {"id": "sub_1", "status": "active", "items": {"data": [{"price": {"id": "price_starter123"}}]}}}}
    hook(P, sub2)
    assert P.q1("SELECT plan FROM customers")["plan"] == "starter"
    hook(P, {"id": "evt_s3", "type": "customer.subscription.deleted", "data": {"object": {"id": "sub_1", "status": "canceled"}}})
    cu = P.q1("SELECT * FROM customers")
    assert cu["plan"] == "trial" and cu["pay_note"] == "subscription ended"
    assert P.calls["plan"][-1] == (cid, "trial")


def test_kasse_leitet_zu_stripe(P, monkeypatch):
    konfig(P)
    c, cid = kunde(P)
    seen = {}
    monkeypatch.setattr(P.SA, "checkout", lambda *a: seen.update(a=a) or "https://checkout.stripe.com/c/pay/x")
    t = re.search(r'name="_csrf" value="([0-9a-f]+)"', c.get("/account").get_data(as_text=True)).group(1)
    assert "/account/checkout" in c.get("/account").get_data(as_text=True)
    r = c.post("/account/checkout", data={"_csrf": t, "plan": "business"})
    assert r.status_code == 303 and r.headers["Location"].startswith("https://checkout.stripe.com/")
    key, price, cust, email, plan, ok, cancel, scus = seen["a"]
    assert (key, price, cust, email, plan) == (KEY, "price_business123", cid, "anna@example.com", "business") and ok.startswith("https://hs.example.com/")
    # Stufe ohne Preis-Nummer und ohne CSRF: keine Kasse
    assert c.post("/account/checkout", data={"_csrf": t, "plan": "pro"}).status_code == 302
    assert c.post("/account/checkout", data={"plan": "business"}).status_code == 403


def test_ohne_stripe_bleibt_wunschablauf(P):
    c, cid = kunde(P)
    h = c.get("/account").get_data(as_text=True)
    assert "/account/plan" in h and "/account/checkout" not in h


def test_admin_zahlungsseite(P):
    op = P.app.test_client()
    P.ex("INSERT INTO operator(username,email,pw,created) VALUES('boss','b@example.com',?,0)", (P.KO.hash_password("correct horse battery"),))
    op.set_cookie("pcl_op", P.cookie_for(P.operator()))
    assert op.get("/admin/payments").status_code == 200
    t = re.search(r'name="_csrf" value="([0-9a-f]+)"', op.get("/admin/payments").get_data(as_text=True)).group(1)
    r = op.post("/admin/payments", data={"_csrf": t, "key": "falsch"})
    assert "looks wrong" in r.get_data(as_text=True) and P.get("stripe_key") == ""
    r = op.post("/admin/payments", data={"_csrf": t, "key": KEY, "whsec": WH, "price_starter": "price_starter123"})
    assert "Saved" in r.get_data(as_text=True)
    assert KEY not in P.get("stripe_key") and P.dec(P.get("stripe_key")) == KEY  # verschluesselt
    assert KEY not in op.get("/admin/payments").get_data(as_text=True)  # Schluessel wird nie wieder angezeigt
    assert "ON (test mode)" in op.get("/admin/payments").get_data(as_text=True)
    assert P.app.test_client().get("/admin/payments").status_code == 302  # ohne Anmeldung
