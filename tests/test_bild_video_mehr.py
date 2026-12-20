"""Weitere Online-Bild- und Videoanbieter (Wunsch ABI 2026-12-12) gegen simulierte APIs (kein echter Key, kein Internet)."""
import base64
import json

import pytest

import agent_tools as T
import schluessel as KS
import video_providers as VP

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
MP4 = b"\x00\x00\x00\x18ftypmp42" + b"\x00" * 64
B64 = base64.b64encode(PNG).decode()


class Resp:
    def __init__(self, body=None, status=200, content=None, ctype="application/json"):
        self.status_code, self._body = status, body
        self.text = json.dumps(body) if body is not None else ""
        self.content = content if content is not None else b""
        self.headers = {"content-type": ctype}

    def json(self):
        if self._body is None:
            raise ValueError
        return self._body

    def iter_content(self, n):
        yield self.content

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class Fake:
    def __init__(self, monkeypatch, routes):
        self.routes, self.calls = routes, []
        for m in ("post", "get"):
            monkeypatch.setattr(T.requests, m, self._handler(m.upper()))
        monkeypatch.setattr(T.time, "sleep", lambda s: None)
        monkeypatch.setattr(VP.time, "sleep", lambda s: None)
        monkeypatch.setattr(T, "check_public", lambda host: None)
        monkeypatch.setattr(T, "safe_get", self._safe_get)

    def _safe_get(self, url, max_bytes, hops=5):
        self.calls.append(("SAFE", url, {}))
        assert url.startswith("https://"), url
        return None, PNG, False

    def _handler(self, method):
        def h(url, **kw):
            self.calls.append((method, url, kw))
            for (m, part), resp in self.routes.items():
                if m == method and part in url:
                    if isinstance(resp, list):
                        return resp.pop(0) if len(resp) > 1 else resp[0]
                    return resp
            raise AssertionError(f"unerwarteter Aufruf {method} {url}")
        return h

    def find(self, method, part):
        return [c for c in self.calls if c[0] == method and part in c[1]]


@pytest.fixture
def root(tmp_path, monkeypatch):
    for k in ("IMAGE_MODEL", "IMAGE_FALLBACK", "IMAGE_STYLE"):
        monkeypatch.delenv(k, raising=False)
    (tmp_path / "input").mkdir()
    (tmp_path / "input/ref.png").write_bytes(PNG)
    return tmp_path


def img(monkeypatch, prov, key):
    monkeypatch.setenv("IMAGE_PROVIDER", prov)
    monkeypatch.setenv(T.IMAGE_MORE[prov][0], key)


def test_jeder_neue_bildanbieter_ist_waehlbar_und_hat_schluessel():
    for prov, (env, model) in T.IMAGE_MORE.items():
        assert prov in KS.CHOICES["IMAGE_PROVIDER"], prov
        assert env in KS.NAMES, env  # Kunde kann den Schluessel unter 🔑 API keys eintragen
        assert prov in T.IMAGE_MORE_GEN and model


def test_ohne_schluessel_klare_meldung(root, monkeypatch):
    monkeypatch.setenv("IMAGE_PROVIDER", "ideogram")
    monkeypatch.delenv("IDEOGRAM_API_KEY", raising=False)
    with pytest.raises(T.ToolError, match="IDEOGRAM_API_KEY is missing"):
        T.image_generate(root, {"prompt": "x"})


def test_xai_bild_und_bearbeiten(root, monkeypatch):
    img(monkeypatch, "xai", "xk")
    f = Fake(monkeypatch, {("POST", "api.x.ai/v1/images/"): Resp({"data": [{"b64_json": B64}]})})
    T.image_generate(root, {"prompt": "Hafen", "format": "hoch"})
    u, kw = f.find("POST", "images/generations")[0][1:]
    assert kw["json"]["aspect_ratio"] == "2:3" and kw["headers"]["Authorization"] == "Bearer xk"
    out = T.image_generate(root, {"prompt": "Hafen", "refs": ["input/ref.png"]})
    assert "1 reference image" in out
    assert f.find("POST", "images/edits")[0][2]["json"]["image"]["url"].startswith("data:image/png;base64,")


