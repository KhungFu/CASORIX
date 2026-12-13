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
    assert v["name"] == "Desert Caravan" and w["layout"] == "row"
    assert w["motion"] == {"lead": "pulse", "team": "sway", "member": "circle", "messenger": "pause"}
    assert [(l["name"], l["points"]) for l in w["levels"]] == [("Spring", 0), ("Pond", 100), ("Oasis", 300)]  # genau wie in der Datei, kein „Capital“
    assert [(b["name"], b["points"], b["place"], b["count"], b.get("motion")) for b in w["buildings"]] == [("Market", 700, "back", 1, None), ("Palm", 100, "left", 3, "sway")]
    assert w["words"]["messenger"] == "Caravan" and w["figures"]["scenery"] and w["figures"]["ground"]
    assert 'name="b_motion_1"' in h  # im Studio weiter bearbeitbar
    # Einreichen ueber das Studio (wie ein Kunde), Bewegung des Gebaeudes bleibt beim Bearbeiten erhalten
    d = {"code": json.dumps(v), "name": v["name"], "price": "0", "act": "submit", "world_shown": "1", "world_on": "1", "growth_shown": "1",
         "w_layout": "row", "b_rows": "2", "b_name_0": "Market", "b_pts_0": "700", "b_place_0": "back", "b_size_0": "large", "b_count_0": "1",
         "b_name_1": "Palm", "b_pts_1": "100", "b_place_1": "left", "b_size_1": "small", "b_count_1": "3", "b_motion_1": "sway",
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


L = {"pictures": {"a.png": {"role": "lead"}}}


@pytest.mark.parametrize("plan,note,out", [
    ({"pictures": {"a.png": {"role": "lead"}}, "script": "x"}, "'script' was left out", L),
    ({"pictures": {"../a.png": {"role": "lead"}}}, "only the file name counts", L),
    ({"pictures": {"a.png": {"role": "wizard"}}}, "role 'wizard' is unknown", {}),
    ({"pictures": {"a.png": {"role": "building", "motion": "circle"}}}, "not possible for building", {"pictures": {"a.png": {"role": "building"}}}),
    ({"pictures": {"a.png": {"role": "scenery", "motion": "spin"}}}, "does not fit role scenery", {"pictures": {"a.png": {"role": "scenery"}}}),
    ({"layout": "spiral"}, "Hyperstead chooses one", {}),
    ({"motion": {"lead": "explode"}}, "motion.lead", {"motion": {}}),
])
def test_unbekanntes_wird_weggelassen_mit_hinweis(plan, note, out):
    """Fuer Laien (Wunsch ABI 2026-12-13): nichts Unbekanntes landet in der Welt, aber die Datei wird nicht abgelehnt; der Hinweis sagt, was passiert ist."""
    notes = []
    assert DS.parse_plan(json.dumps(plan), notes) == out
    assert any(note in n for n in notes), notes


def test_kaputte_datei_bleibt_fehler():
    for bad in (b"{nope", b"[1, 2]", b"\xff\xfe", b"{" + b" " * DS.PLAN_MAX + b"}"):
        with pytest.raises(DS.DesignError):
            DS.parse_plan(bad)


def test_andere_woerter_eindeutig_zugeordnet():
    """Datei wie im Screenshot von ABI (2026-12-13, von ChatGPT): assets, palette, layout city, Bote als Karawane, activity, city_growth."""
    plan = {"world_name": "Oasis", "layout": "city", "palette": {"sand": "#e0c080"}, "motion": {"messenger": "caravan", "activity": "high", "city_growth": "fast",
            "boss": "glow", "houses": "wave"}, "assets": [{"file": "assets/Palace.PNG", "type": "main"}, {"path": "img/tent.png", "role": "quarter"},
            {"file": "camel.png", "role": "worker", "animation": "orbit"}, {"file": "well.png", "role": "decoration", "position": "water", "size": "big", "unlock_at": "300"}]}
    notes = []
    out = DS.parse_plan(json.dumps(plan), notes)
    assert out["layout"] == "grid" and out["name"] == "Oasis"
    assert out["motion"] == {"messenger": "travel", "lead": "pulse"}
    assert out["pictures"] == {"Palace.PNG": {"role": "lead"}, "tent.png": {"role": "team"}, "camel.png": {"role": "member", "motion": "circle"},
                               "well.png": {"role": "building", "place": "edge", "size": "large", "points": 300}}
    txt = " | ".join(notes)
    for x in ("read 'assets' as 'pictures'", "'palette' was left out: colours and font are chosen in the studio", "layout 'city' means 'grid'",
              "motion.activity was left out", "motion.city_growth was left out", "read 'caravan' as 'travel'"):
        assert x in txt, x
    w = DS.auto_world({"Palace.png": SVG, "tent.png": SVG, "camel.png": SVG, "well.png": SVG}, plan=out, notes=notes)  # gross/klein egal
    assert w["layout"] == "grid" and w["motion"]["messenger"] == "travel" and w["buildings"][0]["place"] == "edge"


def test_begriffe_eindeutig():
    """Jedes andere Wort fuehrt zu genau EINEM gueltigen Begriff und ist selbst kein Begriff derselben Art."""
    for kind, syn in DS.SYNONYMS.items():
        for k, v in syn.items():
            assert v in DS.CANON[kind], (kind, k, v)
            assert k not in DS.CANON[kind], (kind, k)
            assert DS.term(kind, k) == v
    for kind, canon in DS.CANON.items():
        for c in canon:
            assert DS.term(kind, c) == c and DS.term(kind, c.upper()) == c
    for r, ms in DS.MOTIONS.items():
        assert r in DS.ROLES and set(ms) <= set(DS.MOTION_TXT)
    assert set(DS.BUILD_MOTIONS) <= set(DS.MOTION_TXT) and set(DS.FIGURES) <= set(DS.ROLES)


def test_alte_namen_gelten_weiter():
    """Gespeicherte Welten mit den alten Namen (orbits, harbour, orbit, dock, water, s/m/l) werden beim Pruefen auf die Begriffe umgestellt."""
    w = {"layout": "harbour", "figures": {"lead": SVG, "team": SVG, "member": SVG}, "motion": {"team": "orbit", "messenger": "dock"},
         "buildings": [{"name": "Pier", "points": 0, "place": "water", "size": "l", "figure": SVG}]}
    v = DS.validate({"name": "Old World", "world": w})["world"]
    assert v["layout"] == "row" and v["motion"] == {"team": "circle", "messenger": "pause"} and v["buildings"][0]["place"] == "edge" and v["buildings"][0]["size"] == "large"
    assert DS.validate({"name": "Old World", "world": dict(w, layout="orbits")})["world"]["layout"] == "circle"


def test_anleitung_zeigt_die_begriffe(P):
    h = P.app.test_client().get("/designs/guide").get_data(as_text=True)
    assert 'id="terms"' in h and 'href="#terms"' in h
    for kind in ("layout", "role", "place", "size", "word"):
        for c in DS.CANON[kind]:
            assert f"<code>{c}</code>" in h, c
    for m in DS.MOTION_TXT:
        assert f"<code>{m}</code>" in h
    for old in ("<td><code>orbits</code>", "<td><code>harbour</code>", "<code>dock</code> so", "size s/m/l", "<code>orbit</code>;"):
        assert old not in h


def test_studio_zeigt_wie_gelesen_wurde(P):
    k = kunde(P, "lena")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for fn in ("palace.png", "tent.png", "camel.png"):
            z.writestr("assets/" + fn, _png((200, 100, 50, 255)))
        z.writestr("world.json", json.dumps({"layout": "city", "palette": ["#fff"], "assets": {"assets/palace.png": {"type": "main"}}, "motion": {"messenger": "caravan"}}))
    buf.seek(0)
    h = form(k, act="quick", q_motion="1", q_files=(buf, "oasis.zip")).get_data(as_text=True)
    assert "Please fix this" not in h and "How Hyperstead read your settings file" in h and "layout &#x27;city&#x27; means &#x27;grid&#x27;" in h
    assert code_of(h)["world"]["layout"] == "grid"


def test_datei_fehlt_im_zip_und_kaputtes_json(P):
    k = kunde(P, "anna")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("lead.svg", SVG)
        z.writestr("world.json", json.dumps({"pictures": {"ghost.png": {"role": "team"}}}))
    buf.seek(0)
    h = form(k, act="quick", q_files=(buf, "w.zip")).get_data(as_text=True)
    assert "no picture with this name" in h and "How Hyperstead read your settings file" in h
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
