"""Welten vom eigenen Agenten (Wunsch ABI 2026-12-15): world.json kennt Plaetze (spots) fuer gemalte Welten (Anordnung scene),
und das Werkzeug world_package prueft einen Ordner mit denselben Regeln wie das Portal und packt ihn als ZIP."""
import io
import json
import zipfile

from PIL import Image

import agent_tools as T
import designs as DS
from test_designs import P, kunde  # noqa: F401
from test_design_studio import form, code_of

SPOTS = [{"x": 50, "y": 40}, {"x": 20, "y": 62}, {"x": 80, "y": 55}]
PLAN = {"name": "Medieval Town", "layout": "scene", "spots": SPOTS,
        "words": {"company": "Town", "lead": "Castle", "messenger": "Ox cart"},
        "pictures": {"background-medieval.png": {"role": "scenery"}, "lead-castle.png": {"role": "lead", "motion": "pulse"},
                     "team-guild.png": {"role": "team"}, "member-house.png": {"role": "member"},
                     "messenger-oxcart.png": {"role": "messenger", "motion": "pause"},
                     "stage-01-hamlet.png": {"role": "stage", "name": "Hamlet", "points": 0},
                     "stage-02-village.png": {"role": "stage", "name": "Village", "points": 300},
                     "mill.png": {"role": "building", "name": "Mill", "points": 300, "place": "edge", "size": "medium", "count": 1, "motion": "spin"}}}


def _png(path, big=False, color=(150, 90, 40)):
    w, h = (1600, 900) if big else (300, 300)
    im = Image.new("RGB", (w, h), "white")
    im.paste(color, (w // 4, h // 4, w * 3 // 4, h * 3 // 4))
    im.save(path, "PNG")


def _folder(tmp_path, plan=PLAN, name="world-medieval"):
    d = tmp_path / "output" / name
    d.mkdir(parents=True)
    for i, fn in enumerate(plan["pictures"]):
        _png(d / fn, big=fn.startswith("background"), color=(100 + i * 15, 90, 40))
    (d / "world.json").write_text(json.dumps(plan), encoding="utf-8")
    return d


def test_world_json_nimmt_plaetze():
    notes = []
    p = DS.parse_plan(json.dumps({"places": SPOTS + [{"x": "a", "y": 2}, {"x": 120, "y": 5}], "pictures": {}}), notes)
    assert p["spots"] == [{"x": float(s["x"]), "y": float(s["y"])} for s in SPOTS]
    assert any("read 'places' as 'spots'" in n for n in notes) and sum("Left out." in n for n in notes) == 2


def test_plaetze_ohne_anordnung_ergeben_gemalte_welt(tmp_path):
    plan = dict(PLAN)
    plan.pop("layout")
    d = _folder(tmp_path, plan)
    files = {f.name: f.read_bytes() for f in d.iterdir() if f.suffix == ".png"}
    w = DS.auto_world(files, plan=DS.parse_plan(json.dumps(plan)))
    assert w["layout"] == "scene" and len(w["spots"]) == 3 and w["figures"]["scenery"]


def test_paket_wird_geprueft_und_gepackt(tmp_path):
    _folder(tmp_path)
    out, made = T.run_tool({"tool": "world_package", "folder": "output/world-medieval"}, tmp_path, {"write_files": True})
    assert made == "output/world-medieval.zip", out
    assert "Layout: scene" in out and "stages: 2" in out and "buildings: 1" in out and "spots: 3" in out
    with zipfile.ZipFile(tmp_path / made) as z:
        assert sorted(z.namelist()) == sorted(["world.json", *PLAN["pictures"]])
        assert json.loads(z.read("world.json")) == PLAN


def test_fehler_gehen_an_den_agenten_zurueck(tmp_path):
    bad = {**PLAN, "spots": SPOTS[:1]}
    _folder(tmp_path, bad, "eins")
    perms = {"write_files": True}
    out, made = T.run_tool({"tool": "world_package", "folder": "output/eins"}, tmp_path, perms)
    assert out.startswith("ERROR: The world does not pass the portal checks") and "spots" in out and made is None
    assert not (tmp_path / "output" / "eins.zip").exists()
    assert T.run_tool({"tool": "world_package", "folder": "../x"}, tmp_path, perms)[0] == "ERROR: Path is outside the project folder"
    (tmp_path / "input" / "w").mkdir(parents=True)
    assert "input/" in T.run_tool({"tool": "world_package", "folder": "input/w"}, tmp_path, perms)[0]
    assert "not allowed" in T.run_tool({"tool": "world_package", "folder": "output/eins"}, tmp_path, {})[0]


def test_paket_laeuft_durch_das_portal(P, tmp_path):
    _folder(tmp_path)
    T.run_tool({"tool": "world_package", "folder": "output/world-medieval"}, tmp_path, {"write_files": True})
    data = (tmp_path / "output" / "world-medieval.zip").read_bytes()
    h = form(kunde(P, "mia"), act="quick", q_motion="1", q_files=(io.BytesIO(data), "world-medieval.zip")).get_data(as_text=True)
    assert "Please fix this" not in h
    w = code_of(h)["world"]
    assert w["layout"] == "scene" and w["spots"] == [{"x": float(s["x"]), "y": float(s["y"])} for s in SPOTS]
    assert w["words"]["messenger"] == "Ox cart" and [lv["name"] for lv in w["levels"]] == ["Hamlet", "Village"]
