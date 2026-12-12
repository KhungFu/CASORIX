"""Modellauswahl fuer Bild- und Videoanbieter: Liste live beim Anbieter, sonst bekannte Modelle (Wunsch ABI 2026-12-12)."""
import json
import os

import pytest

import agent_tools as T
import medien_modelle as MM
import schluessel as KS


class Resp:
    def __init__(self, body, status=200):
        self.status_code = status
        self._raw = json.dumps(body).encode()

    def iter_content(self, n):
        yield self._raw

    def close(self):
        pass


@pytest.fixture
def fake(monkeypatch):
    calls = []
    routes = {}

    def get(url, **kw):
        calls.append((url, kw))
        assert kw.get("allow_redirects") is False and url.startswith("https://")
        for part, resp in routes.items():
            if part in url:
                return resp
        raise AssertionError("unexpected " + url)
    monkeypatch.setattr(MM.requests, "get", get)
    MM._cache.clear()
    for n in set(MM.IMAGE_KEY.values()) | set(MM.VIDEO_KEY.values()):
        monkeypatch.delenv(n, raising=False)
    yield routes, calls
    MM._cache.clear()


def test_seedance_live_liste_mit_2_5(fake, monkeypatch):
    routes, calls = fake
    monkeypatch.setenv("ARK_API_KEY", "ark-test")
    routes["/models"] = Resp({"data": [{"id": "dreamina-seedance-2-5-pro-270101"}, {"id": "seedream-4-0-250828"},
                                       {"id": "bad name; rm -rf"}]})
    r = MM.models("video", "seedance")
    assert r["live"] and r["models"][0] == "dreamina-seedance-2-5-pro-270101"
    assert "seedream-4-0-250828" not in r["models"] and "bad name; rm -rf" not in r["models"]
    assert "dreamina-seedance-2-5-flash-261115" in r["models"] and r["default"] == "dreamina-seedance-2-0-260128"
    assert calls[0][1]["headers"]["Authorization"] == "Bearer ark-test"
    MM.models("video", "seedance")
    assert len(calls) == 1  # Zwischenspeicher


def test_ohne_schluessel_bekannte_liste(fake):
    r = MM.models("video", "seedance")
    assert not r["live"] and "ARK_API_KEY" in r["note"] and r["models"][0] == "dreamina-seedance-2-0-260128"
    assert "list API" in MM.models("video", "kling")["note"]


def test_openrouter_und_fal_ohne_schluessel(fake):
    routes, calls = fake
    routes["openrouter.ai"] = Resp({"data": [{"id": "google/veo-4", "architecture": {"output_modalities": ["video"]}},
                                            {"id": "openai/gpt-9", "architecture": {"output_modalities": ["text"]}}]})
    r = MM.models("video", "openrouter")
    assert r["models"][0] == "google/veo-4" and "openai/gpt-9" not in r["models"]
    routes["api.fal.ai"] = Resp({"models": [{"endpoint_id": "fal-ai/kling-video/v3/pro/text-to-video"}]})
    assert MM.models("video", "fal")["models"][0] == "fal-ai/kling-video/v3/pro/text-to-video"
    assert "Authorization" not in calls[-1][1]["headers"]


def test_anbieterfehler_faellt_auf_bekannte_zurueck(fake, monkeypatch):
    routes, _ = fake
    monkeypatch.setenv("OPENAI_API_KEY", "sk-x")
    routes["api.openai.com"] = Resp({"error": "no"}, status=401)
    r = MM.models("image", "openai")
    assert not r["live"] and "key rejected" in r["note"] and r["models"][0] == "gpt-image-1"


def test_gemini_filter(fake, monkeypatch):
    routes, _ = fake
    monkeypatch.setenv("GEMINI_API_KEY", "g")
    routes["generativelanguage"] = Resp({"models": [{"name": "models/veo-4.0-generate"}, {"name": "models/gemini-3-pro"},
                                                    {"name": "models/imagen-5.0"}]})
    assert MM.models("video", "gemini")["models"][0] == "veo-4.0-generate"
    MM._cache.clear()
    img = MM.models("image", "gemini")["models"]
    assert img[0] == "imagen-5.0" and "gemini-3-pro" not in img


def test_unbekannter_anbieter():
    with pytest.raises(MM.ModelsError):
        MM.models("video", "midjourney")
    with pytest.raises(MM.ModelsError):
        MM.models("audio", "openai")


def test_api_route(client, fake):
    assert client.get("/api/media/models?kind=video&provider=nope").status_code == 400
    r = client.get("/api/media/models?kind=video&provider=Seedance")
    assert r.status_code == 200 and "dreamina-seedance-2-5-flash-261115" in r.get_json()["models"]


@pytest.fixture
def keys(tmp_path, monkeypatch):
    monkeypatch.setenv("PCL_TOKENS_DIR", str(tmp_path))
    monkeypatch.setenv("PCL_SECRET_KEY", "x" * 40)
    names = ("SEEDANCE_VIDEO_MODEL", "FAL_IMAGE_MODEL", "POLLINATIONS_MODEL")
    for n in names:
        monkeypatch.delenv(n, raising=False)
    yield tmp_path
    for n in names:
        os.environ.pop(n, None)


def test_modell_speichern(keys):
    assert KS.save({"SEEDANCE_VIDEO_MODEL": "dreamina-seedance-2-5-flash-261115"}) == ["SEEDANCE_VIDEO_MODEL"]
    assert os.environ["SEEDANCE_VIDEO_MODEL"] == "dreamina-seedance-2-5-flash-261115"
    assert KS.load()["SEEDANCE_VIDEO_MODEL"] == "dreamina-seedance-2-5-flash-261115"
    with pytest.raises(KS.KeysError):
        KS.save({"SEEDANCE_VIDEO_MODEL": "bad name; x"})
    assert KS.image_model_name("pollinations") == "POLLINATIONS_MODEL"
    st = {m["name"]: m for m in KS.status()["models"]}
    assert st["SEEDANCE_VIDEO_MODEL"]["value"] == "dreamina-seedance-2-5-flash-261115"
    assert st["FAL_IMAGE_MODEL"]["kind"] == "image"


def test_bildmodell_je_anbieter_vor_altem_image_model(monkeypatch):
    monkeypatch.delenv("FAL_IMAGE_MODEL", raising=False)
    monkeypatch.delenv("IMAGE_MODEL", raising=False)
    assert T._img_model("fal", "std") == "std"
    monkeypatch.setenv("IMAGE_MODEL", "alt")
    assert T._img_model("fal", "std") == "alt"
    monkeypatch.setenv("FAL_IMAGE_MODEL", "neu")
    assert T._img_model("fal", "std") == "neu"


def test_ui_knopf():
    html = open(os.path.join(os.path.dirname(__file__), "..", "static", "index.html"), encoding="utf-8").read()
    assert "data-mload" in html and "Ask the provider for its current models" in html and "/media/models?kind=" in html
