"""DNS-Rebinding: ohne Passwort antwortet die App nur unter der eigenen Adresse dieses Rechners."""
import pytest

import app as A

FREMD = ["evil.example", "evil.example:8787", "localhost.evil.example", "127.0.0.1.evil.example", "evil.example@127.0.0.1", "192.168.1.5:8787",
         "0.0.0.0:8787", "127.0.0.1:abc", "[::2]:8787", "notlocalhost"]
EIGEN = ["localhost", "localhost:8787", "LOCALHOST:8787", "localhost.:8787", "127.0.0.1:8787", "127.0.0.2", "[::1]:8787", "hs.localhost:8787"]


@pytest.mark.parametrize("host", FREMD)
def test_fremder_name_ohne_passwort_gesperrt(client, host):
    for path in ("/", "/api/info"):
        assert client.get(path, headers={"Host": host}).status_code == 403
    assert client.post("/api/projects", json={"name": "Boese"}, headers={"Host": host}).status_code == 403
    assert not A.q("SELECT id FROM projects")


@pytest.mark.parametrize("host", EIGEN)
def test_eigene_adresse_geht(client, host):
    assert client.get("/api/info", headers={"Host": host}).status_code == 200


def test_mit_passwort_entscheidet_die_anmeldung(client, monkeypatch):
    monkeypatch.setattr(A, "TOKEN", "ein-langes-passwort")
    assert client.get("/api/info", headers={"Host": "hyperstead.example"}).status_code == 401
    assert client.get("/", headers={"Host": "hyperstead.example"}).status_code == 302


def test_token_adressen_pruefen_sich_selbst(client):
    """/hook/ und /files/ haben eigene Schluessel und bleiben von aussen erreichbar: hier entscheidet nicht der Host, sondern das Token."""
    r = client.post("/hook/1/falsch", json={"text": "x"}, headers={"Host": "tunnel.example"})
    assert b"Without a password" not in r.data
