"""Skills der Agenten als .md (Wunsch ABI 2026-12-23): einfuegen, mehrere Dateien ablegen, exportieren, im Prompt nutzen."""
import io
import json
import zipfile

import pytest

import app as A
import faehigkeiten as FK
from conftest import make_agent, make_project, make_task

MD = '---\nname: "Offer: writer"\ndescription: >\n  Use it for\n  every offer.\nlicense: MIT\n---\n\n# Offers\n\nAlways add VAT.\n'


def _up(c, pid, files, **form):
    return c.post(f"/api/projects/{pid}/skills/import", data={"file": [(io.BytesIO(b if isinstance(b, bytes) else b.encode()), n) for n, b in files], **form})


def _zip(files):
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        for n, t in files.items():
            z.writestr(n, t)
    return b.getvalue()


def _sys(aid, pid, mode="work"):
    return A.build_system(A.q1("SELECT * FROM agents WHERE id=?", (aid,)), A.q1("SELECT * FROM projects WHERE id=?", (pid,)), mode)


def test_md_lesen_und_schreiben_ohne_verlust():
    s = FK.parse(MD)
    assert (s["name"], s["description"], s["extra"]) == ("Offer: writer", "Use it for every offer.", "license: MIT")
    assert s["body"].startswith("# Offers") and FK.parse(FK.to_md(s)) == s


@pytest.mark.parametrize("text,file,name,desc", [
    ("# Teklif yazma\r\n\r\nHer teklif için.", "x.md", "Teklif yazma", "Her teklif için."),
    ("Just do it.", "seo-check.md", "seo-check", "Just do it."),
    ("Just do it.", "pack/tone/SKILL.md", "tone", "Just do it."),
    ("---\nname: It's # a comment\ndescription: 'don''t'\n---\nx", "", "It's", "don't"),
    ("---\r\nname: A\r\ndescription: one\r\n  two\r\n---\r\nx", "", "A", "one two"),
])
def test_md_ohne_oder_mit_einfachem_kopf(text, file, name, desc):
    s = FK.parse(text, file)
    assert (s["name"], s["description"]) == (name, desc)


def test_unsichtbare_zeichen_und_grenzen():
    assert FK.parse("# A\n\nhi\u202e\U000e0041\u200b\x00 du")["body"] == "# A\n\nhi du"
    for bad in ("", "---\nname: x\n---\n", "# A\n" + "x" * (FK.BODY_MAX + 1)):
        with pytest.raises(FK.SkillError):
            FK.parse(bad)


def test_mehrere_dateien_nur_fuer_einen_agenten(client):
    pid = make_project()
    a, b = make_agent(pid, "Anna"), make_agent(pid, "Bert")
    r = _up(client, pid, [("offer.md", MD), ("tone.md", "# Tone\n\nBe friendly."), ("x.exe", "MZ")], agent_id=str(a)).get_json()
    assert r["imported"] == ["Offer: writer", "Tone"] and len(r["errors"]) == 1
    assert "Always add VAT." in _sys(a, pid) and "Be friendly." in _sys(a, pid) and "YOUR SKILLS" not in _sys(b, pid)
    fremd = make_agent(make_project("Andere"), "Eve")
    assert _up(client, pid, [("t.md", "x")], agent_id=str(fremd)).status_code == 400


def test_gleicher_name_fragt_erst(client):
    pid = make_project()
    a = make_agent(pid, "Anna")
    _up(client, pid, [("t.md", "# Tone\n\nOld.")], agent_id=str(a))
    r = _up(client, pid, [("t.md", "# tone\n\nNew.")]).get_json()
    assert r["conflicts"] == ["tone"] and not r["imported"] and "Old." in _sys(a, pid)
    assert _up(client, pid, [("t.md", "# tone\n\nNew.")], replace="1").get_json()["imported"] == ["tone"]
    assert "New." in _sys(a, pid) and A.q1("SELECT COUNT(*) n, MAX(everyone) e FROM skills") == {"n": 1, "e": 0}


