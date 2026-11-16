"""USt-Nummern wie bei Shopify, angepasst an Hyperstead (Wunsch ABI 2026-11-12): steuer.py + API + Agenten-Regel. VIES nur gemockt."""
import json

import pytest
import requests

import app as A
import steuer as T
from conftest import make_agent, make_project

H = {"X-PCL": "1"}


class Resp:
    def __init__(self, code, data):
        self.status_code, self._d = code, data

    def json(self):
        return self._d


@pytest.fixture
def vies(monkeypatch):
    calls = []
    state = {"mode": "valid"}

    def get(url, **kw):
        calls.append(url)
        if state["mode"] == "down":
            raise requests.ConnectionError("down")
        if state["mode"] == "busy":
            return Resp(200, {"isValid": False, "userError": "MS_MAX_CONCURRENT_REQ"})
        ok = state["mode"] == "valid"
        return Resp(200, {"isValid": ok, "userError": "VALID" if ok else "INVALID", "name": "MUSTER GMBH" if ok else "---"})
    monkeypatch.setattr(T.requests, "get", get)
    return {"calls": calls, "state": state}


def test_nummern_bereinigen_und_anzeigen():
    assert T.clean_number("DE", "de 123.456-789") == "123456789"
    assert T.clean_number("GR", "EL 094014201") == "094014201"
    assert T.vies_code("GR") == "EL" and T.display("GR", "094014201") == "EL094014201"
    assert T.display("CH", "123456789MWST") == "CHE123456789MWST"
    assert T.format_ok("GB", "123456789") and not T.format_ok("GB", "12345")


def test_tuerkische_vkn_pruefziffer():
    assert T.vkn_ok("3973535717")
    assert not T.vkn_ok("3973535718") and not T.vkn_ok("397353571") and not T.vkn_ok("39735357AB")
    r = T.check("TR", "3973535717")
    assert r["status"] == "verified" and r["note"] == "check digit correct"
    assert T.check("TR", "1111111112")["status"] == "invalid"


def test_vies_gueltig_ungueltig_ausgefallen(vies):
    r = T.check("DE", "DE123456789")
    assert r["status"] == "verified" and r["name"] == "MUSTER GMBH" and vies["calls"][0].endswith("/ms/DE/vat/123456789")
    vies["state"]["mode"] = "invalid"
    assert T.check("DE", "123456780")["status"] == "invalid"
    vies["state"]["mode"] = "down"
    assert T.check("DE", "123456781")["status"] == "pending"
    vies["state"]["mode"] = "busy"
    assert T.check("AT", "U12345678")["status"] == "pending"
    n = len(vies["calls"])
    assert T.check("DE", "")["status"] == "" and T.check("DE", "1")["status"] == "invalid" and len(vies["calls"]) == n  # ohne Anfrage


def test_profil_wie_shopify_in_europa_pflichtwahl(vies):
    p = T.clean_profile({"country": "DE", "company": "Muster GmbH", "address": "Berlin"})
    assert T.profile_missing(p) == ["vat_choice"]
    p = T.clean_profile({"vat_choice": "none"}, p)
    assert T.profile_missing(p) == [] and p["vat_number"] == ""
    p = T.clean_profile({"vat_choice": "has", "vat_number": "DE 123456789"}, p)
    assert p["vat_status"] == "verified" and T.profile_missing(p) == []
    n = len(vies["calls"])
    T.clean_profile({"company": "Muster GmbH & Co"}, p)  # unveraenderte Nummer: keine neue Anfrage
    assert len(vies["calls"]) == n
    us = T.clean_profile({"country": "US", "company": "X", "address": "Y"})
    assert T.profile_missing(us) == []  # ausserhalb Europas keine Pflichtwahl


def test_registrierungen_und_agentenregel(vies):
    assert "not entered any tax registration" in T.prompt_block({})
    assert "NO VAT registration" in T.prompt_block({"none": True})
    regs = T.clean_regs([{"country": "DE", "kind": "local", "number": "DE123456789"}, {"country": "DE", "kind": "oss", "number": "123456789"},
                         {"country": "XX", "kind": "local", "number": "1"}, {"country": "DE", "kind": "local", "number": "DE123456789"},
                         {"country": "DE", "kind": "vkn", "number": "3973535717"}])
    assert [(r["country"], r["kind"]) for r in regs] == [("DE", "local"), ("DE", "oss"), ("TR", "vkn")]
    n = len(vies["calls"])
    again = T.clean_regs([{k: r[k] for k in ("country", "kind", "number")} for r in regs], regs)
    assert again == regs and len(vies["calls"]) == n  # gepruefte Eintraege werden nicht neu abgefragt
    txt = T.prompt_block({"regs": regs})
    assert "DE123456789" in txt and "OSS registration covers" in txt and "never invent" in txt and "reverse charge" in txt


def test_api_firma_impressum_und_prompt(client, vies):
    pid = make_project("Laden")
    st = {s["key"]: s["done"] for s in client.get(f"/api/projects/{pid}/setup").json["steps"]}
    assert "taxes" not in st and "billing" not in st  # Steuernummern und Rechnungsprofil stehen im Profil, nicht im Leitfaden
    r = client.put(f"/api/projects/{pid}/taxes", json={"regs": [{"country": "DE", "kind": "local", "number": "DE123456789"}]}, headers=H).json
    assert r["done"] and r["regs"][0]["status"] == "verified" and r["regs"][0]["display"] == "DE123456789"
    assert A.tax_view(A.tax_cfg(pid))["done"]
    audit = " ".join(x["detail"] for x in A.q("SELECT detail FROM audit WHERE event='taxes_changed'"))
    assert "123456789" not in audit  # keine Nummern im Audit
    assert A.public_legal(pid, A.public_cfg(pid))["vat"] == "DE123456789"
    ceo = make_agent(pid, "CEO", delegate=True)
    sysmsg = A.build_system(A.q1("SELECT * FROM agents WHERE id=?", (ceo,)), A.q1("SELECT * FROM projects WHERE id=?", (pid,)), "plan")
    assert "TAXES (registrations of this company" in sysmsg and "DE123456789" in sysmsg
    r = client.put(f"/api/projects/{pid}/taxes", json={"regs": [], "none": True}, headers=H).json
    assert r["none"] and r["done"] and A.public_legal(pid, A.public_cfg(pid))["vat"] == ""


def test_api_rechnungsprofil_und_spaetere_pruefung(client, vies):
    vies["state"]["mode"] = "down"
    r = client.put("/api/billing", json={"country": "AT", "company": "Firma", "address": "Wien", "vat_choice": "has",
                                         "vat_number": "ATU12345678"}, headers=H).json
    assert r["profile"]["vat_status"] == "pending" and r["profile"]["vat_number"] == "U12345678" and r["display"] == "ATU12345678"
    vies["state"]["mode"] = "valid"
    A.tax_recheck_pending()
    assert A.billing_profile()["vat_status"] == "verified"
    pid = make_project("Shop")
    vies["state"]["mode"] = "down"
    client.put(f"/api/projects/{pid}/taxes", json={"regs": [{"country": "FR", "kind": "local", "number": "FR12345678901"}]}, headers=H)
    vies["state"]["mode"] = "invalid"
    A.tax_recheck_pending()
    assert A.tax_cfg(pid)["regs"][0]["status"] == "invalid"
    assert json.loads(A.get_setting(f"tax:{pid}"))["regs"][0]["status"] == "invalid"
