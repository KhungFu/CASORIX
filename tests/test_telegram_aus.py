"""Cloud-Version: Telegram ist vorerst aus und unsichtbar, Code bleibt (Wunsch ABI 2026-11-12)."""
import app as A
import schluessel as KS


def test_telegram_standardmaessig_aus(client, monkeypatch):
    assert A.TG_ON is False and not A.TG_TOKEN and not A.TG_CHATS
    info = client.get("/api/info").json
    assert info["telegram"] is False and info["telegram_available"] is False
    assert "telegram" not in A.CLOUD_LABELS


def test_telegram_nicht_in_den_schluesseln(client, monkeypatch):
    monkeypatch.delenv("PCL_TELEGRAM", raising=False)
    titles = [g["title"] for g in client.get("/api/keys").json["groups"]]
    assert "Telegram" not in titles
    monkeypatch.setenv("PCL_TELEGRAM", "1")
    assert "Telegram" in [g["title"] for g in client.get("/api/keys").json["groups"]]


def test_telegram_test_gesperrt(client):
    assert client.post("/api/telegram/test", json={}, headers={"X-PCL": "1"}).status_code == 400
