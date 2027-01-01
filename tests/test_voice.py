"""Spracheingabe (STT) und Sprachausgabe (TTS) mit der Browser-API: Knoepfe, Einstellungen, Kopfzeilen (nur Funktion, kein Server-Audio)."""
import importlib
import os
import re
import sys

BASE = os.path.join(os.path.dirname(__file__), "..")
JS = open(os.path.join(BASE, "static", "voice.js"), encoding="utf-8").read()
HTML = open(os.path.join(BASE, "static", "index.html"), encoding="utf-8").read()
PORTAL_SRC = open(os.path.join(BASE, "portal.py"), encoding="utf-8").read()


def test_voice_js_nutzt_nur_browser_api():
    assert "SpeechRecognition" in JS and "webkitSpeechRecognition" in JS and "speechSynthesis" in JS
    for verboten in ("fetch(", "XMLHttpRequest", "WebSocket", "getUserMedia", "eval(", "new Function", "innerHTML", "outerHTML", "insertAdjacentHTML", "document.write"):
        assert verboten not in JS, verboten
    assert "http://" not in JS and "https://" not in JS


def test_kein_autostart_des_mikrofons():
    # start() nur im Klick-Handler startRec; init() ruft es nie auf
    assert JS.count(".start()") == 1 and "r.start()" in JS
    init = JS[JS.index("function init()"):]
    assert "startRec" not in init.split("window.Voice")[0]
    assert "onclick" in JS[JS.index("function addMic"):JS.index("function plain")]


def test_datenschutzhinweis_und_einwilligung():
    assert "Privacy:" in JS and "Google" in JS and "window.confirm(PRIVACY)" in JS
    # V1: Vorlesen ist nicht immer lokal, manche Browser-Stimmen sind Online-Stimmen
    assert "online voices" in JS and "sent to the browser vendor to create the sound" in JS
    assert "Read aloud stays on your device" not in JS and "Reading aloud stays on your device" not in HTML
    assert "some of them are online voices" in HTML


def test_fehlermeldungen():
    for k in ("not-allowed", "audio-capture", "no-speech", "network", "language-not-supported"):
        assert "'" + k + "'" in JS
    assert "does not support speech input" in JS and "cannot read aloud" in JS


def test_sprachen_und_einstellungen():
    for code in ("de-DE", "en-US", "tr-TR"):
        assert code in JS
    assert "localStorage.setItem(KEY" in JS and "navigator.language" in JS
    assert "Read new replies aloud automatically" in JS and "Voice settings" in JS


def test_alle_knoepfe_haben_title_und_aria():
    for m in re.finditer(r"mkBtn\('([^']+)', '[^']*', '([^']+)'\)", JS):
        assert m.group(2)
    assert "setAttribute('aria-label'" in JS
    for cls in (".vmic", ".vspeak", ".vset"):
        assert "'" + cls + "'" in HTML  # TIPS-Eintrag


def test_oberflaeche_eingebunden():
    assert '<script src="/static/voice.js" defer></script>' in HTML
    # ${p}_desc = Zeitplantext, ein Formular fuer „neu“ (s_desc) und „bearbeiten“ (e_desc)
    for i in ("chatin", "t_desc", "${p}_desc", "no_d", "kn_text", "nw_about"):
        assert re.search(r'<textarea id="%s" data-voice' % re.escape(i), HTML), i
    assert "id:'sprache'" in HTML and "Privacy:" in HTML


def test_portal_laedt_voice_und_felder():
    assert '<script src="/static/voice.js" defer></script>' in PORTAL_SRC
    assert PORTAL_SRC.count("<textarea data-voice") >= 4


def test_instanz_kopfzeilen(client):
    r = client.get("/static/voice.js")
    assert r.status_code in (200, 302)  # ohne Anmeldung ggf. Login-Weiterleitung
    r = client.get("/api/info")
    pp = r.headers["Permissions-Policy"]
    assert "microphone=(self)" in pp and "camera=()" in pp and "geolocation=()" in pp
    csp = r.headers["Content-Security-Policy"]
    assert "script-src 'self' 'unsafe-inline'" in csp and "connect-src 'self'" in csp and "default-src 'self'" in csp
    assert "media-src" not in csp and "*" not in csp and "http" not in csp


def test_portal_kopfzeilen(tmp_path, monkeypatch):
    monkeypatch.setenv("PORTAL_DB", str(tmp_path / "portal.db"))
    monkeypatch.setenv("PCL_SECRET_KEY", "k" * 40)
    monkeypatch.setenv("VERWALTER", "0")
    sys.modules.pop("portal", None)
    p = importlib.import_module("portal")
    p.init_db()
    p.app.testing = True
    c = p.app.test_client()
    r = c.get("/static/voice.js")
    assert r.status_code == 200 and b"SpeechRecognition" in r.data
    r = c.get("/admin/login", follow_redirects=True)
    assert r.status_code == 200 and b"/static/voice.js" in r.data
    assert "microphone=(self)" in r.headers["Permissions-Policy"]
    csp = r.headers["Content-Security-Policy"]
    assert "default-src 'self'" in csp and "script-src" not in csp and "'unsafe-eval'" not in csp
