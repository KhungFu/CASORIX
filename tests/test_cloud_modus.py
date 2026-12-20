"""Cloud-Modus fuer den Abo-Dienst: eigene API-Schluessel verschluesselt, gefaehrliche Funktionen gesperrt (Wunsch ABI 2026-11-12)."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

import app as A
import schluessel as KS

ROOT = Path(__file__).resolve().parent.parent
SECRET = "x" * 40


@pytest.fixture
def keys(tmp_path, monkeypatch):
    monkeypatch.setenv("PCL_TOKENS_DIR", str(tmp_path))
    monkeypatch.setenv("PCL_SECRET_KEY", SECRET)
    for n in ("OPENAI_API_KEY", "IMAGE_PROVIDER", "VIDEO_PROVIDER"):
        monkeypatch.delenv(n, raising=False)
    yield tmp_path
    for n in ("OPENAI_API_KEY", "IMAGE_PROVIDER", "VIDEO_PROVIDER"):
        os.environ.pop(n, None)


def test_speichern_verschluesselt(keys):
    assert KS.save({"OPENAI_API_KEY": "sk-geheim-123456", "IMAGE_PROVIDER": "Gemini"}) == ["IMAGE_PROVIDER", "OPENAI_API_KEY"]
    raw = (keys / "schluessel.json").read_text()
    assert "sk-geheim" not in raw and "OPENAI_API_KEY" in raw  # nur der Name steht lesbar drin
    assert os.environ["OPENAI_API_KEY"] == "sk-geheim-123456" and os.environ["IMAGE_PROVIDER"] == "gemini"
    os.environ.pop("OPENAI_API_KEY")
    assert KS.apply() == 2 and os.environ["OPENAI_API_KEY"] == "sk-geheim-123456"
    KS.save({"OPENAI_API_KEY": ""})  # leer = loeschen
    assert "OPENAI_API_KEY" not in os.environ and "OPENAI_API_KEY" not in KS.load()


def test_falscher_hauptschluessel_liest_nichts(keys, monkeypatch):
    KS.save({"OPENAI_API_KEY": "sk-abc"})
    monkeypatch.setenv("PCL_SECRET_KEY", "y" * 40)
    assert KS.load() == {}


def test_nur_erlaubte_namen_und_werte(keys):
    for bad in ({"PCL_ALLOW_SHELL": "1"}, {"OLLAMA_URL": "http://10.0.0.1"}, {"SDCPP_URL": "http://x"}, {"APP_TOKEN": "a"},
                {"IMAGE_PROVIDER": "sdcpp"}, {"VIDEO_PROVIDER": "fal,evil"}, {"OPENAI_API_KEY": "a\nPCL_ALLOW_SHELL=1"}):
        with pytest.raises(KS.KeysError):
            KS.save(bad)
    assert KS.save({"VIDEO_PROVIDER": "fal, kling"}) == ["VIDEO_PROVIDER"]


def test_cloud_braucht_hauptschluessel(keys, monkeypatch):
    monkeypatch.setenv("PCL_CLOUD", "1")
    monkeypatch.delenv("PCL_SECRET_KEY")
    ok, err = KS.ready()
    assert not ok and "PCL_SECRET_KEY" in err
    monkeypatch.setenv("PCL_SECRET_KEY", "kurz")
    assert not KS.ready()[0]
    monkeypatch.delenv("PCL_CLOUD")
    monkeypatch.delenv("PCL_SECRET_KEY")
    assert KS.ready()[0] and (keys / ".schluessel-master").exists()  # lokal: eigener zufaelliger Schluessel


def test_api_zeigt_nie_werte(client, keys):
    r = client.put("/api/keys", json={"keys": {"OPENAI_API_KEY": "sk-sehr-geheim-999"}})
    assert r.status_code == 200 and r.json["changed"] == ["OPENAI_API_KEY"]
    txt = client.get("/api/keys").get_data(as_text=True)
    assert "sk-sehr-geheim" not in txt
    st = json.loads(txt)
    k = next(k for g in st["groups"] for k in g["keys"] if k["name"] == "OPENAI_API_KEY")
    assert k["set"] and k["source"] == "saved"
    assert client.put("/api/keys", json={"keys": {"PCL_ALLOW_SHELL": "1"}}).status_code == 400
    assert "sk-sehr-geheim" not in json.dumps([dict(r) for r in A.q("SELECT * FROM audit")])
    assert A.provider_configured("openai")


def test_cloud_sperrt_drucker_und_interne_adressen(client, monkeypatch):
    monkeypatch.setattr(A, "CLOUD", True)
    assert client.post("/api/printers/setup", json={"printer": "x"}).status_code == 403  # nichts auf dem Server einrichten
    assert A.provider_configured("ollama") is False
    ok, msg = A.conn_request({"name": "intern", "method": "POST", "url": "http://127.0.0.1:8787/api/info", "headers": "{}"}, {})
    assert not ok and "blocked" in msg
    ok, msg = A.conn_request({"name": "datei", "method": "GET", "url": "file:///etc/passwd", "headers": "{}"}, {})
    assert not ok
    pid = A.ex("INSERT INTO projects(name,goal,created) VALUES('Web','',0)")
    assert A.site_start(pid, persist=False)[0] is False
    assert client.get("/api/info").json["cloud_mode"] is True


def test_cloud_ueberschreibt_env_schalter(tmp_path):
    env = dict(os.environ, PCL_CLOUD="1", PCL_ALLOW_SHELL="1", PCL_ALLOW_CLI="1", PCL_ALLOW_WERKSTATT="1", PCL_WERKSTATT_FREI="1",
               PCL_ALLOW_RUN="1", PCL_CARGO_UNSAFE="1", PCL_MACROS="1", PCL_SECRET_KEY=SECRET, PCL_TOKENS_DIR=str(tmp_path),
               PCL_DB=str(tmp_path / "c.db"), PCL_WORKSPACE=str(tmp_path / "ws"))
    code = ("import app as A, werkstatt as W, agent_tools as T, rust_builder as R;"
            "print(A.CLOUD, A.ALLOW_SHELL, A.ALLOW_CLI, W.enabled(), W.free_allowed(), T.run_enabled(), R.sandbox_mode()=='', T.macro_sites()==[])")
    out = subprocess.run([sys.executable, "-c", code], cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=120)
    assert out.stdout.split() == ["True", "False", "False", "False", "False", "False", "True", "True"], out.stderr[-800:]


def test_cloud_start_ohne_schluessel_bricht_ab(tmp_path):
    env = dict(os.environ, PCL_CLOUD="1", APP_TOKEN="ein-langes-passwort-123", PCL_TOKENS_DIR=str(tmp_path),
               PCL_DB=str(tmp_path / "c.db"), PCL_WORKSPACE=str(tmp_path / "ws"), PORT="0")
    env.pop("PCL_SECRET_KEY", None)
    out = subprocess.run([sys.executable, "app.py"], cwd=str(ROOT), env=env, capture_output=True, text=True, timeout=120)
    assert out.returncode != 0 and "PCL_SECRET_KEY" in out.stderr


def test_cloud_fuehrt_keine_programme_des_servers_aus(monkeypatch, tmp_path):
    """Cloud-Version: kein Browser, kein Compiler auf Kundencode (Wunsch ABI 2026-11-12: darf auf dem Server nichts veraendern)."""
    import agent_tools as T
    assert A.CLOUD_LOCKED["PCL_BROWSER"] == "0"
    monkeypatch.setenv("PCL_CLOUD", "1")
    called = []
    monkeypatch.setattr(T.subprocess, "run", lambda *a, **k: called.append(a))
    monkeypatch.setattr(T.shutil, "which", lambda c: "/usr/bin/" + c)
    f = tmp_path / "x.c"
    f.write_text('#include "/etc/passwd"\nint main(){}')
    out = T.check_code(tmp_path, "x.c")
    assert not called and "not checked" in out, out


def test_verwalter_port_in_compose_passt_zum_portal():
    import re
    import instances
    compose = open("deploy/cloud/docker-compose.yml", encoding="utf-8").read()
    block = compose.split("hyperstead-verwalter:")[1].split("\n  caddy:")[0]
    port = re.search(r'PORT:\s*"?(\d+)"?', block)
    assert port and f":{port.group(1)}" in instances.URL.replace("hyperstead-verwalter", "")


def test_verwalter_healthcheck_prueft_seinen_port():
    """Der Verwalter laeuft auf 8790; die Image-Pruefung (8787) meldete ihn dauerhaft als unhealthy (Pi, 2026-12-04)."""
    import re
    compose = open("deploy/cloud/docker-compose.yml", encoding="utf-8").read()
    block = compose.split("  hyperstead-verwalter:", 1)[1].split("\n  # Caddy", 1)[0]
    assert re.search(r'PORT: "(\d+)"', block).group(1) == "8790"
    assert "healthcheck:" in block and "8790" in block.split("healthcheck:", 1)[1]
