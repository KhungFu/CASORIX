"""PNG/WebP/JPEG-Bilder in Welten (Wunsch ABI 2026-12-07) und die Vorlage Ottoman City."""
import base64
import io
import json
from pathlib import Path

import pytest
from PIL import Image

import designs as DS
import design_review as DR

ROOT = Path(__file__).resolve().parents[1]
SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><circle cx="5" cy="5" r="4" fill="#c00"/></svg>'


def _png(w=1200, h=900, fmt="PNG", **kw):
    im = Image.new("RGBA" if fmt != "JPEG" else "RGB", (w, h), (200, 120, 40, 255) if fmt != "JPEG" else (200, 120, 40))
    out = io.BytesIO()
    im.save(out, fmt, **kw)
    return out.getvalue()


def _url(data, kind="png"):
    return f"data:image/{kind};base64," + base64.b64encode(data).decode()


def _design(lead):
    return {"name": "Png World", "colors": {"accent": "#ff6600"}, "world": {"layout": "orbits", "figures": {"lead": lead, "team": SVG, "member": SVG}}}


def test_png_wird_neu_gerechnet_und_verkleinert():
    exif = Image.Exif()
    exif[0x010E] = "secret text"
    src = _png(exif=exif.tobytes(), pnginfo=None)
    v = DS.validate(json.dumps(_design(_url(src))))
    lead = v["world"]["figures"]["lead"]
    assert lead.startswith("data:image/png;base64,")
    data = base64.b64decode(lead.split(",", 1)[1])
    with Image.open(io.BytesIO(data)) as im:
        assert max(im.size) == DS.RASTER_SIDE
        assert not im.info.get("exif") and b"secret" not in data


def test_webp_und_jpeg_werden_png():
    for kind, fmt in (("webp", "WEBP"), ("jpeg", "JPEG")):
        v = DS.validate(_design(_url(_png(64, 64, fmt), kind)))
        assert v["world"]["figures"]["lead"].startswith("data:image/png;base64,")


def test_gleiche_eingabe_gleiches_bild():
    a = DS.validate(_design(_url(_png(300, 300))))["world"]["figures"]["lead"]
    b = DS.validate(_design(a))["world"]["figures"]["lead"]
    assert a == b  # Instanz prueft vor jeder Auslieferung erneut, das Bild aendert sich nicht


@pytest.mark.parametrize("bad", [
    "data:image/png;base64," + base64.b64encode(SVG.encode()).decode(),   # SVG als PNG getarnt
    "data:image/png;base64,iVBORw0KGgoAAAAAAAA=",                         # kaputtes PNG
    "data:image/gif;base64,R0lGODlhAQABAAAAACw=",                         # GIF nicht erlaubt
    "data:text/html;base64,PHNjcmlwdD4=",                                 # kein Bild
    "data:image/png;base64,@@@",                                         # kein base64
])
def test_falsche_bilder_abgelehnt(bad):
    with pytest.raises(DS.DesignError):
        DS.validate(_design(bad))


def test_rasterbilder_nur_in_welten():
    d = _design(SVG)
    d["logo_svg"] = _url(_png(64, 64))
    with pytest.raises(DS.DesignError):
        DS.validate(d)


def test_pixelbombe_abgelehnt(monkeypatch):
    monkeypatch.setattr(DS, "RASTER_PIXELS_MAX", 1000)
    DS._raster_png.cache_clear()
    with pytest.raises(DS.DesignError):
        DS.validate(_design(_url(_png(100, 100))))
    DS._raster_png.cache_clear()


def test_pruef_ki_bekommt_kein_base64():
    v = DS.validate(_design(_url(_png(64, 64))))
    p = DR._prompt(v)
    assert "base64" not in p and "PNG picture" in p


def test_textgrenze_zaehlt_bilder_nicht():
    big = _url(_png(700, 700, "PNG", compress_level=0))
    assert len(big) > DS.MAX_JSON
    assert DS.validate(json.dumps(_design(big)))["world"]["figures"]["lead"].startswith("data:image/png")


def test_nur_hochladen_mit_png():
    w = DS.auto_world({"leitung.png": _png(400, 400), "team.svg": SVG, "mitarbeiter.webp": _png(64, 64, "WEBP")}, layout="orbits")
    assert w["figures"]["lead"].startswith("data:image/png") and w["figures"]["member"].startswith("data:image/png")
    assert w["figures"]["team"].startswith("<svg")


