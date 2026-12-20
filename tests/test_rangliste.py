"""Firmenverzeichnis mit Rangliste (Paket F1): Profil in der Instanz, signierte Meldung, oeffentliche Seiten im Portal.
Schwerpunkt Sicherheit: nur Text, kein HTML/Skript, Logo neu gerechnet, nur die eigene Instanz meldet fuer sich."""
import base64
import importlib
import io
import json
import sys

import pytest

import rangliste as RL
from conftest import A

GOOD = {"on": True, "name": "Reklam Bursa", "sectors": ["marketing", "web"], "about": "Ads and websites for small shops.",
        "services": ["Websites", "Social media"], "langs": ["de", "tr"], "country": "at", "city": "Wien"}


def png(w=600, h=300, fmt="PNG"):
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (w, h), (10, 120, 200)).save(buf, fmt)
    return buf.getvalue()


# ---------- reine Hilfen ----------
def test_profil_wird_gesaeubert_und_geprueft():
    p, err = RL.clean_profile({**GOOD, "name": "  Evil‮<b>Co</b>\x00 ", "sectors": ["web", "hack", "web", "media", "other"],
                               "services": ["A", "a", "B" * 500] + [str(i) for i in range(20)], "langs": ["de", "xx"], "country": "Austria"})
    assert err == ["country"]
    assert p["name"] == "Evil<b>Co</b>"  # Steuer-/Richtungszeichen raus, '<' bleibt Text (wird beim Anzeigen maskiert)
    assert p["sectors"] == ["web", "media"]
    assert p["services"][:2] == ["A", "B" * RL.MAX["service"]] and len(p["services"]) == RL.MAX["services"]
    assert p["langs"] == ["de"] and p["country"] == ""
    _, err = RL.clean_profile({"on": True})
    assert len(err) == 6
    assert RL.clean_profile({"on": False})[1] == []  # ausgeschaltet braucht nichts


def test_webseite_nur_https_ohne_tricks():
    assert RL.clean_website("https://www.reklam.example/de") == "https://www.reklam.example/de"
    for bad in ("http://x.example", "javascript:alert(1)", "https://user:pw@x.example", "https://x.example:8080/", "https://localhost",
                "https://x.example/\"onmouseover=1", "https://x..example"):
        assert RL.clean_website(bad) == "", bad


