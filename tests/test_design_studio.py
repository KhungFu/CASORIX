"""Design-Studio im Portal und Beispiel-Design „Tree“ (Wunsch ABI 2026-12-04: Kunden bauen ihre Welt ohne Code, schreiben die Texte, verkaufen im Shop)."""
import io
import json
import pathlib
import re

import pytest

import designs as DS
from test_designs import P, kunde, operator, approve, tok  # noqa: F401  (Fixture + Hilfen)

ROOT = pathlib.Path(__file__).resolve().parents[1]


def test_alle_katalog_designs_bestehen_die_echte_pruefung():
    files = sorted((ROOT / "design-shop" / "catalog").glob("*.json"))
    assert any(f.name == "tree.json" for f in files)
    for f in files:
        v = DS.validate(f.read_text(encoding="utf-8"))
        assert v["name"]


def test_tree_hat_logo_hintergrund_und_beide_modi():
    v = DS.validate((ROOT / "design-shop" / "catalog" / "tree.json").read_text(encoding="utf-8"))
    assert v["name"] == "Tree" and v["price_cents"] == 0
    assert v["logo_svg"] and v["background_svg"] and v["colors"] and v["colors_light"]
    assert "<text" not in v["logo_svg"] + v["background_svg"]  # keine Schrift im Bild (Pruef-KI B)


def form(c, **kw):
    d = {"_csrf": tok(c, "/account/designs/studio"), "act": "preview"}
    d.update(kw)
    return c.post("/account/designs/studio", data=d, content_type="multipart/form-data")


def code_of(html):
    m = re.search(r'<textarea name="code"[^>]*>(.*?)</textarea>', html, re.S)
    import html as H
    return json.loads(H.unescape(m.group(1)))


def test_studio_nur_angemeldet_und_csrf(P):
    c = P.app.test_client()
    r = c.get("/account/designs/studio")
    assert r.status_code == 302 and "/login" in r.headers["Location"]
    k = kunde(P, "anna")
    assert k.post("/account/designs/studio", data={"act": "preview"}).status_code == 403


def test_studio_startet_mit_tree_und_zeigt_vorschau(P):
    k = kunde(P, "anna")
    r = k.get("/account/designs/studio")
    h = r.get_data(as_text=True)
    assert r.status_code == 200 and "Design studio" in h and "Preview" in h
    assert code_of(h)["name"] == "Tree"
    assert "script-src" not in r.headers["Content-Security-Policy"] and "default-src 'none'" in r.headers["Content-Security-Policy"]
    assert "<script" not in h


def test_studio_texte_preis_farben_uebernehmen(P):
    k = kunde(P, "anna")
    base = code_of(k.get("/account/designs/studio").get_data(as_text=True))
    r = form(k, code=json.dumps(base), name="Harbour Lights", description="A calm harbour at night.", price="4,99", font="serif",
             d_accent="#123456", od_accent=base["colors"]["accent"], l_bg="#fafafa", ol_bg=base["colors_light"]["bg"])
    v = code_of(r.get_data(as_text=True))
    assert v["name"] == "Harbour Lights" and v["description"] == "A calm harbour at night." and v["price_cents"] == 499 and v["font"] == "serif"
    assert v["colors"]["accent"] == "#123456" and v["colors_light"]["bg"] == "#fafafa"
    assert v["colors"]["bg"] == base["colors"]["bg"] and v["logo_svg"] == base["logo_svg"]


def test_studio_unveraenderte_farbe_bleibt_rgba(P):
    k = kunde(P, "anna")
    raw = {"name": "Glass", "colors": {"panel": "rgba(10,20,30,0.5)"}}
    r = form(k, code=json.dumps(raw), name="Glass", price="0", d_panel="#0a141e", od_panel="#0a141e")
    assert code_of(r.get_data(as_text=True))["colors"]["panel"] == "rgba(10,20,30,0.5)"


def test_studio_meldet_fehler_verstaendlich(P):
    k = kunde(P, "anna")
    h = form(k, code="{}", name="x", price="abc").get_data(as_text=True)
    assert "Please fix this" in h and "Price" in h and "name" in h
    h = form(k, act="code", code="{nope").get_data(as_text=True)
    assert "not valid JSON" in h


