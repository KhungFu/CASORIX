"""Einfache Einrichtung einer Firma: Assistent + Einrichtungs-Leitfaden (Wunsch ABI 2026-11-12)."""
import os

import app as A
import company_templates as CT
from conftest import make_agent, make_project, make_task

H = {"X-PCL": "1"}


def test_vorschlag_aus_beschreibung():
    assert CT.suggest("Reklam ajansı: logo, web sitesi ve sosyal medya")[0] == "webagentur"
    assert CT.suggest("Steuerberatung und Buchhaltung für Handwerker")[0] == "buchhaltung"
    assert CT.suggest("Bäckerei mit Café") == ["dienstleister"]  # allgemeine Vorlage passt immer
    assert "dienstleister" in CT.TEMPLATES and all(len(CT.suggest(x)) <= 4 for x in ("", "video buch software"))


def test_dienstleister_vorlage_mit_ki_spaeter(client):
    r = client.post("/api/projects/from_template", json={"template": "dienstleister", "name": "Reklam Bursa",
                                                         "about": "Werbeagentur für Läden in Bursa", "location": "Bursa, Türkiye",
                                                         "ai_later": True}, headers=H)
    pid = r.json["id"]
    p = A.q1("SELECT * FROM projects WHERE id=?", (pid,))
    assert p["goal"].startswith("What we do: Werbeagentur für Läden in Bursa\nLocation: Bursa, Türkiye")
    ags = A.q("SELECT * FROM agents WHERE project_id=?", (pid,))
    assert len(ags) == 5 and all(a["provider"] == "" for a in ags)
    web = next(a for a in ags if a["name"] == "Web designer")
    assert A.perms_of(web)["publish"] and A.perms_of(web)["write_files"]


def test_leitfaden_hakt_nur_echte_schritte_ab(client, monkeypatch):
    # Hermetisch: der Test geht von "keine echte KI eingerichtet" aus. Auf einem Rechner mit laufendem Ollama oder installiertem
    # claude/codex-CLI waere der Schritt "ai" sonst schon erledigt (Umgebung statt Code).
    monkeypatch.setattr(A, "provider_configured", lambda pv: pv == "mock")
    pid = make_project("Laden")
    st = client.get(f"/api/projects/{pid}/setup").json
    assert st["total"] == 7 and st["done"] == 0 and not st["hidden"]
    ceo = make_agent(pid, "CEO", provider="", delegate=True)
    keys = {s["key"]: s["done"] for s in client.get(f"/api/projects/{pid}/setup").json["steps"]}
    assert keys["team"] and not keys["team_ai"] and not keys["order"]
    A.ex("UPDATE agents SET provider='anthropic' WHERE id=?", (ceo,))
    make_task(pid, ceo, "Erste Aufgabe")
    kn = A.proj_dir(pid) / A.KNOWLEDGE_DIR
    kn.mkdir(parents=True, exist_ok=True)
    (kn / A.KNOWLEDGE_MAIN).write_text("Wir verkaufen Brot und Kuchen in Bursa, Lieferung ab 20 Euro.", encoding="utf-8")
    client.put(f"/api/projects/{pid}/public", json={"domain": "laden.example", "legal": {"name": "Laden", "address": "Bursa", "email": "a@laden.example"}}, headers=H)
    keys = {s["key"]: s["done"] for s in client.get(f"/api/projects/{pid}/setup").json["steps"]}
    assert keys["team_ai"] and keys["order"] and keys["knowledge"] and keys["website"] and not keys["live"]
    assert client.put(f"/api/projects/{pid}/setup", json={"hidden": True}, headers=H).json["hidden"] is True


def test_assistent_in_der_oberflaeche():
    html = open(os.path.join(os.path.dirname(__file__), "..", "static", "index.html"), encoding="utf-8").read()
    dlg = html[html.index("async function newProjectDialog("):html.index("$('#btnSetup').onclick")]
    for x in ("/templates/suggest", "ai_later", "showSetup()", "'About you','Team','AI','Done'"):
        assert x in dlg
    assert 'id="btnSetup"' in html and "setupBadge();" in html
