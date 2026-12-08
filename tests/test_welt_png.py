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


def test_ottoman_city_stadt_am_wasser():
    v = DS.validate((ROOT / "design-shop" / "catalog" / "ottoman-city.json").read_text(encoding="utf-8"))
    w = v["world"]
    assert w["layout"] == "harbour" and w["motion"]["messenger"] == "dock"
    assert len(w["levels"]) == 4 and len(w["buildings"]) >= 12
    assert w["words"]["lead"] == "Palace"


def test_app_nimmt_png_url_unveraendert():
    html = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
    assert "const svgUrl=s=>/^data:image\\/png;base64," in html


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
        assert max(im.size) < 1600 and max(im.size) >= DS.RASTER_SIDE_MIN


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
    assert w["layout"] == "harbour"
    assert all(b["name"] != "Preview" for b in w.get("buildings", []))
    lead = base64.b64decode(w["figures"]["lead"].split(",", 1)[1])
    with Image.open(io.BytesIO(lead)) as im:
        assert im.mode == "RGBA" and im.getpixel((1, 1))[3] == 0  # freigestellt
    assert w["figures"]["team"] != w["figures"]["scenery"]
