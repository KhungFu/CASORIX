"""Freigegebene Welt aussuchen (Wunsch ABI 2026-12-13: „Ich kann es nicht aussuchen“): eigene Welt immer waehlbar,
Shop sagt „Use this world“ und wo die Welt in der App steht, Auswahl in der Instanz ist wieder da."""
import json
import re
from pathlib import Path

from test_designs import P, GOOD, kunde, operator, upload, tok, approve  # noqa: F401

HTML = (Path(__file__).resolve().parent.parent / "static" / "index.html").read_text(encoding="utf-8")


def _welt(P, des, op):
    upload(P, des, P.GUIDE_EXAMPLE)
    did = P.q1("SELECT id FROM designs ORDER BY id DESC LIMIT 1")["id"]
    approve(P, op, did)
    assert P.q1("SELECT status FROM designs WHERE id=?", (did,))["status"] == "approved"
    return did


def test_shop_sagt_use_this_world_und_wo_sie_steht(P):
    des, op = kunde(P, "dora"), operator(P)
    did = _welt(P, des, op)
    h = des.get(f"/designs/{did}").get_data(as_text=True)
    assert "Use this world" in h and "Only one design or world is active" in h
    r = des.post(f"/designs/{did}/use", data={"_csrf": tok(des, f"/designs/{did}")})
    assert r.status_code == 302 and r.headers["Location"].endswith(f"/designs/{did}")
    h = des.get(f"/designs/{did}").get_data(as_text=True)
    assert "This is your active world." in h and "MODERN → ✨ Harbour Town (all companies)" in h
    # reines Farbdesign bleibt „Use this design“
    upload(P, des)
    plain = P.q1("SELECT id FROM designs WHERE name='Forest Calm'")["id"]
    approve(P, op, plain)
    assert "Use this design" in des.get(f"/designs/{plain}").get_data(as_text=True)


def test_eigene_welt_auch_im_starter_tarif(P):
    des, op, fremd = kunde(P, "dora", "starter"), operator(P), kunde(P, "nick", "starter")
    did = _welt(P, des, op)
    assert "Use this world" in des.get(f"/designs/{did}").get_data(as_text=True)
    assert des.post(f"/designs/{did}/use", data={"_csrf": tok(des, f"/designs/{did}")}).status_code == 302
    assert P.q1("SELECT design FROM customers WHERE username='dora'")["design"] == did
    # fremder Starter-Kunde: weiter nur gegen Aufpreis
    assert fremd.post(f"/designs/{did}/use", data={"_csrf": tok(fremd, "/account")}).status_code == 403


def test_instanz_liste_nennt_welt_und_eigene(P):
    des, op = kunde(P, "dora", "starter"), operator(P)
    did = _welt(P, des, op)
    cid = P.q1("SELECT id FROM customers WHERE username='dora'")["id"]
    h = {"Authorization": "Bearer " + P.IN.design_token(P.IN.instance_key(f"c{cid}"))}
    c = P.app.test_client()
    x = {d["id"]: d for d in c.get(f"/api/instance-designs/c{cid}", headers=h).get_json()["designs"]}[did]
    assert x["world"] == "Harbour Town" and x["mine"] and x["allowed"]
    assert c.post(f"/api/instance-designs/c{cid}/select", headers=h, json={"id": did}).status_code == 200
    assert json.loads(P.q1("SELECT live FROM designs WHERE id=?", (did,))["live"])["world"]


def test_kundenbereich_verlinkt_zum_aussuchen(P):
    des, op = kunde(P, "dora"), operator(P)
    did = _welt(P, des, op)
    h = des.get("/account/designs").get_data(as_text=True)
    assert f'href="/designs/{did}">Open it in the shop and use it' in h


def test_auswahl_in_der_app_ist_da():
    assert "async function showDesigns()" in HTML and "$('#btnDesign').onclick=showDesigns;" in HTML
    assert re.search(r"cloud_mode && \$\('#btnDesign'\)\) \$\('#btnDesign'\)\.style\.display=''", HTML)
    assert "'Use this world'" in HTML and "visibilitychange" in HTML
