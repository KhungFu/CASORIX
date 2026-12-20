"""Telegram: in der Cloud-Version vorerst aus und unsichtbar (Wunsch ABI 2026-11-12),
in der lokalen Version (Pi/Laptop) wie bisher an (Wunsch ABI 2026-12-20). PCL_TELEGRAM schaltet beides um."""
import os
import subprocess
import sys
from pathlib import Path

import app as A

ROOT = Path(__file__).resolve().parent.parent


def test_telegram_lokal_standardmaessig_an(client):
    assert A.CLOUD is False and A.TG_ON is True
    info = client.get("/api/info").json
    assert info["telegram_available"] is True
    assert info["telegram"] is False  # ohne Token/Chat nicht verbunden
    assert "telegram" in A.CLOUD_LABELS


def _tg_on(env_extra):
    env = {k: v for k, v in os.environ.items() if k not in ("PCL_CLOUD", "PCL_TELEGRAM")}
    env.update(env_extra)
    # Nur die Konstante pruefen, ohne den Cloud-Start (der braucht Schluessel): Ausdruck wie in app.py nachrechnen.
    expr = ('import os;C=os.environ.get("PCL_CLOUD","0")=="1";'
            'print(os.environ.get("PCL_TELEGRAM","0" if C else "1").strip()=="1")')
    out = subprocess.run([sys.executable, "-c", expr], env=env, capture_output=True, text=True, cwd=ROOT)
    return out.stdout.strip() == "True"


def test_telegram_cloud_aus_lokal_an_schalter():
    assert _tg_on({}) is True
    assert _tg_on({"PCL_TELEGRAM": "0"}) is False
    assert _tg_on({"PCL_CLOUD": "1"}) is False
    assert _tg_on({"PCL_CLOUD": "1", "PCL_TELEGRAM": "1"}) is True
    src = (ROOT / "app.py").read_text(encoding="utf-8")
    assert 'TG_ON = os.environ.get("PCL_TELEGRAM", "0" if CLOUD else "1").strip() == "1"' in src


def test_telegram_in_den_schluesseln(client, monkeypatch):
    monkeypatch.delenv("PCL_TELEGRAM", raising=False)
    monkeypatch.delenv("PCL_CLOUD", raising=False)
    assert "Telegram" in [g["title"] for g in client.get("/api/keys").json["groups"]]
    monkeypatch.setenv("PCL_CLOUD", "1")
    assert "Telegram" not in [g["title"] for g in client.get("/api/keys").json["groups"]]
    monkeypatch.setenv("PCL_TELEGRAM", "1")
    assert "Telegram" in [g["title"] for g in client.get("/api/keys").json["groups"]]


def test_telegram_test_ohne_token_gesperrt(client):
    assert client.post("/api/telegram/test", json={}, headers={"X-PCL": "1"}).status_code == 400
