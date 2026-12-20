"""Drucken in der Cloud-Version (Wunsch ABI 2026-11-12): nur entfernte Drucker (Adresse, ipp://, E-Mail), nie Geraete/Programme des Servers."""
import subprocess
import urllib.error
import urllib.request

import pytest

import agent_tools as T
import printing as P
import schluessel as KS
from conftest import A, make_agent, make_project


@pytest.fixture(autouse=True)
def cloud(monkeypatch):
    monkeypatch.setenv("PCL_CLOUD", "1")
    monkeypatch.setattr(A, "CLOUD", True)
    monkeypatch.setattr(P, "WAIT_AFTER", 0)

    def boom(*a, **k):
        raise AssertionError("the cloud version must not start programs on the server: " + str(a[:1]))
    monkeypatch.setattr(P.subprocess, "run", boom)


def test_keine_lokalen_drucker_in_der_cloud(tmp_path):
    items, err = P.list_details("")
    assert [i["kind"] for i in items] == ["test"] and "CUPS" not in err and "Windows" not in err
    ok, msg = P.print_text("Buero-Drucker", "t", "x", tmp_path)
    assert not ok and "no printers on the server" in msg
    assert not P.status("Buero-Drucker")["lines"] and P.status("Buero-Drucker")["problems"]
    assert P.setup_printer("Buero")[0] is False and P.network_only("Buero") is False
    with pytest.raises(OSError):
        P._run(["lp", "-d", "x"])


def test_testdrucker_speichert_pdf_text_im_datenordner(tmp_path):
    ok, msg = P.print_text(P.TEST_PRINTER, "t", "Hallo", tmp_path)
    assert ok and any(tmp_path.glob("print-*.txt"))


@pytest.mark.parametrize("addr", ["127.0.0.1", "192.168.1.50", "10.0.0.5:631", "ipp://localhost/ipp/print", "[::1]"])
def test_interne_adressen_gesperrt(addr):
    items, err = P.remote_items(addr)
    assert "blocked" in err or "not found" in err
    ok, msg = P.print_text(addr, "t", "x", ".", addr)
    assert not ok and "internet" in msg


def test_nur_uebliche_ports(monkeypatch):
    monkeypatch.setattr(T, "check_public", lambda h: None)
    ok, msg = P.print_text("printer.example.com:9100", "t", "x", ".", "printer.example.com:9100")
    assert not ok and "port 9100 is not allowed" in msg


def test_oeffentliches_ziel_wird_erreicht_ohne_weiterleitung(monkeypatch):
    seen = []
    monkeypatch.setattr(T, "check_public", lambda h: seen.append(h))

    class Opener:
        def open(self, req, timeout=0):
            seen.append(req.full_url)
            raise urllib.error.URLError("refused")
    monkeypatch.setattr(P, "_OPENER_CLOUD", Opener())
    monkeypatch.setattr(P, "_OPENER", None)  # der normale Weg (mit Weiterleitungen) darf in der Cloud nie benutzt werden
    items, err = P.remote_items("printer.example.com")
    assert seen[0] == "printer.example.com" and seen[1].startswith("http://printer.example.com:631") and "Cannot reach" in err
    assert any(isinstance(h, P._NoRedirect) for h in urllib.request.build_opener(P._NoRedirect).handlers)
    assert not any(type(h) is urllib.request.HTTPRedirectHandler for h in P._NoRedirect and urllib.request.build_opener(P._NoRedirect).handlers)


def test_mail_druck_nur_ueber_oeffentlichen_mailserver(monkeypatch):
    monkeypatch.setenv("SMTP_HOST", "127.0.0.1")
    monkeypatch.setenv("SMTP_USER", "u")
    monkeypatch.setenv("SMTP_PASSWORD", "geheim")
    monkeypatch.setattr(P, "text_pdf", lambda t, x: b"%PDF-1.4")
    ok, msg = P.mail_print("abc@print.epsonconnect.com", "t", "x")
    assert not ok and "blocked" in msg and "geheim" not in msg
    monkeypatch.setenv("SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("SMTP_PORT", "22")
    ok, msg = P.mail_print("abc@print.epsonconnect.com", "t", "x")
    assert not ok and "port 22" in msg
    sent = []

    class FakeSMTP:
        def __init__(self, host, port, timeout=0):
            sent.append((host, port))

        def starttls(self, context=None): pass
        def login(self, u, p): sent.append(("login", u))
        def send_message(self, m): sent.append(("to", m["To"], m.get_payload()[1].get_filename()))
        def __enter__(self): return self
        def __exit__(self, *a): pass
    monkeypatch.setenv("SMTP_PORT", "587")
    monkeypatch.setattr(T, "check_public", lambda h: None)
    import smtplib
    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    ok, msg = P.mail_print("abc@print.epsonconnect.com", "Bericht", "x")
    assert ok and ("to", "abc@print.epsonconnect.com", "Bericht.pdf") in sent


def test_api_in_der_cloud(client):
    pid = make_project("Firma")
    ceo = make_agent(pid, "CEO", delegate=True)
    make_agent(pid, "MA", parent=ceo)
    r = client.get(f"/api/printers?pid={pid}")
    assert r.status_code == 200 and r.json["system"] == "cloud" and r.json["printers"] == [P.TEST_PRINTER]
    assert client.put("/api/printers", json={"remote_printers": "printer.example.com\nabc@print.epsonconnect.com"}).status_code == 200
    assert client.put(f"/api/projects/{pid}/print", json={"allowed": True}).json["allowed"] is True
    assert A.print_allowed(pid) is True
    assert client.post("/api/printers/setup", json={"printer": "x"}).status_code == 403


def test_mail_zugangsdaten_unter_api_keys():
    names = {n for g in KS.GROUPS for n, _ in g[1]}
    assert {"SMTP_HOST", "SMTP_PORT", "SMTP_USER", "SMTP_PASSWORD", "SMTP_FROM"} <= names
