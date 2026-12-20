"""Gekaufte/eigene Welten und Looks erscheinen von selbst im Grafik-Menue; Design/Shop nur noch ueber das Profilmenue (Wunsch ABI 2026-12-19)."""
import re
import time
from pathlib import Path

from test_designs import P, kunde, operator, approve, upload, GOOD  # noqa: F401

HTML = (Path(__file__).resolve().parents[1] / "static" / "index.html").read_text(encoding="utf-8")


def test_portal_meldet_gekaufte(P):
    des, op, nutzer = kunde(P, "dora"), operator(P), kunde(P, "nick", "business")
    upload(P, des, dict(GOOD, name="Forest Paid", price_cents=500))
    paid = P.q1("SELECT id FROM designs WHERE name='Forest Paid'")["id"]
    approve(P, op, paid)
    cid = P.q1("SELECT id FROM customers WHERE username='nick'")["id"]
    h = {"Authorization": "Bearer " + P.IN.design_token(P.IN.instance_key(f"c{cid}"))}
    c = P.app.test_client()
    by = {x["id"]: x for x in c.get(f"/api/instance-designs/c{cid}", headers=h).get_json()["designs"]}
    assert by[paid]["owned"] is False and not by[paid]["allowed"]
    P.ex("INSERT INTO licenses(customer,design,source,ts) VALUES(?,?,?,?)", (cid, paid, "paid", time.time()))
    by = {x["id"]: x for x in c.get(f"/api/instance-designs/c{cid}", headers=h).get_json()["designs"]}
    assert by[paid]["owned"] is True and by[paid]["allowed"]
    dora = P.q1("SELECT id FROM customers WHERE username='dora'")["id"]
    hd = {"Authorization": "Bearer " + P.IN.design_token(P.IN.instance_key(f"c{dora}"))}
    assert {x["id"]: x for x in c.get(f"/api/instance-designs/c{dora}", headers=hd).get_json()["designs"]}[paid]["owned"]  # eigenes


def test_menue_zeigt_gekaufte_von_selbst():
    assert '<div id="gOwned" role="none"></div>' in HTML and "async function loadOwned()" in HTML
    assert "x.allowed&&(x.owned||x.mine||x.active)" in HTML and "setInterval(loadOwned, 120000)" in HTML
    assert "$('#gViewMenu').insertBefore(b, $('#gOwned'))" in HTML
    assert "'/api/designs/select'" in HTML and "setView('hub')" in HTML


def test_design_und_shop_nicht_mehr_in_der_seitenleiste():
    side = HTML[HTML.index('id="sidemenu"'):HTML.index('id="profMenu"')]
    assert "btnDesign" not in side and "btnShop" not in side and "Design shop" not in side
    pm = HTML[HTML.index('id="profMenu"'):HTML.index('id="growth"')]
    assert 'data-pm="design"' in pm and 'data-pm="shop"' in pm  # weiter ueber das Profilmenue
    assert not re.search(r"\$\('#btn(Design|Shop)'\)", HTML)


def test_abmelden_nur_im_profilmenue():
    """Wunsch ABI 2026-12-19: Sign out steht mit Konten nur noch im Profilmenue, die Seitenleiste zeigt es nur lokal ohne Konten."""
    assert 'data-pm="logout"' in HTML
    assert "$('#btnLogout').style.display = (S.info.auth && !S.info.accounts) ? '' : 'none';" in HTML
