"""Einstelldatei world.json im Bilder-ZIP (Wunsch ABI 2026-12-13): Designer legen Rolle, Bewegung (auch je Gebaeude), Stufen und Gebaeude je Bild fest.
Ganzer Weg: Hochladen -> Vorschau -> Einreichen -> beide KIs -> Freigabe -> Kunde aktiviert -> Instanz bekommt die Welt."""
import io
import json
import time
import zipfile
from pathlib import Path

import pytest
from PIL import Image

import designs as DS
from test_designs import P, kunde, operator, approve, tok  # noqa: F401
from test_design_studio import form, code_of

ROOT = Path(__file__).resolve().parents[1]
SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><circle cx="5" cy="5" r="4" fill="#c00"/></svg>'


def _png(color, w=200, h=200):
    out = io.BytesIO()
    Image.new("RGBA", (w, h), color).save(out, "PNG")
    return out.getvalue()


def _zip(P, plan):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for i, fn in enumerate(plan["pictures"]):
            z.writestr("desert/" + fn, _png((30 + i * 20, 120, 200 - i * 10, 255), 1600 if "dunes" in fn else 200, 900 if "dunes" in fn else 200))
        z.writestr("desert/world.json", json.dumps(plan))
    buf.seek(0)
    return buf


def test_muster_aus_der_anleitung_ist_gueltig(P):
    assert DS.parse_plan(json.dumps(P.GUIDE_PLAN)) == P.GUIDE_PLAN
    r = P.app.test_client().get("/designs/guide/world.json")
    assert r.status_code == 200 and "attachment" in r.headers["Content-Disposition"] and json.loads(r.get_data()) == P.GUIDE_PLAN


def test_ganzer_weg_bis_zur_instanz(P):
    des, op, nutzer = kunde(P, "dora"), operator(P), kunde(P, "nick", "business")
    h = form(des, act="quick", q_motion="1", q_files=(_zip(P, P.GUIDE_PLAN), "desert.zip")).get_data(as_text=True)
    assert "Please fix this" not in h and "Not submitted yet." in h
    v = code_of(h)
    w = v["world"]
    assert v["name"] == "Desert Caravan" and w["layout"] == "grid"
    assert w["motion"] == {"lead": "pulse", "team": "sway", "member": "orbit", "messenger": "dock"}
    assert [(l["name"], l["points"]) for l in w["levels"]] == [("Spring", 0), ("Pond", 100), ("Oasis", 300)]  # genau wie in der Datei, kein „Capital“
    assert [(b["name"], b["points"], b["place"], b["count"], b.get("motion")) for b in w["buildings"]] == [("Market", 700, "back", 1, None), ("Palm", 100, "left", 3, "sway")]
    assert w["words"]["messenger"] == "Caravan" and w["figures"]["scenery"] and w["figures"]["ground"]
    assert 'name="b_motion_1"' in h  # im Studio weiter bearbeitbar
    # Einreichen ueber das Studio (wie ein Kunde), Bewegung des Gebaeudes bleibt beim Bearbeiten erhalten
    d = {"code": json.dumps(v), "name": v["name"], "price": "0", "act": "submit", "world_shown": "1", "world_on": "1", "growth_shown": "1",
         "w_layout": "grid", "b_rows": "2", "b_name_0": "Market", "b_pts_0": "700", "b_place_0": "back", "b_size_0": "l", "b_count_0": "1",
         "b_name_1": "Palm", "b_pts_1": "100", "b_place_1": "left", "b_size_1": "s", "b_count_1": "3", "b_motion_1": "sway",
         **{f"wm_{k}": m for k, m in w["motion"].items()}, **{f"lv_name_{i}": l["name"] for i, l in enumerate(w["levels"])},
         **{f"lv_pts_{i}": str(l["points"]) for i, l in enumerate(w["levels"])}}
    assert "Received." in form(des, **d).get_data(as_text=True)
    for _ in range(40):
        row = P.q1("SELECT * FROM designs")
        if row and row["status"] != "review":
            break
        time.sleep(0.05)
    assert row["status"] == "ai_pass" and row["live"] == ""  # beide KIs gruen, noch NICHT live
    assert approve(P, op, row["id"]).status_code == 200
    assert P.q1("SELECT status FROM designs")["status"] == "approved"
    assert "Desert Caravan" in P.app.test_client().get("/designs?kind=worlds").get_data(as_text=True)
    nutzer.post(f"/designs/{row['id']}/use", data={"_csrf": tok(nutzer, f"/designs/{row['id']}")})
    cid = P.q1("SELECT id FROM customers WHERE username='nick'")["id"]
    r = P.app.test_client().get(f"/api/instance-design/c{cid}", headers={"Authorization": "Bearer " + P.IN.design_token(P.IN.instance_key(f"c{cid}"))})
    live = r.get_json()["design"]
    assert live["world"]["buildings"][1]["motion"] == "sway"
    DS.revalidate_for_use(json.dumps(live))  # die Instanz prueft vor jeder Auslieferung noch einmal


@pytest.mark.parametrize("plan,msg", [
    ({"pictures": {"a.png": {"role": "lead"}}, "script": "x"}, "unknown field 'script'"),
    ({"pictures": {"../a.png": {"role": "lead"}}}, "plain file name"),
    ({"pictures": {"a.png": {"role": "king"}}}, "role: one of"),
    ({"pictures": {"a.png": {"role": "building", "motion": "orbit"}}}, "motion: one of none, spin, pulse, sway"),
    ({"pictures": {"a.png": {"role": "scenery", "motion": "spin"}}}, "does not fit role scenery"),
    ({"layout": "city"}, "layout: one of"),
    ({"motion": {"lead": "fly"}}, "motion.lead"),
])
def test_falsche_einstelldatei_klar_abgelehnt(plan, msg):
    with pytest.raises(DS.DesignError) as e:
        DS.parse_plan(json.dumps(plan))
    assert any(msg in p for p in e.value.problems)


def test_datei_fehlt_im_zip_und_kaputtes_json(P):
    k = kunde(P, "anna")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("lead.svg", SVG)
        z.writestr("world.json", json.dumps({"pictures": {"ghost.png": {"role": "team"}}}))
    buf.seek(0)
    h = form(k, act="quick", q_files=(buf, "w.zip")).get_data(as_text=True)
    assert "no picture with this name" in h
    assert "Please fix this" in form(k, act="quick", q_files=(io.BytesIO(b"{nope"), "world.json"), **{}).get_data(as_text=True)
    assert P.q_all("SELECT id FROM designs") == []


def test_ohne_einstelldatei_alles_wie_bisher():
    a = DS.auto_world({"lead.svg": SVG, "team.svg": SVG, "member.svg": SVG, "stage-01-seed.svg": SVG, "stage-02-tree.svg": SVG}, motion=True, name="Forest")
    b = DS.auto_world({"lead.svg": SVG, "team.svg": SVG, "member.svg": SVG, "stage-01-seed.svg": SVG, "stage-02-tree.svg": SVG}, motion=True, name="Forest", plan=None)
    assert a == b and all("motion" not in x for x in a["buildings"])


def test_alte_welten_bleiben_gleich():
    for f in sorted((ROOT / "design-shop" / "catalog").glob("*.json")):
        v = DS.validate(f.read_text(encoding="utf-8"))
        assert all("motion" not in b for b in (v.get("world") or {}).get("buildings", []))


def test_app_bewegt_gebaeude():
    html = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
    assert "anim:['spin','pulse','sway'].includes(b.motion)?'own-'+b.motion:''" in html
    assert '<g class="${it.b.anim||\'\'}"><image href="${it.b.url}"' in html
