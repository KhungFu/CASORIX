"""Werkzeuge mit beliebigen Modellen (Wunsch ABI 2026-12-20), video_ai ohne fal.ai, Makro-Aufnahme."""
import json
import shutil
import subprocess

import pytest

import agent_tools as T
import app as A
import makro_aufnehmen as M
import video_providers as VP

OK = ["web_search", "image_generate", "canva"]
WANT = [{"tool": "web_search", "query": "x"}]


@pytest.mark.parametrize("text", [
    '{"tools": [{"tool": "web_search", "query": "x"}]}',
    '```json\n{"tools": {"tool": "web_search", "query": "x"}}\n```',
    '{"tool": "web_search", "query": "x"}',
    '{"name": "web_search", "arguments": {"query": "x"}}',
    '{"tool": "web_search", "arguments": {"query": "x"}}',
    '{"tool_calls": [{"type": "function", "function": {"name": "web_search", "arguments": "{\\"query\\": \\"x\\"}"}}]}',
    '<think>Soll ich {suchen}?</think>Ich suche:\n<tool_call>\n{"name": "web_search", "arguments": {"query": "x"}}\n</tool_call>',
    'I will search now {ok}. {"tools": [{"tool": "web_search", "query": "x"}]} Done.',
    '{"tools": [{"name": "functions.web_search", "parameters": {"query": "x"}}]}',
])
def test_werkzeugformen_vieler_modelle(text):
    assert A.tool_request(text, OK)[0] == WANT


@pytest.mark.parametrize("text", ['{"result": "fertig"}', "Nur Text mit {Klammern}.", '{"name": "Fuchs", "role": "Tier"}',
                                  '{"tool": "shell", "command": "ls"}', 'Text {"result": "fertig"} Text {"tool": "web_search"}'])
def test_keine_falschen_aufrufe(text):
    assert A.tool_request(text, OK)[0] == []


def test_dateiname_bleibt_erhalten():
    c = {"tool": "image_generate", "prompt": "Logo", "name": "web_search"}
    assert A.tool_request(json.dumps({"tools": [c]}), OK)[0] == [c]


def test_native_tool_calls_statt_leerer_antwort():
    d = {"choices": [{"message": {"content": None, "tool_calls": [{"function": {"name": "canva", "arguments": '{"request": "suche"}'}}]}}]}
    text, _ = A._parse_reply({"label": "X", "kind": "openai"}, d, [])
    assert A.tool_request(text, OK)[0] == [{"tool": "canva", "request": "suche"}]


@pytest.mark.parametrize("text", [
    "Die Bildgenerierung steht in dieser Sitzung nicht als ausführbares Tool zur Verfügung.", "I don't have access to any image tools.",
    "As a text model I cannot generate images.", "Ich habe keinen Zugriff auf Canva.", "Ich kann keine Bilder erstellen.",
    "The image_generate tool is not available.", "Bu araç mevcut değil."])
def test_behauptung_ohne_werkzeug_erkannt(text):
    assert A.NO_TOOL_RE.search(text)


@pytest.mark.parametrize("text", ["Der Bericht ist fertig.", "Das Bild liegt in output/a.png.", "The search found three tools for gardening."])
def test_normale_antwort_nicht_gemahnt(text):
    assert not A.NO_TOOL_RE.search(text)


def test_modell_wird_einmal_erinnert(monkeypatch, tmp_path):
    antworten = ["I cannot generate images.", '{"tools": [{"tool": "list_files", "path": ""}]}', '{"result": "fertig"}']
    gesehen = []
    monkeypatch.setattr(A, "call_llm_img", lambda a, m, s: (gesehen.append(m[-1]["content"]) or antworten.pop(0), 1, ""))
    text, _, _ = A.run_with_tools({"provider": "x", "perms": "{}"}, {"read_files": True}, [{"role": "user", "content": "los"}], False, tmp_path, (0, 0, 0))
    assert "SERVER NOTE" in gesehen[1] and "TOOL RESULTS" in gesehen[2] and "fertig" in text
    antworten[:] = ["I cannot generate images."] * 2  # hoechstens einmal, keine Schleife
    gesehen.clear()
    A.run_with_tools({"provider": "x", "perms": "{}"}, {"read_files": True}, [{"role": "user", "content": "los"}], False, tmp_path, (0, 0, 0))
    assert len(gesehen) == 2