def test_ottoman_city_ist_gemaelde_mit_plaetzen():
    # Wunsch ABI 2026-12-14: die Welt soll aussehen wie das gemalte Referenzbild -> Anordnung "scene"
    v = DS.validate((ROOT / "design-shop" / "catalog" / "ottoman-city.json").read_text(encoding="utf-8"))
    w = v["world"]
    assert w["layout"] == "scene" and w["figures"]["scenery"].startswith("data:image/jpeg;base64,")
    assert len(w["spots"]) >= 10 and all(0 <= s["x"] <= 100 and 0 <= s["y"] <= 100 for s in w["spots"])
    assert len(w["levels"]) == 4 and w["words"]["lead"] == "Palace"


def test_ottoman_city_iso_bleibt():
    v = DS.validate((ROOT / "design-shop" / "catalog" / "ottoman-city-iso.json").read_text(encoding="utf-8"))
    w = v["world"]
    assert w["layout"] == "row" and w["motion"]["messenger"] == "pause"
    assert len(w["levels"]) == 4 and len(w["buildings"]) >= 12


def test_scene_braucht_bild_und_plaetze():
    base = {"name": "Scene Test", "colors": {"bg": "#000000"}, "world": {"layout": "painting",
            "figures": {"lead": SVG, "team": SVG, "member": SVG, "scenery": SVG}, "spots": [{"x": 10, "y": 20}, {"x": 50, "y": 50}]}}
    w = DS.validate(json.dumps(base))["world"]
    assert w["layout"] == "scene" and w["spots"][0] == {"x": 10, "y": 20}
    bad = json.loads(json.dumps(base)); bad["world"]["spots"] = [{"x": 10, "y": 20}]
    with pytest.raises(ValueError):
        DS.validate(json.dumps(bad))
    bad = json.loads(json.dumps(base)); bad["world"]["spots"].append({"x": 120, "y": 5})
    with pytest.raises(ValueError):
        DS.validate(json.dumps(bad))
    bad = json.loads(json.dumps(base)); del bad["world"]["figures"]["scenery"]
    with pytest.raises(ValueError):
        DS.validate(json.dumps(bad))


def test_grosses_gemaelde_wird_jpeg():
    from PIL import Image
    import random
    random.seed(3)
    im = Image.new("RGB", (1800, 1000))
    im.putdata([(random.randrange(256), random.randrange(256), random.randrange(256)) for _ in range(1800 * 1000)])
    b = io.BytesIO(); im.save(b, "PNG")
    out = DS.clean_raster("data:image/png;base64," + base64.b64encode(b.getvalue()).decode(), "scenery", big=True)
    assert out.startswith("data:image/jpeg;base64,")


def test_app_nimmt_png_url_unveraendert():
    html = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
    assert "const svgUrl=s=>/^data:image\\/(png|jpeg);base64," in html


# ---- Portal: Studio-Upload und "Nur hochladen" mit PNG
from test_designs import P, kunde, operator, approve, tok  # noqa: E402,F401
from test_design_studio import form, code_of  # noqa: E402


def test_studio_figur_als_png(P):
    k = kunde(P, "anna")
    d = {"code": json.dumps({"name": "Png City", "colors": {"bg": "#000000"}}), "name": "Png City", "price": "0", "world_shown": "1", "world_on": "1",
         "w_layout": "orbits", "wf_lead": (io.BytesIO(_png(900, 900)), "palace.png"), "wf_team": (io.BytesIO(SVG.encode()), "b.svg"),
         "wf_member": (io.BytesIO(_png(80, 80, "WEBP")), "house.webp")}
    h = form(k, **d).get_data(as_text=True)
    v = code_of(h)
    assert "Please fix this" not in h
    assert v["world"]["figures"]["lead"].startswith("data:image/png;base64,") and v["world"]["figures"]["member"].startswith("data:image/png;base64,")
    assert 'src="data:image/png;base64,' in h  # Vorschau zeigt das PNG


def test_studio_png_getarnt_abgelehnt(P):
    k = kunde(P, "anna")
    d = {"code": json.dumps({"name": "Png City", "colors": {"bg": "#000000"}}), "name": "Png City", "price": "0", "world_shown": "1", "world_on": "1",
         "w_layout": "orbits", "wf_lead": (io.BytesIO(b"<html><script>x()</script></html>"), "palace.png"), "wf_team": (io.BytesIO(SVG.encode()), "b.svg"),
         "wf_member": (io.BytesIO(SVG.encode()), "c.svg")}
    assert "Please fix this" in form(k, **d).get_data(as_text=True)


