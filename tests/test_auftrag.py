"""Angebot, Auftrag, Rechnung zwischen Kunden-Firmen (Paket F3b): jeder Schritt per Klick eines Menschen, Rechnung als entschaerfte PDF,
Rechnungsdaten nur fuer die Beteiligten, IBAN-Aenderung mit Bestaetigung, Erinnerung und Zahlungsmoral, kein Geld bei Hyperstead."""
import importlib
import io
import json
import re
import sys
import time

import pytest

import auftrag as AU
import rangliste as RL
from conftest import A, make_agent

GOOD = {"on": True, "name": "Wiener Web", "sectors": ["web"], "about": "Web.", "services": ["Websites"], "langs": ["de"], "country": "AT"}
SELLER = {"company": "Wiener Web e.U.", "address": "Ring 1\n1010 Wien", "country": "AT", "vat": "ATU12345675", "legal": "e.U.",
          "iban": "DE89 3704 0044 0532 0130 00", "holder": "Wiener Web"}
BUYER = {"company": "Reklam Bursa GmbH", "address": "Hauptstr. 2\n10115 Berlin", "country": "DE", "vat": "DE123456789", "email": "rechnung@reklam.example"}


def pdf(js=False):
    from pypdf import PdfWriter
    w = PdfWriter()
    w.add_blank_page(200, 200)
    if js:  # JavaScript als automatische Aktion beim Oeffnen und an der Seite (von Hand, unabhaengig von der pypdf-Version)
        from pypdf.generic import DictionaryObject, NameObject, TextStringObject
        act = DictionaryObject({NameObject("/S"): NameObject("/JavaScript"), NameObject("/JS"): TextStringObject("app.alert('x');")})
        w._root_object[NameObject("/OpenAction")] = w._add_object(act)
        w.pages[0][NameObject("/AA")] = DictionaryObject({NameObject("/O"): w._add_object(act)})
    b = io.BytesIO()
    w.write(b)
    return b.getvalue()


# ---------- reine Hilfen ----------
def test_hilfen():
    assert AU.iban_ok("DE89 3704 0044 0532 0130 00") and not AU.iban_ok("DE89370400440532013001") and not AU.iban_ok("<script>")
    assert AU.parse_money("1.500,50") == 150050 and AU.parse_money("0") is None and AU.parse_money("1e9") is None
    o, err = AU.clean_offer({"price": "1500", "currency": "eur", "scope": "Website with 5 pages", "delivery": "31 January", "due_days": "999"})
    assert not err and o["currency"] == "EUR" and o["due_days"] == AU.DUE_DAYS_MAX
    assert AU.clean_offer({"price": "x", "currency": "EUR"})[1]
    s, err = AU.clean_billing(SELLER, seller=True)
    assert not err and s["iban"] == "DE89370400440532013000"
    assert "IBAN" in AU.clean_billing({**SELLER, "iban": "DE00"}, seller=True)[1]
    assert "VAT number" in AU.clean_billing({**SELLER, "vat": ""}, seller=True)[1]
    assert not AU.clean_billing({**SELLER, "vat": "", "small_business": True}, seller=True)[1]
    b, err = AU.clean_billing(BUYER)
    assert not err and b["vat"] == "123456789"
    assert "Reverse charge" in AU.invoice_notes(s, b)[0]
    assert "Small business" in AU.invoice_notes({**s, "small_business": True}, b)[0]
    assert AU.invoice_notes(s, {**b, "country": "AT"}) == []
    t = AU.invoice_task_text("Wiener Web", {"price": 150000, "currency": "EUR", "subject": "Site", "scope": "x", "delivery": "y", "due_days": 14}, s, b)
    assert "--- CUSTOMER (data) ---" in t and "Reverse charge" in t and "DE89 3704" in t and "Do NOT send" in t


def test_pdf_wird_entschaerft():
    raw = pdf(js=True)
    assert b"/JavaScript" in raw
    out = AU.sanitize_pdf(raw)
    assert out and out.startswith(b"%PDF-") and b"/JavaScript" not in out and b"/OpenAction" not in out
    assert AU.sanitize_pdf(b"<html>") is None and AU.sanitize_pdf(b"%PDF-1.4 kaputt") is None
    assert AU.sanitize_pdf(b"%PDF-" + b"x" * AU.PDF_MAX) is None


