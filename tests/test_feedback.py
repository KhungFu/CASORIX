"""Feedback-Formular im Portal (/feedback): Speicherung und Mail an den Betreiber. Mailserver sind Fakes (aus test_portal)."""
from test_portal import FakeSMTP, P, fakes, fertig, make_operator, tokens  # noqa: F401  (Fixtures und Helfer)


def _rows(P):
    return P.q1("SELECT COUNT(*) AS n FROM feedback")["n"]


def test_feedback_speichert_und_mailt_betreiber(P):
    c = P.app.test_client()
    fertig(P, c)
    seite = c.get("/feedback")
    assert seite.status_code == 200 and "Send feedback" in seite.get_data(as_text=True)
    vorher = len(FakeSMTP.sent)  # fertig() schickt schon die Einrichtungs-Testmail
    t = tokens(P, c, "/feedback")
    r = c.post("/feedback", data={"_csrf": t, "email": "kunde@example.com", "text": "Das Formular funktioniert gut."})
    assert r.status_code == 200 and "sent to the operator" in r.get_data(as_text=True)
    zeile = P.q1("SELECT email, text, sent FROM feedback")
    assert zeile["email"] == "kunde@example.com" and zeile["text"] == "Das Formular funktioniert gut." and zeile["sent"] == 1
    assert len(FakeSMTP.sent) == vorher + 1
    mail = FakeSMTP.sent[-1]
    assert mail["To"] == "boss@example.com"
    assert "\n" not in mail["Subject"] and "Das Formular funktioniert gut." in mail.get_payload()
    # Audit ohne Text und ohne Adresse
    ereignis = P.q1("SELECT detail FROM audit WHERE event='feedback'")
    assert ereignis and "kunde@example.com" not in ereignis["detail"] and "Das Formular" not in ereignis["detail"]


def test_feedback_ohne_mail_bleibt_gespeichert(P):
    c = P.app.test_client()
    make_operator(P, c)  # kein Mailkonto eingerichtet
    t = tokens(P, c, "/feedback")
    r = c.post("/feedback", data={"_csrf": t, "text": "Kurze Nachricht ohne Mail."})
    assert r.status_code == 200 and "saved" in r.get_data(as_text=True)
    assert P.q1("SELECT sent FROM feedback")["sent"] == 0
    assert FakeSMTP.sent == []


def test_feedback_mailfehler_verliert_nichts(P):
    c = P.app.test_client()
    fertig(P, c)
    FakeSMTP.fail = ConnectionRefusedError("kein Server")
    t = tokens(P, c, "/feedback")
    r = c.post("/feedback", data={"_csrf": t, "text": "Die Nachricht muss bleiben."})
    assert r.status_code == 200 and "saved" in r.get_data(as_text=True)
    zeile = P.q1("SELECT text, sent FROM feedback")
    assert zeile["text"] == "Die Nachricht muss bleiben." and zeile["sent"] == 0


def test_feedback_pruefungen(P):
    c = P.app.test_client()
    make_operator(P, c)
    t = tokens(P, c, "/feedback")
    assert c.post("/feedback", data={"text": "ohne Token, sollte nie speichern"}).status_code == 403
    assert c.post("/feedback", data={"_csrf": t, "email": "kaputt", "text": "Nachricht mit falscher Adresse"}).status_code == 400
    assert c.post("/feedback", data={"_csrf": t, "text": "ok"}).status_code == 400
    assert c.post("/feedback", data={"_csrf": t, "text": "x" * (P.FEEDBACK_MAX + 1)}).status_code == 400
    assert _rows(P) == 0
