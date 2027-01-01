"""Zeitplaene bearbeiten (Wunsch ABI 2027-01-01): ganzer Text bleibt erhalten, klare Grenze statt stillem Kuerzen, alle Felder aenderbar."""
import re
import time
from pathlib import Path

from conftest import A, client, make_agent, make_project  # noqa: F401

H = {"X-PCL": "1"}


def setup(client, **kw):
    pid = make_project("Zeitplan")
    aid = make_agent(pid, "CEO")
    r = client.post(f"/api/projects/{pid}/schedules", headers=H, json={"agent_id": aid, "title": "Runde", "description": "alt", "at": "09:00", "days": [2, 5], **kw})
    assert r.status_code == 200, r.data
    return pid, aid, r.get_json()["id"]


def row(sid):
    return A.q1("SELECT * FROM schedules WHERE id=?", (sid,))


def put(client, sid, d):
    return client.put(f"/api/schedules/{sid}", headers=H, json=d)


def test_alle_felder_aendern_und_ganzer_text(client):
    pid, _, sid = setup(client)
    b = make_agent(pid, "Rechercheur")
    text = "ä" * (A.SCHED_TEXT_MAX - 5) + "\nEnde"
    assert put(client, sid, {"agent_id": b, "title": "Neu", "description": text, "at": "close", "days": [0], "kind": "inspect"}).status_code == 200
    s = row(sid)
    assert (s["agent_id"], s["title"], s["description"], s["at"], s["days"], s["kind"], s["enabled"]) == (b, "Neu", text, "close", "0", "inspect", 1)
    assert text in client.get(f"/api/projects/{pid}/schedules").get_json()[0]["description"]


def test_nur_ein_feld_laesst_den_rest(client):
    _, aid, sid = setup(client)
    assert put(client, sid, {"description": "nur Text"}).status_code == 200
    assert put(client, sid, {"enabled": False}).status_code == 200
    s = row(sid)
    assert (s["agent_id"], s["title"], s["description"], s["at"], s["days"], s["enabled"]) == (aid, "Runde", "nur Text", "09:00", "2,5", 0)


def test_falsche_angaben_aendern_nichts(client):
    pid, aid, sid = setup(client)
    fremd = make_agent(make_project("Andere"), "Fremd")
    vorher = row(sid)
    lang = "x" * (A.SCHED_TEXT_MAX + 1)
    for d in ({"agent_id": fremd}, {"agent_id": "abc"}, {"title": " "}, {"at": "quatsch"}, {"description": lang}):
        assert put(client, sid, d).status_code == 400, d
    assert row(sid) == vorher
    r = client.post(f"/api/projects/{pid}/schedules", headers=H, json={"agent_id": aid, "title": "T", "description": lang, "at": "09:00"})
    assert r.status_code == 400 and b"too long" in r.data
    assert put(client, 99999, {"title": "x"}).status_code == 404


def test_neue_uhrzeit_am_selben_tag(client, monkeypatch):
    """Heute schon gelaufen: spaetere Uhrzeit laeuft heute noch, fruehere oder nur neuer Text startet nichts doppelt."""
    _, _, sid = setup(client)
    jetzt = time.strptime("2027-01-06 12:00", "%Y-%m-%d %H:%M")
    monkeypatch.setattr(A.time, "localtime", lambda *a: jetzt)
    echt = time.strftime
    monkeypatch.setattr(A.time, "strftime", lambda f, t=None: echt(f, t or jetzt))
    for d, last in (({"description": "neu"}, "2027-01-06"), ({"at": "10:00"}, "2027-01-06"), ({"at": "15:00"}, "")):
        A.ex("UPDATE schedules SET last_run='2027-01-06' WHERE id=?", (sid,))
        assert put(client, sid, d).status_code == 200
        assert row(sid)["last_run"] == last, d


def test_oberflaeche_kennt_dieselbe_grenze():
    html = (Path(A.__file__).parent / "static" / "index.html").read_text(encoding="utf-8")
    assert int(re.search(r"SCHED_MAX=(\d+)", html)[1]) == A.SCHED_TEXT_MAX
    assert "data-sedit" in html and "slice(0,160)" not in html.split("$('#btnSched').onclick")[1][:9000]