def test_logo_wird_neu_gerechnet_und_svg_abgelehnt():
    out = RL.logo_png(png())
    from PIL import Image
    im = Image.open(io.BytesIO(out))
    assert im.format == "PNG" and max(im.size) <= RL.LOGO_PX
    assert RL.logo_png(png(fmt="JPEG"))
    assert RL.logo_png(b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>') is None
    assert RL.logo_png(b"\x89PNG\r\n\x1a\n" + b"kaputt") is None  # PNG-Kennung, aber kein Bild
    assert RL.logo_png(b"x" * (RL.LOGO_MAX + 1)) is None


def test_keine_ip_adressen_sichtbar():
    assert RL.named_host_url("https://hyperstead.example/") == "https://hyperstead.example"
    assert RL.named_host_url("https://shop.reklam.example/de") == "https://shop.reklam.example/de"
    for bad in ("http://127.0.0.1:8901", "https://10.0.0.5/", "http://localhost", "https://[::1]/", "https://hs.example:8443",
                "https://u:p@hs.example", "http://dexter.local", "https://dexter", ""):
        assert RL.named_host_url(bad) == "", bad


def test_instanz_zeigt_keine_ip(client, cloud, monkeypatch):
    pid = client.post("/api/projects", json={"name": "Ip"}).get_json()["id"]
    monkeypatch.setenv("PCL_PORTAL_PUBLIC", "http://127.0.0.1:8901")
    assert client.get(f"/api/projects/{pid}/listing").get_json()["directory_url"] == ""
    monkeypatch.setenv("PCL_PORTAL_PUBLIC", "https://hyperstead.example/")
    assert client.get(f"/api/projects/{pid}/listing").get_json()["directory_url"] == "https://hyperstead.example/ranking"


def test_token_hat_eigenen_zweck():
    import instances as IN
    k = "s" * 40
    assert RL.listing_token(k) not in (IN.design_token(k), IN.mail_token(k))


# ---------- Instanz ----------
@pytest.fixture
def cloud(monkeypatch):
    monkeypatch.setattr(A, "CLOUD", True)
    monkeypatch.setenv("PCL_PORTAL_URL", "http://portal.test")
    monkeypatch.setenv("PCL_LABEL", "c7")
    monkeypatch.setenv("PCL_SECRET_KEY", "i" * 64)
    sent = []

    class R:
        status_code = 200
        headers = {"content-type": "application/json"}

        def json(self):
            return {"ok": True, "message": "1 company in the directory."}

    def fake_post(url, json=None, timeout=0, headers=None):
        sent.append({"url": url, "json": json, "headers": headers})
        return R()

    monkeypatch.setattr(A.requests, "post", fake_post)
    return sent


def test_instanz_meldet_nur_profil_signiert(client, cloud):
    pid = client.post("/api/projects", json={"name": "Reklam", "goal": "geheimes Ziel"}).get_json()["id"]
    r = client.put(f"/api/projects/{pid}/listing", json=GOOD)
    assert r.status_code == 200 and r.get_json()["synced"]
    m = cloud[-1]
    assert m["url"] == "http://portal.test/api/instance-listing/c7"
    assert m["headers"]["Authorization"] == "Bearer " + RL.listing_token("i" * 64)
    f = m["json"]["firms"][0]
    assert f["pid"] == pid and f["profile"]["name"] == "Reklam Bursa" and f["profile"]["country"] == "AT"
    assert "geheimes Ziel" not in json.dumps(m["json"])  # nur das Profil, nichts aus der Firma
    g = client.get(f"/api/projects/{pid}/listing").get_json()
    assert g["profile"]["on"] and g["available"]
    # ausschalten -> leere Liste wird gemeldet (Firma verschwindet)
    client.put(f"/api/projects/{pid}/listing", json={**GOOD, "on": False})
    assert cloud[-1]["json"]["firms"] == []


def test_instanz_fehlende_angaben_und_ohne_cloud(client, monkeypatch):
    pid = client.post("/api/projects", json={"name": "X"}).get_json()["id"]
    r = client.put(f"/api/projects/{pid}/listing", json={"on": True})
    assert r.status_code == 400  # ohne Cloud
    monkeypatch.setattr(A, "CLOUD", True)
    monkeypatch.setenv("PCL_PORTAL_URL", "http://portal.test")
    monkeypatch.setenv("PCL_LABEL", "c7")
    r = client.put(f"/api/projects/{pid}/listing", json={"on": True, "name": "X"})
    assert r.status_code == 400 and "industry" in r.get_json()["error"]


def test_projekt_loeschen_nimmt_firma_aus_dem_verzeichnis(client, cloud, monkeypatch):
    pid = client.post("/api/projects", json={"name": "Weg"}).get_json()["id"]
    client.put(f"/api/projects/{pid}/listing", json=GOOD)
    monkeypatch.setattr(A, "listing_sync_bg", lambda: A.listing_sync())  # synchron fuer den Test
    client.delete(f"/api/projects/{pid}")
    assert cloud[-1]["json"]["firms"] == []
    assert A.get_setting(f"listing:{pid}") is None


# ---------- Portal ----------
@pytest.fixture
def P(tmp_path, monkeypatch):
    monkeypatch.setenv("PORTAL_DB", str(tmp_path / "p.db"))
    monkeypatch.setenv("PCL_SECRET_KEY", "k" * 40)
    monkeypatch.setenv("VERWALTER", "0")
    sys.modules.pop("portal", None)
    p = importlib.import_module("portal")
    p.init_db()
    p.put("setup_done", "1")
    p.put("base_url", "https://hs.example.com")
    p.app.testing = True
    return p


def kunde(P, cid, plan="trial"):
    P.ex("INSERT INTO customers(id,username,email,pw,verified,plan,created) VALUES(?,?,?,?,1,?,0)", (cid, f"u{cid}", f"u{cid}@example.com", "x", plan))
    return f"c{cid}"


def melden(P, label, firms, token=None):
    tok = token if token is not None else RL.listing_token(P.IN.instance_key(label))
    return P.app.test_client().post(f"/api/instance-listing/{label}", json={"firms": firms}, headers={"Authorization": "Bearer " + tok})


def firm(pid, **kw):
    return {"pid": pid, "profile": {**GOOD, **kw}, "stage": 1, "stage_count": 10}


def test_portal_nimmt_nur_eigene_signierte_meldung(P):
    a, b = kunde(P, 1), kunde(P, 2)
    assert melden(P, a, [firm(1)], token="").status_code == 401
    assert melden(P, a, [firm(1)], token=RL.listing_token(P.IN.instance_key(b))).status_code == 401  # fremdes Token
    assert melden(P, a, [firm(1)], token=P.IN.design_token(P.IN.instance_key(a))).status_code == 401  # anderer Zweck
    assert melden(P, "evil", [firm(1)]).status_code == 404
    assert melden(P, "c99", [firm(1)]).status_code == 404  # kein Kunde
    r = melden(P, a, [firm(1)])
    assert r.status_code == 200 and r.get_json()["listed"] == 1


def test_tarif_begrenzt_und_volle_liste_ersetzt(P):
    a = kunde(P, 1, "trial")  # Test: 1 Firma
    r = melden(P, a, [firm(1), firm(2, name="Zwei")])
    assert r.get_json()["listed"] == 1 and "plan allows 1" in r.get_json()["message"]
    b = kunde(P, 2, "business")  # 5 Firmen
    assert melden(P, b, [firm(i, name=f"F{i}") for i in range(1, 8)]).get_json()["listed"] == 5
    melden(P, b, [firm(3, name="F3")])
    assert [r["pid"] for r in P.q_all("SELECT pid FROM listings WHERE label=?", (b,))] == [3]


def test_oeffentliche_seiten_maskieren_alles(P):
    a = kunde(P, 1, "business")
    evil = '<script>alert(1)</script><img src=x onerror=alert(2)>'
    melden(P, a, [{**firm(1, name=evil, about=evil + "\nzweite Zeile", services=[evil]), "website": "javascript:alert(1)"}])
    c = P.app.test_client()
    for url in ("/ranking", "/firm/c1/1", "/ranking?q=script"):
        r = c.get(url)
        h = r.get_data(as_text=True)
        assert r.status_code == 200, url
        assert "<script>alert" not in h and "<img src=x" not in h and "&lt;script&gt;" in h
        assert "javascript:" not in h
        csp = r.headers["Content-Security-Policy"]
        assert "default-src 'none'" in csp and "script-src" not in csp  # keine Skripte erlaubt
    assert c.get("/firm/c1/2").status_code == 404
    assert c.get("/firm/../etc/1").status_code == 404


def test_logo_nur_neu_gerechnet_ausgeliefert(P):
    a = kunde(P, 1, "business")
    melden(P, a, [{**firm(1, show_logo=True), "logo": base64.b64encode(png()).decode()},
                  {**firm(2, name="SVG", show_logo=True), "logo": base64.b64encode(b"<svg onload=alert(1)>").decode()}])
    c = P.app.test_client()
    r = c.get("/firm-logo/c1/1")
    assert r.status_code == 200 and r.mimetype == "image/png" and r.data[:8] == b"\x89PNG\r\n\x1a\n"
    assert "sandbox" in r.headers["Content-Security-Policy"]
    assert c.get("/firm-logo/c1/2").status_code == 404  # SVG nie


def test_platz_gesamt_und_branche_suche_seiten(P):
    import wertung as WT
    a = kunde(P, 1, "pro")
    m = WT.month_key()
    firms = [firm(i, name=f"Firma {i:03d}", sectors=["software"] if i % 2 else ["web"]) for i in range(1, 121)]
    for i, f in enumerate(firms):  # Firmen 1..60 gewertet, je hoeher die Nummer, desto mehr abgenommen
        if i < 60:
            f["stats"] = {m: {"accepted": 3 + i % 15, "clean": 3 + i % 15, "failed": 0}}
    firms[59]["stats"] = {m: {"accepted": 30, "clean": 30, "failed": 0}}  # Firma 060 -> Platz 1
    melden(P, a, firms)
    c = P.app.test_client()
    h = c.get("/ranking").get_data(as_text=True)
    assert "120 companies listed, 60 rated" in h and "Page 1 of 3" in h and h.split("<h3>")[1].count("Firma 060")
    assert "Not yet rated this month" in c.get("/ranking?page=2").get_data(as_text=True)
    h = c.get("/ranking?sector=software").get_data(as_text=True)
    assert "places 1 to 30 in Software" in h and "Firma 060" not in h
    h = c.get("/ranking?q=Firma+007").get_data(as_text=True)
    assert "Firma 007" in h and "Firma 008" not in h
    h = c.get("/firm/c1/60").get_data(as_text=True)
    assert "Place 1 of 60" in h and "place 1 of 30 in Web design" in h and "works with AI agents" in h
    assert "Not yet rated this month" in c.get("/firm/c1/100").get_data(as_text=True)


def test_geloeschter_kunde_verschwindet(P):
    a = kunde(P, 1, "business")
    melden(P, a, [firm(1)])
    P.anonymize_customer(1)
    assert P.q_all("SELECT * FROM listings") == []
    assert P.app.test_client().get("/firm/c1/1").status_code == 404


def test_fast_alle_sprachen_und_alle_laender():
    assert len(RL.LANGS) >= 180 and len(RL.COUNTRIES) >= 249 and all(k in RL.LANGS for k in RL.COMMON_LANGS)
    p, err = RL.clean_profile({**GOOD, "langs": ["sq", "ja", "sw"], "country": "xk"})
    assert err == [] and p["langs"] == ["sq", "ja", "sw"] and p["country"] == "XK"
    assert RL.clean_profile({**GOOD, "country": "XX"})[0]["country"] == ""  # kein echtes Land


def test_portal_filtert_nach_land_und_zeigt_namen(P):
    a = kunde(P, 1, "business")
    melden(P, a, [firm(1, name="Wien Eins"), firm(2, name="Tirana Zwei", country="AL", langs=["sq"])])
    c = P.app.test_client()
    h = c.get("/ranking").get_data(as_text=True)
    assert "Albania" in h and "Albanian" in h and "Japanese" not in h  # Auswahl nur mit vorhandenen Sprachen
    h = c.get("/ranking?country=AL").get_data(as_text=True)
    assert "Tirana Zwei" in h and "Wien Eins" not in h