def test_studio_boeses_svg_wird_abgelehnt(P):
    k = kunde(P, "anna")
    base = code_of(k.get("/account/designs/studio").get_data(as_text=True))
    bad = b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'
    r = form(k, code=json.dumps(base), name="Tree", price="0", logo_file=(io.BytesIO(bad), "x.svg"))
    h = r.get_data(as_text=True)
    assert "Please fix this" in h and "<script>alert" not in h


def test_studio_download_und_einreichen_bis_zum_verkauf(P):
    k = kunde(P, "anna")
    base = code_of(k.get("/account/designs/studio").get_data(as_text=True))
    r = form(k, act="download", code=json.dumps(base), name="My Tree", description="Test", price="2")
    assert r.status_code == 200 and "attachment" in r.headers["Content-Disposition"] and json.loads(r.data)["price_cents"] == 200
    r = form(k, act="submit", code=json.dumps(base), name="My Tree", description="Test", price="2")
    assert "Received" in r.get_data(as_text=True)
    import time
    for _ in range(100):
        row = P.q1("SELECT * FROM designs ORDER BY id DESC LIMIT 1")
        if row["status"] != "review":
            break
        time.sleep(0.02)
    assert row["status"] == "ai_pass" and row["price"] == 200 and row["name"] == "My Tree"
    approve(P, operator(P), row["id"])
    shop = P.app.test_client().get(f"/designs/{row['id']}").get_data(as_text=True)
    assert "My Tree" in shop and "2,00" in shop


def test_studio_vorlage_wechseln(P):
    k = kunde(P, "anna")
    h = k.post("/account/designs/studio", data={"_csrf": tok(k, "/account/designs/studio"), "act": "start", "tpl": "desert-atelier"}).get_data(as_text=True)
    assert code_of(h)["name"] == "Desert Atelier"
    h = k.post("/account/designs/studio", data={"_csrf": tok(k, "/account/designs/studio"), "act": "start", "tpl": "../../etc"}).get_data(as_text=True)
    assert code_of(h)["name"] == "My world"


# ---------- Welt-Paket (Wunsch ABI 2026-12-04: Welt nur aus Daten, kein Code) ----------
SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><circle cx="5" cy="5" r="4" fill="#3f8a2e"/></svg>'


def welt(**kw):
    w = {"layout": "orbits", "figures": {"lead": SVG, "team": SVG, "member": SVG}, "motion": {"team": "orbit"}, "words": {"world": "Forest", "team": "Branch"}}
    w.update(kw)
    return {"name": "World Test", "world": w}


def test_welt_gut_und_in_css_for():
    v = DS.validate(welt())
    assert v["world"]["layout"] == "circle" and v["world"]["words"]["world"] == "Forest"
    assert DS.css_for(v)["world"]["figures"]["lead"] == SVG
    assert DS.css_for(DS.validate({"name": "Plain", "colors": {"bg": "#000"}}))["world"] is None


def test_welt_allein_reicht_als_design():
    assert DS.validate(welt())["name"] == "World Test"


@pytest.mark.parametrize("patch,word", [
    ({"layout": "spiral"}, "layout"),
    ({"figures": {"lead": SVG, "team": SVG}}, "member"),
    ({"figures": {"lead": SVG, "team": SVG, "member": '<svg xmlns="http://www.w3.org/2000/svg"><script>x()</script></svg>'}}, "not allowed"),
    ({"figures": {"lead": SVG, "team": SVG, "member": SVG, "boss": SVG}}, "boss"),
    ({"motion": {"team": "explode"}}, "motion.team"),
    ({"motion": {"camera": "spin"}}, "camera"),
    ({"words": {"team": "visit https://evil.example"}}, "words.team"),
    ({"words": {"team": "<b>x</b>"}}, "words.team"),
    ({"words": {"team": "x" * 25}}, "words.team"),
    ({"code": "alert(1)"}, "code"),
])
def test_welt_regeln(patch, word):
    with pytest.raises(DS.DesignError) as e:
        DS.validate(welt(**patch))
    assert any(word in p for p in e.value.problems)


def test_tree_bringt_eine_welt_mit():
    v = DS.validate((ROOT / "design-shop" / "catalog" / "tree.json").read_text(encoding="utf-8"))
    w = v["world"]
    assert w["layout"] == "tree" and set(w["figures"]) == {"lead", "team", "member", "messenger", "scenery"}
    assert w["words"]["company"] == "Tree" and w["words"]["member"] == "Leaf"


