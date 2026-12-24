"""Higgsfield-Modelle je Firma (Wunsch ABI 2026-12-24): Verzeichnis, Auswahl, Anfrage je Modell. Gegen simulierte API, kein echter Schluessel."""
import json

import pytest

import agent_tools as T
import higgsfield_modelle as HF
import video_providers as VP
from conftest import A, client, make_agent, make_project  # noqa: F401
from test_video_providers import MP4, PNG, Fake, Resp, proj  # noqa: F401

QWEN, SOUL = "alibaba/qwen-image-3/text-to-image", "higgsfield-ai/soul/v2/standard"
KLING, MUSE = "kling-video/v3.0/std/text-to-video", "meta/muse-video-2.0/text-to-video"


@pytest.fixture(autouse=True)
def leer(monkeypatch):
    for k in ("IMAGE_PROVIDER", "IMAGE_MODEL", "IMAGE_FALLBACK", "IMAGE_STYLE", "VIDEO_PROVIDER", "VIDEO_PARAMS", "HIGGSFIELD_VIDEO_PARAMS",
              "HIGGSFIELD_IMAGE_MODEL", "HIGGSFIELD_BASE_URL", "HIGGSFIELD_API_KEY_ID", "HIGGSFIELD_API_KEY_SECRET"):
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setenv("HIGGSFIELD_API_KEY", "id:geheim")


def cfg(image=(), video=(), idef="", vdef=""):
    return HF.clean({"image": {"models": list(image), "default": idef}, "video": {"models": list(video), "default": vdef}})


def api(monkeypatch, result):
    """Higgsfield-Attrappe: jeder Auftrag ist sofort fertig."""
    f = Fake(monkeypatch, {
        ("POST", "/files/generate-upload-url"): Resp({"upload_url": "https://s3.hf/up", "public_url": "https://cdn.hf/in.png"}),
        ("PUT", "s3.hf"): Resp({}),
        ("POST", "https://api.higgsfield.ai/"): Resp(dict({"status": "completed", "request_id": "r1"}, **result)),
        ("GET", "cdn.hf/o.mp4"): Resp(content=MP4)})
    monkeypatch.setattr(T, "safe_get", lambda url, n, hops=5: (None, PNG, False))
    return f


def job(f):
    c = [x for x in f.calls if x[0] == "POST" and "generate-upload-url" not in x[1]]
    assert len(c) == 1 and c[0][2]["headers"]["Authorization"] == "Key id:geheim"
    return c[0][1].replace("https://api.higgsfield.ai/", ""), c[0][2]["json"]


def test_verzeichnis_ist_schluessig():
    for kind, rows in HF.KINDS.items():
        assert len({m[0] for m in rows}) == len({m[1] for m in rows}) == len(rows)
        for mid, name, fields, edit, efields in rows:
            assert "image" not in fields or edit == mid, mid
            assert edit is None or HF.spec(edit)["image"], mid
            for f in (fields, efields or fields):
                assert set(f) <= {"prompt", "aspect", "res", "secs", "secs_default", "only", "image"}, mid
                assert ("secs" in f) == (kind == "video"), mid
                if kind == "image":  # alle Formate von image_generate muessen gehen
                    assert {"1:1", "2:3", "3:2"} <= set(f["aspect"].split()), mid


def test_auswahl_pruefen():
    c = cfg([SOUL, QWEN, QWEN], [KLING], vdef=KLING)
    assert c["image"] == {"models": [QWEN, SOUL], "default": QWEN} and c["video"]["default"] == KLING
    for bad in ([], {"image": "x"}, {"image": {"models": "x"}}, {"image": {"models": ["gibt/es/nicht"]}}, {"image": {"models": [KLING]}}):
        with pytest.raises(HF.ChoiceError):
            HF.clean(bad)
    alt = {"image": {"models": ["weg/modell", SOUL], "default": "weg/modell"}, "video": None}
    assert HF.load(alt)["image"] == {"models": [SOUL], "default": SOUL} and HF.load([]) == HF.empty()


