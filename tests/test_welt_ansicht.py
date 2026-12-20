"""Drehen/Neigen eigener Welten nur mit Haken beim Einreichen, Zoom immer an (Wunsch ABI 2026-12-19)."""
import io
import json
from pathlib import Path

import pytest

import designs as DS
from test_designs import P, kunde  # noqa: F401
from test_design_studio import form, code_of, _svgs, SVG

ROOT = Path(__file__).resolve().parents[1]


def _welt(**extra):
    w = {"layout": "grid", "figures": {"lead": SVG, "team": SVG, "member": SVG}}
    w.update(extra)
    return w


def test_view_standard_aus_und_nur_eingeschaltete_bleiben():
    assert "view" not in DS.clean_world(_welt())
    assert "view" not in DS.clean_world(_welt(view={"rotate": False, "tilt": False}))
    assert DS.clean_world(_welt(view={"rotate": True, "tilt": False}))["view"] == {"rotate": True}
    assert DS.clean_world(_welt(view={"rotate": True, "tilt": True}))["view"] == {"rotate": True, "tilt": True}


def test_view_zoom_ist_keine_option_alte_werte_laufen_weiter():
    assert "view" not in DS.clean_world(_welt(view={"zoom": False}))
    assert DS.clean_world(_welt(view={"zoom": True, "tilt": True}))["view"] == {"tilt": True}


def test_view_streng_bei_unbekanntem():
    with pytest.raises(DS.DesignError):
        DS.clean_world(_welt(view={"fly": True}))
    with pytest.raises(DS.DesignError):
        DS.clean_world(_welt(view={"rotate": "yes"}))
    with pytest.raises(DS.DesignError):
        DS.clean_world(_welt(view=["rotate"]))


def test_world_json_view_nachsichtig():
    notes = []
    p = DS.parse_plan(json.dumps({"camera": {"turn": "yes", "zoom": True, "tilt": False}, "zoom": True, "pictures": {}}), notes)
    assert p["view"] == {"rotate": True}
    assert any("zoom" in n and "always on" in n for n in notes)
    w = DS.auto_world(_svgs(), plan=p)
    assert w["view"] == {"rotate": True}


def test_auto_welt_ohne_haken_gerade():
    f = _svgs()
    assert "view" not in DS.auto_world(f)
    assert DS.auto_world(f, rotate=True)["view"] == {"rotate": True}
    assert DS.auto_world(f, tilt=True)["view"] == {"tilt": True}


def test_studio_nur_hochladen_haken(P):
    k = kunde(P, "vera")
    h = form(k, act="quick", q_files=(io.BytesIO(SVG.encode()), "lead.svg")).get_data(as_text=True)
    assert 'name="q_rotate"' in h and 'name="q_tilt"' in h and "Zooming in and out always works" in h
    assert 'name="q_rotate" value="1" checked' not in h  # Standard aus
    assert "view" not in code_of(h)["world"]
    h = form(k, act="quick", q_tilt="1", q_files=(io.BytesIO(SVG.encode()), "lead.svg")).get_data(as_text=True)
    assert code_of(h)["world"]["view"] == {"tilt": True}


def test_studio_abschnitt_10_haken(P):
    k = kunde(P, "vera")
    v = code_of(form(k, act="quick", q_files=(io.BytesIO(SVG.encode()), "lead.svg")).get_data(as_text=True))
    d = {"code": json.dumps(v), "name": v["name"], "price": "0", "world_shown": "1", "world_on": "1", "w_layout": "grid", "wv_rotate": "1"}
    h = form(k, **d).get_data(as_text=True)
    assert code_of(h)["world"]["view"] == {"rotate": True}
    assert 'name="wv_rotate" value="1" style="width:auto" checked' in h and 'name="wv_tilt" value="1" style="width:auto">' in h
    d.pop("wv_rotate")
    assert "view" not in code_of(form(k, **d).get_data(as_text=True))["world"]


def test_app_dreht_eigene_welt_nur_mit_erlaubnis():
    html = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
    assert "function hubCamAllow()" in html and "HUB.world!=='eigen'" in html
    assert "OWN.view={rotate:!!(w.view&&w.view.rotate===true), tilt:!!(w.view&&w.view.tilt===true)}" in html
    assert "if(!al.rot) dr=0; if(!al.tilt) dt=0;" in html
    assert "#app.view-hub.cam-norot .zoom #hRotL" in html


def test_anleitung_nennt_view():
    h = (ROOT / "docs" / "welt-schema.md").read_text(encoding="utf-8")
    assert "`view`" in h and "Zoomen geht immer" in h