@pytest.fixture
def clip(tmp_path, monkeypatch):
    if not shutil.which("ffmpeg"):
        pytest.skip("ffmpeg fehlt")
    monkeypatch.setenv("VIDEO_AI", "auto")
    monkeypatch.delenv("FAL_KEY", raising=False)
    (tmp_path / "output/audio").mkdir(parents=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=s=160x120:d=1:r=10", "-pix_fmt", "yuv420p", str(tmp_path / "output/a.mp4")], check=True)
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "sine=d=1", str(tmp_path / "output/audio/s.wav")], check=True)
    return tmp_path


def test_video_ai_ohne_fal(clip, monkeypatch):
    p = {"media": True}
    assert "video_ai" in T.available(p) and "WITHOUT fal.ai" in T.describe(["video_ai"])
    out, made = T.run_tool({"tool": "video_ai", "op": "upscale", "input": "output/a.mp4", "name": "gross"}, clip, p)
    assert made and T._probe(clip / made)["video"]["width"] == 320, out
    monkeypatch.setattr(VP, "sound_generate", lambda root, c: "Saved: output/audio/s.wav (1 KB)")
    out, made = T.run_tool({"tool": "video_ai", "op": "sound", "input": "output/a.mp4", "prompt": "Wellen", "name": "ton"}, clip, p)
    assert made and T._probe(clip / made)["audio"], out
    assert "FAL_KEY" in T.run_tool({"tool": "video_ai", "op": "lipsync", "input": "output/a.mp4"}, clip, p)[0]
    monkeypatch.setenv("FAL_KEY", "k")
    assert VP.video_ai_mode() == "fal" and "WITHOUT fal.ai" not in T.describe(["video_ai"])


REC = '''import re
from playwright.sync_api import Playwright, sync_playwright, expect


def run(playwright: Playwright) -> None:
    browser = playwright.chromium.launch(headless=False)
    context = browser.new_context(storage_state="x.json")
    page = context.new_page()
    page.goto("%s")
    page.get_by_role("textbox").click()
    page.get_by_role("textbox").fill("HYPERSTEAD")
    page.get_by_role("button", name="Start").click()
    with page.expect_download() as download_info:
        page.get_by_role("link", name="Download").click()
    download = download_info.value
    page.close()

    # ---------------------
    context.close()
    browser.close()


with sync_playwright() as playwright:
    run(playwright)
'''
SITE = '''<input type=text><button onclick="setTimeout(()=>{let a=document.createElement('a');a.textContent='Download';a.download='film.txt';
a.href=window.URL.createObjectURL(new Blob(['VIDEO '+document.querySelector('input').value]));document.body.append(a)},300)">Start</button>'''


def test_makro_aufnahme_wird_lauffaehiges_werkzeug(tmp_path, monkeypatch):
    pytest.importorskip("playwright")
    (tmp_path / "s.html").write_text(SITE)
    mac = tmp_path / "macros"
    mac.mkdir()
    (mac / "probe.py").write_text(M.umbauen(REC % (tmp_path / "s.html").as_uri()), encoding="utf-8")
    (mac / "probe.json").write_text('{"cookies": [], "origins": []}')
    monkeypatch.setenv("PCL_MACROS", "1")
    monkeypatch.setattr(T, "macro_dir", lambda: mac)
    assert "site_macro" in T.available({"media": True})
    out, made = T.run_tool({"tool": "site_macro", "site": "probe", "prompt": 'Fuchs "im" Schnee', "name": "e1"}, tmp_path, {"media": True})
    if "Executable doesn't exist" in out:
        pytest.skip("Chromium fehlt")
    assert made, out
    assert (tmp_path / made).read_text() == 'VIDEO Fuchs "im" Schnee'


def test_makro_aufnahme_unvollstaendig():
    with pytest.raises(ValueError, match="HYPERSTEAD"):
        M.umbauen((REC % "https://x.test").replace('fill("HYPERSTEAD")', 'fill("a")'))
    with pytest.raises(ValueError, match="download"):
        M.umbauen((REC % "https://x.test").replace("    download = download_info.value\n", ""))
    with pytest.raises(ValueError):
        M.umbauen("")