def test_modell_waehlen():
    c = cfg([QWEN, SOUL], [KLING, MUSE], idef=SOUL, vdef=MUSE)
    assert HF.pick(c, "image", None) == (SOUL, "")
    assert HF.pick(c, "image", "qwen image 3") == (QWEN, "")
    m, note = HF.pick(c, "image", "", 2)
    assert m == QWEN and "Soul 2 cannot use" in note
    with pytest.raises(HF.ChoiceError, match="not switched on"):
        HF.pick(c, "image", "z-image/turbo")
    with pytest.raises(HF.ChoiceError, match="cannot use a start image"):
        HF.pick(c, "video", MUSE, 1)
    with pytest.raises(HF.ChoiceError, match="None of the image models"):
        HF.pick(cfg([SOUL]), "image", None, 1)


def test_anfrage_nur_mit_erlaubten_feldern():
    b, n = HF.body(HF.spec("kling-video/v3.0/std/image-to-video"), "x", ["https://a/b.png"], "9:16", 40, "1080p")
    assert b == {"prompt": "x", "duration": 15, "image_url": "https://a/b.png"} and len(n) == 3
    b, n = HF.body(HF.spec("minimax/hailuo-2.3/standard/text-to-video"), "x", (), "", 9)
    assert b == {"prompt": "x", "duration": 10} and "10 s instead of 9 s" in n[0]
    assert HF.body(HF.spec("wan/v2.6/text-to-video"), "x", secs=8)[0]["duration"] == 10
    assert HF.body(HF.spec("lightricks/ltx-2.5/text-to-video/pro"), "x")[0]["duration"] == 6  # Pflichtfeld
    assert HF.body(HF.spec("minimax/h3/text-to-video"), "x", res="2k")[0] == {"prompt": "x", "resolution": "2K"}
    assert len(HF.body(HF.spec("z-image/turbo"), "y" * 2000)[0]["prompt"]) == 800


def test_bild_mit_firmenauswahl(proj, monkeypatch):  # noqa: F811
    monkeypatch.setenv("IMAGE_PROVIDER", "gemini")  # gilt fuer diese Firma nicht mehr
    f = api(monkeypatch, {"images": [{"url": "https://cdn.hf/o.png"}]})
    out, made = T.run_tool({"tool": "image_generate", "prompt": "Fuchs", "format": "portrait", "name": "fuchs"}, proj, {"images": True}, cfg([SOUL]))
    assert out.startswith("Image created and saved: assets/") and "Model: Soul 2." in out and (proj / made).read_bytes() == PNG
    assert job(f) == (SOUL, {"prompt": "Fuchs", "aspect_ratio": "2:3"})


def test_bild_mit_referenz_nimmt_passendes_modell(proj, monkeypatch):  # noqa: F811
    f = api(monkeypatch, {"images": [{"url": "https://cdn.hf/o.png"}]})
    out = T.image_generate(proj, {"prompt": "Fuchs", "refs": ["assets/figur.png"], "format": "square"}, cfg([QWEN, SOUL], idef=SOUL))
    assert out.startswith("NOTE: used Qwen Image 3")
    assert job(f) == ("alibaba/qwen-image-3/edit", {"prompt": "Fuchs", "aspect_ratio": "1:1", "image_urls": ["https://cdn.hf/in.png"]})


def test_nicht_erlaubtes_modell_kostet_nichts(proj, monkeypatch):  # noqa: F811
    f = api(monkeypatch, {})
    for tool, m in (("image_generate", "z-image/turbo"), ("video_generate", "minimax/h3/text-to-video")):
        out, _ = T.run_tool({"tool": tool, "prompt": "x", "model": m}, proj, {"media": True}, cfg([SOUL], [KLING]))
        assert out.startswith("ERROR") and "not switched on" in out
    assert not f.calls