@pytest.mark.parametrize("prov, part", [("together", "api.together.xyz"), ("deepinfra", "api.deepinfra.com"),
                                        ("recraft", "external.api.recraft.ai"), ("seedream", "/images/generations")])
def test_openai_aehnliche(root, monkeypatch, prov, part):
    img(monkeypatch, prov, "k1")
    f = Fake(monkeypatch, {("POST", part): Resp({"data": [{"b64_json": B64}]})})
    T.image_generate(root, {"prompt": "Wald", "name": prov})
    assert (root / f"assets/{prov}.png").read_bytes() == PNG
    assert f.find("POST", part)[0][2]["headers"]["Authorization"] == "Bearer k1"


def test_ohne_referenzbilder_vor_dem_aufruf(root, monkeypatch):
    img(monkeypatch, "together", "k1")
    f = Fake(monkeypatch, {})
    with pytest.raises(T.ToolError, match="cannot take reference images"):
        T.image_generate(root, {"prompt": "x", "refs": ["input/ref.png"]})
    assert not f.calls


def test_seedream_referenzen_als_liste(root, monkeypatch):
    img(monkeypatch, "seedream", "ark")
    f = Fake(monkeypatch, {("POST", "bytepluses.com/api/v3/images/generations"): Resp({"data": [{"b64_json": B64}]})})
    T.image_generate(root, {"prompt": "x", "refs": ["input/ref.png", "input/ref.png"]})
    assert len(f.calls[0][2]["json"]["image"]) == 2


def test_fireworks_und_stability_liefern_bilddatei(root, monkeypatch):
    img(monkeypatch, "fireworks", "fw")
    f = Fake(monkeypatch, {("POST", "api.fireworks.ai"): Resp(content=PNG, ctype="image/png"),
                           ("POST", "api.stability.ai/v2beta/stable-image/generate/ultra"): Resp(content=PNG, ctype="image/png")})
    T.image_generate(root, {"prompt": "x", "format": "quer"})
    assert f.calls[0][2]["json"]["aspect_ratio"] == "3:2"
    img(monkeypatch, "stability", "st")
    monkeypatch.setenv("IMAGE_MODEL", "ultra")
    T.image_generate(root, {"prompt": "x"})
    assert f.find("POST", "stability")[0][2]["files"]["aspect_ratio"] == (None, "1:1")


def test_minimax_bild_und_fehler(root, monkeypatch):
    img(monkeypatch, "minimax", "mm")
    f = Fake(monkeypatch, {("POST", "/v1/image_generation"): [
        Resp({"data": {"image_base64": [B64]}, "base_resp": {"status_code": 0}}),
        Resp({"base_resp": {"status_code": 1008, "status_msg": "insufficient balance"}})]})
    T.image_generate(root, {"prompt": "x"})
    with pytest.raises(T.ToolError, match="insufficient balance"):
        T.image_generate(root, {"prompt": "x"})
    assert f.calls[0][2]["json"]["response_format"] == "base64"


def test_bfl_mit_referenz_und_nur_bfl_abfrage(root, monkeypatch):
    img(monkeypatch, "bfl", "bk")
    f = Fake(monkeypatch, {
        ("POST", "api.bfl.ai/v1/flux-2-pro"): [Resp({"id": "b1", "polling_url": "https://api.eu.bfl.ai/v1/get_result?id=b1"}),
                                              Resp({"id": "b2", "polling_url": "https://evil.example/x"})],
        ("GET", "bfl.ai/v1/get_result"): [Resp({"status": "Pending"}), Resp({"status": "Ready", "result": {"sample": "https://delivery.bfl.ai/s.png"}})],
    })
    T.image_generate(root, {"prompt": "x", "refs": ["input/ref.png"]})
    body = f.find("POST", "flux-2-pro")[0][2]
    assert body["headers"]["x-key"] == "bk" and body["json"]["input_image"] == B64
    assert f.find("SAFE", "delivery.bfl.ai")
    with pytest.raises(T.ToolError, match="polling address"):
        T.image_generate(root, {"prompt": "x"})