def test_nur_hochladen_zip_mit_png(P):
    import zipfile
    k = kunde(P, "anna")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("leitung.png", _png(600, 600))
        z.writestr("team.png", _png(300, 300))
        z.writestr("mitarbeiter.jpg", _png(100, 100, "JPEG"))
        z.writestr("kulisse.png", _png(1600, 1000))
    buf.seek(0)
    h = form(k, act="quick", q_layout="orbits", q_files=(buf, "osmanische_stadt.zip")).get_data(as_text=True)
    v = code_of(h)
    assert "Please fix this" not in h
    assert all(v["world"]["figures"][r].startswith("data:image/png") for r in ("lead", "team", "member", "scenery"))
    assert "background_svg" not in v  # App-Hintergrund bleibt SVG
    d = {"code": json.dumps(v), "name": v["name"], "price": "0", "act": "submit"}
    assert "Please fix this" not in form(k, **d).get_data(as_text=True)


def test_innenansicht_eigene_welt_ohne_organigramm():
    """Wunsch ABI 2026-12-07: hineinklicken zeigt die eigene Stadt gross (wachsen zusehen), kein Organigramm daneben."""
    html = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
    i = html.index("function hubInsideOwn(f)")
    body = html[i:html.index("\nfunction ", i + 10)]
    assert "ownFirm(f, true)" in body and "hubOrgChart" not in body
    assert "HUB.world==='eigen' && OWN ? hubInsideOwn(f)" in html


def _noise_png(w, h):
    """Fotoartiges Bild (Rauschen) = als PNG sehr gross, wie KI-Kulissen."""
    import os
    im = Image.frombytes("RGB", (w, h), os.urandom(w * h * 3))
    out = io.BytesIO()
    im.save(out, "PNG")
    return out.getvalue()


def test_fotoartige_kulisse_wird_verkleinert_statt_abgelehnt():
    """Wunsch ABI 2026-12-08: KI-Kulisse 1672x941 war nach dem Neurechnen ueber 1,6 MB und wurde abgelehnt."""
    v = DS.clean_raster(_noise_png(1672, 941), big=True)
    data = base64.b64decode(v.split(",", 1)[1])
    assert len(data) <= DS.RASTER_OUT_MAX
    with Image.open(io.BytesIO(data)) as im:
        # seit 2026-12-14: deckende Gemaelde werden JPEG in voller Groesse statt kleinerem PNG
        assert (im.format == "JPEG" and max(im.size) == 1600) or (max(im.size) < 1600 and max(im.size) >= DS.RASTER_SIDE_MIN)


def _on_white(w=300, h=300, ground=(244, 244, 242)):
    im = Image.new("RGB", (w, h), ground)
    for x in range(80, 220):
        for y in range(60, 240):
            im.putpixel((x, y), (180, 60, 30))
    out = io.BytesIO()
    im.save(out, "PNG")
    return out.getvalue()


def test_gebaeude_auf_weissem_grund_wird_freigestellt():
    with Image.open(io.BytesIO(DS.cut_plain_background(_on_white()))) as im:
        assert im.mode == "RGBA"
        assert im.getpixel((2, 2))[3] == 0 and im.getpixel((150, 150))[3] == 255


def test_bunte_kulisse_bleibt_unveraendert():
    src = _on_white(ground=(30, 90, 160))  # dunkler Grund: kein Freistellen
    assert DS.cut_plain_background(src) == src
    src = _noise_png(64, 64)
    assert DS.cut_plain_background(src) == src


def test_nur_hochladen_ki_stadtpaket(P):
    """Paket wie ABIs Ottoman-City-ZIP 2026-12-08: Bilder auf weissem Grund, Vorschau, JSON-Dateien, Kulisse als Foto."""
    import zipfile
    import portal
    assert portal.QUICK_ZIP_MAX >= 50 * 1024 * 1024
    k = kunde(P, "anna")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("city/README.txt", "hello")
        z.writestr("city/tree.json", "{}")
        z.writestr("city/preview.jpg", _png(400, 300, "JPEG"))
        z.writestr("city/assets/ottoman-palace.png", _on_white())
        z.writestr("city/assets/ottoman-bazaar.png", _on_white())
        z.writestr("city/assets/ottoman-harbor.png", _on_white())
        z.writestr("city/assets/ottoman-city-background.png", _noise_png(1672, 941))
    buf.seek(0)
    h = form(k, act="quick", q_files=(buf, "ottoman_city.zip")).get_data(as_text=True)
    assert "Please fix this" not in h
    w = code_of(h)["world"]
    assert w["layout"] == "row"
    assert all(b["name"] != "Preview" for b in w.get("buildings", []))
    lead = base64.b64decode(w["figures"]["lead"].split(",", 1)[1])
    with Image.open(io.BytesIO(lead)) as im:
        assert im.mode == "RGBA" and im.getpixel((1, 1))[3] == 0  # freigestellt
    assert w["figures"]["team"] != w["figures"]["scenery"]


