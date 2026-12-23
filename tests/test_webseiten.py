"""Oeffentliche Firmen-Webseiten mit eigener Domain + Auftragsformular (Wunsch ABI 2026-11-12)."""
import time

import pytest

import app as A
import public_sites as PS
from conftest import drain, make_agent, make_project, task

H = {"X-PCL": "1"}
LEGAL = {"name": "Reklam Bursa Ltd.", "address": "Atatürk Cd. 1\n16000 Bursa", "email": "info@reklam-bursa.example"}


@pytest.fixture(autouse=True)
def limits():
    A._order_ip.__init__()
    A._order_site.__init__()
    yield


def _firma(client, domain="www.reklam-bursa.example", legal=LEGAL, index="<html><body><h1>Reklam</h1></body></html>"):
    pid = make_project("Reklam")
    make_agent(pid, "CEO", delegate=True, judge=True)
    www = A.proj_dir(pid) / "www"
    www.mkdir(parents=True, exist_ok=True)
    if index is not None:
        (www / "index.html").write_text(index, encoding="utf-8")
    r = client.put(f"/api/projects/{pid}/public", json={"domain": domain, "lang": "de", "legal": legal}, headers=H)
    assert r.status_code == 200, r.data
    return pid


def _get(client, host, path="/"):
    return client.get(path, headers={"Host": host})


def test_domain_pruefen():
    assert PS.clean_domain("https://WWW.Reklam-Bursa.example/") == "www.reklam-bursa.example"
    assert PS.clean_domain("") == ""
    for bad in ("localhost", "1.2.3.4", "foo.com:8080", "-x.com", "a..b.com", "bürsa.com", "x.c"):
        with pytest.raises(ValueError):
            PS.clean_domain(bad)
    assert PS.domain_variants("www.a.com") == ["www.a.com", "a.com"]
    assert PS.domain_variants("a.com") == ["a.com", "www.a.com"]


def test_veroeffentlichen_und_ausliefern_ohne_login(client, monkeypatch):
    pid = _firma(client)
    monkeypatch.setattr(A, "TOKEN", "geheim-passwort-123")  # ab jetzt Login-Pflicht fuer die App
    www = A.proj_dir(pid) / "www"
    (www / ".env").write_text("SECRET=1")
    (www / "style.css").write_text("h1{color:red}")
    assert A.public_publish(pid)[0]
    pub = A.proj_dir(pid) / ".public"
    assert (pub / "index.html").is_file() and (pub / "style.css").is_file() and not (pub / ".env").exists()
    # Besucher: keine Anmeldung noetig, Fusszeile mit Pflichtlinks eingesetzt
    r = _get(client, "reklam-bursa.example")
    assert r.status_code == 200 and b"<h1>Reklam</h1>" in r.data
    assert b'href="/impressum"' in r.data and b'href="/auftrag"' in r.data and b"KI-Agenten" in r.data
    assert r.data.index(b"data-hyperstead") < r.data.index(b"</body>")
    assert _get(client, "www.reklam-bursa.example", "/style.css").data == b"h1{color:red}"
    # App und API sind unter der Kundendomain nicht erreichbar
    assert _get(client, "reklam-bursa.example", "/api/info").status_code == 404
    assert _get(client, "reklam-bursa.example", "/.env").status_code == 404
    assert _get(client, "reklam-bursa.example", "/../app.py").status_code == 404
    # Unter dem eigenen Host bleibt die App geschuetzt
    assert client.get("/api/info").status_code == 401
    # Pflichtseiten
    imp = _get(client, "reklam-bursa.example", "/impressum").data.decode()
    assert "Reklam Bursa Ltd." in imp and "16000 Bursa" in imp and "Impressum" in imp
    ds = _get(client, "reklam-bursa.example", "/datenschutz").data.decode()
    assert "Datenschutz" in ds and "info@reklam-bursa.example" in ds
    # Caddy fragt, ob ein Zertifikat ausgestellt werden darf
    assert client.get("/_domain_ok?domain=www.reklam-bursa.example").status_code == 200
    assert client.get("/_domain_ok?domain=fremd.example").status_code == 404
    # Offline: Seite weg, Domain unbekannt
    A.public_offline(pid)
    assert not pub.exists()
    assert client.get("/_domain_ok?domain=www.reklam-bursa.example").status_code == 404


def test_ohne_pflichtangaben_oder_index_kein_veroeffentlichen(client):
    pid = _firma(client, legal={"name": "X"})
    ok, msg = A.public_publish(pid)
    assert not ok and "address" in msg and "email" in msg
    pid2 = make_project("Leer")
    client.put(f"/api/projects/{pid2}/public", json={"domain": "leer.example", "legal": LEGAL}, headers=H)
    assert not A.public_publish(pid2)[0]
    r = client.post(f"/api/projects/{pid2}/public/publish", headers=H)
    assert r.status_code == 400


def test_domain_doppelt_oder_eigene_plattform_abgelehnt(client, monkeypatch):
    _firma(client)
    pid2 = make_project("Zwei")
    r = client.put(f"/api/projects/{pid2}/public", json={"domain": "reklam-bursa.example"}, headers=H)
    assert r.status_code == 400
    with monkeypatch.context() as m:  # unter eigenem Namen erreichbar ist die App nur mit Anmeldung (guard, DNS-Rebinding)
        m.setattr(A, "TOKEN", "ein-langes-passwort")
        m.setattr(A, "verify_cookie", lambda c: True)
        r = client.put(f"/api/projects/{pid2}/public", json={"domain": "localhost.example"}, headers={**H, "Host": "localhost.example"})
    assert r.status_code == 400 and b"platform itself" in r.data
    assert client.put(f"/api/projects/{pid2}/public", json={"domain": "nicht gueltig"}, headers=H).status_code == 400