def test_ideogram_multipart_mit_stilbild(root, monkeypatch):
    img(monkeypatch, "ideogram", "ik")
    f = Fake(monkeypatch, {("POST", "api.ideogram.ai/v1/ideogram-v3/generate"): Resp({"data": [{"url": "https://ideogram.ai/api/images/x.png"}]})})
    T.image_generate(root, {"prompt": "x", "refs": ["input/ref.png"], "format": "hoch"})
    kw = f.calls[0][2]
    names = [n for n, _ in kw["files"]]
    assert kw["headers"]["Api-Key"] == "ik" and "style_reference_images" in names
    assert dict(kw["files"])["aspect_ratio"] == (None, "2x3")


def test_runway_luma_dashscope_mit_abfrage(root, monkeypatch):
    f = Fake(monkeypatch, {
        ("POST", "/v1/text_to_image"): Resp({"id": "r1"}),
        ("GET", "/v1/tasks/r1"): [Resp({"status": "RUNNING"}), Resp({"status": "SUCCEEDED", "output": ["https://cdn.runway/r.png"]})],
        ("POST", "/generations/image"): Resp({"id": "l1"}),
        ("GET", "/generations/l1"): Resp({"state": "completed", "assets": {"image": "https://storage.luma/l.png"}}),
        ("POST", "image-synthesis"): Resp({"output": {"task_id": "d1"}}),
        ("GET", "/api/v1/tasks/d1"): Resp({"output": {"task_status": "SUCCEEDED", "results": [{"url": "https://dashscope.oss/d.png"}]}}),
    })
    img(monkeypatch, "runway", "rw")
    T.image_generate(root, {"prompt": "x", "refs": ["input/ref.png"]})
    assert f.find("POST", "text_to_image")[0][2]["json"]["referenceImages"][0]["tag"] == "ref1"
    img(monkeypatch, "luma", "lu")
    T.image_generate(root, {"prompt": "x"})
    img(monkeypatch, "dashscope", "ds")
    T.image_generate(root, {"prompt": "x"})
    assert f.find("POST", "image-synthesis")[0][2]["headers"]["X-DashScope-Async"] == "enable"
    assert [c[1] for c in f.calls if c[0] == "SAFE"] == ["https://cdn.runway/r.png", "https://storage.luma/l.png",
                                                         "https://dashscope.oss/d.png"]


def test_runway_fehlschlag(root, monkeypatch):
    img(monkeypatch, "runway", "rw")
    Fake(monkeypatch, {("POST", "/v1/text_to_image"): Resp({"id": "r1"}),
                       ("GET", "/v1/tasks/r1"): Resp({"status": "FAILED", "failure": "content moderation"})})
    with pytest.raises(T.ToolError, match="content moderation"):
        T.image_generate(root, {"prompt": "x"})


def test_fal_und_replicate_bild(root, monkeypatch):
    f = Fake(monkeypatch, {
        ("POST", "queue.fal.run"): Resp({"request_id": "q1", "status": "IN_QUEUE", "status_url": "https://queue.fal.run/x/requests/q1/status",
                                         "response_url": "https://queue.fal.run/x/requests/q1"}),
        ("GET", "/requests/q1/status"): Resp({"status": "COMPLETED"}),
        ("GET", "/requests/q1"): Resp({"images": [{"url": "https://v3.fal.media/i.png"}]}),
        ("POST", "api.replicate.com/v1/models/"): Resp({"id": "p1", "status": "starting", "urls": {"get": "https://evil.example/p1"}}),
        ("GET", "api.replicate.com/v1/predictions/p1"): Resp({"status": "succeeded", "output": ["https://replicate.delivery/p.png"]}),
    })
    img(monkeypatch, "fal", "fk")
    T.image_generate(root, {"prompt": "x"})
    assert f.find("POST", "fal-ai/flux/schnell")[0][2]["json"]["image_size"] == "square_hd"
    img(monkeypatch, "replicate", "rp")
    T.image_generate(root, {"prompt": "x"})
    assert not f.find("GET", "evil.example")  # Abfrage nur bei api.replicate.com
    assert f.find("SAFE", "replicate.delivery")


# ---------------------------------------------------------------- Video


@pytest.fixture
def proj(tmp_path, monkeypatch):
    for k in list(T.os.environ):
        if k.startswith("VIDEO_") or k.endswith("_VIDEO_MODEL") or k.endswith("_I2V_MODEL"):
            monkeypatch.delenv(k, raising=False)
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets/figur.png").write_bytes(PNG)
    return tmp_path


