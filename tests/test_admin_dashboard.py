"""Betreiber-Dashboard /admin und Stand fuer Designer (Wunsch ABI 2026-12-13): Freigabe direkt vom Dashboard, aufgeraeumte Uebersicht,
Kunden bekommen ihren Stand per Mail und im Kundenbereich, nie den KI-Bericht."""
import json
import time

from test_designs import P, GOOD, kunde, operator, upload, tok  # noqa: F401


def _mails(P, monkeypatch):
    sent = []
    monkeypatch.setattr(P, "cfg_send", lambda: {"host": "smtp.example.com"})
    monkeypatch.setattr(P.PM, "send", lambda cfg, to, subj, body: sent.append((to, subj, body)))
    return sent


def _wait(sent, n):
    for _ in range(60):
        if len(sent) >= n:
            return
        time.sleep(0.05)


def test_dashboard_zeigt_wartende_freigabe_und_uebersicht(P):
    des, op = kunde(P, "dora"), operator(P)
    upload(P, des)
    h = op.get("/admin").get_data(as_text=True)
    assert "Operator dashboard" in h and "Waiting for your approval (1)" in h and "Forest Calm" in h
    assert 'action="/admin/decide"' in h and 'value="approve"' in h and 'value="reject"' in h
    for x in ("waiting for your approval", "review AIs ready", "Needs your attention", 'href="/admin/payments"', 'href="/admin/ratings"',
              'href="/admin/site"', 'href="/admin/social"', "Customers (1)", "Change address", "Sign out"):
        assert x in h, x
    assert "2 of 2" in h


def test_freigabe_vom_dashboard(P, monkeypatch):
    des, op = kunde(P, "dora"), operator(P)
    sent = _mails(P, monkeypatch)
    P.ex("UPDATE customers SET verified=1")
    upload(P, des)
    _wait(sent, 2)
    did = P.q1("SELECT id FROM designs")["id"]
    r = op.post("/admin/decide", data={"_csrf": tok(op, "/admin"), "id": did, "act": "approve"})
    assert r.status_code == 303 and r.headers["Location"].endswith("/admin?done=approved#approve")
    d = P.q1("SELECT * FROM designs")
    assert d["status"] == "approved" and json.loads(d["live"])["name"] == "Forest Calm"
    assert "Approved: the design is live" in op.get("/admin?done=approved").get_data(as_text=True)
    assert P.q1("SELECT 1 FROM audit WHERE event='design_approved'")
    mine = [m for m in sent if m[0] == "dora@example.com"]
    assert [m[1] for m in mine] == ["Your design “Forest Calm” passed the check", "Your design “Forest Calm” is live in the shop"]
    # zweites Mal: nichts passiert, feste Fehlermeldung
    r = op.post("/admin/decide", data={"_csrf": tok(op, "/admin"), "id": did, "act": "approve"})
    assert r.headers["Location"].endswith("done=error#approve")


def test_ablehnen_mit_grund_kunde_sieht_grund_aber_keinen_ki_bericht(P, monkeypatch):
    des, op = kunde(P, "dora"), operator(P)
    sent = _mails(P, monkeypatch)
    P.ex("UPDATE customers SET verified=1")
    upload(P, des)
    _wait(sent, 2)
    did = P.q1("SELECT id FROM designs")["id"]
    op.post("/admin/decide", data={"_csrf": tok(op, "/admin"), "id": did, "act": "reject", "reason": "The logo\r\nis blurry."})
    d = P.q1("SELECT * FROM designs")
    assert d["status"] == "rejected" and d["reason"] == "The logo is blurry."
    last = [m for m in sent if m[0] == "dora@example.com"][-1]
    assert "was not accepted" in last[1] and "Reason: The logo is blurry." in last[2] and "/designs/guide" in last[2]
    a = des.get("/account").get_data(as_text=True)
    assert "My designs (2 new)" in a or "My designs (1 new)" in a
    h = des.get("/account/designs").get_data(as_text=True)
    assert "Not accepted by Hyperstead" in h and "Reason: The logo is blurry." in h
    assert "fine" not in h and "AI 1" not in h and "PASS" not in h  # nie der KI-Bericht
    assert "new)" not in des.get("/account").get_data(as_text=True)  # gelesen


def test_ki_fail_kunde_bekommt_mail_und_stand(P, monkeypatch):
    des = kunde(P, "dora")
    sent = _mails(P, monkeypatch)
    P.ex("UPDATE customers SET verified=1")
    P.verdict["v"] = "fail"
    upload(P, des)
    _wait(sent, 1)
    assert sent and sent[0][0] == "dora@example.com" and "was not accepted" in sent[0][1] and "problem" not in sent[0][2]
    h = des.get("/account/designs").get_data(as_text=True)
    assert "did not pass the automatic safety check" in h and "problem" not in h


def test_ohne_mailserver_steht_es_im_kundenbereich(P):
    des, op = kunde(P, "dora"), operator(P)
    upload(P, des)
    did = P.q1("SELECT id FROM designs")["id"]
    op.post("/admin/decide", data={"_csrf": tok(op, "/admin"), "id": did, "act": "approve"})
    a = des.get("/account").get_data(as_text=True)
    assert "News about your uploads" in a and 'href="/account/designs"' in a
    assert "Live in the shop." in des.get("/account/designs").get_data(as_text=True)


def test_decide_nur_betreiber_mit_csrf(P):
    des, op = kunde(P, "dora"), operator(P)
    upload(P, des)
    did = P.q1("SELECT id FROM designs")["id"]
    assert des.post("/admin/decide", data={"_csrf": tok(des, "/account"), "id": did, "act": "approve"}).status_code == 401
    assert op.post("/admin/decide", data={"id": did, "act": "approve"}).status_code == 403
    assert P.q1("SELECT status FROM designs")["status"] == "ai_pass"


def test_dashboard_meldung_nur_feste_texte(P):
    op = operator(P)
    h = op.get("/admin?done=<script>x</script>").get_data(as_text=True)
    assert "<script>x" not in h and "Operator dashboard" in h


def test_dashboard_meldet_fehlende_ki(P):
    P.put("review2_provider", "")
    h = operator(P).get("/admin").get_data(as_text=True)
    assert "1 of 2" in h and "Set up both review AIs" in h