def test_studio_welt_bauen_und_vorschau(P):
    k = kunde(P, "anna")
    r = form(k, act="start", tpl="")
    base = code_of(form(k, code=json.dumps({"name": "Blank", "colors": {"bg": "#000000"}}), name="Star Garden", price="0").get_data(as_text=True))
    d = {"code": json.dumps(base), "name": "Star Garden", "price": "0", "world_shown": "1", "world_on": "1", "w_layout": "network",
         "wm_team": "pulse", "wm_member": "none", "wm_lead": "spin", "wm_messenger": "travel", "ww_world": "Star Garden", "ww_team": "Planet",
         "wf_lead": (io.BytesIO(SVG.encode()), "a.svg"), "wf_team": (io.BytesIO(SVG.encode()), "b.svg"), "wf_member": (io.BytesIO(SVG.encode()), "c.svg")}
    h = form(k, **d).get_data(as_text=True)
    v = code_of(h)
    assert v["world"]["layout"] == "network" and v["world"]["motion"]["team"] == "pulse" and v["world"]["words"]["team"] == "Planet"
    assert "Please fix this" not in h and "<h3>Star Garden</h3>" in h and "data:image/svg+xml;base64," in h
    # Welt ausschalten entfernt sie wieder
    h = form(k, code=json.dumps(v), name="Star Garden", price="0", world_shown="1").get_data(as_text=True)
    assert "world" not in code_of(h)


def test_studio_welt_ohne_bilder_meldet_was_fehlt(P):
    k = kunde(P, "anna")
    h = form(k, code=json.dumps({"name": "Blank", "colors": {"bg": "#000000"}}), name="Blank", price="0", world_shown="1", world_on="1", w_layout="tree").get_data(as_text=True)
    assert "Please fix this" in h and "world.figures.lead" in h


def test_instanz_liefert_welt_aus(monkeypatch):
    v = DS.validate(welt())
    assert DS.revalidate_for_use(json.dumps(v))["world"]["layout"] == "circle"  # alte Namen werden zum einen Begriff


def test_oberflaeche_zeichnet_eigene_welt_sicher():
    h = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
    assert "eigen:()=>hubOwn()" in h and "ownSet(d&&d.world, d&&d.name)" in h
    js = h[h.index("let OWN=null"):h.index("/* Molekül-Welt")]
    assert "innerHTML" not in js and "requestAnimationFrame" not in js
    assert "b.textContent=" in js  # Menuename aus Kundentext nie als HTML
    assert "esc(ownWord(" in js and "<image href=" in js


# ---------- Wachstum nach Punkten (Wunsch ABI 2026-12-04: Hafenwelt, Setzling -> Wald) ----------
def bau(**kw):
    b = {"name": "Warehouse", "points": 300, "place": "front", "size": "m", "count": 2, "figure": SVG}
    b.update(kw)
    return b


def test_stufen_und_gebaeude_gut():
    v = DS.validate(welt(layout="harbour", levels=[{"name": "Small harbour", "points": 0, "figure": SVG}, {"name": "Trading town", "points": "300"}],
                         buildings=[bau(), bau(name="Shipyard", place="left", size="l", count=1, sectors=["software", "software"])]))
    w = v["world"]
    assert w["layout"] == "row" and w["levels"][1] == {"name": "Trading town", "points": 300} and w["levels"][0]["figure"] == SVG
    assert w["buildings"][0]["count"] == 2 and w["buildings"][1]["sectors"] == ["software"] and w["buildings"][0]["sectors"] == []
    assert DS.css_for(v)["world"]["buildings"][1]["place"] == "left"
    assert "levels" not in DS.validate(welt())["world"] and "buildings" not in DS.validate(welt())["world"]