class VFake(Fake):
    def __init__(self, monkeypatch, routes):
        super().__init__(monkeypatch, routes)
        monkeypatch.setattr(T.requests, "put", self._handler("PUT"))


def test_neue_videoanbieter_waehlbar():
    for p in ("xai", "vidu", "pixverse", "ltx"):
        assert p in VP.VIDEO and p in VP.GEN and p in KS.VIDEO_CHOICES
        assert all(k in KS.NAMES for k in VP.VIDEO[p][0])


def test_xai_vidu_ltx_video(proj, monkeypatch):
    monkeypatch.setenv("VIDEO_PROVIDER", "xai,vidu,ltx,pixverse")
    for k, v in (("XAI_API_KEY", "xk"), ("VIDU_API_KEY", "vk"), ("LTX_API_KEY", "lk"), ("PIXVERSE_API_KEY", "pk")):
        monkeypatch.setenv(k, v)
    f = VFake(monkeypatch, {
        ("POST", "api.x.ai/v1/videos/generations"): Resp({"request_id": "x1"}),
        ("GET", "api.x.ai/v1/videos/x1"): [Resp({"status": "pending"}), Resp({"status": "done", "video": {"url": "https://vidgen.x.ai/a.mp4"}})],
        ("POST", "/ent/v2/img2video"): Resp({"task_id": "v1", "state": "created"}),
        ("GET", "/ent/v2/tasks/v1/creations"): Resp({"state": "success", "creations": [{"url": "https://vidu.cdn/v.mp4"}]}),
        ("POST", "api.ltx.io/v2/text-to-video"): Resp({"id": "l1", "status": "queued"}),
        ("GET", "api.ltx.io/v2/text-to-video/l1"): Resp({"status": "completed", "result": {"video_url": "https://cdn.ltx/l.mp4"}}),
        ("POST", "/openapi/v2/video/text/generate"): Resp({"ErrCode": 0, "Resp": {"video_id": 77}}),
        ("GET", "/openapi/v2/video/result/77"): [Resp({"ErrCode": 0, "Resp": {"status": 5}}),
                                                 Resp({"ErrCode": 0, "Resp": {"status": 1, "url": "https://media.pixverse.ai/p.mp4"}})],
        ("GET", ".mp4"): Resp(content=MP4, ctype="video/mp4"),
    })
    VP.generate(proj, {"prompt": "Hafen", "aspect": "9:16", "seconds": 6, "image": "assets/figur.png"})
    x = f.find("POST", "videos/generations")[0][2]
    assert x["headers"]["Authorization"] == "Bearer xk" and x["json"]["image"]["url"].startswith("data:image/png")
    assert x["json"]["aspect_ratio"] == "9:16" and x["json"]["duration"] == 6
    VP.generate(proj, {"prompt": "x", "provider": "vidu", "image": "assets/figur.png"})
    v = f.find("POST", "img2video")[0][2]
    assert v["headers"]["Authorization"] == "Token vk" and len(v["json"]["images"]) == 1
    VP.generate(proj, {"prompt": "x", "provider": "ltx", "aspect": "9:16"})
    assert f.find("POST", "ltx.io")[0][2]["json"]["resolution"] == "720x1280"
    VP.generate(proj, {"prompt": "x", "provider": "pixverse"})
    p = f.find("POST", "pixverse")[0][2]["headers"]
    assert p["API-KEY"] == "pk" and p["Ai-trace-id"]
    with pytest.raises(T.ToolError, match="start images"):
        VP.generate(proj, {"prompt": "x", "provider": "pixverse", "image": "assets/figur.png"})
    assert len(list((proj / "output").glob("*.mp4"))) == 4


def test_xai_video_fehlschlag(proj, monkeypatch):
    monkeypatch.setenv("VIDEO_PROVIDER", "xai")
    monkeypatch.setenv("XAI_API_KEY", "xk")
    VFake(monkeypatch, {("POST", "videos/generations"): Resp({"request_id": "x1"}),
                        ("GET", "videos/x1"): Resp({"status": "failed", "error": {"message": "blocked"}})})
    with pytest.raises(T.ToolError, match="xAI did not create a video"):
        VP.generate(proj, {"prompt": "x"})