def test_grosse_welt_mit_echten_bildern_kommt_in_der_pruefung_an(P):
    """Fehler ABI 2026-12-13: Welten mit echten PNGs (Design-JSON mehrere MB) gingen beim Einreichen verloren, weil Werkzeug jedes
    Formular-Textfeld auf 500 KB begrenzt (413). Ablauf: Nur hochladen -> Einreichen im Studio und Einfuegen unter "My designs" -> Betreiber sieht es."""
    import time
    import zipfile
    from test_designs import operator
    k = kunde(P, "anna")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("lead.png", _noise_png(500, 500))
        z.writestr("team.png", _noise_png(400, 400))
        z.writestr("member.png", _noise_png(200, 200))
        z.writestr("background.png", _noise_png(1600, 1000))
    buf.seek(0)
    h = form(k, act="quick", q_name="Big City", q_files=(buf, "big.zip")).get_data(as_text=True)
    v = code_of(h)
    code = json.dumps(v)
    assert len(code) > 1_000_000  # deutlich ueber Werkzeugs 500 KB je Feld
    r = form(k, act="submit", code=code, name=v["name"], price="0")
    assert r.status_code == 200 and "Received." in r.get_data(as_text=True)
    r = k.post("/account/designs", data={"_csrf": tok(k, "/account/designs"), "json": code}, content_type="multipart/form-data")
    assert r.status_code == 200 and "Received." in r.get_data(as_text=True)
    for _ in range(50):  # Pruef-KI laeuft im Hintergrund
        if all(d["status"] == "ai_pass" for d in P.q_all("SELECT status FROM designs")):
            break
        time.sleep(0.05)
    assert [d["status"] for d in P.q_all("SELECT status FROM designs")] == ["ai_pass", "ai_pass"]
    assert "Big City" in k.get("/account/designs").get_data(as_text=True)
    assert "Big City" in operator(P).get("/admin/designs").get_data(as_text=True)


def test_formulargrenze_nur_fuer_designs_gross(P):
    """Die hoehere Feldgrenze oeffnet keine anderen Pfade: dort bleibt 1 MB gesamt (_body_limit)."""
    assert P.DESIGN_FIELD_MAX >= DS.MAX_TOTAL and P.app.config.get("MAX_FORM_MEMORY_SIZE", 500_000) <= 500_000
    k = kunde(P, "anna")
    r = k.post("/account", data={"_csrf": "x", "x": "a" * 2_000_000}, content_type="multipart/form-data")
    assert r.status_code == 413


def test_feldgrenze_anderswo_bleibt_500_kb(P):
    k = kunde(P, "anna")
    r = k.post("/login", data={"_csrf": "x", "user": "a" * 600_000}, content_type="multipart/form-data")
    assert r.status_code == 413


def test_anleitung_im_shop(P):
    """Wunsch ABI 2026-12-13: Musteranleitung im Design-Shop (keine JSON noetig; wenn doch, dann so), Beispiel besteht die echte Pruefung."""
    c = P.app.test_client()
    assert 'href="/designs/guide"' in c.get("/designs").get_data(as_text=True)
    h = c.get("/designs/guide").get_data(as_text=True)
    assert "Do I need a JSON file?" in h and "lead-palace.png" in h and "&#34;layout&#34;: &#34;city&#34;" not in h
    assert "<script" not in h.lower()
    assert "How a world moves and grows" in h and "Not possible yet" in h and "Caravans cross the desert" in h
    for m in set(sum(DS.MOTIONS.values(), ())):
        assert m in h
    for r in DS.FIGURES_NEEDED + ("stage", "messenger", "scenery", "ground"):
        assert f"<b>{r}</b>" in h
    r = c.get("/designs/guide/example.json")
    assert r.status_code == 200 and "attachment" in r.headers["Content-Disposition"]
    v = DS.validate(r.get_data())
    assert v["world"]["layout"] == "row" and len(v["world"]["levels"]) == 3
    k = kunde(P, "anna")
    assert 'href="/designs/guide"' in k.get("/account/designs/studio").get_data(as_text=True)
    assert 'href="/designs/guide"' in k.get("/account/designs").get_data(as_text=True)


def test_nach_bauen_steht_noch_nicht_eingereicht(P):
    """Nach "Build my world" ist die Welt nur Vorschau; die Seite sagt deutlich, dass sie erst mit "Submit to the shop" eingereicht ist."""
    k = kunde(P, "anna")
    h = form(k, act="quick", q_files=(io.BytesIO(SVG.encode()), "lead.svg")).get_data(as_text=True)
    assert "Not submitted yet." in h and P.q_all("SELECT id FROM designs") == []