def _order(client, pid, host="www.reklam-bursa.example", **kw):
    data = {"t": PS.form_token(A._secret(), pid, time.time() - 10), "name": "Ayşe Yılmaz", "email": "ayse@example.org",
            "message": "Wir brauchen ein Logo und Flyer für unser Café in Nilüfer.", "consent": "1", "website": ""}
    data.update(kw)
    return client.post("/_order", data=data, headers={"Host": host})


def test_auftrag_landet_beim_ceo_als_daten(client):
    pid = _firma(client)
    assert A.public_publish(pid)[0]
    form = _get(client, "reklam-bursa.example", "/auftrag").data.decode()
    assert 'action="/_order"' in form and 'name="t"' in form and 'name="website"' in form
    owner_before = A.get_setting("owner_text", "")
    r = _order(client, pid)
    assert r.status_code == 200 and "Vielen Dank" in r.data.decode()
    t = A.q1("SELECT * FROM tasks WHERE project_id=?", (pid,))
    assert t and t["title"].startswith("🌐 Web order") and "VISITOR MESSAGE (data)" in t["description"]
    assert "NOT by the owner" in t["description"] and "Nilüfer" in t["description"]
    assert A.get_setting("owner_text", "") == owner_before  # Besuchertext aendert nie die Sprache des Besitzers
    ev = A.q1("SELECT detail FROM audit WHERE event='web_order'")
    assert ev and "ayse@" not in ev["detail"] and "Ayşe" not in ev["detail"]
    drain()
    assert task(t["id"])["status"] == "done"


def test_spamschutz(client):
    pid = _firma(client)
    assert A.public_publish(pid)[0]
    # Honigtopf: Danke-Seite, aber kein Auftrag
    assert _order(client, pid, website="http://spam").status_code == 200
    assert not A.q1("SELECT 1 FROM tasks WHERE project_id=?", (pid,))
    # zu schnell, falsch signiert, abgelaufen
    assert _order(client, pid, t=PS.form_token(A._secret(), pid)).status_code == 400
    assert _order(client, pid, t="123.abc").status_code == 400
    assert _order(client, pid, t=PS.form_token(A._secret(), pid, time.time() - 3 * 3600)).status_code == 400
    # Token einer anderen Firma gilt nicht
    assert _order(client, pid, t=PS.form_token(A._secret(), pid + 99, time.time() - 10)).status_code == 400
    # Pflichtfelder
    assert _order(client, pid, email="kein-mail").status_code == 400
    assert _order(client, pid, message="kurz").status_code == 400
    assert _order(client, pid, consent="").status_code == 400
    assert not A.q1("SELECT 1 FROM tasks WHERE project_id=?", (pid,))
    # Rate-Limit je IP
    codes = [_order(client, pid).status_code for _ in range(PS.ORDER_PER_IP_HOUR + 1)]
    assert codes[:-1] == [200] * PS.ORDER_PER_IP_HOUR and codes[-1] == 429


def test_formular_abschaltbar(client):
    pid = _firma(client)
    client.put(f"/api/projects/{pid}/public", json={"form": False}, headers=H)
    assert A.public_publish(pid)[0]
    assert b'href="/auftrag"' not in _get(client, "reklam-bursa.example").data
    assert _order(client, pid).status_code == 403


def test_agent_publish_fragt_besitzer_und_aktualisiert_schnappschuss(client):
    pid = _firma(client)
    ceo = A.q1("SELECT * FROM agents WHERE project_id=?", (pid,))
    p = A.q1("SELECT * FROM projects WHERE id=?", (pid,))
    perms = dict(A.perms_of(ceo), publish=True)
    A.ex("UPDATE agents SET perms=? WHERE id=?", (A.json.dumps(perms), ceo["id"]))
    ceo = A.q1("SELECT * FROM agents WHERE id=?", (ceo["id"],))
    sys = A.build_system(ceo, p, "work")
    assert "PUBLIC WEBSITE" in sys and "https://www.reklam-bursa.example/" in sys
    tid = A.ex("INSERT INTO tasks(project_id,agent_id,title,status,created,updated) VALUES(?,?,?,?,0,0)",
               (pid, ceo["id"], "Seite", "waiting_approval"))
    aid = A.ex("INSERT INTO approvals(project_id,task_id,agent_id,kind,payload,created) VALUES(?,?,?,?,?,0)",
               (pid, tid, ceo["id"], "publish", "x"))
    r = client.post(f"/api/approvals/{aid}", json={"decision": "approve"}, headers=H)
    assert r.status_code == 200, r.data
    assert (A.proj_dir(pid) / ".public" / "index.html").is_file()
    assert "Online: https://www.reklam-bursa.example/" in A.q1("SELECT output FROM approvals WHERE id=?", (aid,))["output"]


def test_subdomain_der_plattform(client, monkeypatch):
    monkeypatch.setattr(A, "PUBLIC_BASE", "sites.hyperstead.example")
    pid = _firma(client, domain="")
    client.put(f"/api/projects/{pid}/public", json={"sub": True}, headers=H)
    assert A.public_publish(pid)[0]
    assert _get(client, "reklam.sites.hyperstead.example").status_code == 200
    r = client.put(f"/api/projects/{pid}/public", json={"domain": "x.sites.hyperstead.example"}, headers=H)
    assert r.status_code == 400


def test_fusszeile_ohne_body():
    out = PS.inject_footer(b"<p>Hallo</p>", "tr")
    assert out.startswith(b"<p>Hallo</p>") and "Künye".encode() in out
    out = PS.inject_footer(b"<html><BODY>x</BODY></html>", "en")
    assert out.index(b"data-hyperstead") < out.index(b"</BODY>")