# ---------- Portal ----------
@pytest.fixture
def P(tmp_path, monkeypatch):
    monkeypatch.setenv("PORTAL_DB", str(tmp_path / "p.db"))
    monkeypatch.setenv("PCL_SECRET_KEY", "k" * 40)
    monkeypatch.setenv("VERWALTER", "0")
    monkeypatch.setenv("PCL_REQUEST_MIN_DAYS", "0")
    sys.modules.pop("portal", None)
    p = importlib.import_module("portal")
    p.init_db()
    p.put("setup_done", "1")
    p.put("base_url", "https://hs.example.com")
    p.app.testing = True
    p.MAILS = []
    monkeypatch.setattr(p, "cfg_send", lambda: {"host": "smtp.example"})
    monkeypatch.setattr(p.PM, "send", lambda cfg, to, subj, text: p.MAILS.append({"to": to, "subject": subj, "text": text}))
    for cid in (1, 2, 3):
        p.ex("INSERT INTO customers(id,username,email,pw,verified,plan,created) VALUES(?,?,?,?,1,'pro',0)", (cid, f"u{cid}", f"u{cid}@example.com", "x"))
    tok = RL.listing_token(p.IN.instance_key("c1"))
    p.app.test_client().post("/api/instance-listing/c1", json={"firms": [{"pid": 1, "profile": GOOD}]}, headers={"Authorization": "Bearer " + tok})
    return p


def als(P, cid):
    c = P.app.test_client()
    c.set_cookie("pcl_cu", P.customer_cookie(P.q1("SELECT * FROM customers WHERE id=?", (cid,))))
    m = re.search(r'name="_csrf" value="([0-9a-f]+)"', c.get("/account").get_data(as_text=True))
    c.t = m.group(1)
    return c


def go(c, rid, action, **data):
    return c.post(f"/account/requests/{rid}/{action}", data={"_csrf": c.t, **data})


def anfrage(P):
    buyer = als(P, 2)
    buyer.post("/firm/c1/1/request", data={"_csrf": buyer.t, "from": "me", "subject": "Website", "body": "We need a website with a shop."})
    return P.q1("SELECT id FROM requests")["id"], als(P, 1), buyer


def daten(P, seller, buyer):
    assert "Saved" in seller.post("/account/business", data={"_csrf": seller.t, "scope": "seller:c1:1", **SELLER}).get_data(as_text=True)
    assert "Saved" in buyer.post("/account/business", data={"_csrf": buyer.t, "scope": "buyer", **BUYER}).get_data(as_text=True)


def test_ganzer_ablauf_mit_rechten(P):
    rid, seller, buyer = anfrage(P)
    other = als(P, 3)
    # Angebot erst mit Rechnungsdaten der Firma
    assert go(seller, rid, "offer", price="1500", currency="EUR", scope="Website with shop", delivery="31 January").status_code == 400
    daten(P, seller, buyer)
    assert go(buyer, rid, "offer", price="1", currency="EUR", scope="xxxxxxxxxxxx", delivery="x").status_code == 400  # Kaeufer kann nicht anbieten
    assert go(other, rid, "offer", price="1", currency="EUR", scope="xxxxxxxxxxxx", delivery="x").status_code == 404
    assert go(seller, rid, "offer", price="1.500,00", currency="EUR", scope="Website with shop, 5 pages", delivery="31 January",
              due_days="14", terms="50 % in advance").status_code == 302
    h = buyer.get("/account/requests").get_data(as_text=True)
    assert "1,500.00 EUR" in h and "50 % in advance" in h and "binding order" in h
    assert "Reklam Bursa GmbH" not in seller.get("/account/requests").get_data(as_text=True)  # Kaeuferdaten erst nach dem Auftrag
    assert go(buyer, rid, "order").status_code == 400  # ohne Bestaetigung
    assert go(buyer, rid, "order", consent="1").status_code == 302
    assert "Reklam Bursa GmbH" in seller.get("/account/requests").get_data(as_text=True)
    assert "Reklam Bursa GmbH" not in other.get("/account/requests").get_data(as_text=True)
    assert go(buyer, rid, "deliver", text="x").status_code == 400
    assert go(seller, rid, "deliver", text="Done: https://wiener.example").status_code == 302
    for _ in range(AU.REWORK_MAX):
        assert go(buyer, rid, "rework", text="Bigger logo please").status_code == 302
        go(seller, rid, "deliver", text="Fixed")
    assert "Ask for rework" not in buyer.get("/account/requests").get_data(as_text=True)
    assert go(buyer, rid, "rework", text="again").status_code == 400
    assert go(buyer, rid, "accept").status_code == 302
    # Rechnung: nur PDF, entschaerft, nur fuer die Beteiligten
    bad = seller.post(f"/account/requests/{rid}/invoice", data={"_csrf": seller.t, "invoice_no": "2026-001", "total": "1800",
                                                                "pdf": (io.BytesIO(b"<svg onload=1>"), "r.pdf")}, content_type="multipart/form-data")
    assert bad.status_code == 400
    ok = seller.post(f"/account/requests/{rid}/invoice", data={"_csrf": seller.t, "invoice_no": "2026-001", "total": "1.800,00",
                                                               "pdf": (io.BytesIO(pdf(js=True)), "r.pdf")}, content_type="multipart/form-data")
    assert ok.status_code == 302
    r = buyer.get(f"/account/requests/{rid}/invoice.pdf")
    assert r.status_code == 200 and "attachment" in r.headers["Content-Disposition"] and "sandbox" in r.headers["Content-Security-Policy"]
    assert b"/JavaScript" not in r.data
    assert other.get(f"/account/requests/{rid}/invoice.pdf").status_code == 404
    assert "1,800.00 EUR" in buyer.get("/account/requests").get_data(as_text=True)
    assert go(buyer, rid, "paid").status_code == 400  # nur die Firma setzt "bezahlt"
    assert go(seller, rid, "paid").status_code == 302
    assert P.order_of(rid)["stage"] == "paid"
    ev = [r["event"] for r in P.q_all("SELECT event FROM audit ORDER BY id")]
    assert {"order_offered", "order_placed", "order_delivered", "order_accepted", "order_invoiced", "order_paid"} <= set(ev)
    assert "DE89" not in json.dumps([dict(r) for r in P.q_all("SELECT * FROM audit")])  # nie Bankdaten im Audit