def test_bild_fuer_alle_firmen(proj, monkeypatch):  # noqa: F811
    monkeypatch.setenv("IMAGE_PROVIDER", "higgsfield")
    f = api(monkeypatch, {"images": [{"url": "https://cdn.hf/o.png"}]})
    T.image_generate(proj, {"prompt": "x"})
    assert job(f)[0] == QWEN
    monkeypatch.setenv("HIGGSFIELD_IMAGE_MODEL", "neu/modell")  # nicht im Verzeichnis: nur das Noetigste schicken
    f = api(monkeypatch, {"images": [{"url": "https://cdn.hf/o.png"}]})
    T.image_generate(proj, {"prompt": "x"})
    assert job(f) == ("neu/modell", {"prompt": "x", "aspect_ratio": "1:1"})
    with pytest.raises(T.ToolError, match="no reference image"):
        T.image_generate(proj, {"prompt": "x", "refs": ["assets/figur.png"]})


def test_video_mit_firmenauswahl(proj, monkeypatch):  # noqa: F811
    c = cfg(video=[KLING, MUSE], vdef=MUSE)
    assert not T.video_enabled() and "video_generate" in T.available({"media": True}, c) and "video_generate" not in T.available({"media": True})
    f = api(monkeypatch, {"video": {"url": "https://cdn.hf/o.mp4"}})
    out, made = T.run_tool({"tool": "video_generate", "prompt": "Lauf", "aspect": "9:16", "seconds": 8}, proj, {"media": True}, c)
    assert made and made.endswith(".mp4") and MUSE in out and job(f) == (MUSE, {"prompt": "Lauf", "duration": 8, "aspect_ratio": "9:16"})
    f = api(monkeypatch, {"video": {"url": "https://cdn.hf/o.mp4"}})
    out = VP.generate(proj, {"prompt": "Lauf", "aspect": "9:16", "image": "assets/figur.png"}, c)
    assert "used Kling 3.0 Standard" in out and "it follows the image" in out
    assert job(f) == ("kling-video/v3.0/std/image-to-video", {"prompt": "Lauf", "image_url": "https://cdn.hf/in.png"})
    with pytest.raises(T.ToolError, match="not switched on"):
        VP.generate(proj, {"prompt": "x", "provider": "kling"}, c)


def test_ohne_vollstaendigen_schluessel(proj, monkeypatch):  # noqa: F811
    monkeypatch.setenv("HIGGSFIELD_API_KEY", "nur-ein-teil")
    f = api(monkeypatch, {})
    out, _ = T.run_tool({"tool": "image_generate", "prompt": "x"}, proj, {"images": True}, cfg([SOUL]))
    assert "key ID:secret" in out and "nur-ein-teil" not in out and not f.calls


def test_api_und_prompt_je_firma(client):  # noqa: F811
    a, b = make_project("Eins"), make_project("Zwei")
    r = client.get(f"/api/projects/{a}/media_models").get_json()
    assert r["key"] is True and r["image"]["models"] == [] and "geheim" not in json.dumps(r)
    assert client.put(f"/api/projects/{a}/media_models", json={"image": {"models": ["x/y"]}}).status_code == 400
    r = client.put(f"/api/projects/{a}/media_models", json={"image": {"models": [SOUL, QWEN], "default": SOUL}, "video": {"models": [KLING]}}).get_json()
    assert r["image"]["default"] == SOUL and r["video"]["default"] == KLING
    assert client.get("/api/projects/9999/media_models").status_code == 404

    def prompt(pid):
        aid = make_agent(pid, "Grafik", provider="mock", images=True, media=True)
        agent = dict(A.q1("SELECT * FROM agents WHERE id=?", (aid,)))
        return A.build_system(agent, dict(A.q1("SELECT * FROM projects WHERE id=?", (pid,))), "work")
    pa, pb = prompt(a), prompt(b)
    assert SOUL in pa and "video_generate" in pa and SOUL not in pb and "video_generate" not in pb
    client.delete(f"/api/projects/{a}")
    assert A.media_cfg(a) == HF.empty()


def test_oberflaeche():
    html = (A.BASE / "static" / "index.html").read_text(encoding="utf-8")
    assert 'id="btnMedia"' in html and "function showMediaModels(" in html and "Image &amp; video models</b>" in html
    assert "#ov.on{place-items:stretch;grid-template-rows:minmax(0,1fr)}" in html  # Handy: lange Fenster muessen scrollen, sonst fehlt „Save“
