"""Web-Suche: ein Ausfall heisst nie 'No results', und der naechste Dienst springt ein (Kompass 13, ABI 2027-01-02)."""
import pytest
import requests

import agent_tools as T

HIT = '<a rel="nofollow" class="result__a" href="//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com%2Fa&amp;rut=1">Titel <b>A</b></a>' \
      '<a class="result__snippet" href="x">Text A</a>'
BLOCK = '<form><div class="anomaly-modal__title">Unfortunately, bots use DuckDuckGo too.</div></form>'
TAV = {"results": [{"title": "T", "url": "https://tavily.example/t", "content": "c"}]}


class R:
    def __init__(self, status=200, text="", data=None):
        self.status_code, self.text, self.data = status, text, data

    def json(self):
        if self.data is None:
            raise ValueError("no json")
        return self.data


@pytest.fixture
def net(monkeypatch):
    for k in ("SEARXNG_URL", "TAVILY_API_KEY", "BRAVE_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    answers, calls = {}, []

    def fake(url, headers=None, **kw):
        name = next((k for k in ("duckduckgo", "brave", "searx") if k in url), "")
        name = name or ("tavily" if "Authorization" in headers else "keyless")
        calls.append(name)
        a = answers[name]
        if isinstance(a, Exception):
            raise a
        return a
    monkeypatch.setattr(T.requests, "get", fake)
    monkeypatch.setattr(T.requests, "post", fake)
    return answers, calls


def test_duckduckgo_treffer(net):
    net[0]["duckduckgo"] = R(text=HIT)
    assert T.web_search("x") == "1. Titel A\n   https://example.com/a\n   Text A"
    assert net[1] == ["duckduckgo"]


@pytest.mark.parametrize("bad", [R(202, BLOCK), R(200, BLOCK), R(200, "<html>neu</html>"), R(500), requests.ConnectionError()])
def test_duckduckgo_ausfall_weicht_aus(net, bad):
    net[0].update(duckduckgo=bad, keyless=R(data=TAV))
    out = T.web_search("x")
    assert out.startswith("1. T") and "NOTE" not in out
    assert net[1] == ["duckduckgo", "keyless"]


def test_alles_aus_ist_fehler_und_nicht_keine_treffer(net, tmp_path):
    net[0].update(duckduckgo=R(202, BLOCK), keyless=R(429, data={"error": {}}))
    out, _ = T.run_tool({"tool": "web_search", "query": "x"}, tmp_path, {"web": True})
    assert out.startswith("ERROR:") and "NOT working" in out and "human check" in out and "HTTP 429" in out
    assert "No results" not in out


def test_wirklich_keine_treffer(net):
    net[0]["duckduckgo"] = R(text='<div class="no-results">No results found</div>')
    assert T.web_search("x").startswith("No results (DuckDuckGo")
    assert net[1] == ["duckduckgo"]


@pytest.mark.parametrize("status,text", [(401, "wrong or expired"), (432, "quota used up")])
def test_eigener_schluessel_kaputt_wird_gemeldet(net, monkeypatch, status, text):
    monkeypatch.setenv("TAVILY_API_KEY", "tvly-geheim")
    net[0].update(tavily=R(status, data={"detail": {}}), duckduckgo=R(text=HIT))
    out = T.web_search("x")
    assert out.startswith("1. Titel A") and "NOTE: Tavily" in out and text in out and "geheim" not in out


def test_brave_ohne_treffer_und_falscher_schluessel(net, monkeypatch):
    monkeypatch.setenv("BRAVE_API_KEY", "b")
    net[0]["brave"] = R(data={"type": "search"})
    assert T.web_search("x").startswith("No results (Brave")
    net[0].update(brave=R(422, data={}), duckduckgo=R(text=HIT))
    assert "NOTE: Brave" in T.web_search("x")


def test_eigene_metasuche_geht_nie_ungefragt_nach_draussen(net, monkeypatch):
    monkeypatch.setenv("SEARXNG_URL", "http://searx.local")
    net[0]["searx"] = R(403)
    with pytest.raises(T.ToolError):
        T.web_search("x")
    assert net[1] == ["searx"]