def test_angebot_ablehnen_und_neues_angebot(P):
    rid, seller, buyer = anfrage(P)
    daten(P, seller, buyer)
    go(seller, rid, "offer", price="900", currency="EUR", scope="Small website", delivery="soon")
    assert go(seller, rid, "offer", price="800", currency="EUR", scope="Small website", delivery="soon").status_code == 400  # nur ein offenes Angebot
    assert go(buyer, rid, "offer-decline").status_code == 302
    assert go(seller, rid, "offer", price="800", currency="EUR", scope="Small website", delivery="soon").status_code == 302
    assert P.order_of(rid)["price"] == 80000


def test_iban_aenderung_braucht_bestaetigung_und_wird_markiert(P):
    rid, seller, buyer = anfrage(P)
    daten(P, seller, buyer)
    P.MAILS.clear()
    h = seller.post("/account/business", data={"_csrf": seller.t, "scope": "seller:c1:1", **SELLER, "iban": "GB82 WEST 1234 5698 7654 32"}).get_data(as_text=True)
    assert "Check your e-mail" in h
    assert P.billing_get(1, "seller:c1:1")[0]["iban"] == "DE89370400440532013000"  # alte IBAN gilt weiter
    link = re.search(r"/account/iban-confirm\?t=(\S+)", P.MAILS[-1]["text"]).group(1)
    assert P.MAILS[-1]["to"] == "u1@example.com"
    assert buyer.get(f"/account/iban-confirm?t={link}").status_code == 400  # nur der Besitzer selbst
    assert seller.get(f"/account/iban-confirm?t={link}").status_code == 200
    assert P.billing_get(1, "seller:c1:1")[0]["iban"] == "GB82WEST12345698765432"
    go(seller, rid, "offer", price="900", currency="EUR", scope="Small website", delivery="soon")
    assert "bank details changed recently" in buyer.get("/account/requests").get_data(as_text=True)
    # fremde Firma kann man nicht als Verkaeufer pflegen
    assert buyer.post("/account/business", data={"_csrf": buyer.t, "scope": "seller:c1:1", **SELLER}).status_code == 400