@pytest.mark.parametrize("patch,word", [
    ({"levels": [{"name": "A", "points": 300}, {"name": "B", "points": 100}]}, "more points"),
    ({"levels": [{"name": "A", "points": -1}]}, "levels[0].points"),
    ({"levels": [{"name": "A", "points": 0, "color": "red"}]}, "levels[0]"),
    ({"levels": [{"name": "A", "points": 0, "figure": '<svg xmlns="http://www.w3.org/2000/svg"><script>x()</script></svg>'}]}, "levels[0].figure"),
    ({"levels": [{"name": "x", "points": i} for i in range(7)]}, "at most 6"),
    ({"buildings": [bau(place="moon")]}, "place"),
    ({"buildings": [bau(size="xxl")]}, "size"),
    ({"buildings": [bau(count=9)]}, "count"),
    ({"buildings": [bau(sectors=["crypto"])]}, "sectors"),
    ({"buildings": [bau(x=1, y=2)]}, "unknown field"),
    ({"buildings": [bau(name="see www.evil.com")]}, "name"),
    ({"buildings": [bau(figure="")]}, "figure"),
    ({"buildings": [bau() for _ in range(33)]}, "at most 32"),
    ({"motion": {"messenger": "explode"}}, "messenger"),
])
def test_wachstum_regeln(patch, word):
    with pytest.raises(DS.DesignError) as e:
        DS.validate(welt(**patch))
    assert any(word in p for p in e.value.problems)


def test_hafen_und_baum_wachsen_mit_punkten():
    h = DS.validate((ROOT / "design-shop" / "catalog" / "harbour.json").read_text(encoding="utf-8"))["world"]
    assert h["layout"] == "row" and h["motion"]["messenger"] == "pause" and "ground" in h["figures"]
    assert [x["name"] for x in h["levels"]] == ["Small harbour", "Trading town", "Large harbour", "Sea metropolis"]
    assert any(b["sectors"] for b in h["buildings"]) and {b["place"] for b in h["buildings"]} >= {"edge", "front", "back", "ring"}
    t = DS.validate((ROOT / "design-shop" / "catalog" / "tree.json").read_text(encoding="utf-8"))["world"]
    assert t["levels"][0]["name"] == "Seedling" and t["levels"][0]["figure"] and t["levels"][-1]["name"] == "Forest"
    assert len(t["buildings"]) >= 10


def test_studio_stufen_und_gebaeude(P):
    k = kunde(P, "anna")
    base = code_of(form(k, act="start", tpl="harbour").get_data(as_text=True))
    assert base["world"]["layout"] == "row"
    n = len(base["world"]["buildings"])
    d = {"code": json.dumps(base), "name": base["name"], "price": "0", "world_shown": "1", "world_on": "1", "w_layout": "row",
         "wm_messenger": "pause", "growth_shown": "1", "b_rows": str(n + 1),
         "lv_name_0": "Fishing village", "lv_pts_0": "0", "lv_name_1": "Port", "lv_pts_1": "500",
         "b_del_0": "1", f"b_name_{n}": "Tavern", f"b_pts_{n}": "50", f"b_place_{n}": "back", f"b_size_{n}": "small", f"b_count_{n}": "1",
         f"b_sec_{n}": "media", f"b_fig_{n}": (io.BytesIO(SVG.encode()), "t.svg")}
    for i, b in enumerate(base["world"]["buildings"]):  # bestehende Zeilen wie im Formular
        d.update({f"b_name_{i}": b["name"], f"b_pts_{i}": str(b["points"]), f"b_place_{i}": b["place"], f"b_size_{i}": b["size"], f"b_count_{i}": str(b["count"])})
    h = form(k, **d).get_data(as_text=True)
    w = code_of(h)["world"]
    assert "Please fix this" not in h and "Growth with points" in h
    assert [x["name"] for x in w["levels"]] == ["Fishing village", "Port"]
    assert len(w["buildings"]) == n and w["buildings"][0]["name"] != "Wooden pier"  # erste Zeile entfernt, neue dazu
    assert w["buildings"][-1] == {"name": "Tavern", "points": 50, "place": "back", "size": "small", "count": 1, "sectors": ["media"], "figure": SVG}


def test_oberflaeche_waechst_nach_punkten():
    h = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
    js = h[h.index("let OWN=null"):h.index("/* Molekül-Welt")]
    assert "'harbour'" in js and "function ownBuilt(f)" in js and "pts>=b.points" in js
    assert "Math.random" not in js  # gleiche Punkte = gleiche Stadt
    assert "own-build" in js and "localStorage" in js and "hs-ownbuilt:" in js
    assert "dock:mm==='dock'" in js and "own-cargo" in js
    assert "const D=m.dock||0" in h and "function ownCard(f)" in h and "never your team" in h


def test_role_img_erlaubt_sonst_nichts():
    assert DS.clean_svg('<svg xmlns="http://www.w3.org/2000/svg" role="img"><title>x</title><circle r="2"/></svg>')
    with pytest.raises(DS.DesignError):
        DS.clean_svg('<svg xmlns="http://www.w3.org/2000/svg" role="button"><circle r="2"/></svg>')