def test_zip_und_export_hin_und_zurueck(client):
    pid, p2 = make_project(), make_project("Zwei")
    r = _up(client, pid, [("p.zip", _zip({"a/SKILL.md": MD, "a/ref.md": "x", "README.md": "x", "b/SKILL.md": "Do b."}))]).get_json()
    assert r["imported"] == ["Offer: writer", "b"] and r["skipped"] == 2
    z = client.get(f"/api/projects/{pid}/skills/export")
    assert sorted(zipfile.ZipFile(io.BytesIO(z.data)).namelist()) == ["b.md", "offer-writer.md"]
    assert len(_up(client, p2, [("all.zip", z.data)]).get_json()["imported"]) == 2
    sid = A.q1("SELECT id FROM skills WHERE project_id=? AND name LIKE 'Offer%'", (p2,))["id"]
    e = client.get(f"/api/skills/{sid}/export")
    assert "offer-writer.md" in e.headers["Content-Disposition"] and FK.parse(e.get_data(as_text=True)) == FK.parse(MD)
    assert _up(client, pid, [("k.zip", b"kaputt")]).get_json()["errors"]


def test_anlegen_aendern_ausschalten_loeschen(client):
    pid = make_project()
    a, b = make_agent(pid, "Anna"), make_agent(pid, "Bert")
    sid = client.post(f"/api/projects/{pid}/skills", json={"body": MD, "everyone": True}).get_json()["id"]
    assert client.post(f"/api/projects/{pid}/skills", json={"body": MD}).status_code == 400
    assert "Always add VAT." in _sys(b, pid)
    client.put(f"/api/skills/{sid}", json={"everyone": False, "agents": [a, 99999]})
    assert "Always add VAT." in _sys(a, pid) and "Always add VAT." not in _sys(b, pid)
    assert client.get(f"/api/projects/{pid}/skills").get_json()["skills"][0]["agents"] == [a]
    client.put(f"/api/skills/{sid}", json={"enabled": False})
    assert "Always add VAT." not in _sys(a, pid)
    client.delete(f"/api/agents/{a}")
    assert not A.q("SELECT * FROM skill_agents")
    client.delete(f"/api/skills/{sid}")
    assert not A.q("SELECT * FROM skills")
    _up(client, pid, [("t.md", "x")])
    client.delete(f"/api/projects/{pid}")
    assert not A.q("SELECT * FROM skills")


def test_chef_sieht_skills_des_teams(client):
    pid = make_project()
    boss = make_agent(pid, "Boss", delegate=True)
    kid = make_agent(pid, "Kid", parent=boss)
    _up(client, pid, [("t.md", "# Tone\n\nBe friendly.")], agent_id=str(kid))
    s = _sys(boss, pid, "plan")
    assert "skills: Tone" in s and "Be friendly." not in s


def test_langer_skill_wird_geoeffnet_und_bleibt_ganz(client, monkeypatch):
    pid = make_project()
    a = make_agent(pid, "Anna", web=False, images=False, read_files=False)
    _up(client, pid, [("long.md", "# Long one\n\nPurpose text.\n\n" + "step " * 2500 + "LAST-STEP")])
    s = _sys(a, pid)
    assert "- Long one: Purpose text." in s and "read_skill" in s and "LAST-STEP" not in s
    seen, answers = [], [{"tools": [{"tool": "read_skill", "name": "long ONE"}]}, {"tools": [{"tool": "read_skill", "name": "nope"}]}, {"result": "fertig"}]

    def fake(agent, messages, *x, **k):
        seen.append(messages[0]["content"])
        return json.dumps(answers[min(len(seen), 3) - 1]), 1
    monkeypatch.setattr(A, "call_llm", fake)
    tid = make_task(pid, a)
    A.execute_task(tid)
    assert A.q1("SELECT result FROM tasks WHERE id=?", (tid,))["result"].startswith("fertig")
    assert "LAST-STEP" not in seen[0] and all(x.count("LAST-STEP") == 1 for x in seen[1:3])
    row = A.q1("SELECT * FROM agents WHERE id=?", (a,))
    proj = A.q1("SELECT * FROM projects WHERE id=?", (pid,))
    assert "LAST-STEP" not in A.chat_system(row, proj, "hello") and "LAST-STEP" in A.chat_system(row, proj, "use Long one please")