def test_ueberfaellig_erinnerung_und_zahlungsmoral(P, monkeypatch):
    rid, seller, buyer = anfrage(P)
    daten(P, seller, buyer)
    go(seller, rid, "offer", price="900", currency="EUR", scope="Small website", delivery="soon", due_days="0")
    go(buyer, rid, "order", consent="1")
    go(seller, rid, "deliver", text="done")
    go(buyer, rid, "accept")
    seller.post(f"/account/requests/{rid}/invoice", data={"_csrf": seller.t, "invoice_no": "7", "total": "900", "pdf": (io.BytesIO(pdf()), "r.pdf")},
                content_type="multipart/form-data")
    P.ex("UPDATE orders SET due=? WHERE request_id=?", (time.time() - 10, rid))
    P.MAILS.clear()
    assert "overdue" in seller.get("/account/requests").get_data(as_text=True)
    assert [m["to"] for m in P.MAILS] == ["rechnung@reklam.example"] and "900" not in P.MAILS[0]["text"]
    seller.get("/account/requests")
    assert len(P.MAILS) == 1  # nur einmal erinnern
    assert P.pay_record(2) == (1, 0)
    # neue Anfrage desselben Kunden: Firma sieht die Zahl, keine Sperre
    buyer.post("/firm/c1/1/request", data={"_csrf": buyer.t, "from": "me", "subject": "More", "body": "Another website please, thanks."})
    assert "1 overdue invoice with Hyperstead companies" in seller.get("/account/requests").get_data(as_text=True)
    P.anonymize_customer(2)
    assert P.q_all("SELECT * FROM orders") == [] and P.q_all("SELECT * FROM billing WHERE customer=2") == []


def test_instanz_rechnungsdaten_erst_nach_abnahme(P):
    rid, seller, buyer = anfrage(P)
    daten(P, seller, buyer)
    H = {"Authorization": "Bearer " + RL.lead_token(P.IN.instance_key("c1"))}
    c = P.app.test_client()
    assert c.post(f"/api/instance-requests/c1/{rid}", json={"action": "invoice_data"}, headers=H).status_code == 400
    go(seller, rid, "offer", price="900", currency="EUR", scope="Small website", delivery="soon")
    go(buyer, rid, "order", consent="1")
    go(seller, rid, "deliver", text="done")
    go(buyer, rid, "accept")
    d = c.post(f"/api/instance-requests/c1/{rid}", json={"action": "invoice_data"}, headers=H).get_json()
    assert d["buyer"]["company"] == "Reklam Bursa GmbH" and d["seller"]["iban"].startswith("DE89") and d["order"]["price"] == 90000
    assert c.get("/api/instance-requests/c1", headers=H).get_json()["requests"][0]["order"]["stage"] == "accepted"


# ---------- Instanz ----------
def test_instanz_rechnungsauftrag_an_den_ceo(client, monkeypatch):
    monkeypatch.setattr(A, "CLOUD", True)
    monkeypatch.setenv("PCL_PORTAL_URL", "http://portal.test")
    monkeypatch.setenv("PCL_LABEL", "c7")
    pid = client.post("/api/projects", json={"name": "Wiener Web"}).get_json()["id"]
    make_agent(pid, "CEO", delegate=True)
    s, _ = AU.clean_billing(SELLER, seller=True)
    b, _ = AU.clean_billing(BUYER)

    class R:
        status_code, headers = 200, {"content-type": "application/json"}

        def json(self):
            return {"ok": True, "to_pid": pid, "order": {"price": 90000, "currency": "EUR", "subject": "Website", "scope": "x", "delivery": "y",
                                                          "terms": "", "due_days": 14}, "seller": s, "buyer": b}
    monkeypatch.setattr(A.requests, "request", lambda *a, **k: R())
    r = client.post("/api/requests/5/invoice", json={})
    assert r.status_code == 200
    t = A.q1("SELECT * FROM tasks WHERE id=?", (r.get_json()["task_id"],))
    assert t["title"].startswith("🧾 Invoice") and "Checklist" in t["description"] and "Reverse charge" in t["description"]
    assert "Reklam Bursa GmbH" not in json.dumps([dict(x) for x in A.q("SELECT * FROM audit")])


def test_grosse_rechnung_erlaubt_sonst_1_mb(P):
    rid, seller, buyer = anfrage(P)
    big = b"%PDF-1.4\n" + b"0" * (2 * 1024 * 1024)
    r = seller.post(f"/account/requests/{rid}/invoice", data={"_csrf": seller.t, "invoice_no": "1", "total": "1", "pdf": (io.BytesIO(big), "r.pdf")},
                    content_type="multipart/form-data")
    assert r.status_code != 413  # Rechnungs-PDF bis 10 MB kommt durch (hier falsche Stufe -> 400)
    assert seller.post("/account/business", data={"_csrf": seller.t, "scope": "buyer", "company": "x" * (2 * 1024 * 1024)}).status_code == 413