# ---------- "Nur hochladen" (Wunsch ABI 2026-12-04: Laien laden nur hoch, Hyperstead macht den Rest) ----------
def _svgs():
    return {n: SVG.replace("#3f8a2e", c) for n, c in (("leitung.svg", "#111111"), ("team.svg", "#222222"), ("mitarbeiter.svg", "#333333"),
            ("bote-vogel.svg", "#444444"), ("bote-fuchs.svg", "#555555"), ("kulisse-wald-16-10.svg", "#666666"),
            ("wachstum-01-setzling.svg", "#777777"), ("wachstum-02-jungbaum.svg", "#888888"), ("wachstum-03-alter-baum.svg", "#999999"))}


def test_auto_welt_ordnet_nach_dateinamen():
    f = _svgs()
    w = DS.auto_world(f, motion=True, name="Ecosystem")
    assert w["figures"]["lead"] == f["leitung.svg"] and w["figures"]["member"] == f["mitarbeiter.svg"]
    assert w["figures"]["messenger"] == f["bote-vogel.svg"] and w["figures"]["scenery"] == f["kulisse-wald-16-10.svg"]
    assert [x["name"] for x in w["levels"]] == ["Setzling", "Jungbaum", "Alter baum", "Full grown"]
    assert [x["points"] for x in w["levels"]] == [0, 100, 300, 700] and "figure" not in w["levels"][-1]
    assert any(b["name"] == "Fuchs" for b in w["buildings"]) and w["layout"] == "tree" and w["motion"]["team"] == "sway"
    assert DS.auto_world(f, motion=True, name="Ecosystem") == w  # gleiche Dateien = gleiche Welt
    ruhig = DS.auto_world(f, motion=False)
    assert set(ruhig["motion"].values()) == {"none"}


def test_auto_welt_ein_bild_reicht_und_hafen_erkannt():
    w = DS.auto_world({"irgendwas.svg": SVG}, motion=True)
    assert w["figures"]["lead"] == w["figures"]["team"] == w["figures"]["member"] == SVG
    h = DS.auto_world({"lighthouse.svg": SVG, "ship.svg": SVG}, motion=True)
    assert h["layout"] == "row" and h["motion"]["messenger"] == "pause"
    with pytest.raises(DS.DesignError):
        DS.auto_world({})
    with pytest.raises(DS.DesignError):
        DS.auto_world({"lead.svg": '<svg xmlns="http://www.w3.org/2000/svg"><script>x()</script></svg>'})


def test_studio_nur_hochladen_mit_zip(P):
    import zipfile
    k = kunde(P, "anna")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for n, s in _svgs().items():
            z.writestr("assets/" + n, s)
        z.writestr("../evil.svg", SVG)            # Pfad wird ignoriert, nur der Name zaehlt
        z.writestr("readme.txt", "hello")          # keine SVG -> ausgelassen
        z.writestr("__MACOSX/._team.svg", "x")
    buf.seek(0)
    h = form(k, act="quick", q_motion="1", q_files=(buf, "hyperstead_oekosystem.zip")).get_data(as_text=True)
    v = code_of(h)
    assert "Please fix this" not in h and v["name"] == "hyperstead oekosystem"
    assert v["world"]["layout"] == "tree" and len(v["world"]["levels"]) == 4 and v["background_svg"]
    assert "Growth with points" in h and "The easy way" in h
    # einreichen geht direkt weiter wie immer
    d = {"code": json.dumps(v), "name": v["name"], "price": "0", "act": "submit"}
    assert "Please fix this" not in form(k, **d).get_data(as_text=True)


def test_studio_nur_hochladen_ohne_bewegung_und_kaputtes_zip(P):
    k = kunde(P, "anna")
    h = form(k, act="quick", q_name="Calm Garden", q_files=(io.BytesIO(SVG.encode()), "lead.svg")).get_data(as_text=True)
    v = code_of(h)
    assert v["name"] == "Calm Garden" and set(v["world"]["motion"].values()) == {"none"}
    h = form(k, act="quick", q_motion="1", q_files=(io.BytesIO(b"not a zip"), "x.zip")).get_data(as_text=True)
    assert "cannot be opened" in h
