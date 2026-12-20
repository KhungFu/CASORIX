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
    assert "Operator dashboard" in h and "Waiting for your decision (1)" in h and "Forest Calm" in h
    assert 'action="/admin/decide"' in h and 'value="approve"' in h and 'value="reject"' in h
    for x in ("waiting for your decision", "Latest submissions", "review AIs ready", "Needs your attention", 'href="/admin/payments"', 'href="/admin/ratings"',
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


def test_haengende_pruefung_erscheint_und_ja_nur_mit_haken(P, monkeypatch):
    """ABI 2026-12-13: #5 hing mit ReadTimeout auf 'Waiting for the review AI' und tauchte im Dashboard nicht auf."""
    des, op = kunde(P, "dora"), operator(P)
    monkeypatch.setattr(P.DR, "review_chain", lambda d, a, b: (_ for _ in ()).throw(P.DR.ReviewError("The review AI is not reachable (ReadTimeout).")))
    upload(P, des)
    d = P.q1("SELECT * FROM designs")
    assert d["status"] == "needs_ai"
    h = op.get("/admin").get_data(as_text=True)
    assert "Waiting for your decision (1)" in h and "AI check not finished" in h and "ReadTimeout" in h
    assert 'value="approve_anyway"' in h and 'name="confirm"' in h and 'value="recheck"' in h
    t = tok(op, "/admin")
    r = op.post("/admin/decide", data={"_csrf": t, "id": d["id"], "act": "approve_anyway"})
    assert r.headers["Location"].endswith("done=confirm#approve") and P.q1("SELECT status FROM designs")["status"] == "needs_ai"
    assert op.post("/admin/decide", data={"_csrf": t, "id": d["id"], "act": "approve"}).headers["Location"].endswith("done=error#approve")
    op.post("/admin/decide", data={"_csrf": t, "id": d["id"], "act": "approve_anyway", "confirm": "1"})
    assert P.q1("SELECT status FROM designs")["status"] == "approved"
    assert P.q1("SELECT 1 FROM audit WHERE event='design_approved_without_ai'")


def test_nochmal_pruefen_im_hintergrund(P, monkeypatch):
    des, op = kunde(P, "dora"), operator(P)
    P.verdict["v"] = "unknown"
    upload(P, des)
    did = P.q1("SELECT id FROM designs")["id"]
    P.verdict["v"] = "pass"
    r = op.post("/admin/decide", data={"_csrf": tok(op, "/admin"), "id": did, "act": "recheck"})
    assert r.headers["Location"].endswith("done=recheck#approve")
    for _ in range(60):
        if P.q1("SELECT status FROM designs")["status"] == "ai_pass":
            break
        time.sleep(0.05)
    assert P.q1("SELECT status FROM designs")["status"] == "ai_pass"


def test_ablehnen_gibt_14_tage_dann_geloescht(P, monkeypatch):
    des, op = kunde(P, "dora"), operator(P)
    upload(P, des)
    did = P.q1("SELECT id FROM designs")["id"]
    op.post("/admin/decide", data={"_csrf": tok(op, "/admin"), "id": did, "act": "reject", "reason": "Too dark"})
    d = P.q1("SELECT * FROM designs")
    assert 13.9 * 86400 < d["delete_after"] - time.time() <= 14 * 86400
    h = des.get("/account/designs").get_data(as_text=True)
    assert "Change it until " + P.day(d["delete_after"]) in h and "Send a changed version" in h and f"/account/designs/{did}/download" in h
    P.design_cleanup(now=time.time() + 8 * 86400, force=True)  # vor Ablauf: bleibt
    assert P.q1("SELECT 1 FROM designs WHERE id=?", (did,))
    P.design_cleanup(now=time.time() + 15 * 86400, force=True)
    assert not P.q1("SELECT 1 FROM designs WHERE id=?", (did,)) and P.q1("SELECT 1 FROM audit WHERE event='design_deleted_after_reject'")


def test_erinnerung_nach_7_tagen_einmal(P, monkeypatch):
    des, op = kunde(P, "dora"), operator(P)
    upload(P, des)
    did = P.q1("SELECT id FROM designs")["id"]
    op.post("/admin/decide", data={"_csrf": tok(op, "/admin"), "id": did, "act": "reject"})
    P.ex("UPDATE customers SET verified=1")
    sent = _mails(P, monkeypatch)
    P.design_cleanup(now=time.time() + 3 * 86400, force=True)
    assert not sent
    P.design_cleanup(now=time.time() + 8 * 86400, force=True)
    P.design_cleanup(now=time.time() + 9 * 86400, force=True)
    assert len(sent) == 1 and "Reminder" in sent[0][1] and "is deleted on" in sent[0][1]


def test_geaenderte_fassung_neu_einreichen(P):
    des, op = kunde(P, "dora"), operator(P)
    upload(P, des)
    did = P.q1("SELECT id FROM designs")["id"]
    op.post("/admin/decide", data={"_csrf": tok(op, "/admin"), "id": did, "act": "reject", "reason": "x"})
    r = des.get(f"/account/designs/{did}/download")
    assert r.status_code == 200 and "attachment" in r.headers["Content-Disposition"]
    assert kunde(P, "emil").get(f"/account/designs/{did}/download").status_code == 404  # nur der Besitzer
    new = dict(GOOD, name="Forest Calm 2")
    import io
    r = des.post(f"/account/designs/{did}/resubmit", data={"_csrf": tok(des, "/account/designs"), "file": (io.BytesIO(json.dumps(new).encode()), "w.json")},
                 content_type="multipart/form-data")
    assert r.status_code == 200 and "Received" in r.get_data(as_text=True)
    for _ in range(60):
        if P.q1("SELECT status FROM designs")["status"] == "ai_pass":
            break
        time.sleep(0.05)
    d = P.q1("SELECT * FROM designs")
    assert d["id"] == did and d["name"] == "Forest Calm 2" and d["status"] == "ai_pass" and d["delete_after"] == 0 and d["reason"] == ""
    # live/geprueft: kein weiteres Neueinreichen ueber diesen Weg
    assert des.post(f"/account/designs/{did}/resubmit", data={"_csrf": tok(des, "/account/designs")}).status_code == 404


def test_zurueckgezogen_bleibt_sichtbar(P):
    des, op = kunde(P, "dora"), operator(P)
    upload(P, des)
    did = P.q1("SELECT id FROM designs")["id"]
    des.post(f"/account/designs/{did}/withdraw", data={"_csrf": tok(des, "/account/designs")})
    h = op.get("/admin").get_data(as_text=True)
    assert "Latest submissions" in h and "Withdrawn" in h
    assert "Withdrawn" in op.get("/admin/designs").get_data(as_text=True)
